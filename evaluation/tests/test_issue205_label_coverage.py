import pytest

from scripts.audit_issue205_label_coverage import summarize_coverage


QUERIES = [
    {"query_id": "v", "query_group_id": "draft", "split": "validation"},
    {"query_id": "t", "query_group_id": "held-out", "split": "test"},
]
QRELS = [
    {"query_id": "v", "asset_id": "a", "relevance": "0"},
    {"query_id": "v", "asset_id": "b", "relevance": "2"},
    {"query_id": "t", "asset_id": "a", "relevance": "0"},
]


def test_coverage_preserves_explicit_zero_and_unjudged():
    summary = summarize_coverage(QUERIES, QRELS, {"a", "b"}, {"a", "b", "new"})
    assert summary["judged_pairs"] == 3
    assert summary["unjudged_pairs"] == 3
    assert summary["candidates_without_historical_judgments"] == 1
    validation = summary["by_split"]["validation"]
    assert validation["judged_pairs"] == 2
    assert validation["explicit_zero_pairs"] == 1
    assert validation["positive_pairs"] == 1
    assert validation["unjudged_pairs"] == 1
    assert validation["fully_judged_queries"] == 0
    test = summary["by_split"]["test"]
    assert test["queries_without_known_positives"] == 1
    assert test["unjudged_pairs"] == 2


@pytest.mark.parametrize(("extra", "message"), [
    ({"query_id": "t", "asset_id": "a", "relevance": "0"}, "Duplicate judgment"),
    ({"query_id": "t", "asset_id": "new", "relevance": "0"}, "unexpected query or candidate"),
    ({"query_id": "v", "asset_id": "b", "relevance": ""}, "unresolved relevance"),
])
def test_rejects_invalid_historical_judgments(extra, message):
    with pytest.raises(ValueError, match=message):
        summarize_coverage(QUERIES, [*QRELS, extra], {"a", "b"}, {"a", "b", "new"})


def test_rejects_group_in_both_splits():
    queries = [QUERIES[0], {**QUERIES[1], "query_group_id": QUERIES[0]["query_group_id"]}]
    with pytest.raises(ValueError, match="spans both splits"):
        summarize_coverage(queries, QRELS, {"a", "b"}, {"a", "b", "new"})
