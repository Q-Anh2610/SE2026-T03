"""Issue #224 reference preflight and injected audit readers.

Importing this module performs no PostgreSQL or Qdrant access.
The CLI validates reference inputs only.
Database/index readers must be called explicitly.
"""

import hashlib
import json
from pathlib import Path


class ReferenceError(ValueError):
    """Reference input does not satisfy the audit contract."""


class PostgresReadError(RuntimeError):
    """Safe PostgreSQL audit error."""


class QdrantReadError(RuntimeError):
    """Safe error while reading Qdrant audit inputs."""


def checked_bytes(path, expected_sha256):
    path = Path(path)
    if not isinstance(expected_sha256, str) or len(expected_sha256) != 64:
        raise ReferenceError("Expected SHA-256 must contain 64 hex characters.")
    try:
        int(expected_sha256, 16)
    except ValueError as exc:
        raise ReferenceError("Expected SHA-256 is not hexadecimal.") from exc

    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    if actual != expected_sha256.lower():
        raise ReferenceError(f"SHA-256 mismatch: {path.name}")
    return raw


def identifier(value, field):
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or any(char.isspace() for char in value)
    ):
        raise ReferenceError(f"Invalid {field}.")
    return value


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReferenceError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_reference(
    assets_path,
    ids_path,
    *,
    assets_sha256,
    ids_sha256,
    expected_count=1000,
):
    """Return source records and a receipt without normalizing metadata."""
    if type(expected_count) is not int or expected_count < 1:
        raise ReferenceError("expected_count must be a positive integer.")

    assets_raw = checked_bytes(assets_path, assets_sha256)
    ids_raw = checked_bytes(ids_path, ids_sha256)

    if assets_raw.startswith(b"\xef\xbb\xbf"):
        raise ReferenceError("assets.json must not contain a UTF-8 BOM.")
    if ids_raw.startswith(b"\xef\xbb\xbf"):
        raise ReferenceError("candidate-ids.txt must not contain a UTF-8 BOM.")
    if b"\r" in assets_raw or b"\r" in ids_raw:
        raise ReferenceError("Reference files must use LF.")
    if not assets_raw.endswith(b"\n") or not ids_raw.endswith(b"\n"):
        raise ReferenceError("Reference files must end with LF.")

    try:
        records = json.loads(
            assets_raw.decode("utf-8"),
            object_pairs_hook=reject_duplicate_keys,
        )
        ids = ids_raw.decode("utf-8").splitlines()
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReferenceError("Reference file is not valid UTF-8/JSON.") from exc

    if not isinstance(records, list) or len(records) != expected_count:
        raise ReferenceError("Unexpected reference record count.")

    record_ids = []
    source_pairs = []
    for record in records:
        if not isinstance(record, dict):
            raise ReferenceError("Every reference record must be an object.")
        record_ids.append(identifier(record.get("asset_id"), "asset_id"))
        source_pairs.append((
            identifier(record.get("source"), "source"),
            identifier(record.get("source_id"), "source_id"),
        ))

    if len(set(record_ids)) != expected_count:
        raise ReferenceError("Duplicate reference asset IDs.")
    if len(set(source_pairs)) != expected_count:
        raise ReferenceError("Duplicate reference source/source_id pairs.")
    if record_ids != sorted(record_ids):
        raise ReferenceError("Reference records must be sorted by asset_id.")

    for asset_id in ids:
        identifier(asset_id, "candidate ID")
    if len(ids) != expected_count or len(set(ids)) != expected_count:
        raise ReferenceError("Unexpected or duplicate candidate IDs.")
    if ids != record_ids:
        raise ReferenceError(
            "Candidate IDs or their order do not match assets.json."
        )

    receipt = {
        "status": "reference_validated",
        "record_count": len(records),
        "unique_asset_ids": len(set(record_ids)),
        "unique_source_pairs": len(set(source_pairs)),
        "assets_sha256": hashlib.sha256(assets_raw).hexdigest(),
        "candidate_ids_sha256": hashlib.sha256(ids_raw).hexdigest(),
        "metadata_normalized": False,
        "database": "not_run",
        "qdrant": "not_run",
    }
    return records, receipt


