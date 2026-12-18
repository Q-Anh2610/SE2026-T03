"""A4 smoke HTTP/DB với CLIP thật; không chạy lại benchmark C4 hoặc tune ngưỡng."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import shutil
import sys
from threading import Thread
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'backend')]


def hashes(root):
    return {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob('*')) if p.is_file() and p.name != '.lock'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pins-root', required=True, type=Path)
    parser.add_argument('--work-root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--port', type=int, default=18685)
    args = parser.parse_args()
    if args.work_root.exists():
        parser.error('Use a new work-root; existing storage is never overwritten.')
    pins = args.pins_root.resolve()
    if args.work_root.resolve().is_relative_to(pins) or args.output.resolve().is_relative_to(pins):
        parser.error('Runtime/output must stay outside the reference pins tree.')
    if args.output.exists():
        parser.error('Use a new output file; previous evidence is never overwritten.')
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
    import httpx
    import torch
    import uvicorn
    from sqlalchemy import func, select, text
    from sqlalchemy.orm import Session
    from app.core.clip_threshold_policy import POLICY
    from app.core.config import Settings
    from app.main import create_app
    from app.models import Asset, SearchEvent
    from app.schemas.clip_threshold import CLIPTextSearchResponse
    from app.search.frozen_retrieval_config import load_frozen_config
    from app.services.rrf_text_search_runtime import FROZEN_SHA256
    from scripts.asset_api_test_support import isolated_asset_database

    torch.set_num_threads(2)
    frozen = load_frozen_config(pins / 'evaluation/configs/issue114-w6-retrieval.frozen.json',
        expected_sha256=FROZEN_SHA256, repo_root=pins, verify_local_inputs=True)
    before = hashes(pins)
    storage = args.work_root.resolve() / 'clip-qdrant'
    shutil.copytree(frozen.clip_index_root / 'qdrant', storage)
    rows = json.loads((frozen.clip_input_root / 'source.json').read_bytes())
    observations = []
    with isolated_asset_database(os.environ['TEST_DATABASE_URL']) as db:
        db.migrate()
        with Session(db.engine) as session:
            session.add_all([Asset(**row) for row in rows])
            session.commit()
        settings = Settings(_env_file=None, env='test', mock_api_enabled=False, text_search_source='service',
            text_threshold_enabled=True, text_index_manifest=frozen.clip_index_root / 'index-manifest.json',
            text_index_root=frozen.clip_input_root, text_qdrant_local_path=storage)
        app = create_app(settings)
        app.state.db_engine = db.engine
        server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=args.port, log_level='error'))
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 300
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError('HTTP server startup failed.')
                time.sleep(0.2)
            assert app.state.text_search_service is not None, 'CLIP source bootstrap unavailable.'
            def call(client, body, expected=200):
                started = time.perf_counter()
                response = client.post('/api/v1/search/text', json=body)
                assert response.status_code == expected, (response.status_code, response.text[:300])
                result = response.json()
                if expected == 200:
                    CLIPTextSearchResponse.model_validate(result)
                    decision = result['threshold_decision']
                    with Session(db.engine) as reader:
                        event = reader.get(SearchEvent, result['search_event_id'])
                        assert event.retrieval_provenance['threshold_decision'] == decision
                        assert event.result_asset_ids == [r['asset']['asset_id'] for r in result['results']]
                    observations.append({'request': body, 'duration_ms': (time.perf_counter() - started) * 1000,
                        'decision': decision, 'pagination': result['pagination'], 'search_event_id': result['search_event_id']})
                return result
            with httpx.Client(base_url=f'http://127.0.0.1:{args.port}', timeout=120, trust_env=False) as client:
                accepted = call(client, {'query': 'wooden chair', 'query_language': 'en', 'limit': 1})
                rejected = call(client, {'query': 'quantum particle collision detector', 'query_language': 'en'})
                assert accepted['threshold_decision']['state'] == 'accepted'
                assert rejected['threshold_decision']['state'] == 'rejected_by_threshold'
                page = call(client, {'query': 'wooden chair', 'query_language': 'en', 'page': 2, 'limit': 1})
                assert page['threshold_decision']['state'] == 'accepted'
                call(client, {'query': 'wooden chair'})
                call(client, {'query': 'ghế gỗ', 'query_language': 'vi'})
                call(client, {'query': 'wooden chair', 'query_language': 'en', 'filters': {'license': 'by'}})
                empty = call(client, {'query': 'wooden chair', 'query_language': 'en', 'filters': {'category': 'no-such-category-a4'}})
                assert empty['threshold_decision']['state'] == 'not_applied' and empty['results'] == []
                settings.text_threshold_enabled = False
                disabled = call(client, {'query': 'quantum particle collision detector', 'query_language': 'en'})
                assert disabled['threshold_decision']['reason'] == 'disabled' and disabled['pagination']['total'] == 200
                settings.text_threshold_enabled = True
                call(client, {'query': ' '}, 400)
                with db.engine.begin() as conn:
                    conn.execute(text("ALTER TABLE search_events ADD CONSTRAINT a4_reject CHECK(query_text <> 'reject-db-221')"))
                call(client, {'query': 'reject-db-221', 'query_language': 'en'}, 500)
                call(client, {'query': 'wooden chair', 'query_language': 'en'})
                app.state.text_search_service.close()
                call(client, {'query': 'wooden chair', 'query_language': 'en'}, 503)
                with Session(db.engine) as reader:
                    count = reader.scalar(select(func.count()).select_from(SearchEvent))
                    assert count == len(observations) == 9
                assert db.engine.pool.checkedout() == 0
            report = {'schema_version': 'issue221-http-smoke-v1', 'status': 'passed',
                'scope': 'handwritten smoke queries; real CLIP, private Qdrant copy, isolated PostgreSQL; not C4 evaluation or threshold tuning',
                'platform': platform.platform(), 'python': platform.python_version(), 'torch': torch.__version__,
                'torch_threads': torch.get_num_threads(), 'policy_version': POLICY['decision_version'],
                'observations': observations, 'accepted_example': accepted, 'rejected_example': rejected,
                'durable_event_count': count, 'pool_checked_out': db.engine.pool.checkedout(),
                'errors_checked': [400, 500, 503], 'rollback_recovery': True,
                'reference_hashes': before, 'reference_bytes_unchanged': before == hashes(pins),
                'limitations': ['Boundary and eligible empty state use fixtures, not altered live index.',
                    'Language is caller-declared, not automatically detected.', 'No quality/SLA conclusion.'],
                'database_cleanup': 'Only runner-created test schema dropped.'}
            assert report['reference_bytes_unchanged']
        finally:
            server.should_exit = True
            thread.join(30)
            if thread.is_alive():
                raise RuntimeError('Server shutdown timed out.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': report['status'], 'events': count,
        'states': [o['decision']['state'] for o in observations], 'reference_bytes_unchanged': report['reference_bytes_unchanged']}, indent=2))


if __name__ == '__main__':
    main()
