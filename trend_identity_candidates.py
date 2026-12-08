"""Conservative cross-language trend identity candidate mining.

Candidates are review suggestions only. Shared named-entity tokens do not prove
that two localized headlines describe the same event, topic, or propagation path.
No canonical identity is assigned by this module.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from itertools import combinations
from typing import Any

from hosted_intelligence import normalize_source_url

_ENTITY_TOKEN = re.compile(
    r"(?<![\w])(?:[A-Z]{2,}[A-Za-z0-9-]*|[A-Z][a-z][A-Za-z0-9-]{2,}|"
    r"[a-z][A-Z][A-Za-z0-9-]{2,}|[A-Za-z]+[0-9][A-Za-z0-9.-]*)(?![\w])"
)
_GENERIC_TOKENS = frozenset({
    "AI", "CEO", "CFO", "CTO", "GDP", "API", "USA", "US", "UK", "EU",
    "UN", "IPO", "ETF", "USD", "EUR", "FAQ", "DIY", "WWW", "HTTP", "HTTPS",
    "PDF", "TV", "PC", "IT", "VR", "AR", "MR", "COVID",
})


def extract_entity_anchors(topic: Any) -> tuple[str, ...]:
    """Extract explicit Latin-script names/models; never translate or fuzzy-match."""
    if not isinstance(topic, str):
        return ()
    found = {
        match.group(0).casefold()
        for match in _ENTITY_TOKEN.finditer(topic)
        if match.group(0).upper() not in _GENERIC_TOKENS
    }
    return tuple(sorted(found))


def build_cross_language_candidates(
    items: list[dict[str, Any]],
    market_languages: dict[str, str],
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Build pending review pairs from shared named entities across language markets."""
    if not isinstance(items, list) or not isinstance(market_languages, dict):
        return []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for raw in items:
        if not isinstance(raw, dict):
            continue
        region = str(raw.get("region") or "").strip().upper()
        language = str(market_languages.get(region) or "").strip().lower()
        topic = str(raw.get("topic") or "").strip()
        source_name = str(raw.get("source_name") or "").strip()
        if not region or not language or not topic or not source_name:
            continue
        url = normalize_source_url(raw.get("source_url"), 2048)
        if not url:
            continue
        anchors = extract_entity_anchors(topic)
        if not anchors:
            continue
        entry = {
            "region": region,
            "language": language,
            "topic": topic[:500],
            "source_name": source_name[:120],
            "source_url": url,
            "created_at": str(raw.get("created_at") or "")[:64] or None,
            "category": str(raw.get("matched_channel") or "")[:80],
        }
        for anchor in anchors:
            grouped.setdefault(anchor, []).append(entry)

    pair_groups: dict[str, dict[str, Any]] = {}
    for anchor, entries in grouped.items():
        unique = {}
        for entry in entries:
            key = (entry["region"], entry["language"], entry["topic"].casefold(), entry["source_name"])
            unique[key] = entry
        ordered = sorted(unique.values(), key=lambda x: (x["region"], x["source_name"], x["topic"].casefold()))
        for left, right in combinations(ordered, 2):
            if left["region"] == right["region"] or left["language"] == right["language"]:
                continue
            if left["category"] and right["category"] and left["category"] != right["category"]:
                continue
            evidence = sorted(
                [left, right],
                key=lambda x: (x["region"], x["language"], x["source_name"], x["topic"].casefold()),
            )
            fingerprint = json.dumps(
                evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
            )
            pair_groups.setdefault(fingerprint, {"evidence": evidence, "anchors": set()})["anchors"].add(anchor)

    candidates = []
    for fingerprint, group in pair_groups.items():
        evidence = group["evidence"]
        anchors = sorted(group["anchors"])
        candidate_id = "candidate:" + hashlib.sha256(
            (fingerprint + "|" + "|".join(anchors)).encode("utf-8")
        ).hexdigest()[:32]
        candidates.append({
            "candidate_id": candidate_id,
            "candidate_type": "shared_entity_across_languages",
            "candidate_status": "pending_human_review",
            "shared_entity_anchors": anchors,
            "market_count": len({item["region"] for item in evidence}),
            "language_count": len({item["language"] for item in evidence}),
            "regions": sorted({item["region"] for item in evidence}),
            "languages": sorted({item["language"] for item in evidence}),
            "evidence": evidence,
            "match_basis": "exact_shared_named_entity_token",
            "interpretation": (
                "검토 후보입니다. 공통 고유명사만으로 동일 트렌드·동일 사건·국가 간 전파가 "
                "입증되지는 않습니다. 원문 출처와 문맥을 사람이 확인해야 합니다."
            ),
            "canonical_topic_id": None,
            "canonical_topic_match_method": None,
        })
    return sorted(
        candidates,
        key=lambda item: (item["regions"], item["shared_entity_anchors"], item["candidate_id"]),
    )[:max(1, min(2000, int(limit)))]


def _ensure_candidate_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """CREATE TABLE IF NOT EXISTS trend_identity_candidates (
            candidate_id TEXT PRIMARY KEY,
            candidate_type TEXT NOT NULL,
            candidate_status TEXT NOT NULL,
            regions_json TEXT NOT NULL,
            languages_json TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            interpretation TEXT NOT NULL,
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            reviewer_id TEXT,
            review_note TEXT
        )"""
    )


def persist_identity_candidates(
    connection: sqlite3.Connection,
    candidates: list[dict[str, Any]],
    created_at: str,
) -> int:
    """Append pending candidate records without overwriting review decisions."""
    _ensure_candidate_table(connection)
    inserted = 0
    for candidate in candidates or []:
        cursor = connection.execute(
            """INSERT OR IGNORE INTO trend_identity_candidates
               (candidate_id,candidate_type,candidate_status,regions_json,languages_json,
                evidence_json,interpretation,created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                candidate["candidate_id"],
                candidate["candidate_type"],
                candidate["candidate_status"],
                json.dumps(candidate["regions"], ensure_ascii=False),
                json.dumps(candidate["languages"], ensure_ascii=False),
                json.dumps(candidate["evidence"], ensure_ascii=False, sort_keys=True),
                candidate["interpretation"],
                created_at,
            ),
        )
        inserted += max(0, cursor.rowcount)
    return inserted


def list_identity_candidates(
    connection: sqlite3.Connection,
    status: str = "pending_human_review",
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Read the local review queue; never upgrades a candidate to verified identity."""
    _ensure_candidate_table(connection)
    if status not in {"pending_human_review", "approved", "rejected", "all"}:
        raise ValueError("Invalid candidate review status")
    safe_limit = max(1, min(500, int(limit)))
    query = (
        "SELECT candidate_id,candidate_type,candidate_status,regions_json,languages_json,"
        "evidence_json,interpretation,created_at,reviewed_at,reviewer_id,review_note "
        "FROM trend_identity_candidates"
    )
    params: tuple[Any, ...] = ()
    if status != "all":
        query += " WHERE candidate_status=?"
        params = (status,)
    query += " ORDER BY created_at DESC,candidate_id LIMIT ?"
    rows = connection.execute(query, (*params, safe_limit)).fetchall()
    return [{
        "candidate_id": row[0], "candidate_type": row[1], "candidate_status": row[2],
        "regions": json.loads(row[3]), "languages": json.loads(row[4]),
        "evidence": json.loads(row[5]), "interpretation": row[6],
        "created_at": row[7], "reviewed_at": row[8], "reviewer_id": row[9],
        "review_note": row[10],
    } for row in rows]
