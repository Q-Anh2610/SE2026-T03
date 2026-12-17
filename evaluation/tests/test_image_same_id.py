from io import BytesIO
from random import Random

from PIL import Image, PngImagePlugin
import pytest

from evaluation.image_same_id import image_signature, summarize_hits, validate_queries, validation_ids


def png(seed, *, alternate_encoding=False):
    color = Random(seed).randbytes(24 * 24 * 3)
    with Image.frombytes("RGB", (24, 24), color) as photo, BytesIO() as stream:
        metadata = PngImagePlugin.PngInfo()
        if alternate_encoding:
            metadata.add_text("variant", "different PNG bytes, same pixels")
        photo.save(stream, format="PNG", pnginfo=metadata)
        return stream.getvalue()


@pytest.fixture
def locked_queries(tmp_path):
    policy = {"maximum_queries": 15, "seed": 204, "mesh_source_prefix": "https://example.test/",
              "dhash_reject_distance": 3}
    ids = [letter * 32 for letter in "ab"]
    asset_ids = [f"objaverse_{uid}" for uid in ids]
    validation = validation_ids(asset_ids, policy["seed"], 1)
    previews = {asset: image_signature(png(index)) for index, asset in enumerate(asset_ids)}
    candidates, rows = {}, []
    for index, (uid, asset) in enumerate(zip(ids, asset_ids, strict=True)):
        url = f"https://example.test/assets/{uid}"
        candidates[asset] = {"asset_id": asset, "source_id": uid, "source_url": url, "author": "Author", "license": "by"}
        content = png(index + 10)
        sha, difference = image_signature(content)
        (tmp_path / f"{uid}.png").write_bytes(content)
        rows.append({"target_asset_id": asset, "source_id": uid, "query_id": f"sid-{uid}", "query_group_id": asset,
                     "query_type": "same_id", "relevance": 2, "split": "validation" if asset in validation else "test",
                     "asset_source_url": url, "author": "Author", "license": "by", "query_sha256": sha,
                     "mesh_url": f"https://example.test/glbs/001-001/{uid}.glb", "mesh_sha256": uid * 2,
                     "indexed_preview_sha256": previews[asset][0], "minimum_indexed_dhash_distance": min(
                         (difference ^ reference).bit_count() for _, reference in previews.values())})
    return rows, candidates, previews, tmp_path, policy


def test_accept_exact_labels_with_disjoint_splits(locked_queries):
    assert {row["split"] for row, _ in validate_queries(*locked_queries)} == {"test", "validation"}


@pytest.mark.parametrize(("field", "value", "error"), [
    ("target_asset_id", "unknown", "unknown_target_asset"),
    ("query_type", "similarity", "query_identity_or_split_mismatch"),
    ("relevance", 1, "query_identity_or_split_mismatch"),
    ("mesh_url", "https://example.test/wrong.glb", "mesh_provenance_mismatch"),
])
def test_reject_changed_labels_or_provenance(locked_queries, field, value, error):
    locked_queries[0][0][field] = value
    with pytest.raises(ValueError, match=error):
        validate_queries(*locked_queries)


@pytest.mark.parametrize(("alternate_encoding", "error"), [
    (False, "query_reuses_indexed_preview"), (True, "query_near_duplicate"),
])
def test_reject_other_assets_preview_even_if_reencoded(locked_queries, alternate_encoding, error):
    rows, _, _, root, _ = locked_queries
    content = png(1, alternate_encoding=alternate_encoding)
    (root / f'{rows[0]["source_id"]}.png').write_bytes(content)
    rows[0]["query_sha256"] = image_signature(content)[0]
    rows[0]["minimum_indexed_dhash_distance"] = 0
    with pytest.raises(ValueError, match=error):
        validate_queries(*locked_queries)


def test_hit_at_k_uses_exact_id_and_separate_denominators():
    rows = [{"split": "test", "query_id": "test-1", "target_asset_id": "target",
             "top_hits": [{"asset_id": "similar"}, {"asset_id": "target"}]},
            {"split": "test", "query_id": "test-2", "target_asset_id": "target",
             "top_hits": [{"asset_id": "another_similar"}]},
            {"split": "validation", "query_id": "val-1", "target_asset_id": "target",
             "top_hits": [{"asset_id": "target"}]}]
    report = summarize_hits(rows, [1, 5])
    assert report["test"]["metrics"]["hit@1"] == {"hits": 0, "denominator": 2, "value": 0.0}
    assert report["test"]["metrics"]["hit@5"] == {"hits": 1, "denominator": 2, "value": 0.5}
    assert report["validation"]["metrics"]["hit@1"] == {"hits": 1, "denominator": 1, "value": 1.0}


def test_dependency_error_does_not_shrink_metric_denominator():
    rows = [{"split": "test", "query_id": "test-1", "target_asset_id": "target", "error": "unavailable"},
            {"split": "test", "query_id": "test-2", "target_asset_id": "target",
             "top_hits": [{"asset_id": "target"}]}]
    assert summarize_hits(rows, [5])["test"] == {"queries": 2, "succeeded": 1, "failed": 1, "metrics": {}}
