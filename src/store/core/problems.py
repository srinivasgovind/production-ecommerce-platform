"""RFC 9457 problem details: one error shape for every failure response.

Clients (and support) can parse every error the same way, whatever the cause.
"""

from http import HTTPStatus
from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response

from store.core.errors import DomainError, NotFoundError

log = structlog.get_logger()

PROBLEM_CONTENT_TYPE = "application/problem+json"  # RFC 9457 media type
NO_BODY_STATUSES = {204, 304}  # responses that must never carry a body


def problem_response(
    status: int,
    *,
    detail: str | None = None,
    instance: str | None = None,
    extensions: dict[str, Any] | None = None,
) -> JSONResponse:
    """Build a problem response. type "about:blank" = the HTTP status itself names the problem."""
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": _title(status),  # 404 → "Not Found"
        "status": status,
    }
    if detail is not None:
        body["detail"] = detail  # human-readable, safe for clients: never internals
    if instance is not None:
        body["instance"] = instance  # which request failed (the path)
    request_id = structlog.contextvars.get_contextvars().get("request_id")
    if request_id is not None:
        body["request_id"] = request_id  # extension member: quote it to support
    body.update(extensions or {})  # problem-specific extra members, e.g. validation "errors"
    return JSONResponse(body, status_code=status, media_type=PROBLEM_CONTENT_TYPE)


def _title(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:  # non-standard codes (e.g. 499, 520) must not crash the error handler
        return "Error"


class Problem(BaseModel):
    """The error body, for the OpenAPI docs (what clients can rely on)."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    request_id: str | None = None


class ValidationErrorItem(BaseModel):
    loc: list[str | int]  # where: ["path", "product_id"]
    msg: str  # what: "Input should be greater than 0"
    type: str  # machine-readable: "greater_than"


class ValidationProblem(Problem):
    """The 422 body: a problem plus the list of invalid fields."""

    errors: list[ValidationErrorItem]


# Add to a route's `responses=` so /docs shows the error shape and media type.
PROBLEM_DOC: dict[str, Any] = {"model": Problem, "content": {PROBLEM_CONTENT_TYPE: {}}}
VALIDATION_PROBLEM_DOC: dict[str, Any] = {
    "model": ValidationProblem,
    "content": {PROBLEM_CONTENT_TYPE: {}},
}


async def _not_found(request: Request, exc: Exception) -> Response:
    return problem_response(404, detail=str(exc), instance=request.url.path)


async def _unmapped_domain_error(request: Request, exc: Exception) -> Response:
    # A business error with no HTTP mapping is a bug in OUR code: log it, answer generically.
    log.error("unmapped_domain_error", error=type(exc).__name__, exc_info=exc)
    return problem_response(500, instance=request.url.path)


async def _validation_failed(request: Request, exc: Exception) -> Response:
    if not isinstance(exc, RequestValidationError):  # narrows the type; never true in practice
        raise exc
    errors = [  # only where + what; never echo the input back (it may hold secrets or junk)
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return problem_response(
        422,
        detail="Request validation failed.",
        instance=request.url.path,
        extensions={"errors": errors},
    )


async def _http_error(request: Request, exc: Exception) -> Response:
    # Framework errors (unknown route 404, wrong method 405) get the same shape as ours.
    if not isinstance(exc, HTTPException):
        raise exc
    if exc.status_code in NO_BODY_STATUSES:  # HTTP forbids a body here (as Starlette does)
        return Response(status_code=exc.status_code, headers=exc.headers)
    # `detail` is a string in our contract; structured details would break clients' parsing.
    detail = exc.detail if isinstance(exc.detail, str) else None
    response = problem_response(exc.status_code, detail=detail, instance=request.url.path)
    response.headers.update(exc.headers or {})  # e.g. "Allow" on a 405
    return response


def register_problem_handlers(app: FastAPI) -> None:
    """Map every error family to one HTTP problem. Most specific class wins."""
    app.add_exception_handler(NotFoundError, _not_found)
    app.add_exception_handler(DomainError, _unmapped_domain_error)
    app.add_exception_handler(RequestValidationError, _validation_failed)
    app.add_exception_handler(HTTPException, _http_error)
