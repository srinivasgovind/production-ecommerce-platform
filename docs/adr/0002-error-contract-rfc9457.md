# ADR 0002: Domain errors mapped once at the edge, returned as RFC 9457 problem details

- **Status:** Accepted
- **Date:** Day 9 (S0 step 4)

## Context
Errors can be raised deep in the service layer ("product 999 doesn't exist") but must reach clients as HTTP. If services raise HTTP exceptions, business code depends on HTTP and can't be reused by workers or CLIs. If every route catches errors itself, the error format drifts route by route.

## Decision
- Inner layers raise **domain errors** from one family tree in `core/errors.py`: `DomainError` → `NotFoundError` → `ProductNotFound`, ... They carry no HTTP status.
- `core/problems.py` maps each family to HTTP **once** (`register_problem_handlers`): `NotFoundError` → 404, unmapped `DomainError` → logged + 500, request validation → 422, framework HTTP errors (unknown route, 405) → same shape.
- Every error body follows **RFC 9457** (`application/problem+json`): `type`, `title`, `status`, `detail`, `instance`, plus `request_id` (and `errors` for 422).
- Unhandled crashes are caught by the request middleware: logged once with the traceback, answered with a generic 500 problem that carries the request ID and no internals.
- 422 responses list where and what failed, never the submitted input.

## Consequences
- One parsing path for clients; support can trace any failure by `request_id`.
- A new error family needs one handler; new errors inside a family need none.
- The `title` comes from Python's `HTTPStatus` phrases, which changed for 422 between Python 3.12 and 3.13; clients must rely on `status`, not `title`.

## Alternatives considered
- **Status codes inside domain errors** (polarsource/polar: `PolarError(message, status_code)`): fewer moving parts, but couples business code to HTTP. We keep the domain protocol-free so the same error can become gRPC `NOT_FOUND` or a queue worker's "skip".
- **Framework default** (`{"detail": ...}`): not a standard; no type, instance or request ID.

## Sources
- RFC 9457, Problem Details for HTTP APIs.
- *Architecture Patterns with Python* (Percival & Gregory): domain kept free of infrastructure.
- FastAPI/Starlette docs: exception handlers; pure ASGI middleware.
