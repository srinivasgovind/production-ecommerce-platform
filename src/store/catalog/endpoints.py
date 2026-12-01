"""Catalog HTTP endpoints: read the request, call the service, shape the response. No logic."""

from typing import Annotated

from fastapi import APIRouter, Path

from store.catalog.dependencies import CatalogServiceDep
from store.catalog.schemas import ProductOut
from store.core.models import PG_BIGINT_MAX
from store.core.problems import PROBLEM_DOC, VALIDATION_PROBLEM_DOC

router = APIRouter(prefix="/products", tags=["catalog"])

# Bounded at the edge: 0, negatives and ids beyond BIGINT get a 422 without touching the DB.
ProductId = Annotated[int, Path(gt=0, le=PG_BIGINT_MAX)]


@router.get("/{product_id}", responses={404: PROBLEM_DOC, 422: VALIDATION_PROBLEM_DOC})
async def get_product(product_id: ProductId, service: CatalogServiceDep) -> ProductOut:
    product = await service.get_product(product_id)  # ProductNotFound → 404 (core/problems.py)
    return ProductOut.model_validate(product)
