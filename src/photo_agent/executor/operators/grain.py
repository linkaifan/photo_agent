"""颗粒算子：模拟胶片颗粒。

实现：在亮度通道叠加可控尺寸的高斯噪声。
"""

from __future__ import annotations

import cv2
import numpy as np

from photo_agent.executor.base import Operator
from photo_agent.models.recipe import Recipe


class GrainOperator:
    name = "grain"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        gr = recipe.style.grain
        if gr.amount <= 0:
            return img

        h, w = img.shape[:2]
        # 用 size 控制颗粒尺度：尺寸越大，噪声生成在更小尺度然后放大，看起来更粗
        scale = max(gr.size, 1) / 25.0
        small_h = max(int(h / scale), 8)
        small_w = max(int(w / scale), 8)

        rng = np.random.default_rng(seed=42)  # 固定种子，跑两次结果一致
        noise_small = rng.standard_normal((small_h, small_w), dtype=np.float32)
        noise = cv2.resize(noise_small, (w, h), interpolation=cv2.INTER_LINEAR)

        # 强度：amount 100 时 ±0.05 亮度抖动
        strength = gr.amount / 100.0 * 0.05
        # 颗粒主要影响中间调，避免污染纯黑/纯白
        luma = 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]
        weight = 4.0 * luma * (1.0 - luma)  # 0..1，中间调权重最大
        noise2 = (noise * strength * weight)[..., None]

        return img + noise2
