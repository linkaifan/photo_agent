"""Markdown 诊断报告生成。

输出包含：
- 概览（图片名、风格、用户意图）
- VLM 诊断（场景/主体/光线/氛围/issues）
- 客观指标
- 应用的 Recipe（关键字段）
- 自愈记录
- Lightroom 步骤（人话版，方便手动复现）
"""

from __future__ import annotations

from pathlib import Path

from photo_agent.models.diagnosis import Diagnosis
from photo_agent.models.recipe import Recipe


def write_markdown(
    path: str | Path,
    *,
    diagnosis: Diagnosis,
    recipe: Recipe,
) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(_render(diagnosis, recipe), encoding="utf-8")


def _render(d: Diagnosis, r: Recipe) -> str:
    lines: list[str] = []
    lines.append(f"# 修图报告：{Path(r.source).name}\n")

    # ----- 概览 -----
    lines.append("## 概览\n")
    lines.append(f"- **风格**：{r.meta.style_name or '未指定'}")
    lines.append(f"- **用户意图**：{r.meta.user_intent or '（无）'}")
    lines.append(f"- **场景**：{r.scene or '（未识别）'}")
    lines.append(f"- **VLM**：{'已使用' if r.meta.vlm_used else '降级（未使用）'}")
    if not r.meta.vlm_used and r.meta.vlm_fallback_reason:
        lines.append(f"  - 降级原因：`{r.meta.vlm_fallback_reason}`")
    lines.append(f"- **自愈次数**：{r.meta.heal_iterations}")
    lines.append("")

    # ----- VLM 诊断 -----
    lines.append("## VLM 诊断\n")
    if r.meta.vlm_used:
        lines.append(f"- 主体：{d.subject or '（无）'}")
        lines.append(f"- 光线：{d.lighting or '（无）'}")
        lines.append(f"- 氛围：{d.mood or '（无）'}")
    else:
        lines.append("> ⚠️ **VLM 不可用，使用降级策略，未做主观诊断**")

    if d.issues:
        lines.append("\n### 问题清单\n")
        lines.append("| # | 类型 | 严重度 | 描述 | 建议方向 |")
        lines.append("|---|------|--------|------|---------|")
        for i, iss in enumerate(d.issues, 1):
            lines.append(f"| {i} | `{iss.type}` | {iss.severity} | {iss.description} | {iss.hint or '（无）'} |")
    lines.append("")

    # ----- 客观指标 -----
    m = d.metrics
    lines.append("## 客观指标\n")
    lines.append(f"- 高光裁切率：{m.highlight_clip_ratio:.3%}")
    lines.append(f"- 阴影裁切率：{m.shadow_clip_ratio:.3%}")
    lines.append(f"- 单通道溢出率：{m.color_overflow_ratio:.3%}")
    rgb = m.mean_rgb
    lines.append(f"- 全图 RGB 均值：R={rgb[0]:.3f}, G={rgb[1]:.3f}, B={rgb[2]:.3f}")
    lines.append(f"- 白平衡偏差：{m.wb_drift:.3f}")
    lines.append(f"- 对比度（直方图标准差）：{m.contrast_std:.3f}")
    lines.append("")

    # ----- 应用的 Recipe -----
    g = r.global_adjust
    lines.append("## 应用的修图配方\n")
    lines.append("**全局调整：**\n")
    lines.append(f"- 色温 / 色调：{g.white_balance.temp}K / {g.white_balance.tint:+d}")
    lines.append(f"- 曝光：{g.exposure:+.2f} EV，对比：{g.contrast:+d}")
    lines.append(f"- 高光：{g.highlights:+d}，阴影：{g.shadows:+d}")
    lines.append(f"- 白色：{g.whites:+d}，黑色：{g.blacks:+d}")
    lines.append(f"- 清晰度：{g.clarity:+d}，自然饱和：{g.vibrance:+d}，饱和度：{g.saturation:+d}")
    lines.append("")

    lines.append("**HSL 8 色域（hue / sat / lum）：**\n")
    lines.append("| 色域 | hue | sat | lum |")
    lines.append("|------|-----|-----|-----|")
    for ch in ("red", "orange", "yellow", "green", "aqua", "blue", "purple", "magenta"):
        c = getattr(r.hsl, ch)
        if c.hue or c.sat or c.lum:
            lines.append(f"| {ch} | {c.hue:+d} | {c.sat:+d} | {c.lum:+d} |")
    lines.append("")

    if r.style.lut or r.style.grain.amount or r.style.vignette:
        lines.append("**风格化：**\n")
        if r.style.lut:
            lines.append(f"- LUT：`{r.style.lut}`（强度 {r.style.lut_strength:.0%}）")
        if r.style.grain.amount:
            lines.append(f"- 颗粒：数量 {r.style.grain.amount}，大小 {r.style.grain.size}")
        if r.style.vignette:
            lines.append(f"- 暗角：{r.style.vignette:+d}")
        lines.append("")

    # ----- 自愈记录 -----
    if r.meta.heal_log:
        lines.append("## 自愈记录\n")
        lines.append("```")
        for line in r.meta.heal_log:
            lines.append(line)
        lines.append("```\n")

    # ----- Lightroom 步骤 -----
    lines.append("## Lightroom 操作步骤（手动复现）\n")
    lines.append("```")
    lines.append(f"基础面板：色温 {g.white_balance.temp}, 色调 {g.white_balance.tint:+d}")
    lines.append(f"         曝光 {g.exposure:+.2f}, 对比 {g.contrast:+d}")
    lines.append(f"         高光 {g.highlights:+d}, 阴影 {g.shadows:+d}")
    lines.append(f"         白色 {g.whites:+d}, 黑色 {g.blacks:+d}")
    lines.append(f"         清晰度 {g.clarity:+d}, 自然饱和 {g.vibrance:+d}, 饱和度 {g.saturation:+d}")
    for ch in ("red", "orange", "yellow", "green", "aqua", "blue", "purple", "magenta"):
        c = getattr(r.hsl, ch)
        if c.hue or c.sat or c.lum:
            lines.append(f"HSL {ch:<7s} 色相 {c.hue:+d} / 饱和 {c.sat:+d} / 明度 {c.lum:+d}")
    if r.style.grain.amount:
        lines.append(f"效果：颗粒 数量 {r.style.grain.amount} / 大小 {r.style.grain.size}")
    if r.style.vignette:
        lines.append(f"效果：暗角 {r.style.vignette:+d}")
    lines.append("```")
    lines.append("")
    lines.append("> 也可以直接将本目录下的 `.xmp` 文件拖入 Lightroom 应用。")

    return "\n".join(lines)
