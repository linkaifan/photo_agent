"""视觉模型基类 · 统一懒加载 / 卸载 / 设备解析 / 显存日志。

子类只需实现 `_load(device)` 与（如需要）`_unload()`。
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path

from .device import DeviceKind, log_gpu_mem, resolve_device


class BaseVisionModel(ABC):
    """所有视觉模型实现的基类。

    生命周期：
        __init__   →   仅记录配置，不加载权重
        ensure_loaded() →  首次调用时真正加载
        unload()   →   释放显存
    """

    capability: str = ""  # 子类装饰器自动覆盖
    name: str = ""

    def __init__(
        self,
        *,
        weights_root: Path | str = "weights",
        device: str = "auto",
        gpu_memory_min_gb: float = 1.5,
        **kwargs,
    ) -> None:
        self.weights_root = Path(weights_root)
        self._device_pref = device
        self._gpu_mem_min = gpu_memory_min_gb
        self._extra = kwargs
        self._loaded = False
        self._device: DeviceKind | None = None
        self.logger = logging.getLogger(
            f"photo_agent.perception.{self.__class__.__name__}"
        )

    # ---------- 子类必须实现 ----------

    @abstractmethod
    def _load(self, device: DeviceKind) -> None:
        """真正加载权重。子类在此 import 重型库（torch / insightface 等）。"""

    def _unload(self) -> None:
        """释放显存。子类按需覆盖（例如 del self.model + torch.cuda.empty_cache()）。"""

    # ---------- 框架内部 ----------

    def ensure_loaded(self) -> None:
        if self._loaded:
            return
        self._device = resolve_device(
            self._device_pref, min_free_gb=self._gpu_mem_min
        )
        log_gpu_mem(f"before-load:{self.name or self.__class__.__name__}")
        self.logger.info(
            "加载模型 %s 到设备 %s ...", self.__class__.__name__, self._device
        )
        self._load(self._device)
        self._loaded = True
        log_gpu_mem(f"after-load:{self.name or self.__class__.__name__}")

    def unload(self) -> None:
        if not self._loaded:
            return
        self.logger.info("卸载模型 %s", self.__class__.__name__)
        self._unload()
        self._loaded = False
        self._device = None
        # 尝试触发 GPU 显存回收（无 torch 时静默跳过）
        try:
            import torch  # type: ignore

            torch.cuda.empty_cache()
        except Exception:
            pass
        log_gpu_mem(f"after-unload:{self.name or self.__class__.__name__}")

    @property
    def device(self) -> DeviceKind | None:
        return self._device
