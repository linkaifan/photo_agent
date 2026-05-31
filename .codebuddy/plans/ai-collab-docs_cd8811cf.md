---
name: ai-collab-docs
overview: 为 photo_agent 建立"AI 协作者文档"分层体系：根目录 AGENTS.md 作为入口路由 + .codebuddy/rules/ 下 5 份按需加载的主题规则 + docs/adr/ 2 篇关键决策记录，让 AI 进入项目时无需现读全部代码即可理解架构、约定与禁忌。
todos:
  - id: verify-facts
    content: 使用 [subagent:code-explorer] 核对 Stage 枚举/关键 Pydantic 模型类名/models.yaml 当前值,产出锚点清单
    status: completed
  - id: write-agents-md
    content: "编写根目录 AGENTS.md(~150 行): 项目身份证 + 4 阶段 pipeline 简图 + 目录映射 + 文档索引 + Top 5 禁忌"
    status: completed
    dependencies:
      - verify-facts
  - id: write-rules-arch-perception
    content: 编写 .codebuddy/rules/00-architecture.md 与 10-perception-layer.md(均含"何时读"description 头部)
    status: completed
    dependencies:
      - write-agents-md
  - id: write-rules-pipeline-conv-dont
    content: 编写 .codebuddy/rules/20-pipeline-flow.md、30-coding-conventions.md、90-dont-do-list.md
    status: completed
    dependencies:
      - write-agents-md
  - id: write-adr
    content: 编写 docs/adr/README.md 索引 + 0001-uv-to-conda-migration.md + 0002-perception-protocol-registry.md(每篇≤50 行,4 段式)
    status: completed
    dependencies:
      - verify-facts
  - id: update-readme
    content: 在根 README.md 末尾追加"For AI Collaborators"小节(3 行),指向 AGENTS.md;主体不动
    status: completed
    dependencies:
      - write-agents-md
  - id: self-check
    content: 自检全部 mermaid 语法可渲染、暗黑主题可读;核对 10 条 case 的文档加载路径符合预期;确认无业务代码改动
    status: completed
    dependencies:
      - write-rules-arch-perception
      - write-rules-pipeline-conv-dont
      - write-adr
      - update-readme
---

## 产品概述

为 photo_agent 项目搭建一套"AI 协作者文档体系"，让 AI（CodeBuddy/Cursor/Claude Code 等）在进入项目时无需重新阅读全部源码，即可快速理解架构、约定与禁忌；并按主题按需加载，节省 token。

## 核心功能

- **L1 项目身份证**：根目录 `AGENTS.md`，作为 AI 协作入口路由器，含技术栈速览、目录映射、跑测命令、文档索引
- **L2 按需加载规则**：`.codebuddy/rules/` 下 5 份主题规则文件，每份头部写清"何时加载"，被 CodeBuddy 的 `agent_requestable_workspace_rules` 机制按需拉取
- `00-architecture.md`：四阶段 pipeline 全景 + 模块边界
- `10-perception-layer.md`：7 模型矩阵 + Protocol/Registry + 加新模型四步法
- `20-pipeline-flow.md`：analyzer/planner/executor/checker/reporter 数据流 + 关键 Pydantic 模型
- `30-coding-conventions.md`：Pydantic v2、logging、错误处理、type hint、命名约定
- `90-dont-do-list.md`：禁止事项清单（最显眼）
- **L4 架构决策记录**：`docs/adr/` 下 2 篇 + 一份 README 索引
- `0001-uv-to-conda-migration.md`：为什么从 uv 切换到 conda
- `0002-perception-protocol-registry.md`：为什么 perception 用 Protocol+Registry
- **README 末尾入口指引**：根 `README.md` 增加 "For AI Collaborators" 小节指向 AGENTS.md，不动现有内容

## 不做的事

- 不修改任何业务代码（analyzer/executor/perception 等一行不动）
- 不重写 `src/photo_agent/perception/README.md`（已写得好，rules 只索引指针）
- 不在 rules 里复述 README 已有内容（避免双写漂移）
- 不写超过 50 行的 ADR（决策不是设计文档）

## 视觉风格

- 全中文，与项目现有 README 一致
- mermaid 图统一白底主题、暗黑模式可读（沿用之前对话风格）
- 文件名加数字前缀（00/10/20/30/90）保证加载顺序稳定

## 技术栈

