---
description: 任何"重构 / 重写 / 统一 / 优化 / 大改"类动作前必读 / 不确定能不能动某个模块时阅读
last_verified_commit: 85a089f
---

# 90 · 禁止事项清单

> ⚠️ 这是 photo_agent 项目里**最重要的一份文档**。
> AI 协作者最容易踩的坑就是"自作主张重构 / 把项目改成自己习惯的样子"。
> 看到下面任何一条触发场景，**先停一下**，确认是否真的必要。

## Top 10 禁忌

### 1. 不要重写已有模块

✗ "我觉得 analyzer 写得不够优雅，重写一遍"
✓ 优先做最小化修改，保留现有结构

不写 SOTA，写**能跑稳的代码**。模块设计是 ADR 决策的结果，不是随手写的。

### 2. 不要把 `@dataclass` 升级为 `BaseModel`，或反之

选型有意为之（详见 `30-coding-conventions.md` §1）：

- `models/` 下用 BaseModel（跨阶段契约 + 序列化）
- `perception/core/types.py` 和 `EditResult` 用 dataclass（轻量内部类型）

互转 = 契约变更 = 一系列连锁反应。

### 3. 不要在 `perception/` 里写业务逻辑

`perception/` 只暴露视觉能力 Protocol（"检测人脸"、"分割主体"），
**不知道**有 Recipe / Diagnosis / 风格库。

✗ 在 `face_detection/insightface_impl.py` 里读 yaml 风格配置
✓ 业务逻辑全部在 analyzer/executor 里，调用 `PerceptionEngine`

### 4. 不要预加载视觉模型 / 不要在 `__init__` 加载权重

必须**懒加载**：第一次实际调用时才 `_load_impl()`。
`config/models.yaml` 的 `warmup_on_start` 永远保持 `false`。

理由：A100 现实显存约束（详见 `10-perception-layer.md`）+ 每次跑通可能不需要全部模型。

### 5. 不要碰 `webui/static/`

该目录由前端 build 产出（`webui/` Vite 项目），不要手写 HTML/JS 进去。
`.gitignore` 已忽略 `static/index.html` 与 `static/assets/`。

### 6. 不要新增 pipeline 阶段

4 个阶段（analyzer/planner/executor/reporter）+ 自愈循环 已经覆盖了照片修图全流程。
新阶段 = 改 `Stage` Literal + 改编排 + 改 SSE + 改所有 e2e 测试，**收益极少**。

如果真的需要：先写 ADR，等用户确认。

### 7. 不要引入自定义异常类

```python
# ✗ 不要
class PhotoAgentError(Exception): ...

# ✓ 用原生 + 友好错误信息
raise FileNotFoundError(f"权重缺失: {path}，请运行 `huggingface-cli download ...`")
```

理由：项目体量小，多一层异常体系反而增加阅读成本。

### 8. 不要引入 uv / poetry / pdm

环境管理已统一到 conda（详见 `docs/adr/0001-uv-to-conda-migration.md`）。
`pyproject.toml` 仅用于 `pip install -e .` 安装项目本体，**不要拿它做完整环境管理**。

### 9. 不要让 VLM 失败导致 pipeline 崩

VLM 失败 → 走 `neutral_diagnosis` 降级路径，pipeline 继续。
✗ 在 analyzer 之外的地方调 VLM
✗ 让 `openai.APIError` 直接冒泡到 CLI

### 10. 不要在测试里真加载视觉模型权重

参考反例：`test_perception_smoke.py` 只验注册表 + 懒加载行为，不触发推理。
理由：CI 没有权重文件，且推理慢。

## 重构白名单（这些可以放手做）

- 修 bug：行为不符合预期 → 改之
- 加测试覆盖：欢迎
- 文档纠错 / 补充：欢迎
- 加新算子（在 `executor/operators/`）：按现有模式即可
- 加新检查器（在 `checker/checkers/`）：按现有模式即可
- 加新风格（`config/styles/*.yaml`）：欢迎
- 实装 perception 未实装能力：按 `10-perception-layer.md` 四步法

## 不确定就问

不确定要不要动 → 先看上面这 10 条 → 还不确定 → **问用户**，不要自行决定。
