"""Catalog repository: the only code that knows how products are stored and loaded."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from store import models
from store.catalog.domain import Product, Variant
from store.core.uow import SqlUnitOfWork


class SqlProductRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, product_id: int) -> Product | None:
        stmt = (
            select(models.Product)
            .where(models.Product.id == product_id)
            .options(
                joinedload(models.Product.category),  # 1 row each → JOIN in the same query
                selectinload(models.Product.variants),  # many rows → 1 extra query: WHERE IN (...)
            )
        )
        row = await self._session.scalar(stmt)  # first result or None
        return _to_domain(row) if row is not None else None


class SqlCatalogUnitOfWork(SqlUnitOfWork):
    """Catalog's repositories, all on the unit of work's single session."""

    products: SqlProductRepository

    def _bind(self, session: AsyncSession) -> None:
        self.products = SqlProductRepository(session)

    def _unbind(self) -> None:
        del self.products  # uow.products outside `async with` → AttributeError, not a leak


def _to_domain(row: models.Product) -> Product:
    """Table row → domain object. Stops SQLAlchemy objects leaking into other layers."""
    return Product(
        id=row.id,
        name=row.name,
        description=row.description,
        category_slug=row.category.slug,
        variants=tuple(
            Variant(sku=v.sku, size=v.size, color=v.color, price_cents=v.price_cents, stock=v.stock)
            for v in row.variants
        ),
    )
