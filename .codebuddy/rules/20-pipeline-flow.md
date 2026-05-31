---
description: 修改 analyzer/planner/executor/checker/reporter/exporter 任一阶段 / 改动跨阶段数据流 / 调试自愈循环 / 加新算子或检查器时阅读
last_verified_commit: 85a089f
---

# 20 · Pipeline 数据流

## 何时读这份文档

- 修改 `analyzer/`、`planner/`、`executor/`、`checker/`、`reporter/`、`exporter/` 任一目录
- 改动跨阶段传递的数据结构
- 调试自愈循环 / VLM 降级 / 进度事件
- 加新算子（Operator）或新检查器（Checker）

## 阶段时序

```mermaid
%%{init: {'theme':'base','themeVariables':{'background':'#ffffff','primaryColor':'#e8f4ff','primaryBorderColor':'#1f6feb','primaryTextColor':'#0b1f3a','lineColor':'#1f6feb','fontSize':'13px'}}}%%
sequenceDiagram
    autonumber
    participant CLI
    participant PA as PhotoAgent
    participant AN as analyzer
    participant PL as planner
    participant EX as executor
    participant CH as checker
    participant RP as reporter+exporter

    CLI->>PA: edit(jpg, style)
    PA->>AN: analyze() → Diagnosis
    PA->>PL: plan(Diagnosis, style) → Recipe
    loop 自愈循环 (max 3)
        PA->>EX: apply(Recipe, img) → ndarray
        PA->>CH: check(ndarray) → CheckReport
        alt has issues
            CH-->>PL: RecipePatch
            PL-->>PA: Recipe' (合并 patch)
        else clean
            Note over PA: 跳出循环
        end
    end
    PA->>RP: write five-set → output/
    PA-->>CLI: EditResult
```

## 关键数据结构清单

| 结构 | 类型 | 文件 | 阶段 |
|---|---|---|---|
| `Diagnosis` | BaseModel | `models/diagnosis.py` | analyzer 出 |
| `ImageIssue` | BaseModel | 同上（嵌套） | analyzer 出 |
| `ObjectiveMetrics` | BaseModel | 同上 | analyzer 出 |
| `Recipe` | BaseModel | `models/recipe.py` | planner 出 |
| `WhiteBalance` / `GlobalAdjust` / `HSLAdjust` / `CurveAdjust` / `StyleAdjust` / `RecipeMeta` | BaseModel（Recipe 嵌套） | 同上 | planner 出 |
| `CheckResult` / `CheckReport` / `RecipePatch` | BaseModel | `models/check_result.py` | checker 出 |
| `ProgressEvent` | BaseModel | `models/progress.py` | 任意阶段 emit |
| `EditResult` | **`@dataclass`** | `pipeline.py` | PhotoAgent 返回值 |

> ⚠️ 改动这些结构属于"契约变更"——必须确认所有上下游适配，并同步改 `tests/test_pipeline_e2e.py`。

## Stage 枚举（权威）

```python
# src/photo_agent/models/progress.py
Stage = Literal["analyzer", "planner", "executor", "reporter"]
```

注意：**没有 `exporter` stage**，导出操作并入 reporter 步内一次性落盘。

## Executor 算子链

```
WhiteBalance → Exposure → HSL → Curve → LUT3D → Grain → Vignette
```

- 每个算子实现 `Operator` Protocol（`executor/base.py`）
- 算子顺序由 `executor/pipeline.py` 编排，不要在算子内部隐式依赖前一个的状态
- 加新算子：`operators/<name>.py` + 在 pipeline 中注册顺序 + 加 unit test

## Checker 责任链

- 4 个内置检查器：高光裁切 / 阴影裁切 / 色彩溢出 / 白平衡漂移
- 每个 Checker 实现 `Checker` Protocol（`checker/base.py`），输出 `CheckResult` + 可选 `RecipePatch`
- `HealingLoop` 上限 3 次（`checker/chain.py`）——超过输出**当前最优**版本 + warning，**不抛错**

## VLM 降级路径（必须保持）

```
analyzer.analyzer.diagnose()
  ├─ 正常: VLMClient.complete() → 解析 JSON → Diagnosis
  └─ 异常: 返回 neutral_diagnosis（中性诊断，不影响后续阶段）
```

不要在 analyzer 之外的地方调 VLM；不要让 VLM 失败让整个 pipeline 崩。

## 进度事件 emit 规则

每阶段 emit `start` → `done`（含 `duration_ms`）；失败 emit `error`。
WebUI 通过 SSE (`webui/sse.py`) 转推给前端。

## 加新阶段？大概率不需要

如果你觉得需要加阶段，先读 `90-dont-do-list.md` 第 6 条。
真要加：必须同步改 `Stage` Literal、`pipeline.py` 编排、SSE 事件、所有 e2e 测试。
