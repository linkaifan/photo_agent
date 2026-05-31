"""Executor pipeline：策略链按固定顺序应用所有 Operator。

顺序遵循 Lightroom 行业惯例：
  WB → 曝光/色调 → HSL → 曲线 → LUT → 颗粒 → 暗角

最后统一裁剪到 [0, 1]。
"""

from __future__ import annotations

import numpy as np

from photo_agent.executor.base import Operator
from photo_agent.executor.operators.curve import CurveOperator
from photo_agent.executor.operators.exposure_tone import ExposureToneOperator
from photo_agent.executor.operators.grain import GrainOperator
from photo_agent.executor.operators.hsl import HSLOperator
from photo_agent.executor.operators.lut3d import Lut3DOperator
from photo_agent.executor.operators.vignette import VignetteOperator
from photo_agent.executor.operators.white_balance import WhiteBalanceOperator
from photo_agent.models.recipe import Recipe
from photo_agent.utils.logging import get_logger

log = get_logger(__name__)


def default_pipeline() -> list[Operator]:
    """默认 7 个算子的顺序。"""
    return [
        WhiteBalanceOperator(),
        ExposureToneOperator(),
        HSLOperator(),
        CurveOperator(),
        Lut3DOperator(),
        GrainOperator(),
        VignetteOperator(),
    ]


class Executor:
    """按 Recipe 执行像素操作。"""

    def __init__(self, operators: list[Operator] | None = None) -> None:
        self._operators = operators or default_pipeline()

    def run(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        """img 必须是 float32 RGB (0-1)。返回同 dtype/shape，已裁剪到 [0,1]。"""
        out = img.astype(np.float32, copy=False)
        for op in self._operators:
            log.debug(f"[Executor] {op.name}")
            out = op.apply(out, recipe)
        return np.clip(out, 0.0, 1.0)
