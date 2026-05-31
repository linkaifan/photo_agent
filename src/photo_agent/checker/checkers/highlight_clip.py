"""高光裁切检查：成片中纯白/接近纯白的像素占比。

阈值：> 2% 算超标。
修正：highlights -10（不足以救则等下一轮再 -10）。
"""

from __future__ import annotations

import numpy as np

from photo_agent.analyzer.histogram import HIGHLIGHT_CLIP_THRESHOLD
from photo_agent.models.check_result import CheckResult, RecipePatch
from photo_agent.models.recipe import Recipe


THRESHOLD = 0.02  # 2%


class HighlightClipChecker:
    name = "highlight_clip"

    def check(self, img: np.ndarray, recipe: Recipe) -> CheckResult:
        ratio = float((img >= HIGHLIGHT_CLIP_THRESHOLD).any(axis=-1).mean())
        passed = ratio <= THRESHOLD
        if passed:
            return CheckResult(
                name=self.name, passed=True, verdict="pass",
                metric_value=ratio, threshold=THRESHOLD,
                message=f"高光裁切 {ratio:.3%} ≤ {THRESHOLD:.0%}",
            )

        new_hl = max(recipe.global_adjust.highlights - 10, -100)
        patch = RecipePatch(
            updates={"global_adjust.highlights": new_hl},
            note=f"高光裁切 {ratio:.3%} 超标，highlights → {new_hl}",
        )
        verdict = "major" if ratio > 0.05 else "minor"
        return CheckResult(
            name=self.name, passed=False, verdict=verdict,
            metric_value=ratio, threshold=THRESHOLD,
            message=patch.note, patch=patch,
        )
