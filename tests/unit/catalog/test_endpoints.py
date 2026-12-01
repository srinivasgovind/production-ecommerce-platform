"""GET /products/{id} through the real app, with the service wired to in-memory fakes."""

from collections.abc import Iterator
from http import HTTPStatus
from typing import Any

import pytest
from fastapi.testclient import TestClient

from store.catalog.dependencies import get_catalog_service
from store.catalog.service import CatalogService
from store.main import create_app

PROBLEM = "application/problem+json"


@pytest.fixture
def client(uow: Any) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_catalog_service] = lambda: CatalogService(uow)  # no DB
    yield TestClient(app)


def test_returns_product_without_exposing_stock(client: TestClient) -> None:
    response = client.get("/products/1")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Classic Tee",
        "description": "",
        "category_slug": "t-shirts",
        "variants": [
            {
                "sku": "TEE-BLK-M",
                "size": "M",
                "color": "Black",
                "price_cents": 2499,
                "currency": "USD",
                "in_stock": True,
            }
        ],
    }


def test_missing_product_is_a_404_problem(client: TestClient) -> None:
    response = client.get("/products/999", headers={"X-Request-ID": "trace-404"})

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "No product with id 999.",
        "instance": "/products/999",
        "request_id": "trace-404",
    }


@pytest.mark.parametrize("bad_id", ["0", "-5", "abc", str(2**63)])
def test_invalid_id_is_a_422_problem(client: TestClient, bad_id: str) -> None:
    response = client.get(f"/products/{bad_id}")

    assert response.status_code == 422
    assert response.headers["content-type"] == PROBLEM
    body = response.json()
    # The stdlib phrase for 422 differs by Python version ("Entity" in 3.12, "Content" in 3.13+).
    assert body["title"] == HTTPStatus(422).phrase
    assert body["errors"][0]["loc"] == ["path", "product_id"]
    assert "input" not in body["errors"][0]  # the raw input is never echoed back


def test_unknown_route_uses_the_same_problem_shape(client: TestClient) -> None:
    response = client.get("/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM
    assert response.json()["title"] == "Not Found"