def exact_equal(expected, actual):
    """Compare recursively, preserving types and list order."""
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return (
            expected.keys() == actual.keys()
            and all(
                exact_equal(expected[key], actual[key])
                for key in expected
            )
        )
    if isinstance(expected, list):
        return (
            len(expected) == len(actual)
            and all(
                exact_equal(left, right)
                for left, right in zip(expected, actual)
            )
        )
    return expected == actual


def valid_identifier(value):
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and not any(char.isspace() for char in value)
    )


def compare_metadata(expected, actual, *, fields, outside_policy="fail"):
    """Compare candidate metadata without normalizing or mutating inputs.

    report: outside IDs are reported without failing on that reason alone.
    fail: outside IDs also fail the comparison.

    Source-pair checks apply to unique candidate records.
    Invalid or duplicate actual asset IDs always fail.
    """
    if outside_policy not in {"report", "fail"}:
        raise ReferenceError("Invalid outside_policy.")
    if (
        not isinstance(fields, (list, tuple))
        or not fields
        or any(not isinstance(field, str) or not field for field in fields)
        or len(set(fields)) != len(fields)
        or "asset_id" in fields
    ):
        raise ReferenceError(
            "Pass unique metadata fields; asset_id is the key."
        )
    if not isinstance(expected, list) or not expected:
        raise ReferenceError("Expected records must be a nonempty list.")
    if not isinstance(actual, list):
        raise ReferenceError("Actual records must be a list.")

    reference = {}
    expected_pairs = set()

    for record in expected:
        if not isinstance(record, dict):
            raise ReferenceError("Expected record must be an object.")

        asset_id = record.get("asset_id")
        if not valid_identifier(asset_id):
            raise ReferenceError("Invalid expected asset_id.")
        if asset_id in reference:
            raise ReferenceError("Duplicate expected asset_id.")

        source = record.get("source")
        source_id = record.get("source_id")
        if not valid_identifier(source) or not valid_identifier(source_id):
            raise ReferenceError("Invalid expected source/source_id.")

        pair = (source, source_id)
        if pair in expected_pairs:
            raise ReferenceError("Duplicate expected source/source_id.")

        expected_pairs.add(pair)
        reference[asset_id] = record

    groups = {}
    invalid_records = []

    for position, record in enumerate(actual):
        if not isinstance(record, dict):
            invalid_records.append({
                "position": position,
                "reason": "not_object",
            })
            continue

        asset_id = record.get("asset_id")
        if not valid_identifier(asset_id):
            invalid_records.append({
                "position": position,
                "reason": "invalid_asset_id",
            })
            continue

        groups.setdefault(asset_id, []).append(record)

    missing = sorted(set(reference) - set(groups))
    outside = sorted(set(groups) - set(reference))
    duplicates = sorted(
        asset_id
        for asset_id, rows in groups.items()
        if len(rows) > 1
    )

    mismatches = []
    skipped_duplicate_ids = []
    source_pair_groups = {}
    invalid_source_pairs = []

    for asset_id in sorted(set(reference) & set(groups)):
        rows = groups[asset_id]
        if len(rows) != 1:
            skipped_duplicate_ids.append(asset_id)
            continue

        before, after = reference[asset_id], rows[0]

        for field in fields:
            expected_present = field in before
            actual_present = field in after

            if (
                expected_present != actual_present
                or (
                    expected_present
                    and not exact_equal(before[field], after[field])
                )
            ):
                mismatches.append({
                    "asset_id": asset_id,
                    "field": field,
                    "expected_present": expected_present,
                    "actual_present": actual_present,
                    "expected": before.get(field),
                    "actual": after.get(field),
                })

        source = after.get("source")
        source_id = after.get("source_id")
        if not valid_identifier(source) or not valid_identifier(source_id):
            invalid_source_pairs.append(asset_id)
        else:
            source_pair_groups.setdefault(
                (source, source_id), []
            ).append(asset_id)

    duplicate_source_pairs = [
        {
            "source": source,
            "source_id": source_id,
            "asset_ids": sorted(asset_ids),
        }
        for (source, source_id), asset_ids
        in sorted(source_pair_groups.items())
        if len(asset_ids) > 1
    ]

    failed = bool(
        missing
        or duplicates
        or invalid_records
        or mismatches
        or invalid_source_pairs
        or duplicate_source_pairs
        or (outside and outside_policy == "fail")
    )

    return {
        "status": "failed" if failed else "passed",
        "expected_count": len(reference),
        "actual_record_count": len(actual),
        "unique_valid_actual_ids": len(groups),
        "matched_candidate_ids": len(set(reference) & set(groups)),
        "metadata_compared_candidate_count": (
            len(set(reference) & set(groups))
            - len(skipped_duplicate_ids)
        ),
        "outside_policy": outside_policy,
        "compared_fields": list(fields),
        "missing_ids": missing,
        "out_of_scope_ids": outside,
        "duplicate_ids": duplicates,
        "invalid_records": invalid_records,
        "invalid_source_pair_ids": invalid_source_pairs,
        "duplicate_source_pairs": duplicate_source_pairs,
        "metadata_comparison_skipped_duplicate_ids": skipped_duplicate_ids,
        "metadata_mismatches": mismatches,
    }


