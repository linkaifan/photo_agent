"""感知引擎 · 业务侧唯一接触点。

按 `config/models.yaml` 创建各能力的实现实例（懒加载，不立即吃显存）；
对外提供 `detect_faces / parse_face / matte / ...` 一系列代理方法。
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import yaml

from .protocols import FaceDetector
from .registry import ModelRegistry
from .types import FaceInfo, ModelsConfig

logger = logging.getLogger("photo_agent.perception.engine")

# 不启用某能力的占位值
_NONE_VALUES = {"none", "off", "disabled", ""}


def _is_none(name: str) -> bool:
    return (name or "").strip().lower() in _NONE_VALUES


class PerceptionEngine:
    """业务唯一接触点。"""

    def __init__(self, cfg: ModelsConfig) -> None:
        self.cfg = cfg
        # 共享构造参数（每个实现都需要的）
        self._common_kwargs = dict(
            weights_root=cfg.weights_root,
            device=cfg.device,
            gpu_memory_min_gb=cfg.gpu_memory_min_gb,
        )
        # 各能力实例（懒加载：实例存在但权重未加载）
        self._face_detector: FaceDetector | None = self._build("face_detector", cfg.face_detector)
        # 其它能力 PR1 暂不创建（即便配置写了实现名也容忍：未注册时给 warning）

        if cfg.warmup_on_start:
            self._warmup()

    # ---------- 工厂 ----------

    @classmethod
    def from_config(cls, yaml_path: str | Path) -> "PerceptionEngine":
        path = Path(yaml_path)
        if not path.exists():
            raise FileNotFoundError(f"perception 配置文件不存在：{path}")
        with path.open("r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        cfg = ModelsConfig.from_dict(raw)
        return cls(cfg)

    # ---------- 业务 API ----------

    def detect_faces(self, img: np.ndarray) -> list[FaceInfo]:
        if self._face_detector is None:
            raise RuntimeError(
                "face_detector 未启用：在 config/models.yaml 里把 "
                "face_detector 设为已注册的实现，例如 'insightface'"
            )
        # 懒加载触发点
        self._face_detector.ensure_loaded()  # type: ignore[attr-defined]
        return self._face_detector.detect(img)

    def unload_all(self) -> None:
        for name, impl in self._iter_impls():
            if impl is not None:
                try:
                    impl.unload()
                except Exception as e:  # noqa: BLE001
                    logger.warning("卸载 %s 失败：%s", name, e)

    # ---------- 内部 ----------

    def _build(self, capability: str, name: str):
        """按能力名 + 实现名实例化；'none' 跳过；未注册给 warning 不抛错。"""
        if _is_none(name):
            return None
        try:
            return ModelRegistry.create(
                capability, name, **self._common_kwargs
            )
        except KeyError as e:
            available = ModelRegistry.list_impls(capability)
            logger.warning(
                "能力 %s 的实现 %s 未注册（已注册：%s），该能力将不可用：%s",
                capability, name, available, e,
            )
            return None

    def _iter_impls(self):
        yield "face_detector", self._face_detector

    def _warmup(self) -> None:
        for name, impl in self._iter_impls():
            if impl is None:
                continue
            try:
                impl.ensure_loaded()  # type: ignore[attr-defined]
            except Exception as e:  # noqa: BLE001
                logger.warning("warmup %s 失败：%s", name, e)
