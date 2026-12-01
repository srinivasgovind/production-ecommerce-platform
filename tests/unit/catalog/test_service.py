"""CatalogService with in-memory fakes: business rules tested without a database."""

from typing import Any

import pytest

from store.catalog.domain import Product
from store.catalog.errors import ProductNotFound
from store.catalog.service import CatalogService
from store.core.errors import NotFoundError


@pytest.mark.anyio
async def test_get_product_returns_it(uow: Any, classic_tee: Product) -> None:
    product = await CatalogService(uow).get_product(1)

    assert product == classic_tee
    assert product.variants[0].in_stock


@pytest.mark.anyio
async def test_missing_product_raises_not_found(uow: Any) -> None:
    with pytest.raises(ProductNotFound) as excinfo:
        await CatalogService(uow).get_product(999)

    assert excinfo.value.product_id == 999
    assert isinstance(excinfo.value, NotFoundError)  # the API maps this family to 404


@pytest.mark.anyio
async def test_read_never_commits_and_closes_the_unit_of_work(uow: Any) -> None:
    await CatalogService(uow).get_product(1)

    assert not uow.committed  # a read must not write
    assert not uow.open  # connection given back before the response is built
