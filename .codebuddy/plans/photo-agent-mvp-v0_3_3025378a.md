---
name: photo-agent-mvp-v0.3
overview: 搭建本地 CLI 摄影助手 Agent (MVP)：输入 JPG + 风格指令，经 Qwen-VL 诊断 → 规则引擎规划 → OpenCV/Pillow 执行 → 客观指标自愈 → 输出成片+XMP+对比图+Markdown 报告四件套，全程本地运行。
todos:
  - id: bootstrap-project
    content: 使用 [subagent:code-explorer] 核查工作区，初始化 uv 项目骨架（pyproject.toml、.env.example、目录结构、README、logging/config 工具）
    status: completed
  - id: vlm-and-models
    content: 实现 pydantic 数据模型（Recipe/Diagnosis/CheckResult）与 Qwen-VL 适配器（OpenAI SDK 接 http://29.163.128.228:10081/v1，含超时/降级）
    status: completed
    dependencies:
      - bootstrap-project
  - id: analyzer
    content: 使用 [skill:image-analyzer] 对示例图基准分析，据此设计 VLM Prompt 与 JSON Schema，实现 Analyzer（EXIF + 直方图 + VLM 诊断三合一）
    status: completed
    dependencies:
      - vlm-and-models
  - id: planner-styles
    content: 编写 5 个风格 YAML（日系胶片/电影感冷青/黑白纪实/自然人像/黄金时刻），实现 StyleLibrary 与 RecipeBuilder（建造者模式）
    status: completed
    dependencies:
      - vlm-and-models
  - id: executor
    content: 实现 Operator 接口与 7 个算子（白平衡/曝光色调/HSL/曲线/3D LUT/颗粒/暗角）及策略链 pipeline，全程 float32
    status: completed
    dependencies:
      - vlm-and-models
  - id: checker
    content: 实现 Checker 接口与 4 个客观检查器（高光/阴影/色彩溢出/白平衡偏差），用责任链组装并接入自愈循环（上限 3 次）
    status: completed
    dependencies:
      - executor
  - id: reporter-exporter
    content: 实现 Markdown 报告生成、前后对比图拼接、Recipe JSON 序列化、Lightroom XMP Jinja2 模板渲染
    status: completed
    dependencies:
      - executor
  - id: cli-and-pipeline
    content: 实现 Typer CLI（edit/refine/list-styles）与 Pipeline 主编排，串联全流程并落盘四件套
    status: completed
    dependencies:
      - analyzer
      - planner-styles
      - checker
      - reporter-exporter
  - id: e2e-validation
    content: 编写关键单测（operators/checkers/recipe_builder）+ 端到端测试，用 src/assets/P1088835.JPG + "日系胶片感" 跑通三条验证 Case
    status: completed
    dependencies:
      - cli-and-pipeline
---

## 产品概述

面向摄影爱好者的本地命令行摄影后期 Agent（MVP）。用户输入一张 JPG 照片和一段自然语言风格指令（例如"日系胶片感"），Agent 自动完成"看图诊断 → 生成修图配方 → 执行修图 → 客观质检自愈 → 输出成片与可解释报告"的完整闭环，全程本地运行，调用本地部署的 Qwen3.5-9B 视觉模型。

## 核心特性

- **单图修图闭环**：JPG 输入 + 风格指令 → 一条 CLI 命令出片
- **可解释**：输出 Markdown 诊断报告，说明"为什么这么修"
- **可复现**：输出 Recipe JSON 与 Lightroom 兼容的 XMP sidecar，摄影师可在 LR 中继续微调
- **可视化对比**：自动生成前后对比图
- **客观自愈**：内置 Layer 1 检查（高光裁切/阴影裁切/色彩溢出/白平衡偏差），自动微调最多 3 次
- **风格化能力**：支持基础调整（白平衡/曝光/高光阴影/HSL/曲线）+ LUT + 颗粒 + 暗角
- **降级保护**：VLM 不可用时回退到纯规则引擎，保证可用性
- **CLI 参数化迭代**：通过 `--warmer`、`--cooler`、`--less-grain` 等参数对上一次 Recipe 微调重出图

## 验收用例

以 `src/assets/P1088835.JPG` + "日系胶片感" 为输入，端到端跑通，产出四件套（成片 JPG / Recipe JSON / XMP sidecar / 对比图 + Markdown 报告）。

## 技术栈选型

