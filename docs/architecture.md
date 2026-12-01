# Architecture

How this codebase is organized, the rules that keep it that way, and how to add a feature.
Decisions and their trade-offs are in [`docs/adr/`](adr/).

## Layout
```
src/store/
├── main.py           composition root: builds the app, plugs core + features together
├── config.py         settings from env vars, validated at startup
├── core/             app-agnostic building blocks (no feature, model or config imports)
│   ├── db.py         engine (pool), session factory, DB readiness check
│   ├── uow.py        Unit of Work: one operation = one transaction
│   ├── errors.py     DomainError family (no HTTP)
│   ├── problems.py   RFC 9457 error responses + handlers
│   ├── middleware.py request ID, access log, safe 500
│   ├── health.py     /health (liveness), /ready (readiness)
│   ├── logs.py       structured logging
│   └── models.py     ORM Base + constraint naming convention
├── models/           every table; __init__.py imports them all (Alembic needs that)
└── catalog/          one feature (every feature has the same files)
    ├── endpoints.py    HTTP in/out only
    ├── schemas.py      response/request shapes (the API contract)
    ├── dependencies.py wiring: builds the service for each request
    ├── service.py      one use case per method; owns the transaction via the UoW
    ├── repository.py   SQL ↔ domain objects; the feature's SQL Unit of Work
    ├── domain.py       what things are + business rules (no SQL, no HTTP)
    └── errors.py       the feature's domain errors
```

## Rules (enforced by import-linter in pre-commit and CI)
1. Calls only go down: `endpoints → dependencies/schemas → service/repository → domain/errors`.
2. `service` never imports `repository` (it gets repositories through the Unit of Work Protocol).
3. `domain` and `errors` import no SQLAlchemy, FastAPI or tables.
4. `core` imports no feature, `models`, `config` or `main`.
5. A feature uses another feature only through that feature's service (or events), never its repository or tables.

## A request, end to end: `GET /products/1`
1. `core/middleware.py` picks the request ID and binds it to every log line.
2. `catalog/endpoints.py` validates `product_id` (1 ≤ id ≤ BIGINT max) and receives `CatalogService` from `catalog/dependencies.py`.
3. `CatalogService.get_product` opens the Unit of Work (`async with uow:`); the first query borrows a connection.
4. `SqlProductRepository` runs 2 queries (product + category join, variants `IN` list) and returns domain objects.
5. The block ends: rollback (read-only) and close, so the connection goes back to the pool before the response is built.
6. Not found → `ProductNotFound` → `core/problems.py` → 404 problem. Found → `ProductOut` (stock count hidden).
7. The middleware adds `X-Request-ID` and writes one access log line.

## Adding a feature (e.g. `cart`)
1. **Tables:** `models/cart.py`, then import the classes in `models/__init__.py`.
2. **Migration:** `uv run alembic revision --autogenerate -m "..."`; review the file and `--sql` against ADR 0004; test upgrade → downgrade → upgrade and `alembic check`.
3. **Domain:** `cart/domain.py` (frozen dataclasses + rules) and `cart/errors.py` (subclass a `core/errors.py` family).
4. **Repository + UoW:** `cart/repository.py` with the SQL repository and `SqlCartUnitOfWork(SqlUnitOfWork)` whose `_bind` creates the repositories.
5. **Service:** `cart/service.py` with a `CartUnitOfWork` Protocol; one method per use case; `async with uow:` short and DB-only; commit explicitly for writes.
6. **API:** `cart/schemas.py`, `cart/dependencies.py` (provider + `Annotated` alias), `cart/endpoints.py` (bounded inputs, `responses=` with `PROBLEM_DOC`).
7. **Wire:** `app.include_router(...)` in `main.py`; add the feature's layers contract to `[tool.importlinter]`.
8. **Tests:** service tests with a fake UoW; endpoint tests with `dependency_overrides`; repository tests against real Postgres.
9. **Docs:** an ADR for any new decision; update this file if a rule changes.

## Limits to watch (split or move logic when crossed)
- Service file over ~400 lines, method over ~30 lines, or more than ~5 unrelated dependencies.
- Business math or `if/elif` chains on types inside a service: move rules into the domain or a policy class.
