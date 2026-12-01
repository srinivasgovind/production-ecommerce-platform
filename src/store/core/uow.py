"""Unit of Work: one business operation = one session = one transaction.

Services depend on a UnitOfWork, not on sessions or repositories. Leaving the
`async with` block without commit() rolls everything back: all or nothing by default.
"""

from types import TracebackType
from typing import Protocol, Self

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

log = structlog.get_logger()


class UnitOfWork(Protocol):
    """What a service sees. Feature protocols add their repositories (e.g. `products`)."""

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    async def commit(self) -> None: ...


class SqlUnitOfWork:
    """SQLAlchemy implementation. Feature subclasses create their repositories in _bind()."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> Self:
        if self._session is not None:
            raise RuntimeError("UnitOfWork is already in use; create one per operation")
        self._session = self._session_factory()
        self._bind(self._session)  # every repository shares this one session/transaction
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        session, self._session = self._session, None
        if session is None:
            return
        try:
            await session.rollback()  # no-op after commit(); undoes everything otherwise
        except Exception:
            if exc is None:
                raise  # nothing else went wrong: this IS the error
            # Already failing (e.g. the DB dropped): keep the ORIGINAL error, log this one.
            log.warning("uow_rollback_failed", original_error=type(exc).__name__, exc_info=True)
        finally:
            await session.close()  # the connection goes back to the pool right here

    async def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("commit() called outside `async with uow:`")
        await self._session.commit()

    def _bind(self, session: AsyncSession) -> None:
        """Hook: create this feature's repositories on the session (override in subclasses)."""
