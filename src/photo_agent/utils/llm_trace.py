"""LLM 调用落盘：以 JSON Lines 形式记录每次大模型请求/响应。

设计：
- 用 contextvars 绑定"当前输出目录"，避免到处传参
- pipeline 入口绑定一次，qwen_adapter 调用时直接 append
- 失败不影响主流程（落盘异常只 warn）

文件结构（每行一条 JSON）：
{
  "ts": "2026-05-30T12:25:00.123",
  "stage": "vlm.diagnose",
  "model": "Qwen3.5-9B",
  "duration_ms": 14823,
  "request": {...},     # 脱敏后的请求体
  "response": {...},    # 完整响应（含 usage、思考内容等）
  "error": null
}
"""

from __future__ import annotations

import json
import time
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any

from photo_agent.utils.logging import get_logger

log = get_logger(__name__)

_current_log_path: ContextVar[Path | None] = ContextVar("_current_llm_log_path", default=None)


def bind_output_dir(out_dir: Path | str) -> None:
    """绑定当前请求的输出目录；后续 record() 会写到 out_dir/llm.jsonl。"""
    p = Path(out_dir) / "llm.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    _current_log_path.set(p)


def unbind() -> None:
    """解除绑定（一次跑完后清理）。"""
    _current_log_path.set(None)


def _redact_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """OpenAI 协议的 messages 里，图片是巨长的 base64，落盘要截断。"""
    redacted: list[dict[str, Any]] = []
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            new_parts = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    url = (part.get("image_url") or {}).get("url", "")
                    head = url[:60]
                    new_parts.append(
                        {
                            "type": "image_url",
                            "image_url": {"url": f"{head}...<base64 omitted, total {len(url)} chars>"},
                        }
                    )
                else:
                    new_parts.append(part)
            redacted.append({**m, "content": new_parts})
        else:
            redacted.append(m)
    return redacted


def record(
    *,
    stage: str,
    model: str,
    request_kwargs: dict[str, Any],
    response: Any | None = None,
    error: BaseException | None = None,
    duration_ms: int | None = None,
) -> None:
    """追加一条记录。无绑定时静默跳过。"""
    path = _current_log_path.get()
    if path is None:
        return

    # 请求体脱敏（图片 base64）
    req = dict(request_kwargs)
    if "messages" in req and isinstance(req["messages"], list):
        req["messages"] = _redact_messages(req["messages"])

    # 响应序列化（OpenAI SDK 对象 → dict）
    resp_dict: Any = None
    if response is not None:
        try:
            # pydantic v2 / openai>=1.x
            resp_dict = response.model_dump() if hasattr(response, "model_dump") else dict(response)
        except Exception:
            resp_dict = str(response)

    entry = {
        "ts": datetime.now().isoformat(timespec="milliseconds"),
        "stage": stage,
        "model": model,
        "duration_ms": duration_ms,
        "request": req,
        "response": resp_dict,
        "error": None if error is None else f"{type(error).__name__}: {error}",
    }

    try:
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception as e:  # noqa: BLE001
        log.warning(f"[LLMTrace] 落盘失败（不影响主流程）: {e}")


class Timer:
    """简易计时器：with Timer() as t: ... ; t.ms"""

    def __enter__(self) -> "Timer":
        self._t0 = time.perf_counter()
        self.ms = 0
        return self

    def __exit__(self, *_: Any) -> None:
        self.ms = int((time.perf_counter() - self._t0) * 1000)
