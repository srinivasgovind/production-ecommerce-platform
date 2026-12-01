"""Catalog domain: what a product and a variant ARE, with no HTTP and no SQL."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Variant:
    sku: str
    size: str | None
    color: str | None
    price_cents: int
    stock: int

    @property
    def in_stock(self) -> bool:
        return self.stock > 0


@dataclass(frozen=True)
class Product:
    id: int
    name: str
    description: str
    category_slug: str
    variants: tuple[Variant, ...]
