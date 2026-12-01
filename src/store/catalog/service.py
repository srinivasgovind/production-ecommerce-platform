"""Catalog service: business rules for browsing products. No HTTP, no SQL."""

from typing import Protocol

from store.catalog.domain import Product
from store.catalog.errors import ProductNotFound
from store.core.uow import UnitOfWork


class ProductRepository(Protocol):
    """What the service needs from storage. SQL repo in production, a fake in unit tests."""

    async def get(self, product_id: int) -> Product | None: ...


class CatalogUnitOfWork(UnitOfWork, Protocol):
    """One transaction + the repositories catalog operations need."""

    @property
    def products(self) -> ProductRepository: ...


class CatalogService:
    def __init__(self, uow: CatalogUnitOfWork) -> None:
        self._uow = uow

    async def get_product(self, product_id: int) -> Product:
        async with self._uow:  # read-only: no commit; the connection is returned on exit
            product = await self._uow.products.get(product_id)
        if product is None:
            raise ProductNotFound(product_id)  # a business fact; the API maps it to 404
        return product
