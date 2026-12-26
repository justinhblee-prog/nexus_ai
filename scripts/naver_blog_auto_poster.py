#!/usr/bin/env python3
"""Naver blog auto poster v5 guard: block unresolved link placeholders.

The home-PC poster must never publish a draft that still contains
{{LINK_n}} or {{COUPANG_LINK_n}} placeholders. Import
``assert_no_unresolved_placeholders`` before posting, or run this file
with a draft file path to check it.
"""
from __future__ import annotations

import re
import sys

PLACEHOLDER = re.compile(r"\{\{\s*(?:COUPANG_)?LINK_(\d{1,2})\s*\}\}")


def find_unresolved_placeholders(text: str) -> list[str]:
    return sorted({match.group(0) for match in PLACEHOLDER.finditer(text or "")})


def assert_no_unresolved_placeholders(text: str) -> None:
    found = find_unresolved_placeholders(text)
    if found:
        raise ValueError(f"unresolved link placeholders: {', '.join(found)}")


if __name__ == "__main__":
    content = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
    try:
        assert_no_unresolved_placeholders(content)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
    print("no unresolved placeholders")
