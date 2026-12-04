"""Source-linked claim evidence ledger; human review is the only verification authority."""

from datetime import datetime, timezone
from hashlib import sha256
import re
from urllib.parse import urlsplit


def _iso_timestamp(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field}_required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field}_must_be_iso8601") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field}_must_include_timezone")
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_source_record(source):
    """Validate traceable public-source metadata; never fetch or trust a URL automatically."""
    if not isinstance(source, dict):
        raise ValueError("source_record_must_be_object")
    source_id = source.get("source_id")
    title = source.get("title")
    excerpt = source.get("excerpt")
    url = source.get("url")
    if not isinstance(source_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", source_id):
        raise ValueError("source_id_invalid")
    if not isinstance(title, str) or not title.strip() or len(title) > 500:
        raise ValueError("source_title_invalid")
    if not isinstance(excerpt, str) or not 20 <= len(excerpt.strip()) <= 4000:
        raise ValueError("source_excerpt_length_invalid")
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("source_url_invalid")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("source_url_must_be_https_without_credentials")
    retrieved_at = _iso_timestamp(source.get("retrieved_at"), "source_retrieved_at")
    result = {
        "source_id": source_id,
        "title": title.strip(),
        "url": url,
        "retrieved_at": retrieved_at,
        "excerpt": excerpt.strip(),
    }
    source_name = source.get("source_name")
    if source_name is not None:
        if not isinstance(source_name, str) or not source_name.strip() or len(source_name) > 200:
            raise ValueError("source_name_invalid")
        result["source_name"] = source_name.strip()
    published_at = source.get("published_at")
    if published_at is not None:
        if not isinstance(published_at, str) or not published_at.strip() or len(published_at) > 128:
            raise ValueError("source_published_at_invalid")
        result["published_at"] = published_at.strip()
    return result


def build_claim_evidence_ledger(sentences, sources=None, source_ids_by_claim=None, reviewer_decisions=None):
    """Build per-sentence claim traceability; absent explicit human decisions stay unverified."""
    if not isinstance(sentences, (list, tuple)):
        raise ValueError("sentences_must_be_list")
    source_records = [validate_source_record(item) for item in (sources or [])]
    source_index = {item["source_id"]: item for item in source_records}
    if len(source_index) != len(source_records):
        raise ValueError("duplicate_source_id")
    if source_ids_by_claim is not None and not isinstance(source_ids_by_claim, dict):
        raise ValueError("source_ids_by_claim_must_be_object")
    if reviewer_decisions is not None and not isinstance(reviewer_decisions, dict):
        raise ValueError("reviewer_decisions_must_be_object")

    claims = []
    for index, raw in enumerate(sentences, start=1):
        if not isinstance(raw, str) or not raw.strip():
            continue
        claim_text = re.sub(r"\s+", " ", raw).strip()
        digest = sha256(f"{index}:{claim_text.casefold()}".encode("utf-8")).hexdigest()[:20]
        requested_ids = (source_ids_by_claim or {}).get(str(index), [])
        if not isinstance(requested_ids, list) or not all(isinstance(item, str) for item in requested_ids):
            raise ValueError(f"claim_{index}_source_ids_invalid")
        if len(requested_ids) != len(set(requested_ids)):
            raise ValueError(f"claim_{index}_duplicate_source_id")
        unknown = [item for item in requested_ids if item not in source_index]
        if unknown:
            raise ValueError(f"claim_{index}_unknown_source_ids")
        evidence = [source_index[item] for item in requested_ids]
        decision = (reviewer_decisions or {}).get(str(index))
        status = "unverified"
        reviewer = None
        reviewer_session_id = None
        reviewer_auth_method = None
        reviewed_at = None
        decision_note = None
        if decision is not None:
            if not isinstance(decision, dict):
                raise ValueError(f"claim_{index}_review_decision_invalid")
            choice = decision.get("decision")
            if choice not in {"verified", "unsupported", "needs_review"}:
                raise ValueError(f"claim_{index}_review_decision_invalid")
            reviewer = decision.get("reviewer")
            if not isinstance(reviewer, str) or not reviewer.strip() or len(reviewer) > 200:
                raise ValueError(f"claim_{index}_reviewer_required")
            reviewer_session_id = decision.get("reviewer_session_id")
            reviewer_auth_method = decision.get("reviewer_auth_method")
            if reviewer_session_id is not None:
                if not isinstance(reviewer_session_id, str) or not re.fullmatch(r"[0-9a-f]{64}", reviewer_session_id):
                    raise ValueError(f"claim_{index}_reviewer_session_id_invalid")
                if reviewer_auth_method != "signed_session_cookie":
                    raise ValueError(f"claim_{index}_reviewer_auth_method_invalid")
            elif reviewer_auth_method is not None:
                raise ValueError(f"claim_{index}_reviewer_auth_method_invalid")
            reviewed_at = _iso_timestamp(decision.get("reviewed_at"), f"claim_{index}_reviewed_at")
            if choice == "verified" and not evidence:
                raise ValueError(f"claim_{index}_verified_requires_source_evidence")
            status = choice
            decision_note = str(decision.get("note") or "").strip()[:1000] or None
        claims.append(
            {
                "claim_id": digest,
                "sentence_index": index,
                "claim_text": claim_text,
                "evidence_sources": evidence,
                "status": status,
                "reviewer": reviewer,
                "reviewer_session_id": reviewer_session_id,
                "reviewer_auth_method": reviewer_auth_method,
                "reviewed_at": reviewed_at,
                "review_note": decision_note,
            }
        )

    verified = sum(1 for item in claims if item["status"] == "verified")
    return {
        "schema_version": 1,
        "method": "explicit_source_linkage_and_human_review",
        "claim_count": len(claims),
        "verified_claim_count": verified,
        "unverified_claim_count": sum(1 for item in claims if item["status"] == "unverified"),
        "unsupported_claim_count": sum(1 for item in claims if item["status"] == "unsupported"),
        "needs_review_claim_count": sum(1 for item in claims if item["status"] == "needs_review"),
        "factuality_verified": bool(claims) and verified == len(claims),
        "human_review_required": any(item["status"] == "unverified" for item in claims),
        "claims": claims,
    }
