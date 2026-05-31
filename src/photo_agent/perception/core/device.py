"""设备探测与显存管理 · 决定模型跑 CUDA 还是 CPU。"""

from __future__ import annotations

import logging
import shutil
from typing import Literal

logger = logging.getLogger("photo_agent.perception.device")

DeviceKind = Literal["cuda", "cpu"]


def get_gpu_mem_free_gb() -> float | None:
    """返回 GPU0 可用显存（GB）。无 GPU / 探测失败时返回 None。

    优先用 pynvml（精确）；不可用时降级 nvidia-smi 命令。
    """
    # —— 路线 1：pynvml ——
    try:
        import pynvml  # type: ignore

        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        return info.free / (1024 ** 3)
    except Exception:
        pass

    # —— 路线 2：nvidia-smi ——
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        import subprocess

        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.free",
                "--format=csv,noheader,nounits",
                "--id=0",
            ],
            text=True,
            timeout=3,
        )
        free_mib = int(out.strip().splitlines()[0])
        return free_mib / 1024.0
    except Exception as e:  # noqa: BLE001
        logger.debug("nvidia-smi 探测失败：%s", e)
        return None


def has_cuda() -> bool:
    """torch 是否能看到可用 CUDA 设备（torch 未装则返回 False）。"""
    try:
        import torch  # type: ignore

        return torch.cuda.is_available()
    except Exception:
        return False


def resolve_device(
    desired: str = "auto",
    *,
    min_free_gb: float = 1.5,
) -> DeviceKind:
    """根据配置 + 实际可用显存决定使用哪个设备。

    desired:
      - 'cuda' → 强制 GPU；无 GPU 抛异常
      - 'cpu'  → 强制 CPU
      - 'auto' → 有 GPU 且可用显存 ≥ min_free_gb 走 GPU，否则 CPU
    """
    desired = (desired or "auto").lower()

    if desired == "cpu":
        return "cpu"

    if desired == "cuda":
        if not has_cuda():
            raise RuntimeError("配置 device='cuda'，但 torch 未检测到 CUDA 设备")
        return "cuda"

    # auto
    if not has_cuda():
        logger.info("未检测到 CUDA，使用 CPU")
        return "cpu"

    free = get_gpu_mem_free_gb()
    if free is None:
        logger.info("无法探测 GPU 显存，保守使用 CPU")
        return "cpu"
    if free < min_free_gb:
        logger.warning(
            "GPU 可用显存 %.2fG 不足阈值 %.2fG，降级到 CPU", free, min_free_gb
        )
        return "cpu"

    logger.info("GPU 可用显存 %.2fG，使用 CUDA", free)
    return "cuda"


def log_gpu_mem(tag: str) -> None:
    """在加载/卸载前后打一行显存日志，便于排查 OOM。"""
    free = get_gpu_mem_free_gb()
    if free is not None:
        logger.info("[%s] GPU free=%.2fG", tag, free)
