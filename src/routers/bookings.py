from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Response

from src.dependencies import Actor, Database, Limit, Offset, WorkingDays
from src.schemas import (
    BookingResponse,
    CreateBookingRequest,
    Identifier,
    Page,
    State,
    Timestamp,
)
from src.services import bookings

router = APIRouter(prefix="/bookings")


@router.post("", response_model=BookingResponse, status_code=201)
async def create_booking(
    data: CreateBookingRequest,
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
    response: Response,
    db: Database,
    user: Actor,
    calendar: WorkingDays,
):
    result = await bookings.create(db, calendar, user.id, key, data)
    response.headers["Location"] = f"/api/v1/bookings/{result.id}"
    return result


@router.get("", response_model=Page[BookingResponse])
async def list_bookings(
    db: Database,
    user: Actor,
    resource_id: Identifier | None = None,
    status: State | None = None,
    start: Annotated[Timestamp | None, Query(alias="from")] = None,
    to: Timestamp | None = None,
    sort: str = "starts_at",
    limit: Limit = 20,
    offset: Offset = 0,
):
    return await bookings.listing(
        db, user.id, resource_id, status, start, to, sort, limit, offset
    )


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking(booking_id: Identifier, db: Database, user: Actor):
    return await bookings.get(db, user.id, booking_id)


@router.post("/{booking_id}/confirm", response_model=BookingResponse)
async def confirm(booking_id: Identifier, db: Database, user: Actor):
    return await bookings.transition(db, user.id, booking_id, confirm=True)


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
async def cancel(booking_id: Identifier, db: Database, user: Actor):
    return await bookings.transition(db, user.id, booking_id, confirm=False)
