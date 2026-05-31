"""perception · 视觉模型层（可插拔）

业务侧只 import `PerceptionEngine`，对底层模型（InsightFace / BiSeNet / ...）零感知。

使用：
    from photo_agent.perception import PerceptionEngine
    engine = PerceptionEngine.from_config("config/models.yaml")
    faces = engine.detect_faces(img)

新增模型四步法见 `perception/README.md`。
"""

from __future__ import annotations

# 触发各能力子包的 import，让实现类完成 @register 注册
from . import face_detection  # noqa: F401
from .core.engine import PerceptionEngine
from .core.registry import ModelRegistry
from .core.types import FaceInfo, ModelsConfig, PerceptionResult

__all__ = [
    "PerceptionEngine",
    "ModelRegistry",
    "FaceInfo",
    "ModelsConfig",
    "PerceptionResult",
]
