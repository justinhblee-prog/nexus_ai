"""Conservative cross-language trend identity candidate mining and review.

Candidates are suggestions only. Shared named-entity tokens do not prove that two
localized headlines describe the same event, topic, or propagation path. Canonical
identity is assigned only after an explicit human approval.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from itertools import combinations
from typing import Any

from hosted_intelligence import normalize_source_url
from trend_identity import normalize_topic_identity

_ENTITY_TOKEN = re.compile(
    r"(?<![\w])(?:[A-Z]{2,}[A-Za-z0-9-]*|[A-Z][a-z][A-Za-z0-9-]{2,}|"
    r"[a-z][A-Z][A-Za-z0-9-]{2,}|[A-Za-z]+[0-9][A-Za-z0-9.-]*)(?![\w])"
)
_GENERIC_TOKENS = frozenset(token.casefold() for token in {
    "AI", "CEO", "CFO", "CTO", "GDP", "API", "USA", "US", "UK", "EU",
    "UN", "IPO", "ETF", "USD", "EUR", "FAQ", "DIY", "WWW", "HTTP", "HTTPS",
    "PDF", "TV", "PC", "IT", "VR", "AR", "MR", "COVID",
    "KR", "JP", "FR", "DE", "ES", "IT", "BR", "MX", "IN", "ID", "SG",
    "MY", "TH", "PH", "VN", "TR", "NL", "SE", "NO", "DK", "FI", "PL",
    "CH", "AT", "BE", "AR", "CL", "CO", "ZA", "NG", "EG", "AE", "SA",
    "NZ", "IE", "PT", "IL", "HK", "TW", "PK", "BD", "KE", "CN", "RU",
    "Breaking", "Latest", "News", "Live", "Video", "Update", "Updates",
    "Report", "Reports", "Analysis", "Opinion", "Exclusive", "Today",
    "Yesterday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
    "Saturday", "Sunday", "Watch", "Explainer", "What", "Why", "How",
    "This", "That", "After", "Before", "More", "Here", "Now", "First",
})


def extract_entity_anchors(topic: Any) -> tuple[str, ...]:
    """Extract explicit Latin-script names/models; never translate or fuzzy-match."""
    if not isinstance(topic, str):
        return ()
    found = {
        match.group(0).casefold()
        for match in _ENTITY_TOKEN.finditer(topic)
        if match.group(0).casefold() not in _GENERIC_TOKENS
    }
    return tuple(sorted(found))


def build_cross_language_candidates(
    items: list[dict[str, Any]],
    market_languages: dict[str, str],
    period_type: str = "daily",
    limit: int = 500,
) -> list[dict[str, Any]]:
    """Build pending review pairs from shared named entities across language markets."""
    if period_type not in {"daily", "weekly"} or not isinstance(items, list) or not isinstance(market_languages, dict):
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
        # Review approval validates canonical evidence URLs as HTTPS only
        # (trend_identity.normalize_topic_identity). An HTTP-only row could never
        # be approved, so it must not produce an unactionable review candidate.
        if not url or not url.startswith("https://"):
            continue
        anchors = extract_entity_anchors(topic)
        if not anchors:
            continue
        entry = {
            "period_type": period_type,
            "region": region,
            "language": language,
            "topic": topic[:500],
            "source_name": source_name[:120],
            "source_url": url,
            "category": str(raw.get("matched_channel") or "")[:80],
        }
        for anchor in anchors:
            grouped.setdefault(anchor, []).append(entry)

    pair_groups: dict[str, dict[str, Any]] = {}
    for anchor, entries in grouped.items():
        unique = {}
        for entry in entries:
            key = (entry["region"], entry["language"], entry["topic"].casefold(), entry["source_name"], entry["source_url"])
            unique[key] = entry
        ordered = sorted(unique.values(), key=lambda x: (x["region"], x["source_name"], x["topic"].casefold(), x["source_url"]))[:24]
        for left, right in combinations(ordered, 2):
            if left["region"] == right["region"] or left["language"] == right["language"]:
                continue
            if left["category"] and right["category"] and left["category"] != right["category"]:
                continue
            evidence = sorted(
                [left, right],
                key=lambda x: (x["region"], x["language"], x["source_name"], x["topic"].casefold(), x["source_url"]),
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
            "period_type": period_type,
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
            period_type TEXT NOT NULL DEFAULT 'daily',
            regions_json TEXT NOT NULL,
            languages_json TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            interpretation TEXT NOT NULL,
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            reviewer_id TEXT,
            review_note TEXT,
            canonical_topic_id TEXT,
            canonical_topic_label TEXT
        )"""
    )
    columns = {row[1] for row in connection.execute("PRAGMA table_info(trend_identity_candidates)")}
    for name, definition in (
        ("period_type", "TEXT NOT NULL DEFAULT 'daily'"),
        ("canonical_topic_id", "TEXT"),
        ("canonical_topic_label", "TEXT"),
    ):
        if name not in columns:
            connection.execute(f"ALTER TABLE trend_identity_candidates ADD COLUMN {name} {definition}")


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
               (candidate_id,candidate_type,candidate_status,period_type,regions_json,languages_json,
                evidence_json,interpretation,created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                candidate["candidate_id"],
                candidate["candidate_type"],
                candidate["candidate_status"],
                candidate.get("period_type", "daily"),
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
        "SELECT candidate_id,candidate_type,candidate_status,period_type,regions_json,languages_json,"
        "evidence_json,interpretation,created_at,reviewed_at,reviewer_id,review_note,"
        "canonical_topic_id,canonical_topic_label FROM trend_identity_candidates"
    )
    params: tuple[Any, ...] = ()
    if status != "all":
        query += " WHERE candidate_status=?"
        params = (status,)
    query += " ORDER BY created_at DESC,candidate_id LIMIT ?"
    rows = connection.execute(query, (*params, safe_limit)).fetchall()
    return [{
        "candidate_id": row[0], "candidate_type": row[1], "candidate_status": row[2],
        "period_type": row[3], "regions": json.loads(row[4]), "languages": json.loads(row[5]),
        "evidence": json.loads(row[6]), "interpretation": row[7], "created_at": row[8],
        "reviewed_at": row[9], "reviewer_id": row[10], "review_note": row[11],
        "canonical_topic_id": row[12], "canonical_topic_label": row[13],
    } for row in rows]


