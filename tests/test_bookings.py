import asyncio
from datetime import UTC, date, datetime, time, timedelta

import pytest

from tests.conftest import MSK, assert_error_shape, idem, next_working_day, slot

pytestmark = pytest.mark.asyncio


async def test_same_key_in_parallel_and_after_cancel(alice, booking_payload):
    key = idem()

    async def send():
        return await alice.post("/bookings", json=booking_payload, headers=key)

    results = await asyncio.gather(*(send() for _ in range(5)))
    original = results[0].json()
    assert all(r.status_code == 201 and r.json() == original for r in results)
    url = f"/bookings/{original['id']}"
    assert (await alice.post(url + "/cancel")).status_code == 200
    assert (await send()).json() == original
    assert (await alice.get(url)).json()["status"] == "cancelled"


async def test_parallel_limit_on_distinct_slots(alice, resource):
    results = await asyncio.gather(
        *(
            alice.post("/bookings", json=slot(resource["id"], hour=hour), headers=idem())
            for hour in range(8, 15)
        )
    )
    assert sorted(r.status_code for r in results) == [201] * 5 + [409] * 2
    for result in results:
        if result.status_code == 409:
            assert_error_shape(result.json(), "BOOKING_LIMIT_REACHED")


async def test_race_between_users(alice, bob, booking_payload):
    responses = await asyncio.gather(
        *(user.post("/bookings", json=booking_payload, headers=idem()) for user in [alice, bob])
    )
    assert sorted(r.status_code for r in responses) == [201, 409]
    assert_error_shape(next(r.json() for r in responses if r.status_code == 409), "SLOT_TAKEN")


async def test_private_booking_and_scoped_key(alice, bob, resource):
    key = idem()
    created = await alice.post("/bookings", json=slot(resource["id"]), headers=key)
    url = f"/bookings/{created.json()['id']}"
    assert (await bob.get(url)).status_code == 403
    assert (await bob.post(url + "/confirm")).status_code == 403
    assert (await bob.get("/bookings", params={"resource_id": resource["id"]})).json()[
        "data"
    ] == []
    assert (
        await bob.post("/bookings", json=slot(resource["id"], hour=11), headers=key)
    ).status_code == 201


async def test_midnight_boundary_uses_moscow_days(alice, resource):
    friday = date.today() + timedelta(days=7)
    friday += timedelta(days=(4 - friday.weekday()) % 7)
    body = slot(resource["id"], hour=23, day=friday, minutes=61)
    body["starts_at"] = datetime.fromisoformat(body["starts_at"]).astimezone(UTC).isoformat()
    result = await alice.post("/bookings", json=body, headers=idem())
    assert result.status_code == 422
    assert_error_shape(result.json(), "NON_WORKING_DAY")
    body["ends_at"] = slot(resource["id"], hour=23, day=friday)["ends_at"]
    assert (await alice.post("/bookings", json=body, headers=idem())).status_code == 201


async def test_availability_clips_both_days(alice, resource):
    monday = next_working_day()
    monday += timedelta(days=(-monday.weekday()) % 7)
    tuesday = monday + timedelta(days=1)
    result = await alice.post(
        "/bookings", json=slot(resource["id"], hour=23, day=monday, minutes=120), headers=idem()
    )
    assert result.status_code == 201
    for day, start, end in [(monday, 0, 23), (tuesday, 1, 24)]:
        midnight = datetime.combine(day, time.min, tzinfo=MSK)
        avail = await alice.get(
            f"/resources/{resource['id']}/availability", params={"date": day.isoformat()}
        )
        assert avail.json()["slots"] == [
            {
                "starts_at": (midnight + timedelta(hours=start)).isoformat(),
                "ends_at": (midnight + timedelta(hours=end)).isoformat(),
            }
        ]


async def test_start_filters_and_reverse_sort(alice, resource):
    bodies = [slot(resource["id"], hour=hour) for hour in (8, 9, 10, 11)]
    for body in bodies:
        assert (await alice.post("/bookings", json=body, headers=idem())).status_code == 201
    params = {
        "from": bodies[1]["starts_at"],
        "to": bodies[3]["starts_at"],
        "sort": "-starts_at",
        "resource_id": resource["id"],
    }
    result = await alice.get("/bookings", params=params)
    assert [
        datetime.fromisoformat(row["starts_at"]).astimezone(MSK).hour
        for row in result.json()["data"]
    ] == [10, 9]