def validate_reference_metadata(records):
    """Validate 18 fields without accepting silent normalization."""
    import copy

    from backend.app.ingestion.source_adapter import (
        SRS_18_FIELDS,
        SourceAdapter,
    )

    if not isinstance(records, list) or not records:
        raise ReferenceError(
            "Reference metadata must be a nonempty list."
        )

    schema_fields = set(SRS_18_FIELDS)
    field_errors = []

    for position, record in enumerate(records):
        if not isinstance(record, dict):
            field_errors.append({
                "position": position,
                "reason": "not_object",
            })
            continue

        missing = sorted(schema_fields - set(record))
        extra = sorted(set(record) - schema_fields)
        if missing or extra:
            field_errors.append({
                "position": position,
                "asset_id": record.get("asset_id"),
                "missing_fields": missing,
                "extra_fields": extra,
            })

    working = copy.deepcopy(records)
    valid, invalid = SourceAdapter("").normalize_and_validate(working)

    normalization_changes = []
    valid_position = 0
    invalid_positions = {item["index"] for item in invalid}

    for position, original in enumerate(records):
        if position in invalid_positions:
            continue

        normalized = valid[valid_position]
        valid_position += 1

        if not isinstance(original, dict):
            continue

        for field in SRS_18_FIELDS:
            if field not in original:
                continue
            if not exact_equal(original[field], normalized[field]):
                normalization_changes.append({
                    "position": position,
                    "asset_id": original.get("asset_id"),
                    "field": field,
                    "source": original[field],
                    "normalized": normalized[field],
                })

    invalid_records = [
        {
            "position": item["index"],
            "asset_id": item.get("asset_id"),
            "errors": item["errors"],
        }
        for item in invalid
    ]

    failed = bool(
        field_errors or invalid_records or normalization_changes
    )

    return {
        "status": "failed" if failed else "passed",
        "record_count": len(records),
        "adapter_valid_count": len(valid),
        "adapter_invalid_count": len(invalid),
        "field_errors": field_errors,
        "invalid_records": invalid_records,
        "normalization_changes": normalization_changes,
        "source_records_replaced": False,
    }


