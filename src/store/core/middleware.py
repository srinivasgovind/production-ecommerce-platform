"""Request context middleware (pure ASGI).

For every HTTP request: a request ID on every log line and on every response (even crashes),
one access log line, and a safe 500 problem response for any crash nothing else handled.
"""

import asyncio
import re
import time
import uuid

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from store.core.problems import problem_response

log = structlog.get_logger()

REQUEST_ID_HEADER = "X-Request-ID"
CLIENT_CLOSED_REQUEST = 499  # nginx convention: the client went away before we answered
_SAFE_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")  # letters, digits, dashes; max 64 chars


def _pick_request_id(incoming: str | None) -> str:
    # Reuse the caller's ID (e.g. from the load balancer) so one request has one ID end to end.
    # But never trust it blindly: junk or a 10 KB string would end up in every log line.
    if incoming and _SAFE_ID.match(incoming):
        return incoming
    return uuid.uuid4().hex


class RequestContextMiddleware:
    """Pure ASGI (no BaseHTTPMiddleware): no extra task per request, safe with streaming."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":  # lifespan and websockets pass straight through
            await self.app(scope, receive, send)
            return

        request_id = _pick_request_id(Headers(scope=scope).get(REQUEST_ID_HEADER))
        structlog.contextvars.clear_contextvars()  # empty this request's backpack first
        structlog.contextvars.bind_contextvars(request_id=request_id)  # every log line has it

        status = 500  # stays 500 unless a response actually starts
        response_started = False
        failed = False  # True when the request crashed, even after a 200 had started streaming
        start = time.perf_counter()

        async def send_with_request_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":  # first message: status + headers
                status, response_started = message["status"], True
                message.setdefault("headers", [])  # ASGI allows a start message without headers
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id  # set, not append
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except asyncio.CancelledError:
            if not response_started:
                status = CLIENT_CLOSED_REQUEST  # don't count disconnects as server errors
            raise  # cancellation must always propagate
        except Exception:
            failed = True
            log.exception("unhandled_error", method=scope["method"], path=scope["path"])
            if response_started:
                # Headers already sent: nothing safe to replace them with. The server logs this
                # traceback again (without our request_id); accepted, since it's rare.
                raise
            # Last line of defense: generic body (no internals) + the request ID to quote.
            response = problem_response(500, instance=scope["path"])
            await response(scope, receive, send_with_request_id)
        finally:
            log.info(
                "request",
                method=scope["method"],
                path=scope["path"],
                status=status,
                failed=failed,
                duration_ms=round((time.perf_counter() - start) * 1000, 1),
            )
