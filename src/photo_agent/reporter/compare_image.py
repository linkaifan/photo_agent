"""前后对比图：左原图 / 中间分隔线 / 右成片。

为控制文件大小，会按需缩放到 max_width。
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from photo_agent.utils.image_io import float_to_uint8


def make_compare(
    before: np.ndarray,
    after: np.ndarray,
    out_path: str | Path,
    max_width: int = 2400,
    label: bool = True,
) -> None:
    """生成 before|after 对比图并写入 out_path。"""
    if before.shape != after.shape:
        raise ValueError(f"shape mismatch: {before.shape} vs {after.shape}")

    h, w = before.shape[:2]
    # 等比缩放
    target_w = min(max_width // 2, w)
    if target_w != w:
        scale = target_w / w
        new_size = (target_w, int(h * scale))
        before_r = cv2.resize(float_to_uint8(before), new_size, interpolation=cv2.INTER_AREA)
        after_r = cv2.resize(float_to_uint8(after), new_size, interpolation=cv2.INTER_AREA)
    else:
        before_r = float_to_uint8(before)
        after_r = float_to_uint8(after)

    # 中间 6px 白色分隔
    sep = np.full((before_r.shape[0], 6, 3), 255, dtype=np.uint8)
    canvas = np.concatenate([before_r, sep, after_r], axis=1)

    if label:
        canvas = _add_labels(canvas, before_r.shape[1], sep.shape[1])

    # OpenCV 写 BGR
    bgr = cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR)
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_p), bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])


def _add_labels(canvas: np.ndarray, left_w: int, sep_w: int) -> np.ndarray:
    """在左上角和右上角加 BEFORE / AFTER 文字（带半透明黑底）。"""
    out = canvas.copy()
    h = out.shape[0]
    box_h = max(int(h * 0.04), 28)
    box_w = max(int(left_w * 0.18), 110)
    # 半透明
    overlay = out.copy()
    cv2.rectangle(overlay, (10, 10), (10 + box_w, 10 + box_h), (0, 0, 0), -1)
    right_x = left_w + sep_w + 10
    cv2.rectangle(overlay, (right_x, 10), (right_x + box_w, 10 + box_h), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, out, 0.45, 0, out)

    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = box_h / 38.0
    cv2.putText(out, "BEFORE", (20, 10 + int(box_h * 0.7)), font, scale, (255, 255, 255), 2)
    cv2.putText(out, "AFTER", (right_x + 10, 10 + int(box_h * 0.7)), font, scale, (255, 255, 255), 2)
    return out