- 纯 Markdown 文档，无代码改动
- mermaid 图使用 `%%{init:{'theme':'base','themeVariables':{...}}}%%` 自定义白底+对比强主题，确保暗黑环境可读
- 利用 CodeBuddy 的 `agent_requestable_workspace_rules` 机制：每份 rules 头部写 description（何时该读），AI 通过 `read_rules` 工具按需拉取
- 兼容 OpenAI Codex / Aider / Continue.dev 等识别 `AGENTS.md` 的工具链

## 实现思路

### 文档分层结构

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px','clusterBkg':'#f6faff','clusterBorder':'#1f6feb'}}}%%
flowchart TB
    subgraph L1["L1 入口路由(永远加载)"]
        A["AGENTS.md (根)<br/>项目身份证 + 文档索引"]
    end
    subgraph L2["L2 按需加载(CodeBuddy rules)"]
        R0["00-architecture.md"]
        R1["10-perception-layer.md"]
        R2["20-pipeline-flow.md"]
        R3["30-coding-conventions.md"]
        R9["90-dont-do-list.md"]
    end
    subgraph L3["L3 模块文档(已存在,不动)"]
        M1["perception/README.md"]
        M2["weights/README.md"]
        M3["webui/README.md"]
    end
    subgraph L4["L4 决策记录"]
        D0["docs/adr/README.md"]
        D1["0001-uv-to-conda.md"]
        D2["0002-perception-protocol.md"]
    end
    A --> R0
    A --> R1
    A --> R9
    A --> D0
    R1 -.详情看.-> M1
    R0 -.决策看.-> D0
    style L1 fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style L2 fill:#d8f5d8,stroke:#1f7a1f,color:#0b3a0b
    style L3 fill:#e6e0ff,stroke:#5b3fbf,color:#1a0b3a
    style L4 fill:#fde2e2,stroke:#b00020,color:#3a0b0b
```

### 关键决策

1. **AGENTS.md vs CLAUDE.md**：选 `AGENTS.md`（OpenAI Codex 风格），因为它是更通用的标准，CodeBuddy/Aider/Continue 也都识别；不与具体厂商绑定
2. **rules description 写"何时该读"而非"是什么"**：CodeBuddy 把 description 给 AI 看以决定要不要拉取，写"修改 perception/** 时阅读"比"perception 层文档"更精准
3. **rules 与模块 README 错位**：rules 偏"AI 触发判断 + 高频禁忌"，README 偏"开发者完整参考"，单源原则避免双写
4. **禁止事项放 90-** 而非 00-**：数字大不代表不重要，而是命名约定上"高优先级总在最后被覆盖加载"；同时文件名 `dont-do-list` 在搜索时一眼可见
5. **ADR 用社区标准 4 段式**（背景/候选方案/决定/后果），每篇 ≤50 行；超了说明在写设计文档不是决策
6. **文档基于现状写，不是基于 plan.md**：code-explorer 已确认 plan 全部 todo completed，pipeline 实际是 4 阶段（analyzer/planner/executor+heal/reporter+exporter），不是 plan 写的 5 阶段——文档要照实写

## Implementation Notes

- **复用现有事实**：directory mapping、Pydantic 模型名、Stage Literal 等数据**直接引用源码**而不是复述（写"权威定义见 `models/progress.py: Stage`"），代码改了文档不会立刻烂
- **mermaid 自检**：每张图先在脑里跑一遍 syntax，确保节点 id 不重复、`-->`/`-.->` 用对、`subgraph` 闭合；颜色用之前对话同款配色，暗黑下高对比
- **避免文档与代码漂移的最低成本做法**：在每份 rules 头部加 "Last verified against commit: <git head>"，未来发现不一致时一眼能看出谁旧了
- **不动 README 主体**：仅在末尾追加一节 "For AI Collaborators"，三行指引指向 AGENTS.md，保留现有用户向定位
- **token 友好**：每份 rules 控制在 80-120 行；AGENTS.md 不超过 150 行；ADR ≤50 行；用表格代替段落

## Architecture Design

### AI 文档加载触发场景

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px'}}}%%
flowchart LR
    Task["AI 收到任务"] --> Read["读 AGENTS.md<br/>(总是)"]
    Read --> Decide{"任务类型?"}
    Decide -->|改 perception| P1["拉 10-perception<br/>+ perception/README"]
    Decide -->|改 pipeline 业务| P2["拉 20-pipeline<br/>+ 90-dont"]
    Decide -->|新写代码| P3["拉 30-conventions"]
    Decide -->|大改/重构| P4["拉 90-dont 先警告"]
    Decide -->|问"为什么"| P5["拉 docs/adr/"]
    Decide -->|架构问题| P6["拉 00-architecture"]
    style Read fill:#fff4d6,stroke:#b07d00,color:#3a2a00
    style P4 fill:#fde2e2,stroke:#b00020,color:#3a0b0b
```

