"""FastAPI app 装配。

职责：
- 加载路由（REST + SSE）
- 挂载前端构建产物（src/photo_agent/webui/static）
- dev 阶段允许 CORS（生产同源不需要）

启动方式：
    photo-agent serve       # 通过 CLI 子命令
    或 uvicorn photo_agent.webui.server:app --reload
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from photo_agent.utils.logging import get_logger, setup_logging

log = get_logger(__name__)

_STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app() -> FastAPI:
    setup_logging("INFO")

    app = FastAPI(
        title="Photo Agent Web UI",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    # 开发期允许 vite dev server (5173) 跨域；生产同源
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 路由
    from photo_agent.webui import routes, sse  # 延迟导入避免循环

    app.include_router(routes.router, prefix="/api")
    app.include_router(sse.router, prefix="/api")

    # 静态资源（前端构建产物）；index.html 单独 fallback 以支持前端路由刷新
    if _STATIC_DIR.exists() and (_STATIC_DIR / "index.html").exists():
        app.mount(
            "/assets",
            StaticFiles(directory=str(_STATIC_DIR / "assets")),
            name="assets",
        )

        @app.get("/")
        async def _index() -> FileResponse:
            return FileResponse(_STATIC_DIR / "index.html")

        @app.get("/{full_path:path}")
        async def _spa_fallback(full_path: str) -> FileResponse:  # noqa: ARG001
            # 任何非 /api 路径都 fallback 到 index.html，由前端路由接管
            target = _STATIC_DIR / full_path
            if target.is_file():
                return FileResponse(target)
            return FileResponse(_STATIC_DIR / "index.html")
    else:
        log.info(
            f"[WebUI] 未发现前端构建产物（{_STATIC_DIR}），仅启用 /api 接口；"
            f"开发期请用 vite dev server"
        )

    return app


app = create_app()
