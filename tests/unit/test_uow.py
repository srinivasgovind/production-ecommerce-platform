"""SqlUnitOfWork lifecycle with a stand-in session (no database)."""

from typing import Any, cast

import pytest

from store.catalog.repository import SqlCatalogUnitOfWork
from store.core.uow import SqlUnitOfWork


class BrokenSession:
    """A session whose connection died: rollback fails, close still works."""

    def __init__(self, close_fails: bool = False) -> None:
        self.closed = False
        self.close_fails = close_fails

    async def rollback(self) -> None:
        raise ConnectionError("connection lost")

    async def close(self) -> None:
        self.closed = True
        if self.close_fails:
            raise OSError("socket already closed")


def make_uow(session: BrokenSession) -> SqlUnitOfWork:
    return SqlUnitOfWork(cast(Any, lambda: session))  # factory stand-in: returns our session


@pytest.mark.anyio
async def test_failed_rollback_does_not_hide_the_original_error() -> None:
    session = BrokenSession()

    with pytest.raises(TimeoutError):  # the real cause, not ConnectionError
        async with make_uow(session):
            raise TimeoutError("query timed out")

    assert session.closed  # connection still handed back


@pytest.mark.anyio
async def test_failed_rollback_surfaces_when_nothing_else_failed() -> None:
    session = BrokenSession()

    with pytest.raises(ConnectionError):
        async with make_uow(session):
            pass

    assert session.closed


@pytest.mark.anyio
async def test_failing_close_does_not_hide_the_original_error_either() -> None:
    session = BrokenSession(close_fails=True)

    with pytest.raises(TimeoutError):
        async with make_uow(session):
            raise TimeoutError("query timed out")


@pytest.mark.anyio
async def test_repositories_are_unusable_after_the_block() -> None:
    uow = SqlCatalogUnitOfWork(cast(Any, lambda: BrokenSession()))

    with pytest.raises(ConnectionError):  # BrokenSession's rollback fails on exit
        async with uow:
            assert uow.products is not None

    with pytest.raises(AttributeError):  # no silent query on a closed session
        _ = uow.products