def read_postgres_metadata(
    target,
    *,
    password=None,
    connect=None,
    max_rows=10000,
):
    """Read an explicit local test DB using a read-only transaction."""
    import re
    from contextlib import closing
    from datetime import datetime, timezone

    import psycopg
    from psycopg import sql

    if not isinstance(target, dict):
        raise ReferenceError("PostgreSQL target must be an object.")

    required = {"host", "port", "database", "schema", "user"}
    if set(target) != required:
        raise ReferenceError(
            "Unexpected or missing PostgreSQL target fields."
        )

    if target["host"] not in {"127.0.0.1", "localhost", "::1"}:
        raise ReferenceError(
            "Only a local PostgreSQL target is permitted."
        )
    if (
        type(target["port"]) is not int
        or not 1 <= target["port"] <= 65535
    ):
        raise ReferenceError("Invalid PostgreSQL port.")

    database = target["database"]
    schema = target["schema"]
    user = target["user"]

    if (
        not isinstance(database, str)
        or not re.fullmatch(r"test_[A-Za-z0-9_]+", database)
    ):
        raise ReferenceError("An explicit test_ database is required.")
    if (
        not isinstance(schema, str)
        or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", schema)
        or schema in {"public", "information_schema"}
        or schema.startswith("pg_")
    ):
        raise ReferenceError("An explicit isolated schema is required.")
    if not isinstance(user, str) or not user.strip():
        raise ReferenceError("PostgreSQL user is required.")
    if type(max_rows) is not int or max_rows < 1:
        raise ReferenceError("max_rows must be a positive integer.")

    connector = psycopg.connect if connect is None else connect
    read_started_at = datetime.now(timezone.utc)

    try:
        with closing(connector(
            host=target["host"],
            port=target["port"],
            dbname=database,
            user=user,
            password=password,
            connect_timeout=5,
        )) as connection:
            try:
                connection.execute(
                    "SET TRANSACTION ISOLATION LEVEL "
                    "REPEATABLE READ, READ ONLY"
                )

                readonly = connection.execute(
                    "SHOW transaction_read_only"
                ).fetchone()
                if readonly is None or readonly[0] != "on":
                    raise PostgresReadError(
                        "PostgreSQL transaction is not read-only."
                    )

                isolation = connection.execute(
                    "SHOW transaction_isolation"
                ).fetchone()
                if (
                    isolation is None
                    or isolation[0] != "repeatable read"
                ):
                    raise PostgresReadError(
                        "Unexpected PostgreSQL transaction isolation."
                    )

                connection.execute(
                    "SET LOCAL statement_timeout = '30s'"
                )

                identity = connection.execute(
                    "SELECT current_database(), current_user, "
                    "current_setting('server_version')"
                ).fetchone()
                if identity is None or identity[0] != database:
                    raise PostgresReadError(
                        "Connected database does not match "
                        "the configured target."
                    )

                exists = connection.execute(
                    "SELECT EXISTS (SELECT 1 "
                    "FROM information_schema.tables "
                    "WHERE table_schema = %s AND table_name = %s)",
                    (schema, "assets"),
                ).fetchone()
                if exists is None or exists[0] is not True:
                    raise PostgresReadError(
                        "Configured assets table is unavailable."
                    )

                statement = sql.SQL(
                    "SELECT * FROM {}.{} ORDER BY {} LIMIT %s"
                ).format(
                    sql.Identifier(schema),
                    sql.Identifier("assets"),
                    sql.Identifier("asset_id"),
                )

                cursor = connection.execute(
                    statement, (max_rows + 1,)
                )
                columns = [
                    column.name for column in cursor.description
                ]

                if (
                    "asset_id" not in columns
                    or len(set(columns)) != len(columns)
                ):
                    raise PostgresReadError(
                        "Unexpected assets result columns."
                    )

                values = cursor.fetchall()
                if len(values) > max_rows:
                    raise PostgresReadError(
                        "PostgreSQL row limit exceeded; "
                        "no complete audit claimed."
                    )

                records = [
                    dict(zip(columns, row)) for row in values
                ]
                read_completed_at = datetime.now(timezone.utc)

                receipt = {
                    "status": "database_read_completed",
                    "database": identity[0],
                    "schema": schema,
                    "connected_user": identity[1],
                    "server_version": identity[2],
                    "transaction_read_only": True,
                    "transaction_isolation": isolation[0],
                    "statement_timeout": "30s",
                    "record_count": len(records),
                    "max_rows": max_rows,
                    "candidate_reconciliation": "not_run",
                    "business_database_sync": "not_verified",
                    "read_started_at_utc": (
                        read_started_at.isoformat()
                    ),
                    "read_completed_at_utc": (
                        read_completed_at.isoformat()
                    ),
                    "target_host": target["host"],
                    "target_port": target["port"],
                    "identity_basis": (
                        "current_database/current_user/server_version "
                        "queried inside the read-only transaction"
                    ),
                }
                return records, receipt
            finally:
                connection.rollback()

    except PostgresReadError:
        raise
    except Exception:
        raise PostgresReadError(
            "PostgreSQL read failed; inspect the local "
            "connection and target."
        ) from None


