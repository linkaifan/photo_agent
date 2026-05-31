"""RecipeBuilder：建造者模式叠加生成 Recipe。

叠加顺序（后者覆盖/微调前者）：
  默认 Recipe → 风格库基线 → 诊断微调 → 用户偏好 patch

关键能力：
- with_style(StyleEntry) — 风格基线
- with_diagnosis(Diagnosis) — 根据 issues 的 hint 自动微调
- with_patch(dict) — 任意路径形式的局部覆盖（如自愈 patch、--warmer 等）
"""

from __future__ import annotations

import re
from typing import Any, Optional

from photo_agent.models.diagnosis import Diagnosis, ImageIssue
from photo_agent.models.recipe import Recipe
from photo_agent.planner.style_library import StyleEntry
from photo_agent.utils.logging import get_logger

log = get_logger(__name__)


class RecipeBuilder:
    """建造者：链式调用，最后 .build() 出 Recipe。"""

    def __init__(self, source: str = "") -> None:
        self._recipe = Recipe(source=source)

    # --------- 链式接口 ---------
    def with_source(self, source: str) -> "RecipeBuilder":
        self._recipe.source = source
        return self

    def with_style(self, style: StyleEntry) -> "RecipeBuilder":
        """叠加风格基线：用 yaml 中 recipe 字典 deep-merge 到当前 Recipe。"""
        if not style.recipe:
            return self
        merged = self._merge_dict(self._recipe.model_dump(by_alias=False), style.recipe)
        self._recipe = Recipe(**merged)
        self._recipe.meta.style_name = style.name
        return self

    def with_diagnosis(self, diagnosis: Diagnosis) -> "RecipeBuilder":
        """根据诊断结果微调：解析 issues 中的 hint，安全叠加。"""
        self._recipe.scene = diagnosis.scene
        self._recipe.meta.user_intent = self._recipe.meta.user_intent  # 保持
        self._recipe.meta.vlm_used = diagnosis.vlm_used
        self._recipe.meta.vlm_fallback_reason = diagnosis.vlm_fallback_reason

        for issue in diagnosis.issues:
            self._apply_issue_hint(issue)
        return self

    def with_patch(self, updates: dict[str, Any]) -> "RecipeBuilder":
        """任意路径覆盖：例如 {'global_adjust.highlights': -10}。"""
        if not updates:
            return self
        d = self._recipe.model_dump(by_alias=False)
        for path, value in updates.items():
            self._set_path(d, path, value)
        self._recipe = Recipe(**d)
        return self

    def with_user_intent(self, intent: str) -> "RecipeBuilder":
        self._recipe.meta.user_intent = intent
        return self

    def build(self) -> Recipe:
        return self._recipe

    # --------- 内部工具 ---------
    @staticmethod
    def _merge_dict(base: dict, override: dict) -> dict:
        """递归合并，override 优先；只替换标量与字典，不合并列表。"""
        out = dict(base)
        for k, v in override.items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                out[k] = RecipeBuilder._merge_dict(out[k], v)
            else:
                out[k] = v
        return out

    @staticmethod
    def _set_path(d: dict, path: str, value: Any) -> None:
        """按点分路径设置嵌套字段；中间节点必须已存在为 dict。"""
        parts = path.split(".")
        cur = d
        for p in parts[:-1]:
            if p not in cur or not isinstance(cur[p], dict):
                log.warning(f"[RecipeBuilder] patch 路径不存在: {path}")
                return
            cur = cur[p]
        cur[parts[-1]] = value

    # --------- hint 解析 ---------
    # 解析自由文本 hint，例如：
    #   "色温 +400, orange.lum +15, highlights -30"
    _HINT_PATTERNS: list[tuple[re.Pattern, str]] = [
        (re.compile(r"色温\s*([+-]?\d+)"),   "global_adjust.white_balance.temp"),
        (re.compile(r"色调\s*([+-]?\d+)"),   "global_adjust.white_balance.tint"),
        (re.compile(r"曝光\s*([+-]?[\d.]+)"), "global_adjust.exposure"),
        (re.compile(r"highlights?\s*([+-]?\d+)", re.I), "global_adjust.highlights"),
        (re.compile(r"shadows?\s*([+-]?\d+)", re.I),    "global_adjust.shadows"),
        (re.compile(r"whites?\s*([+-]?\d+)", re.I),     "global_adjust.whites"),
        (re.compile(r"blacks?\s*([+-]?\d+)", re.I),     "global_adjust.blacks"),
        (re.compile(r"clarity\s*([+-]?\d+)", re.I),     "global_adjust.clarity"),
        (re.compile(r"vibrance\s*([+-]?\d+)", re.I),    "global_adjust.vibrance"),
        (re.compile(r"saturation\s*([+-]?\d+)", re.I),  "global_adjust.saturation"),
        (re.compile(r"contrast\s*([+-]?\d+)", re.I),    "global_adjust.contrast"),
    ]
    # HSL 通道：red/orange/yellow/green/aqua/blue/purple/magenta + .sat/.lum/.hue
    _HSL_PATTERN = re.compile(
        r"\b(red|orange|yellow|green|aqua|blue|purple|magenta)\.(hue|sat|lum)\s*([+-]?\d+)",
        re.I,
    )

    def _apply_issue_hint(self, issue: ImageIssue) -> None:
        """解析 hint，对 Recipe 做相对调整（在已有值上加，不是替换）。"""
        text = issue.hint or ""
        if not text:
            return

        d = self._recipe.model_dump(by_alias=False)
        applied: list[str] = []

        # 普通字段
        for pat, path in self._HINT_PATTERNS:
            m = pat.search(text)
            if m:
                delta = float(m.group(1))
                cur = self._get_path(d, path)
                if cur is None:
                    continue
                # 色温是绝对叠加（+400 表示色温+400）
                # 其他字段也是叠加（这是 Lightroom 风格）
                new_val = self._cap(cur + delta, path)
                self._set_path(d, path, new_val)
                applied.append(f"{path}: {cur} → {new_val}")

        # HSL
        for m in self._HSL_PATTERN.finditer(text):
            channel, prop, delta_str = m.group(1).lower(), m.group(2).lower(), m.group(3)
            delta = float(delta_str)
            path = f"hsl.{channel}.{prop}"
            cur = self._get_path(d, path)
            if cur is None:
                continue
            new_val = self._cap(cur + delta, path)
            self._set_path(d, path, new_val)
            applied.append(f"{path}: {cur} → {new_val}")

        if applied:
            self._recipe = Recipe(**d)
            log.debug(f"[RecipeBuilder] hint='{text}' 应用：{applied}")

    @staticmethod
    def _get_path(d: dict, path: str) -> Optional[float]:
        cur: Any = d
        for p in path.split("."):
            if not isinstance(cur, dict) or p not in cur:
                return None
            cur = cur[p]
        if isinstance(cur, (int, float)):
            return float(cur)
        return None

    @staticmethod
    def _cap(value: float, path: str) -> float | int:
        """根据字段做范围裁剪，避免越过 pydantic 校验。"""
        if "white_balance.temp" in path:
            return int(max(2000, min(12000, value)))
        if "exposure" in path:
            return float(max(-3.0, min(3.0, value)))
        # 其他大部分字段都是 -100..100
        return int(max(-100, min(100, value)))
