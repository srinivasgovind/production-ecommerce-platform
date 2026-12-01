"""Shared catalog test data and in-memory fakes (no database)."""

from types import TracebackType
from typing import Self

import pytest

from store.catalog.domain import Product, Variant

CLASSIC_TEE = Product(
    id=1,
    name="Classic Tee",
    description="",
    category_slug="t-shirts",
    variants=(Variant(sku="TEE-BLK-M", size="M", color="Black", price_cents=2499, stock=1),),
)


class FakeProductRepository:
    def __init__(self, products: list[Product]) -> None:
        self._by_id = {product.id: product for product in products}

    async def get(self, product_id: int) -> Product | None:
        return self._by_id.get(product_id)


class FakeCatalogUnitOfWork:
    """Same contract as SqlCatalogUnitOfWork, all in memory; records what the service did."""

    def __init__(self, products: list[Product]) -> None:
        self.products = FakeProductRepository(products)
        self.committed = False
        self.open = False

    async def __aenter__(self) -> Self:
        self.open = True
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.open = False

    async def commit(self) -> None:
        self.committed = True


@pytest.fixture
def classic_tee() -> Product:
    return CLASSIC_TEE


@pytest.fixture
def uow() -> FakeCatalogUnitOfWork:
    return FakeCatalogUnitOfWork([CLASSIC_TEE])
