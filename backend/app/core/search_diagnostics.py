"""Request-only error groups; never retain exceptions or their text in logs."""

from json import JSONDecodeError

import httpx
from pydantic import ValidationError
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from app.core.request_logging import current_trace
from app.search.retrieval_timing import PHASES, SEARCH_ROUTES, current_retrieval_timings


def _category(error: Exception | None) -> str:
    if error is None:
        return "service_not_ready"
    from app.services.text_search import SearchAdapterClosed, SearchLockTimeout, SearchMetadataDrift
    # Adapters intentionally suppress public chaining with `from None`, but
    # __context__ still carries the internal failure. Bound traversal and cycles.
    pending, seen = [error], set()
    while pending and len(seen) < 16:
        item = pending.pop()
        if not isinstance(item, Exception) or id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, SearchAdapterClosed):
            return "service_closed"
        if isinstance(item, SearchLockTimeout):
            return "timeout"
        if isinstance(item, SearchMetadataDrift):
            return "metadata_drift"
        if isinstance(item, (httpx.TimeoutException, TimeoutError)):
            return "timeout"
        if isinstance(item, (httpx.TransportError, ConnectionError)):
            return "transport"
        if isinstance(item, (ValidationError, JSONDecodeError, httpx.DecodingError)):
            return "response_validation"
        if isinstance(item, (httpx.HTTPStatusError, UnexpectedResponse)):
            return "remote_http_error"
        pending.extend([item.__context__, item.__cause__])
        # Read `.source` only on the known client wrapper. Do not inspect arbitrary
        # attributes, messages, reason strings, request/response bodies or URLs.
        if isinstance(item, ResponseHandlingException):
            pending.append(item.source)
    return "unclassified"


def record_search_failure(error: Exception | None = None, *, phase: str | None = None) -> None:
    """Attach only fixed group/phase strings to this request's completion log.

    This observes the existing mapping; it does not retry, change status codes,
    touch retrieval state or persist a search event. Outside POST search, no-op.
    """
    trace = current_trace.get()
    if (trace is None or trace.scope.get("method") != "POST"
            or getattr(trace.scope.get("route"), "path", None) not in SEARCH_ROUTES):
        return
    resolved_phase = phase if phase in (PHASES | {"metadata"}) else "unknown"
    if resolved_phase == "unknown":
        timings = current_retrieval_timings.get()
        if timings is not None and timings.scope is trace.scope:
            # Inner phases finish first when unwinding. Prefer inner retrieval phases
            # over lock wrappers, but retain adapter_lock_wait when lock acquisition failed.
            resolved_phase = next(
                (name for name in timings.failed
                 if name in PHASES and name not in {"adapter_lock_wait", "adapter_locked"}),
                "adapter_lock_wait" if "adapter_lock_wait" in timings.failed else "unknown",
            )
    trace.search_failure = {"category": _category(error), "phase": resolved_phase}
