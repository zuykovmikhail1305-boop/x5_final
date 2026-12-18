from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from src.errors import DomainError, require_admin
from src.models import Room, User
from src.repositories import rooms
from src.schemas import AvailabilityResponse, AvailabilitySlot, CreateResourceRequest

MSK = timezone(timedelta(hours=3))


async def require_room(db: AsyncSession, room_id: int, *, lock=False, shared=False) -> Room:
    room = await rooms.find(db, room_id, lock=lock, shared=shared)
    if not room:
        raise DomainError("NOT_FOUND", "Переговорка не найдена")
    return room


def require_active(room: Room):
    if not room.is_active:
        raise DomainError("RESOURCE_INACTIVE", "Переговорка неактивна")


async def get_room(db: AsyncSession, room_id: int):
    async with db.begin():
        return await require_room(db, room_id)


async def create_room(db: AsyncSession, user: User, data: CreateResourceRequest):
    require_admin(user.is_admin)
    async with db.begin():
        return await rooms.insert(db, Room(**data.model_dump()))


async def list_rooms(db: AsyncSession, active: bool | None, limit: int, offset: int):
    async with db.begin():
        return await rooms.rooms_page(db, active, min(limit, 100), offset)


async def availability(db: AsyncSession, room_id: int, day: date):
    if day in (date.min, date.max):
        raise DomainError("VALIDATION_ERROR", "Дата вне допустимого диапазона", "date")
    start = datetime.combine(day, time.min, tzinfo=MSK)
    end = start + timedelta(days=1)
    async with db.begin():
        room = await require_room(db, room_id)
        occupied = await rooms.intervals(db, room_id, start, end)

    slots = []
    cursor = start
    if room.is_active:
        for left, right in occupied:
            if cursor < left:
                slots.append(AvailabilitySlot(starts_at=cursor, ends_at=left.astimezone(MSK)))
            cursor = max(cursor, right.astimezone(MSK))
        if cursor < end:
            slots.append(AvailabilitySlot(starts_at=cursor, ends_at=end))
    return AvailabilityResponse(resource_id=room_id, date=day, slots=slots)
