"""Qwen-VL 适配器：通过 OpenAI 兼容协议调用本地部署的 Qwen3.5-9B-VL。

关键工程考量：
- 入口失败必须降级，不能让 CLI 崩溃
- 模型名留空时自动从 /v1/models 探测
- 图片以 base64 data URL 传入（OpenAI Vision 协议）
- 输出强约束 JSON Schema，pydantic 校验失败也走降级
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from photo_agent.config import get_settings
from photo_agent.models.diagnosis import (
    Diagnosis,
    ImageIssue,
    ObjectiveMetrics,
    neutral_diagnosis,
)
from photo_agent.utils.llm_trace import record as trace_record
from photo_agent.utils.logging import get_logger

log = get_logger(__name__)


def _encode_image(path: Path) -> str:
    """读图为 base64 data URL。"""
    suffix = path.suffix.lower().lstrip(".")
    mime = "jpeg" if suffix in ("jpg", "jpeg") else suffix
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/{mime};base64,{data}"


class QwenVLAdapter:
    """Qwen-VL 适配器（OpenAI 兼容协议）。"""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        s = get_settings()
        self.base_url = base_url or s.vlm_base_url
        self.api_key = api_key or s.vlm_api_key
        self.timeout = timeout or s.vlm_timeout
        self.max_retries = max_retries if max_retries is not None else s.vlm_max_retries
        self._model = model or s.vlm_model  # 可能为空，懒加载探测
        self._client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key or "EMPTY",
            timeout=self.timeout,
        )

    # --------- 模型探测 ---------
    def _resolve_model(self) -> str:
        """模型名为空时从 /v1/models 探测第一个可用模型。"""
        if self._model:
            return self._model
        try:
            models = self._client.models.list()
            ids = [m.id for m in models.data]
            if not ids:
                raise RuntimeError("VLM /v1/models 返回空列表")
            self._model = ids[0]
            log.info(f"[VLM] 自动探测到模型: {self._model}")
        except Exception as e:
            # 探测失败也不抛，让 diagnose 走降级
            log.warning(f"[VLM] 模型探测失败: {e}")
            self._model = "qwen-vl"  # 占位名，调用时大概率仍会失败 → 降级
        return self._model

    # --------- 主入口 ---------
    def diagnose(
        self,
        image_path: Path,
        user_intent: str,
        exif: dict,
        metrics: ObjectiveMetrics,
    ) -> Diagnosis:
        """主入口：失败一定降级，绝不抛异常。

        重试策略：仅对"格式类"错误（JSON 解析失败 / pydantic 校验失败）重试，
        最多 self.max_retries 次。其它错误（网络、鉴权、模型探测等）直接降级。
        """
        from photo_agent.analyzer.prompts import build_diagnosis_messages  # 延迟导入避免循环

        try:
            model = self._resolve_model()
            messages = build_diagnosis_messages(
                image_data_url=_encode_image(image_path),
                user_intent=user_intent,
                exif=exif,
                metrics=metrics,
            )

            last_format_err: Exception | None = None
            total_attempts = self.max_retries + 1
            for attempt in range(1, total_attempts + 1):
                try:
                    raw = self._chat_once(model, messages, attempt=attempt)
                    payload = _parse_json_payload(raw)
                    return _payload_to_diagnosis(
                        payload=payload,
                        source=str(image_path),
                        exif=exif,
                        metrics=metrics,
                    )
                except (_FormatError, json.JSONDecodeError, ValidationError) as e:
                    last_format_err = e
                    log.warning(
                        f"[VLM] 第 {attempt}/{total_attempts} 次格式错误: "
                        f"{type(e).__name__}: {e}"
                    )
                    if attempt >= total_attempts:
                        raise

            # 理论不可达，保险
            raise last_format_err or RuntimeError("VLM 重试逻辑异常")

        except Exception as e:
            log.warning(f"[VLM] 调用失败，启用降级: {type(e).__name__}: {e}")
            d = neutral_diagnosis(str(image_path), exif, metrics)
            d.vlm_fallback_reason = f"{type(e).__name__}: {e}"
            return d

    # --------- 单次 chat 调用 ---------
    def _chat_once(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        attempt: int,
    ) -> str:
        """发起一次 chat，返回原始文本。网络/SDK 错误直接抛（不重试）。"""
        req_kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 1500,
        }
        resp = None
        err: BaseException | None = None
        import time as _time
        _t0 = _time.perf_counter()
        log.info(f"[VLM] 调用 {model}（第 {attempt} 次）")
        try:
            resp = self._client.chat.completions.create(**req_kwargs)
        except BaseException as ex:  # noqa: BLE001
            err = ex
            raise
        finally:
            trace_record(
                stage=f"vlm.diagnose#{attempt}",
                model=model,
                request_kwargs=req_kwargs,
                response=resp,
                error=err,
                duration_ms=int((_time.perf_counter() - _t0) * 1000),
            )

        raw = resp.choices[0].message.content or ""
        log.debug(f"[VLM] 原始返回: {raw[:300]}...")
        if not raw.strip():
            raise _FormatError("VLM 返回空内容")
        return raw


# --------- 解析辅助 ---------
class _FormatError(ValueError):
    """VLM 返回格式有问题（空内容、无 JSON 等），值得重试。"""


def _parse_json_payload(raw: str) -> dict[str, Any]:
    """从 LLM 输出抽取 JSON。

    容错策略（顺序）：
      1) 去掉 markdown ```json``` 包裹
      2) 截取首个 ``{`` 到最后一个 ``}`` 之间
      3) 优先 ``json.loads``；失败则用 ``json_repair`` 兜底（修复缺逗号、单引号等）
    都失败抛 ValueError，由上层决定重试 or 降级。
    """
    text = raw.strip()
    # 去 markdown 代码块
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    # 截到首个 { ... 最末 }
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise _FormatError(f"VLM 输出无 JSON: {raw[:200]}")
    candidate = text[start : end + 1]

    # 第一次尝试：标准 json
    try:
        return json.loads(candidate)
    except json.JSONDecodeError as e:
        log.info(f"[VLM] json.loads 失败，启用 json-repair 兜底: {e}")

    # 第二次尝试：json-repair
    try:
        from json_repair import repair_json  # 延迟导入，避免硬依赖在未安装时炸
    except ImportError as ie:
        raise _FormatError(f"json-repair 未安装且 JSON 解析失败: {ie}") from ie

    try:
        repaired = repair_json(candidate, return_objects=True)
    except Exception as e:  # noqa: BLE001
        raise _FormatError(f"json-repair 修复失败: {e}") from e

    if not isinstance(repaired, dict):
        raise _FormatError(
            f"json-repair 返回非 dict（type={type(repaired).__name__}），无法使用"
        )
    log.info("[VLM] json-repair 兜底成功 ✓")
    return repaired


def _payload_to_diagnosis(
    payload: dict[str, Any],
    source: str,
    exif: dict,
    metrics: ObjectiveMetrics,
) -> Diagnosis:
    """把 VLM JSON 转 Diagnosis；字段缺失走默认值，校验失败抛回上层降级。"""
    issues_raw = payload.get("issues") or []
    issues: list[ImageIssue] = []
    for it in issues_raw:
        try:
            issues.append(ImageIssue(**it))
        except (ValidationError, TypeError) as e:
            log.debug(f"[VLM] 跳过无效 issue: {it} ({e})")
    return Diagnosis(
        source=source,
        scene=str(payload.get("scene") or "general"),
        subject=str(payload.get("subject") or ""),
        lighting=str(payload.get("lighting") or ""),
        mood=str(payload.get("mood") or ""),
        issues=issues,
        metrics=metrics,
        exif=exif,
        vlm_used=True,
    )
