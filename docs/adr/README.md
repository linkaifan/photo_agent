# Architecture Decision Records

本目录记录 photo_agent 的关键架构决策。每篇 ADR ≤50 行，社区标准 4 段式：

```
# NNNN · 标题
- Status: Accepted | Superseded | Deprecated
## 背景        为什么要做这个决定？
## 候选方案    都考虑过哪些选项？
## 决定        选了谁？为什么？
## 后果        正/负面影响 + 后续可逆性
```

## 现有决策

| 编号 | 标题 | 状态 |
|---|---|---|
| [0001](0001-uv-to-conda-migration.md) | uv → conda 环境管理迁移 | Accepted |
| [0002](0002-perception-protocol-registry.md) | Perception 层 Protocol + Registry 设计 | Accepted |

## 何时新增 ADR

- 引入/替换主要工具链（环境管理 / 测试框架 / 部署方式）
- 关键模块的设计取舍（API 形态 / 数据建模方式）
- 外部依赖更换（VLM 厂商 / 视觉模型框架）

不要写超过 50 行——超了说明在写设计文档不是决策，挪到 `docs/design/`。
