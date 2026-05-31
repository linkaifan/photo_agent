"""EXIF 摘要：从 PIL EXIF dict 提取摄影参数关键字段。

注意：PIL 返回的 EXIF 字段名不统一，做一层标准化映射。
"""

from __future__ import annotations

from typing import Any


# 关心的字段，统一返回 key
_KEYS = [
    "Make", "Model", "LensModel",
    "ISOSpeedRatings", "FNumber", "ExposureTime", "FocalLength",
    "DateTime", "Orientation",
]


def summarize_exif(exif: dict[str, Any]) -> dict[str, Any]:
    """提取关心的 EXIF 字段，做轻量类型转换。"""
    out: dict[str, Any] = {}
    for k in _KEYS:
        if k in exif:
            v = exif[k]
            # PIL 的 IFDRational 直接 str 会丢精度，但用 float 也够
            try:
                if hasattr(v, "numerator") and hasattr(v, "denominator"):
                    if v.denominator:
                        v = float(v)  # type: ignore[assignment]
            except Exception:
                pass
            out[k] = v
    return out
