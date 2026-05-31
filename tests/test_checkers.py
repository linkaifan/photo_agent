"""Checker 单测：构造特定图像验证阈值与 patch 生成。"""

from __future__ import annotations

import numpy as np

from photo_agent.checker.checkers.color_overflow import ColorOverflowChecker
from photo_agent.checker.checkers.highlight_clip import HighlightClipChecker
from photo_agent.checker.checkers.shadow_clip import ShadowClipChecker
from photo_agent.checker.checkers.white_balance_drift import WhiteBalanceDriftChecker
from photo_agent.models.recipe import GlobalAdjust, Recipe


def test_highlight_clip_passes_for_normal_image():
    img = np.full((64, 64, 3), 0.5, dtype=np.float32)
    r = Recipe()
    res = HighlightClipChecker().check(img, r)
    assert res.passed is True


def test_highlight_clip_fails_for_blown_image():
    """50% 像素全 1.0 → 高光裁切 50%，必超 2% 阈值。"""
    img = np.full((64, 64, 3), 0.5, dtype=np.float32)
    img[:32, :, :] = 1.0
    r = Recipe(global_adjust=GlobalAdjust(highlights=0))
    res = HighlightClipChecker().check(img, r)
    assert res.passed is False
    assert res.patch is not None
    assert "global_adjust.highlights" in res.patch.updates
    assert res.patch.updates["global_adjust.highlights"] == -10


def test_shadow_clip_fails_for_crushed_image():
    img = np.full((64, 64, 3), 0.5, dtype=np.float32)
    img[:32, :, :] = 0.0
    r = Recipe()
    res = ShadowClipChecker().check(img, r)
    assert res.passed is False
    assert res.patch.updates["global_adjust.shadows"] == 10


def test_color_overflow_detects_red_saturation():
    """全图红通道饱和、其他通道一般 → 单通道溢出 100%。"""
    img = np.full((64, 64, 3), 0.5, dtype=np.float32)
    img[..., 0] = 1.0
    r = Recipe()
    res = ColorOverflowChecker().check(img, r)
    assert res.passed is False
    assert res.patch.updates["global_adjust.saturation"] == -5


def test_wb_skipped_for_black_white_recipe():
    """saturation=-100 风格应跳过 WB checker，无论图片如何。"""
    img = np.zeros((64, 64, 3), dtype=np.float32)
    img[..., 0] = 0.9  # 极不平衡
    r = Recipe(global_adjust=GlobalAdjust(saturation=-100))
    res = WhiteBalanceDriftChecker().check(img, r)
    assert res.passed is True
    assert "黑白" in res.message
