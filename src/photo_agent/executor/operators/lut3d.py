"""3D LUT 算子：加载 .cube 文件，三线性插值应用。

为避免引入额外依赖，自己实现 .cube 解析与三线性插值。
LUT 文件不存在或解析失败 → 跳过（不报错，仅 warning）。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np

from photo_agent.config import get_settings
from photo_agent.executor.base import Operator
from photo_agent.models.recipe import Recipe
from photo_agent.utils.logging import get_logger

log = get_logger(__name__)


class Lut3DOperator:
    name = "lut3d"

    def apply(self, img: np.ndarray, recipe: Recipe) -> np.ndarray:
        s = recipe.style
        if not s.lut or s.lut_strength <= 0:
            return img

        lut_path = _resolve_lut_path(s.lut)
        if lut_path is None:
            log.warning(f"[Lut3D] LUT 文件不存在: {s.lut}")
            return img

        cube = _load_cube(lut_path)
        if cube is None:
            return img

        applied = _apply_lut_trilinear(img, cube)
        if s.lut_strength >= 1.0:
            return applied
        # 与原图按比例混合
        return img * (1.0 - s.lut_strength) + applied * s.lut_strength


# --------- LUT 文件查找 ---------
def _resolve_lut_path(name: str) -> Optional[Path]:
    p = Path(name)
    if p.is_absolute() and p.exists():
        return p
    luts_dir = get_settings().luts_dir
    candidate = luts_dir / name
    if candidate.exists():
        return candidate
    # 试加 .cube 后缀
    if not name.lower().endswith(".cube"):
        candidate2 = luts_dir / f"{name}.cube"
        if candidate2.exists():
            return candidate2
    return None


# --------- .cube 解析（带缓存） ---------
@lru_cache(maxsize=8)
def _load_cube(path: Path) -> Optional[np.ndarray]:
    """解析 .cube 文件为 (N, N, N, 3) ndarray，索引为 (b, g, r)。"""
    try:
        size: Optional[int] = None
        domain_min = np.array([0.0, 0.0, 0.0])
        domain_max = np.array([1.0, 1.0, 1.0])
        values: list[list[float]] = []
        with path.open("r", encoding="utf-8") as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                tokens = line.split()
                head = tokens[0].upper()
                if head == "LUT_3D_SIZE":
                    size = int(tokens[1])
                elif head == "DOMAIN_MIN":
                    domain_min = np.array([float(x) for x in tokens[1:4]])
                elif head == "DOMAIN_MAX":
                    domain_max = np.array([float(x) for x in tokens[1:4]])
                elif head in ("LUT_1D_SIZE", "TITLE"):
                    continue
                else:
                    if len(tokens) >= 3:
                        try:
                            values.append([float(tokens[0]), float(tokens[1]), float(tokens[2])])
                        except ValueError:
                            continue
        if size is None or not values:
            log.warning(f"[Lut3D] {path.name} 无 LUT_3D_SIZE 或数据")
            return None
        n = size
        if len(values) != n * n * n:
            log.warning(f"[Lut3D] {path.name} 数据长度不符: 期望 {n**3}，实际 {len(values)}")
            return None
        arr = np.array(values, dtype=np.float32).reshape(n, n, n, 3)
        # 归一化到 0-1（基于 domain_min/max）
        # cube 输入索引为 R 最快变化（标准），重排为 (b, g, r) 索引方便 numpy 取值
        arr = arr.transpose(2, 1, 0, 3)
        # domain 处理（通常都是 0-1）
        if not np.allclose(domain_min, 0) or not np.allclose(domain_max, 1):
            arr = (arr - domain_min) / (domain_max - domain_min + 1e-9)
        return arr
    except Exception as e:
        log.warning(f"[Lut3D] 解析失败 {path}: {e}")
        return None


# --------- 三线性插值 ---------
def _apply_lut_trilinear(img: np.ndarray, cube: np.ndarray) -> np.ndarray:
    """img float32 RGB 0-1，cube 索引为 (b, g, r)。"""
    n = cube.shape[0]
    last = n - 1

    # 取每像素 RGB → 索引
    r = np.clip(img[..., 0], 0.0, 1.0) * last
    g = np.clip(img[..., 1], 0.0, 1.0) * last
    b = np.clip(img[..., 2], 0.0, 1.0) * last

    r0 = np.floor(r).astype(np.int32)
    g0 = np.floor(g).astype(np.int32)
    b0 = np.floor(b).astype(np.int32)
    r1 = np.minimum(r0 + 1, last)
    g1 = np.minimum(g0 + 1, last)
    b1 = np.minimum(b0 + 1, last)

    fr = (r - r0)[..., None]
    fg = (g - g0)[..., None]
    fb = (b - b0)[..., None]

    # 取 8 个角点（cube[b, g, r]）
    c000 = cube[b0, g0, r0]
    c100 = cube[b1, g0, r0]
    c010 = cube[b0, g1, r0]
    c110 = cube[b1, g1, r0]
    c001 = cube[b0, g0, r1]
    c101 = cube[b1, g0, r1]
    c011 = cube[b0, g1, r1]
    c111 = cube[b1, g1, r1]

    # 三线性插值
    c00 = c000 * (1 - fr) + c001 * fr
    c01 = c010 * (1 - fr) + c011 * fr
    c10 = c100 * (1 - fr) + c101 * fr
    c11 = c110 * (1 - fr) + c111 * fr
    c0 = c00 * (1 - fg) + c01 * fg
    c1 = c10 * (1 - fg) + c11 * fg
    out = c0 * (1 - fb) + c1 * fb
    return out.astype(np.float32)
