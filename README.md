# Photo Agent (MVP)

本地 CLI 摄影助手 Agent —— 输入一张 JPG + 一句风格指令，输出**成片 + Recipe JSON + Lightroom XMP + 前后对比图 + Markdown 诊断报告**五件套。

## 特性

- 本地运行，不上云
- 仅在入口调用 1 次 VLM（本地 Qwen-VL），其余全部确定性算法
- 客观指标自愈（高光裁切 / 阴影裁切 / 色彩溢出 / 白平衡偏差）
- Recipe 双格式：内部 JSON + 摄影师可用的 Lightroom XMP

## 安装

```bash
# 1. 安装 uv（如未安装）
brew install uv

# 2. 创建虚拟环境并安装依赖
uv sync

# 3. 复制环境变量模板
cp .env.example .env
# 按需修改 .env 中 VLM 端点
```

## 使用

```bash
# 基本用法
uv run photo-agent edit src/assets/P1088835.JPG --style "日系胶片感"

# 列出可用风格
uv run photo-agent list-styles

# 在上次结果基础上微调
uv run photo-agent refine output/P1088835/recipe.json --warmer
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
  ├─ Analyzer  (EXIF + 直方图 + Qwen-VL 诊断)
  ├─ Planner   (风格库 + RecipeBuilder)
  ├─ Executor  (策略链：WB→曝光→HSL→曲线→LUT→颗粒→暗角)
  ├─ Checker   (责任链：客观指标自愈，上限 3 次)
  └─ Reporter+Exporter  (五件套落盘)
```

## 开发

```bash
uv run pytest
```