def read_qdrant_metadata(
    *,
    client_factory,
    collection,
    vector_name,
    dimension,
    distance,
    expected_point_ids,
    expected_payload_versions,
    max_points=1000,
    page_size=256,
):
    """Read payload/config through an injected client factory.

    Does not verify input manifests, E5 corpus, or vector normalization.
    No storage path or live connection is selected by this function.
    """
    if not callable(client_factory):
        raise ReferenceError(
            "An explicit client factory is required."
        )
    if not isinstance(collection, str) or not collection.strip():
        raise ReferenceError("Collection is required.")
    if not isinstance(vector_name, str) or not vector_name.strip():
        raise ReferenceError("Named vector is required.")
    if type(dimension) is not int or dimension < 1:
        raise ReferenceError("Invalid vector dimension.")
    if distance not in {"Cosine", "Dot", "Euclid", "Manhattan"}:
        raise ReferenceError("Unsupported expected distance.")
    if (
        type(max_points) is not int
        or max_points < 1
        or type(page_size) is not int
        or page_size < 1
    ):
        raise ReferenceError("Invalid read limits.")

    if (
        not isinstance(expected_point_ids, dict)
        or not expected_point_ids
        or not all(
            valid_identifier(asset_id)
            and isinstance(point_id, str)
            and point_id
            for asset_id, point_id in expected_point_ids.items()
        )
        or len(set(expected_point_ids.values()))
        != len(expected_point_ids)
        or len(expected_point_ids) > max_points
    ):
        raise ReferenceError("Invalid expected point-ID mapping.")

    if (
        not isinstance(expected_payload_versions, dict)
        or not {"model_version", "index_version"}
        <= set(expected_payload_versions)
    ):
        raise ReferenceError(
            "Explicit expected payload versions are required."
        )

    client = None
    records = []
    mapping_errors = []
    version_errors = []
    point_ids_seen = set()
    offsets_seen = set()

    try:
        client = client_factory()
        info = client.get_collection(collection)
        vectors = info.config.params.vectors

        actual_vector = (
            vectors.get(vector_name)
            if isinstance(vectors, dict)
            else None
        )
        actual_distance = (
            getattr(
                actual_vector.distance,
                "value",
                actual_vector.distance,
            )
            if actual_vector is not None
            else None
        )

        vector_ok = (
            isinstance(vectors, dict)
            and set(vectors) == {vector_name}
            and actual_vector is not None
            and actual_vector.size == dimension
            and actual_distance == distance
        )

        if not vector_ok:
            raise QdrantReadError(
                "Qdrant vector configuration mismatch."
            )

        actual_count = client.count(
            collection, exact=True
        ).count
        if (
            type(actual_count) is not int
            or not 0 <= actual_count <= max_points
        ):
            raise QdrantReadError(
                "Unexpected Qdrant point count."
            )

        offset = None
        while True:
            points, next_offset = client.scroll(
                collection,
                offset=offset,
                limit=page_size,
                with_payload=True,
                with_vectors=False,
            )

            for point in points:
                payload = point.payload
                if not isinstance(payload, dict):
                    raise QdrantReadError(
                        "Point payload must be an object."
                    )

                point_id = str(point.id)
                asset_id = payload.get("asset_id")

                if point_id in point_ids_seen:
                    mapping_errors.append({
                        "asset_id": asset_id,
                        "reason": "duplicate_point_id",
                    })
                point_ids_seen.add(point_id)

                if (
                    not valid_identifier(asset_id)
                    or expected_point_ids.get(asset_id) != point_id
                ):
                    mapping_errors.append({
                        "asset_id": asset_id,
                        "point_id": point_id,
                        "reason": "point_id_mapping_mismatch",
                    })

                for field, expected in expected_payload_versions.items():
                    if (
                        field not in payload
                        or not exact_equal(expected, payload[field])
                    ):
                        version_errors.append({
                            "asset_id": asset_id,
                            "field": field,
                            "expected_present": True,
                            "actual_present": field in payload,
                            "expected": expected,
                            "actual": payload.get(field),
                        })

                records.append(dict(payload))

            if len(records) > max_points:
                raise QdrantReadError(
                    "Qdrant scan exceeded the point limit."
                )

            if next_offset is None:
                break

            marker = str(next_offset)
            if not points or marker in offsets_seen:
                raise QdrantReadError(
                    "Invalid or repeated Qdrant scroll offset."
                )

            offsets_seen.add(marker)
            offset = next_offset

        actual_asset_ids = [
            row.get("asset_id")
            for row in records
            if valid_identifier(row.get("asset_id"))
        ]
        candidate_ok = (
            actual_count == len(records) == len(expected_point_ids)
            and len(set(actual_asset_ids)) == len(expected_point_ids)
            and set(actual_asset_ids) == set(expected_point_ids)
        )

        receipt = {
            "status": "index_read_completed",
            "collection": collection,
            "vector_name": vector_name,
            "dimension": actual_vector.size,
            "distance": actual_distance,
            "exact_point_count": actual_count,
            "scanned_point_count": len(records),
            "candidate_reconciliation": "not_run",
            "vectors_loaded": False,
            "normalization_verified": False,
        }
        checks = {
            "vector_config": {"status": "passed"},
            "point_id_mapping": {
                "status": "failed" if mapping_errors else "passed",
                "errors": mapping_errors,
            },
            "payload_versions": {
                "status": "failed" if version_errors else "passed",
                "errors": version_errors,
            },
            "candidate_ids": {
                "status": "passed" if candidate_ok else "failed",
            },
        }
        return records, receipt, checks

    except QdrantReadError:
        raise
    except Exception:
        raise QdrantReadError(
            "Qdrant read could not complete; "
            "inspect the local client/input."
        ) from None
    finally:
        if client is not None:
            client.close()


