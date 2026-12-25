"""Offline tampering fixtures for the real-demo HTTP/event smoke validators."""
import copy
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys
from uuid import UUID

import pytest

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "backend"))
spec = importlib.util.spec_from_file_location("issue251_smoke", REPO / "scripts/smoke_real_demo_backend.py")
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


@pytest.fixture
def case():
    row = {
        "asset_id": "fixture-chair", "name": "Fixture chair", "description": None,
        "category": "furniture-home", "tags": [], "formats": ["glb"], "face_count": 10,
        "source": "fixture", "author": None, "license": "by",
        "source_url": "https://example.org/chair", "thumbnail_path": "https://example.org/chair.jpg",
    }
    body = {
        "query_id": "00000000-0000-4000-8000-000000000001",
        "search_event_id": "00000000-0000-4000-8000-000000000001",
        "query": "wooden chair", "mock": False,
        "versions": smoke.expected_versions("text"),
        "pagination": {"page": 1, "limit": 5, "total": 1, "pages": 1, "has_next": False},
        "results": [{
            "rank": 1, "asset": smoke.expected_asset(row), "score": 0.4, "score_type": "cosine",
            "retrieval_sources": ["clip_text_to_preview"], "explanation": "Fixture retrieval.",
        }],
        "threshold_decision": {
            "state": "not_applied", "reason": "disabled", "query_language": "en",
            "policy_version": None, "signal_version": None, "threshold": None, "top1_score": None,
        },
    }
    event = {
        "search_event_id": UUID(body["search_event_id"]), "query_type": "text",
        "query_text": "wooden chair", "query_image_ref": None, "filters": {},
        "result_asset_ids": ["fixture-chair"], **body["versions"],
        "retrieval_provenance": {"threshold_decision": copy.deepcopy(body["threshold_decision"])},
        "created_at": datetime.now(timezone.utc),
    }
    return row, body, event


def test_valid_live_response_and_event(case):
    row, body, event = case
    smoke.check_search(body, {row["asset_id"]: row}, "text", body["query"])
    smoke.check_event(event, body, "text", body["query"])


@pytest.mark.parametrize("damage", ["mock", "version", "id", "metadata", "nan", "rank", "query"])
def test_response_tampering_is_rejected(case, damage):
    row, body, _ = case
    if damage == "mock":
        body["mock"] = True
    elif damage == "version":
        body["versions"]["dataset_snapshot"] = "another-snapshot"
    elif damage == "id":
        body["results"][0]["asset"]["asset_id"] = "outside"
    elif damage == "metadata":
        body["results"][0]["asset"]["license"] = "cc0"
    elif damage == "nan":
        body["results"][0]["score"] = float("nan")
    elif damage == "rank":
        body["results"][0]["rank"] = 2
    else:
        body["query"] = "wrong query"
    with pytest.raises(smoke.SmokeError):
        smoke.check_search(body, {row["asset_id"]: row}, "text", "wooden chair")


@pytest.mark.parametrize("damage", ["id", "result_ids", "version", "query", "filters", "provenance", "timestamp"])
def test_event_tampering_is_rejected(case, damage):
    _, body, event = case
    if damage == "id":
        event["search_event_id"] = UUID(int=2)
    elif damage == "result_ids":
        event["result_asset_ids"] = ["another-asset"]
    elif damage == "version":
        event["model_version"] = "wrong"
    elif damage == "query":
        event["query_text"] = "another query"
    elif damage == "filters":
        event["filters"] = {"license": "by"}
    elif damage == "provenance":
        event["retrieval_provenance"] = None
    else:
        event["created_at"] = None
    with pytest.raises(smoke.SmokeError):
        smoke.check_event(event, body, "text", "wooden chair")



def test_valid_image_response_and_event(case):
    row, body, event = case
    query = "sha256:" + "a" * 64
    body.pop("threshold_decision")
    body["query"] = query
    body["versions"] = smoke.expected_versions("image")
    body["results"][0]["retrieval_sources"] = ["clip_image_to_preview"]
    event.update(
        query_type="image", query_text=None, query_image_ref=query,
        retrieval_provenance=None, **body["versions"],
    )
    smoke.check_search(body, {row["asset_id"]: row}, "image", query)
    smoke.check_event(event, body, "image", query)
