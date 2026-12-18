from sqlalchemy.ext.asyncio import AsyncSession

from src.errors import DomainError, require_admin
from src.models import User
from src.repositories import equipment
from src.services.rooms import require_active, require_room


async def list_items(db: AsyncSession, room_id: int):
    async with db.begin():
        await require_room(db, room_id)
        return await equipment.for_room(db, room_id)


async def matching_rooms(
    db: AsyncSession, kind: str, active: bool | None, limit: int, offset: int
):
    async with db.begin():
        return await equipment.matching_rooms(db, kind, active, min(limit, 100), offset)


async def add(db: AsyncSession, user: User, room_id: int, kind: str):
    require_admin(user.is_admin)
    async with db.begin():
        require_active(await require_room(db, room_id, lock=True))
        if await equipment.find(db, room_id, kind):
            raise DomainError("EQUIPMENT_EXISTS", "Такое оборудование уже установлено")
        return await equipment.insert(db, room_id, kind)


async def remove(db: AsyncSession, user: User, room_id: int, kind: str):
    require_admin(user.is_admin)
    async with db.begin():
        await require_room(db, room_id, lock=True)
        item = await equipment.find(db, room_id, kind)
        if not item:
            raise DomainError("NOT_FOUND", "Оборудование не найдено")
        if await equipment.in_use(db, room_id):
            raise DomainError("EQUIPMENT_IN_USE", "В переговорке есть незавершённые брони")
        await equipment.remove(db, item)


async def get_item(db: AsyncSession, room_id: int, kind: str):
    async with db.begin():
        item = await equipment.find(db, room_id, kind)
        if not item:
            raise DomainError("NOT_FOUND", "Оборудование не найдено")
        return item
