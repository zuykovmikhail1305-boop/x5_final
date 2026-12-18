import asyncio
from datetime import date

import httpx
import pytest

from src.calendar import Calendar, Day

pytestmark = pytest.mark.asyncio
MONDAY = date(2026, 9, 7)


async def test_concurrent_calendar_cache():
    calls = []

    async def handle(request):
        calls.append(request.url.path)
        await asyncio.sleep(0)
        return httpx.Response(200, text="1")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), base_url="http://stub/"
    ) as client:
        calendar = Calendar(client, 300)
        results = await asyncio.gather(*(calendar.lookup(MONDAY) for _ in range(10)))
        assert results == [Day(False)] * 10
        assert calls == ["/20260907"]


@pytest.mark.parametrize("code", [400, 404, 200])
async def test_invalid_calendar_response_is_not_retried_or_cached(code):
    responses = iter([httpx.Response(code, text="100"), httpx.Response(200, text="1")])
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: next(responses)), base_url="http://stub/"
    ) as client:
        calendar = Calendar(client, 300)
        assert await calendar.lookup(MONDAY) == Day(True, stale=True)
        assert await calendar.lookup(MONDAY) == Day(False)


async def test_calendar_retries_transient_failures():
    attempts = iter(
        [httpx.ReadTimeout("timeout"), httpx.Response(503), httpx.Response(200, text="0")]
    )

    def handle(request):
        value = next(attempts)
        if isinstance(value, Exception):
            raise value
        return value

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), base_url="http://stub/"
    ) as client:
        assert await Calendar(client, 300).lookup(MONDAY) == Day(True)
