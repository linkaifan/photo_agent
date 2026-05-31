"""Web UI 接口的 Pydantic schema：请求与响应模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# ---------------- Styles ----------------


class StyleBrief(BaseModel):
    name: str
    display_name: str
    aliases: list[str] = []
    description: str = ""


# ---------------- Tasks ----------------


class CreateTaskResp(BaseModel):
    task_id: str
    output_dir: str


TaskStatus = Literal["pending", "running", "done", "error"]
StageStatus = Literal["pending", "running", "done", "error"]


class StageState(BaseModel):
    """4 步中的某一步在前端展示需要的状态。"""

    stage: str
    status: StageStatus = "pending"
    duration_ms: int | None = None
    message: str | None = None


class TaskBrief(BaseModel):
    """历史任务列表用。"""

    task_id: str
    image_name: str
    style: str | None = None
    status: TaskStatus
    created_at: str
    output_dir: str
    has_edited: bool = False
    has_compare: bool = False


class TaskDetail(BaseModel):
    """任务详情：含 stages 与文件清单。任务运行中可被多次拉取。"""

    task_id: str
    image_name: str
    style: str | None = None
    status: TaskStatus
    created_at: str
    output_dir: str
    stages: list[StageState] = Field(default_factory=list)
    files: dict[str, str | None] = Field(default_factory=dict)  # key -> /api/files/{id}/{name}
    error: str | None = None
    recipe: dict[str, Any] | None = None


# ---------------- SSE ----------------


class SseProgress(BaseModel):
    stage: str
    status: str
    duration_ms: int | None = None
    message: str | None = None


class SseDone(BaseModel):
    task_id: str
    output_dir: str


class SseError(BaseModel):
    task_id: str
    error: str
