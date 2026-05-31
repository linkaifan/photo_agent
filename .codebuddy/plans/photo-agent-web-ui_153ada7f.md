---
name: photo-agent-web-ui
overview: 为 photo-agent 增加 Web UI（FastAPI + Vue 3 + Vite），新增 `photo-agent serve` 子命令一键启动；任务执行过程中通过 SSE 实时推送 Pipeline 进度与 llm.jsonl 新增条目，并支持历史任务浏览与五件套预览。
design:
  architecture:
    framework: vue
  styleKeywords:
    - 工作台
    - 简洁专业
    - 信息密度适中
    - 低饱和
    - 清晰层级
  fontSystem:
    fontFamily: PingFang SC
    heading:
      size: 20px
      weight: 600
    subheading:
      size: 16px
      weight: 500
    body:
      size: 14px
      weight: 400
  colorSystem:
    primary:
      - "#3B82F6"
      - "#2563EB"
      - "#1E40AF"
    background:
      - "#FFFFFF"
      - "#F9FAFB"
      - "#F3F4F6"
    text:
      - "#111827"
      - "#374151"
      - "#6B7280"
    functional:
      - "#10B981"
      - "#F59E0B"
      - "#EF4444"
      - "#3B82F6"
todos:
  - id: backend-skeleton
    content: 搭建 webui 后端骨架：新增 fastapi/uvicorn/sse-starlette/python-multipart 依赖（uv add），创建 src/photo_agent/webui/{server,routes,schemas}.py 与 models/progress.py，实现 GET /api/styles、POST /api/tasks（仅落盘 + 返回 task_id 占位）
    status: completed
  - id: pipeline-progress-cb
    content: 改造 pipeline.py：PhotoAgent 增加可选 progress_cb 参数，在 Analyzer/Planner/Executor/Reporter 4 步前后 emit ProgressEvent；CLI 路径不传保持完全兼容
    status: completed
  - id: task-manager-and-tailer
    content: 实现 task_manager.py（asyncio.Semaphore(1) 串行 + to_thread 跑 edit） 与 llm_tail.py（异步轮询 tail llm.jsonl 新行）
    status: completed
    dependencies:
      - backend-skeleton
      - pipeline-progress-cb
  - id: sse-endpoint
    content: 实现 sse.py：/api/tasks/{id}/events 多路复用 progress/llm/done/error/ping，订阅 TaskManager 队列，自动清理
    status: completed
    dependencies:
      - task-manager-and-tailer
  - id: files-and-history-api
    content: 实现历史任务接口（GET /api/tasks 扫 output/）、详情接口（GET /api/tasks/{id}）与受限静态文件下载（GET /api/files/{task_id}/{filename}，白名单校验）
    status: completed
    dependencies:
      - backend-skeleton
  - id: serve-cli
    content: 在 cli.py 新增 photo-agent serve 子命令（host/port/reload），用 uvicorn.run 启动 photo_agent.webui.server:app；FastAPI 挂载前端 static 目录
    status: completed
    dependencies:
      - backend-skeleton
  - id: frontend-bootstrap
    content: 使用 [skill:vue] 在 webui/ 初始化 Vite+Vue3+TS+Pinia+Element Plus 项目（pnpm），配置 vite.config build.outDir 指向 src/photo_agent/webui/static 与 dev proxy /api
    status: completed
  - id: frontend-pages-and-components
    content: 使用 [skill:vue] 实现 UploadView/TaskDetailView/HistoryView 三页与 PipelineStepper/LlmCallList/LlmCallCard/ResultPanel 四组件，封装 api/client.ts 与 api/sse.ts（EventSource）；必要时 [subagent:code-explorer] 比对后端 schema 保证类型对齐
    status: completed
    dependencies:
      - frontend-bootstrap
      - sse-endpoint
      - files-and-history-api
  - id: e2e-and-selfcheck
    content: 联调验证：上传 src/assets/P1088835.JPG + 风格"日系胶片感"→ 实时看到 4 步进度 + llm.jsonl 每条流式追加 + 完成后预览成片/对比图/Recipe；构建前端到 static 后通过 photo-agent serve 单进程访问；自检 3 条 case：正常成功 / VLM 降级 / 历史任务回放
    status: completed
    dependencies:
      - serve-cli
      - frontend-pages-and-components
---

## Product Overview

