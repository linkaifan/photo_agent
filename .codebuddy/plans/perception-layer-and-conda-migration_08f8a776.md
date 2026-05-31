---
name: perception-layer-and-conda-migration
overview: 新增可插拔视觉模型层 perception/（protocols + registry + engine + InsightFace 一个实现，跑通 demo），同时把项目从 uv 迁到 conda（environment.yml + pyproject.toml）。本 PR 不下载任何权重，只输出下载命令清单。
todos:
  - id: audit-uv-residue
    content: 使用 [subagent:code-explorer] 扫描全仓 uv 残留与未来接入点，产出清理与对接清单
    status: completed
  - id: env-conda-migration
    content: 新建 environment.yml；改 pyproject.toml（删 dependency-groups、加 perception extras）；删 uv.lock；改 .gitignore 追加 weights/
    status: completed
    dependencies:
      - audit-uv-residue
  - id: readme-rewrite
    content: 改写 README.md 安装/使用章节为 conda 流程，新增 perception 模型层与权重下载指引段落
    status: completed
    dependencies:
      - env-conda-migration
  - id: perception-core
    content: 实现 perception/core：protocols/registry/base/device/types/engine 全套骨架，含懒加载 + unload + 显存降级
    status: completed
    dependencies:
      - env-conda-migration
  - id: insightface-impl
    content: 实现 perception/face_detection/insightface_impl.py，注册到 registry，权重缺失给可执行报错
    status: completed
    dependencies:
      - perception-core
  - id: models-yaml
    content: 新建 config/models.yaml 声明 face_detector=insightface 与全局开关（device/warmup_on_start/gpu_memory_min_gb）
    status: completed
    dependencies:
      - perception-core
  - id: weights-readme
    content: 新建 weights/README.md，列出全部 7 个模型下载命令，仅 InsightFace 标记为 PR1 必需
    status: completed
    dependencies:
      - env-conda-migration
  - id: smoke-test
    content: 新增 tests/test_perception_smoke.py：验证注册表条目、Engine 实例化、缺权重报错文案，不触发真实推理
    status: completed
    dependencies:
      - insightface-impl
      - models-yaml
---

## 用户需求

把"视觉模型层"从业务代码里独立出来，做到**未来换/加模型零业务侵入**；同时把项目从 `uv` 切到 `conda`，并产出本地 GPU 模型清单与下载命令（用户后续自行下载，本次不安装权重）。

## 项目改造（环境 / 工程）

- 用 `environment.yml` 一键创建 conda 环境（含 Python 3.10、PyTorch CUDA 12.1、onnxruntime-gpu 等）
- 保留 `pyproject.toml`（仅用 `pip install -e .` 装项目本体），移除 uv 残留：删 `uv.lock`、删 `[dependency-groups]`、README 中所有 `uv run` 改为常规命令
- 权重统一放项目根 `weights/`，加入 `.gitignore`
- 提供 `weights/README.md` 列出所有模型的下载命令，本 PR 不触发任何下载

## 视觉模型层（perception/）

新增顶层包 `src/photo_agent/perception/`（与 analyzer/executor 平级，自包含），内部分层：

