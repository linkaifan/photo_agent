"""SSE 端点：实时推送 progress / llm / done / error / ping。

- 订阅 TaskManager 的事件队列
- 客户端断开（asyncio.CancelledError）时自动 unsubscribe
- 任务完成或异常后再发一条 done/error，然后正常结束流
"""

from __future__ import annotations

import asyncio
import json
from typing import AsyncIterator

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from photo_agent.utils.logging import get_logger
from photo_agent.webui.task_manager import _Event, get_task_manager

log = get_logger(__name__)

router = APIRouter()

_PING_INTERVAL_SEC = 15.0


@router.get("/tasks/{task_id}/events")
async def task_events(task_id: str, request: Request) -> EventSourceResponse:
    tm = get_task_manager()
    sub = tm.subscribe(task_id)
    if sub is None:
        raise HTTPException(status_code=404, detail=f"任务不存在或已过期: {task_id}")
    rec, queue = sub

    async def event_stream() -> AsyncIterator[dict]:
        try:
            terminal_seen = False
            while True:
                if await request.is_disconnected():
                    log.debug(f"[SSE] 客户端断开 {task_id}")
                    break
                try:
                    evt: _Event = await asyncio.wait_for(queue.get(), timeout=_PING_INTERVAL_SEC)
                except asyncio.TimeoutError:
                    # 心跳，不打日志
                    yield {"event": "ping", "data": "{}"}
                    if terminal_seen:
                        break
                    continue

                yield {
                    "event": evt.type,
                    "data": json.dumps(evt.data, ensure_ascii=False),
                }
                if evt.type in ("done", "error"):
                    terminal_seen = True
                    # 给浏览器一点时间收到，再循环退出
                    await asyncio.sleep(0.05)
                    break
        except asyncio.CancelledError:
            log.debug(f"[SSE] 取消 {task_id}")
            raise
        finally:
            tm.unsubscribe(task_id, queue)

    return EventSourceResponse(event_stream())
