"""Operator 单测：验证方向性，不验绝对像素值。"""

from __future__ import annotations

import numpy as np

from photo_agent.executor.operators.exposure_tone import ExposureToneOperator
from photo_agent.executor.operators.grain import GrainOperator
from photo_agent.executor.operators.hsl import HSLOperator
from photo_agent.executor.operators.vignette import VignetteOperator
from photo_agent.executor.operators.white_balance import WhiteBalanceOperator
from photo_agent.executor.pipeline import Executor
from photo_agent.models.recipe import (
    GlobalAdjust,
    GrainAdjust,
    HSLChannel,
    Recipe,
    StyleAdjust,
    WhiteBalance,
)


def _gray_image(value: float = 0.5, size: int = 64) -> np.ndarray:
    return np.full((size, size, 3), value, dtype=np.float32)


def test_white_balance_warmer_increases_red():
    img = _gray_image()
    r = Recipe(global_adjust=GlobalAdjust(white_balance=WhiteBalance(temp=6500, tint=0)))
    out = WhiteBalanceOperator().apply(img, r)
    assert out[..., 0].mean() > img[..., 0].mean()
    assert out[..., 2].mean() < img[..., 2].mean()


def test_exposure_increases_brightness():
    img = _gray_image(0.4)
    r = Recipe(global_adjust=GlobalAdjust(exposure=0.5))
    out = ExposureToneOperator().apply(img, r)
    assert out.mean() > img.mean()


def test_hsl_red_lum_decrease_darkens_red_pixels():
    """红色像素：HSL.red.lum=-100 应让红色明显变暗。"""
    img = np.zeros((64, 64, 3), dtype=np.float32)
    img[..., 0] = 0.9  # 纯红
    r = Recipe()
    r.hsl.red = HSLChannel(hue=0, sat=0, lum=-80)
    out = HSLOperator().apply(img, r)
    # 红通道应该被压低
    assert out[..., 0].mean() < img[..., 0].mean()


def test_vignette_negative_darkens_corners():
    """暗角 -100 应让四角变暗，中心几乎不变。"""
    img = _gray_image(0.7, size=128)
    r = Recipe(style=StyleAdjust(vignette=-100))
    out = VignetteOperator().apply(img, r)
    center = out[60:68, 60:68].mean()
    corner = out[:8, :8].mean()
    assert corner < center


def test_grain_zero_amount_is_noop():
    img = _gray_image()
    r = Recipe(style=StyleAdjust(grain=GrainAdjust(amount=0)))
    out = GrainOperator().apply(img, r)
    assert np.allclose(out, img)


def test_full_pipeline_keeps_shape_and_range():
    """完整 pipeline 输出 shape 不变，值域裁剪到 [0,1]。"""
    rng = np.random.default_rng(0)
    img = rng.random((128, 128, 3), dtype=np.float32)
    r = Recipe(global_adjust=GlobalAdjust(
        white_balance=WhiteBalance(temp=6000, tint=5),
        exposure=0.2, highlights=-20, shadows=20,
    ))
    out = Executor().run(img, r)
    assert out.shape == img.shape
    assert out.min() >= 0.0
    assert out.max() <= 1.0
