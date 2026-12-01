"""Problem responses keep their contract even for unusual errors."""

from fastapi import HTTPException, Response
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


def test_not_modified_has_no_body() -> None:
    app = create_app()

    async def cached() -> None:
        raise HTTPException(status_code=304)

    app.add_api_route("/cached", cached)

    response = TestClient(app).get("/cached")

    assert response.status_code == 304
    assert response.content == b""


def test_request_id_header_is_never_duplicated() -> None:
    app = create_app()

    async def upstream() -> Response:
        return Response(headers={"X-Request-ID": "from-upstream"})

    app.add_api_route("/upstream", upstream)

    response = TestClient(app).get("/upstream", headers={"X-Request-ID": "ours-1"})

    assert response.headers.get_list("X-Request-ID") == ["ours-1"]
