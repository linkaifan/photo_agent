"""Analyzer：组合 EXIF + 客观指标 + VLM 主观诊断。

设计：
- 客观指标永远算（纯 CV，0 成本）
- VLM 调用包裹在 try/except，失败走中性诊断
- 输出统一为 Diagnosis 模型
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from photo_agent.analyzer.exif_reader import summarize_exif
from photo_agent.analyzer.histogram import compute_metrics
from photo_agent.models.diagnosis import Diagnosis
from photo_agent.utils.image_io import read_image
from photo_agent.utils.logging import get_logger
from photo_agent.vlm.client import VLMClient

log = get_logger(__name__)


class Analyzer:
    """图像分析器。"""

    def __init__(self, vlm: VLMClient | None) -> None:
        """vlm 可为 None（仅做客观分析）。"""
        self._vlm = vlm

    def analyze(
        self,
        image_path: str | Path,
        user_intent: str,
        preloaded: tuple[np.ndarray, dict] | None = None,
    ) -> tuple[np.ndarray, Diagnosis]:
        """主入口：返回 (原图 ndarray, Diagnosis)。

        preloaded 可选，避免重复 IO（pipeline 已读了图就传进来）。
        """
        path = Path(image_path)
        img, exif_raw = preloaded if preloaded else read_image(path)
        exif = summarize_exif(exif_raw)

        log.info(f"[Analyzer] 计算客观指标 {path.name}")
        metrics = compute_metrics(img)
        log.debug(
            f"[Analyzer] highlight_clip={metrics.highlight_clip_ratio:.3%}, "
            f"shadow_clip={metrics.shadow_clip_ratio:.3%}, "
            f"wb_drift={metrics.wb_drift:.3f}"
        )

        if self._vlm is None:
            log.info("[Analyzer] 未配置 VLM，使用中性诊断")
            from photo_agent.models.diagnosis import neutral_diagnosis

            d = neutral_diagnosis(str(path), exif, metrics)
            d.vlm_fallback_reason = "未配置 VLM 客户端"
            return img, d

        log.info(f"[Analyzer] 调用 VLM 诊断（intent='{user_intent}'）")
        diagnosis = self._vlm.diagnose(
            image_path=path,
            user_intent=user_intent,
            exif=exif,
            metrics=metrics,
        )
        if diagnosis.vlm_used:
            log.info(
                f"[Analyzer] VLM 诊断成功：scene={diagnosis.scene}, "
                f"issues={len(diagnosis.issues)}"
            )
        else:
            log.warning(
                f"[Analyzer] VLM 降级，原因：{diagnosis.vlm_fallback_reason}"
            )
        return img, diagnosis