- **core/**：能力协议 `protocols.py`、注册表 `registry.py`、基类 `base.py`（懒加载 + unload）、设备工具 `device.py`、数据类型 `types.py`、对外引擎 `engine.py`
- **face_detection/**：PR1 唯一实装 InsightFace（`@register("face_detector","insightface")`）
- 其它能力目录（face_parsing/matting/segmentation/enhancement/aesthetic）本 PR 不创建，等下个 PR 按需新增
- 通过 `config/models.yaml` 选择实现；业务侧只 import `PerceptionEngine`，对底层模型零感知

## 模型清单（PR1 仅实装第 1 个，其它仅给下载命令）

| 模型 | 用途 | 显存 | 本 PR 是否实装 |
| --- | --- | --- | --- |
| InsightFace (buffalo_l) | 人脸检测 + 106 关键点 + 年龄性别 | ~1G | 是 |
| BiSeNet face-parsing | 19 类人脸语义分割（精确皮肤掩膜） | ~1.5G | 否 |
| MODNet | 人像抠图（主体保护） | ~3G | 否 |
| SAM2-base | 通用万物分割 | ~5G | 否 |
| SCUNet | 真实噪声去噪 | ~2G | 否 |
| Real-ESRGAN x2 | 超分 | ~3G | 否 |
| LAION Aesthetic v2 | 美感打分 | ~1G | 否 |


## 验收要点

- conda 一键建环境成功；`pip install -e .` 可用；`photo-agent` CLI 不退化
- 注册表中存在 `("face_detector","insightface")`
- `PerceptionEngine.from_config()` 可实例化但**不预加载模型**（懒加载）
- 未下载权重时调用给出明确报错指引；切换 yaml 中实现名（不存在的）报"已注册 vs 请求"对比错误
- 显存吃紧时自动降级 CPU provider（A100 当前已占用 ~34G/40G）
- 业务代码（analyzer/executor/checker）零修改

## 技术栈

- 语言/框架：Python 3.10、Pydantic v2、Typer、FastAPI（已有，保持不变）
- 视觉/推理：PyTorch 2.3 + CUDA 12.1、onnxruntime-gpu 1.18、InsightFace 0.7（PR1 实装）
- 环境管理：**conda**（系统级 + CUDA + PyTorch） + **pip -e .**（本项目源码），删除 uv
- 配置：`config/models.yaml`（perception 专用，PyYAML 读）；运行期参数继续走 `.env` + pydantic-settings

> 决策：A100-SXM4-40G、驱动 550.54.15（CUDA Runtime 12.4），官方 PyTorch 没有 12.4 wheel，**用 cu121 wheel**（向下兼容、A100 SM80 完整支持）。

## 实现思路

核心三件套：**Protocol（接口）+ ModelRegistry（注册表）+ YAML（声明式选择）**。业务只调 `PerceptionEngine`，永远不知道底层是谁。

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px'}}}%%
flowchart LR
    A["analyzer/executor<br/>业务层"] -->|只调 Engine| B["PerceptionEngine"]
    B -->|按 yaml 名查| C["ModelRegistry"]
    C --> D1["InsightFaceDetector<br/>(PR1 实装)"]
    C -.future.-> D2["YoloFaceDetector"]
    C -.future.-> D3["BiSeNetParser"]
    E["config/models.yaml"] --> B
    F["weights/<br/>(gitignore)"] --> D1
    style B fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style C fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style E fill:#d8f5d8,stroke:#1f7a1f,color:#0b3a0b
```

### 关键决策

1. **能力解耦**：`Protocol` 定义"做什么"，实现类装饰 `@register("face_detector","insightface")` 自动入表；新增模型 = 新文件 + 一行装饰器 + 改 yaml 一行。
2. **懒加载 + unload**：`BaseVisionModel.__init__` 不加载权重；首次 `predict` 时再加载，提供 `unload()` 显式释放。`warmup_on_start` 默认 `false`（A100 当前可用显存仅 ~7G）。
3. **显存友好降级**：`device.py` 探测可用显存，若 < 阈值（默认 1.5G）自动 fallback CPU provider 并 warning。
4. **目录命名**：`src/photo_agent/models/` 已被 Pydantic 数据模型占用 → 视觉层用 **`perception/`**；权重用 **`weights/`**。
5. **本 PR 不接入主管线**：`PerceptionEngine` 暴露但 analyzer/executor 暂不调用，避免污染现有逻辑；下个 PR 接入。

## Implementation Notes

- **复用现有 logger**：项目用 `rich` + 标准 logging，`base.py` 用 `logging.getLogger("photo_agent.perception.<name>")`，避免新建日志体系。
- **错误信息要可执行**：找不到权重时报错文案直接附下载命令（参考 `weights/README.md`），别让用户去翻文档。
- **显存日志**：模型加载/卸载前后 log 一次 GPU memory（`device.py` 提供 helper），防止悄悄 OOM。
- **不动业务代码**：本 PR 仅新增 `perception/`、`config/models.yaml`、`weights/`、`environment.yml`，修改 `pyproject.toml`/`README.md`/`.gitignore`，删 `uv.lock`。analyzer/executor/checker/exporter 一行不改。
- **避免重启动副作用**：`PerceptionEngine` 单例化但不在 import 时构造；由调用方按需创建。

## Architecture Design

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px'}}}%%
flowchart TB
    subgraph Engine["perception/core"]
        P["protocols.py<br/>FaceDetector/FaceParser/Matter/..."]
        R["registry.py<br/>ModelRegistry"]
        BS["base.py<br/>BaseVisionModel<br/>(lazy load + unload)"]
        DV["device.py<br/>GPU 探测/降级"]
        T["types.py<br/>FaceInfo/PerceptionResult"]
        EG["engine.py<br/>PerceptionEngine"]
    end
    subgraph Impls["perception/face_detection (PR1)"]
        IF["insightface_impl.py<br/>InsightFaceDetector"]
    end
    subgraph Config["配置层"]
        Y["config/models.yaml"]
        W["weights/insightface/"]
    end
    Biz["业务层 analyzer/executor<br/>(本 PR 不接入)"]

    Biz -.下个 PR.-> EG
    EG --> R
    EG --> Y
    R --> IF
    IF --> BS
    IF --> DV
    IF --> W
    P --- IF
    BS --- T
```

## Directory Structure

```
photo_agent/
├── environment.yml                          # [NEW] conda 一键建环境（py3.10 + torch cu121 + onnxruntime-gpu + insightface + 现有依赖）
├── pyproject.toml                           # [MODIFY] 删 [dependency-groups]；新增 [project.optional-dependencies].perception（torch/onnxruntime-gpu/insightface）；其余不变
├── uv.lock                                  # [DELETE]
├── .gitignore                               # [MODIFY] 追加 weights/、.conda/、output/（如未含）
├── README.md                                # [MODIFY] 安装段落 uv→conda；新增"perception 模型层"小节与下载命令链接
├── config/
│   └── models.yaml                          # [NEW] face_detector/face_parser/matter/... 声明；device/warmup_on_start/gpu_memory_min_gb 全局开关
├── weights/                                 # [NEW DIR]（gitignore，仅放 README）
│   └── README.md                            # [NEW] 全部模型下载命令清单（InsightFace/BiSeNet/MODNet/SAM2/SCUNet/RealESRGAN/Aesthetic）
└── src/photo_agent/
    └── perception/                          # [NEW PKG] 视觉模型层
        ├── __init__.py                      # [NEW] 暴露 PerceptionEngine；触发 face_detection 子包导入以完成注册
        ├── README.md                        # [NEW] 开发指南：如何加新模型（4 步法 + 协议清单）
        ├── core/
        │   ├── __init__.py                  # [NEW]
        │   ├── protocols.py                 # [NEW] Protocol 定义：FaceDetector/FaceParser/Matter/Upscaler/Denoiser/Segmenter/AestheticScorer
        │   ├── registry.py                  # [NEW] ModelRegistry 单例 + @register 装饰器 + create()/list_impls()
        │   ├── base.py                      # [NEW] BaseVisionModel：__init__ 不加载；ensure_loaded()/unload()/显存日志
        │   ├── device.py                    # [NEW] resolve_device(cfg)：GPU/CPU 探测 + 可用显存检测 + 降级策略；get_gpu_mem_free_gb()
        │   ├── types.py                     # [NEW] @dataclass FaceInfo(bbox/kps/age/gender/det_score)、PerceptionResult、ModelsConfig
        │   └── engine.py                    # [NEW] PerceptionEngine：from_config(yaml_path) 类方法；detect_faces()/parse_face()/... 委托各能力；unload_all()
        ├── face_detection/
        │   ├── __init__.py                  # [NEW] from . import insightface_impl  # 触发注册
        │   └── insightface_impl.py          # [NEW] @register("face_detector","insightface")；继承 BaseVisionModel；_load() 调 insightface.app.FaceAnalysis(root=weights/insightface)；权重缺失时给清晰异常 + 下载命令
        └── utils/
            └── __init__.py                  # [NEW] 占位（后续放 mask_ops 等共用工具）

tests/
└── test_perception_smoke.py                 # [NEW] 不真实推理：① 验证注册表含 ('face_detector','insightface')；② Engine.from_config 不抛错；③ 未加载权重时 detect_faces 抛 FileNotFoundError 且 message 含 "weights/insightface"
```

## Key Code Structures

仅给最关键的 3 个接口骨架（实现细节由 todolist 阶段产出）：

```python
# perception/core/protocols.py
from typing import Protocol
import numpy as np
from .types import FaceInfo

class FaceDetector(Protocol):
    def detect(self, img: np.ndarray) -> list[FaceInfo]: ...
    def unload(self) -> None: ...

# perception/core/registry.py
class ModelRegistry:
    _store: dict[tuple[str, str], type] = {}
    @classmethod
    def register(cls, capability: str, name: str): ...
    @classmethod
    def create(cls, capability: str, name: str, **kw): ...
    @classmethod
    def list_impls(cls, capability: str) -> list[str]: ...

# perception/core/engine.py
class PerceptionEngine:
    @classmethod
    def from_config(cls, yaml_path: str | Path) -> "PerceptionEngine": ...
    def detect_faces(self, img: np.ndarray) -> list[FaceInfo]: ...
    def unload_all(self) -> None: ...
```

## Agent Extensions

### SubAgent

- **code-explorer**
- Purpose: 在生成最终代码骨架前，复核 `src/photo_agent/analyzer/` 与 `src/photo_agent/executor/` 是否存在隐式耦合点（确保 perception 层接入下一个 PR 时不需回改本 PR），同时确认 `pyproject.toml` 之外是否还有其它 uv 残留（如 `.python-version`、CI 文件）。
- Expected outcome: 输出一份"需追加清理 / 不动"清单，作为 todolist 执行依据，避免遗漏 uv 残留与未来接入点。