def build_offline_report(
    reference,
    *,
    database=None,
    indexes=None,
    fields_by_source,
    outside_policy_by_source,
):
    """Compose fixture evidence only; performs no DB/index I/O.

    Each bundle contains records and receipt.
    Index bundles additionally contain per-check status objects.
    This is not an integrated-audit entrypoint.
    """
    import copy
    from datetime import datetime, timezone

    sources = {"postgresql", "clip", "e5"}
    if (
        not isinstance(fields_by_source, dict)
        or set(fields_by_source) != sources
        or not isinstance(outside_policy_by_source, dict)
        or set(outside_policy_by_source) != sources
    ):
        raise ReferenceError(
            "Explicit field/policy configuration is required."
        )

    for source in sources:
        fields = fields_by_source[source]
        if (
            not isinstance(fields, (list, tuple))
            or not fields
            or any(
                not isinstance(field, str) or not field
                for field in fields
            )
            or len(set(fields)) != len(fields)
            or "asset_id" in fields
        ):
            raise ReferenceError(
                f"Invalid metadata fields for {source}."
            )
        if outside_policy_by_source[source] not in {"report", "fail"}:
            raise ReferenceError(
                f"Invalid outside policy for {source}."
            )

    if (
        outside_policy_by_source["clip"] != "fail"
        or outside_policy_by_source["e5"] != "fail"
    ):
        raise ReferenceError(
            "Dedicated indexes require outside_policy=fail."
        )

    if indexes is None:
        indexes = {}
    if (
        not isinstance(indexes, dict)
        or set(indexes) - {"clip", "e5"}
    ):
        raise ReferenceError("Unexpected index inputs.")

    reference_validation = validate_reference_metadata(reference)

    report = {
        "issue": 224,
        "mode": "offline_fixture",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "blocked",
        "reference_validation": reference_validation,
        "sources": {},
        "blocked_reasons": [],
        "failed_reasons": [],
        "integrated_audit_performed": False,
        "evaluation_gate_open": False,
    }

    if reference_validation["status"] != "passed":
        report["failed_reasons"].append(
            "reference_metadata_invalid"
        )

    bundles = {
        "postgresql": database,
        "clip": indexes.get("clip"),
        "e5": indexes.get("e5"),
    }

    for source in ("postgresql", "clip", "e5"):
        bundle = bundles[source]

        if bundle is None:
            report["sources"][source] = {"status": "not_run"}
            report["blocked_reasons"].append(
                f"{source}:missing_input"
            )
            continue

        if (
            not isinstance(bundle, dict)
            or not isinstance(bundle.get("records"), list)
            or not isinstance(bundle.get("receipt"), dict)
        ):
            report["sources"][source] = {"status": "blocked"}
            report["blocked_reasons"].append(
                f"{source}:incomplete_bundle"
            )
            continue

        receipt = bundle["receipt"]
        expected_status = (
            "database_read_completed"
            if source == "postgresql"
            else "index_read_completed"
        )
        if receipt.get("status") != expected_status:
            report["sources"][source] = {"status": "blocked"}
            report["blocked_reasons"].append(
                f"{source}:read_not_completed"
            )
            continue

        result = {
            "status": "passed",
            "receipt": copy.deepcopy(receipt),
        }

        if source == "postgresql":
            if (
                receipt.get("transaction_read_only") is not True
                or receipt.get("transaction_isolation")
                != "repeatable read"
            ):
                result["status"] = "failed"
                report["failed_reasons"].append(
                    "postgresql:readonly_not_verified"
                )
        else:
            required_checks = [
                "snapshot",
                "index_manifest",
                "point_id_mapping",
                "vector_config",
                "payload_versions",
            ]
            if source == "e5":
                required_checks.append("corpus_provenance")

            checks = bundle.get("checks")
            result["checks"] = {}

            for check in required_checks:
                evidence = (
                    checks.get(check)
                    if isinstance(checks, dict)
                    else None
                )
                state = (
                    evidence.get("status")
                    if isinstance(evidence, dict)
                    else None
                )

                if state not in {"passed", "failed"}:
                    result["status"] = "blocked"
                    report["blocked_reasons"].append(
                        f"{source}:{check}:not_verified"
                    )
                else:
                    result["checks"][check] = copy.deepcopy(evidence)
                    if state == "failed":
                        if result["status"] != "blocked":
                            result["status"] = "failed"
                        report["failed_reasons"].append(
                            f"{source}:{check}:failed"
                        )

        if reference_validation["status"] == "passed":
            comparison = compare_metadata(
                reference,
                bundle["records"],
                fields=fields_by_source[source],
                outside_policy=outside_policy_by_source[source],
            )
            result["comparison"] = comparison

            if comparison["status"] != "passed":
                if result["status"] != "blocked":
                    result["status"] = "failed"
                report["failed_reasons"].append(
                    f"{source}:metadata_failed"
                )
        else:
            result["comparison"] = {"status": "not_run"}

        report["sources"][source] = result

    if report["blocked_reasons"]:
        report["status"] = "blocked"
    elif report["failed_reasons"]:
        report["status"] = "failed"
    else:
        report["status"] = "fixture_passed"

    return report


