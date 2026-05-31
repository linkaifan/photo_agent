"""Operator 接口（策略模式）与公共工具。

所有算子共同契约：
- 输入：float32 RGB (H, W, 3) 范围 0-1
- 输出：同 shape、同范围（不裁剪超界，由最后 IO 写出时统一 clip）
- 必须无副作用（不修改输入，返回新 ndarray 或同一引用都可，但不能就地改值并返回）
"""

from __future__ import annotations

from typing import Protocol

import numpy as np

from photo_agent.models.recipe import Recipe


class Operator(Protocol):
    """算子统一接口。"""

    name: str

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        """应用算子；若 recipe 中此算子参数为默认值（无效果），应直接返回 img。"""
        ...


def smoothstep(x: np.ndarray, edge0: float, edge1: float) -> np.ndarray:
    """平滑插值（Hermite），用于软掩膜。"""
    t = np.clip((x - edge0) / max(edge1 - edge0, 1e-9), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)
