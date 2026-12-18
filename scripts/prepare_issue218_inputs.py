"""Chuẩn bị inputs C5 offline; không gọi Git, model, DB hoặc Qdrant."""

import argparse
import csv
from hashlib import sha256
import importlib.util
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
import re
import sys
from uuid import NAMESPACE_URL, uuid5

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = "home-interior-1000-v1"
ASSET_COUNT = 1000
RECIPE_VERSION = "e5-metadata-passage-v1-draft"
INPUT_PINS = {
    "assets.json": "7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73",
    "candidate-ids.txt": "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64",
    "package-preview-map.csv": "b3dfaea8511571eb224eaad16fe3df6a7912d1180c1e1c359f54df9f4d3bed76",
    "snapshot-manifest.json": "84af77fa69da651c516df0d5e66d3cb6fd9ce02882ebd7f9f038838533105547",
}
MODULES = (
    "scripts/prepare_issue218_inputs.py", "scripts/build_metadata_corpus.py",
    "backend/app/ingestion/source_adapter.py", "backend/app/embedding/clip_encoder.py",
    "backend/app/embedding/image_encoding.py", "backend/app/embedding/e5_encoder.py",
    "backend/app/embedding/batch.py", "backend/app/search/qdrant_store.py",
    "backend/app/search/index_manifest.py", "backend/app/search/e5_index.py",
    "backend/requirements.txt",
)


def digest(raw):
    return sha256(raw).hexdigest()


def json_bytes(value, *, pretty=False):
    options = {"indent": 2} if pretty else {"separators": (",", ":")}
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       allow_nan=False, **options) + "\n").encode("utf-8")


def member(root, relative):
    """Chỉ chấp nhận file bên trong gốc gói, kể cả sau resolve symlink."""
    if (not isinstance(relative, str) or not relative or relative != relative.strip()
            or "\\" in relative or ":" in relative
            or PurePosixPath(relative).is_absolute()
            or any(p in {"", ".", ".."} for p in relative.split("/"))):
        raise ValueError("Đường dẫn gói không hợp lệ.")
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("File thiếu hoặc nằm ngoài gốc gói.")
    return path


def load_module(name, relative):
    """Import helper hiện có, không chạy main/exporter của helper."""
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_inputs(package):
    raw = {name: member(package, name).read_bytes() for name in INPUT_PINS}
    for name, pin in INPUT_PINS.items():
        if digest(raw[name]) != pin:
            raise ValueError(f"Input hash mismatch: {name}")
    records = json.loads(raw["assets.json"])
    if not isinstance(records, list) or len(records) != ASSET_COUNT:
        raise ValueError("Sai số records.")
    adapter = load_module("issue218_source_adapter", "backend/app/ingestion/source_adapter.py")
    valid, invalid = adapter.SourceAdapter(member(package, "assets.json")).normalize_and_validate(records)
    if invalid or valid != records:
        raise ValueError("Metadata không hợp lệ hoặc bị thay đổi khi normalize.")
    ids = [row["asset_id"] for row in records]
    candidates = raw["candidate-ids.txt"].decode("utf-8").splitlines()
    if len(set(ids)) != ASSET_COUNT or candidates != ids:
        raise ValueError("Candidate IDs thiếu/thừa/trùng hoặc sai thứ tự.")
    snapshot = json.loads(raw["snapshot-manifest.json"])
    expected = {
        "snapshot": SNAPSHOT, "record_count": ASSET_COUNT,
        "unique_asset_ids": ASSET_COUNT, "unique_source_pairs": ASSET_COUNT,
        "assets_sha256": INPUT_PINS["assets.json"],
        "candidate_ids_sha256": INPUT_PINS["candidate-ids.txt"],
    }
    if any(snapshot.get(key) != value for key, value in expected.items()):
        raise ValueError("Snapshot manifest không khớp pins/counts.")
    reader = csv.DictReader(StringIO(raw["package-preview-map.csv"].decode("utf-8")))
    if reader.fieldnames != ["asset_id", "preview_path", "sha256", "bytes", "width", "height"]:
        raise ValueError("Sai schema package-preview-map.csv.")
    mapping, previews, seen_paths = {}, {}, set()
    for row in reader:
        aid, relative = row["asset_id"], row["preview_path"]
        if aid not in ids or aid in mapping or relative in seen_paths:
            raise ValueError("Preview mapping thiếu/thừa/trùng ID hoặc đường dẫn.")
        if not relative.startswith("previews/"):
            raise ValueError("Preview phải thuộc previews/ trong gói.")
        path = member(package, relative)
        if path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError(f"Preview quá lớn: {aid}")
        content = path.read_bytes()
        if digest(content) != row["sha256"] or len(content) != int(row["bytes"]):
            raise ValueError(f"Preview checksum/bytes mismatch: {aid}")
        with Image.open(BytesIO(content)) as image:
            if (image.size != (int(row["width"]), int(row["height"]))
                    or min(image.size) < 1 or max(image.size) > 4096):
                raise ValueError(f"Preview dimensions mismatch: {aid}")
            image.verify()
        with Image.open(BytesIO(content)) as image:
            image.load()
            image.convert("RGB").close()
        mapping[aid] = row
        previews[relative] = content
        seen_paths.add(relative)
    if set(mapping) != set(ids):
        raise ValueError("Preview mapping không phủ toàn bộ candidates.")
    return raw, records, mapping, previews


