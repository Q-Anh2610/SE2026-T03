from collections import Counter
import csv
from io import BytesIO, StringIO
import json
from zipfile import ZipFile

import pytest

from scripts import issue205_labeler as module


@pytest.fixture
def sessions(tmp_path, monkeypatch):
    groups = {"room": [
        {"language": "en", "split": "validation", "query_id": "room-en", "query_text": "A chair"},
        {"language": "vi", "split": "validation", "query_id": "room-vi", "query_text": "Một chiếc ghế"},
    ]}
    assets = {asset: {"name": asset} for asset in ("a", "b", "c")}
    monkeypatch.setattr(module, "load_snapshot", lambda path: (assets, dict.fromkeys(assets, {})))
    monkeypatch.setattr(module, "group_queries", lambda *args: groups)

    def build(reviewer):
        return module.LabelSession(tmp_path / "inputs.zip", tmp_path, reviewer)

    return build


def test_scores_persist_separately_and_export_only_human_choices(sessions):
    khue = sessions("khue")
    with pytest.raises(module.LabelConflict):
        khue.judge("room", "a", 0, "", None)
    khue.decide_group("room", "equivalent")
    saved = khue.judge("room", "a", 0, "", None)["label"]
    assert saved["evidence_note"] == module.NOTES[0]
    with pytest.raises(module.LabelConflict):
        khue.judge("room", "a", 1, "", None)
    edited = khue.judge("room", "a", 2, "Có chân ghế.", saved["annotated_at_utc"])["label"]
    assert edited["evidence_note"].endswith("Có chân ghế.")

    resumed = sessions("khue")
    assert resumed.group_state("room")["labels"]["a"] == edited
    assert sessions("huyen").group_state("room")["labels"] == {}
    export = resumed.save_export()
    payload = resumed.saved_export(export["filename"])
    with ZipFile(BytesIO(payload)) as archive:
        rows = list(csv.DictReader(StringIO(archive.read("labels_khue.csv").decode("utf-8-sig"))))
        receipt = json.loads(archive.read("receipt_khue.json"))
    assert {row["query_id"] for row in rows} == {"room-en", "room-vi"}
    assert Counter(row["asset_id"] for row in rows) == {"a": 2}
    assert all(row["annotator"] == "Doan Thi Minh Khue" and row["relevance"] == "2" for row in rows)
    assert receipt["intent_asset_pairs"] == 1

    resumed.decide_group("room", "revise")
    with ZipFile(BytesIO(resumed.export())) as archive:
        assert len(archive.read("labels_khue.csv").splitlines()) == 1
    resumed.decide_group("room", "equivalent")
    resumed.judge("room", "a", None, "", edited["annotated_at_utc"])
    assert resumed.group_state("room")["labels"] == {}
