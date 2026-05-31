"""RecipeBuilder 单测：建造者链 + hint 解析 + patch。"""

from __future__ import annotations

from photo_agent.models.diagnosis import Diagnosis, ImageIssue, ObjectiveMetrics
from photo_agent.planner.recipe_builder import RecipeBuilder
from photo_agent.planner.style_library import StyleLibrary


def test_default_recipe_has_neutral_values():
    r = RecipeBuilder("test.jpg").build()
    assert r.source == "test.jpg"
    assert r.global_adjust.exposure == 0.0
    assert r.global_adjust.white_balance.temp == 5500
    assert r.hsl.red.hue == 0


def test_with_style_overrides_baseline():
    lib = StyleLibrary()
    style = lib.get_by_name("japanese_film")
    assert style is not None
    r = RecipeBuilder("x.jpg").with_style(style).build()
    assert r.global_adjust.white_balance.temp == 5800
    assert r.global_adjust.highlights == -25
    assert r.meta.style_name == "japanese_film"


def test_hint_parsing_adds_to_baseline():
    """hint 是相对叠加：5800 + 400 = 6200，-25 + (-30) = -55"""
    lib = StyleLibrary()
    style = lib.get_by_name("japanese_film")
    diag = Diagnosis(
        source="x.jpg",
        issues=[
            ImageIssue(type="wb", severity="medium", description="冷",
                       hint="色温 +400, highlights -30, orange.lum +15"),
        ],
        metrics=ObjectiveMetrics(),
    )
    r = (RecipeBuilder("x.jpg").with_style(style).with_diagnosis(diag).build())
    assert r.global_adjust.white_balance.temp == 6200
    assert r.global_adjust.highlights == -55
    assert r.hsl.orange.lum == 27  # 12 + 15


def test_with_patch_absolute_overrides():
    r = (RecipeBuilder("x.jpg")
         .with_patch({"global_adjust.exposure": 0.5,
                      "global_adjust.highlights": -40})
         .build())
    assert r.global_adjust.exposure == 0.5
    assert r.global_adjust.highlights == -40


def test_unknown_style_falls_back():
    lib = StyleLibrary()
    e = lib.match("xyz_nonexistent")
    assert e.name == "natural_portrait"