## Directory Structure

```
photo_agent/
├── AGENTS.md                                  # [新增] AI 协作者入口(~150 行)
│                                              # 内容: 项目一句话定位 / 技术栈速览 / 目录映射表(对照 src/photo_agent/* 实际职责)
│                                              # / 跑测/运行命令 / 4 阶段 pipeline 简图 / 文档索引(L2 rules + L4 ADR + 模块 README)
│                                              # / Top 5 禁忌(链到 90-dont) / Last verified 标记
├── README.md                                  # [修改] 末尾追加 "For AI Collaborators" 三行小节,指向 AGENTS.md;主体不动
├── .codebuddy/
│   └── rules/                                 # [新建目录]
│       ├── 00-architecture.md                 # [新增] 何时读: 任务跨多个模块/解释架构/讨论设计
│       │                                      # 内容: 4 阶段 pipeline 全景图 / 12 个子包职责一句话 / 进出参数(链到 models/) / 模块边界规则
│       ├── 10-perception-layer.md             # [新增] 何时读: 修改 src/photo_agent/perception/** 或 config/models.yaml
│       │                                      # 内容: 7 个 Protocol 矩阵(name/status/file) / Registry 用法 / 加新模型四步法(指针到 perception/README) / 显存策略
│       ├── 20-pipeline-flow.md                # [新增] 何时读: 修改 analyzer/planner/executor/checker/reporter/exporter
│       │                                      # 内容: 阶段时序图 / 关键 Pydantic 模型清单(Diagnosis/Recipe/CheckReport/RecipePatch/ProgressEvent/EditResult)
│       │                                      # / 自愈循环规则(max 3) / VLM 降级路径(neutral_diagnosis)
│       ├── 30-coding-conventions.md           # [新增] 何时读: 写新代码/重构/加测试
│       │                                      # 内容: Pydantic v2 vs dataclass 选择规则 / get_logger 统一入口 / 错误处理(原生异常+降级模式,无自定义异常)
│       │                                      # / 全量 type hints + PEP604 / 命名约定 / from __future__ import annotations
│       └── 90-dont-do-list.md                 # [新增] 何时读: 任何"重构""重写""统一""优化"类大动作前
│                                              # 内容: 不要重写已有模块 / 不要把 dataclass 升 BaseModel / 不要在 perception 改业务 / 不要碰 webui/static
│                                              # / 不要预加载视觉模型(必须懒加载) / 不要引入 uv / 不要引入自定义异常
├── docs/
│   └── adr/                                   # [新建目录]
│       ├── README.md                          # [新增] ADR 索引页(~20 行): 解释 ADR 是什么 / 列出现有决策 / 模板链接
│       ├── 0001-uv-to-conda-migration.md      # [新增,≤50行] 标题/状态/背景(为啥要切)/候选(uv保留/conda迁移/混用)/决定/后果(可逆性+对开发者影响)
│       └── 0002-perception-protocol-registry.md  # [新增,≤50行] 标题/状态/背景(未来要加 6+ 视觉模型)/候选(if-else分发/Protocol+Registry/插件框架)/决定/后果
└── (其它源码文件全部不动)
```

## Key Code Structures

不涉及代码,本任务为纯文档工作。

## Agent Extensions

### SubAgent

- **code-explorer**
- Purpose: 在写文档前再做一次精确核对——确认 `models/progress.py` 的 Stage Literal、`pyproject.toml` 关键配置项、`config/models.yaml` 当前 7 个能力的实际配置值，以及 `src/photo_agent/` 各子包导出的核心类名,作为文档中"权威引用"的依据
- Expected outcome: 输出一份精简事实清单(模型类名/枚举值/路径),用于在 rules/AGENTS.md 中作为锚点直接引用源码,避免文档自行复述导致漂移