- **语言**：Python 3.11+
- **包管理**：uv（现代化、快、与 pip 兼容）
- **图像处理**：Pillow（IO/EXIF）+ OpenCV（HSV/曲线/LUT/掩膜）+ NumPy（float32 中间精度）
- **VLM 客户端**：`openai` 官方 SDK（指向本地 Qwen 端点 `http://29.163.128.228:10081/v1`，OpenAI 兼容协议）
- **配置**：pydantic-settings（.env + 类型校验）+ YAML（风格库）
- **CLI**：Typer（命令式 CLI，参数化清晰）
- **结构化输出**：pydantic 模型（Recipe / Diagnosis / CheckResult）
- **XMP 写入**：Jinja2 模板渲染（Adobe XMP 规范，文本即可，避免引入 python-xmp-toolkit 这类重依赖）
- **日志**：标准 logging + Rich（控制台美化）

## 实现策略

### 整体方法

采用 **5 层流水线 + Recipe 中间件** 架构。VLM 仅在入口调用一次产出"诊断 JSON"，下游全部基于结构化数据流转，确保确定性、可调试、可降级。

### 关键决策与权衡

| 决策 | 选择 | 理由 |
| --- | --- | --- |
| VLM 调用次数 | 入口 1 次 | 控制成本与不确定性；执行/报告/迭代不调 VLM |
| 像素精度 | float32 中间态 | 避免 8bit 截断误差累积；最后一步统一回写 uint8 |
| HSL 调整空间 | OpenCV HSV | 业界标准，避免 RGB 直接调色导致溢色 |
| Recipe 双格式 | JSON 内部 + XMP 导出 | 内部用 JSON 易于序列化/diff；XMP 兼容 Lightroom 工作流 |
| 自愈循环 | 客观指标 + 微调步长，硬上限 3 次 | 避免无限循环；超限后输出当前最优 + 警告 |
| VLM 失败处理 | 降级到规则引擎（基线 Recipe） | 保证 CLI 永远能出片 |
| 风格库 | YAML 文件，预置 5-6 个常见风格 | 易扩展、易阅读，无需代码改动 |


### 设计模式应用

- **策略模式（Strategy）**：Executor 内每种调整（Exposure/WhiteBalance/HSL/Curve/LUT/Grain/Vignette）实现统一 `Operator` 接口，按 Recipe 字段动态组装管线
- **责任链模式（Chain of Responsibility）**：Checker 多个指标检查器顺序执行，任一不达标即返回修正建议
- **建造者模式（Builder）**：RecipeBuilder 从"风格库基线 + 诊断微调 + 用户指令"逐层叠加生成最终 Recipe
- **适配器模式（Adapter）**：VLMClient 接口屏蔽底层模型，未来替换 Claude/GPT 仅改 adapter

### 性能与可靠性

- 一次修图主流程预算：< 8s（不含 VLM）；VLM 调用 < 15s（本地 9B 模型）
- 中间图缓存（np.ndarray）在内存内传递，不落盘
- 自愈循环每次只重跑 Executor，不重调 VLM
- 所有 VLM 调用包 try/except + 超时（默认 30s）+ JSON 解析失败兜底

## Implementation Notes

- **VLM Prompt 工程**：使用 system prompt 强约束输出 JSON Schema（场景标签 + 客观问题清单 + 主观氛围描述），用户图片以 base64 data URL 传入；输出后用 pydantic 严格校验，不通过则降级
- **OpenAI SDK 调用本地端点**：`OpenAI(base_url="http://29.163.128.228:10081/v1", api_key="EMPTY")`，模型名通过 `/v1/models` 自动探测或配置指定
- **HSL 实现**：转 HSV → 按色相区间生成软掩膜（避免硬切产生色带）→ 在掩膜内调整 H/S/V → 转回 RGB
- **曲线实现**：构建 256 长度 LUT（一维），通过 `cv2.LUT` 应用，性能最优
- **3D LUT 加载**：解析 `.cube` 文件为 N×N×N×3 numpy 数组，使用 `scipy.ndimage.map_coordinates` 或自实现三线性插值
- **XMP 写入**：Jinja2 模板对应 Lightroom 字段名（`crs:Temperature`, `crs:Exposure2012`, `crs:HueAdjustmentRed` 等），数值范围按 LR 规范映射
- **客观 Check 指标阈值**：高光裁切 < 2%，阴影裁切 < 1%，单通道饱和 < 0.5%，灰世界白平衡偏差 < 8%
- **日志策略**：INFO 级输出阶段进度（看图/规划/执行/检查），DEBUG 级输出 Recipe 与指标值，错误必须包含 source 文件名 + 阶段 + 异常类型
- **降级保护**：VLM 失败时使用 `default_diagnosis`（中性诊断），仍按风格库基线出片，报告中明确标注"VLM 不可用，使用降级策略"
- **不引入**：不引入 rawpy、python-xmp-toolkit、torch 等重依赖；不引入 web 框架

## 目录结构