将现有 CLI 摄影助手 `photo-agent` 升级为 Web UI 形态，保留并复用现有 Pipeline 能力（Analyzer → Planner → Executor → Reporter）。用户在浏览器内上传 JPG、选/写风格意图，触发 edit 任务；任务执行过程中，页面实时展示 4 步进度与 `llm.jsonl` 中每一次 LLM 调用的明细（耗时/请求/响应），任务完成后查看输出五件套；同时支持浏览历史任务列表。

## Core Features

- **任务发起页**：上传 JPG，从下拉选 / 自由输入风格意图（例如"日系胶片感"），开关"是否启用 VLM"，提交后跳到任务详情。
- **任务详情页（实时）**：
- Pipeline 进度条/Stepper：Analyzer / Planner / Executor+自愈 / Reporter，含每步耗时与状态。
- LLM 调用列表：对应该任务 `output/<task>/llm.jsonl` 的每条记录，按时间倒序卡片展示（stage、model、duration_ms、token usage、错误信息）；点击展开看完整 request/response（请求中的图片 base64 已脱敏）。
- 实时性：通过 SSE，新条目一产生即追加，无需手动刷新。
- **结果区**：成片预览、对比图（compare.jpg）、Recipe JSON 浏览/下载、XMP 下载、Markdown 报告渲染。
- **历史任务页**：扫 `output/` 目录列出所有跑过的任务，按时间倒序，缩略图 + 风格 + 状态；点击进入对应详情页。
- **风格列表接口**：复用 `StyleLibrary.list_styles()` 给前端下拉。
- **不在本期范围**：refine 微调按钮、用户体系、并发任务排队/取消（仅做最小可用串行执行）。

## 视觉与交互效果

- 整体走简洁、专业的"工作台"质感：左侧导航（新建任务 / 历史任务），主区域为任务详情，右侧抽屉/侧栏展示 LLM 调用流。
- 进度 Stepper 带状态色（pending 灰 / running 蓝脉冲 / done 绿 / failed 红）。
- LLM 卡片支持折叠展开 JSON，超长 base64 已在后端脱敏，前端默认折叠 messages，避免性能问题。
- 图片预览支持原图/成片对比拖动条（基于 compare.jpg 直接显示亦可，最小实现先用 compare.jpg）。

## 技术栈

- **后端**：复用现有 Python 3.10+ 工程，新增 `fastapi` + `uvicorn` + `sse-starlette`（SSE）+ `python-multipart`（上传）。任务执行复用 `photo_agent.pipeline.PhotoAgent`，运行在 `asyncio.to_thread` 中以避免阻塞事件循环。
- **前端**：独立 `webui/` 子项目，Vite + Vue 3 + TypeScript + Pinia + Vue Router；UI 库 **Element Plus**（成熟、文档齐、Stepper/Upload/JsonViewer 组件可直接用）；包管理用 **pnpm**（项目约定）。SSE 直接用浏览器原生 `EventSource`。
- **打包/部署**：前端 `pnpm build` 输出到 `src/photo_agent/webui/static/`，FastAPI `StaticFiles` 挂载在 `/`，前后端同源单进程，避免 CORS。
- **CLI 集成**：新增 `photo-agent serve` 子命令，等价于 `uvicorn photo_agent.webui.server:app --host --port --reload`。

## 实现思路（高层）

**核心思路**：把 Pipeline 当作"会发事件的黑盒"，Web 层只做三件事——接收输入、订阅事件、暴露文件。**关键技术决策**：

1. **进度回调注入（观察者模式，最小侵入）**：在 `PhotoAgent.__init__` 增加可选 `progress_cb: Callable[[ProgressEvent], None] = None`；在 `edit()` 4 步日志位点 emit 事件。CLI 不传 → 行为完全不变。Web 侧传入闭包把事件 push 到 `asyncio.Queue`，再由 SSE 端点消费。这样 Pipeline 不依赖 FastAPI，单测和 CLI 路径零回归。
2. **llm.jsonl 增量监听（tail 模式）**：每个任务专属一个 `LlmJsonlTailer`：用 `pathlib + 文件 offset` 在协程里 `await asyncio.sleep(0.3)` 轮询新行。**不引入 watchdog**（多平台坑多、依赖重；本场景一个文件只有一个写入者，间隔 300ms 完全够用）。读到新行立即解析、push 到同一个 SSE 队列。
3. **SSE 单通道复用（事件多路复用）**：一个 `/api/tasks/{id}/events` 端点，事件类型用 `event:` 字段区分：`progress` / `llm` / `done` / `error`。前端一个 EventSource 同时收两路数据，简化连接管理。
4. **任务模型 = 内存 dict + 输出目录幂等**：`TaskManager` 用 `dict[task_id, TaskRecord]` 维护运行中任务；历史任务直接扫描 `output/` 目录恢复（每个子目录就是一个历史任务）。`task_id = <stem>_<timestamp>`，对应 `output/<task_id>/`，避免同名覆盖。
5. **串行执行（YAGNI）**：单机本地工具，并发任务用 `asyncio.Semaphore(1)` 串行，避免 VLM 同时被多次调用打爆显存。后续要并发再加。

