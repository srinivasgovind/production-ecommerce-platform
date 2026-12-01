"""Database access: one engine (= connection pool) per app process, created at startup."""

from fastapi import Request
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from store.core.health import ReadinessCheck


def create_engine(
    url: URL | str,
    *,
    pool_size: int,
    max_overflow: int,
    pool_timeout_s: float,
    connect_timeout_s: float,
) -> AsyncEngine:
    """Build the pool. No connection is opened yet: the first query opens one.

    Takes plain values (not Settings), so core/ stays independent of this app's config.
    """
    return create_async_engine(
        url,
        pool_size=pool_size,  # connections kept open (size = requests/s x query time)
        max_overflow=max_overflow,  # extra connections during a spike, closed afterwards
        pool_timeout=pool_timeout_s,  # all busy this long -> raise instead of hanging
        connect_args={"timeout": connect_timeout_s},  # give up opening a NEW connection
        # Test each connection as it leaves the pool (one tiny round trip), so a DB restart or
        # failover costs reconnects, not 500s for the requests that draw dead connections.
        pool_pre_ping=True,
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Makes a new session (one unit of work) on demand; each borrows from the engine's pool."""
    return async_sessionmaker(engine, expire_on_commit=False)  # keep loaded values after commit


async def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    """FastAPI dependency: the session factory the lifespan built at startup (typed access).

    async def: FastAPI runs plain `def` dependencies in a thread pool; this does no blocking work.
    """
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    return factory


def database_check(engine: AsyncEngine) -> ReadinessCheck:
    """Readiness check for /ready: can we borrow a connection and run a trivial query?"""

    async def check() -> None:
        async with engine.connect() as conn:  # borrow from the pool, always given back
            await conn.execute(text("SELECT 1"))

    return check
