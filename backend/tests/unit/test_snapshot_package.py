"""Small synthetic ZIP/cache fixtures; not evidence for real snapshot ingestion."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

from PIL import Image
import pytest

from app.ingestion import pipeline
from app.ingestion.source_adapter import SourceAdapter
from app.services.snapshot_package import PackagePins, prepare_snapshot_package, safe_name


def fixture_package(tmp_path, change=None):
    rows = [{'asset_id': f'fixture-{i}', 'source': 'fixture', 'source_id': str(i),
        'source_url': f'https://example.org/{i}', 'name': f'Fixture chair {i}', 'license': 'by',
        'thumbnail_path': f'https://example.org/{i}.png', 'formats': ['glb'], 'face_count': 10} for i in (1, 2)]
    rows, _ = SourceAdapter('fixture').normalize_and_validate(rows)
    if change == 'metadata': rows[0]['face_count'] = -1
    if change == 'duplicate': rows[1]['asset_id'] = rows[0]['asset_id']
    if change == 'protected': rows[0]['index_version'] = 'pretend-indexed'
    members, mappings = {}, []
    for i, row in enumerate(rows):
        buffer = io.BytesIO()
        Image.new('RGB', (12, 10), color=(i*100, 40, 80)).save(buffer, format='PNG')
        content = b'not an image' if change == 'decode' and i == 0 else buffer.getvalue()
        digest = sha256(content).hexdigest()
        name = 'previews/' + digest + '.png'
        members[name] = content
        mappings.append({'asset_id': row['asset_id'], 'preview_path': name, 'sha256': digest,
            'bytes': len(content), 'width': 12, 'height': 10})
    if change == 'mapping': mappings.pop()
    if change == 'path': mappings[0]['preview_path'] = '../outside.png'
    dump = lambda value: (json.dumps(value, indent=2) + '\n').encode()
    assets = dump(rows)
    ids = ('\n'.join(r['asset_id'] for r in rows) + '\n').encode()
    if change == 'ids': ids = b'wrong\nids\n'
    members.update({'assets.json': assets, 'candidate-ids.txt': ids,
        'snapshot-manifest.json': dump({'snapshot': 'fixture-snapshot', 'record_count': 2,
            'assets_sha256': sha256(assets).hexdigest(), 'candidate_ids_sha256': sha256(ids).hexdigest()}),
        'attribution.csv': b'fixture attribution\n', 'SOURCE_NOTICE.md': b'Synthetic fixture, no downloaded asset.\n'})
    csv_data = io.StringIO()
    writer = csv.DictWriter(csv_data, fieldnames=['asset_id', 'preview_path', 'sha256', 'bytes', 'width', 'height'])
    writer.writeheader()
    writer.writerows(mappings)
    members['package-preview-map.csv'] = csv_data.getvalue().encode()
    members['CHECKSUMS.sha256'] = ''.join(sha256(v).hexdigest() + '  ' + n + '\n' for n,v in members.items()).encode()
    if change == 'checksum': members['assets.json'] += b' '
    archive = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(archive, 'w') as z:
        for name, content in members.items():
            z.writestr('fixture-snapshot/' + name, content)
    pins = PackagePins('fixture-snapshot', 2, sha256(archive.read_bytes()).hexdigest(), sha256(assets).hexdigest(), sha256(ids).hexdigest())
    return archive, pins


def test_verified_package_produces_only_offline_cache_and_preserves_source(tmp_path, monkeypatch):
    archive, pins = fixture_package(tmp_path)
    before = archive.read_bytes()
    output = tmp_path / 'unpacked'
    rows, receipt = prepare_snapshot_package(archive, output, pins=pins)
    assert receipt['previews_verified'] == 2 and receipt['network_requests'] == 0
    assert sha256((output / 'assets.json').read_bytes()).hexdigest() == pins.assets_sha256
    def no_network(*args, **kwargs):
        pytest.fail('Offline ingestion must never invoke downloader.')
    monkeypatch.setattr(pipeline, 'download_preview_with_retry', no_network)
    saved = []
    report = pipeline.run_batch(output / 'assets.json', output / 'previews', tmp_path / 'report.json',
        previous_report_path=output / 'offline-cache.json', offline_only=True,
        persist_asset=lambda row, preview: saved.append(row))
    assert saved == rows and report['summary'] == {'input_count': 2, 'succeeded': 0, 'failed': 0, 'skipped': 2}
    assert archive.read_bytes() == before
    assert not (output / 'build_snapshot.py').exists()


@pytest.mark.parametrize('change', ['metadata', 'duplicate', 'protected', 'decode', 'mapping', 'path', 'ids', 'checksum'])
def test_invalid_artifacts_are_rejected_before_any_database_use(tmp_path, change):
    archive, pins = fixture_package(tmp_path, change)
    with pytest.raises(ValueError):
        prepare_snapshot_package(archive, tmp_path / 'unpacked', pins=pins)


def test_no_overwrite_and_wrong_zip_hash(tmp_path):
    archive, pins = fixture_package(tmp_path)
    output = tmp_path / 'existing'
    output.mkdir()
    marker = output / 'keep.txt'
    marker.write_text('keep')
    with pytest.raises(ValueError, match='output_already_exists'):
        prepare_snapshot_package(archive, output, pins=pins)
    assert marker.read_text() == 'keep'
    with pytest.raises(ValueError, match='zip_hash_mismatch'):
        prepare_snapshot_package(archive, tmp_path / 'new')
    assert not (tmp_path / 'new').exists()


@pytest.mark.parametrize('name', ['../escape', '/absolute', 'a/../escape', 'C:/escape', 'a\\b', 'a//b'])
def test_paths_cannot_escape_output(name):
    with pytest.raises(ValueError):
        safe_name(name)


@pytest.mark.parametrize('cache_mode', ['missing', 'corrupt'])
def test_offline_cache_failure_does_not_download_or_persist(tmp_path, monkeypatch, cache_mode):
    archive, pins = fixture_package(tmp_path)
    output = tmp_path / 'unpacked'
    prepare_snapshot_package(archive, output, pins=pins)
    previous = output / 'offline-cache.json' if cache_mode == 'corrupt' else None
    if cache_mode == 'corrupt':
        for image in (output / 'previews').iterdir():
            image.write_bytes(b'corrupt')
    def no_network(*args, **kwargs):
        pytest.fail('Downloader invoked in offline mode.')
    monkeypatch.setattr(pipeline, 'download_preview_with_retry', no_network)
    saved = []
    report = pipeline.run_batch(output / 'assets.json', output / 'previews', tmp_path / 'failure.json',
        previous_report_path=previous, offline_only=True, persist_asset=lambda *args: saved.append(args))
    assert report['summary']['failed'] == 2 and saved == []
    assert all(r['attempts'] == 0 for r in report['results'])


def test_cli_forwards_explicit_offline_mode(tmp_path, monkeypatch):
    from app.ingestion import cli
    received = {}
    def run(**options):
        received.update(options)
        return {'summary': {'input_count': 0, 'succeeded': 0, 'failed': 0, 'skipped': 0}}
    monkeypatch.setattr(cli, 'run_batch', run)
    assert cli.main(['--offline', '--report', str(tmp_path / 'report.json')]) == 0
    assert received['offline_only'] is True
