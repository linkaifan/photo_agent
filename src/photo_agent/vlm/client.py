"""VLMClient 抽象接口（适配器模式）。

未来切到 Claude / GPT-4V / 其他模型，只新增一个 adapter 文件即可，
业务层不动。
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from photo_agent.models.diagnosis import Diagnosis, ObjectiveMetrics


class VLMClient(Protocol):
    """所有 VLM 适配器实现此接口。"""

    def diagnose(
        self,
        image_path: Path,
        user_intent: str,
        exif: dict,
        metrics: ObjectiveMetrics,
    ) -> Diagnosis:
        """看图 + 用户意图 + 客观指标 → 结构化诊断。

        实现要求：
        - 内部必须捕获所有异常（网络/超时/JSON 解析失败）
        - 失败时返回 neutral_diagnosis(...) 而非抛错
        - 诊断字段必须经 pydantic 严格校验
        """
        ...
