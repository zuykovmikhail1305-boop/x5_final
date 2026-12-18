import asyncio
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy.ext.asyncio import AsyncSession

from src.errors import unauthorized
from src.models import Token, User
from src.repositories import users

hasher = PasswordHasher()
verify_slots = asyncio.Semaphore(4)


async def login(db: AsyncSession, username: str, password: str) -> str:
    async with db.begin():
        user = await users.by_name(db, username)
    if user is None:
        raise unauthorized()
    try:
        async with verify_slots:
            await asyncio.to_thread(hasher.verify, user.password_hash, password)
    except VerifyMismatchError as exc:
        raise unauthorized() from exc
    token = token_urlsafe(32)
    async with db.begin():
        users.add_token(
            db,
            Token(
                digest=sha256(token.encode()).digest(),
                user_id=user.id,
                expires_at=datetime.now(UTC) + timedelta(hours=12),
            ),
        )
    return token


async def authenticate(db: AsyncSession, token: str) -> User:
    async with db.begin():
        user = await users.by_token(db, sha256(token.encode()).digest())
    if not user:
        raise unauthorized()
    return user