```
fans_agent/
├── pyproject.toml                          # [NEW] uv 项目配置，声明依赖、入口脚本 photo-agent
├── uv.lock                                 # [NEW] 锁定依赖版本（自动生成）
├── .env.example                            # [NEW] VLM endpoint/model/timeout 等配置示例
├── README.md                               # [NEW] 安装与使用说明，含示例命令
├── config/
│   ├── settings.yaml                       # [NEW] 默认运行参数（自愈次数上限、阈值等）
│   └── styles/                             # [NEW] 风格库目录
│       ├── japanese_film.yaml              #   日系胶片
│       ├── cinematic_teal_orange.yaml      #   电影感冷青
│       ├── black_white_doc.yaml            #   黑白纪实
│       ├── natural_portrait.yaml           #   自然人像
│       └── golden_hour.yaml                #   黄金时刻
├── assets/
│   └── luts/                               # [NEW] 预置 .cube LUT 文件
│       ├── portra_400.cube
│       └── teal_orange.cube
├── src/
│   ├── assets/
│   │   └── P1088835.JPG                    # [KEEP] 已存在的示例图
│   └── photo_agent/
│       ├── __init__.py                     # [NEW] 包入口
│       ├── cli.py                          # [NEW] Typer CLI：edit / refine / list-styles 子命令
│       ├── config.py                       # [NEW] pydantic-settings 加载 .env 与 settings.yaml
│       ├── pipeline.py                     # [NEW] 主流程编排：Analyzer→Planner→Executor→Checker→Reporter→Exporter
│       ├── models/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── recipe.py                   # [NEW] Recipe pydantic 模型（global/hsl/curve/style 字段）
│       │   ├── diagnosis.py                # [NEW] Diagnosis pydantic 模型（场景/问题清单/氛围）
│       │   └── check_result.py             # [NEW] CheckResult 模型与修正建议
│       ├── vlm/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── client.py                   # [NEW] VLMClient 抽象接口（适配器模式）
│       │   └── qwen_adapter.py             # [NEW] Qwen-VL 适配器，OpenAI SDK + base_url，含超时/重试/降级
│       ├── analyzer/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── exif_reader.py              # [NEW] Pillow 读 EXIF（相机/镜头/ISO/光圈/快门）
│       │   ├── histogram.py                # [NEW] 直方图与裁切率计算（OpenCV）
│       │   ├── prompts.py                  # [NEW] VLM 诊断 Prompt 模板（含 JSON Schema 约束）
│       │   └── analyzer.py                 # [NEW] Analyzer 主类：组合 EXIF + CV 客观指标 + VLM 主观诊断
│       ├── planner/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── style_library.py            # [NEW] 加载 config/styles/*.yaml，按用户指令模糊匹配
│       │   └── recipe_builder.py           # [NEW] 建造者模式：基线风格 + 诊断微调 + 用户偏好叠加
│       ├── executor/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── base.py                     # [NEW] Operator 接口（apply(img: np.ndarray) -> np.ndarray）
│       │   ├── operators/
│       │   │   ├── __init__.py             # [NEW]
│       │   │   ├── white_balance.py        # [NEW] 色温/色调（在 LAB 或 RGB 通道增益）
│       │   │   ├── exposure_tone.py        # [NEW] 曝光/高光/阴影/白色/黑色（参数化曲线）
│       │   │   ├── hsl.py                  # [NEW] HSL 8 色域调整（HSV 软掩膜实现）
│       │   │   ├── curve.py                # [NEW] 全局/通道曲线（cv2.LUT）
│       │   │   ├── lut3d.py                # [NEW] 3D LUT 加载与三线性插值
│       │   │   ├── grain.py                # [NEW] 颗粒（高斯噪声 + 尺寸控制）
│       │   │   └── vignette.py             # [NEW] 暗角（径向衰减蒙版）
│       │   └── pipeline.py                 # [NEW] 策略模式：按 Recipe 顺序组装并执行 Operator 链
│       ├── checker/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── base.py                     # [NEW] Checker 接口（check(img, recipe) -> CheckResult）
│       │   ├── checkers/
│       │   │   ├── __init__.py             # [NEW]
│       │   │   ├── highlight_clip.py       # [NEW] 高光裁切率检查
│       │   │   ├── shadow_clip.py          # [NEW] 阴影裁切率检查
│       │   │   ├── color_overflow.py       # [NEW] 单通道饱和溢出检查
│       │   │   └── white_balance_drift.py  # [NEW] 灰世界偏差检查
│       │   └── chain.py                    # [NEW] 责任链：依次执行；返回修正建议合集 + 自愈循环（上限 3）
│       ├── reporter/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── markdown_writer.py          # [NEW] Markdown 报告生成（诊断/Recipe/LR 步骤/自愈记录）
│       │   └── compare_image.py            # [NEW] 前后对比图拼接（左原图右成片，加分隔线与水印）
│       ├── exporter/
│       │   ├── __init__.py                 # [NEW]
│       │   ├── recipe_json.py              # [NEW] Recipe JSON 序列化与读取
│       │   ├── xmp_writer.py               # [NEW] Jinja2 模板渲染 Lightroom 兼容 .xmp
│       │   └── templates/
│       │       └── lightroom.xmp.j2        # [NEW] XMP 模板（crs:* 字段映射）
│       └── utils/
│           ├── __init__.py                 # [NEW]
│           ├── image_io.py                 # [NEW] 读写图像（保留 EXIF）+ float32 转换工具
│           ├── color_space.py              # [NEW] RGB/HSV/LAB 转换封装
│           └── logging.py                  # [NEW] 统一 logger 配置（Rich handler）
└── tests/
    ├── __init__.py                         # [NEW]
    ├── test_recipe_builder.py              # [NEW] Recipe 构建逻辑单测
    ├── test_operators.py                   # [NEW] 各 Operator 像素级单测（小图固定输入）
    ├── test_checkers.py                    # [NEW] 客观检查指标单测
    └── test_pipeline_e2e.py                # [NEW] 端到端：用 P1088835.JPG 跑全流程，断言四件套生成
```

