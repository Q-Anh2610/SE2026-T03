"""Đo service call và tổng hợp latency; không triển khai retrieval/quality metric."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence
from typing import Any


def nearest_rank(values: Sequence[float], quantile: float) -> float | None:
    if not 0 < quantile <= 1:
        raise ValueError("quantile phải thuộc (0, 1].")
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Latency phải hữu hạn và không âm.")
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(quantile * len(ordered)) - 1]


def measure_call(call: Callable[[], Any], validate: Callable[[Any], dict], *,
                 query_id: str, phase: str, repetition: int) -> dict:
    """Timer kết thúc trước kiểm chứng/serialize; vẫn lưu duration của ca lỗi."""
    started = time.perf_counter_ns()
    elapsed = None
    try:
        response = call()
        elapsed = (time.perf_counter_ns() - started) / 1_000_000
        checked = validate(response)
        return dict(query_id=query_id, phase=phase, repetition=repetition,
                    status="ok", latency_ms=elapsed, **checked)
    except Exception as error:
        # Không đưa exception message (có thể chứa path/query/config) vào report.
        return dict(query_id=query_id, phase=phase, repetition=repetition,
                    status="error", latency_ms=elapsed if elapsed is not None else
                    (time.perf_counter_ns() - started) / 1_000_000,
                    error_type=type(error).__name__)


def summarize(samples: Sequence[dict], *, phase: str, wall_seconds: float) -> dict:
    """Không gộp cold/warmup; throughput dùng toàn wall window, kể cả ca lỗi."""
    if not math.isfinite(wall_seconds) or wall_seconds <= 0:
        raise ValueError("wall_seconds phải hữu hạn và dương.")
    selected = [sample for sample in samples if sample["phase"] == phase]
    successful = [sample for sample in selected if sample["status"] == "ok"]
    values = [sample["latency_ms"] for sample in successful]
    return {
        "attempts": len(selected), "successes": len(successful),
        "errors": len(selected) - len(successful),
        "latency_ms": {"method": "nearest_rank", "successful_samples_only": True,
                       "p50": nearest_rank(values, 0.50), "p95": nearest_rank(values, 0.95),
                       "min": min(values) if values else None,
                       "max": max(values) if values else None},
        "wall_seconds": wall_seconds,
        "successful_requests_per_second": len(successful) / wall_seconds,
        "attempted_requests_per_second": len(selected) / wall_seconds,
        "throughput_scope": "sequential wall window including validation and errors; not capacity",
    }
