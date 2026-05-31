"""XMP writer：把 Recipe 渲染为 Lightroom 可导入的 .xmp sidecar。

LR 数值范围与我们 Recipe 一致（大部分 -100..100），直接传入即可。
exposure 在 LR 是 EV 浮点数。
"""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from photo_agent.models.recipe import Recipe


_TEMPLATE_DIR = Path(__file__).parent / "templates"
_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=select_autoescape(["xmp", "xml"]),
    trim_blocks=False,
    lstrip_blocks=False,
)


def write_xmp(path: str | Path, recipe: Recipe, app_version: str = "0.1.0") -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    template = _env.get_template("lightroom.xmp.j2")
    g = recipe.global_adjust
    text = template.render(
        version=app_version,
        wb_temp=g.white_balance.temp,
        wb_tint=g.white_balance.tint,
        exposure=f"{g.exposure:+.2f}",  # LR XMP 习惯 +/- 前缀
        contrast=g.contrast,
        highlights=g.highlights,
        shadows=g.shadows,
        whites=g.whites,
        blacks=g.blacks,
        clarity=g.clarity,
        vibrance=g.vibrance,
        saturation=g.saturation,
        hsl=recipe.hsl,
        grain_amount=recipe.style.grain.amount,
        grain_size=recipe.style.grain.size,
        vignette=recipe.style.vignette,
    )
    p.write_text(text, encoding="utf-8")
