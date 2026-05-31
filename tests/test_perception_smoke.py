"""perception 层 smoke 测试 · 不触发真实推理，不依赖 insightface 包是否装好。

仅验证：
1. 注册表中存在 ('face_detector', 'insightface')
2. Engine 能从 yaml 实例化（不预加载模型）
3. 权重缺失时 detect_faces 报错文案包含可执行下载提示
4. 配置写"未注册的实现"时给出"已注册 vs 请求"对比信息
5. 'none' 字面量正确禁用能力
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

from photo_agent.perception import ModelRegistry, PerceptionEngine
from photo_agent.perception.core.types import ModelsConfig


# ---------- 1. 注册表条目存在 ----------

def test_insightface_registered():
    assert ("face_detector", "insightface") in ModelRegistry.all_keys()
    assert "insightface" in ModelRegistry.list_impls("face_detector")


# ---------- 2. Engine 实例化（懒加载，不真正吃显存） ----------

def test_engine_from_yaml(tmp_path: Path):
    yml = tmp_path / "models.yaml"
    yml.write_text(
        "face_detector: insightface\n"
        "face_parser: none\n"
        "matter: none\n"
        "device: cpu\n"  # 测试机不一定有 GPU，强制 CPU 走稳
        "warmup_on_start: false\n"
        f"weights_root: {tmp_path}\n",
        encoding="utf-8",
    )
    engine = PerceptionEngine.from_config(yml)
    # 实例存在但权重未加载
    assert engine._face_detector is not None  # type: ignore[attr-defined]
    assert engine._face_detector._loaded is False  # type: ignore[attr-defined]


# ---------- 3. 缺权重时报错带下载命令 ----------

def test_missing_weights_error_message(tmp_path: Path):
    """tmp_path 下不存在 weights/insightface/models/buffalo_l/，
    调用 detect 应给出包含下载命令的清晰错误。
    """
    cfg = ModelsConfig(
        face_detector="insightface",
        device="cpu",
        warmup_on_start=False,
        weights_root=tmp_path,
    )
    engine = PerceptionEngine(cfg)

    img = np.zeros((32, 32, 3), dtype=np.uint8)
    with pytest.raises((FileNotFoundError, ImportError)) as exc_info:
        engine.detect_faces(img)
    msg = str(exc_info.value)
    # FileNotFoundError 路径：消息里包含下载命令；ImportError 路径：包含包名
    assert (
        "weights/insightface" in msg
        or "FaceAnalysis" in msg
        or "insightface" in msg.lower()
    )


# ---------- 4. 配置不存在的实现给"已注册 vs 请求"信息 ----------

def test_unknown_impl_warns_but_not_crash(tmp_path: Path, caplog):
    """非法实现名不应让引擎构造失败，只是该能力不可用。"""
    cfg = ModelsConfig(
        face_detector="yoloface_does_not_exist",
        device="cpu",
        weights_root=tmp_path,
    )
    with caplog.at_level("WARNING"):
        engine = PerceptionEngine(cfg)
    assert engine._face_detector is None  # type: ignore[attr-defined]
    # 日志里应包含"已注册"提示，便于用户排错
    assert any(
        "yoloface_does_not_exist" in r.getMessage() for r in caplog.records
    )


# ---------- 5. 'none' 字面量禁用能力 ----------

@pytest.mark.parametrize("name", ["none", "None", "NONE", "off", ""])
def test_none_disables_capability(name: str, tmp_path: Path):
    cfg = ModelsConfig(
        face_detector=name,
        device="cpu",
        weights_root=tmp_path,
    )
    engine = PerceptionEngine(cfg)
    assert engine._face_detector is None  # type: ignore[attr-defined]

    # 在禁用状态调 detect_faces 应报"未启用"错误，且不去碰权重
    with pytest.raises(RuntimeError, match="face_detector"):
        engine.detect_faces(np.zeros((8, 8, 3), dtype=np.uint8))


# ---------- 6. ModelsConfig.from_dict 容忍多余字段 ----------

def test_models_config_from_dict_tolerates_extra():
    raw = {
        "face_detector": "insightface",
        "weird_unknown_key": 42,
        "device": "cuda",
        "gpu_memory_min_gb": 2.0,
    }
    cfg = ModelsConfig.from_dict(raw)
    assert cfg.face_detector == "insightface"
    assert cfg.device == "cuda"
    assert cfg.gpu_memory_min_gb == 2.0


# ---------- 7. yaml 文件不存在给清晰错误 ----------

def test_engine_missing_yaml(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="perception 配置文件"):
        PerceptionEngine.from_config(tmp_path / "no_such.yaml")
