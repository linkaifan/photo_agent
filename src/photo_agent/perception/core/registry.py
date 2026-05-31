"""模型注册表 · 能力名 + 实现名 → 实现类的映射。

用法：
    @register("face_detector", "insightface")
    class InsightFaceDetector(BaseVisionModel): ...

    impl = ModelRegistry.create("face_detector", "insightface", weights_root=...)
"""

from __future__ import annotations

from typing import Type


class ModelRegistry:
    """全局单例注册表。键为 (capability, name)，值为实现类。"""

    _store: dict[tuple[str, str], Type] = {}

    @classmethod
    def register(cls, capability: str, name: str):
        """装饰器：把实现类登记进表。"""

        def deco(klass: Type) -> Type:
            key = (capability, name)
            if key in cls._store and cls._store[key] is not klass:
                raise ValueError(
                    f"重复注册：({capability}, {name}) 已存在 "
                    f"{cls._store[key].__name__}，无法再注册 {klass.__name__}"
                )
            cls._store[key] = klass
            return klass

        return deco

    @classmethod
    def create(cls, capability: str, name: str, **kwargs):
        """按名字实例化。找不到时给出"已注册 vs 请求"的对比错误。"""
        key = (capability, name)
        if key not in cls._store:
            available = cls.list_impls(capability)
            raise KeyError(
                f"未注册的实现：capability='{capability}', name='{name}'。"
                f"已注册：{available or '（无）'}"
            )
        return cls._store[key](**kwargs)

    @classmethod
    def list_impls(cls, capability: str) -> list[str]:
        """列出某能力下所有已注册的实现名。"""
        return sorted(n for (cap, n) in cls._store if cap == capability)

    @classmethod
    def all_keys(cls) -> list[tuple[str, str]]:
        return sorted(cls._store.keys())


# 暴露快捷别名
register = ModelRegistry.register
