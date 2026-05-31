"""Recipe JSON 序列化。"""

from __future__ import annotations

import json
from pathlib import Path

from photo_agent.models.recipe import Recipe


def write_recipe(path: str | Path, recipe: Recipe) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        recipe.model_dump_json(indent=2),
        encoding="utf-8",
    )


def read_recipe(path: str | Path) -> Recipe:
    p = Path(path)
    return Recipe.model_validate_json(p.read_text(encoding="utf-8"))
