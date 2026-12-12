"""PostgreSQL stack: durable event once after count recovery; encoder/transport fixtures."""
from io import BytesIO
import json
import logging
import os
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
from PIL import Image
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException
from sqlalchemy import func,select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app
from app.models import Feedback,SearchEvent
from app.search.image_search import ImageSearchService
from app.search.qdrant_store import IndexConfig
from app.search.text_search import TextSearchService
from app.services.image_search_runtime import CLIPImageSearchAdapter
from app.services.text_search_runtime import CLIPTextSearchAdapter
from scripts.asset_api_test_support import isolated_asset_database

pytestmark=pytest.mark.integration


@pytest.mark.parametrize('kind',['text','image'])
def test_recovered_count_creates_exactly_one_event_and_records_retry(kind,caplog,monkeypatch):
    value=os.environ.get('TEST_DATABASE_URL')
    if not value:pytest.skip('Set TEST_DATABASE_URL to an isolated PostgreSQL test_* database.')
    logger=logging.getLogger('app.request')
    monkeypatch.setattr(logger,'handlers',[*[h for h in logger.handlers if h is not caplog.handler],caplog.handler])
    config=IndexConfig('fixture/clip','0'*40,2,'fixture-rgb-l2','fixture-snapshot','fixture-index')
    encoder=SimpleNamespace(model_id=config.model_id,revision=config.model_revision,dimension=2,
        preprocessing_version=config.preprocessing_version,encode_text=lambda _:[1.,0.],encode_images=lambda _,batch_size:[[1.,0.]])
    class Counter:
        calls=0
        def count(self,**_kwargs):
            self.calls+=1
            if self.calls==1:raise ResponseHandlingException(httpx.ReadTimeout('private-do-not-log'))
            return SimpleNamespace(count=0)
        def close(self):pass
    counter=Counter()
    store=SimpleNamespace(config=config,client=counter,collection_name='fixture',vector_name='fixture',validate_collection=lambda:None)
    service=(TextSearchService if kind=='text' else ImageSearchService)(encoder,store)
    adapter=(CLIPTextSearchAdapter if kind=='text' else CLIPImageSearchAdapter)(service,counter)
    image=BytesIO();Image.new('RGB',(2,2)).save(image,'PNG')
    with isolated_asset_database(value) as db:
        db.migrate()
        app=create_app(Settings(_env_file=None,env='test',mock_api_enabled=False,**{kind+'_search_source':'service'}),**{kind+'_search_service':adapter})
        app.state.db_engine=db.engine
        with TestClient(app) as client:
            response=client.post('/api/v1/search/text',json={'query':'chair'}) if kind=='text' else client.post('/api/v1/search/image',files={'image':('fixture.png',image.getvalue(),'image/png')})
            assert response.status_code==200 and response.json()['mock'] is False
            assert counter.calls==2 and db.engine.pool.checkedout()==0
            with db.engine.connect() as connection,connection.begin():
                connection.exec_driver_sql('SET TRANSACTION READ ONLY')
                assert connection.exec_driver_sql('SHOW transaction_read_only').scalar_one()=='on'
                with Session(bind=connection) as reader:
                    assert reader.scalar(select(func.count()).select_from(SearchEvent))==1
                    event=reader.get(SearchEvent,UUID(response.json()['search_event_id']))
                    assert event.query_type==kind and event.result_asset_ids==[] and event.index_version=='fixture-index'
                    assert reader.scalar(select(func.count()).select_from(Feedback))==0
            assert client.get('/healthz').status_code==200
    summaries=[json.loads(r.getMessage()) for r in caplog.records if r.name=='app.request' and json.loads(r.getMessage())['event']=='request.completed']
    search,health=summaries
    assert search['request_id']==response.headers['X-Request-ID']
    assert search['qdrant_count_retries']==1 and search['qdrant_count_retry_reason']=='read_timeout'
    assert search['retrieval_failed_phases']==[] and 'search_failure' not in search
    assert 'qdrant_count_retries' not in health and 'private-do-not-log' not in json.dumps(summaries)
