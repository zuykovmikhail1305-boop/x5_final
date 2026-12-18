from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.calendar import Calendar
from src.errors import DomainError
from src.models import Booking
from src.repositories import bookings, users
from src.schemas import BookingResponse, CreateBookingRequest
from src.services.rooms import MSK, require_active, require_room


def check_times(data: CreateBookingRequest, now: datetime):
    start, end = data.starts_at, data.ends_at
    if start <= now:
        raise DomainError(
            "VALIDATION_ERROR", "Бронировать можно только на будущее", "starts_at"
        )
    if not timedelta(minutes=15) <= end - start <= timedelta(hours=8):
        raise DomainError(
            "VALIDATION_ERROR", "Допустимая длительность от 15 минут до 8 часов", "ends_at"
        )
    if start.minute % 15 or start.second or start.microsecond:
        raise DomainError(
            "VALIDATION_ERROR", "Начало должно быть кратно 15 минутам", "starts_at"
        )


def replay(booking: Booking, digest: bytes) -> BookingResponse:
    if booking.body_hash != digest:
        raise DomainError("IDEMPOTENCY_MISMATCH", "Ключ уже использован для другой брони")
    # Only the status can change after creation.
    return BookingResponse.model_validate(booking).model_copy(update={"status": "pending"})


async def create(
    db: AsyncSession, calendar: Calendar, user_id: int, key: UUID, data: CreateBookingRequest
):
    try:
        data = data.model_copy(
            update={
                "starts_at": data.starts_at.astimezone(MSK),
                "ends_at": data.ends_at.astimezone(MSK),
            }
        )
    except OverflowError as exc:
        raise DomainError(
            "VALIDATION_ERROR", "Дата вне допустимого диапазона", "starts_at"
        ) from exc
    digest = sha256(data.model_dump_json().encode()).digest()
    async with db.begin():
        previous = await bookings.by_key(db, user_id, key)
        if previous:
            return replay(previous, digest)
        check_times(data, datetime.now(UTC))
        require_active(await require_room(db, data.resource_id))

    # Do not keep a connection or a row lock while awaiting a remote service.
    first = data.starts_at.date()
    last = (data.ends_at - timedelta(microseconds=1)).date()
    stale = False
    for day in dict.fromkeys((first, last)):
        result = await calendar.lookup(day)
        if not result.working:
            raise DomainError(
                "NON_WORKING_DAY",
                "Интервал захватывает нерабочий день",
                "starts_at" if day == first else "ends_at",
            )
        stale |= result.stale

    async with db.begin():
        await users.lock_user(db, user_id)
        previous = await bookings.by_key(db, user_id, key)
        if previous:
            return replay(previous, digest)
        require_active(await require_room(db, data.resource_id, lock=True, shared=True))
        now = datetime.now(UTC)
        check_times(data, now)
        if await bookings.overlaps(db, data.resource_id, data.starts_at, data.ends_at):
            raise DomainError("SLOT_TAKEN", "Это время уже занято")
        if await bookings.active_count(db, user_id, now) >= 5:
            raise DomainError("BOOKING_LIMIT_REACHED", "Уже есть пять активных броней")
        booking = Booking(
            **data.model_dump(exclude={"starts_at", "ends_at"}),
            starts_at=data.starts_at.astimezone(UTC),
            ends_at=data.ends_at.astimezone(UTC),
            user_id=user_id,
            idem_key=key,
            body_hash=digest,
            calendar_data_stale=stale,
        )
        await bookings.insert(db, booking)
        return BookingResponse.model_validate(booking)


async def owned(db: AsyncSession, user_id: int, booking_id: int, *, lock=False):
    booking = await bookings.find(db, booking_id, lock=lock)
    if not booking:
        raise DomainError("NOT_FOUND", "Бронь не найдена")
    if booking.user_id != user_id:
        raise DomainError("FORBIDDEN", "Операция доступна только владельцу брони")
    return booking


async def get(db: AsyncSession, user_id: int, booking_id: int):
    async with db.begin():
        return await owned(db, user_id, booking_id)


async def transition(db: AsyncSession, user_id: int, booking_id: int, *, confirm: bool):
    async with db.begin():
        booking = await owned(db, user_id, booking_id, lock=True)
        expired = (
            booking.status == "pending"
            and datetime.now(UTC) >= booking.created_at + bookings.PENDING_TTL
        )
        if expired:
            booking.status = "cancelled"
        elif booking.status == "cancelled" or (confirm and booking.status != "pending"):
            raise DomainError("INVALID_STATE", "Недопустимый переход статуса")
        else:
            booking.status = "confirmed" if confirm else "cancelled"
    if expired:
        raise DomainError("INVALID_STATE", "Истёк срок подтверждения")
    return booking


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
    if sort not in ("starts_at", "-starts_at", "created_at", "-created_at"):
        raise DomainError("INVALID_REQUEST", "Недопустимое значение параметра sort")
    async with db.begin():
        return await bookings.listing(
            db, user_id, resource_id, state, start, end, sort, min(limit, 100), offset
        )
