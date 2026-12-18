import asyncio

import pytest

from tests.conftest import assert_error_shape, idem, slot

pytestmark = pytest.mark.asyncio


def path(room):
    return f"/resources/{room['id']}/equipment"


async def install(admin, room, kind="projector"):
    result = await admin.post(path(room), json={"kind": kind})
    assert result.status_code == 201, result.text
    return result


async def test_equipment_location_and_listing(admin, alice, resource):
    created = await install(admin, resource)
    url = created.headers["Location"]
    assert url == "/api/v1" + path(resource) + "/projector"
    item = await alice.get(url.removeprefix("/api/v1"))
    assert item.json() == created.json()
    assert item.json()["resource_id"] == resource["id"]
    await install(admin, resource, "video")
    listing = await alice.get(path(resource))
    assert [row["kind"] for row in listing.json()] == ["projector", "video"]


async def test_requires_auth(anon, resource):
    assert (await anon.get(path(resource))).status_code == 401


async def test_only_admin_changes_equipment(alice, resource):
    add = await alice.post(path(resource), json={"kind": "projector"})
    remove = await alice.delete(path(resource) + "/projector")
    for result in (add, remove):
        assert result.status_code == 403
        assert_error_shape(result.json(), "FORBIDDEN")


async def test_duplicate_equipment_race(admin, resource):
    results = await asyncio.gather(
        *(admin.post(path(resource), json={"kind": "video"}) for _ in range(3))
    )
    assert sorted(result.status_code for result in results) == [201, 409, 409]
    for result in results:
        if result.status_code == 409:
            assert_error_shape(result.json(), "EQUIPMENT_EXISTS")


async def test_cannot_install_inactive(admin, inactive_resource):
    result = await admin.post(path(inactive_resource), json={"kind": "projector"})
    assert result.status_code == 409
    assert_error_shape(result.json(), "RESOURCE_INACTIVE")


async def test_unknown_kind(admin, resource):
    result = await admin.post(path(resource), json={"kind": "tv"})
    assert result.status_code == 422
    assert_error_shape(result.json(), "VALIDATION_ERROR")


async def test_filter_by_equipment(admin, alice, resource):
    endpoint = "/equipment/whiteboard/resources"
    before = (await alice.get(endpoint)).json()["pagination"]["total"]
    await install(admin, resource, "whiteboard")
    response = await alice.get(endpoint, params={"limit": 1, "offset": before})
    assert response.json()["data"] == [resource]
    assert response.json()["pagination"]["total"] == before + 1
    assert (await admin.delete(path(resource) + "/whiteboard")).status_code == 204
    assert (await alice.get(endpoint)).json()["pagination"]["total"] == before


@pytest.mark.parametrize("confirm", [False, True])
async def test_removal_blocked_until_cancel(admin, alice, resource, confirm):
    await install(admin, resource)
    booking = await alice.post("/bookings", json=slot(resource["id"]), headers=idem())
    url = f"/bookings/{booking.json()['id']}"
    if confirm:
        assert (await alice.post(url + "/confirm")).status_code == 200
    item = path(resource) + "/projector"
    response = await admin.delete(item)
    assert response.status_code == 409
    assert_error_shape(response.json(), "EQUIPMENT_IN_USE")
    assert (await alice.post(url + "/cancel")).status_code == 200
    assert (await admin.delete(item)).status_code == 204
    assert (await alice.get(item)).status_code == 404
