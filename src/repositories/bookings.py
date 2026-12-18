from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.errors import DomainError
from src.models import Booking, Token
from src.repositories.paging import page

PENDING_TTL = timedelta(minutes=15)


async def by_key(db: AsyncSession, user_id: int, key: UUID):
    return await db.scalar(
        select(Booking).where(Booking.user_id == user_id, Booking.idem_key == key)
    )


async def find(db: AsyncSession, booking_id: int, *, lock=False):
    return await db.get(Booking, booking_id, with_for_update=lock)


async def active_count(db: AsyncSession, user_id: int, now: datetime):
    return await db.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.user_id == user_id, Booking.status != "cancelled", Booking.ends_at > now)
    )


async def overlaps(db: AsyncSession, room_id: int, start: datetime, end: datetime):
    return (
        await db.scalar(
            select(Booking.id)
            .where(
                Booking.resource_id == room_id,
                Booking.status != "cancelled",
                Booking.starts_at < end,
                Booking.ends_at > start,
            )
            .limit(1)
        )
        is not None
    )


async def insert(db: AsyncSession, booking: Booking):
    db.add(booking)
    try:
        await db.flush()
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23P01":
            raise DomainError("SLOT_TAKEN", "Это время уже занято") from exc
        raise


async def expire(db: AsyncSession):
    await db.execute(
        update(Booking)
        .where(Booking.status == "pending", Booking.created_at <= func.now() - PENDING_TTL)
        .values(status="cancelled")
        .execution_options(synchronize_session=False)
    )
    await db.execute(delete(Token).where(Token.expires_at <= func.now()))


async def listing(
    db: AsyncSession,
    user_id: int,
    resource_id,
    state,
    start,
    end,
    sort: str,
    limit: int,
    offset: int,
):
    query = select(Booking).where(Booking.user_id == user_id)
    if resource_id is not None:
        query = query.where(Booking.resource_id == resource_id)
    if state is not None:
        query = query.where(Booking.status == state)
    if start is not None:
        query = query.where(Booking.starts_at >= start)
    if end is not None:
        query = query.where(Booking.starts_at < end)
    field = Booking.starts_at if sort.removeprefix("-") == "starts_at" else Booking.created_at
    order = (field.desc(), Booking.id.desc()) if sort.startswith("-") else (field, Booking.id)
    return await page(db, query.order_by(*order), limit, offset)
