"""App entry point: builds the FastAPI app and plugs in the routers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from store.catalog.endpoints import router as catalog_router
from store.config import Settings, get_settings
from store.core.db import create_engine, create_session_factory, database_check
from store.core.health import router as health_router
from store.core.logs import configure_logging
from store.core.middleware import RequestContextMiddleware
from store.core.problems import register_problem_handlers


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup (before yield) and shutdown (after yield) of one app process."""
    settings: Settings = app.state.settings
    engine = create_engine(
        settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout_s=settings.db_pool_timeout_s,
        connect_timeout_s=settings.db_connect_timeout_s,
    )
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    # Readiness gets its own 1-connection pool. A full request pool means "busy", not "down":
    # if /ready borrowed from it, a traffic spike would fail /ready on every instance and the
    # load balancer would pull them all at once (a slowdown turned into an outage).
    probe_engine = create_engine(
        settings.database_url,
        pool_size=1,
        max_overflow=0,
        pool_timeout_s=settings.db_pool_timeout_s,
        connect_timeout_s=settings.db_connect_timeout_s,
    )
    app.state.readiness_checks["database"] = database_check(probe_engine)
    try:
        yield  # the app serves requests while paused here
    finally:
        try:
            await engine.dispose()  # shutdown (even after an error): close pooled connections
        finally:
            await probe_engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    """App factory: every call builds a fresh app. Tests can pass their own Settings."""
    settings = settings or get_settings()  # bad config → ValidationError HERE, before any traffic
    configure_logging(settings.log_level, settings.log_format)

    app = FastAPI(title="Store API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings  # one place to reach config at run time
    app.state.readiness_checks = {}  # name → async check; lifespan adds "database"
    app.state.readiness_timeout_s = settings.readiness_check_timeout_s
    app.add_middleware(RequestContextMiddleware)  # wraps EVERY request (pure ASGI)
    register_problem_handlers(app)  # one error shape (RFC 9457) for every failure
    app.include_router(health_router)
    app.include_router(catalog_router)
    return app


app = create_app()  # what uvicorn runs: `uvicorn store.main:app`
