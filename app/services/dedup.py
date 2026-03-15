import asyncio


class FileDeduplicator:
    def __init__(self):
        self._processed: set[str] = set()
        self._processing: set[str] = set()
        self._lock = asyncio.Lock()

    async def is_done(self, key: str) -> bool:
        async with self._lock:
            return key in self._processed

    async def is_in_progress(self, key: str) -> bool:
        async with self._lock:
            return key in self._processing

    async def mark_processing(self, key: str) -> None:
        async with self._lock:
            self._processing.add(key)

    async def mark_done(self, key: str) -> None:
        async with self._lock:
            self._processed.add(key)
            self._processing.discard(key)

    async def unmark_processing(self, key: str) -> None:
        async with self._lock:
            self._processing.discard(key)
