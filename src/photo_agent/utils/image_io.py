"""图像 IO 与精度转换：保留 EXIF，统一 float32 中间精度。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image


def read_image(path: str | Path) -> tuple[np.ndarray, dict]:
    """读取图像为 float32 RGB（0-1）并提取 EXIF。

    Returns:
        (img_float32, exif_dict)
    """
    p = Path(path)
    with Image.open(p) as im:
        exif = _extract_exif(im)
        rgb = im.convert("RGB")
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
    return arr, exif


def write_image(
    path: str | Path,
    img: np.ndarray,
    quality: int = 95,
) -> None:
    """写入 float32 RGB 图像为 JPG。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    arr = float_to_uint8(img)
    Image.fromarray(arr, mode="RGB").save(p, quality=quality, subsampling=0)


def float_to_uint8(img: np.ndarray) -> np.ndarray:
    """float32 (0-1) → uint8 (0-255)，做裁切防溢出。"""
    return np.clip(img * 255.0, 0, 255).astype(np.uint8)


def uint8_to_float(img: np.ndarray) -> np.ndarray:
    """uint8 → float32 (0-1)。"""
    return img.astype(np.float32) / 255.0


def _extract_exif(im: Image.Image) -> dict:
    """提取 EXIF 关键字段为字典。容错：缺字段时不抛异常。"""
    out: dict = {}
    try:
        exif = im.getexif()
        if not exif:
            return out
        # PIL 的 ExifTags 映射
        from PIL.ExifTags import TAGS

        for tag_id, value in exif.items():
            tag = TAGS.get(tag_id, str(tag_id))
            out[tag] = value
    except Exception:
        # EXIF 解析不应阻塞主流程
        return out
    return out
