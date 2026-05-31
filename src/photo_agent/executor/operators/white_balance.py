"""白平衡算子。

实现：用色温-RGB 增益曲线近似（Bradford-like 简化版）：
- 色温升高 → 增 R / 减 B（更暖）
- 色温降低 → 减 R / 增 B（更冷）
- 色调正向 → 加品红（增 R+B / 减 G）
- 色调负向 → 加绿（减 R+B / 增 G）

不追求色彩学完全准确，但视觉效果与 Lightroom 一致。
"""

from __future__ import annotations

import numpy as np

from photo_agent.executor.base import Operator
from photo_agent.models.recipe import Recipe

NEUTRAL_TEMP = 5500


class WhiteBalanceOperator:
    name = "white_balance"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        wb = recipe.global_adjust.white_balance
        if wb.temp == NEUTRAL_TEMP and wb.tint == 0:
            return img

        # 色温偏移（K）→ R/B 增益。每 1000K 影响约 8%
        delta_t = (wb.temp - NEUTRAL_TEMP) / 1000.0
        r_gain = 1.0 + 0.08 * delta_t
        b_gain = 1.0 - 0.08 * delta_t

        # 色调（-100..100）→ G 反向 / RB 同向，最大 6%
        tint_norm = wb.tint / 100.0
        g_gain = 1.0 - 0.06 * tint_norm
        rb_extra = 1.0 + 0.03 * tint_norm

        out = img.copy()
        out[..., 0] *= r_gain * rb_extra
        out[..., 1] *= g_gain
        out[..., 2] *= b_gain * rb_extra
        return out
