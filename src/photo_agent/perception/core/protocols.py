"""能力协议定义 · 任何视觉模型实现"做什么"的接口契约。

不关心怎么做（哪个网络、CPU/GPU、PyTorch/ONNX），只规定输入输出。
新增能力时，在此文件加一个 Protocol 即可。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import numpy as np

from .types import FaceInfo


@runtime_checkable
class FaceDetector(Protocol):
    """人脸检测 + 关键点 + 年龄性别（可选）。"""

    def detect(self, img: np.ndarray) -> list[FaceInfo]:
        """输入 BGR uint8 图（H×W×3），返回检测到的人脸列表（按置信度降序）。"""
        ...

    def unload(self) -> None:
        """释放显存 / 模型资源。"""
        ...


@runtime_checkable
class FaceParser(Protocol):
    """人脸语义分割（皮肤、嘴唇、眼睛、头发等）。"""

    def parse(
        self, img: np.ndarray, faces: list[FaceInfo]
    ) -> dict[str, np.ndarray]:
        """返回 {'skin': mask, 'lip': mask, 'hair': mask, ...}，mask 为 H×W float32 0-1。"""
        ...

    def unload(self) -> None: ...


@runtime_checkable
class Matter(Protocol):
    """人像抠图。"""

    def matte(self, img: np.ndarray) -> np.ndarray:
        """返回 H×W float32 alpha（1.0 人物，0.0 背景）。"""
        ...

    def unload(self) -> None: ...


@runtime_checkable
class Segmenter(Protocol):
    """通用万物分割（点/框 prompt）。"""

    def segment(
        self, img: np.ndarray, *, points: list[tuple[int, int]] | None = None
    ) -> np.ndarray:
        """返回 H×W bool mask。"""
        ...

    def unload(self) -> None: ...


@runtime_checkable
class Denoiser(Protocol):
    """去噪（输入输出同尺寸、同色彩空间）。"""

    def denoise(self, img: np.ndarray) -> np.ndarray: ...
    def unload(self) -> None: ...


@runtime_checkable
class Upscaler(Protocol):
    """超分。"""

    def upscale(self, img: np.ndarray, scale: int = 2) -> np.ndarray: ...
    def unload(self) -> None: ...


@runtime_checkable
class AestheticScorer(Protocol):
    """美感打分（0-10）。"""

    def score(self, img: np.ndarray) -> float: ...
    def unload(self) -> None: ...
