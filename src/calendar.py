import asyncio
import random
from collections import OrderedDict
from datetime import date
from time import monotonic
from typing import NamedTuple

import httpx


class Day(NamedTuple):
    working: bool
    stale: bool = False


class Calendar:
    def __init__(self, client: httpx.AsyncClient, ttl: int):
        self.client = client
        self.ttl = ttl
        self.cache: OrderedDict[date, tuple[float, Day]] = OrderedDict()
        self.locks = [asyncio.Lock() for _ in range(128)]

    async def lookup(self, day: date) -> Day:
        # A fixed number of locks bounds memory even for arbitrary dates.
        async with self.locks[day.toordinal() % len(self.locks)]:
            cached = self.cache.get(day)
            if cached and cached[0] > monotonic():
                self.cache.move_to_end(day)
                return cached[1]
            result = await self._fetch(day)
            if not result.stale:
                self.cache[day] = monotonic() + self.ttl, result
                self.cache.move_to_end(day)
                if len(self.cache) > 1024:
                    self.cache.popitem(last=False)
            return result

    async def _fetch(self, day: date) -> Day:
        for attempt in range(3):
            try:
                response = await self.client.get(day.strftime("%Y%m%d"))
                value = response.text.strip()
                if response.status_code == 200 and value in ("0", "1"):
                    return Day(value == "0")
                if not response.is_server_error:
                    break
            except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
                pass
            if attempt < 2:
                await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.05))
        return Day(day.weekday() < 5, stale=True)
