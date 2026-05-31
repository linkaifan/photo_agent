# AGENTS.md · Photo Agent AI 协作者入口

> 本文件是写给 **AI 协作者**（CodeBuddy / Cursor / Claude Code / Codex 等）看的"项目身份证"，
> 用户向说明请看 [`README.md`](README.md)。
>
> Last verified against commit: `85a089f`

---

## 1. 一句话定位

本地 CLI 摄影助手：**JPG + 风格指令 → 成片 + Recipe JSON + Lightroom XMP + 对比图 + 诊断报告**。
仅在入口调一次本地 VLM (Qwen-VL)，其余全部确定性算法 + 客观指标自愈。

## 2. 技术栈速览

| 维度 | 选型 | 权威定义 |
|---|---|---|
| Python | `>=3.10` | `pyproject.toml` |
| 环境管理 | **conda**（已废弃 uv，详见 ADR-0001） | `environment.yml` |
| 数据建模 | Pydantic v2 (业务) + `@dataclass` (轻量类型) | `src/photo_agent/models/` |
| CLI | Typer | `src/photo_agent/cli.py` |
| Web | FastAPI + SSE / Vue 3.5 + Vite + Element Plus | `src/photo_agent/webui/` + `webui/` |
| VLM | OpenAI 兼容协议调本地 Qwen-VL | `src/photo_agent/vlm/` |
| 视觉模型 | Protocol + Registry + 懒加载（详见 ADR-0002） | `src/photo_agent/perception/` |

## 3. Pipeline 全景（4 阶段，不是 5）

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px'}}}%%
flowchart LR
    IN["JPG + style"] --> A["analyzer<br/>EXIF + 直方图 + VLM"]
    A --> P["planner<br/>风格库 + RecipeBuilder"]
    P --> E["executor + heal<br/>7 算子 + 自愈循环 max=3"]
    E --> R["reporter + exporter<br/>五件套落盘"]
    R --> OUT["output/&lt;name&gt;/"]

    style A fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style P fill:#d8f5d8,stroke:#1f7a1f,color:#0b3a0b
    style E fill:#fde2e2,stroke:#b00020,color:#3a0b0b
    style R fill:#e6e0ff,stroke:#5b3fbf,color:#1a0b3a
```

**权威 Stage 枚举**：`src/photo_agent/models/progress.py` 的 `Stage = Literal["analyzer","planner","executor","reporter"]`。
**编排器**：`src/photo_agent/pipeline.py` 的 `PhotoAgent.edit()`。
**注意**：源码里**没有独立 exporter 阶段**，导出操作并入 reporter 步内一次性落盘。

## 4. 目录映射（src/photo_agent/）

| 子包 | 职责一句话 | 关键文件 |
|---|---|---|
| `analyzer/` | EXIF + 直方图 + VLM 诊断组合 | `analyzer.py`, `exif_reader.py`, `histogram.py` |
| `planner/` | yaml 风格库 → Recipe 链式建造 | `style_library.py`, `recipe_builder.py` |
| `executor/` | 串 7 个 Operator (WB→曝光→HSL→曲线→LUT→颗粒→暗角) | `pipeline.py`, `operators/`, `base.py` |
| `checker/` | HealingLoop 自愈 + 4 个客观检查器 | `chain.py`, `checkers/`, `base.py` |
| `exporter/` | recipe.json 读写 + Lightroom XMP 输出 | `recipe_json.py`, `xmp_writer.py` |
| `reporter/` | 前后对比图 + Markdown 报告 | `compare_image.py`, `markdown_writer.py` |
| `models/` | **Pydantic 业务数据模型**（不是视觉模型） | `recipe.py`, `diagnosis.py`, `check_result.py`, `progress.py` |
| `perception/` | **可插拔视觉模型层**（详见 rules/10） | `core/`, `face_detection/` |
| `vlm/` | VLMClient Protocol + Qwen 适配器 | `client.py`, `qwen_adapter.py` |
| `webui/` | FastAPI 后端 + 静态前端挂载 | `server.py`, `routes.py`, `sse.py`, `task_manager.py` |
| `utils/` | image_io / color_space / logging / llm_trace | `logging.py`（统一 logger 工厂） |

顶层文件：`cli.py`（Typer 入口）、`pipeline.py`（PhotoAgent 编排器）、`config.py`（Pydantic Settings）。

## 5. 跑测 / 运行命令

```bash
# 单测
pytest

# CLI
photo-agent edit src/assets/P1088835.JPG --style "日系胶片感"
photo-agent list-styles
photo-agent refine output/P1088835/recipe.json --warmer
photo-agent serve              # 启 WebUI 后端

# WebUI 前端开发
cd webui && npm install && npm run dev
```

## 6. 文档索引（按需加载）

> CodeBuddy 用户：通过 `read_rules` 工具按需拉取 `.codebuddy/rules/*.md`。

| 文件 | 何时该读 |
|---|---|
| `.codebuddy/rules/00-architecture.md` | 跨多模块改动 / 解释架构 / 讨论设计 |
| `.codebuddy/rules/10-perception-layer.md` | 修改 `perception/**` 或 `config/models.yaml` |
| `.codebuddy/rules/20-pipeline-flow.md` | 修改 analyzer/planner/executor/checker/reporter/exporter |
| `.codebuddy/rules/30-coding-conventions.md` | 写新代码 / 重构 / 加测试 |
| `.codebuddy/rules/90-dont-do-list.md` | **任何"重构/重写/统一/优化"前必读** |
| `docs/adr/0001-uv-to-conda-migration.md` | 问"为啥不用 uv" |
| `docs/adr/0002-perception-protocol-registry.md` | 问"为啥 perception 这么设计" |

模块级开发指南（已存在，不重复）：

- `src/photo_agent/perception/README.md` — perception 层完整开发指南（加新模型四步法）
- `weights/README.md` — 7 个视觉模型权重下载命令清单

## 7. Top 5 禁忌（完整列表见 `90-dont-do-list.md`）

1. **不要重写已有模块**（analyzer/executor/perception/...）—— 优先做最小化修改
2. **不要把 `@dataclass` 升级为 `BaseModel` 或反之** —— 选型有意为之，详见 rules/30
3. **不要在 `perception/` 里写业务逻辑** —— 它只暴露视觉能力 Protocol
4. **不要预加载视觉模型** —— 必须懒加载 + 显存自动降级
5. **不要引入自定义异常类** —— 现行约定用原生 `RuntimeError/KeyError/...` + 降级模式

## 8. 当前已落地 vs 未接入

- ✅ 已落地：4 阶段 pipeline、7 算子、4 检查器、风格库、五件套导出、WebUI、Perception 框架（Protocol/Registry/Engine）、InsightFace 实装
- ⚠️ **已搭好未接入**：`PerceptionEngine` 还没被 analyzer/executor 调用 —— 这是当前 perception 层的下一步
- ❌ 未实装：`face_parser` / `matter` / `segmenter` / `denoiser` / `upscaler` / `aesthetic` 6 个能力（`config/models.yaml` 全为 `none`）

## 9. AI 协作工作流建议

1. 进项目先读本文件
2. 根据任务类型按 §6 索引拉对应 rules
3. **大改/重构动手前先读 `90-dont-do-list.md`**
4. 写代码前若有疑问，优先读 `30-coding-conventions.md` 而不是猜
5. 决策类问题（"为啥这么做"）查 `docs/adr/`
