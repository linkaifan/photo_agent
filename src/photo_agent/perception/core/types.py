"""数据类型 · 跨能力共享的轻量级数据载体。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass
class FaceInfo:
    """单张人脸的检测结果。

    bbox: (x1, y1, x2, y2) int 像素坐标
    kps:  关键点 (N, 2) float，N 通常为 5 或 106
    det_score: 检测置信度 0-1
    age / gender: 可选，未提供则为 None
    """

    bbox: tuple[int, int, int, int]
    kps: np.ndarray
    det_score: float
    age: int | None = None
    gender: str | None = None  # "M" / "F"

    @property
    def width(self) -> int:
        return self.bbox[2] - self.bbox[0]

    @property
    def height(self) -> int:
        return self.bbox[3] - self.bbox[1]


@dataclass
class PerceptionResult:
    """一次完整感知的聚合结果。

    各字段都是 None 表示该能力未启用 / 未运行。
    """

    faces: list[FaceInfo] | None = None
    face_masks: dict[str, np.ndarray] | None = None  # {'skin', 'lip', ...}
    person_alpha: np.ndarray | None = None  # H×W float32
    aesthetic_score: float | None = None
    extra: dict = field(default_factory=dict)


@dataclass
class ModelsConfig:
    """`config/models.yaml` 的解析结果。

    `none` / 空串表示该能力不启用。
    """

    face_detector: str = "insightface"
    face_parser: str = "none"
    matter: str = "none"
    segmenter: str = "none"
    denoiser: str = "none"
    upscaler: str = "none"
    aesthetic: str = "none"

    # 全局开关
    device: str = "auto"  # auto | cuda | cpu
    gpu_memory_min_gb: float = 1.5  # 低于阈值降级 CPU
    warmup_on_start: bool = False
    weights_root: Path = Path("weights")

    @classmethod
    def from_dict(cls, raw: dict) -> "ModelsConfig":
        # 容忍多余字段；缺失字段使用默认值
        kwargs = {}
        for f in ("face_detector", "face_parser", "matter", "segmenter",
                  "denoiser", "upscaler", "aesthetic", "device"):
            if f in raw and raw[f] is not None:
                kwargs[f] = str(raw[f])
        if "gpu_memory_min_gb" in raw:
            kwargs["gpu_memory_min_gb"] = float(raw["gpu_memory_min_gb"])
        if "warmup_on_start" in raw:
            kwargs["warmup_on_start"] = bool(raw["warmup_on_start"])
        if "weights_root" in raw:
            kwargs["weights_root"] = Path(raw["weights_root"])
        return cls(**kwargs)
