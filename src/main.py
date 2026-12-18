import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
import yaml
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.calendar import Calendar
from src.config import settings
from src.handlers import register_handlers
from src.routers import auth, bookings, equipment, rooms
from src.services import cleanup


@asynccontextmanager
async def lifespan(app: FastAPI):
    config = settings()
    engine = create_async_engine(config.database_url, pool_pre_ping=True, hide_parameters=True)
    app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with httpx.AsyncClient(
            base_url=str(config.calendar_base_url),
            timeout=httpx.Timeout(2, connect=0.8, read=1.5),
            trust_env=False,
        ) as client:
            app.state.calendar = Calendar(client, config.calendar_cache_seconds)
            worker = asyncio.create_task(cleanup.run(app.state.sessions, config.sweep_seconds))
            try:
                yield
            finally:
                worker.cancel()
                with suppress(asyncio.CancelledError):
                    await worker
    finally:
        await engine.dispose()


app = FastAPI(lifespan=lifespan)
app.openapi_schema = yaml.safe_load(
    (Path(__file__).resolve().parents[1] / "openapi.yaml").read_text(encoding="utf-8")
)
register_handlers(app)
for router in (auth.router, rooms.router, bookings.router, equipment.router):
    app.include_router(router, prefix="/api/v1")


@app.get("/health")
@app.get("/api/v1/health")
async def health():
    return {"status": "ok"}
