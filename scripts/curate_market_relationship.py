"""Manually curated, evidence-backed market relationship writer.

Dry-run is the default. Live writes require --apply and a service-role key.
The human reviewer must attest that the cited document explicitly links both markets.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

ALLOWED_MARKETS = {
    "KR","US","JP","GB","CA","AU","DE","FR","ES","IT","BR","MX","IN","ID","SG","MY",
    "TH","PH","VN","TR","NL","SE","NO","DK","FI","PL","CH","AT","BE","AR","CL","CO",
    "ZA","NG","EG","AE","SA","NZ","IE","PT","IL","HK","TW","PK","BD","KE",
}
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$")


def validate_candidate(candidate: dict) -> dict:
    if not isinstance(candidate, dict):
        raise ValueError("candidate must be a JSON object")
    if candidate.get("explicit_relationship_confirmed") is not True:
        raise ValueError("a human reviewer must confirm the source explicitly links both markets")
    reviewer = str(candidate.get("reviewer") or "").strip()
    review_note = str(candidate.get("review_note") or "").strip()
    if len(reviewer) < 3 or len(review_note) < 20:
        raise ValueError("reviewer and a review_note of at least 20 characters are required")
    source_url = str(candidate.get("evidence_url") or "").strip()
    if (
        not source_url
        or len(source_url) > 2048
        or re.search(r"[\s\\]", source_url)
        or any(ord(char) < 0x20 or ord(char) == 0x7f for char in source_url)
    ):
        raise ValueError("evidence_url must be an HTTPS URL of at most 2,048 characters without whitespace, controls, or backslashes")
    try:
        parsed_source_url = urlsplit(source_url)
        # Access .port as well: urllib validates malformed/out-of-range ports lazily.
        _ = parsed_source_url.port
    except ValueError as exc:
        raise ValueError("evidence_url must be a valid HTTPS URL") from exc
    if (
        parsed_source_url.scheme.lower() != "https"
        or not parsed_source_url.hostname
        or parsed_source_url.username is not None
        or parsed_source_url.password is not None
    ):
        raise ValueError("evidence_url must be a valid HTTPS URL without embedded credentials")
    from_region = str(candidate.get("from_region") or "").strip().upper()
    to_region = str(candidate.get("to_region") or "").strip().upper()
    if from_region not in ALLOWED_MARKETS or to_region not in ALLOWED_MARKETS or from_region == to_region:
        raise ValueError("from_region and to_region must be distinct configured markets")
    kind = str(candidate.get("relationship_kind") or "").strip()
    if kind not in {"source_link", "documented_association"}:
        raise ValueError("relationship_kind must be source_link or documented_association")
    evidence_ids = candidate.get("evidence_observation_ids")
    if not isinstance(evidence_ids, list) or not 2 <= len(evidence_ids) <= 20:
        raise ValueError("2–20 persisted evidence observation UUIDs are required")
    normalized_ids = [str(value).strip().lower() for value in evidence_ids]
    # PostgreSQL uuid values are case-insensitive; canonicalize before the
    # duplicate check so mixed-case spellings cannot pass dry-run validation.
    if any(not UUID_RE.fullmatch(value) for value in normalized_ids) or len(set(normalized_ids)) != len(normalized_ids):
        raise ValueError("evidence observation IDs must be distinct UUIDs")
    return {
        "from_region": from_region,
        "to_region": to_region,
        "relationship_kind": kind,
        "relationship_status": "observed_relationship",
        "evidence_observation_ids": normalized_ids,
        "evidence_url": source_url,
        "reviewed_by": reviewer,
        "review_note": review_note,
    }


def validate_supabase_base_url(value: str) -> str:
    candidate = str(value or "").strip()
    if (
        not candidate
        or len(candidate) > 512
        or re.search(r"[\s\\]", candidate)
        or any(ord(char) < 0x20 or ord(char) == 0x7f for char in candidate)
    ):
        raise ValueError("NEXUS_SUPABASE_URL must be a valid HTTPS origin")
    try:
        parsed = urlsplit(candidate)
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("NEXUS_SUPABASE_URL must be a valid HTTPS origin") from exc
    hostname = (parsed.hostname or "").lower()
    labels = hostname.split(".")
    # This process sends a service-role credential. Restrict its destination
    # to a canonical hosted Supabase project origin rather than any HTTPS host.
    is_supabase_project_host = (
        len(labels) == 3
        and labels[0]
        and re.fullmatch(r"[a-z0-9-]+", labels[0]) is not None
        and labels[1:] == ["supabase", "co"]
    )
    if (
        parsed.scheme.lower() != "https"
        or not is_supabase_project_host
        or parsed.port not in (None, 443)
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("NEXUS_SUPABASE_URL must be a canonical HTTPS <project-ref>.supabase.co origin without credentials, path, query, or fragment")
    return f"https://{parsed.netloc}"


def persist(row: dict, base_url: str, service_key: str) -> dict:
    origin = validate_supabase_base_url(base_url)
    url = origin + "/rest/v1/public_trend_market_relationships"
    request = Request(
        url,
        data=json.dumps(row).encode("utf-8"),
        headers={
            "apikey": service_key,
            "Authorization": "Bearer " + service_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = response.read().decode("utf-8")
            return json.loads(payload) if payload else {}
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Supabase rejected the relationship (HTTP {exc.code}): {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Supabase relationship write failed: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="JSON file containing one manually reviewed relationship")
    parser.add_argument("--apply", action="store_true", help="request a write; also requires NEXUS_MARKET_RELATIONSHIP_WRITE_ENABLED=true (otherwise dry-run)")
    args = parser.parse_args(argv)
    try:
        candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
        row = validate_candidate(candidate)
        print(json.dumps({"mode": "apply" if args.apply else "dry-run", "row": row}, ensure_ascii=False, indent=2))
        if not args.apply:
            print("Dry run only; no network request or database write was made.")
            return 0
        # --apply is an explicit CLI request, but require a second opt-in so a
        # copied command or accidental flag cannot write to hosted Supabase.
        if os.getenv("NEXUS_MARKET_RELATIONSHIP_WRITE_ENABLED", "").strip().lower() != "true":
            raise ValueError("NEXUS_MARKET_RELATIONSHIP_WRITE_ENABLED=true is required for --apply")
        base_url = os.getenv("NEXUS_SUPABASE_URL", "").strip()
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not service_key:
            raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required for --apply")
        result = persist(row, base_url, service_key)
        print(json.dumps({"persisted": True, "result": result}, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError, RuntimeError) as exc:
        print(f"relationship writer: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
