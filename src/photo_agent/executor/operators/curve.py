"""曲线算子：用控制点列表生成 256 长度 LUT，cv2.LUT 应用。

控制点列表为空 = 不处理。
"""

from __future__ import annotations

import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator

from photo_agent.executor.base import Operator
from photo_agent.models.recipe import CurveAdjust, Recipe
from photo_agent.utils.image_io import float_to_uint8, uint8_to_float


class CurveOperator:
    name = "curve"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        c = recipe.curve
        if not (c.rgb or c.red or c.green or c.blue):
            return img

        # 转 uint8 应用 LUT 后再转回（cv2.LUT 仅支持 uint8）
        u8 = float_to_uint8(img)

        if c.rgb:
            lut_rgb = _build_lut(c.rgb)
            u8 = cv2.LUT(u8, lut_rgb)

        # 通道单独
        for idx, pts in enumerate([c.red, c.green, c.blue]):
            if not pts:
                continue
            lut_ch = _build_lut(pts)
            u8[..., idx] = cv2.LUT(u8[..., idx], lut_ch)

        return uint8_to_float(u8)


def _build_lut(points: list[tuple[int, int]]) -> np.ndarray:
    """从控制点构造 256 长度 LUT。至少 2 个点。"""
    if len(points) < 2:
        return np.arange(256, dtype=np.uint8)
    pts = sorted(points, key=lambda p: p[0])
    xs = np.array([p[0] for p in pts], dtype=np.float32)
    ys = np.array([p[1] for p in pts], dtype=np.float32)
    # 端点扩展
    if xs[0] > 0:
        xs = np.concatenate([[0], xs])
        ys = np.concatenate([[ys[0]], ys])
    if xs[-1] < 255:
        xs = np.concatenate([xs, [255]])
        ys = np.concatenate([ys, [ys[-1]]])
    interp = PchipInterpolator(xs, ys)
    grid = np.arange(256, dtype=np.float32)
    out = interp(grid)
    return np.clip(out, 0, 255).astype(np.uint8)
