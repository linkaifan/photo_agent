---
description: 写新代码 / 重构 / 加测试 / 不确定该用 BaseModel 还是 dataclass / 不确定怎么打日志或抛异常时阅读
last_verified_commit: 85a089f
---

# 30 · 编码约定

## 何时读这份文档

- 写新模块 / 新文件
- 重构现有代码
- 加单测
- 不确定 Pydantic 还是 dataclass / logger 怎么拿 / 异常怎么抛

## 1. 数据建模：BaseModel vs dataclass

| 用 `BaseModel` | 用 `@dataclass` |
|---|---|
| 跨阶段契约（Recipe / Diagnosis / CheckResult / ProgressEvent） | perception 层轻量类型（FaceInfo / PerceptionResult / ModelsConfig） |
| 需要序列化（JSON 出入） | pipeline 内部返回值（EditResult） |
| 字段需要校验 | 只是结构化数据载体，无需校验 |
| `models/` 下 | `perception/core/types.py` 或本地用 |

**规则**：选型已成型，**不要互转**。改 BaseModel ↔ dataclass 是契约变更。

## 2. Pydantic v2 风格

```python
from pydantic import BaseModel, Field

class Foo(BaseModel):
    name: str
    score: float = Field(default=0.0, ge=0, le=1)
```

- 用 `Field(default=...)` 不要用 mutable default
- 嵌套模型直接类型标注，不要手动 `validator` 拆解
- 序列化：`model.model_dump()` / 反序列化：`Foo.model_validate(d)`（不用 v1 的 `dict()` / `parse_obj`）

## 3. Type Hints（强约定）

```python
from __future__ import annotations  # 文件头必加

def foo(items: list[str], opt: int | None = None) -> dict[str, float]:
    ...
```

- **全量 type hints**，包括返回值
- PEP 604：`X | None` 不要 `Optional[X]`
- 内置泛型：`list[T]` / `dict[K,V]` 不要 `List/Dict`

## 4. Logging（统一入口）

```python
from photo_agent.utils.logging import get_logger
log = get_logger(__name__)
log.info("加载完成: %s", name)
```

- 业务模块**必须**用 `get_logger(__name__)`
- perception 层例外：用 `logging.getLogger("photo_agent.perception.<name>")` 命名空间约定
- 用 `%s` 占位不要用 f-string（lazy formatting，性能更好）
- INFO 级别给"用户能看懂"的进度，DEBUG 给开发细节，WARNING 给降级/兜底

## 5. 错误处理（无自定义异常）

```python
# ✅ 现行约定
raise FileNotFoundError(f"权重缺失: {path}，请运行 `python -c 'import insightface...'`")
raise ValueError(f"未知风格: {name}，可选: {list(library)}")

# ❌ 不要自定义异常类
class PhotoAgentError(Exception): ...   # 不要
```

- 用原生 `RuntimeError` / `KeyError` / `FileNotFoundError` / `ImportError` / `ValueError`
- **错误信息必须含修复指引**（命令行 / 配置项 / 文档链接）
- VLM 失败走 `neutral_diagnosis` 降级，不要抛
- 自愈达上限输出当前最好版 + WARNING 日志，不要抛
- WebUI 用 FastAPI 的 `HTTPException`

## 6. 命名约定

| 元素 | 风格 | 例 |
|---|---|---|
| 模块/函数/变量 | snake_case | `face_detector.py`, `detect_faces()` |
| 类 | CamelCase | `PhotoAgent`, `FaceDetector` |
| Protocol 名 | = 能力名 | `FaceDetector`, `Operator`, `Checker` |
| 实现类后缀 | `Detector`/`Operator`/`Checker` | `InsightFaceDetector`, `WBOperator` |
| 私有 | `_xxx` | `_load_impl`, `_engine` |
| 常量 | UPPER_SNAKE | `MAX_HEAL_ROUNDS = 3` |

## 7. 文件骨架模板

```python
"""模块一句话说明。

更详细的多行说明（可选）。
"""
from __future__ import annotations

from photo_agent.utils.logging import get_logger

log = get_logger(__name__)


class Something:
    """类的一句话说明。"""

    def __init__(self, ...) -> None:
        ...
```

## 8. 测试约定

- 测试文件 `tests/test_<module>.py`
- 用 `pytest`，不要 unittest 风格
- 不在测试里真加载视觉模型权重（参考 `test_perception_smoke.py`）
- e2e 测试用 `--no-vlm` flag 跑（参考 `test_pipeline_e2e.py`）

## 9. 提交前自检（建议）

```bash
pytest                      # 必过
python -c "from photo_agent.cli import app"   # import 能通
```
