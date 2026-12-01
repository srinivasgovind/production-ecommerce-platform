# ADR 0003: Services depend on a Unit of Work, not on sessions or repositories

- **Status:** Accepted
- **Date:** Day 9 (S0 step 4)

## Context
Use cases like checkout touch many repositories (carts, variants, orders, payments) and must save all or nothing. Injecting each repository separately gives long constructors and leaves no single owner of the transaction. Services that commit on their own (sometimes halfway through) risk half-finished writes.

## Decision
- `core/uow.py` defines a `UnitOfWork` Protocol (`async with`, `commit()`) and `SqlUnitOfWork`: one operation = one session = one transaction. Leaving the block without `commit()` rolls back. The session is closed on exit, so the DB connection is held only inside the block.
- Each feature subclasses it and creates its repositories in `_bind(session)` (e.g. `SqlCatalogUnitOfWork.products`). Services depend on a feature Protocol (`CatalogUnitOfWork`), never on SQLAlchemy.
- Wiring lives only in each feature's `dependencies.py` (FastAPI `Depends`). Routes receive a ready service. Tests swap it with `app.dependency_overrides` or pass an in-memory fake UoW.
- Keep `async with uow:` blocks short and DB-only: no external calls (payments, email) inside them.

## Consequences
- Explicit, atomic commits; rollback is the default.
- Service logic is unit-tested without a database; mypy checks fakes against the Protocol.
- Cost: one extra abstraction even for reads. Kept everywhere for one consistent pattern.
- Open question for the checkout stage: transactions spanning several features (decided in its own ADR).

## Alternatives considered
- **Session passed to service methods, repositories built inside, a middleware commits** (polarsource/polar): proven and simple; services then depend on concrete SQL repositories, so unit tests need a real database.
- **Service functions that take a session and commit themselves** (Netflix/dispatch): simplest; allows partial commits inside one operation.

## Sources
- *Architecture Patterns with Python*, chapters on Repository, Service Layer, Unit of Work (cosmicpython/code).
- SQLAlchemy 2.0 docs: Session basics, asyncio; one session per task.
- FastAPI docs: Dependencies, Testing Dependencies with Overrides.
