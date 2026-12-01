"""RFC 9457 problem details: one error shape for every failure response.

Clients (and support) can parse every error the same way, whatever the cause.
"""

from http import HTTPStatus
from typing import Any

import structlog
from starlette.responses import JSONResponse

PROBLEM_CONTENT_TYPE = "application/problem+json"  # RFC 9457 media type


def problem_response(
    status: int,
    *,
    detail: str | None = None,
    instance: str | None = None,
) -> JSONResponse:
    """Build a problem response. type "about:blank" = the HTTP status itself names the problem."""
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,  # 404 → "Not Found"
        "status": status,
    }
    if detail is not None:
        body["detail"] = detail  # human-readable, safe for clients: never internals
    if instance is not None:
        body["instance"] = instance  # which request failed (the path)
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    if request_id is not None:
        body["request_id"] = request_id  # extension member: quote it to support
    return JSONResponse(body, status_code=status, media_type=PROBLEM_CONTENT_TYPE)
