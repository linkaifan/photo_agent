# Photo Agent (MVP)

本地 CLI 摄影助手 Agent —— 输入一张 JPG + 一句风格指令，输出**成片 + Recipe JSON + Lightroom XMP + 前后对比图 + Markdown 诊断报告**五件套。

## 特性

- 本地运行，不上云
- 仅在入口调用 1 次 VLM（本地 Qwen-VL），其余全部确定性算法
- 客观指标自愈（高光裁切 / 阴影裁切 / 色彩溢出 / 白平衡偏差）
- Recipe 双格式：内部 JSON + 摄影师可用的 Lightroom XMP
- **可插拔视觉模型层**（`perception/`）：人脸检测 / 语义分割 / 抠图等能力按需挂载，未来换/加模型零业务侵入

## 安装

依赖 conda（已自带 Python 3.10、PyTorch CUDA 12.1、onnxruntime-gpu、InsightFace 等）：

```bash
# 1. 用 environment.yml 一键创建并激活环境
conda env create -f environment.yml
conda activate photo-agent

# 2. 安装项目源码本体（可编辑模式）
pip install -e .

# 3. 复制环境变量模板（按需修改 VLM 端点）
cp .env.example .env
```

> 已切换为 conda 工作流，不再使用 uv。如需重建环境：`conda env remove -n photo-agent && conda env create -f environment.yml`。

### 视觉模型权重

视觉模型权重不入仓，统一放在项目根 `weights/` 下，由用户按需下载。
完整下载命令清单见 [`weights/README.md`](weights/README.md)。

PR1 仅依赖 InsightFace（人脸检测，约 1GB）：

```bash
mkdir -p weights/insightface
python -c "import insightface; insightface.app.FaceAnalysis(name='buffalo_l', root='weights/insightface').prepare(ctx_id=0)"
```

## 使用

```bash
# 基本用法
photo-agent edit src/assets/P1088835.JPG --style "日系胶片感"

# 列出可用风格
photo-agent list-styles

# 在上次结果基础上微调
photo-agent refine output/P1088835/recipe.json --warmer
```

## 输出

每次运行会在 `output/<图片名>/` 目录下生成：

```
output/P1088835/
├── P1088835_edited.jpg     # 成片
├── recipe.json             # 修图配方（内部格式）
├── P1088835.xmp            # Lightroom sidecar
├── compare.jpg             # 前后对比图
└── report.md               # 诊断 + 修图依据 + 自愈记录
```

## 架构

```
CLI → Pipeline
  ├─ Analyzer    (EXIF + 直方图 + Qwen-VL 诊断)
  ├─ Planner     (风格库 + RecipeBuilder)
  ├─ Executor    (策略链：WB→曝光→HSL→曲线→LUT→颗粒→暗角)
  ├─ Checker     (责任链：客观指标自愈，上限 3 次)
  └─ Reporter+Exporter  (五件套落盘)

Perception (可插拔视觉模型层，独立包)
  ├─ core/       (Protocol + Registry + Engine + 懒加载基类)
  └─ face_detection/  (PR1：InsightFace；未来可加 YOLO-face/MediaPipe 等)
```

视觉模型层设计原则：业务只 import `PerceptionEngine`，永远不知道底层是哪个模型；
新增/替换模型 = 新建 `*_impl.py` + `@register(...)` + 改 `config/models.yaml` 一行。
开发指南见 [`src/photo_agent/perception/README.md`](src/photo_agent/perception/README.md)。

## 开发

```bash
pytest
```

## For AI Collaborators

如果你是 AI 协作者（CodeBuddy / Cursor / Claude Code / Codex 等），请先读 [`AGENTS.md`](AGENTS.md) 作为入口，
按需加载 [`.codebuddy/rules/`](.codebuddy/rules/) 下的主题规则，决策类问题查 [`docs/adr/`](docs/adr/)。
