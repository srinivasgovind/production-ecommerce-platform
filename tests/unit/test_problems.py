"""Problem responses keep their contract even for unusual errors."""

from fastapi import HTTPException
from fastapi.testclient import TestClient

from store.main import create_app


def test_nonstandard_status_and_structured_detail_keep_the_contract() -> None:
    app = create_app()

    async def odd() -> None:
        raise HTTPException(status_code=499, detail={"field": "sku"})  # unknown code, dict detail

    app.add_api_route("/odd", odd)

    response = TestClient(app).get("/odd")

    assert response.status_code == 499  # not turned into a 500 by a crashing handler
    body = response.json()
    assert body["title"] == "Error"
    assert "detail" not in body  # `detail` stays a string or is left out
