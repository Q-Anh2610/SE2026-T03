"""Không được dùng feedback API hoặc coverage UI thiếu để nghiệm thu nút âm."""

import base64
import json
from uuid import uuid4

import pytest

from scripts.audit_w7_e2e import audit


@pytest.mark.parametrize("coverage", ["direct-api-only", "desktop-only", "receipt-not-observed"])
def test_negative_ui_audit_rejects_incomplete_evidence_before_database(monkeypatch, tmp_path, coverage):
    import app.search.index_manifest as manifests
    import sqlalchemy

    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg://user:fake@127.0.0.1/test_issue149_audit")
    monkeypatch.setattr(manifests, "load_index_manifest", lambda _: None)
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **kw: pytest.fail("Không được mở DB khi evidence UI thiếu."))
    tests = []
    for kind in ("text", "image"):
        event_id = str(uuid4())
        receipt = dict(feedback_id=str(uuid4()), search_event_id=event_id, asset_id="sample", relevance=False)
        observations = [dict(path=f"/api/v1/search/{kind}", status=200, body=dict(search_event_id=event_id))]
        if coverage != "receipt-not-observed":
            observations.append(dict(path="/api/v1/feedback", status=201, body=receipt))
        attachments = [dict(name="stack-http-observations", body=base64.b64encode(json.dumps(observations).encode()).decode())]
        value = receipt if coverage == "direct-api-only" else dict(query_type=kind, expected_relevance=False, receipt=receipt)
        attachments.append(dict(name="direct-feedback-receipt" if coverage == "direct-api-only" else "ui-feedback-receipt",
                                body=base64.b64encode(json.dumps(value).encode()).decode()))
        tests.append(dict(projectName="stack-desktop", status="expected",
                          results=[dict(status="passed", duration=1, attachments=attachments)]))
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(dict(suites=[dict(specs=[dict(title="feedback", tests=tests)])])), encoding="utf-8")
    input_path = tmp_path / "suite-input.json"
    input_path.write_text("{}", encoding="utf-8")
    with pytest.raises((AssertionError, ValueError)):
        audit(report_path, input_path, "http://127.0.0.1:6439", tmp_path / "audit.json", require_ui_negative=True)
    assert not (tmp_path / "audit.json").exists()
