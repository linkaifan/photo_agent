"""LlmJsonlTailer：异步轮询 tail 单个任务的 llm.jsonl 新行。

设计：
- 每 0.3s 检查一次文件大小，若有增量则读新内容、按行解析 JSON
- 解析成功的每一条调用 on_new_entry(entry)
- 文件不存在时跳过；JSON 解析失败时 warn 但不中断
- stop() 后协程立即退出
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Awaitable, Callable

from photo_agent.utils.logging import get_logger

log = get_logger(__name__)

OnEntry = Callable[[dict], Awaitable[None]]


class LlmJsonlTailer:
    """异步 tail llm.jsonl。"""

    def __init__(
        self,
        path: Path,
        on_entry: OnEntry,
        *,
        poll_interval: float = 0.3,
    ) -> None:
        self._path = path
        self._on_entry = on_entry
        self._poll_interval = poll_interval
        self._stopped = asyncio.Event()
        self._offset = 0
        self._buffer = ""

    def stop(self) -> None:
        self._stopped.set()

    async def run(self) -> None:
        """主循环：直到 stop() 被调用。"""
        try:
            while not self._stopped.is_set():
                await self._read_increment()
                try:
                    await asyncio.wait_for(self._stopped.wait(), timeout=self._poll_interval)
                except asyncio.TimeoutError:
                    pass
            # 退出前再读一次，保证收尾不丢
            await self._read_increment()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            log.warning(f"[LlmTail] 异常退出: {e}")

    async def _read_increment(self) -> None:
        if not self._path.exists():
            return
        try:
            size = self._path.stat().st_size
        except OSError:
            return
        if size <= self._offset:
            return

        try:
            with self._path.open("r", encoding="utf-8") as f:
                f.seek(self._offset)
                chunk = f.read()
                self._offset = f.tell()
        except OSError as e:
            log.warning(f"[LlmTail] 读文件失败: {e}")
            return

        self._buffer += chunk
        # 按行切分；最后一段未必以 \n 结尾，留到下次拼接
        lines = self._buffer.split("\n")
        self._buffer = lines.pop()  # 末尾残片
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError as e:
                log.warning(f"[LlmTail] 行解析失败（跳过）: {e}")
                continue
            await self._on_entry(entry)
