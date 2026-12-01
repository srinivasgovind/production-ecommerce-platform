"""SqlUnitOfWork lifecycle with a stand-in session (no database)."""

from typing import Any, cast

import pytest

from store.core.uow import SqlUnitOfWork


class BrokenSession:
    """A session whose connection died: rollback fails, close still works."""

    def __init__(self) -> None:
        self.closed = False

    async def rollback(self) -> None:
        raise ConnectionError("connection lost")

    async def close(self) -> None:
        self.closed = True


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