## 关键接口定义

```python
# Recipe 模型（核心数据结构）
class Recipe(BaseModel):
    version: str = "0.1"
    source: str
    scene: str | None
    global_: GlobalAdjust = Field(alias="global")  # WB/曝光/高光阴影等
    hsl: HSLAdjust                                  # 8 色域 HSL
    curve: CurveAdjust | None                       # 曲线
    style: StyleAdjust                              # LUT/颗粒/暗角
    meta: dict                                      # 自愈次数、VLM 是否降级等

# Operator 策略接口
class Operator(Protocol):
    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray: ...

# Checker 责任链接口
class Checker(Protocol):
    def check(self, img: np.ndarray, recipe: Recipe) -> CheckResult: ...
    # CheckResult 含 passed/severity/suggested_recipe_patch

# VLM 适配器接口
class VLMClient(Protocol):
    def diagnose(self, image_path: Path, user_intent: str) -> Diagnosis: ...
    # 内部包含 prompt 渲染、API 调用、JSON 解析、降级逻辑
```

## 端到端流程

```mermaid
flowchart TB
    A[CLI 入口<br/>photo-agent edit P1088835.JPG --style 日系胶片感] --> B[Pipeline 编排]
    B --> C[Analyzer]
    C --> C1[EXIF 解析]
    C --> C2[CV 客观指标<br/>直方图/裁切率/灰世界]
    C --> C3[VLM 诊断<br/>Qwen-VL 调用 1 次]
    C3 -.失败.-> C3F[降级:中性诊断]
    C1 & C2 & C3 --> D[Planner]
    D --> D1[加载日系胶片基线 YAML]
    D --> D2[RecipeBuilder 叠加]
    D2 --> E[Executor 策略链]
    E --> E1[WB→曝光→HSL→曲线→LUT→颗粒→暗角]
    E1 --> F[Checker 责任链]
    F --> F1{客观指标<br/>是否全过?}
    F1 -.超标.-> F2[生成修正 patch] --> E
    F1 -.通过/超过3次.-> G[Reporter+Exporter]
    G --> G1[成片 JPG]
    G --> G2[Recipe JSON]
    G --> G3[Lightroom XMP]
    G --> G4[前后对比图]
    G --> G5[Markdown 报告]
```

## 三条验证 Case

| Case | 输入 | 预期 |
| --- | --- | --- |
| Case 1 顺利 | P1088835.JPG + "日系胶片感" | VLM 诊断成功；Recipe 含 temp+400/highlights-30/orange.lum+15/portra LUT；Layer 1 一次通过；输出四件套；总耗时 < 25s |
| Case 2 自愈 | 极端逆光人像 | VLM 给出激进 highlights-50；首次执行后高光裁切 3.5%（超 2%）；Checker 触发 patch（highlights+10）；二次执行通过；报告标注"自愈 1 次" |
| Case 3 VLM 降级 | P1088835.JPG + 任意风格，VLM 端点不可达 | 30s 超时后降级；使用风格库基线 Recipe；Layer 1 通过；正常出片；报告醒目标注"VLM 不可用，使用降级策略" |


## Agent Extensions

### SubAgent

- **code-explorer**
- Purpose: 在搭建项目骨架前快速核查工作区现状（除已知的 `src/assets/P1088835.JPG` 外是否有遗漏文件），避免覆盖
- Expected outcome: 确认工作区干净，可安全初始化 Python 项目结构

### Skill

- **image-analyzer**
- Purpose: 在编写 VLM Prompt 模板前，先用本技能对 `P1088835.JPG` 做一次基准分析，作为 Prompt 输出格式与诊断维度的参考
- Expected outcome: 得到一份基准诊断结果，用于校准 Qwen-VL 的 Prompt 设计与降级时的中性诊断模板