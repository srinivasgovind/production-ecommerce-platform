"""Business error families. Inner layers raise them; the API edge maps each family to HTTP.

Domain code never knows about status codes: the same error can become a 404 over HTTP,
NOT_FOUND over gRPC, or "skip" in a queue worker.
"""


class DomainError(Exception):
    """Root of every business error. Unmapped subclasses are treated as server errors."""


class NotFoundError(DomainError):
    """Something the caller asked for doesn't exist."""
