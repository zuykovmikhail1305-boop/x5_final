from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Token, User


async def by_name(db: AsyncSession, name: str):
    return await db.scalar(select(User).where(User.username == name))


async def by_token(db: AsyncSession, digest: bytes):
    return await db.scalar(
        select(User).join(Token).where(Token.digest == digest, Token.expires_at > func.now())
    )


async def lock_user(db: AsyncSession, user_id: int):
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())


def add_token(db: AsyncSession, token: Token):
    db.add(token)
