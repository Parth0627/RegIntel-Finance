"""Fixed-window rate limits stored in the database (works on SQLite and Postgres, no Redis).

A bucket key names the purpose and subject, for example "login:ip:<ip-hash>".
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import case, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth import RateLimit


def _window_start(now: datetime, seconds: int) -> datetime:
    epoch = int(now.timestamp())
    return datetime.fromtimestamp(epoch - epoch % seconds, tz=UTC)


async def hit(session: AsyncSession, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
    """Counts one request. Returns (allowed, seconds until the window resets)."""
    now = datetime.now(UTC)
    start = _window_start(now, window_seconds)
    retry_after = int((start + timedelta(seconds=window_seconds) - now).total_seconds()) + 1

    for _ in range(2):
        result = await session.execute(
            update(RateLimit)
            .where(RateLimit.key == key)
            .values(
                count=case((RateLimit.window_start < start, 1), else_=RateLimit.count + 1),
                window_start=case(
                    (RateLimit.window_start < start, start), else_=RateLimit.window_start
                ),
            )
        )
        if result.rowcount:
            await session.commit()
            break
        try:
            session.add(RateLimit(key=key, window_start=start, count=1))
            await session.commit()
            break
        except IntegrityError:
            await session.rollback()  # another request created the bucket; update it instead

    count = (
        await session.execute(select(RateLimit.count).where(RateLimit.key == key))
    ).scalar_one()
    return count <= limit, retry_after
