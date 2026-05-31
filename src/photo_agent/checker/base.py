"""Checker 接口与责任链。

每个 Checker 负责一个客观指标，输出 CheckResult（含修正 patch）。
责任链按顺序执行所有 Checker，把所有未通过的 patch 合并。
"""

from __future__ import annotations

from typing import Protocol

import numpy as np

from photo_agent.models.check_result import CheckReport, CheckResult
from photo_agent.models.recipe import Recipe


class Checker(Protocol):
    name: str

    def check(self, img: np.ndarray, recipe: Recipe) -> CheckResult: ...


class CheckerChain:
    """责任链：按顺序运行所有 Checker，聚合结果。"""

    def __init__(self, checkers: list[Checker]) -> None:
        self._checkers = checkers

    def run(self, img: np.ndarray, recipe: Recipe, iteration: int = 0) -> CheckReport:
        results = [c.check(img, recipe) for c in self._checkers]
        return CheckReport(iteration=iteration, results=results)
