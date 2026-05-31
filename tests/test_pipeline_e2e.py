"""端到端测试：用真实示例图跑全流程，断言五件套生成。

三条 Case：
- A. 顺利：日系胶片感（VLM 可能 502 → 走降级，仍能出图）
- B. 自愈触发：构造极端 Recipe 让首次出片高光超标
- C. VLM 降级：显式禁用 VLM
"""

from __future__ import annotations

from pathlib import Path

import pytest

from photo_agent.config import get_settings
from photo_agent.exporter.recipe_json import read_recipe
from photo_agent.models.recipe import GlobalAdjust, Recipe, WhiteBalance
from photo_agent.pipeline import PhotoAgent
from photo_agent.utils.image_io import read_image


PROJECT_ROOT = get_settings().project_root
SAMPLE_IMG = PROJECT_ROOT / "src/assets/P1088835.JPG"


@pytest.fixture
def output_root(tmp_path: Path) -> Path:
    return tmp_path / "out"


def _assert_five_outputs(out_dir: Path, stem: str) -> None:
    files = {p.name for p in out_dir.iterdir()}
    assert f"{stem}_edited.jpg" in files
    assert "recipe.json" in files
    assert f"{stem}.xmp" in files
    assert "compare.jpg" in files
    assert "report.md" in files


def test_case_a_e2e_japanese_film_no_vlm(output_root: Path):
    """Case A: 顺利场景（用 --no-vlm 等价路径）。"""
    agent = PhotoAgent(use_vlm=False)
    out_dir = output_root / "case_a"
    result = agent.edit(SAMPLE_IMG, "日系胶片感", output_dir=out_dir)

    _assert_five_outputs(out_dir, "P1088835")
    assert result.recipe.meta.style_name == "japanese_film"
    assert result.recipe.meta.heal_iterations == 0  # 健康图一次过
    # XMP 内容校验
    xmp_text = result.xmp.read_text(encoding="utf-8")
    assert "crs:Temperature" in xmp_text
    assert 'crs:Temperature="5800"' in xmp_text


def test_case_b_self_healing_triggers(output_root: Path):
    """Case B: 极端 recipe 触发自愈循环。"""
    img, _ = read_image(SAMPLE_IMG)
    bad_recipe = Recipe(
        source=str(SAMPLE_IMG),
        global_adjust=GlobalAdjust(
            white_balance=WhiteBalance(temp=5500, tint=0),
            exposure=1.5, highlights=80, whites=80,
        ),
    )
    agent = PhotoAgent(use_vlm=False, max_heal_iter=3)
    result = agent.refine(SAMPLE_IMG, bad_recipe, patch={}, output_dir=output_root / "case_b")

    _assert_five_outputs(output_root / "case_b", "P1088835")
    # 高光被自愈逐步收紧
    assert result.recipe.meta.heal_iterations >= 1
    assert result.recipe.global_adjust.highlights < 80


def test_case_c_vlm_fallback_recorded(output_root: Path):
    """Case C: 显式不用 VLM，报告应明确标注降级。"""
    agent = PhotoAgent(use_vlm=False)
    out_dir = output_root / "case_c"
    result = agent.edit(SAMPLE_IMG, "natural", output_dir=out_dir)

    assert result.recipe.meta.vlm_used is False
    assert result.recipe.meta.vlm_fallback_reason
    md = result.report_md.read_text(encoding="utf-8")
    assert "VLM 不可用" in md or "降级" in md


def test_recipe_json_round_trip(output_root: Path):
    """recipe.json 保存后能被读回。"""
    agent = PhotoAgent(use_vlm=False)
    result = agent.edit(SAMPLE_IMG, "黑白纪实", output_dir=output_root / "rt")
    r2 = read_recipe(result.recipe_json)
    assert r2.global_adjust.white_balance.temp == result.recipe.global_adjust.white_balance.temp
    assert r2.meta.style_name == "black_white_doc"
