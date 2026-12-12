"""Request-only wall timings; independent of HTTP, model or database imports."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter


PHASES = frozenset({
    'adapter_lock_wait', 'adapter_locked', 'image_decode', 'collection_validate',
    'encoder_total', 'text_preprocess', 'text_forward', 'text_postprocess',
    'image_rgb_conversion', 'image_preprocess', 'image_forward', 'image_postprocess',
    'query_vector_validate', 'qdrant_count', 'qdrant_query', 'payload_validate',
    'rank_and_build',
})
SEARCH_ROUTES = frozenset({'/api/v1/search/text', '/api/v1/search/image'})


@dataclass
class RetrievalTimings:
    scope: dict
    milliseconds: dict[str, float] = field(default_factory=dict)
    calls: dict[str, int] = field(default_factory=dict)
    failed: list[str] = field(default_factory=list)
    count_read_retries: int = 0

    def log_fields(self):
        if not self.milliseconds:
            return {}
        fields = {
            'retrieval_phases_ms': {k: round(v, 3) for k, v in self.milliseconds.items()},
            'retrieval_phase_calls': dict(self.calls),
            'retrieval_failed_phases': list(self.failed),
        }
        if self.count_read_retries:
            fields['qdrant_count_retries'] = self.count_read_retries
            fields['qdrant_count_retry_reason'] = 'read_timeout'
        return fields


current_retrieval_timings: ContextVar[RetrievalTimings | None] = ContextVar(
    'retrieval_timings', default=None,
)


def record_count_read_retry():
    """Fixed diagnostic only; never retain exceptions or request inputs."""
    timings = current_retrieval_timings.get()
    if (timings is not None and timings.scope.get('method') == 'POST'
            and getattr(timings.scope.get('route'), 'path', None) in SEARCH_ROUTES):
        timings.count_read_retries += 1


@contextmanager
def retrieval_phase(name: str):
    """Fixed allowlist only; no exception text or request inputs are recorded."""
    if name not in PHASES:
        raise ValueError('Unknown retrieval timing phase.')
    timings = current_retrieval_timings.get()
    if (timings is None or timings.scope.get('method') != 'POST'
            or getattr(timings.scope.get('route'), 'path', None) not in SEARCH_ROUTES):
        yield
        return
    started = perf_counter()
    completed = False
    try:
        yield
        completed = True
    finally:
        timings.milliseconds[name] = timings.milliseconds.get(name, 0.0) + max(
            0.0, (perf_counter() - started) * 1000,
        )
        timings.calls[name] = timings.calls.get(name, 0) + 1
        if not completed and name not in timings.failed:
            timings.failed.append(name)


@contextmanager
def timed_adapter_lock(lock):
    """Measure the existing per-adapter RLock; preserve acquire/release errors."""
    with retrieval_phase('adapter_lock_wait'):
        lock.acquire()
    try:
        with retrieval_phase('adapter_locked'):
            yield
    finally:
        lock.release()
