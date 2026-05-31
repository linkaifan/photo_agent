"""暗角算子：径向衰减蒙版。

vignette 取值 -100..100：
- 负值 → 暗角（边缘变暗）
- 正值 → 亮角（边缘变亮）
"""

from __future__ import annotations

import numpy as np

from photo_agent.executor.base import Operator
from photo_agent.models.recipe import Recipe


class VignetteOperator:
    name = "vignette"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        amount = recipe.style.vignette
        if amount == 0:
            return img

        h, w = img.shape[:2]
        cy, cx = h / 2.0, w / 2.0
        y, x = np.ogrid[:h, :w]
        # 归一化半径（角到中心 = 1）
        r2 = ((y - cy) / cy) ** 2 + ((x - cx) / cx) ** 2
        r = np.sqrt(r2)
        # 软衰减：从中心 0 到边角 1
        falloff = np.clip(r, 0.0, 1.4) / 1.4
        # 强度：amount 100 时边角 ±0.4 亮度
        delta = (amount / 100.0 * 0.4) * (falloff ** 2)
        return img + delta[..., None].astype(np.float32)
