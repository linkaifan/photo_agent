# Perception · 视觉模型层开发指南

## 设计原则

> **业务只认接口（"我要一张皮肤掩膜"），不认实现（BiSeNet 还是 SegFormer）。**

三件套：

- **Protocol（接口）** — `core/protocols.py` 定义"做什么"
- **Registry（注册表）** — `core/registry.py` 用 `@register("能力","名字")` 自动入表
- **YAML（声明式选择）** — `config/models.yaml` 写一行就切实现

业务层只 import `PerceptionEngine`。

---

## 加新模型 · 四步法

以"用 YOLO-face 替换 InsightFace"为例：

1. **新建实现文件** `perception/face_detection/yoloface_impl.py`
2. **实现 FaceDetector 协议**（`detect()` / `unload()`），继承 `BaseVisionModel`
3. **加注册装饰器** `@register("face_detector", "yoloface")`
4. **改配置** `config/models.yaml` 把 `face_detector: insightface` 改成 `yoloface`

完成 ✅。业务代码（analyzer / executor）一行不动。

---

## 已支持能力

| 能力 (capability) | Protocol | 已注册实现 |
| --- | --- | --- |
| `face_detector` | `FaceDetector` | `insightface` |
| `face_parser` | `FaceParser` | _未实装_ |
| `matter` | `Matter` | _未实装_ |
| `segmenter` | `Segmenter` | _未实装_ |
| `denoiser` | `Denoiser` | _未实装_ |
| `upscaler` | `Upscaler` | _未实装_ |
| `aesthetic` | `AestheticScorer` | _未实装_ |

---

## 显存策略

- **懒加载**：`BaseVisionModel.__init__` 不加载权重；首次调用前 `ensure_loaded()`
- **显式卸载**：`unload()` 释放显存；`PerceptionEngine.unload_all()` 一键清场
- **自动降级**：`device.py` 探测可用显存，不足时降到 CPU provider 并 warning
- **不预热**：`config/models.yaml` 中 `warmup_on_start: false`（默认）

---

## 目录结构

```
perception/
├── core/
│   ├── protocols.py    Protocol 定义（FaceDetector / FaceParser / ...）
│   ├── registry.py     ModelRegistry + @register
│   ├── base.py         BaseVisionModel（懒加载 / unload / 显存日志）
│   ├── device.py       GPU 探测 / 可用显存 / provider 选择
│   ├── types.py        FaceInfo / PerceptionResult / ModelsConfig
│   └── engine.py       PerceptionEngine（业务唯一接触点）
├── face_detection/
│   ├── __init__.py     触发 *_impl 导入完成注册
│   └── insightface_impl.py
└── README.md           本文件
```
