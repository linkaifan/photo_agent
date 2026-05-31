"""客观指标计算（纯 CV，无 VLM）。

输入：float32 RGB (0-1)
输出：ObjectiveMetrics
"""

from __future__ import annotations

import numpy as np

from photo_agent.models.diagnosis import ObjectiveMetrics


# 阈值常量（与 Checker 共用）
HIGHLIGHT_CLIP_THRESHOLD = 250.0 / 255.0  # 像素值高于此判定为高光裁切
SHADOW_CLIP_THRESHOLD = 5.0 / 255.0       # 低于此判定为阴影裁切
SATURATION_OVERFLOW_THRESHOLD = 254.0 / 255.0  # 单通道几乎饱和


def compute_metrics(img: np.ndarray) -> ObjectiveMetrics:
    """计算客观指标。img: (H, W, 3) float32 0-1。"""
    if img.dtype != np.float32:
        img = img.astype(np.float32)

    # 高光裁切：任一通道超过阈值的像素占比
    highlight_mask = (img >= HIGHLIGHT_CLIP_THRESHOLD).any(axis=-1)
    highlight_ratio = float(highlight_mask.mean())

    # 阴影裁切：所有通道都低于阈值的像素占比
    shadow_mask = (img <= SHADOW_CLIP_THRESHOLD).all(axis=-1)
    shadow_ratio = float(shadow_mask.mean())

    # 单通道溢出：单一通道达饱和、但不是全白（避免和高光重叠）
    saturated_per_channel = (img >= SATURATION_OVERFLOW_THRESHOLD)
    not_all_saturated = ~saturated_per_channel.all(axis=-1)
    overflow_mask = saturated_per_channel.any(axis=-1) & not_all_saturated
    overflow_ratio = float(overflow_mask.mean())

    # 全图 RGB 均值
    mean_rgb = img.reshape(-1, 3).mean(axis=0)

    # 白平衡偏差：灰世界假设下，三通道均值应该相等
    # 偏差比例 = max(R,G,B) - min(R,G,B) / max
    mx, mn = float(mean_rgb.max()), float(mean_rgb.min())
    wb_drift = (mx - mn) / mx if mx > 1e-6 else 0.0

    # 对比度：灰度图标准差（粗略反映直方图分布）
    gray = 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]
    contrast_std = float(gray.std())

    return ObjectiveMetrics(
        highlight_clip_ratio=highlight_ratio,
        shadow_clip_ratio=shadow_ratio,
        color_overflow_ratio=overflow_ratio,
        mean_rgb=(float(mean_rgb[0]), float(mean_rgb[1]), float(mean_rgb[2])),
        wb_drift=wb_drift,
        contrast_std=contrast_std,
    )
