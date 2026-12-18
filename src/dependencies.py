from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.calendar import Calendar
from src.errors import unauthorized
from src.models import User
from src.schemas import MAX_ID
from src.services import auth


async def session(request: Request):
    async with request.app.state.sessions() as db:
        yield db


Database = Annotated[AsyncSession, Depends(session)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]
Limit = Annotated[int, Query(ge=1)]
Offset = Annotated[int, Query(ge=0, le=MAX_ID)]


async def current_user(db: Database, bearer: Bearer):
    if not bearer:
        raise unauthorized()
    return await auth.authenticate(db, bearer.credentials)


async def calendar(request: Request):
    return request.app.state.calendar


Actor = Annotated[User, Depends(current_user)]
WorkingDays = Annotated[Calendar, Depends(calendar)]
