from fastapi import APIRouter

from src.dependencies import Database
from src.schemas import TokenRequest, TokenResponse
from src.services import auth

router = APIRouter()


@router.post("/auth/token")
async def issue_token(data: TokenRequest, db: Database) -> TokenResponse:
    return TokenResponse(access_token=await auth.login(db, data.username, data.password))
