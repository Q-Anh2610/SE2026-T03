"""Verify the opt-in C5 Vietnamese search path on a real local test stack."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import psycopg
from psycopg.rows import dict_row


MODEL = "openai/clip-vit-base-patch32@3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
TRANSLATOR = "Helsinki-NLP/opus-mt-vi-en"
REVISION = "c8d2853e77f5fae31124d993e0b35176b1c8914e"
INDEX = "issue218-home-interior-1000-v1-clip-v1"
SNAPSHOT = "home-interior-1000-v1-sha256:7aae62dd8ccc581c30eb0e33d5452977cfa0e7d35672e2c84371faf22bbd8d73"
CANDIDATES_SHA = "8a2adfb095723b02809d22d76b2cc0731f9235e9de476890952738780215ea64"
BASE_CONFIG = "clip-text-exact-all-filtered-v1-k200"
OPT_IN_CONFIG = BASE_CONFIG + "+issue240-vi-query-v1-8b32593b9a0cd145984bae7c370b526f5298133273f849b93243b18099b88c89"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify_event(db, response, ids):
    event_id = UUID(response["search_event_id"])
    with db.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            "SELECT query_type, query_text, result_asset_ids, retrieval_provenance, "
            "model_version, index_version, config_version FROM search_events WHERE search_event_id = %s",
            (event_id,),
        )
        event = cursor.fetchone()
    check(event is not None, "HTTP event is missing from PostgreSQL")
    check(event["query_type"] == "text" and event["query_text"] == response["query"], "PostgreSQL query mismatch")
    check(event["result_asset_ids"] == ids, "PostgreSQL page differs from HTTP page")
    for key in ("model_version", "index_version", "config_version"):
        check(event[key] == response["versions"][key], f"PostgreSQL {key} mismatch")
    if response.get("query_processing") is not None:
        check(event["retrieval_provenance"]["query_processing"] == response["query_processing"],
              "PostgreSQL translation provenance differs from HTTP")
    return str(event_id)


def smoke(client, db, candidates, enabled):
    config = OPT_IN_CONFIG if enabled else BASE_CONFIG
    expected = {"model_version": MODEL, "index_version": INDEX, "dataset_snapshot": SNAPSHOT, "config_version": config}
    vi, en = "ghế gỗ hiện đại", "a modern wooden chair"
    cases = [
        ("vi-first", vi, "vi", {}, 1),
        ("vi-second-page", vi, "vi", {}, 2),
        ("en-passthrough", en, "en", {}, 1),
        ("vi-empty-filter", vi, "vi", {"category": "__issue245_missing__"}, 1),
    ]
    evidence = []
    for name, query, lang, filters, page in cases:
        payload = {"query": query, "query_language": lang, "filters": filters, "page": page, "limit": 5}
        response = client.post("/api/v1/search/text", json=payload)
        check(response.status_code == 200, f"{name}: HTTP {response.status_code}")
        body = response.json()
        check(body["mock"] is False and body["versions"] == expected and body["query"] == query,
              f"{name}: incorrect versions, mock state or query echo")
        ids = [row["asset"]["asset_id"] for row in body["results"]]
        check(len(ids) == len(set(ids)) and set(ids) <= candidates, f"{name}: invalid candidate IDs")
        check(body["pagination"]["page"] == page and body["pagination"]["limit"] == 5,
              f"{name}: pagination mismatch")
        check(bool(ids) != bool(filters), f"{name}: unexpected empty or nonempty page")
        processing = body.get("query_processing")
        if enabled:
            check(processing is not None, f"{name}: missing translation provenance")
            check(processing["original_query"] == query and processing["input_language"] == lang,
                  f"{name}: unexpected input provenance")
            check(processing["retrieval_language"] == "en", f"{name}: unexpected retrieval language")
            if lang == "vi":
                check(processing["mode"] == "translated" and processing["retrieval_query"].strip() != query
                      and bool(processing["retrieval_query"].strip()), f"{name}: translation was not applied")
                check(processing["translator_model"] == TRANSLATOR and processing["translator_revision"] == REVISION,
                      f"{name}: unexpected translator identity")
                if name == "vi-second-page":
                    check(processing["cache_hit"] is True, "The repeated query did not use its cached translation")
            else:
                check(processing["mode"] == "english_passthrough" and processing["retrieval_query"] == query,
                      "English query did not pass through unchanged")
        else:
            check(processing is None or processing["mode"] == "disabled", "Translation active on baseline")
        evidence.append({"case": name, "ids": ids, "event_id": verify_event(db, body, ids), "response": body})
    check(not set(evidence[0]["ids"]).intersection(evidence[1]["ids"]), "Results overlap across pages")
    check(len({row["event_id"] for row in evidence}) == len(evidence), "Duplicate search events")
    return evidence, expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:18705")
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("baseline", "translated"), required=True)
    args = parser.parse_args()
    url = urlsplit(args.origin)
    check(url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost") and not url.username
          and not url.password and not url.path and not url.query and not url.fragment, "Use a local API origin")
    candidate_bytes = args.candidates.read_bytes()
    check(hashlib.sha256(candidate_bytes).hexdigest() == CANDIDATES_SHA, "Candidate file checksum mismatch")
    candidates = set(candidate_bytes.decode("utf-8").splitlines())
    check(len(candidates) == 1000, "Expected exactly 1,000 candidate IDs")
    dsn = os.environ.get("ISSUE245_DATABASE_URL")
    check(bool(dsn), "Set ISSUE245_DATABASE_URL for the isolated PostgreSQL test schema")
    with httpx.Client(base_url=args.origin, timeout=30, trust_env=False) as client, psycopg.connect(dsn) as db:
        db.execute("SET TRANSACTION READ ONLY")
        evidence, versions = smoke(client, db, candidates, args.mode == "translated")
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"mode": args.mode, "versions": versions, "cases": evidence}, stream, ensure_ascii=False, indent=2)
    print(f"{args.mode}: {len(evidence)} HTTP cases and PostgreSQL events verified.")


if __name__ == "__main__":
    main()
