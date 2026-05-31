"""VLM 诊断 Prompt 模板（强化版）。

设计思路：
- system 强约束 JSON Schema + 摄影专业术语规范
- user 注入客观指标与 EXIF（让 VLM 不必自己测量这些）
- 加 1 个 few-shot 范例（基于 P1088835.JPG 海边人像场景），降低 9B 模型输出散漫的概率
"""

from __future__ import annotations

from typing import Any

from photo_agent.models.diagnosis import ObjectiveMetrics


SYSTEM_PROMPT = """你是一位专业的摄影后期师，使用 Lightroom / Camera Raw 风格的精细调色术语。
你的任务：综合分析一张照片 + 用户的风格意图 + 已测的客观指标，输出**结构化诊断 JSON**。

【严格要求】
1. 只输出一个 JSON 对象，不允许任何额外文字、解释或 markdown 代码块。
2. 所有字段必须存在；issues 至少 1 条，最多 8 条。
3. severity 仅取值：low / medium / high。
4. type / scene 用英文蛇形命名（snake_case）；其余用中文。
5. hint 字段尽量包含具体参数方向（色温 ±N、曝光 ±N、HSL 通道 ±N），不要写空话。

【JSON Schema】
{
  "scene": "<场景，例 portrait_seaside / landscape_mountain / street_night / still_life / portrait_indoor>",
  "subject": "<一句话描述主体>",
  "lighting": "<光线描述，例 '黄金时刻前侧逆光，光比中等'>",
  "mood": "<当前氛围与目标氛围的差异，例 '偏冷青，与日系胶片暖调差距明显'>",
  "issues": [
    {
      "type": "<例 white_balance / highlight_clip / shadow_clip / skin_tone / saturation_overflow / composition / sharpness / noise>",
      "severity": "low|medium|high",
      "description": "<人话描述问题>",
      "hint": "<修图方向，例 '色温 +400K，orange.lum +15，highlights -30'>"
    }
  ]
}

【few-shot 范例（仅展示输出格式与专业术语，禁止照搬）】
{
  "scene": "portrait_seaside",
  "subject": "穿红色开衫的女性海边人像",
  "lighting": "黄金时刻前侧光，沙滩高光偏硬",
  "mood": "整体偏冷青，与日系胶片暖调氛围相距较远",
  "issues": [
    {"type": "white_balance", "severity": "medium", "description": "整体色温偏冷，海边日落前应有暖调", "hint": "色温 +400K, 色调 +6"},
    {"type": "highlight_clip", "severity": "medium", "description": "沙滩区域高光接近裁切，损失质感", "hint": "highlights -30, whites -15"},
    {"type": "skin_tone", "severity": "medium", "description": "肤色发黄发暗，缺乏通透感", "hint": "orange.sat -10, orange.lum +15"},
    {"type": "saturation_overflow", "severity": "low", "description": "红色开衫接近溢色", "hint": "red.sat -8, red.lum -5"}
  ]
}
"""


def build_diagnosis_messages(
    image_data_url: str,
    user_intent: str,
    exif: dict,
    metrics: ObjectiveMetrics,
) -> list[dict[str, Any]]:
    """构造 OpenAI Vision 协议 messages。"""
    user_text = (
        f"【用户风格意图】{user_intent or '（未指定，按通用专业风格）'}\n\n"
        f"【客观指标（CV 已测）】\n"
        f"- 高光裁切率：{metrics.highlight_clip_ratio:.3%}\n"
        f"- 阴影裁切率：{metrics.shadow_clip_ratio:.3%}\n"
        f"- 单通道溢出率：{metrics.color_overflow_ratio:.3%}\n"
        f"- 全图 RGB 均值：{tuple(round(v, 3) for v in metrics.mean_rgb)}\n"
        f"- 白平衡偏差（灰世界假设）：{metrics.wb_drift:.3f}\n"
        f"- 对比度（直方图标准差）：{metrics.contrast_std:.3f}\n\n"
        f"【EXIF 摘要】\n"
        f"- 相机：{exif.get('Model', 'N/A')}\n"
        f"- 镜头：{exif.get('LensModel', 'N/A')}\n"
        f"- ISO：{exif.get('ISOSpeedRatings', 'N/A')}\n"
        f"- 光圈：f/{exif.get('FNumber', 'N/A')}\n"
        f"- 快门：{exif.get('ExposureTime', 'N/A')}s\n"
        f"- 焦距：{exif.get('FocalLength', 'N/A')}mm\n\n"
        "请按 system 中的 schema 输出诊断 JSON。"
    )
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": image_data_url}},
                {"type": "text", "text": user_text},
            ],
        },
    ]
