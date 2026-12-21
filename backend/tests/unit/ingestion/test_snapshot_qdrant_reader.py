"""Issue #224 Qdrant reader tests; no real storage is opened."""

import copy
import importlib.util
from pathlib import Path
from types import SimpleNamespace as NS

import pytest


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue224_qdrant",
    REPO / "scripts/audit_snapshot_1000.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class FakeClient:
    def __init__(self):
        self.closed = False
        self.calls = []
        self.dimension = 3
        self.count_value = 2
        self.repeat_offset = False
        self.fail_scroll = False
        self.points = [
            NS(id="point-1", payload={
                "asset_id": "asset_1",
                "source": "fixture",
                "source_id": "source_1",
                "model_version": "fixture-model@revision",
                "index_version": "fixture-index-v1",
            }),
            NS(id="point-2", payload={
                "asset_id": "asset_2",
                "source": "fixture",
                "source_id": "source_2",
                "model_version": "fixture-model@revision",
                "index_version": "fixture-index-v1",
            }),
        ]

    def get_collection(self, name):
        self.calls.append(("get_collection", name))
        return NS(config=NS(params=NS(vectors={
            "fixture_vector": NS(
                size=self.dimension,
                distance=NS(value="Cosine"),
            )
        })))

    def count(self, name, exact):
        self.calls.append(("count", name, exact))
        return NS(count=self.count_value)

    def scroll(self, name, **kwargs):
        self.calls.append(("scroll", name, kwargs))
        if self.fail_scroll:
            raise RuntimeError("private storage details")
        if kwargs["offset"] is None:
            return [self.points[0]], "page-2"
        if self.repeat_offset:
            return [self.points[1]], "page-2"
        return [self.points[1]], None

    def close(self):
        self.closed = True


@pytest.fixture
def inputs():
    client = FakeClient()
    options = {
        "client_factory": lambda: client,
        "collection": "fixture_collection",
        "vector_name": "fixture_vector",
        "dimension": 3,
        "distance": "Cosine",
        "expected_point_ids": {
            "asset_1": "point-1",
            "asset_2": "point-2",
        },
        "expected_payload_versions": {
            "model_version": "fixture-model@revision",
            "index_version": "fixture-index-v1",
        },
        "max_points": 2,
        "page_size": 1,
    }
    return client, options


def test_reads_all_pages_without_vectors_and_closes(inputs):
    client, options = inputs
    before = copy.deepcopy([p.payload for p in client.points])

    rows, receipt, checks = audit.read_qdrant_metadata(**options)

    assert rows == before
    assert receipt["scanned_point_count"] == 2
    assert receipt["normalization_verified"] is False
    assert all(check["status"] == "passed" for check in checks.values())
    calls = [call for call in client.calls if call[0] == "scroll"]
    assert len(calls) == 2
    assert all(call[2]["with_vectors"] is False for call in calls)
    assert all(call[2]["with_payload"] is True for call in calls)
    assert client.closed is True


def test_wrong_dimension_stops_before_scan(inputs):
    client, options = inputs
    client.dimension = 4

    with pytest.raises(audit.QdrantReadError, match="configuration"):
        audit.read_qdrant_metadata(**options)

    assert not any(call[0] == "scroll" for call in client.calls)
    assert client.closed is True


@pytest.mark.parametrize("damage", ["mapping", "version", "duplicate_point"])
def test_bad_mapping_or_versions_are_reported(inputs, damage):
    client, options = inputs
    if damage == "mapping":
        client.points[0].id = "wrong-point"
    elif damage == "version":
        client.points[0].payload["index_version"] = "wrong-version"
    else:
        client.points[1].id = client.points[0].id

    _, _, checks = audit.read_qdrant_metadata(**options)

    key = "payload_versions" if damage == "version" else "point_id_mapping"
    assert checks[key]["status"] == "failed"
    assert checks[key]["errors"]
    assert client.closed is True


@pytest.mark.parametrize("damage", ["missing_id", "invalid_id", "count"])
def test_candidate_mismatch_is_reported(inputs, damage):
    client, options = inputs
    if damage == "missing_id":
        client.points[1].payload["asset_id"] = "outside"
    elif damage == "invalid_id":
        client.points[1].payload["asset_id"] = None
    else:
        client.count_value = 1

    _, _, checks = audit.read_qdrant_metadata(**options)

    assert checks["candidate_ids"]["status"] == "failed"
    assert client.closed is True


@pytest.mark.parametrize("damage", ["repeated_offset", "invalid_payload", "exception"])
def test_read_errors_close_client(inputs, damage):
    client, options = inputs
    if damage == "repeated_offset":
        client.repeat_offset = True
    elif damage == "invalid_payload":
        client.points[0].payload = None
    else:
        client.fail_scroll = True

    with pytest.raises(audit.QdrantReadError) as error:
        audit.read_qdrant_metadata(**options)

    assert "private storage details" not in str(error.value)
    assert client.closed is True


def test_duplicate_expected_mapping_is_rejected_before_open(inputs):
    client, options = inputs
    options["expected_point_ids"]["asset_2"] = "point-1"

    with pytest.raises(audit.ReferenceError):
        audit.read_qdrant_metadata(**options)

    assert client.calls == []