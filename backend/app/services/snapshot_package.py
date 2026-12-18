"""Verify pinned #199 snapshot and prepare an offline ingestion cache for A5."""
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

from app.ingestion.cache import reusable_preview
from app.ingestion.source_adapter import SourceAdapter


@dataclass(frozen=True)
class PackagePins:
    snapshot: str
    count: int
    zip_sha256: str
    assets_sha256: str
    ids_sha256: str


PINS = PackagePins('home-interior-1000-v1', 1000,
    '909ca80fadfb6082ec09515f26fc267ee0cbc263fc72d940e77ff32b075d02ad',
    '7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73',
    '8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_name(name):
    p = PurePosixPath(name)
    require(bool(name) and not p.is_absolute() and '..' not in p.parts and ':' not in name
        and '\\' not in name and '\x00' not in name and str(p) == name, 'unsafe_package_path')
    return name


def prepare_snapshot_package(archive_path, output, *, pins=PINS):
    """No network, scripts, DB or index. New output only; metadata stays byte-identical."""
    archive_path, output = Path(archive_path), Path(output).resolve()
    require(not output.exists(), 'output_already_exists')
    require(sha256(archive_path.read_bytes()).hexdigest() == pins.zip_sha256, 'zip_hash_mismatch')
    prefix = pins.snapshot + '/'
    with zipfile.ZipFile(archive_path) as archive:
        files = [i for i in archive.infolist() if not i.is_dir()]
        names = [i.filename for i in files]
        require(len(names) == len(set(names)), 'duplicate_zip_member')
        require(sum(i.file_size for i in files) <= 512 * 1024 * 1024, 'package_too_large')
        for item in files:
            safe_name(item.filename)
            require(item.filename.startswith(prefix) and not stat.S_ISLNK(item.external_attr >> 16), 'unexpected_zip_member')
        def read(name):
            return archive.read(prefix + safe_name(name))
        checksums = {}
        for line in read('CHECKSUMS.sha256').decode('utf-8-sig').splitlines():
            digest, name = line.split('  ', 1)
            safe_name(name)
            require(re.fullmatch('[0-9a-f]{64}', digest) and name not in checksums, 'invalid_checksum_entry')
            require(sha256(read(name)).hexdigest() == digest, 'member_hash_mismatch:' + name)
            checksums[name] = digest
        require({prefix + n for n in checksums} == set(names) - {prefix + 'CHECKSUMS.sha256'}, 'incomplete_package_checksums')
        raw = read('assets.json')
        require(sha256(raw).hexdigest() == pins.assets_sha256, 'assets_hash_mismatch')
        ids_raw = read('candidate-ids.txt')
        require(sha256(ids_raw).hexdigest() == pins.ids_sha256, 'ids_hash_mismatch')
        rows = json.loads(raw)
        valid, invalid = SourceAdapter('package/assets.json').normalize_and_validate(rows)
        require(not invalid and len(valid) == pins.count and valid == rows, 'invalid_or_changed_source_metadata')
        ids = [r['asset_id'] for r in rows]
        require(ids_raw.decode('utf-8').splitlines() == ids and len(set(ids)) == pins.count, 'candidate_ids_mismatch')
        require(all(r[k] is None for r in rows for k in ('model_path', 'checksum', 'model_version', 'index_version')), 'unexpected_protected_source_fields')
        manifest = json.loads(read('snapshot-manifest.json'))
        require(manifest['snapshot'] == pins.snapshot and manifest['record_count'] == pins.count
            and manifest['assets_sha256'] == pins.assets_sha256 and manifest['candidate_ids_sha256'] == pins.ids_sha256, 'snapshot_manifest_mismatch')
        mappings = list(csv.DictReader(io.StringIO(read('package-preview-map.csv').decode('utf-8-sig'))))
        mapping = {r['asset_id']: r for r in mappings}
        require(len(mapping) == len(mappings) == pins.count and set(mapping) == set(ids), 'preview_mapping_ids_mismatch')
        preview_paths = set()
        for aid, row in mapping.items():
            name = safe_name(row['preview_path'])
            require(name.startswith('previews/') and name not in preview_paths and checksums.get(name) == row['sha256'], 'invalid_preview_mapping:' + aid)
            preview_paths.add(name)
        selected = {'assets.json', 'candidate-ids.txt', 'snapshot-manifest.json', 'package-preview-map.csv',
                    'attribution.csv', 'SOURCE_NOTICE.md', *preview_paths}
        for name in sorted(selected):
            path = output / safe_name(name)
            require(path.resolve().is_relative_to(output), 'unsafe_output_path')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(read(name))
    cache_rows = []
    for row in rows:
        aid = row['asset_id']
        m = mapping[aid]
        cached = {'asset_id': aid, 'source': row['source'], 'source_id': row['source_id'],
            'status': 'skipped', 'preview_source_url': row['thumbnail_path'],
            'preview_local_path': str(output / m['preview_path']), 'checksum': m['sha256'], 'checksum_resource': 'preview'}
        checked = reusable_preview(cached, row['thumbnail_path'], output / 'previews')
        require(checked is not None and all(checked[k] == int(m[k]) for k in ('bytes', 'width', 'height')), 'preview_decode_or_mapping_mismatch:' + aid)
        cache_rows.append({**cached, **checked})
    receipt = {'snapshot': pins.snapshot, 'count': pins.count, 'zip_sha256': pins.zip_sha256,
        'assets_sha256': pins.assets_sha256, 'candidate_ids_sha256': pins.ids_sha256,
        'package_checksum_files': len(checksums), 'previews_verified': len(cache_rows), 'network_requests': 0}
    (output / 'offline-cache.json').write_text(json.dumps({'results': cache_rows}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    return rows, receipt
