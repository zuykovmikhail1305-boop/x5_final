import asyncio
import logging

from sqlalchemy.exc import SQLAlchemyError

from src.repositories import bookings


async def run(sessions, interval: float):
    while True:
        try:
            async with sessions.begin() as db:
                await bookings.expire(db)
        except (SQLAlchemyError, OSError, TimeoutError):
            logging.exception("Ошибка фоновой очистки, повтор через %s с", interval)
        await asyncio.sleep(interval)
