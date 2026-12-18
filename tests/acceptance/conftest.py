"""Bridge the relative imports in the supplied tests to the parent fixtures."""

import asyncio
import os

import pytest_asyncio

from tests.conftest import MSK, assert_error_shape, idem, next_working_day, slot

__all__ = ["MSK", "assert_error_shape", "idem", "next_working_day", "slot"]


@pytest_asyncio.fixture
async def calendar(calendar):
    # The outage tests reuse the same day as earlier tests. Wait for a cold cache
    # before switching the stub so the real HTTP client exercises the failure.
    await asyncio.sleep(int(os.environ.get("CALENDAR_CACHE_SECONDS", "5")) + 0.2)
    return calendar
