"""Catalog business errors."""

from store.core.errors import NotFoundError


class ProductNotFound(NotFoundError):
    def __init__(self, product_id: int) -> None:
        super().__init__(f"No product with id {product_id}.")
        self.product_id = product_id
