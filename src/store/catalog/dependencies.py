"""Catalog wiring: builds what catalog endpoints need, fresh for every request.

The only place that knows which implementations are used. Tests swap them with
app.dependency_overrides[get_catalog_service].
"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from store.catalog.repository import SqlCatalogUnitOfWork
from store.catalog.service import CatalogService
from store.core.db import get_session_factory

SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]


async def get_catalog_service(session_factory: SessionFactoryDep) -> CatalogService:
    return CatalogService(SqlCatalogUnitOfWork(session_factory))


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]
