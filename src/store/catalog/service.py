"""Catalog service: business rules for browsing products. No HTTP, no SQL."""

from typing import Protocol

from store.catalog.domain import Product
from store.catalog.errors import ProductNotFound


class ProductRepository(Protocol):
    """What the service needs from storage. SQL repo in production, a fake in unit tests."""

    async def get(self, product_id: int) -> Product | None: ...


class CatalogService:
    def __init__(self, products: ProductRepository) -> None:
        self._products = products

    async def get_product(self, product_id: int) -> Product:
        product = await self._products.get(product_id)
        if product is None:
            raise ProductNotFound(product_id)  # a business fact; the API maps it to 404
        return product
