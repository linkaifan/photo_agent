# 0001 · uv → conda 环境管理迁移

- Status: **Accepted**
- Date: 2026-05
- Last verified: commit `85a089f`

## 背景

项目早期用 uv 管理 Python 环境，初衷是"现代、快、纯 pip 生态"。
落地 perception 层后遇到硬约束：

- **CUDA toolkit 与 PyTorch 必须版本对齐**（cu121 + torch 2.3.1），uv 装的是 PyPI wheel，对 CUDA runtime 假设 host 系统已就位
- `onnxruntime-gpu` / `insightface` 在不同 CUDA 版本下需要不同 wheel
- 团队成员 host 环境差异大（A100 / 3090 / CPU-only），uv 无法管理 system-level CUDA

结论：**Python 包是表象，CUDA 才是硬通货**，需要能管 CUDA 的工具。

## 候选方案

| 方案 | 利 | 弊 |
|---|---|---|
| A. 保留 uv + Docker | 隔离彻底 | dev 体验差、镜像大、冷启慢 |
| B. **迁移 conda + cu121 channel** | CUDA 一站式管理，PyTorch 官方推荐 | 启动比 uv 慢、conda-forge 部分包旧 |
| C. uv 装 Python 包 + 手动 CUDA | 灵活 | 团队成员每个人装一遍，文档负担重 |

## 决定

选 **B**：迁移到 conda，用 `environment.yml` 一键创建环境。
- conda 段管 Python + CUDA toolkit + 主流科学计算栈
- pip 段补 conda 没有的（openai / sse-starlette / json-repair / cu121 wheel torch）
- `pyproject.toml` 降级为"项目源码本体安装器"（`pip install -e .`），不再承担完整环境管理

## 后果

- ✅ 团队成员开箱即用：`conda env create -f environment.yml` 单命令搞定
- ✅ CUDA 版本统一在 environment.yml 锁死
- ⚠️ 失去 uv 的速度优势（创建环境时间从 ~10s 涨到 ~3min）
- ⚠️ 不再支持 `uv sync` / `uv lock` 工作流
- 🔁 可逆：仍可回退到 uv，但需重新解决 CUDA 管理问题

后续禁忌：详见 `.codebuddy/rules/90-dont-do-list.md` 第 8 条。
