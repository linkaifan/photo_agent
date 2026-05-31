"""白平衡偏差检查：基于灰世界假设。

阈值：偏差 > 15% 算超标（修图后理论上比原图更稳，给一些容忍度）。
注意：黑白风格不应触发；故 saturation == -100 时跳过。
修正：根据 R/B 均值差异微调色温。
"""

from __future__ import annotations

import numpy as np

from photo_agent.models.check_result import CheckResult, RecipePatch
from photo_agent.models.recipe import Recipe


THRESHOLD = 0.15  # 15% 偏差容忍


class WhiteBalanceDriftChecker:
    name = "white_balance_drift"

    def check(self, img: np.ndarray, recipe: Recipe) -> CheckResult:
        # 黑白风格跳过
        if recipe.global_adjust.saturation <= -95:
            return CheckResult(
                name=self.name, passed=True, verdict="pass",
                metric_value=0.0, threshold=THRESHOLD,
                message="黑白风格，跳过白平衡检查",
            )

        mean_rgb = img.reshape(-1, 3).mean(axis=0)
        mx, mn = float(mean_rgb.max()), float(mean_rgb.min())
        drift = (mx - mn) / mx if mx > 1e-6 else 0.0
        passed = drift <= THRESHOLD
        if passed:
            return CheckResult(
                name=self.name, passed=True, verdict="pass",
                metric_value=drift, threshold=THRESHOLD,
                message=f"白平衡偏差 {drift:.3f} ≤ {THRESHOLD:.2f}",
            )

        # 修正方向：R 大就降色温，B 大就升色温
        cur_temp = recipe.global_adjust.white_balance.temp
        if mean_rgb[0] > mean_rgb[2]:
            new_temp = max(cur_temp - 200, 2000)
        else:
            new_temp = min(cur_temp + 200, 12000)

        patch = RecipePatch(
            updates={"global_adjust.white_balance.temp": new_temp},
            note=f"白平衡偏差 {drift:.3f} 超标，色温 {cur_temp}→{new_temp}",
        )
        verdict = "major" if drift > 0.25 else "minor"
        return CheckResult(
            name=self.name, passed=False, verdict=verdict,
            metric_value=drift, threshold=THRESHOLD,
            message=patch.note, patch=patch,
        )
