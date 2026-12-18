from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


async def page(db: AsyncSession, query, limit: int, offset: int):
    total = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    data = await db.scalars(query.limit(limit).offset(offset))
    return {
        "data": data.all(),
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < total,
        },
    }
