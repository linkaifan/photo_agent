"""Recipe（修图配方）pydantic 模型。

设计要点：
- 字段名贴近 Lightroom 概念，便于后续映射到 XMP
- 所有数值有范围约束，避免业务错误
- 用嵌套子模型，便于 RecipeBuilder 分模块叠加
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class WhiteBalance(BaseModel):
    """白平衡：色温 K 与色调（绿-品红）。"""

    temp: int = Field(default=5500, ge=2000, le=12000, description="色温（K）")
    tint: int = Field(default=0, ge=-100, le=100, description="色调，正=品红，负=绿")


class GlobalAdjust(BaseModel):
    """全局基础调整。数值范围对齐 Lightroom 习惯。"""

    white_balance: WhiteBalance = Field(default_factory=WhiteBalance)
    exposure: float = Field(default=0.0, ge=-3.0, le=3.0, description="曝光，单位 EV")
    contrast: int = Field(default=0, ge=-100, le=100)
    highlights: int = Field(default=0, ge=-100, le=100)
    shadows: int = Field(default=0, ge=-100, le=100)
    whites: int = Field(default=0, ge=-100, le=100)
    blacks: int = Field(default=0, ge=-100, le=100)
    clarity: int = Field(default=0, ge=-100, le=100)
    vibrance: int = Field(default=0, ge=-100, le=100)
    saturation: int = Field(default=0, ge=-100, le=100)


class HSLChannel(BaseModel):
    """单个色相通道的 HSL 调整。"""

    hue: int = Field(default=0, ge=-100, le=100)
    sat: int = Field(default=0, ge=-100, le=100)
    lum: int = Field(default=0, ge=-100, le=100)


class HSLAdjust(BaseModel):
    """8 色域 HSL（与 Lightroom 一致）。"""

    red: HSLChannel = Field(default_factory=HSLChannel)
    orange: HSLChannel = Field(default_factory=HSLChannel)
    yellow: HSLChannel = Field(default_factory=HSLChannel)
    green: HSLChannel = Field(default_factory=HSLChannel)
    aqua: HSLChannel = Field(default_factory=HSLChannel)
    blue: HSLChannel = Field(default_factory=HSLChannel)
    purple: HSLChannel = Field(default_factory=HSLChannel)
    magenta: HSLChannel = Field(default_factory=HSLChannel)


class CurveAdjust(BaseModel):
    """曲线：以控制点列表表达；空则不应用。

    每个控制点是 (input, output)，范围 0-255。
    """

    rgb: list[tuple[int, int]] = Field(default_factory=list)
    red: list[tuple[int, int]] = Field(default_factory=list)
    green: list[tuple[int, int]] = Field(default_factory=list)
    blue: list[tuple[int, int]] = Field(default_factory=list)


class GrainAdjust(BaseModel):
    amount: int = Field(default=0, ge=0, le=100, description="颗粒强度")
    size: int = Field(default=25, ge=1, le=100, description="颗粒尺寸")


class StyleAdjust(BaseModel):
    """风格化层：LUT、颗粒、暗角。"""

    lut: Optional[str] = Field(default=None, description="LUT 文件相对 luts_dir 的路径")
    lut_strength: float = Field(default=1.0, ge=0.0, le=1.0)
    grain: GrainAdjust = Field(default_factory=GrainAdjust)
    vignette: int = Field(default=0, ge=-100, le=100, description="负=暗角，正=亮角")


class RecipeMeta(BaseModel):
    """Recipe 元信息：用于报告/调试，不影响像素操作。"""

    style_name: Optional[str] = None
    user_intent: Optional[str] = None
    vlm_used: bool = False
    vlm_fallback_reason: Optional[str] = None
    heal_iterations: int = 0
    heal_log: list[str] = Field(default_factory=list)


class Recipe(BaseModel):
    """完整修图配方。"""

    version: str = "0.1"
    source: str = ""
    scene: Optional[str] = None
    global_adjust: GlobalAdjust = Field(default_factory=GlobalAdjust)
    hsl: HSLAdjust = Field(default_factory=HSLAdjust)
    curve: CurveAdjust = Field(default_factory=CurveAdjust)
    style: StyleAdjust = Field(default_factory=StyleAdjust)
    meta: RecipeMeta = Field(default_factory=RecipeMeta)

    def model_copy_deep(self) -> "Recipe":
        """方便自愈循环里的"克隆改一点"操作。"""
        return self.model_copy(deep=True)