def preflight_main(argv=None):
    """Validate pinned reference and write a preflight report.

    Exit codes:
      0: reserved for a future complete integrated audit
      1: reference metadata validation failed
      2: blocked / incomplete input / invalid invocation

    This preflight never returns integrated-audit success.
    """
    import argparse
    from datetime import datetime, timezone
    import sys

    parser = argparse.ArgumentParser(
        description=(
            "Issue #224 reference-only preflight; "
            "no DB/index access."
        )
    )
    parser.add_argument(
        "--assets", type=Path, required=True
    )
    parser.add_argument(
        "--candidate-ids", type=Path, required=True
    )
    parser.add_argument(
        "--assets-sha256", required=True
    )
    parser.add_argument(
        "--ids-sha256", required=True
    )
    parser.add_argument(
        "--output", type=Path, required=True
    )
    args = parser.parse_args(argv)

    output = args.output.resolve()
    try:
        output.mkdir(parents=True, exist_ok=False)
    except OSError:
        print(
            "BLOCKED: output directory must be new and writable.",
            file=sys.stderr,
        )
        return 2

    repo = Path(__file__).resolve().parents[1]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    report = {
        "issue": 224,
        "mode": "reference_preflight",
        "status": "blocked",
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version.split()[0],
        "auditor_sha256": hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest(),
        "reference": {"status": "not_run"},
        "sources": {
            "postgresql": {"status": "not_run"},
            "clip": {"status": "not_run"},
            "e5": {"status": "not_run"},
        },
        "blocked_reasons": [
            "postgresql:not_read_or_verified",
            "clip:not_read_or_verified",
            "e5:not_read_or_verified",
        ],
        "errors": [],
        "integrated_audit_performed": False,
        "evaluation_gate_open": False,
    }
    exit_code = 2

    try:
        records, receipt = load_reference(
            args.assets,
            args.candidate_ids,
            assets_sha256=args.assets_sha256,
            ids_sha256=args.ids_sha256,
        )
        validation = validate_reference_metadata(records)
        report["reference"] = {
            "receipt": receipt,
            "metadata_validation": validation,
            "status": validation["status"],
        }

        if validation["status"] != "passed":
            report["status"] = "failed"
            exit_code = 1

    except ReferenceError as error:
        report["reference"] = {"status": "blocked"}
        report["errors"].append({
            "type": "ReferenceError",
            "message": str(error),
        })
        report["blocked_reasons"].append(
            "reference:input_contract_failed"
        )
    except OSError:
        report["reference"] = {"status": "blocked"}
        report["errors"].append({
            "type": "InputReadError",
            "message": "Reference input could not be read.",
        })
        report["blocked_reasons"].append(
            "reference:input_unavailable"
        )
    except Exception:
        report["reference"] = {"status": "blocked"}
        report["errors"].append({
            "type": "PreflightError",
            "message": (
                "Preflight could not complete; "
                "inspect the local environment."
            ),
        })
        report["blocked_reasons"].append(
            "reference:preflight_incomplete"
        )

    report["completed_at_utc"] = datetime.now(
        timezone.utc
    ).isoformat()
    report["exit_code"] = exit_code
    destination = output / "preflight.json"

    try:
        with destination.open("xb") as stream:
            stream.write(
                (
                    json.dumps(
                        report,
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n"
                ).encode("utf-8")
            )
    except OSError:
        print(
            "BLOCKED: preflight report could not be written.",
            file=sys.stderr,
        )
        return 2

    print("PREFLIGHT STATUS:", report["status"])
    print("Reference:", report["reference"]["status"])
    print("PostgreSQL / CLIP / E5: not_run")
    print("Report:", destination)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(preflight_main())