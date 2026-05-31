"""色彩空间转换封装（RGB ↔ HSV / LAB），统一 float32 0-1 输入输出。

为什么要封装：OpenCV 的色彩空间转换对 float32 与 uint8 的范围处理不同
（float HSV 的 H 在 [0, 360)，S/V 在 [0, 1]；uint8 HSV 的 H 在 [0, 180)），
统一用 float32 0-1 输入避免业务层踩坑。
"""

from __future__ import annotations

import cv2
import numpy as np


def rgb_to_hsv(rgb: np.ndarray) -> np.ndarray:
    """RGB(0-1, float32) → HSV(H:0-360, S:0-1, V:0-1)。"""
    return cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2HSV)


def hsv_to_rgb(hsv: np.ndarray) -> np.ndarray:
    """HSV(H:0-360, S:0-1, V:0-1) → RGB(0-1, float32)。"""
    return cv2.cvtColor(hsv.astype(np.float32), cv2.COLOR_HSV2RGB)


def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """RGB(0-1) → LAB(L:0-100, a/b:-128~127)。"""
    return cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2LAB)


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    """LAB → RGB(0-1)。"""
    return cv2.cvtColor(lab.astype(np.float32), cv2.COLOR_LAB2RGB)


def rgb_to_gray(rgb: np.ndarray) -> np.ndarray:
    """RGB(0-1) → 灰度 (0-1)。"""
    return cv2.cvtColor(rgb.astype(np.float32), cv2.COLOR_RGB2GRAY)
