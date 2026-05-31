"""曝光与色调算子：exposure / contrast / highlights / shadows / whites / blacks / clarity / vibrance / saturation。

实现思路：
- exposure：线性乘 2^EV
- contrast：围绕 0.5 中点扩展/压缩（参数化曲线）
- highlights/shadows/whites/blacks：基于亮度的软掩膜分区调整
- clarity：USM（unsharp mask）局部对比
- vibrance：智能饱和（避开高饱和与肤色）
- saturation：HSV 全局饱和
"""

from __future__ import annotations

import cv2
import numpy as np

from photo_agent.executor.base import Operator, smoothstep
from photo_agent.models.recipe import Recipe
from photo_agent.utils.color_space import hsv_to_rgb, rgb_to_hsv


class ExposureToneOperator:
    name = "exposure_tone"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        g = recipe.global_adjust
        out = img

        # 1. exposure (EV)
        if g.exposure != 0:
            out = out * (2.0 ** g.exposure)

        # 2. contrast：围绕 0.5 拉伸
        if g.contrast != 0:
            k = 1.0 + g.contrast / 100.0  # -100..100 → 0..2
            out = (out - 0.5) * k + 0.5

        # 3-6. 高光/阴影/白色/黑色：基于亮度软掩膜
        if any([g.highlights, g.shadows, g.whites, g.blacks]):
            out = _apply_tone_zones(out, g.highlights, g.shadows, g.whites, g.blacks)

        # 7. clarity：USM
        if g.clarity != 0:
            out = _apply_clarity(out, g.clarity)

        # 8-9. vibrance / saturation
        if g.vibrance != 0 or g.saturation != 0:
            out = _apply_sat_vib(out, g.saturation, g.vibrance)

        return out


def _apply_tone_zones(
    img: np.ndarray,
    highlights: int,
    shadows: int,
    whites: int,
    blacks: int,
) -> np.ndarray:
    """4 个区位的色调调整。amount in -100..100，每 100 单位约 ±0.15 亮度。"""
    # 用灰度判定区位
    luma = 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]
    luma3 = luma[..., None]

    # 软掩膜：高光 0.55-1.0，白色 0.85-1.0，阴影 0-0.45，黑色 0-0.15
    hl_mask = smoothstep(luma3, 0.55, 1.0)
    wh_mask = smoothstep(luma3, 0.85, 1.0)
    sh_mask = 1.0 - smoothstep(luma3, 0.0, 0.45)
    bl_mask = 1.0 - smoothstep(luma3, 0.0, 0.15)

    out = img.copy()
    out += hl_mask * (highlights / 100.0 * 0.15)
    out += wh_mask * (whites / 100.0 * 0.15)
    out += sh_mask * (shadows / 100.0 * 0.15)
    out += bl_mask * (blacks / 100.0 * 0.15)
    return out


def _apply_clarity(img: np.ndarray, amount: int) -> np.ndarray:
    """USM 局部对比。amount -100..100。"""
    sigma = 30.0
    blurred = cv2.GaussianBlur(img, (0, 0), sigmaX=sigma, sigmaY=sigma)
    strength = amount / 100.0  # -1..1
    return img + (img - blurred) * strength


def _apply_sat_vib(img: np.ndarray, saturation: int, vibrance: int) -> np.ndarray:
    """HSV 域调饱和；vibrance 弱化对高饱和像素的影响。"""
    hsv = rgb_to_hsv(img)
    s = hsv[..., 1].copy()

    if saturation != 0:
        s = s * (1.0 + saturation / 100.0)

    if vibrance != 0:
        # vibrance：当前饱和越低，提升越大；越高几乎不变
        weight = 1.0 - s  # s=0 → weight=1, s=1 → weight=0
        s = s + (vibrance / 100.0) * weight * 0.5

    hsv[..., 1] = np.clip(s, 0.0, 1.0)
    return hsv_to_rgb(hsv)