def review_identity_candidate(
    connection: sqlite3.Connection,
    candidate_id: str,
    decision: str,
    reviewer_id: str,
    review_note: str,
    canonical_topic_id: str = "",
    canonical_topic_label: str = "",
) -> dict[str, Any]:
    """Approve/reject one candidate; approval stamps evidence-backed IDs onto exact source rows."""
    if decision not in {"approve", "reject"}:
        raise ValueError("decision must be approve or reject")
    reviewer = str(reviewer_id or "").strip()[:120]
    note = str(review_note or "").strip()[:1000]
    if len(reviewer) < 3 or len(note) < 10:
        raise ValueError("A reviewer ID and a review note of at least 10 characters are required")
    _ensure_candidate_table(connection)
    row = connection.execute(
        """SELECT candidate_status,period_type,evidence_json FROM trend_identity_candidates
           WHERE candidate_id=?""",
        (str(candidate_id or "").strip(),),
    ).fetchone()
    if not row:
        raise ValueError("Identity candidate was not found")
    if row[0] != "pending_human_review":
        raise ValueError("Only pending identity candidates can be reviewed")
    evidence = json.loads(row[2])
    reviewed_at = datetime.now(timezone.utc).isoformat()
    updated_signals = 0
    if decision == "approve":
        identity_id = str(canonical_topic_id or "").strip().casefold()
        label = str(canonical_topic_label or "").strip()[:240]
        if not identity_id or not label or len(evidence) < 2:
            raise ValueError("Approval requires a canonical ID, label, and at least two evidence records")
        status = "approved"
    else:
        identity_id = None
        label = None
        status = "rejected"

    # A candidate can touch several source rows. Keep the review decision and every
    # identity stamp atomic so stale evidence cannot leave a partially approved topic.
    connection.execute("SAVEPOINT nexus_identity_candidate_review")
    try:
        if decision == "approve":
            for item in evidence:
                normalized = normalize_topic_identity({
                    "canonical_topic_id": identity_id,
                    "canonical_topic_label": label,
                    "canonical_topic_language": item.get("language"),
                    "canonical_topic_match_method": "human_verified",
                    "canonical_topic_evidence": note,
                    "canonical_topic_evidence_url": item.get("source_url"),
                })
                if not normalized:
                    raise ValueError("Canonical identity metadata or evidence failed validation")
                cursor = connection.execute(
                    """UPDATE trend_recommendations
                       SET canonical_topic_id=?,canonical_topic_label=?,canonical_topic_language=?,
                           canonical_topic_match_method=?,canonical_topic_evidence=?,canonical_topic_evidence_url=?
                       WHERE period_type=? AND region=? AND source_name=? AND topic=? AND source_url=?""",
                    (
                        normalized["canonical_topic_id"], normalized["canonical_topic_label"],
                        normalized["canonical_topic_language"], normalized["canonical_topic_match_method"],
                        normalized["canonical_topic_evidence"], normalized["canonical_topic_evidence_url"],
                        row[1], item["region"], item["source_name"], item["topic"], item["source_url"],
                    ),
                )
                updated_signals += max(0, cursor.rowcount)
            if updated_signals != len(evidence):
                raise ValueError("Candidate evidence no longer matches every current source observation")
        connection.execute(
            """UPDATE trend_identity_candidates SET candidate_status=?,reviewed_at=?,reviewer_id=?,
               review_note=?,canonical_topic_id=?,canonical_topic_label=? WHERE candidate_id=?""",
            (status, reviewed_at, reviewer, note, identity_id, label, candidate_id),
        )
        connection.execute("RELEASE SAVEPOINT nexus_identity_candidate_review")
        connection.commit()
    except Exception:
        connection.execute("ROLLBACK TO SAVEPOINT nexus_identity_candidate_review")
        connection.execute("RELEASE SAVEPOINT nexus_identity_candidate_review")
        raise
    return {
        "candidate_id": candidate_id,
        "candidate_status": status,
        "updated_signal_count": updated_signals,
        "canonical_topic_id": identity_id,
        "canonical_topic_label": label,
    }
