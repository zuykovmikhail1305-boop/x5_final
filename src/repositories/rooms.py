from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Booking, Room
from src.repositories.paging import page


async def find(db: AsyncSession, room_id: int, *, lock=False, shared=False):
    query = select(Room).where(Room.id == room_id)
    if lock:
        query = query.with_for_update(read=shared)
    return await db.scalar(query)


async def rooms_page(db: AsyncSession, active: bool | None, limit: int, offset: int):
    query = select(Room)
    if active is not None:
        query = query.where(Room.is_active == active)
    return await page(db, query.order_by(Room.id), limit, offset)


async def insert(db: AsyncSession, room: Room):
    db.add(room)
    await db.flush()
    return room


async def intervals(db: AsyncSession, room_id: int, start, end):
    return await db.execute(
        select(Booking.starts_at, Booking.ends_at)
        .where(
            Booking.resource_id == room_id,
            Booking.status != "cancelled",
            Booking.starts_at < end,
            Booking.ends_at > start,
        )
        .order_by(Booking.starts_at)
    )
