"""API contract: exactly what leaves the service. Anything not listed here is never sent."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class VariantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # can be built from any object's attributes

    sku: str
    size: str | None
    color: str | None
    price_cents: int  # $24.99 → 2499
    currency: Literal["USD"] = "USD"  # explicit, so clients never guess
    in_stock: bool  # not the exact count: competitors shouldn't see our stock levels


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    category_slug: str
    variants: list[VariantOut]
