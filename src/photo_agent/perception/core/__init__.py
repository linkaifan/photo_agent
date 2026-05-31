"""perception/core · 框架层（与具体模型无关）"""

from .engine import PerceptionEngine
from .protocols import (
    AestheticScorer,
    Denoiser,
    FaceDetector,
    FaceParser,
    Matter,
    Segmenter,
    Upscaler,
)
from .registry import ModelRegistry, register
from .types import FaceInfo, ModelsConfig, PerceptionResult

__all__ = [
    "PerceptionEngine",
    "ModelRegistry",
    "register",
    "FaceDetector",
    "FaceParser",
    "Matter",
    "Segmenter",
    "Denoiser",
    "Upscaler",
    "AestheticScorer",
    "FaceInfo",
    "PerceptionResult",
    "ModelsConfig",
]
