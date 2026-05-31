"""阴影裁切检查：纯黑/接近纯黑像素占比。

阈值：> 1% 算超标。
修正：shadows +10。
"""

from __future__ import annotations

import numpy as np

from photo_agent.analyzer.histogram import SHADOW_CLIP_THRESHOLD
from photo_agent.models.check_result import CheckResult, RecipePatch
from photo_agent.models.recipe import Recipe


THRESHOLD = 0.01  # 1%


class ShadowClipChecker:
    name = "shadow_clip"

    def check(self, img: np.ndarray, recipe: Recipe) -> CheckResult:
        ratio = float((img <= SHADOW_CLIP_THRESHOLD).all(axis=-1).mean())
        passed = ratio <= THRESHOLD
        if passed:
            return CheckResult(
                name=self.name, passed=True, verdict="pass",
                metric_value=ratio, threshold=THRESHOLD,
                message=f"阴影裁切 {ratio:.3%} ≤ {THRESHOLD:.0%}",
            )

        new_sh = min(recipe.global_adjust.shadows + 10, 100)
        patch = RecipePatch(
            updates={"global_adjust.shadows": new_sh},
            note=f"阴影裁切 {ratio:.3%} 超标，shadows → {new_sh}",
        )
        verdict = "major" if ratio > 0.03 else "minor"
        return CheckResult(
            name=self.name, passed=False, verdict=verdict,
            metric_value=ratio, threshold=THRESHOLD,
            message=patch.note, patch=patch,
        )
