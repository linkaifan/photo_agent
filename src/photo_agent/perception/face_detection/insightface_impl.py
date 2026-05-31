"""InsightFace 人脸检测器实现。

使用 buffalo_l 包：
- 检测：RetinaFace 10G
- 关键点：106 点
- 年龄 / 性别：自带

权重位置：weights/insightface/models/buffalo_l/
首次使用前请按 weights/README.md 命令下载。
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..core.base import BaseVisionModel
from ..core.device import DeviceKind
from ..core.registry import register
from ..core.types import FaceInfo

_DOWNLOAD_HINT = (
    "未找到 InsightFace 权重。请运行：\n"
    "  mkdir -p weights/insightface\n"
    "  python -c \"import insightface; "
    "insightface.app.FaceAnalysis(name='buffalo_l', "
    "root='weights/insightface').prepare(ctx_id=0)\""
)


@register("face_detector", "insightface")
class InsightFaceDetector(BaseVisionModel):
    """InsightFace buffalo_l 封装。"""

    capability = "face_detector"
    name = "insightface"

    def __init__(self, *, det_size: tuple[int, int] = (640, 640), **kwargs) -> None:
        super().__init__(**kwargs)
        self._det_size = det_size
        self._app = None  # 真正的 FaceAnalysis 实例（_load 后填充）

    # ---------- 必须实现 ----------

    def _load(self, device: DeviceKind) -> None:
        # 检查权重目录是否存在（buffalo_l 会被 InsightFace 解压成 models/buffalo_l/）
        root = self.weights_root / "insightface"
        models_dir = root / "models" / "buffalo_l"
        if not models_dir.exists() or not any(models_dir.iterdir()):
            raise FileNotFoundError(_DOWNLOAD_HINT)

        # 延迟 import，避免没装 insightface 时本模块整体爆掉
        try:
            import insightface  # type: ignore
        except ImportError as e:
            raise ImportError(
                "未安装 insightface。请用 conda env create -f environment.yml "
                "重建环境，或 pip install insightface==0.7.3"
            ) from e

        providers = (
            ["CUDAExecutionProvider", "CPUExecutionProvider"]
            if device == "cuda"
            else ["CPUExecutionProvider"]
        )
        ctx_id = 0 if device == "cuda" else -1

        self._app = insightface.app.FaceAnalysis(
            name="buffalo_l",
            root=str(root),
            providers=providers,
        )
        self._app.prepare(ctx_id=ctx_id, det_size=self._det_size)
        self.logger.info(
            "InsightFace 就绪：providers=%s, det_size=%s", providers, self._det_size
        )

    def _unload(self) -> None:
        # InsightFace/onnxruntime session 没暴露显式释放接口，靠 GC + empty_cache
        self._app = None

    # ---------- 业务 API ----------

    def detect(self, img: np.ndarray) -> list[FaceInfo]:
        self.ensure_loaded()
        if img is None or img.size == 0:
            return []

        faces = self._app.get(img)  # 返回 insightface.app.common.Face 列表
        results: list[FaceInfo] = []
        for f in faces:
            x1, y1, x2, y2 = (int(v) for v in f.bbox)
            kps = np.asarray(f.kps if f.kps is not None else [], dtype=np.float32)
            gender_str = None
            if getattr(f, "sex", None) is not None:
                gender_str = "M" if f.sex == "M" else "F"
            results.append(
                FaceInfo(
                    bbox=(x1, y1, x2, y2),
                    kps=kps,
                    det_score=float(getattr(f, "det_score", 0.0)),
                    age=int(f.age) if getattr(f, "age", None) is not None else None,
                    gender=gender_str,
                )
            )
        # 按置信度降序
        results.sort(key=lambda x: x.det_score, reverse=True)
        return results
