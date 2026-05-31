"""CheckResult：客观检查器的输出。"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Verdict = Literal["pass", "minor", "major"]


class RecipePatch(BaseModel):
    """对 Recipe 的局部修正建议。

    用 dict 表达 deep merge 的字段路径与目标值，例如：
        {"global_adjust.highlights": -10}
    Pipeline 在自愈循环里把它合并到 Recipe。
    """

    updates: dict[str, float | int] = Field(default_factory=dict)
    note: str = ""


class CheckResult(BaseModel):
    """单个 Checker 的判定。"""

    name: str
    passed: bool = True
    verdict: Verdict = "pass"
    metric_value: float = 0.0
    threshold: float = 0.0
    message: str = ""
    patch: Optional[RecipePatch] = None


class CheckReport(BaseModel):
    """整轮责任链聚合结果。"""

    iteration: int = 0
    results: list[CheckResult] = Field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def merged_patch(self) -> RecipePatch:
        """把所有未通过项的 patch 合并成一个总 patch。"""
        merged: dict[str, float | int] = {}
        notes: list[str] = []
        for r in self.results:
            if not r.passed and r.patch:
                merged.update(r.patch.updates)
                if r.patch.note:
                    notes.append(r.patch.note)
        return RecipePatch(updates=merged, note="; ".join(notes))
