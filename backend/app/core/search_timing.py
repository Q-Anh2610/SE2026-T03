"""Wall time tại biên API/DB, dùng lại context request #137; không đo encoder."""

from contextlib import contextmanager
from time import perf_counter

from app.core.request_logging import current_trace

SEARCH_PHASES = frozenset({'image_validation', 'retrieval', 'db_engine', 'metadata',
                           'response_build', 'event_commit'})
SEARCH_ROUTES = frozenset({'/api/v1/search/text', '/api/v1/search/image'})


@contextmanager
def search_phase(name: str):
    """Tên phase hằng; không nhận query, SQL, exception hoặc thông tin đầu vào."""
    if name not in SEARCH_PHASES:
        raise ValueError('Unknown search timing phase.')
    trace = current_trace.get()
    if trace is None or getattr(trace.scope.get('route'), 'path', None) not in SEARCH_ROUTES:
        yield
        return
    started = perf_counter()
    completed = False
    try:
        yield
        completed = True
    finally:
        elapsed = max(0.0, (perf_counter() - started) * 1000)
        trace.search_phases_ms[name] = round(trace.search_phases_ms.get(name, 0.0) + elapsed, 3)
        if not completed and name not in trace.search_failed_phases:
            trace.search_failed_phases.append(name)
