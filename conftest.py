"""Release reservations made by each HTTP test, including confirmed ones."""

import pytest
import pytest_asyncio


@pytest.fixture
def actors(request):
    return [
        request.getfixturevalue(name)
        for name in ("alice", "bob", "admin")
        if name in request.fixturenames
    ]


@pytest_asyncio.fixture(autouse=True)
async def release_bookings(actors):
    created = set()
    hooks = []

    def track(client):
        async def record(response):
            if (
                response.status_code == 201
                and response.request.method == "POST"
                and response.request.url.path.endswith("/bookings")
            ):
                await response.aread()
                created.add((client, response.json()["id"]))

        client.event_hooks["response"].append(record)
        hooks.append((client, record))

    for client in actors:
        track(client)
    yield
    for client, record in hooks:
        client.event_hooks["response"].remove(record)
    for client, booking_id in created:
        result = await client.post(f"/bookings/{booking_id}/cancel")
        assert result.status_code in (200, 409), result.text
