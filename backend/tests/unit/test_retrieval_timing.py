"""Diagnostics use fixture encoders + in-memory Qdrant, not a latency benchmark."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from io import BytesIO
import json
import logging
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image
import pytest
from qdrant_client import QdrantClient
import torch
from transformers.feature_extraction_utils import BatchFeature

from app.core.request_logging import RequestLoggingMiddleware
from app.embedding.clip_encoder import CLIPEncoder
from app.schemas.text_search import TextSearchFilters
from app.search.image_search import ImageSearchService
from app.search.qdrant_store import IndexConfig, QdrantStore
from app.search.retrieval_timing import (
    RetrievalTimings, current_retrieval_timings, retrieval_phase, timed_adapter_lock,
)
from app.search.text_search import TextSearchService
from app.services.text_search import SearchUnavailable
from app.services.text_search_runtime import CLIPTextSearchAdapter
from app.services.image_search_runtime import CLIPImageSearchAdapter


PRIVATE = 'private-query-or-model-path-never-log'


@contextmanager
def active(path='/api/v1/search/text', method='POST'):
    timings = RetrievalTimings({'route': SimpleNamespace(path=path), 'method': method})
    token = current_retrieval_timings.set(timings)
    try:
        yield timings
    finally:
        current_retrieval_timings.reset(token)


def test_nested_aggregation_counts_and_exception_propagation(monkeypatch):
    import app.search.retrieval_timing as module
    ticks = iter([0.0, 0.1, 0.3, 0.5, 1.0, 1.1])
    monkeypatch.setattr(module, 'perf_counter', lambda: next(ticks))
    with active() as timings:
        with retrieval_phase('encoder_total'):
            with retrieval_phase('text_forward'):
                pass
        with pytest.raises(RuntimeError, match=PRIVATE):
            with retrieval_phase('text_forward'):
                raise RuntimeError(PRIVATE)
    fields = timings.log_fields()
    assert fields['retrieval_phases_ms'] == {'text_forward': 300.0, 'encoder_total': 500.0}
    assert fields['retrieval_phase_calls'] == {'text_forward': 2, 'encoder_total': 1}
    assert fields['retrieval_failed_phases'] == ['text_forward']
    assert PRIVATE not in json.dumps(fields)
    assert current_retrieval_timings.get() is None


@pytest.mark.parametrize('path,method', [('/healthz', 'GET'), ('/api/v1/search/text', 'GET'), ('/api/v1/feedback', 'POST')])
def test_other_routes_and_no_context_do_not_call_clock(monkeypatch, path, method):
    import app.search.retrieval_timing as module
    clock = Mock(side_effect=AssertionError('clock must not run'))
    monkeypatch.setattr(module, 'perf_counter', clock)
    with retrieval_phase('text_forward'):
        pass
    with active(path, method) as timings:
        with retrieval_phase('text_forward'):
            pass
    assert timings.log_fields() == {}
    clock.assert_not_called()
    with pytest.raises(ValueError, match='Unknown retrieval timing phase'):
        with retrieval_phase(PRIVATE):
            pass


def test_lock_wait_is_separate_and_release_survives_service_error(monkeypatch):
    import app.search.retrieval_timing as module
    ticks = iter([0.0, 0.3, 1.0, 1.02])
    monkeypatch.setattr(module, 'perf_counter', lambda: next(ticks))
    lock = RLock()
    with active() as timings, pytest.raises(RuntimeError, match=PRIVATE):
        with timed_adapter_lock(lock):
            raise RuntimeError(PRIVATE)
    assert timings.log_fields()['retrieval_phases_ms'] == {'adapter_lock_wait': 300.0, 'adapter_locked': 20.0}
    assert timings.failed == ['adapter_locked']
    def acquire_on_other_thread():
        acquired = lock.acquire(timeout=1)
        if acquired:
            lock.release()
        return acquired
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(acquire_on_other_thread).result(timeout=2)


def test_cancelled_span_is_marked_and_exception_is_not_swallowed():
    class Cancelled(BaseException):
        pass
    with active() as timings, pytest.raises(Cancelled):
        with retrieval_phase('qdrant_query'):
            raise Cancelled()
    assert timings.failed == ['qdrant_query']


@pytest.fixture
def runtime():
    encoder = CLIPEncoder.__new__(CLIPEncoder)
    encoder.device = torch.device('cpu')
    encoder.dimension = 3
    encoder.model_id = 'openai/clip-vit-base-patch32'
    encoder.revision = 'fixture-revision'
    encoder.preprocessing_version = 'fixture-rgb-l2'
    encoder.processor = Mock(side_effect=lambda **kwargs: BatchFeature({'value': torch.ones((1, 3))}))
    def forward(**kwargs):
        assert torch.is_inference_mode_enabled()
        return torch.tensor([[3.0, 4.0, 0.0]])
    encoder.model = SimpleNamespace(
        config=SimpleNamespace(text_config=SimpleNamespace(max_position_embeddings=77)),
        get_text_features=Mock(side_effect=forward), get_image_features=Mock(side_effect=forward),
    )
    client = QdrantClient(':memory:')
    config = IndexConfig(encoder.model_id, encoder.revision, 3, encoder.preprocessing_version,
                         'fixture-snapshot', 'fixture-index')
    store = QdrantStore(client, collection_name='fixture-147', config=config)
    store.upsert([{'asset_id': 'chair-1', 'metadata': {'asset_id': 'chair-1'}, 'vector': [0.6, 0.8, 0.0]}])
    text = CLIPTextSearchAdapter(TextSearchService(encoder, store), client)
    image = CLIPImageSearchAdapter(ImageSearchService(encoder, store), client)
    try:
        yield SimpleNamespace(encoder=encoder, store=store, text=text, image=image)
    finally:
        text.close()
        image.close()


def run_search(runtime, kind):
    if kind == 'text':
        return runtime.text.search_text(PRIVATE, TextSearchFilters())
    image_bytes = BytesIO()
    with Image.new('RGB', (2, 2), (3, 4, 0)) as image:
        image.save(image_bytes, format='PNG')
    return runtime.image.search_image(image_bytes.getvalue(), TextSearchFilters())


@pytest.mark.parametrize('kind', ['text', 'image'])
def test_real_pipeline_boundaries_preserve_results_and_index(runtime, kind):
    before = runtime.store.client.scroll('fixture-147', with_vectors=True)[0]
    expected = run_search(runtime, kind)
    with active(f'/api/v1/search/{kind}') as timings:
        actual = run_search(runtime, kind)
    assert actual == expected
    assert runtime.store.client.scroll('fixture-147', with_vectors=True)[0] == before
    phases = timings.milliseconds
    assert {'adapter_lock_wait', 'adapter_locked', 'collection_validate', 'encoder_total',
            'query_vector_validate', 'qdrant_count', 'qdrant_query', 'payload_validate', 'rank_and_build',
            f'{kind}_preprocess', f'{kind}_forward', f'{kind}_postprocess'} <= phases.keys()
    if kind == 'image':
        assert {'image_decode', 'image_rgb_conversion'} <= phases.keys()
    assert timings.failed == []
    assert all(value >= 0 for value in phases.values())
    assert all(value == 1 for value in timings.calls.values())


@pytest.mark.parametrize('boundary,failed', [('encoder', 'text_forward'), ('query', 'qdrant_query'), ('collection', 'collection_validate')])
def test_pipeline_failure_keeps_error_mapping_and_stops_later_work(runtime, monkeypatch, boundary, failed):
    if boundary == 'encoder':
        runtime.encoder.model.get_text_features.side_effect = RuntimeError(PRIVATE)
    elif boundary == 'query':
        monkeypatch.setattr(runtime.store.client, 'query_points', Mock(side_effect=RuntimeError(PRIVATE)))
    else:
        monkeypatch.setattr(runtime.store, 'validate_collection', Mock(side_effect=RuntimeError(PRIVATE)))
    with active() as timings, pytest.raises(SearchUnavailable):
        run_search(runtime, 'text')
    assert failed in timings.failed
    assert 'rank_and_build' not in timings.calls
    assert PRIVATE not in json.dumps(timings.log_fields())
    with runtime.text.lock:
        pass


def test_http_worker_context_request_id_privacy_concurrency_and_reset(caplog):
    app = FastAPI()
    app.add_middleware(RequestLoggingMiddleware)
    @app.post('/api/v1/search/text')
    def search():
        with retrieval_phase('text_forward'):
            return {'ok': True}
    @app.get('/healthz')
    def health():
        with retrieval_phase('text_forward'):
            return {'status': 'ok'}
    logger = logging.getLogger('app.request')
    logger.addHandler(caplog.handler)
    try:
        with TestClient(app) as client, ThreadPoolExecutor(max_workers=4) as pool:
            responses = list(pool.map(lambda _: client.post('/api/v1/search/text', json={'query': PRIVATE}), range(12)))
            assert client.get('/healthz').status_code == 200
    finally:
        logger.removeHandler(caplog.handler)
    rows = [json.loads(r.getMessage()) for r in caplog.records if r.name == 'app.request']
    rows = [r for r in rows if r['event'] == 'request.completed']
    searches = [r for r in rows if 'retrieval_phases_ms' in r]
    assert len(searches) == 12
    assert {r['request_id'] for r in searches} == {r.headers['X-Request-ID'] for r in responses}
    assert all(r['retrieval_phase_calls'] == {'text_forward': 1} for r in searches)
    assert all(r['retrieval_failed_phases'] == [] for r in searches)
    health_row, = [r for r in rows if r['route'] == '/healthz']
    assert 'retrieval_phases_ms' not in health_row
    assert current_retrieval_timings.get() is None
    assert PRIVATE not in caplog.text
