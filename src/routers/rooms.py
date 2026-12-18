from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response

from src.dependencies import Actor, Database, Limit, Offset
from src.schemas import AvailabilityResponse, CreateResourceRequest, Identifier, Page, Resource
from src.services import rooms

router = APIRouter(prefix="/resources")


@router.get("", response_model=Page[Resource])
async def list_resources(
    db: Database,
    user: Actor,
    is_active: bool | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    return await rooms.list_rooms(db, is_active, limit, offset)


@router.post("", response_model=Resource, status_code=201)
async def create_resource(
    data: CreateResourceRequest, response: Response, db: Database, user: Actor
):
    room = await rooms.create_room(db, user, data)
    response.headers["Location"] = f"/api/v1/resources/{room.id}"
    return room


@router.get("/{resource_id}", response_model=Resource)
async def get_resource(resource_id: Identifier, db: Database, user: Actor):
    return await rooms.get_room(db, resource_id)


@router.get("/{resource_id}/availability", response_model=AvailabilityResponse)
async def availability(
    resource_id: Identifier,
    day: Annotated[date, Query(alias="date")],
    db: Database,
    user: Actor,
):
    return await rooms.availability(db, resource_id, day)
