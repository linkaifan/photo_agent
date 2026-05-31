"""StyleLibrary：加载 config/styles/*.yaml，按用户自然语言指令模糊匹配。

匹配策略（简单实用）：
1. 用户指令做小写化与去空格
2. 优先精确匹配 name / aliases
3. 否则做"指令包含 alias 子串"的部分匹配
4. 都不行则返回默认（natural_portrait）+ 给出 warning
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml

from photo_agent.config import get_settings
from photo_agent.utils.logging import get_logger

log = get_logger(__name__)

DEFAULT_STYLE_NAME = "natural_portrait"


class StyleEntry:
    """单个风格的内存表达。"""

    def __init__(self, raw: dict) -> None:
        self.raw = raw
        self.name: str = raw["name"]
        self.display_name: str = raw.get("display_name", self.name)
        self.aliases: list[str] = [a.lower() for a in raw.get("aliases", [])]
        self.description: str = raw.get("description", "")
        self.recipe: dict = raw.get("recipe", {})

    def __repr__(self) -> str:
        return f"StyleEntry(name={self.name}, aliases={self.aliases})"


class StyleLibrary:
    """风格库：从 YAML 目录加载，提供模糊查询。"""

    def __init__(self, styles_dir: Optional[Path] = None) -> None:
        self.styles_dir = styles_dir or get_settings().styles_dir
        self._entries: dict[str, StyleEntry] = {}
        self._load()

    def _load(self) -> None:
        if not self.styles_dir.exists():
            log.warning(f"[StyleLibrary] 风格库目录不存在: {self.styles_dir}")
            return
        for f in sorted(self.styles_dir.glob("*.yaml")):
            try:
                with f.open("r", encoding="utf-8") as fp:
                    data = yaml.safe_load(fp)
                if not data or "name" not in data:
                    log.warning(f"[StyleLibrary] 跳过无效 YAML: {f.name}")
                    continue
                entry = StyleEntry(data)
                self._entries[entry.name] = entry
            except Exception as e:
                log.warning(f"[StyleLibrary] 加载失败 {f.name}: {e}")
        log.info(f"[StyleLibrary] 加载 {len(self._entries)} 个风格")

    # --------- 查询接口 ---------
    def list_styles(self) -> list[StyleEntry]:
        return list(self._entries.values())

    def get_by_name(self, name: str) -> Optional[StyleEntry]:
        return self._entries.get(name)

    def match(self, user_intent: str) -> StyleEntry:
        """根据自然语言指令找最匹配的风格；找不到回退默认。"""
        if not user_intent:
            return self._fallback("用户未指定风格")

        intent = user_intent.lower().strip()

        # 1. 精确匹配 name
        if intent in self._entries:
            return self._entries[intent]

        # 2. 精确匹配 alias
        for entry in self._entries.values():
            if intent in entry.aliases:
                log.info(f"[StyleLibrary] '{user_intent}' → {entry.name}（alias 精确）")
                return entry

        # 3. 子串匹配：用户指令包含某个 alias / name
        best: tuple[int, StyleEntry] | None = None
        for entry in self._entries.values():
            candidates = [entry.name.lower()] + entry.aliases
            for c in candidates:
                if c and c in intent:
                    score = len(c)  # 越长越精确
                    if best is None or score > best[0]:
                        best = (score, entry)
        if best:
            log.info(f"[StyleLibrary] '{user_intent}' → {best[1].name}（子串匹配）")
            return best[1]

        return self._fallback(f"未匹配到风格 '{user_intent}'")

    def _fallback(self, reason: str) -> StyleEntry:
        log.warning(f"[StyleLibrary] {reason}，使用默认 {DEFAULT_STYLE_NAME}")
        if DEFAULT_STYLE_NAME in self._entries:
            return self._entries[DEFAULT_STYLE_NAME]
        # 兜底：返回任意一个
        if self._entries:
            return next(iter(self._entries.values()))
        # 极端情况：库为空，构造一个空 entry
        return StyleEntry({"name": "empty", "recipe": {}})
