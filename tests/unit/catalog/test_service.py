"""CatalogService with in-memory fakes: business rules tested without a database."""

from types import TracebackType
from typing import Self

import pytest

from store.catalog.domain import Product, Variant
from store.catalog.errors import ProductNotFound
from store.catalog.service import CatalogService
from store.core.errors import NotFoundError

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


@pytest.mark.anyio
async def test_get_product_returns_it() -> None:
    uow = FakeCatalogUnitOfWork([CLASSIC_TEE])

    product = await CatalogService(uow).get_product(1)

    assert product == CLASSIC_TEE
    assert product.variants[0].in_stock


@pytest.mark.anyio
async def test_missing_product_raises_not_found() -> None:
    uow = FakeCatalogUnitOfWork([CLASSIC_TEE])

    with pytest.raises(ProductNotFound) as excinfo:
        await CatalogService(uow).get_product(999)

    assert excinfo.value.product_id == 999
    assert isinstance(excinfo.value, NotFoundError)  # the API maps this family to 404


@pytest.mark.anyio
async def test_read_never_commits_and_closes_the_unit_of_work() -> None:
    uow = FakeCatalogUnitOfWork([CLASSIC_TEE])

    await CatalogService(uow).get_product(1)

    assert not uow.committed  # a read must not write
    assert not uow.open  # connection given back before the response is built
