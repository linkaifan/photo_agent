"""TaskManager：任务调度 + 历史/详情查询。

职责：
- submit():  入队（asyncio.Semaphore(1) 串行），后台跑 PhotoAgent.edit
- subscribe(): SSE 端点订阅事件队列；多订阅者每人独立 Queue
- list_history(): 扫 output/ 列出所有历史任务
- get_detail(): 单任务详情（运行中走内存，已完成走磁盘）

事件来源 → SSE 队列：
  Pipeline progress_cb  →  emit("progress", ProgressEvent)
  LlmJsonlTailer        →  emit("llm",      jsonl_entry)
  任务完成              →  emit("done",     {output_dir})
  任务异常              →  emit("error",    {error})

设计要点：
- 每个 task 一个 TaskRecord，含 stages 状态、subscribers 队列列表
- 订阅者断开时由调用方触发 _unsubscribe，避免内存泄漏
- 任务结束后再保留 5 分钟内存记录，方便晚到的订阅者拿到 done
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from photo_agent.config import get_settings
from photo_agent.models.progress import ProgressEvent
from photo_agent.pipeline import PhotoAgent
from photo_agent.utils.logging import get_logger
from photo_agent.webui.llm_tail import LlmJsonlTailer
from photo_agent.webui.schemas import StageState, TaskBrief, TaskDetail

log = get_logger(__name__)

_STAGES = ("analyzer", "planner", "executor", "reporter")
_RETAIN_AFTER_DONE_SEC = 300  # 任务结束后内存保留 5 分钟


@dataclass
class _Event:
    """SSE 事件原始结构。"""

    type: str  # progress / llm / done / error
    data: dict[str, Any]


@dataclass
class TaskRecord:
    task_id: str
    image_path: Path
    style: str
    use_vlm: bool
    output_dir: Path
    created_at: datetime
    status: str = "pending"  # pending / running / done / error
    error: str | None = None
    stages: dict[str, StageState] = field(default_factory=dict)
    history: list[_Event] = field(default_factory=list)  # 用于晚到订阅者补发
    subscribers: list[asyncio.Queue[_Event]] = field(default_factory=list)
    finished_at: float | None = None  # perf_counter
    _tailer: LlmJsonlTailer | None = None
    _tail_task: asyncio.Task[None] | None = None

    def init_stages(self) -> None:
        for s in _STAGES:
            self.stages[s] = StageState(stage=s, status="pending")


class TaskManager:
    """单例任务管理器。"""

    def __init__(self) -> None:
        self._tasks: dict[str, TaskRecord] = {}
        self._sem = asyncio.Semaphore(1)
        self._lock = asyncio.Lock()

    # ---------------- 提交与执行 ----------------

    async def submit(
        self,
        *,
        task_id: str,
        image_path: Path,
        style: str,
        use_vlm: bool,
        output_dir: Path,
    ) -> None:
        async with self._lock:
            if task_id in self._tasks:
                log.warning(f"[TaskManager] 任务已存在: {task_id}")
                return
            rec = TaskRecord(
                task_id=task_id,
                image_path=image_path,
                style=style,
                use_vlm=use_vlm,
                output_dir=output_dir,
                created_at=datetime.now(),
            )
            rec.init_stages()
            self._tasks[task_id] = rec

        loop = asyncio.get_running_loop()
        loop.create_task(self._run(rec))

    async def _run(self, rec: TaskRecord) -> None:
        """在 Semaphore 保护下跑一个任务。"""
        async with self._sem:
            rec.status = "running"
            log.info(f"[TaskManager] 开始执行 {rec.task_id}")

            # 启动 llm.jsonl tailer
            llm_log = rec.output_dir / "llm.jsonl"
            rec._tailer = LlmJsonlTailer(llm_log, on_entry=self._make_llm_handler(rec))
            rec._tail_task = asyncio.create_task(rec._tailer.run())

            loop = asyncio.get_running_loop()
            progress_cb = self._make_progress_cb(rec, loop)

            try:
                await asyncio.to_thread(
                    self._run_pipeline_sync,
                    rec.image_path,
                    rec.style,
                    rec.output_dir,
                    rec.use_vlm,
                    progress_cb,
                )
                rec.status = "done"
                await self._emit(
                    rec,
                    _Event(
                        type="done",
                        data={"task_id": rec.task_id, "output_dir": str(rec.output_dir)},
                    ),
                )
                log.info(f"[TaskManager] 完成 {rec.task_id}")
            except Exception as e:  # noqa: BLE001
                rec.status = "error"
                rec.error = f"{type(e).__name__}: {e}"
                log.warning(f"[TaskManager] 失败 {rec.task_id}: {rec.error}")
                await self._emit(
                    rec,
                    _Event(
                        type="error",
                        data={"task_id": rec.task_id, "error": rec.error},
                    ),
                )
            finally:
                # 给 tailer 一点时间收尾，再停
                await asyncio.sleep(0.5)
                if rec._tailer:
                    rec._tailer.stop()
                if rec._tail_task:
                    try:
                        await asyncio.wait_for(rec._tail_task, timeout=2.0)
                    except (asyncio.TimeoutError, asyncio.CancelledError):
                        rec._tail_task.cancel()
                rec.finished_at = time.perf_counter()
                # 异步清理
                asyncio.create_task(self._gc_after(rec.task_id, _RETAIN_AFTER_DONE_SEC))

    @staticmethod
    def _run_pipeline_sync(
        image_path: Path,
        style: str,
        output_dir: Path,
        use_vlm: bool,
        progress_cb,
    ) -> None:
        """线程内执行：构造 PhotoAgent 并跑 edit。"""
        agent = PhotoAgent(use_vlm=use_vlm, progress_cb=progress_cb)
        agent.edit(image_path, style, output_dir=output_dir)

    # ---------------- 事件发射 ----------------

    def _make_progress_cb(self, rec: TaskRecord, loop: asyncio.AbstractEventLoop):
        """供 PhotoAgent 调用的同步回调；通过 run_coroutine_threadsafe 切回事件循环。"""

        def _cb(ev: ProgressEvent) -> None:
            # 更新内存状态
            st = rec.stages.get(ev.stage)
            if st is not None:
                if ev.status == "start":
                    st.status = "running"
                elif ev.status == "done":
                    st.status = "done"
                    st.duration_ms = ev.duration_ms
                elif ev.status == "error":
                    st.status = "error"
                if ev.message:
                    st.message = ev.message

            evt = _Event(
                type="progress",
                data={
                    "stage": ev.stage,
                    "status": ev.status,
                    "duration_ms": ev.duration_ms,
                    "message": ev.message,
                },
            )
            asyncio.run_coroutine_threadsafe(self._emit(rec, evt), loop)

        return _cb

    def _make_llm_handler(self, rec: TaskRecord):
        async def _on(entry: dict) -> None:
            await self._emit(rec, _Event(type="llm", data=entry))

        return _on

    async def _emit(self, rec: TaskRecord, evt: _Event) -> None:
        rec.history.append(evt)
        # 历史长度上限：避免 OOM（保留最近 500 条）
        if len(rec.history) > 500:
            rec.history = rec.history[-500:]
        for q in list(rec.subscribers):
            try:
                q.put_nowait(evt)
            except asyncio.QueueFull:
                log.warning(f"[TaskManager] 订阅者队列满，丢弃事件 {evt.type}")

    # ---------------- 订阅 ----------------

    def subscribe(self, task_id: str) -> tuple[TaskRecord, asyncio.Queue[_Event]] | None:
        rec = self._tasks.get(task_id)
        if rec is None:
            return None
        q: asyncio.Queue[_Event] = asyncio.Queue(maxsize=1024)
        # 先把历史事件回放（让晚到的订阅者也能看到 progress / 已产生的 llm）
        for evt in rec.history:
            try:
                q.put_nowait(evt)
            except asyncio.QueueFull:
                break
        rec.subscribers.append(q)
        return rec, q

    def unsubscribe(self, task_id: str, q: asyncio.Queue[_Event]) -> None:
        rec = self._tasks.get(task_id)
        if rec is None:
            return
        try:
            rec.subscribers.remove(q)
        except ValueError:
            pass

    async def _gc_after(self, task_id: str, seconds: float) -> None:
        await asyncio.sleep(seconds)
        async with self._lock:
            self._tasks.pop(task_id, None)
        log.debug(f"[TaskManager] GC 内存任务记录 {task_id}")

    # ---------------- 历史 / 详情 ----------------

    def list_history(self) -> list[TaskBrief]:
        s = get_settings()
        out_root = s.output_dir
        if not out_root.exists():
            return []

        result: list[TaskBrief] = []
        for d in sorted(out_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if not d.is_dir():
                continue
            brief = self._build_brief_from_dir(d)
            if brief is not None:
                result.append(brief)
        return result

    def _build_brief_from_dir(self, d: Path) -> TaskBrief | None:
        recipe_path = d / "recipe.json"
        edited = next(d.glob("*_edited.jpg"), None)
        compare = d / "compare.jpg"

        # 内存中的运行中任务优先
        rec = self._tasks.get(d.name)
        if rec is not None:
            return TaskBrief(
                task_id=rec.task_id,
                image_name=rec.image_path.name,
                style=rec.style,
                status=rec.status,  # type: ignore[arg-type]
                created_at=rec.created_at.isoformat(timespec="seconds"),
                output_dir=str(rec.output_dir),
                has_edited=edited is not None and edited.exists(),
                has_compare=compare.exists(),
            )

        # 仅根据磁盘构造
        if not recipe_path.exists() and edited is None:
            return None

        style = None
        image_name = ""
        if recipe_path.exists():
            try:
                meta = json.loads(recipe_path.read_text(encoding="utf-8"))
                style = (meta.get("meta") or {}).get("user_intent") or (meta.get("meta") or {}).get(
                    "style_name"
                )
                src = meta.get("source", "")
                image_name = Path(src).name if src else ""
            except Exception as e:  # noqa: BLE001
                log.debug(f"[TaskManager] 读 recipe.json 失败 {d.name}: {e}")
        if not image_name and edited is not None:
            image_name = edited.name.replace("_edited.jpg", ".jpg")

        ts = datetime.fromtimestamp(d.stat().st_mtime).isoformat(timespec="seconds")
        return TaskBrief(
            task_id=d.name,
            image_name=image_name,
            style=style,
            status="done" if (recipe_path.exists() and edited is not None) else "error",
            created_at=ts,
            output_dir=str(d),
            has_edited=edited is not None,
            has_compare=compare.exists(),
        )

    def get_detail(self, task_id: str) -> TaskDetail | None:
        s = get_settings()
        d = (s.output_dir / task_id).resolve()

        rec = self._tasks.get(task_id)
        recipe_dict: dict[str, Any] | None = None
        recipe_path = d / "recipe.json"
        if recipe_path.exists():
            try:
                recipe_dict = json.loads(recipe_path.read_text(encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                log.warning(f"[TaskManager] 解析 recipe.json 失败: {e}")

        # 文件清单（前端通过 /api/files/{task_id}/{name} 取）
        edited = next(d.glob("*_edited.jpg"), None)
        xmp = next(d.glob("*.xmp"), None)
        files = {
            "edited": edited.name if edited else None,
            "compare": "compare.jpg" if (d / "compare.jpg").exists() else None,
            "recipe": "recipe.json" if recipe_path.exists() else None,
            "xmp": xmp.name if xmp else None,
            "report": "report.md" if (d / "report.md").exists() else None,
        }

        if rec is not None:
            stages = [rec.stages[s] for s in _STAGES]
            return TaskDetail(
                task_id=rec.task_id,
                image_name=rec.image_path.name,
                style=rec.style,
                status=rec.status,  # type: ignore[arg-type]
                created_at=rec.created_at.isoformat(timespec="seconds"),
                output_dir=str(rec.output_dir),
                stages=stages,
                files=files,
                error=rec.error,
                recipe=recipe_dict,
            )

        # 磁盘恢复模式
        if not d.exists():
            return None
        ts = datetime.fromtimestamp(d.stat().st_mtime).isoformat(timespec="seconds")
        # 历史任务的 stages：根据是否有产物粗略推断
        all_done = all(files.get(k) for k in ("edited", "compare", "recipe", "report"))
        stage_status = "done" if all_done else "error"
        stages = [StageState(stage=s, status=stage_status) for s in _STAGES]
        # 推断 image_name / style
        image_name = ""
        style: str | None = None
        if recipe_dict is not None:
            src = recipe_dict.get("source", "")
            image_name = Path(src).name if src else ""
            style = (recipe_dict.get("meta") or {}).get("user_intent") or (
                recipe_dict.get("meta") or {}
            ).get("style_name")
        if not image_name and edited is not None:
            image_name = edited.name.replace("_edited.jpg", ".jpg")

        return TaskDetail(
            task_id=task_id,
            image_name=image_name,
            style=style,
            status="done" if all_done else "error",
            created_at=ts,
            output_dir=str(d),
            stages=stages,
            files=files,
            error=None,
            recipe=recipe_dict,
        )


_singleton: TaskManager | None = None


def get_task_manager() -> TaskManager:
    global _singleton
    if _singleton is None:
        _singleton = TaskManager()
    return _singleton


# 让 SSE 模块可以拿到 _Event 类
__all__ = ["TaskManager", "TaskRecord", "_Event", "get_task_manager"]
