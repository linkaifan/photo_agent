---
description: 跨多个模块改动 / 解释项目架构 / 讨论整体设计 / 不确定改哪个模块时阅读
last_verified_commit: 85a089f
---

# 00 · 架构总览

## 何时读这份文档

- 任务跨 ≥2 个子包
- 需要画/讲整体架构
- 不确定改动应落在哪个模块
- 评审/写设计文档前

## 模块边界一图流

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px','clusterBkg':'#f6faff','clusterBorder':'#1f6feb'}}}%%
flowchart TB
    CLI["cli.py (Typer)"] --> PIPE["pipeline.py<br/>PhotoAgent.edit()"]
    WEB["webui/server.py"] --> PIPE

    PIPE --> A["analyzer/"]
    PIPE --> P["planner/"]
    PIPE --> E["executor/"]
    PIPE --> C["checker/"]
    PIPE --> R["reporter/"]
    PIPE --> X["exporter/"]

    A -.读.-> VLM["vlm/"]
    A -.可选.-> PER["perception/"]
    E -.可选.-> PER

    A --> M["models/<br/>(Pydantic)"]
    P --> M
    E --> M
    C --> M
    R --> M
    X --> M

    subgraph UTIL["横向基础设施"]
        U1["utils/logging"]
        U2["utils/image_io"]
        U3["utils/color_space"]
        U4["utils/llm_trace"]
    end

    style PIPE fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style M fill:#d8f5d8,stroke:#1f7a1f,color:#0b3a0b
    style PER fill:#e6e0ff,stroke:#5b3fbf,color:#1a0b3a
    style UTIL fill:#fde2e2,stroke:#b00020,color:#3a0b0b
```

## 12 个子包职责（一句话原则）

| 子包 | 职责 | 不该干啥 |
|---|---|---|
| `analyzer/` | 出 `Diagnosis`（EXIF + 客观指标 + VLM 主观判断） | 不改像素、不出 Recipe |
| `planner/` | 出 `Recipe`（基于风格库 + 诊断结果） | 不调用任何模型、不读图 |
| `executor/` | 把 Recipe 应用到图像，出修后 ndarray | 不改 Recipe、不评估画质 |
| `checker/` | 客观指标检查 + 出 `RecipePatch`（自愈循环用） | 不直接改像素、不调用 VLM |
| `exporter/` | recipe.json + Lightroom XMP | 不算图、不画图 |
| `reporter/` | 对比图 + Markdown 报告 | 不改 Recipe |
| `models/` | **Pydantic 业务数据模型**（Recipe/Diagnosis/...） | 不放视觉模型、不放工具函数 |
| `perception/` | 视觉能力 Protocol + Registry + 实现（详见 rules/10） | **不写业务逻辑**、不知道 Recipe |
| `vlm/` | OpenAI 兼容协议适配器 | 不解析业务字段（原始返回交 analyzer） |
| `webui/` | FastAPI + SSE，包装 `PhotoAgent.edit()` | 不直接跑算子 |
| `utils/` | 横向工具：image_io/color_space/logging/llm_trace | 不依赖业务模块 |
| `cli.py` / `pipeline.py` | 入口与编排 | 不实现具体阶段逻辑 |

## 关键边界规则

1. **单向数据流**：`analyzer → planner → executor ⇄ checker → reporter+exporter`，禁止反向依赖
2. **models/ 是契约层**：所有跨模块传递的对象都在这里定义，改动需双向兼容
3. **utils/ 不依赖业务**：业务模块 import utils，反之禁止
4. **perception/ 是孤岛**：业务侧只通过 `PerceptionEngine` 暴露的方法调用，不 import 任何 `*_impl` 文件
5. **vlm/ 失败必须降级**：`neutral_diagnosis` 是兜底路径，不能因 VLM 不可用让整个 pipeline 崩
6. **自愈循环上限 3**：`checker.HealingLoop` 硬约束，超过则输出当前最优 + warning，不抛错

## 想改架构？先看 ADR

- 有现成决策记录的别再讨论：`docs/adr/0001-uv-to-conda-migration.md`、`0002-perception-protocol-registry.md`
- 重大架构调整前请新增 ADR（标准 4 段式，≤50 行）
