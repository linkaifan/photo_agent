"""Web UI REST 路由（不含 SSE）。

骨架阶段提供：
- GET  /api/styles                 列出可用风格（下拉用）
- POST /api/tasks                  创建任务：保存上传图片 → 触发 TaskManager 执行 → 返回 task_id
- GET  /api/tasks                  历史任务列表（扫 output/）
- GET  /api/tasks/{task_id}        任务详情
- GET  /api/files/{task_id}/{name} 受限静态文件下载（白名单）
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from photo_agent.config import get_settings
from photo_agent.planner.style_library import StyleLibrary
from photo_agent.utils.logging import get_logger
from photo_agent.webui.schemas import (
    CreateTaskResp,
    StyleBrief,
    TaskBrief,
    TaskDetail,
)
from photo_agent.webui.task_manager import get_task_manager

log = get_logger(__name__)

router = APIRouter()

_ALLOWED_FILES = {
    "edited": "_edited.jpg",   # 拼前缀：<stem>_edited.jpg
    "compare": "compare.jpg",
    "recipe": "recipe.json",
    "xmp": ".xmp",             # 拼前缀：<stem>.xmp
    "report": "report.md",
    "original": ".original",   # 占位：原图通过 task_manager 记录的 source 路径单独提供
}


# ---------------- styles ----------------


@router.get("/styles", response_model=list[StyleBrief])
def list_styles() -> list[StyleBrief]:
    lib = StyleLibrary()
    return [
        StyleBrief(
            name=e.name,
            display_name=e.display_name,
            aliases=e.aliases,
            description=e.description,
        )
        for e in lib.list_styles()
    ]


# ---------------- tasks ----------------


@router.post("/tasks", response_model=CreateTaskResp, status_code=201)
async def create_task(
    image: Annotated[UploadFile, File(description="JPG 图片")],
    style: Annotated[str, Form(description="风格意图，如 '日系胶片感'")],
    use_vlm: Annotated[bool, Form()] = True,
) -> CreateTaskResp:
    if not image.filename:
        raise HTTPException(status_code=400, detail="缺少文件名")
    if not image.filename.lower().endswith((".jpg", ".jpeg")):
        raise HTTPException(status_code=400, detail="仅支持 JPG")

    s = get_settings()
    stem = Path(image.filename).stem
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    task_id = f"{stem}_{ts}"
    out_dir = (s.output_dir / task_id).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # 保存上传原图
    saved_image = out_dir / f"{stem}{Path(image.filename).suffix.lower()}"
    with saved_image.open("wb") as f:
        shutil.copyfileobj(image.file, f)
    log.info(f"[WebUI] 上传图片已保存: {saved_image}")

    tm = get_task_manager()
    await tm.submit(
        task_id=task_id,
        image_path=saved_image,
        style=style,
        use_vlm=use_vlm,
        output_dir=out_dir,
    )

    return CreateTaskResp(task_id=task_id, output_dir=str(out_dir))


@router.get("/tasks", response_model=list[TaskBrief])
def list_tasks() -> list[TaskBrief]:
    tm = get_task_manager()
    return tm.list_history()


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def get_task(task_id: str) -> TaskDetail:
    tm = get_task_manager()
    detail = tm.get_detail(task_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    return detail


# ---------------- files ----------------


@router.get("/files/{task_id}/{filename}")
def get_file(task_id: str, filename: str) -> FileResponse:
    """受限静态文件下载：仅允许任务输出目录内的具体文件。"""
    if ".." in task_id or "/" in task_id or "\\" in task_id:
        raise HTTPException(status_code=400, detail="非法 task_id")
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="非法 filename")

    s = get_settings()
    target = (s.output_dir / task_id / filename).resolve()
    out_root = s.output_dir.resolve()
    if not str(target).startswith(str(out_root)):
        raise HTTPException(status_code=400, detail="路径越界")
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"文件不存在: {filename}")

    return FileResponse(target)
