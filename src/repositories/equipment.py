from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Booking, Equipment, Room
from src.repositories.paging import page


async def for_room(db: AsyncSession, room_id: int):
    result = await db.scalars(
        select(Equipment).where(Equipment.resource_id == room_id).order_by(Equipment.kind)
    )
    return result.all()


async def matching_rooms(
    db: AsyncSession, kind: str, active: bool | None, limit: int, offset: int
):
    query = select(Room).join(Equipment).where(Equipment.kind == kind)
    if active is not None:
        query = query.where(Room.is_active == active)
    return await page(db, query.order_by(Room.id), limit, offset)


async def find(db: AsyncSession, room_id: int, kind: str):
    return await db.get(Equipment, (room_id, kind))


async def insert(db: AsyncSession, room_id: int, kind: str):
    item = Equipment(resource_id=room_id, kind=kind)
    db.add(item)
    await db.flush()
    return item


async def in_use(db: AsyncSession, room_id: int):
    return (
        await db.scalar(
            select(Booking.id)
            .where(
                Booking.resource_id == room_id,
                Booking.ends_at > func.now(),
                Booking.status != "cancelled",
            )
            .limit(1)
        )
        is not None
    )


async def remove(db: AsyncSession, item: Equipment):
    await db.delete(item)
