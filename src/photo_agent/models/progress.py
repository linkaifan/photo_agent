"""Pipeline 进度事件模型。

Pipeline 4 步：analyzer / planner / executor / reporter。
每步会 emit 一个 start，紧接着 done（含耗时）。失败时 emit error。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Stage = Literal["analyzer", "planner", "executor", "reporter"]
Status = Literal["start", "done", "error"]


class ProgressEvent(BaseModel):
    """Pipeline 单步进度事件。"""

    stage: Stage
    status: Status
    duration_ms: int | None = None
    message: str | None = None
