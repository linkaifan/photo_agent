"""HealingLoop：客观自愈循环（Layer 1）。

机制：
1. 第一次执行 Executor 出片
2. 跑 CheckerChain；全过 → 返回
3. 否则用 merged_patch 修改 Recipe，重跑 Executor
4. 最多迭代 max_iter 次；超限输出当前最好版 + 警告标记
"""

from __future__ import annotations

import numpy as np

from photo_agent.checker.base import CheckerChain
from photo_agent.checker.checkers.color_overflow import ColorOverflowChecker
from photo_agent.checker.checkers.highlight_clip import HighlightClipChecker
from photo_agent.checker.checkers.shadow_clip import ShadowClipChecker
from photo_agent.checker.checkers.white_balance_drift import WhiteBalanceDriftChecker
from photo_agent.executor.pipeline import Executor
from photo_agent.models.check_result import CheckReport
from photo_agent.models.recipe import Recipe
from photo_agent.utils.logging import get_logger
log = get_logger(__name__)


def default_checker_chain() -> CheckerChain:
    return CheckerChain([
        HighlightClipChecker(),
        ShadowClipChecker(),
        ColorOverflowChecker(),
        WhiteBalanceDriftChecker(),
    ])


class HealingLoop:
    """Executor + CheckerChain 的自愈封装。"""

    def __init__(
        self,
        executor: Executor | None = None,
        chain: CheckerChain | None = None,
        max_iter: int = 3,
    ) -> None:
        self._executor = executor or Executor()
        self._chain = chain or default_checker_chain()
        self._max_iter = max_iter

    def run(
        self,
        img: np.ndarray,
        recipe: Recipe,
    ) -> tuple[np.ndarray, Recipe, list[CheckReport]]:
        """返回：(最终成片, 最终 Recipe, 全部轮次的 CheckReport)。"""
        history: list[CheckReport] = []
        current_recipe = recipe

        for it in range(self._max_iter + 1):
            log.info(f"[Heal] 迭代 #{it} 执行 Executor")
            out = self._executor.run(img, current_recipe)
            report = self._chain.run(out, current_recipe, iteration=it)
            history.append(report)

            if report.all_passed:
                log.info(f"[Heal] 迭代 #{it} 全部通过 ✓")
                current_recipe.meta.heal_iterations = it
                current_recipe.meta.heal_log = _format_history(history)
                return out, current_recipe, history

            failed = [r.name for r in report.results if not r.passed]
            log.warning(f"[Heal] 迭代 #{it} 未通过: {failed}")

            if it >= self._max_iter:
                log.warning(
                    f"[Heal] 达到上限 {self._max_iter} 仍未通过，输出当前版 + 警告"
                )
                current_recipe.meta.heal_iterations = it
                current_recipe.meta.heal_log = _format_history(history)
                return out, current_recipe, history

            patch = report.merged_patch
            log.info(f"[Heal] 应用修正 patch: {patch.updates}")
            current_recipe = _apply_patch(current_recipe, patch.updates)

        # 不会到这里
        return img, recipe, history


def _format_history(history: list[CheckReport]) -> list[str]:
    out: list[str] = []
    for h in history:
        for r in h.results:
            status = "✓" if r.passed else "✗"
            out.append(f"#{h.iteration} [{status}] {r.name}: {r.message}")
    return out


def _apply_patch(recipe: Recipe, updates: dict) -> Recipe:
    """对 Recipe 应用一个绝对值 patch（updates: {点路径: 新值}）。

    实现方式：dump → 修字段 → 重建（避免直接修改 pydantic 实例的嵌套字段）。
    """
    if not updates:
        return recipe
    d = recipe.model_dump()
    for path, value in updates.items():
        cur = d
        parts = path.split(".")
        valid = True
        for p in parts[:-1]:
            if p not in cur or not isinstance(cur[p], dict):
                valid = False
                break
            cur = cur[p]
        if valid:
            cur[parts[-1]] = value
    new = Recipe(**d)
    new.meta = recipe.meta  # 保留 meta（heal_iterations 由调用方更新）
    return new
