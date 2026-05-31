"""单通道色彩溢出检查。

阈值：> 0.5% 算超标。
修正：减全局 saturation 5。
"""

from __future__ import annotations

import numpy as np

from photo_agent.analyzer.histogram import SATURATION_OVERFLOW_THRESHOLD
from photo_agent.models.check_result import CheckResult, RecipePatch
from photo_agent.models.recipe import Recipe


THRESHOLD = 0.005


class ColorOverflowChecker:
    name = "color_overflow"

    def check(self, img: np.ndarray, recipe: Recipe) -> CheckResult:
        sat = img >= SATURATION_OVERFLOW_THRESHOLD
        not_all = ~sat.all(axis=-1)
        ratio = float((sat.any(axis=-1) & not_all).mean())
        passed = ratio <= THRESHOLD
        if passed:
            return CheckResult(
                name=self.name, passed=True, verdict="pass",
                metric_value=ratio, threshold=THRESHOLD,
                message=f"色彩溢出 {ratio:.3%} ≤ {THRESHOLD:.1%}",
            )

        new_sat = max(recipe.global_adjust.saturation - 5, -100)
        patch = RecipePatch(
            updates={"global_adjust.saturation": new_sat},
            note=f"色彩溢出 {ratio:.3%} 超标，saturation → {new_sat}",
        )
        verdict = "major" if ratio > 0.02 else "minor"
        return CheckResult(
            name=self.name, passed=False, verdict=verdict,
            metric_value=ratio, threshold=THRESHOLD,
            message=patch.note, patch=patch,
        )
