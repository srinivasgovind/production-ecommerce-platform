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
        session = self._session_factory()
        try:
            self._bind(session)  # every repository shares this one session/transaction
        except BaseException:
            await session.close()  # `async with` won't call __aexit__ if __aenter__ fails
            raise
        self._session = session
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
        self._unbind()  # repositories must not outlive their session: misuse fails loudly

        cleanup_errors: list[Exception] = []
        try:
            await session.rollback()  # no-op after commit(); undoes everything otherwise
        except Exception as error:  # e.g. the connection already died
            cleanup_errors.append(error)
        finally:
            # Runs even if the task is cancelled mid-rollback (CancelledError is not an
            # Exception): the connection must always go back to the pool.
            try:
                await session.close()
            except Exception as error:
                cleanup_errors.append(error)
        if not cleanup_errors:
            return
        if exc is None:
            raise cleanup_errors[0]  # nothing else went wrong: this IS the error
        # Already failing: keep the ORIGINAL error for the caller, record the cleanup ones.
        log.warning(
            "uow_cleanup_failed",
            original_error=type(exc).__name__,
            cleanup_errors=[type(error).__name__ for error in cleanup_errors],
        )

    async def commit(self) -> None:
        if self._session is None:
            raise RuntimeError("commit() called outside `async with uow:`")
        await self._session.commit()

    def _bind(self, session: AsyncSession) -> None:
        """Hook: create this feature's repositories on the session (override in subclasses)."""

    def _unbind(self) -> None:
        """Hook: drop the repositories when the session closes (override with _bind)."""
