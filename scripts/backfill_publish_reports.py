#!/usr/bin/env python3
"""Backfill publish_reports for already-published posts (idempotent by post_id+channel).

Dry-run by default. Live write requires --apply and NEXUS_API_KEY (nxk_...) in env.
The key is never printed. Existing rows are checked first via GET /api/publish/report.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request

SEED = [
    {
        "post_id": "winter-car-battery-black-ice-checklist-2026",
        "platform": "tistory",
        "title": "winter-car-battery-black-ice-checklist-2026",
        "url": "https://jtrends.tistory.com/entry/winter-car-battery-black-ice-checklist-2026",
        "status": "published",
        "category": "리빙·가전 리뷰",
        "coupang_links": [],
        "published_at": "2026-12-26T00:00:00+09:00",
    },
    {
        "post_id": "year-end-2026-car-tax-card-points-checklist",
        "platform": "tistory",
        "title": "year-end-2026-car-tax-card-points-checklist",
        "url": "https://jtrends.tistory.com/entry/year-end-2026-car-tax-card-points-checklist",
        "status": "published",
        "category": "트렌드·AI",
        "coupang_links": [],
        "published_at": "2026-12-26T00:00:00+09:00",
    },
    {
        "post_id": "car-deicer-spray-vs-jump-starter-2026",
        "platform": "tistory",
        "title": "car-deicer-spray-vs-jump-starter-2026",
        "url": "https://jtrends.tistory.com/entry/car-deicer-spray-vs-jump-starter-2026",
        "status": "published",
        "category": "꿀템 비교",
        "coupang_links": ["jMBk5azANo", "jMBom7D9hs"],
        "published_at": "2026-12-26T00:00:00+09:00",
    },
]


def _request(base: str, path: str, key: str, payload: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        method="POST" if payload is not None else "GET",
        headers={"X-Api-Key": key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        return exc.code, {}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=os.environ.get("NEXUS_BASE_URL", ""))
    parser.add_argument("--input", help="JSON list of extra records (same shape as SEED)")
    parser.add_argument("--apply", action="store_true", help="actually POST (default: dry-run)")
    args = parser.parse_args()
    records = list(SEED)
    if args.input:
        with open(args.input, encoding="utf-8") as fh:
            records.extend(json.load(fh))
    if not args.apply:
        print(json.dumps({"dry_run": True, "records": records}, ensure_ascii=False, indent=2))
        return 0
    key = os.environ.get("NEXUS_API_KEY", "")
    if not key.startswith("nxk_") or not args.base_url:
        print("NEXUS_API_KEY (nxk_...) and --base-url/NEXUS_BASE_URL are required for --apply", file=sys.stderr)
        return 2
    status, existing = _request(args.base_url, "/api/publish/report?limit=200", key)
    if status != 200:
        print(f"existing lookup failed: HTTP {status}", file=sys.stderr)
        return 1
    known = {(i.get("post_id"), i.get("channel")) for i in existing.get("items", [])}
    sent = skipped = 0
    for record in records:
        if (record["post_id"], record["platform"]) in known:
            skipped += 1
            continue
        code, _ = _request(args.base_url, "/api/publish/report", key, record)
        if code != 200:
            print(f"failed {record['post_id']}: HTTP {code}", file=sys.stderr)
            return 1
        sent += 1
    print(json.dumps({"sent": sent, "skipped_existing": skipped}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