## 实现要点（执行细节）

- **不动现有 CLI 行为**：`pipeline.py` 仅新增可选参数 + 4 个 `_emit()` 调用，不改默认路径。
- **llm_trace 不动**：`bind_output_dir` 已经是 contextvars，Web 侧每个任务用 `asyncio.to_thread` 跑 `PhotoAgent.edit()`，线程内自然继承不到 contextvars——所以**改成在线程入口显式 `bind_output_dir(out_dir)` + finally `unbind()`**（其实 pipeline.py 里已经在做了，确认即可，无需改 llm_trace）。
- **SSE 心跳**：每 15s 推送 `event: ping` 防止反向代理/浏览器断开（本地一般不用，留个开关）。
- **大 response 截断**：前端展示 LLM response 时默认折叠，超长字段（如 reasoning_content > 2000 字符）"展开查看完整内容"按需加载。后端默认全量返回，不二次截断（已经脱敏过 base64）。
- **错误兜底**：任务异常 → emit `event: error` 带异常摘要 → 前端红色 banner 显示；进程重启 → 内存任务丢失，但 `output/` 落盘的产物与 llm.jsonl 仍可通过历史任务页访问。
- **静态文件安全**：`/api/files/{task_id}/{filename}` 严格校验 `task_id` 不含 `..` / `/`，`filename` 在白名单内（成片/compare/recipe.json/xmp/md）。
- **日志噪音控制**：SSE 心跳与 tail 轮询不打 log；只有任务级关键事件才 info。

## 模块架构

```mermaid
flowchart LR
    subgraph Browser[浏览器 Vue3 SPA]
        UI_Upload[上传页]
        UI_Detail[任务详情<br/>Stepper+LLM流]
        UI_History[历史任务]
    end

    subgraph FastAPI[FastAPI 单进程]
        Routes[REST 路由]
        SSE[SSE 端点<br/>events]
        TM[TaskManager<br/>内存 dict + Semaphore]
        Tailer[LlmJsonlTailer<br/>异步轮询]
        Static[StaticFiles<br/>前端 dist + output]
    end

    subgraph Core[现有 Pipeline 不动]
        PA[PhotoAgent.edit<br/>新增 progress_cb]
        LLM[utils/llm_trace<br/>写 llm.jsonl]
        OUT[(output/&lt;task_id&gt;/)]
    end

    UI_Upload -->|POST /api/tasks| Routes
    UI_Detail -->|EventSource /events| SSE
    UI_History -->|GET /api/tasks| Routes
    UI_Detail -->|GET /api/files/...| Static

    Routes --> TM
    TM -->|to_thread| PA
    PA -->|progress_cb| TM
    PA --> LLM
    LLM --> OUT
    Tailer -->|tail| OUT
    TM --> SSE
    Tailer --> SSE

    style Browser fill:#ffffff,stroke:#333,color:#000
    style FastAPI fill:#cce5ff,stroke:#1050a0,color:#000
    style Core fill:#fff5cc,stroke:#a07000,color:#000
    style PA fill:#d4ffd4,stroke:#1a7f1a,color:#000
    style OUT fill:#ffffff,stroke:#333,color:#000
```

## 数据流（一次任务生命周期）

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as FastAPI
    participant T as TaskManager
    participant P as PhotoAgent (thread)
    participant L as llm.jsonl
    participant S as SSE Queue

    U->>F: POST /api/tasks (image, style)
    F->>T: create_task() -> task_id
    T-->>U: 201 {task_id}
    U->>F: GET /api/tasks/{id}/events (EventSource)
    F->>S: subscribe(task_id)

    par 执行任务
      T->>P: to_thread(edit, progress_cb)
      P->>S: emit progress (Analyzer)
      P->>L: append (vlm.diagnose)
      Note over T: LlmJsonlTailer detect new line
      T->>S: emit llm event
      P->>S: emit progress (Planner)
      P->>S: emit progress (Executor)
      P->>S: emit progress (Reporter)
      P-->>T: EditResult
      T->>S: emit done
    and SSE 推送
      loop until done
        S-->>U: event: progress / llm / done
      end
    end

    U->>F: GET /api/files/{id}/edited.jpg
    F-->>U: 二进制
