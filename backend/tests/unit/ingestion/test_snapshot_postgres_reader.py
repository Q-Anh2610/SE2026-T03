"""Issue #224 PostgreSQL reader tests; no live database connection."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


REPO = Path(__file__).resolve().parents[4]
SPEC = importlib.util.spec_from_file_location(
    "issue224_postgres",
    REPO / "scripts/audit_snapshot_1000.py",
)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class FakeCursor:
    def __init__(self, one=None, rows=None, columns=None):
        self.one = one
        self.rows = [] if rows is None else rows
        self.description = [
            SimpleNamespace(name=name) for name in (columns or [])
        ]

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self):
        self.calls = []
        self.closed = False
        self.rollback_count = 0
        self.readonly = "on"
        self.isolation = "repeatable read"
        self.database = "test_issue224"
        self.table_exists = True
        self.fail_assets = False
        self.rows = [
            ("asset_001", "fixture", "source_001", None, []),
            ("asset_002", "fixture", "source_002", "", ["wood"]),
        ]

    def execute(self, statement, params=None):
        text = (
            statement if isinstance(statement, str)
            else statement.as_string()
        )
        self.calls.append((text, params))

        if text.startswith("SET TRANSACTION"):
            return FakeCursor()
        if text == "SHOW transaction_read_only":
            return FakeCursor(one=(self.readonly,))
        if text == "SHOW transaction_isolation":
            return FakeCursor(one=(self.isolation,))
        if text.startswith("SET LOCAL statement_timeout"):
            return FakeCursor()
        if text.startswith("SELECT current_database()"):
            return FakeCursor(
                one=(self.database, "fixture_reader", "fixture-version")
            )
        if text.startswith("SELECT EXISTS"):
            return FakeCursor(one=(self.table_exists,))
        if text.startswith("SELECT *"):
            if self.fail_assets:
                raise RuntimeError("secret-password SQL details")
            return FakeCursor(
                rows=self.rows,
                columns=[
                    "asset_id", "source", "source_id", "category", "tags"
                ],
            )
        raise AssertionError(f"Unexpected SQL: {text}")

    def rollback(self):
        self.rollback_count += 1

    def close(self):
        self.closed = True


@pytest.fixture
def reader():
    target = {
        "host": "127.0.0.1",
        "port": 5432,
        "database": "test_issue224",
        "schema": "audit_fixture",
        "user": "fixture_reader",
    }
    connection = FakeConnection()
    connect_calls = []

    def connect(**kwargs):
        connect_calls.append(kwargs)
        return connection

    return target, connection, connect, connect_calls


def test_readonly_precedes_data_read_and_client_is_closed(reader):
    target, connection, connect, calls = reader

    records, receipt = audit.read_postgres_metadata(
        target, password="fixture-only", connect=connect
    )

    statements = [text for text, _ in connection.calls]
    assert statements[0] == (
        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
    )
    assert statements[1] == "SHOW transaction_read_only"
    assert statements[2] == "SHOW transaction_isolation"

    assets_position = next(
        index for index, text in enumerate(statements)
        if text.startswith("SELECT *")
    )
    assert assets_position > 2
    assert '"audit_fixture"."assets"' in statements[assets_position]
    assert connection.calls[assets_position][1] == (10001,)

    assert all(
        text.startswith(("SET TRANSACTION", "SHOW ", "SET LOCAL", "SELECT "))
        for text in statements
    )
    assert records[0]["category"] is None
    assert records[1]["category"] == ""
    assert records[0]["tags"] == []
    assert receipt["transaction_read_only"] is True
    assert receipt["candidate_reconciliation"] == "not_run"
    assert "password" not in receipt
    assert calls[0]["dbname"] == "test_issue224"
    assert connection.rollback_count == 1
    assert connection.closed is True


@pytest.mark.parametrize(
    "field,value",
    [
        ("host", "remote.example"),
        ("database", "semantic_search"),
        ("schema", "public"),
        ("schema", "x; DROP TABLE assets"),
        ("port", True),
    ],
)
def test_unapproved_target_is_rejected_before_connect(reader, field, value):
    target, _, connect, calls = reader
    target[field] = value

    with pytest.raises(audit.ReferenceError):
        audit.read_postgres_metadata(target, connect=connect)

    assert calls == []


@pytest.mark.parametrize(
    "attribute,value",
    [
        ("readonly", "off"),
        ("isolation", "read committed"),
        ("database", "different_database"),
        ("table_exists", False),
    ],
)
def test_failed_preconditions_stop_before_assets_select(
    reader, attribute, value
):
    target, connection, connect, _ = reader
    setattr(connection, attribute, value)

    with pytest.raises(audit.PostgresReadError):
        audit.read_postgres_metadata(target, connect=connect)

    assert not any(
        text.startswith("SELECT *") for text, _ in connection.calls
    )
    assert connection.rollback_count == 1
    assert connection.closed is True


def test_database_failure_is_sanitized_and_connection_closed(reader):
    target, connection, connect, _ = reader
    connection.fail_assets = True

    with pytest.raises(audit.PostgresReadError) as error:
        audit.read_postgres_metadata(target, connect=connect)

    assert "secret-password" not in str(error.value)
    assert "SQL details" not in str(error.value)
    assert connection.rollback_count == 1
    assert connection.closed is True


def test_excess_rows_are_not_reported_as_complete(reader):
    target, connection, connect, _ = reader

    with pytest.raises(audit.PostgresReadError, match="row limit"):
        audit.read_postgres_metadata(
            target, connect=connect, max_rows=1
        )

    assert connection.rollback_count == 1
    assert connection.closed is True

def reference_records():
    return [
        {
            "asset_id": "asset_001",
            "source": "fixture",
            "source_id": "source_001",
            "category": None,
            "tags": [],
        },
        {
            "asset_id": "asset_002",
            "source": "fixture",
            "source_id": "source_002",
            "category": "",
            "tags": ["wood"],
        },
    ]


COMPARE_FIELDS = ("source", "source_id", "category", "tags")


def test_receipt_has_ordered_utc_timestamps_and_actual_identity(reader):
    from datetime import datetime, timedelta

    target, connection, connect, _ = reader

    _, receipt = audit.read_postgres_metadata(target, connect=connect)

    started = datetime.fromisoformat(receipt["read_started_at_utc"])
    completed = datetime.fromisoformat(receipt["read_completed_at_utc"])

    assert started.utcoffset() == timedelta(0)
    assert completed.utcoffset() == timedelta(0)
    assert started <= completed
    assert receipt["database"] == connection.database
    assert receipt["connected_user"] == "fixture_reader"
    assert receipt["server_version"] == "fixture-version"
    assert receipt["schema"] == "audit_fixture"
    assert receipt["target_host"] == target["host"]
    assert receipt["target_port"] == target["port"]
    assert receipt["candidate_reconciliation"] == "not_run"


def test_fake_database_read_then_metadata_comparison_passes(reader):
    target, connection, connect, _ = reader

    rows, receipt = audit.read_postgres_metadata(target, connect=connect)
    comparison = audit.compare_metadata(
        reference_records(),
        rows,
        fields=COMPARE_FIELDS,
        outside_policy="report",
    )

    assert receipt["status"] == "database_read_completed"
    assert comparison["status"] == "passed"
    assert comparison["matched_candidate_ids"] == 2
    assert comparison["metadata_mismatches"] == []
    assert connection.closed is True


def test_successful_read_does_not_hide_metadata_mismatch(reader):
    target, connection, connect, _ = reader
    connection.rows[0] = (
        "asset_001", "fixture", "source_001", "", []
    )

    rows, receipt = audit.read_postgres_metadata(target, connect=connect)
    comparison = audit.compare_metadata(
        reference_records(),
        rows,
        fields=COMPARE_FIELDS,
        outside_policy="report",
    )

    assert receipt["status"] == "database_read_completed"
    assert comparison["status"] == "failed"
    assert comparison["metadata_mismatches"] == [{
        "asset_id": "asset_001",
        "field": "category",
        "expected_present": True,
        "actual_present": True,
        "expected": None,
        "actual": "",
    }]


@pytest.mark.parametrize(
    "policy,expected_status",
    [("report", "passed"), ("fail", "failed")],
)
def test_fake_read_respects_outside_candidate_policy(
    reader, policy, expected_status
):
    target, connection, connect, _ = reader
    connection.rows.append(
        ("asset_outside", "fixture", "source_outside", None, [])
    )

    rows, _ = audit.read_postgres_metadata(target, connect=connect)
    comparison = audit.compare_metadata(
        reference_records(),
        rows,
        fields=COMPARE_FIELDS,
        outside_policy=policy,
    )

    assert comparison["status"] == expected_status
    assert comparison["matched_candidate_ids"] == 2
    assert comparison["missing_ids"] == []
    assert comparison["out_of_scope_ids"] == ["asset_outside"]