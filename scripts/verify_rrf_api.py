"""A3 smoke HTTP/DB thật, chỉ DB test_* và bản sao index; không benchmark tuning.

Chạy bằng Python backend, từ repo root. TEST_DATABASE_URL không được in ra.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sys
from threading import Thread
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'backend')]


def tree_hash(root):
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and p.name != '.lock'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pins-root', type=Path, required=True)
    parser.add_argument('--clip-storage', type=Path, required=True)
    parser.add_argument('--e5-storage', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--samples', type=int, default=20)
    parser.add_argument('--port', type=int, default=18675)
    parser.add_argument('--environment-note', default='', help='Declare concurrent load or other measurement conditions.')
    args = parser.parse_args()
    if not 10 <= args.samples <= 100:
        parser.error('samples must be 10–100; this is smoke latency, not an SLA benchmark.')
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
    import httpx
    import numpy as np
    import torch
    import uvicorn
    from sqlalchemy import func, select, text
    from sqlalchemy.orm import Session
    from app.core.config import Settings
    from app.main import create_app
    from app.models import Asset, SearchEvent
    from app.schemas.rrf_search import RRFTextSearchResponse
    from app.services.rrf_text_search_runtime import FROZEN_SHA256
    from app.search.frozen_retrieval_config import load_frozen_config
    from scripts.asset_api_test_support import isolated_asset_database

    torch.set_num_threads(2)
    pins = args.pins_root.resolve()
    frozen_path = pins / 'evaluation/configs/issue114-w6-retrieval.frozen.json'
    frozen = load_frozen_config(frozen_path, expected_sha256=FROZEN_SHA256, repo_root=pins, verify_local_inputs=True)
    before = tree_hash(pins)
    samples = []
    requests = []
    rows = json.loads((frozen.clip_input_root / 'source.json').read_bytes())
    with isolated_asset_database(os.environ['TEST_DATABASE_URL']) as db:
        db.migrate()
        with Session(db.engine) as session:
            session.add_all([Asset(**row) for row in rows])
            session.commit()
        settings = Settings(_env_file=None, env='test', mock_api_enabled=False,
            text_search_source='service', text_search_mode='rrf',
            text_rrf_repo_root=pins, text_rrf_frozen_config=frozen_path,
            text_rrf_clip_storage=args.clip_storage, text_rrf_e5_storage=args.e5_storage,
            database_url=db.url.render_as_string(hide_password=False))
        app = create_app(settings)
        app.state.db_engine = db.engine
        server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=args.port, log_level='error'))
        thread = Thread(target=server.run, daemon=True)
        start = time.perf_counter()
        thread.start()
        try:
            deadline = time.monotonic() + 300
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError('HTTP startup did not complete.')
                time.sleep(0.2)
            startup_ms = (time.perf_counter() - start) * 1000
            assert app.state.text_search_service is not None, 'RRF bootstrap unavailable.'
            endpoint = f'http://127.0.0.1:{args.port}'
            def call(client, body, expected=200):
                started = time.perf_counter()
                response = client.post('/api/v1/search/text', json=body)
                elapsed = (time.perf_counter() - started) * 1000
                assert response.status_code == expected, (response.status_code, response.text[:300])
                if expected == 200:
                    RRFTextSearchResponse.model_validate(response.json())
                return response.json(), elapsed
            with httpx.Client(base_url=endpoint, timeout=120, trust_env=False) as client:
                assert client.get('/healthz').json() == {'status': 'ok'}
                example, first_ms = call(client, {'query': 'wooden chair', 'limit': 3})
                for number in range(args.samples):
                    query = ('wooden chair', 'modern sofa', 'dining table', 'floor lamp')[number % 4]
                    body, elapsed = call(client, {'query': query, 'limit': 12})
                    samples.append(elapsed)
                    requests.append({'query': query, 'duration_ms': elapsed,
                        'search_event_id': body['search_event_id'], 'total': body['pagination']['total']})
                page, _ = call(client, {'query': 'wooden chair', 'page': 2, 'limit': 3})
                assert page['pagination']['total'] == example['pagination']['total'] == 200
                assert not ({r['asset_id'] for r in page['results']} & {r['asset_id'] for r in example['results']})
                assert page['search_event_id'] != example['search_event_id']
                filtered, _ = call(client, {'query': 'wooden chair', 'filters': {'license': 'by'}, 'limit': 3})
                assert all(r['asset']['license'] == 'by' for r in filtered['results'])
                empty, _ = call(client, {'query': 'wooden chair', 'filters': {'category': 'no-such-category-a3'}})
                assert empty['results'] == [] and empty['pagination']['total'] == 0
                beyond, _ = call(client, {'query': 'wooden chair', 'page': 100, 'limit': 50})
                assert beyond['results'] == [] and beyond['pagination']['total'] == 200
                call(client, {'query': ' '}, 400)
                with Session(db.engine) as session:
                    before_failure = session.scalar(select(func.count()).select_from(SearchEvent))
                # Real DB rejection: API must rollback and then recover on a new request.
                with db.engine.begin() as conn:
                    conn.execute(text("ALTER TABLE search_events ADD CONSTRAINT a3_reject CHECK(query_text <> 'reject-a3')"))
                call(client, {'query': 'reject-a3'}, 500)
                recovered, _ = call(client, {'query': 'wooden chair', 'limit': 3})
                with Session(db.engine) as reader:
                    events = list(reader.scalars(select(SearchEvent)))
                    assert len(events) == before_failure + 1
                    event = reader.get(SearchEvent, example['search_event_id'])
                    assert event.retrieval_provenance['versions'] == example['versions']
                    assert event.result_asset_ids == [r['asset_id'] for r in example['results']]
                    assert all(e.retrieval_provenance['score_type'] == 'rrf' for e in events)
                assert db.engine.pool.checkedout() == 0
                # Explicit closed dependency gives 503, no event or fallback.
                app.state.text_search_service.close()
                call(client, {'query': 'wooden chair'}, 503)
                with Session(db.engine) as reader:
                    assert reader.scalar(select(func.count()).select_from(SearchEvent)) == len(events)
                pool_checked_out = db.engine.pool.checkedout()
            report = {'schema_version': 'issue215-http-smoke-v1', 'status': 'passed',
                'scope': 'real offline CLIP/E5, private local Qdrant copies, HTTP loopback, isolated PostgreSQL; not quality/SLA benchmark',
                'base_sha': __import__('subprocess').check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'platform': platform.platform(), 'processor': platform.processor(), 'python': platform.python_version(),
                'torch': torch.__version__, 'torch_threads': torch.get_num_threads(),
                'environment_note': args.environment_note,
                'frozen_config_sha256': FROZEN_SHA256, 'candidate_count': len(rows),
                'startup_including_models_warmup_ms': startup_ms, 'first_http_ms': first_ms,
                'samples': requests, 'sample_count': len(samples),
                'latency_ms': {'p50': float(np.percentile(samples, 50)), 'p95': float(np.percentile(samples, 95)),
                    'min': min(samples), 'max': max(samples)},
                'functional': {'pagination': True, 'filters': True, 'empty': True, 'out_of_range': True,
                    'validation_400': True, 'db_failure_500_rollback_recovery': True,
                    'closed_dependency_503_no_event': True, 'durable_events': len(events),
                    'pool_checked_out': pool_checked_out},
                'reference_bytes_unchanged': tree_hash(pins) == before,
                'reference_file_hashes': before, 'response_example': example,
                'database_cleanup': 'isolated test schema dropped after verification'}
            assert report['reference_bytes_unchanged']
        finally:
            server.should_exit = True
            thread.join(timeout=30)
            if thread.is_alive():
                raise RuntimeError('HTTP server shutdown timed out.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('status', 'sample_count', 'latency_ms', 'functional', 'reference_bytes_unchanged')}, indent=2))


if __name__ == '__main__':
    main()
