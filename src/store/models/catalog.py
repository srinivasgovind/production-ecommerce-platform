"""Catalog tables: categories ─< products ─< variants. Only repositories should import these."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from store.core.models import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True)  # URL-safe: "t-shirts"


class Product(Base):
    """What customers browse: name, description, category."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # RESTRICT: a category with products can't be deleted; move or archive the products first.
    category_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("categories.id", ondelete="RESTRICT"),
        index=True,  # Postgres never indexes FK columns itself: filters + the RESTRICT check
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    category: Mapped[Category] = relationship()
    variants: Mapped[list["Variant"]] = relationship(
        back_populates="product",
        order_by="Variant.id",  # stable order in responses
        # Let Postgres's ON DELETE CASCADE remove variants. Without these, session.delete(product)
        # loads every variant and sets product_id = NULL first, which violates NOT NULL.
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Variant(Base):
    """What we actually sell and count: one size/colour, with its own SKU, price and stock."""

    __tablename__ = "variants"
    __table_args__ = (
        CheckConstraint("price_cents > 0", name="price_positive"),
        CheckConstraint("stock >= 0", name="stock_not_negative"),  # can't sell what we don't have
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # CASCADE: variants only exist inside their product. (Sold variants will be protected by
    # order lines pointing at them, and products get archived, not deleted, in real use.)
    product_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("products.id", ondelete="CASCADE"),
        index=True,  # loading a product's variants + the CASCADE delete both look up by this
    )
    sku: Mapped[str] = mapped_column(String(64), unique=True)  # warehouse barcode: "TEE-BLK-M"
    size: Mapped[str | None] = mapped_column(String(20))  # None = one-size item
    color: Mapped[str | None] = mapped_column(String(30))
    price_cents: Mapped[int] = mapped_column(BigInteger)  # $24.99 → 2499 (USD cents, never float)
    stock: Mapped[int] = mapped_column(Integer, server_default="0")

    product: Mapped[Product] = relationship(back_populates="variants")
