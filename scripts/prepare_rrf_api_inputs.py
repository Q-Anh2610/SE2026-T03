"""Khôi phục pins A3 vào thư mục mới; không ghi đè reference hay chạy retrieval."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FROZEN = 'evaluation/configs/issue114-w6-retrieval.frozen.json'
FROZEN_SHA = '1e1962058528e22b5235d989a3613b5077c02d479b8ac19e8dbc28fee0bd08d5'
INPUT_ZIP_SHA = '289b3b9b0851a92a14ee2181257e794cf5b8fe757b3e4cdd9b4675c6e015e371'
STORAGE_ZIP_SHA = '9bf6cfa67179387e249d9089af54e66564de81b201f9f60f4238a1b387235ee4'


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs-zip', required=True, type=Path)
    parser.add_argument('--storage-zip', required=True, type=Path)
    parser.add_argument('--output-root', required=True, type=Path)
    args = parser.parse_args()
    output = args.output_root.resolve()
    if output.exists():
        parser.error('output-root must be new; existing artifacts are never overwritten.')
    require(digest(args.inputs_zip.read_bytes()) == INPUT_ZIP_SHA, 'Input ZIP checksum mismatch.')
    require(digest(args.storage_zip.read_bytes()) == STORAGE_ZIP_SHA, 'Storage ZIP checksum mismatch.')
    raw = (ROOT / FROZEN).read_bytes()
    require(digest(raw) == FROZEN_SHA, 'Frozen artifact checksum mismatch.')
    config = json.loads(raw)
    members = {FROZEN: raw}
    for binding in config['files'].values():
        name, expected = binding['path'], binding['sha256']
        # Git may normalize historical CRLF artifacts. Only accept an exact pinned digest;
        # keep tracked checkout untouched and write recovered raw bytes to the new pins tree.
        blob = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)
        lf = blob.replace(b'\r\n', b'\n')
        choices = [(ROOT / name).read_bytes(), blob, lf, lf.replace(b'\n', b'\r\n')]
        matches = [value for value in choices if digest(value) == expected]
        require(matches, 'Missing exact tracked pin: ' + name)
        members[name] = matches[0]
    with zipfile.ZipFile(args.inputs_zip) as archive:
        for binding in config['local_files']['bindings']:
            value = archive.read(binding['path'])
            require(digest(value) == binding['sha256'], binding['path'])
            members[binding['path']] = value
    with zipfile.ZipFile(args.storage_zip) as archive:
        manifest = json.loads(archive.read('issue114-storage-bundle.manifest.json'))
        require(manifest['frozen_config_sha256'] == FROZEN_SHA, 'Storage frozen binding mismatch.')
        storage_paths = {config['local_files'][key] + '/qdrant/' for key in ('clip_index_root', 'e5_index_root')}
        count = 0
        for binding in manifest['files']:
            value = archive.read(binding['path'])
            require(digest(value) == binding['sha256'] and len(value) == binding['bytes'], binding['path'])
            if any(binding['path'].startswith(prefix) for prefix in storage_paths):
                require(not binding['path'].endswith('.lock'), 'Unexpected lock in archive.')
                members[binding['path']] = value
                count += 1
        require(count == 4, 'Expected four original storage files.')
    pins = output / 'pins'
    # Validate every target before creating any files; do not use extractall.
    for name in members:
        target = (pins / name).resolve()
        require(target.is_relative_to(pins) and ':' not in name and '\\' not in name, 'Unsafe archive path.')
    for name, value in members.items():
        target = pins / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(value)
    for source, key in [('clip', 'clip_index_root'), ('e5', 'e5_index_root')]:
        shutil.copytree(pins / config['local_files'][key] / 'qdrant', output / (source + '-runtime-qdrant'))
    receipt = {'frozen_sha256': FROZEN_SHA, 'inputs_zip_sha256': INPUT_ZIP_SHA,
        'storage_zip_sha256': STORAGE_ZIP_SHA, 'files': {name: digest(value) for name, value in members.items()},
        'reference_storage_opened': False, 'retrieval_executed': False}
    (output / 'input-receipt.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')
    print(f'Verified {len(members)} pinned files; created separate CLIP/E5 runtime copies.')


if __name__ == '__main__':
    main()
