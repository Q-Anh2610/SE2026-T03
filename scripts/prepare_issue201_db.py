"""A5: pinned snapshot → existing offline ingestion CLI → persistent isolated DB/API handoff.

TEST_DATABASE_URL must point to a dedicated local test_* PostgreSQL database.
No business DB, Qdrant, models or network download. Secrets remain in work-root only.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import secrets
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'backend')]


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def snapshot_rows(engine):
    from sqlalchemy import select, text
    from app.models import Asset
    with engine.begin() as connection:
        connection.execute(text('SET TRANSACTION READ ONLY'))
        return {r['asset_id']: dict(r) for r in connection.execute(select(Asset.__table__).order_by(Asset.asset_id)).mappings()}


def verify_metadata(stored, rows):
    from app.ingestion.repository import METADATA_FIELDS
    expected = {r['asset_id']: r for r in rows}
    missing, extra = sorted(set(expected) - set(stored)), sorted(set(stored) - set(expected))
    mismatches = [{'asset_id': aid, 'field': field} for aid in set(expected) & set(stored)
        for field in ('asset_id', 'source', 'source_id', *METADATA_FIELDS) if stored[aid][field] != expected[aid][field]]
    protected = [aid for aid, r in stored.items() if any(r[k] is not None for k in ('model_path', 'checksum', 'model_version', 'index_version'))
                 or r['ingestion_status'] != 'downloaded']
    require(not missing and not extra and not mismatches and not protected, 'manifest_db_mismatch')
    require(len({(r['source'], r['source_id']) for r in stored.values()}) == len(rows), 'duplicate_source_pairs')
    return {'count': len(stored), 'missing_ids': missing, 'extra_ids': extra, 'metadata_mismatches': mismatches,
        'protected_field_or_status_mismatches': protected, 'unique_asset_ids': len(stored), 'unique_source_pairs': len(rows)}


def run_ingestion(work, scoped_url, number, previous):
    report = work / f'ingest-{number}.json'
    env = dict(os.environ, DATABASE_URL=scoped_url.render_as_string(hide_password=False))
    command = [sys.executable, '-m', 'app.ingestion.cli', '--manifest', str(work / 'package/assets.json'),
        '--output-dir', str(work / 'package/previews'), '--previous-report', str(previous),
        '--report', str(report), '--persist-db', '--offline']
    result = subprocess.run(command, cwd=ROOT / 'backend', env=env, capture_output=True)
    (work / f'ingest-{number}.log').write_bytes(result.stdout + result.stderr)
    require(result.returncode == 0, f'ingestion_{number}_failed_private_log_available')
    data = json.loads(report.read_bytes())
    require(data['summary']['input_count'] == 1000 and data['summary']['failed'] == 0
        and data['summary']['skipped'] == 1000 and all(r.get('database_status') == 'saved'
        and r.get('attempts') == 0 for r in data['results']), f'ingestion_{number}_not_complete')
    return report, {'exit_code': result.returncode, 'preview_summary': data['summary'],
        'database_saved': sum(r.get('database_status') == 'saved' for r in data['results']), 'network_attempts': 0}


def verify_http(engine, rows, port):
    import httpx
    import uvicorn
    from app.core.config import Settings
    from app.main import create_app
    app = create_app(Settings(_env_file=None, env='test', mock_api_enabled=False))
    app.state.db_engine = engine
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    expected = {r['asset_id']: r for r in rows}
    ordered = sorted(expected)
    def metadata(row):
        keys = ('asset_id', 'name', 'description', 'category', 'tags', 'formats', 'face_count', 'source', 'source_url', 'author', 'license')
        return {**{k: row[k] for k in keys}, 'thumbnail_url': row['thumbnail_path']}
    def matches(row, filters):
        return all(row[k] == filters[k] for k in ('category', 'license') if k in filters) and (
            'format' not in filters or filters['format'] in row['formats']) and (
            'face_count_min' not in filters or row['face_count'] is not None and row['face_count'] >= filters['face_count_min']) and (
            'face_count_max' not in filters or row['face_count'] is not None and row['face_count'] <= filters['face_count_max'])
    try:
        deadline = time.monotonic() + 30
        while not server.started:
            require(thread.is_alive() and time.monotonic() < deadline, 'http_startup_failed')
            time.sleep(0.1)
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=30, trust_env=False) as client:
            def get(path, params=None, status=200):
                response = client.get(path, params=params)
                require(response.status_code == status, 'unexpected_http_status')
                return response.json()
            seen = []
            for page in range(1, 21):
                body = get('/api/v1/assets', {'page': page, 'limit': 50})
                require(body['mock'] is False and body['pagination'] == dict(page=page, limit=50, total=1000, pages=20, has_next=page < 20), 'list_pagination_mismatch')
                require(body['items'] == [metadata(expected[aid]) for aid in ordered[(page-1)*50:page*50]], 'list_metadata_mismatch')
                seen.extend(r['asset_id'] for r in body['items'])
            require(seen == ordered, 'api_ids_mismatch')
            for aid in ordered:
                require(get('/api/v1/assets/' + aid) == {'asset': metadata(expected[aid]), 'mock': False}, 'detail_metadata_mismatch:' + aid)
            cases = [{'category': 'furniture-home'}, {'category': 'no-such-category-a5'}, {'license': 'by-nc'},
                {'format': 'glb'}, {'face_count_min': 1000, 'face_count_max': 100000},
                {'category': 'furniture-home', 'license': 'by', 'format': 'glb', 'face_count_min': 0}]
            filters_report = []
            for filters in cases:
                ids = [aid for aid in ordered if matches(expected[aid], filters)]
                body = get('/api/v1/assets', {**filters, 'limit': 50})
                require(body['pagination']['total'] == len(ids) and body['items'] == [metadata(expected[aid]) for aid in ids[:50]], 'filter_mismatch')
                filters_report.append({'filters': filters, 'expected': len(ids), 'actual': body['pagination']['total']})
            beyond = get('/api/v1/assets', {'page': 10**20, 'limit': 50})
            require(beyond['items'] == [] and beyond['pagination']['total'] == 1000, 'out_of_range_mismatch')
            get('/api/v1/assets', {'page': 0}, 400)
            get('/api/v1/assets/issue201-not-an-asset', status=404)
        return {'transport': 'uvicorn_loopback_http', 'list_pages_verified': 20, 'detail_records_verified': 1000,
            'filter_cases': filters_report, 'out_of_range': True, 'validation_400': True, 'missing_detail_404': True}
    finally:
        server.should_exit = True
        thread.join(30)
        require(not thread.is_alive(), 'http_shutdown_timeout')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', required=True, type=Path)
    parser.add_argument('--work-root', required=True, type=Path)
    parser.add_argument('--api-port', type=int, default=18705)
    args = parser.parse_args()
    from alembic import command
    from alembic.config import Config
    from psycopg import sql
    from sqlalchemy import create_engine, make_url, text
    from sqlalchemy.exc import DBAPIError
    from sqlalchemy.schema import CreateSchema
    from app.services.snapshot_package import PINS, prepare_snapshot_package
    work = args.work_root.resolve()
    require(work.is_relative_to(ROOT / 'data/processed') and not work.exists(), 'work_root_must_be_new_ignored_data_processed_directory')
    url = make_url(os.environ['TEST_DATABASE_URL'])
    require(url.drivername == 'postgresql+psycopg' and (url.database or '').startswith('test_')
        and url.host in {'127.0.0.1', 'localhost', '::1'} and not url.query, 'isolated_local_test_database_required')
    work.mkdir(parents=True)
    rows, receipt = prepare_snapshot_package(args.zip, work / 'package')
    source_hashes = {p: sha256((ROOT / p).read_bytes()).hexdigest()
        for p in ('data/manifests/objaverse_200.json', 'data/manifests/home-interior-354-v1/assets_354.json',
                  'evaluation/configs/issue114-w6-retrieval.frozen.json')}
    suffix = uuid4().hex
    schema, reader_role = 'issue201_' + suffix, 'issue201_ro_' + suffix
    scoped = url.update_query_dict({'options': '-csearch_path=' + schema})
    report = {'issue': 201, 'snapshot': PINS.snapshot, 'prepared_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_commit': subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip(),
        'python': platform.python_version(), 'platform': platform.platform(), 'status': 'preparing', 'input': receipt,
        'database': url.database, 'schema': schema, 'baseline_file_hashes': source_hashes,
        'schema_lifecycle': 'persistent_for_handoff', 'index_reconciliation': 'pending_Chi_C5_issue218',
        'serving_default_changed': False, 'qdrant_accessed': False}
    save(work / 'handoff.json', report)
    admin = create_engine(url, hide_parameters=True, connect_args={'connect_timeout': 5})
    engine = create_engine(scoped, hide_parameters=True, connect_args={'connect_timeout': 5})
    try:
        with admin.begin() as connection:
            connection.execute(CreateSchema(schema))
        with engine.begin() as connection:
            config = Config(str(ROOT / 'backend/alembic.ini'))
            config.attributes['connection'] = connection
            command.upgrade(config, 'head')
            command.check(config)
            migration_revision = connection.scalar(text('SELECT version_num FROM alembic_version'))
        first_path, report['first_ingestion'] = run_ingestion(work, scoped, 1, work / 'package/offline-cache.json')
        first = snapshot_rows(engine)
        report['manifest_db'] = verify_metadata(first, rows)
        _, report['second_ingestion'] = run_ingestion(work, scoped, 2, first_path)
        second = snapshot_rows(engine)
        verify_metadata(second, rows)
        require({k: {f:v for f,v in row.items() if f != 'updated_at'} for k,row in first.items()}
            == {k: {f:v for f,v in row.items() if f != 'updated_at'} for k,row in second.items()}, 'rerun_changed_protected_or_metadata_fields')
        report['rerun_identical_except_updated_at'] = True
        report['api'] = verify_http(engine, rows, args.api_port)
        password = secrets.token_urlsafe(32)
        with admin.begin() as connection:
            raw = connection.connection.driver_connection
            raw.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(reader_role), sql.Literal(password)))
            raw.execute(sql.SQL('GRANT USAGE ON SCHEMA {} TO {}').format(sql.Identifier(schema), sql.Identifier(reader_role)))
            raw.execute(sql.SQL('GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}').format(sql.Identifier(schema), sql.Identifier(reader_role)))
            raw.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = 'on'").format(sql.Identifier(reader_role)))
        reader_url = scoped.set(username=reader_role, password=password)
        reader = create_engine(reader_url, hide_parameters=True)
        try:
            with reader.connect() as connection:
                require(connection.scalar(text('SELECT count(*) FROM assets')) == 1000, 'readonly_reader_count_mismatch')
                try:
                    connection.execute(text("UPDATE assets SET name='must-not-write'"))
                except DBAPIError as error:
                    require(getattr(error.orig, 'sqlstate', None) in {'25006', '42501'}, 'unexpected_readonly_error')
                    connection.rollback()
                else:
                    raise ValueError('reader_can_write')
                require(connection.scalar(text('SELECT count(*) FROM assets')) == 1000, 'reader_recovery_failed')
        finally:
            reader.dispose()
        (work / 'writer.env').write_text('DATABASE_URL=' + scoped.render_as_string(hide_password=False) + '\n')
        (work / 'reader.env').write_text('DATABASE_URL=' + reader_url.render_as_string(hide_password=False) + '\n')
        save(work / 'db-assets.json', [{k:v for k,v in r.items() if k not in {'created_at','updated_at'}} for r in second.values()])
        report.update(status='db_api_verified_index_pending', migration_revision=migration_revision,
            readonly_reader_verified=True, reader_private_file='reader.env', writer_private_file='writer.env',
            metadata_transform={'ingestion_status': 'source PENDING -> downloaded after verified cached preview; not searchable',
                'other_source_metadata': 'unchanged', 'model_path_checksum_model_version_index_version': 'all null'},
            errors=[], source_files_unchanged=all(sha256((ROOT/p).read_bytes()).hexdigest()==h for p,h in source_hashes.items()))
        require(report['source_files_unchanged'], 'baseline_files_changed')
        save(work / 'handoff.json', report)
    except Exception as exc:
        report.update(status='failed', error_type=type(exc).__name__)
        save(work / 'handoff.json', report)
        raise
    finally:
        engine.dispose()
        admin.dispose()
    print(json.dumps({'status': report['status'], 'snapshot': report['snapshot'], 'count': report['manifest_db']['count'],
        'schema': schema, 'report': str(work / 'handoff.json'), 'index_reconciliation': report['index_reconciliation']}, indent=2))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('A5 preparation failed (' + type(exc).__name__ + '); no success claimed. Inspect local handoff/log files.', file=sys.stderr)
        raise SystemExit(1)
