# 0002 · Perception 层 Protocol + Registry 设计

- Status: **Accepted**
- Date: 2026-05
- Last verified: commit `85a089f`

## 背景

修图 Agent 未来需要接入 7+ 个视觉模型（人脸检测/分割/抠图/分割/去噪/超分/美感打分）。
每个能力都有多个候选实现（如人脸检测：InsightFace / YOLO-face / MediaPipe），且：

- 团队希望"换/加模型零业务侵入"
- A100 显存不够同时加载所有模型，需要懒加载 + 卸载
- 不同实现的依赖不一样（torch / onnxruntime / mmcv），不能强制装全

需要一种**面向能力而非实现**的接入方式。

## 候选方案

| 方案 | 利 | 弊 |
|---|---|---|
| A. if-else 分发 | 直观，0 抽象成本 | 加新模型改一堆 if，业务侵入 |
| B. **Protocol + Registry + Engine** | 业务只 import Engine，实现可插拔 | 多一层抽象，新人需理解 |
| C. 通用插件框架（pluggy / stevedore） | 工业级 | 杀鸡用牛刀，外部依赖 |

## 决定

选 **B**：

- **Protocol** (`perception/core/protocols.py`)：每个能力一个 `@runtime_checkable` Protocol（FaceDetector / Matter / ...）
- **Registry** (`perception/core/registry.py`)：`@register("capability","name")` 装饰器自动注册
- **Engine** (`perception/core/engine.py`)：`from_config(yaml)` 按声明懒加载实例，业务唯一入口
- **配置中心**：`config/models.yaml` 一行决定每个能力用谁

加新模型 = 新建 `<impl>_impl.py` + `@register(...)` + 改 yaml 一行（详见 `perception/README.md` 四步法）。

## 后果

- ✅ 业务侧零侵入：analyzer/executor 只 import `PerceptionEngine`
- ✅ 显存友好：懒加载 + `unload_all()` + 自动 CPU 降级
- ✅ 测试友好：注册表可直接 mock，不必真加载权重（见 `test_perception_smoke.py`）
- ⚠️ 多一层抽象，加新能力前需先理解 Protocol/Registry 三件套
- 🔁 不可轻易回退：6 个能力都依赖这套结构，回退成本高

相关禁忌：详见 `.codebuddy/rules/90-dont-do-list.md` 第 3、4 条。