def make_artifacts(package, source_sha):
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        raise ValueError("source-sha phải là SHA40 do operator cung cấp.")
    raw, records, mapping, previews = load_inputs(package)
    recipe = load_module("issue218_recipe", "scripts/build_metadata_corpus.py")
    if recipe.RECIPE_VERSION != RECIPE_VERSION:
        raise ValueError("Recipe version mismatch.")
    corpus = []
    for row in sorted(records, key=lambda item: item["asset_id"]):
        passage = recipe.make_passage(row)
        if not passage:
            raise ValueError(f"Passage rỗng: {row['asset_id']}")
        corpus.append({"asset_id": row["asset_id"], "passage": passage})
    corpus_bytes = b"".join(json_bytes(row) for row in corpus)
    ready = [{"metadata": row, "image_path": mapping[row["asset_id"]]["preview_path"],
              "checksum": mapping[row["asset_id"]]["sha256"]} for row in records]
    points = [{"asset_id": row["asset_id"],
               "point_id": str(uuid5(NAMESPACE_URL, f"ai04/asset/{row['asset_id']}"))}
              for row in sorted(records, key=lambda item: item["asset_id"])]
    recipe_source_sha256 = digest((ROOT / "scripts/build_metadata_corpus.py").read_bytes())
    corpus_manifest = {
        "schema_version": "issue218-corpus-manifest-v1", "snapshot": SNAPSHOT,
        "source_file": "source.json", "source_manifest_sha256": INPUT_PINS["assets.json"],
        "candidate_ids_sha256": INPUT_PINS["candidate-ids.txt"],
        "recipe_version": RECIPE_VERSION, "recipe_module_sha256": recipe_source_sha256,
        "fields": ["name", "description", "tags", "category"], "prefix_in_corpus": False,
        "serialization": "UTF-8 no BOM; JSONL sorted keys/asset_id; compact; LF incl final LF",
        "asset_count": ASSET_COUNT, "nonempty_passage_count": len(corpus),
        "corpus_file": "corpus.jsonl", "corpus_sha256": digest(corpus_bytes),
        "asset_ids": [row["asset_id"] for row in corpus], "errors": [],
    }
    files = {"source.json": raw["assets.json"], "candidate-ids.txt": raw["candidate-ids.txt"],
             "package-preview-map.csv": raw["package-preview-map.csv"],
             "snapshot-manifest.json": raw["snapshot-manifest.json"],
             "ready.json": json_bytes(ready, pretty=True), "corpus.jsonl": corpus_bytes,
             "corpus-manifest.json": json_bytes(corpus_manifest, pretty=True),
             "point-id-map.json": json_bytes(points, pretty=True), **previews}
    config = {
        "schema_version": "issue218-index-plan-draft-v1", "status": "draft_not_authorized",
        "run_authorization": None, "snapshot": SNAPSHOT, "asset_count": ASSET_COUNT,
        "preparation_source_sha": source_sha,
        "source_sha_provenance": "operator supplied; no Git invoked or independent Git verification",
        "input_sha256": INPUT_PINS,
        "prepared_sha256": {name: digest(content) for name, content in files.items()
                            if not name.startswith("previews/")},
        "module_sha256": {name: digest((ROOT / name).read_bytes()) for name in MODULES},
        "profiles": {
            "clip": {"model_id": "openai/clip-vit-base-patch32",
                     "model_revision": "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268",
                     "dimension": 512, "preprocessing_version": "clip-slow-processor-rgb-l2-v1",
                     "processor_use_fast": False, "max_text_tokens": 77,
                     "collection": "issue218_home_interior_1000_clip_v1",
                     "index_version": "issue218-home-interior-1000-v1-clip-v1",
                     "batch_size": 8},
            "e5": {"model_id": "intfloat/multilingual-e5-small",
                   "model_revision": "614241f622f53c4eeff9890bdc4f31cfecc418b3",
                   "dimension": 384,
                   "preprocessing_version": "e5-fast-right-truncate512-mask-mean-fp32-l2-v1",
                   "tokenizer_use_fast": True, "padding_side": "right", "truncation_side": "right",
                   "max_text_tokens": 512, "passage_prefix": "passage: ", "query_prefix": "query: ",
                   "recipe_version": RECIPE_VERSION,
                   "collection": "issue218_home_interior_1000_e5_v1",
                   "index_version": "issue218-home-interior-1000-v1-e5-v1",
                   "batch_size": 16},
        },
        "common": {"distance": "Cosine", "normalization": "L2", "device": "cpu",
                   "torch_threads": 4, "torch_interop_threads": 4, "seed": 0,
                   "local_files_only": True, "point_id": "uuid5(NAMESPACE_URL, 'ai04/asset/{asset_id}')"},
        "proposed_budget": {"clip_asset_images": ASSET_COUNT, "e5_asset_passages": ASSET_COUNT,
                            "clip_text_smoke_encodes": 3, "e5_text_smoke_encodes": 3,
                            "clip_image_smoke_encodes": 1, "smoke_search_attempts": 7,
                            "retries": 0, "warmups": 0, "downloads": 0,
                            "max_wall_seconds": 3600, "max_process_rss_bytes": 8 * 1024**3,
                            "required_free_disk_bytes": 2 * 1024**3},
        "executed": {"models_loaded": False, "index_built": False, "smoke_executed": False,
                     "reference_storage_opened": False, "benchmark_executed": False},
        "limits": ["Draft only; build/smoke require explicit execution assignment.",
                   "Package/cache/hardware inventory and final runner/source lock are still required.",
                   "Baseline E5/C3 manifests intentionally reject this new candidate1000 profile."],
    }
    files["config-draft.json"] = json_bytes(config, pretty=True)
    return files


