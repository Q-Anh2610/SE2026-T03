import json

import pytest

from evaluation.config import load_config
from evaluation.errors import ConfigError
from scripts.prepare_issue205_inputs import PLAN, QUERIES, annotation_rows, csv_rows, group_queries


def test_groups_stay_together_and_order_does_not_change_split():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    queries = csv_rows(QUERIES.read_bytes())
    groups = group_queries(list(reversed(queries)), plan["seed"], plan["split"])
    assert sum(rows[0]["split"] == "validation" for rows in groups.values()) == 6
    assert sum(rows[0]["split"] == "test" for rows in groups.values()) == 9

    first = queries[0]
    first["split"] = "test" if first["split"] == "validation" else "validation"
    with pytest.raises(ValueError, match="Unexpected split"):
        group_queries(queries, plan["seed"], plan["split"])


def test_annotation_rows_have_no_inferred_relevance():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    groups = group_queries(csv_rows(QUERIES.read_bytes()), plan["seed"], plan["split"])
    previews = {"sample": {"preview_path": "previews/sample.jpg", "sha256": "a" * 64}}
    rows = list(annotation_rows(groups, "validation", previews, {"sample": "new_since_354"}))
    assert len(rows) == 6
    assert all(row["relevance"] == "" and row["evidence_note"] == "" for row in rows)
    assert all(row["query_en"] and row["query_vi"] and row["asset_id"] == "sample" for row in rows)


def test_draft_measurement_plan_cannot_be_loaded_as_benchmark_config():
    with pytest.raises(ConfigError, match="version"):
        load_config(PLAN)
