"""HSL 8 色域算子。

实现思路：
- 在 HSV 空间为每个色域生成软掩膜（高斯式权重，避免色带）
- 在掩膜内调整 H / S / V
- 8 个色域中心 H：red=0/360, orange=30, yellow=60, green=120, aqua=180, blue=240, purple=270, magenta=300

参数语义：
- hue：-100..100 → 实际 ±15° 偏移
- sat：-100..100 → 饱和度 ±100% 增益
- lum：-100..100 → V 通道 ±0.3 增量
"""

from __future__ import annotations

import numpy as np

from photo_agent.executor.base import Operator
from photo_agent.models.recipe import HSLAdjust, HSLChannel, Recipe
from photo_agent.utils.color_space import hsv_to_rgb, rgb_to_hsv


# 8 色域中心 H 与半宽
_CHANNELS: list[tuple[str, float, float]] = [
    ("red",     0.0,   30.0),
    ("orange",  30.0,  20.0),
    ("yellow",  60.0,  20.0),
    ("green",   120.0, 30.0),
    ("aqua",    180.0, 20.0),
    ("blue",    240.0, 30.0),
    ("purple",  270.0, 20.0),
    ("magenta", 300.0, 30.0),
]


class HSLOperator:
    name = "hsl"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        if not _has_any_change(recipe.hsl):
            return img

        hsv = rgb_to_hsv(img)
        h = hsv[..., 0]
        s = hsv[..., 1].copy()
        v = hsv[..., 2].copy()
        new_h = h.copy()

        for ch_name, center, halfwidth in _CHANNELS:
            ch: HSLChannel = getattr(recipe.hsl, ch_name)
            if ch.hue == 0 and ch.sat == 0 and ch.lum == 0:
                continue
            mask = _channel_mask(h, center, halfwidth)
            if mask.max() < 1e-4:
                continue

            # hue：±15° 偏移
            new_h = new_h + mask * (ch.hue / 100.0 * 15.0)

            # sat：在 mask 内做相对调整
            if ch.sat != 0:
                s = s + mask * (ch.sat / 100.0) * s  # 相对增益更接近 LR 行为

            # lum：±0.3 增量
            if ch.lum != 0:
                v = v + mask * (ch.lum / 100.0 * 0.3)

        # H 用模 360
        new_h = np.mod(new_h, 360.0)

        out = np.stack(
            [new_h, np.clip(s, 0.0, 1.0), np.clip(v, 0.0, 1.0)],
            axis=-1,
        ).astype(np.float32)
        return hsv_to_rgb(out)


def _channel_mask(h: np.ndarray, center: float, halfwidth: float) -> np.ndarray:
    """色域软掩膜：以 center 为均值的"环形高斯"。

    考虑 H 是周期 360 的环形量，距离取最近一圈。
    """
    diff = np.abs(h - center)
    diff = np.minimum(diff, 360.0 - diff)
    sigma = halfwidth  # σ 即半宽，掩膜在 ±2σ 处接近 0
    mask = np.exp(-(diff * diff) / (2.0 * sigma * sigma))
    return mask.astype(np.float32)


def _has_any_change(hsl: HSLAdjust) -> bool:
    for ch_name, _, _ in _CHANNELS:
        ch: HSLChannel = getattr(hsl, ch_name)
        if ch.hue or ch.sat or ch.lum:
            return True
    return False
