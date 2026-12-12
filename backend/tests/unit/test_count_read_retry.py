"""Bounded recovery for the real #170 ReadTimeout; no model/network benchmark."""
from contextlib import contextmanager
from io import BytesIO
import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
from PIL import Image
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from app.schemas.text_search import TextSearchFilters
from app.search.image_search import ImageSearchService
from app.search.qdrant_store import IndexConfig
from app.search.retrieval_timing import RetrievalTimings, current_retrieval_timings, retrieval_phase
from app.search.text_search import TextSearchService
from app.search.vector_search import SearchUnavailableError, _count_points


@contextmanager
def trace(kind='image'):
    scope={'method':'POST','route':SimpleNamespace(path='/api/v1/search/'+kind)}
    value=RetrievalTimings(scope)
    token=current_retrieval_timings.set(value)
    try:yield value
    finally:current_retrieval_timings.reset(token)


def count_store(side_effect):
    return SimpleNamespace(collection_name='fixture',client=SimpleNamespace(count=Mock(side_effect=side_effect)))


def test_late_count_response_retried_once_with_identical_read_and_visible_diagnostic():
    failure=ResponseHandlingException(httpx.ReadTimeout('private-exception-contents'))
    store=count_store([failure,SimpleNamespace(count=17)])
    filters=object()
    with trace() as timings, retrieval_phase('qdrant_count'):
        assert _count_points(store,filters)==17
    assert store.client.count.call_count==2
    assert store.client.count.call_args_list[0]==store.client.count.call_args_list[1]
    assert store.client.count.call_args.kwargs['count_filter'] is filters
    assert store.client.count.call_args.kwargs['exact'] is True
    fields=timings.log_fields()
    assert fields['qdrant_count_retries']==1 and fields['qdrant_count_retry_reason']=='read_timeout'
    assert fields['retrieval_failed_phases']==[]
    assert 'private-exception-contents' not in json.dumps(fields)


def test_persistent_read_timeout_stops_after_two_attempts_and_keeps_failure():
    last=ResponseHandlingException(httpx.ReadTimeout('second'))
    store=count_store([ResponseHandlingException(httpx.ReadTimeout('first')),last,SimpleNamespace(count=17)])
    with trace() as timings:
        with pytest.raises(ResponseHandlingException) as error, retrieval_phase('qdrant_count'):
            _count_points(store,None)
    assert error.value is last and store.client.count.call_count==2
    assert timings.log_fields()['qdrant_count_retries']==1
    assert timings.log_fields()['retrieval_failed_phases']==['qdrant_count']


@pytest.mark.parametrize('failure',[
    ResponseHandlingException(httpx.ConnectTimeout('private')),
    ResponseHandlingException(httpx.ConnectError('private')),
    ResponseHandlingException(json.JSONDecodeError('private','private',0)),
    UnexpectedResponse(500,'private',b'private',{}),
    ValueError('invalid payload'),RuntimeError('unexpected'),
])
def test_other_failures_are_not_retried(failure):
    store=count_store([failure,SimpleNamespace(count=17)])
    with pytest.raises(type(failure)) as error:
        _count_points(store,None)
    assert error.value is failure and store.client.count.call_count==1


def test_healthy_count_does_not_retry_or_add_retry_fields():
    store=count_store([SimpleNamespace(count=0)])
    with trace() as timings, retrieval_phase('qdrant_count'):
        assert _count_points(store,None)==0
    assert store.client.count.call_count==1
    assert 'qdrant_count_retries' not in timings.log_fields()


@pytest.mark.parametrize('kind',['text','image'])
@pytest.mark.parametrize('persistent',[False,True])
def test_shared_retrieval_encodes_once_and_only_continues_after_a_successful_count(kind,persistent):
    config=IndexConfig('fixture/clip','0'*40,2,'fixture-rgb-l2','fixture-snapshot','fixture-index')
    encoder=SimpleNamespace(model_id=config.model_id,revision=config.model_revision,dimension=2,
        preprocessing_version=config.preprocessing_version,encode_text=Mock(return_value=[1.,0.]),
        encode_images=Mock(return_value=[[1.,0.]]))
    failure=ResponseHandlingException(httpx.ReadTimeout('private'))
    store=count_store(failure if persistent else [failure,SimpleNamespace(count=0)])
    store.config=config;store.vector_name='fixture';store.validate_collection=Mock()
    store.client.query_points=Mock(side_effect=AssertionError('Empty/failed count must not query vectors'))
    service=(TextSearchService if kind=='text' else ImageSearchService)(encoder,store)
    image=BytesIO();Image.new('RGB',(2,2)).save(image,'PNG')
    invoke=lambda:service.search_text('chair',TextSearchFilters()) if kind=='text' else service.search_image(image.getvalue(),TextSearchFilters())
    with trace(kind) as timings:
        if persistent:
            with pytest.raises(SearchUnavailableError) as error:invoke()
            assert error.value.reason=='qdrant_unavailable'
        else:
            result=invoke();assert result.hits==[] and result.versions.index_version=='fixture-index'
    assert store.client.count.call_count==2
    assert (encoder.encode_text if kind=='text' else encoder.encode_images).call_count==1
    assert timings.log_fields()['qdrant_count_retries']==1


def test_retry_marker_does_not_leak_to_next_request():
    store=count_store([ResponseHandlingException(httpx.ReadTimeout('private')),SimpleNamespace(count=0),SimpleNamespace(count=0)])
    with trace() as first,retrieval_phase('qdrant_count'):_count_points(store,None)
    with trace() as second,retrieval_phase('qdrant_count'):_count_points(store,None)
    assert first.log_fields()['qdrant_count_retries']==1
    assert 'qdrant_count_retries' not in second.log_fields()


def test_real_http_client_timeout_wrapper_recovers_on_second_read():
    """Loopback server delays one response; no external Qdrant or model needed."""
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    from threading import Lock,Thread
    from time import sleep
    from qdrant_client import QdrantClient
    calls=[];lock=Lock()
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            assert self.path=='/collections/fixture/points/count'
            body=self.rfile.read(int(self.headers['Content-Length']))
            with lock:
                calls.append(json.loads(body));number=len(calls)
            if number==1:sleep(1.2)
            encoded=b'{"result":{"count":17},"status":"ok","time":0.0}'
            try:
                self.send_response(200);self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(encoded)));self.end_headers();self.wfile.write(encoded)
            except (BrokenPipeError,ConnectionResetError):pass
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    client=QdrantClient(url='http://127.0.0.1:'+str(server.server_port),timeout=1,check_compatibility=False)
    try:
        store=SimpleNamespace(client=client,collection_name='fixture')
        with trace() as timings,retrieval_phase('qdrant_count'):
            assert _count_points(store,None)==17
        assert len(calls)==2 and calls[0]==calls[1]
        assert timings.log_fields()['qdrant_count_retries']==1
    finally:
        client.close();server.shutdown();server.server_close();thread.join(timeout=2)
