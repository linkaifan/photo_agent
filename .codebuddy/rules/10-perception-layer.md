---
description: 修改 src/photo_agent/perception/** 或 config/models.yaml / 加新视觉模型 / 切换模型实现 / 调试显存问题时阅读
last_verified_commit: 85a089f
---

# 10 · Perception 视觉模型层

## 何时读这份文档

- 修改 `src/photo_agent/perception/**` 任何文件
- 修改 `config/models.yaml`
- 新增 / 替换 / 卸载 视觉模型
- 处理"模型加载失败 / 显存不够 / 权重路径错"类问题

> **完整开发细节请读** [`src/photo_agent/perception/README.md`](../../src/photo_agent/perception/README.md)
> 本文件只是"AI 触发判断"用的速查表。

## 7 个能力 Protocol 矩阵

| capability (yaml key) | Protocol | 当前状态 | 实现文件 | 默认模型 |
|---|---|---|---|---|
| `face_detector` | `FaceDetector` | ✅ 已实装 | `face_detection/insightface_impl.py` | InsightFace buffalo_l |
| `face_parser` | `FaceParser` | ❌ 未实装 | （未来 `face_parsing/`） | BiSeNet |
| `matter` | `Matter` | ❌ 未实装 | （未来 `matting/`） | MODNet |
| `segmenter` | `Segmenter` | ❌ 未实装 | （未来 `segmentation/`） | SAM2-base |
| `denoiser` | `Denoiser` | ❌ 未实装 | （未来 `denoising/`） | SCUNet |
| `upscaler` | `Upscaler` | ❌ 未实装 | （未来 `upscaling/`） | Real-ESRGAN x2 |
| `aesthetic` | `AestheticScorer` | ❌ 未实装 | （未来 `aesthetic/`） | LAION Aesthetic v2 |

权威定义：`src/photo_agent/perception/core/protocols.py`（全部 `@runtime_checkable`）。

## 三大基石

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px'}}}%%
flowchart LR
    Y["config/models.yaml<br/>声明用谁"] --> ENG["PerceptionEngine.from_config()"]
    REG["ModelRegistry<br/>(@register 装饰器自动入表)"] --> ENG
    PROTO["Protocol<br/>(7 个能力契约)"] --> REG
    ENG --> BIZ["业务侧<br/>engine.detect_faces(...)"]

    style Y fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style PROTO fill:#d8f5d8,stroke:#1f7a1f,color:#0b3a0b
    style REG fill:#e6e0ff,stroke:#5b3fbf,color:#1a0b3a
    style ENG fill:#fde2e2,stroke:#b00020,color:#3a0b0b
```

- **Protocol** (`core/protocols.py`)：能力契约，每个能力 1 个
- **Registry** (`core/registry.py`)：`@register("face_detector","insightface")` 装饰器自动注册
- **Engine** (`core/engine.py`)：按 yaml 构造实例（懒加载），业务唯一入口

## 加新模型 4 步法（速查）

1. 新建子包 `perception/<capability>/<impl>_impl.py`
2. 类继承 `BaseVisionModel`，实现对应 Protocol；类头加 `@register("capability","name")`
3. 在 `perception/<capability>/__init__.py` 里 `from . import <impl>_impl`
4. `config/models.yaml` 把对应字段改成 `<name>`

> 详细模板与边界条件见 `perception/README.md`。

## 显存策略（不要踩）

- **必须懒加载**：模型在第一次实际调用时才 `_load_impl()`，不能在 `__init__` 加载
- **device 自动降级**：`gpu_memory_min_gb` 阈值由 `core/device.py` 探测，不够自动 CPU
- **显存日志**：`BaseVisionModel.ensure_loaded()` 自动打印 free/used 变化
- **手动卸载**：长任务结束后调 `engine.unload_all()`
- **不要在测试里真加载权重**：`test_perception_smoke.py` 是反例参考——只验注册表+懒加载，不触发推理

## 常见错误信号

| 现象 | 原因 | 处理 |
|---|---|---|
| `KeyError: 已注册 [...] 请求: 'xxx'` | yaml 写了未注册的实现名 | 检查 `__init__.py` 是否 `from . import xxx_impl` |
| `FileNotFoundError: weights/insightface/...` | 权重未下载 | 提示用户跑 `weights/README.md` 里的命令 |
| 显存日志 `cuda → cpu fallback` | GPU 显存 < `gpu_memory_min_gb` | 正常降级，不是 bug |
| `NotImplementedError: face_parser 未实装` | 业务侧调了未实装能力 | 检查 yaml 该字段是否为 `none`（应该是） |

## 配置示例（`config/models.yaml`）

```yaml
face_detector: insightface       # 已实装
face_parser:   none              # 未实装则填 none
device: auto                     # auto | cuda | cpu
gpu_memory_min_gb: 1.5
warmup_on_start: false           # 永远 false（懒加载）
weights_root: weights
```

## 业务接入提醒

`PerceptionEngine` **当前还没有被 analyzer/executor 调用**——这是已搭好的下一步。
接入时：业务模块只 import `PerceptionEngine`，不能 import 任何 `*_impl` 文件。