def prepare(package, output, source_sha):
    package, output = Path(package).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError("Output đã tồn tại; không ghi đè hoặc resume.")
    if output.is_relative_to(package) or package.is_relative_to(output):
        raise ValueError("Output không được nằm trong hoặc bao quanh gói nguồn.")
    files = make_artifacts(package, source_sha)
    output.mkdir(parents=True, exist_ok=False)
    for relative, content in files.items():
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(content)
    checksums = "".join(f"{digest(content)}  {name}\n" for name, content in sorted(files.items()))
    with (output / "CHECKSUMS.sha256").open("xb") as stream:
        stream.write(checksums.encode("utf-8"))
    return {"status": "prepared_not_built", "asset_count": ASSET_COUNT,
            "config_sha256": digest(files["config-draft.json"]),
            "corpus_sha256": digest(files["corpus.jsonl"]), "output": str(output)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-sha", required=True, help="SHA40 do operator đọc bằng Git.")
    args = parser.parse_args(argv)
    allowed = (ROOT / "data/processed/issue218").resolve()
    if not args.output.resolve().is_relative_to(allowed) or args.output.resolve() == allowed:
        parser.error("Output cần là thư mục mới dưới data/processed/issue218/.")
    print(json.dumps(prepare(args.package_root, args.output, args.source_sha), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
