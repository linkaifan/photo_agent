"""Photo Agent CLI（Typer）。

子命令：
- edit         主入口：单图 + 风格指令 → 五件套
- list-styles  列出可用风格
- refine       基于已有 recipe.json 微调（--warmer/--cooler/--less-grain 等）
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from photo_agent.config import get_settings
from photo_agent.exporter.recipe_json import read_recipe
from photo_agent.pipeline import PhotoAgent
from photo_agent.planner.style_library import StyleLibrary
from photo_agent.utils.logging import setup_logging

app = typer.Typer(
    name="photo-agent",
    help="本地 CLI 摄影助手 Agent",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


# --------- edit ---------
@app.command()
def edit(
    image: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="JPG 文件路径"),
    style: str = typer.Option(..., "--style", "-s", help="风格指令，例如 '日系胶片感'"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="输出目录，默认 output/<图名>/"),
    no_vlm: bool = typer.Option(False, "--no-vlm", help="跳过 VLM 调用，仅用规则引擎（更快但缺主观诊断）"),
    log_level: str = typer.Option(None, "--log-level", "-l", help="DEBUG/INFO/WARNING/ERROR"),
) -> None:
    """对一张照片做 AI 修图，输出五件套。"""
    s = get_settings()
    setup_logging(log_level or s.log_level)

    agent = PhotoAgent(use_vlm=not no_vlm)

    t0 = time.perf_counter()
    result = agent.edit(image, style, output_dir=output)
    elapsed = time.perf_counter() - t0

    _print_summary(result, elapsed)


# --------- list-styles ---------
@app.command("list-styles")
def list_styles() -> None:
    """列出所有可用风格。"""
    setup_logging("WARNING")
    lib = StyleLibrary()
    table = Table(title="可用风格", show_lines=True)
    table.add_column("name", style="cyan")
    table.add_column("display_name")
    table.add_column("aliases")
    table.add_column("description")
    for e in lib.list_styles():
        table.add_row(e.name, e.display_name, ", ".join(e.aliases), e.description)
    console.print(table)


# --------- refine ---------
@app.command()
def refine(
    recipe_path: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="recipe.json 路径"),
    warmer: bool = typer.Option(False, "--warmer", help="色温 +200K"),
    cooler: bool = typer.Option(False, "--cooler", help="色温 -200K"),
    brighter: bool = typer.Option(False, "--brighter", help="曝光 +0.15"),
    darker: bool = typer.Option(False, "--darker", help="曝光 -0.15"),
    more_contrast: bool = typer.Option(False, "--more-contrast", help="对比 +10"),
    less_contrast: bool = typer.Option(False, "--less-contrast", help="对比 -10"),
    less_grain: bool = typer.Option(False, "--less-grain", help="颗粒 -5"),
    more_grain: bool = typer.Option(False, "--more-grain", help="颗粒 +5"),
    output: Optional[Path] = typer.Option(None, "--output", "-o"),
    log_level: str = typer.Option(None, "--log-level", "-l"),
) -> None:
    """在已有 recipe.json 上做参数化微调，重出图。"""
    s = get_settings()
    setup_logging(log_level or s.log_level)

    recipe = read_recipe(recipe_path)
    img_path = Path(recipe.source)
    if not img_path.exists():
        console.print(f"[red]source 路径不存在: {img_path}，请确认 recipe.json 中的 source 字段[/red]")
        raise typer.Exit(code=1)

    patch: dict = {}
    if warmer:
        patch["global_adjust.white_balance.temp"] = recipe.global_adjust.white_balance.temp + 200
    if cooler:
        patch["global_adjust.white_balance.temp"] = recipe.global_adjust.white_balance.temp - 200
    if brighter:
        patch["global_adjust.exposure"] = round(recipe.global_adjust.exposure + 0.15, 2)
    if darker:
        patch["global_adjust.exposure"] = round(recipe.global_adjust.exposure - 0.15, 2)
    if more_contrast:
        patch["global_adjust.contrast"] = recipe.global_adjust.contrast + 10
    if less_contrast:
        patch["global_adjust.contrast"] = recipe.global_adjust.contrast - 10
    if more_grain:
        patch["style.grain.amount"] = min(recipe.style.grain.amount + 5, 100)
    if less_grain:
        patch["style.grain.amount"] = max(recipe.style.grain.amount - 5, 0)

    if not patch:
        console.print("[yellow]没有微调参数，至少指定一个 flag（如 --warmer）[/yellow]")
        raise typer.Exit(code=1)

    agent = PhotoAgent(use_vlm=False)
    t0 = time.perf_counter()
    result = agent.refine(img_path, recipe, patch, output_dir=output)
    elapsed = time.perf_counter() - t0
    _print_summary(result, elapsed)


# --------- serve ---------
@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", "-h", help="监听地址，需对外访问填 0.0.0.0"),
    port: int = typer.Option(8000, "--port", "-p", help="监听端口"),
    reload: bool = typer.Option(False, "--reload", help="开发模式：代码改动自动重启"),
    log_level: str = typer.Option("info", "--log-level", "-l", help="uvicorn 日志级别"),
) -> None:
    """启动 Web UI 后端服务（含静态前端）。"""
    import uvicorn

    console.print(f"[cyan]Photo Agent Web UI[/cyan]  →  http://{host}:{port}")
    uvicorn.run(
        "photo_agent.webui.server:app",
        host=host,
        port=port,
        reload=reload,
        log_level=log_level,
    )


# --------- 工具 ---------
def _print_summary(result, elapsed: float) -> None:
    console.print()
    console.print(f"[green]✓ 完成，耗时 {elapsed:.2f}s[/green]")
    console.print(f"  输出目录：[cyan]{result.output_dir}[/cyan]")
    console.print(f"  - 成片        : {result.edited_jpg.name}")
    console.print(f"  - Recipe JSON : {result.recipe_json.name}")
    console.print(f"  - LR XMP      : {result.xmp.name}")
    console.print(f"  - 对比图      : {result.compare_jpg.name}")
    console.print(f"  - 报告        : {result.report_md.name}")
    if result.recipe.meta.heal_iterations > 0:
        console.print(f"  自愈次数：{result.recipe.meta.heal_iterations}")
    if not result.recipe.meta.vlm_used:
        console.print(f"  [yellow]⚠ VLM 降级：{result.recipe.meta.vlm_fallback_reason}[/yellow]")


if __name__ == "__main__":
    app()