```

## 目录结构

```
fans_agent/
├── pyproject.toml                                       # [MODIFY] 加 fastapi/uvicorn/sse-starlette/python-multipart 依赖
├── src/photo_agent/
│   ├── cli.py                                           # [MODIFY] 新增 serve 子命令，调用 uvicorn.run
│   ├── pipeline.py                                      # [MODIFY] PhotoAgent 增加 progress_cb 参数，4 步关键位点 _emit() 事件；CLI 路径默认 None 行为不变
│   ├── models/
│   │   └── progress.py                                  # [NEW] ProgressEvent 数据类（stage、status、duration_ms、message）
│   └── webui/                                           # [NEW] Web 后端模块
│       ├── __init__.py
│       ├── server.py                                    # [NEW] FastAPI app 装配、CORS（dev only）、StaticFiles 挂载、生命周期
│       ├── routes.py                                    # [NEW] REST 路由：tasks 创建/列表/详情、styles、files
│       ├── sse.py                                       # [NEW] SSE 端点 /api/tasks/{id}/events，事件多路复用、心跳
│       ├── task_manager.py                             # [NEW] TaskManager：dict[id]=TaskRecord、Semaphore(1) 串行、to_thread 跑 PhotoAgent
│       ├── llm_tail.py                                  # [NEW] LlmJsonlTailer：异步 tail llm.jsonl，新行 push 到 SSE 队列
│       ├── schemas.py                                   # [NEW] Pydantic 请求/响应 schema：CreateTaskReq、TaskBrief、TaskDetail、SseEvent
│       └── static/                                      # [NEW] 前端构建产物落地目录（gitignore 仅保留 .gitkeep）
│           └── .gitkeep
└── webui/                                               # [NEW] 前端独立 pnpm 项目（Vite + Vue3 + TS）
    ├── package.json                                     # [NEW] vue3 / vue-router / pinia / element-plus / axios
    ├── pnpm-lock.yaml                                   # [NEW] pnpm 锁文件
    ├── vite.config.ts                                   # [NEW] build.outDir = ../src/photo_agent/webui/static；dev proxy /api → 127.0.0.1:8000
    ├── tsconfig.json                                    # [NEW]
    ├── index.html                                       # [NEW]
    └── src/
        ├── main.ts                                      # [NEW] Vue app 启动、路由、Pinia、ElementPlus 挂载
        ├── App.vue                                      # [NEW] 双栏布局：左侧导航 + 右侧 router-view
        ├── router/index.ts                              # [NEW] / -> Upload, /tasks/:id -> Detail, /history -> History
        ├── api/client.ts                                # [NEW] axios 封装；createTask/listTasks/getTask/listStyles
        ├── api/sse.ts                                   # [NEW] EventSource 封装，事件分发到 onProgress/onLlm/onDone/onError
        ├── stores/task.ts                               # [NEW] Pinia: 当前任务的 stages、llmEntries、status
        ├── views/UploadView.vue                         # [NEW] 上传 + 风格选择 + 提交
        ├── views/TaskDetailView.vue                     # [NEW] Stepper + LLM 流 + 结果展示，挂载 SSE
        ├── views/HistoryView.vue                        # [NEW] 历史任务列表
        ├── components/PipelineStepper.vue               # [NEW] 4 步状态条（Element Steps 包装）
        ├── components/LlmCallList.vue                   # [NEW] LLM 调用卡片列表，倒序、可展开 request/response
        ├── components/LlmCallCard.vue                   # [NEW] 单条卡片：stage/model/duration/usage/折叠 JSON
        ├── components/ResultPanel.vue                   # [NEW] 成片/对比图预览 + Recipe/XMP/Report 下载
        └── styles/main.css                              # [NEW] 全局样式微调
```

## 关键接口契约

```python
# src/photo_agent/models/progress.py
from typing import Literal
from pydantic import BaseModel

Stage = Literal["analyzer", "planner", "executor", "reporter"]
Status = Literal["start", "done", "error"]

class ProgressEvent(BaseModel):
    stage: Stage
    status: Status
    duration_ms: int | None = None
    message: str | None = None
