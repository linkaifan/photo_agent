"""Diagnosis：VLM 诊断结果与客观指标。"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Severity = Literal["low", "medium", "high"]


class ImageIssue(BaseModel):
    """单条问题。"""

    type: str = Field(description="问题类型，如 white_balance / highlight_clip / skin_tone")
    severity: Severity = "medium"
    description: str = Field(description="人话描述，给报告用")
    hint: Optional[str] = Field(default=None, description="给 Planner 的修正方向，自由文本")


class ObjectiveMetrics(BaseModel):
    """CV 客观指标（不需要 VLM）。"""

    highlight_clip_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    shadow_clip_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    color_overflow_ratio: float = Field(default=0.0, ge=0.0, le=1.0)
    mean_rgb: tuple[float, float, float] = (0.5, 0.5, 0.5)
    wb_drift: float = Field(default=0.0, description="灰世界假设下的白平衡偏差比例")
    contrast_std: float = Field(default=0.0, description="直方图标准差，反映对比度")


class Diagnosis(BaseModel):
    """完整诊断：客观指标 + VLM 主观判断 + EXIF 摘要。

    这是 Planner 生成 Recipe 的唯一输入。
    """

    source: str = ""
    scene: str = Field(default="general", description="场景标签：portrait/landscape/street/...")
    subject: str = Field(default="", description="主体描述（VLM）")
    lighting: str = Field(default="", description="光线条件（VLM）")
    mood: str = Field(default="", description="氛围描述（VLM）")
    issues: list[ImageIssue] = Field(default_factory=list)
    metrics: ObjectiveMetrics = Field(default_factory=ObjectiveMetrics)
    exif: dict = Field(default_factory=dict)

    # 元信息
    vlm_used: bool = False
    vlm_fallback_reason: Optional[str] = None


def neutral_diagnosis(source: str, exif: dict, metrics: ObjectiveMetrics) -> Diagnosis:
    """VLM 不可用时的中性诊断（降级保底）。"""
    return Diagnosis(
        source=source,
        scene="general",
        subject="（VLM 不可用，未识别主体）",
        lighting="（未知）",
        mood="（未知）",
        issues=[],
        metrics=metrics,
        exif=exif,
        vlm_used=False,
        vlm_fallback_reason="VLM 不可用，使用中性诊断",
    )
