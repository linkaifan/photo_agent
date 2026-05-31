"""Pipeline：编排 Analyzer → Planner → HealingLoop → Reporter+Exporter。

设计：
- 一个 PhotoAgent 类提供 .edit() 主入口
- 内部各模块通过依赖注入，方便测试时替换 mock
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from photo_agent.analyzer.analyzer import Analyzer
from photo_agent.checker.chain import HealingLoop
from photo_agent.config import get_settings
from photo_agent.exporter.recipe_json import write_recipe
from photo_agent.exporter.xmp_writer import write_xmp
from photo_agent.executor.pipeline import Executor
from photo_agent.models.progress import ProgressEvent, Stage, Status
from photo_agent.models.recipe import Recipe
from photo_agent.planner.recipe_builder import RecipeBuilder
from photo_agent.planner.style_library import StyleLibrary
from photo_agent.reporter.compare_image import make_compare
from photo_agent.reporter.markdown_writer import write_markdown
from photo_agent.utils.image_io import read_image, write_image
from photo_agent.utils.llm_trace import bind_output_dir, unbind
from photo_agent.utils.logging import get_logger
from photo_agent.vlm.client import VLMClient
from photo_agent.vlm.qwen_adapter import QwenVLAdapter

log = get_logger(__name__)

ProgressCallback = Callable[[ProgressEvent], None]


@dataclass
class EditResult:
    """edit() 的返回值。"""

    output_dir: Path
    edited_jpg: Path
    recipe_json: Path
    xmp: Path
    compare_jpg: Path
    report_md: Path
    recipe: Recipe


class PhotoAgent:
    """主编排器。"""

    def __init__(
        self,
        vlm: VLMClient | None = None,
        styles: StyleLibrary | None = None,
        executor: Executor | None = None,
        max_heal_iter: int | None = None,
        use_vlm: bool = True,
        progress_cb: ProgressCallback | None = None,
    ) -> None:
        s = get_settings()
        if vlm is None and use_vlm:
            vlm = QwenVLAdapter()
        self._analyzer = Analyzer(vlm=vlm)
        self._styles = styles or StyleLibrary()
        self._loop = HealingLoop(
            executor=executor or Executor(),
            max_iter=max_heal_iter if max_heal_iter is not None else s.max_heal_iterations,
        )
        self._progress_cb: ProgressCallback | None = progress_cb

    # --------- 进度回调（CLI 路径默认 None，零开销） ---------
    def _emit(
        self,
        stage: Stage,
        status: Status,
        *,
        duration_ms: int | None = None,
        message: str | None = None,
    ) -> None:
        if self._progress_cb is None:
            return
        try:
            self._progress_cb(
                ProgressEvent(
                    stage=stage,
                    status=status,
                    duration_ms=duration_ms,
                    message=message,
                )
            )
        except Exception as e:  # noqa: BLE001
            log.warning(f"[Pipeline] progress_cb 回调异常（忽略）: {e}")

    # --------- 主入口 ---------
    def edit(
        self,
        image_path: str | Path,
        user_intent: str,
        output_dir: str | Path | None = None,
    ) -> EditResult:
        s = get_settings()
        img_path = Path(image_path).resolve()
        out_dir = Path(output_dir) if output_dir else (s.output_dir / img_path.stem)
        out_dir = Path(out_dir).resolve()

        log.info(f"[Pipeline] 输入: {img_path.name}, 风格意图: '{user_intent}'")
        log.info(f"[Pipeline] 输出目录: {out_dir}")

        # 绑定 LLM 调用追踪文件
        out_dir.mkdir(parents=True, exist_ok=True)
        bind_output_dir(out_dir)

        # 1. Analyze
        log.info("[Pipeline] 1/4 Analyzer")
        self._emit("analyzer", "start")
        _t = time.perf_counter()
        img, diagnosis = self._analyzer.analyze(img_path, user_intent)
        self._emit("analyzer", "done", duration_ms=int((time.perf_counter() - _t) * 1000))

        # 2. Plan
        log.info("[Pipeline] 2/4 Planner（风格匹配 + Recipe 构建）")
        self._emit("planner", "start")
        _t = time.perf_counter()
        style = self._styles.match(user_intent)
        log.info(f"[Pipeline]   匹配风格: {style.name}")
        recipe = (
            RecipeBuilder(str(img_path))
            .with_user_intent(user_intent)
            .with_style(style)
            .with_diagnosis(diagnosis)
            .build()
        )
        self._emit(
            "planner",
            "done",
            duration_ms=int((time.perf_counter() - _t) * 1000),
            message=f"匹配风格: {style.name}",
        )

        # 3. Execute + Heal
        log.info("[Pipeline] 3/4 Executor + 自愈循环")
        self._emit("executor", "start")
        _t = time.perf_counter()
        out_img, final_recipe, _ = self._loop.run(img, recipe)
        self._emit(
            "executor",
            "done",
            duration_ms=int((time.perf_counter() - _t) * 1000),
            message=f"自愈次数: {final_recipe.meta.heal_iterations}",
        )

        # 4. Export
        log.info("[Pipeline] 4/4 Reporter + Exporter（落盘五件套）")
        self._emit("reporter", "start")
        _t = time.perf_counter()
        edited = out_dir / f"{img_path.stem}_edited.jpg"
        recipe_json = out_dir / "recipe.json"
        xmp = out_dir / f"{img_path.stem}.xmp"
        compare = out_dir / "compare.jpg"
        report = out_dir / "report.md"

        write_image(edited, out_img)
        write_recipe(recipe_json, final_recipe)
        write_xmp(xmp, final_recipe)
        make_compare(img, out_img, compare)
        write_markdown(report, diagnosis=diagnosis, recipe=final_recipe)
        self._emit("reporter", "done", duration_ms=int((time.perf_counter() - _t) * 1000))

        log.info(f"[Pipeline] 完成 ✓  → {out_dir}")
        unbind()
        return EditResult(
            output_dir=out_dir,
            edited_jpg=edited,
            recipe_json=recipe_json,
            xmp=xmp,
            compare_jpg=compare,
            report_md=report,
            recipe=final_recipe,
        )

    # --------- 在已有 Recipe 上微调（refine 命令用） ---------
    def refine(
        self,
        image_path: str | Path,
        recipe: Recipe,
        patch: dict,
        output_dir: str | Path | None = None,
    ) -> EditResult:
        """对已有 Recipe 应用 patch 重出图，不调 Analyzer/VLM。"""
        from photo_agent.checker.chain import _apply_patch  # 复用

        s = get_settings()
        img_path = Path(image_path).resolve()
        out_dir = Path(output_dir) if output_dir else (s.output_dir / f"{img_path.stem}_refined")

        log.info(f"[Refine] 应用 patch: {patch}")
        new_recipe = _apply_patch(recipe, patch)

        img, _ = read_image(img_path)
        out_img, final_recipe, _ = self._loop.run(img, new_recipe)

        edited = out_dir / f"{img_path.stem}_edited.jpg"
        recipe_json = out_dir / "recipe.json"
        xmp = out_dir / f"{img_path.stem}.xmp"
        compare = out_dir / "compare.jpg"
        report = out_dir / "report.md"

        write_image(edited, out_img)
        write_recipe(recipe_json, final_recipe)
        write_xmp(xmp, final_recipe)
        make_compare(img, out_img, compare)

        # refine 没有 Diagnosis，构造一个最小占位
        from photo_agent.analyzer.histogram import compute_metrics
        from photo_agent.models.diagnosis import neutral_diagnosis

        d = neutral_diagnosis(str(img_path), {}, compute_metrics(img))
        d.vlm_fallback_reason = "refine 模式未调用 VLM"
        write_markdown(report, diagnosis=d, recipe=final_recipe)

        log.info(f"[Refine] 完成 ✓  → {out_dir}")
        return EditResult(
            output_dir=out_dir,
            edited_jpg=edited,
            recipe_json=recipe_json,
            xmp=xmp,
            compare_jpg=compare,
            report_md=report,
            recipe=final_recipe,
        )