```

```python
# src/photo_agent/pipeline.py 关键签名变更（仅展示新增）
class PhotoAgent:
    def __init__(self, ..., progress_cb: Callable[[ProgressEvent], None] | None = None): ...
    # edit() 内部在 4 步前后调用 self._emit(stage, status, duration_ms)
```

```
SSE 事件格式（统一 JSON 体）：
event: progress    data: {"stage":"analyzer","status":"done","duration_ms":2300}
event: llm         data: {"ts":"...","stage":"vlm.diagnose#1","model":"...","duration_ms":11193,"request":{...},"response":{...},"error":null}
event: done        data: {"task_id":"...","output_dir":"...","files":{...}}
event: error       data: {"task_id":"...","error":"..."}
event: ping        data: {}
```

## 设计风格

工作台/控制台风格（dashboard），整体走简洁专业、低饱和、信息密度适中的路线，参考 Linear / Vercel Dashboard 的克制感。组件库使用 Element Plus（最贴近"成熟稳重"工作台调性，Steps/Upload/Descriptions/Card 直接可用），不强行追求炫酷动画，重点在"信息一眼看清楚"。

## 整体布局

- 顶部 Header：左 Logo "Photo Agent"，右 GitHub 链接占位。
- 左侧 Sider（240px）：导航——"新建任务" / "历史任务"，底部小字显示当前 VLM 模型与连接状态。
- 主区域 Content：根据路由切换。

## 页面规划（3 个）

### 1. 新建任务（/）

- 顶部大卡片：Upload 拖拽区（接受 .jpg/.jpeg），下方风格选择（Select 下拉 + 自定义输入二选一），"启用 VLM"开关，"开始处理"主按钮（primary, 蓝）。
- 右侧小卡片：风格预览（从 `/api/styles` 拉，hover 展示描述）。

### 2. 任务详情（/tasks/:id）

- 顶部 PipelineStepper：4 步横向 Steps，每步带状态色 + 耗时 chip。整体进行中时主步骤蓝色脉冲。
- 主体两栏：
- 左 60%：ResultPanel——任务进行中显示 loading 占位；done 后展示成片大图、compare.jpg 横向对比、Tabs 切换 Recipe JSON / Markdown 报告 / 下载（XMP）。
- 右 40%：LlmCallList——倒序时间线，每条 LlmCallCard 展示 model+stage+耗时 chip+token usage；点击展开折叠 request.messages（system/user 文本可见，图片字段显示"image (base64 omitted, total N chars)"），response.choices[0].message.content 默认全显，reasoning 部分折叠。
- 底部状态条：当前 SSE 连接状态、心跳。

### 3. 历史任务（/history）

- Table 列表：缩略图（成片）/任务名（task_id）/风格意图/创建时间/状态/自愈次数/操作（查看 / 打开输出目录链接）。
- 点击行进入 /tasks/:id（详情页静态模式：不订阅 SSE，直接读 llm.jsonl 全量与 recipe.json）。

## 单页块规则

- 每个页面均含顶部 Header + 左侧 Sider，主区域 Content 切换。
- 任务详情页关键块：进度 Stepper / 结果面板 / LLM 流 / 状态条，4 块。

## 交互细节

- 上传后立即跳转详情页并 attach SSE，进度逐项点亮。
- LLM 卡片新条目从顶部"滑入"（Element 自带过渡），最多保留 50 条，超出折叠。
- 任务失败时，Stepper 红色高亮失败步骤，结果面板显示降级提示（沿用 `vlm_fallback_reason`）。
- 整体响应式：≥1280 双栏，<1280 自动堆叠为单列。

## Agent Extensions

### Skill

- **vue**
- Purpose: 指导前端 `webui/` 子项目的 Vue 3 + Vite + TypeScript + Pinia + Element Plus 工程搭建、组件设计与 SSE/EventSource 集成。
- Expected outcome: 三个页面（Upload/TaskDetail/History）+ 四个核心组件（PipelineStepper/LlmCallList/LlmCallCard/ResultPanel）落地可运行，构建产物输出到 `src/photo_agent/webui/static/`。

### SubAgent

- **code-explorer**
- Purpose: 在前端开发阶段需要交叉确认后端接口契约或 schema 时，跨文件检索 `routes.py` / `schemas.py` / `pipeline.py` 等以保证前后端字段一致。
- Expected outcome: 前端类型定义与后端 Pydantic 模型 100% 对齐，无 any 漂移。