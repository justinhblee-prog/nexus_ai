#!/usr/bin/env python3
"""Naver blog auto poster v5 guard: block unresolved link placeholders.

The home-PC poster must never publish a draft that still contains
{{LINK_n}} or {{COUPANG_LINK_n}} placeholders. Import
``assert_no_unresolved_placeholders`` before posting, or run this file
with a draft file path to check it.

2026-12-31 Coupang Partners / Fair Trade Commission rules (see
docs/BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md) are also checked here:

* Every post with at least one Coupang Partners link must start its body with the
  definitive sentence ``COUPANG_DISCLOSURE`` (before the representative image).
  Conditional wording ("받을 수 있음") is rejected.
* Any post with an AI-generated virtual person image must carry the top notice
  ``AI_VIRTUAL_PERSON_NOTICE`` and the image/video label ``AI_VIRTUAL_PERSON_LABEL``.

Import ``blog_compliance_issues`` / ``assert_blog_compliance`` before posting.
"""
from __future__ import annotations

import html as html_lib
import re
import sys

PLACEHOLDER = re.compile(r"\{\{\s*(?:COUPANG_)?LINK_(\d{1,2})\s*\}\}")

COUPANG_DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
AI_VIRTUAL_PERSON_NOTICE = "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다."
AI_VIRTUAL_PERSON_LABEL = "광고, 가상 인물"

COUPANG_LINK = re.compile(r"https?://(?:link\.)?coupang\.com/", re.I)
CONDITIONAL_AFFILIATE_WORDING = re.compile(
    r"(?:받을|제공받을)\s*수\s*(?:있|도)|수수료[^.\n]{0,20}있을\s*수|될\s*수\s*있"
)
IMAGE_MARKERS = (r"<img\b", r"<figure\b", r"!\[", r"\{\{\s*image:")


def find_unresolved_placeholders(text: str) -> list[str]:
    return sorted({match.group(0) for match in PLACEHOLDER.finditer(text or "")})


def assert_no_unresolved_placeholders(text: str) -> None:
    found = find_unresolved_placeholders(text)
    if found:
        raise ValueError(f"unresolved link placeholders: {', '.join(found)}")


def _first_nonempty_line(text: str) -> str:
    for line in (text or "").splitlines():
        stripped = line.strip()
        if stripped:
            return stripped
    return ""


def _markdown_starts_with_disclosure(markdown: str) -> bool:
    lines = [line.strip() for line in (markdown or "").splitlines() if line.strip()]
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return bool(lines) and lines[0].strip("*_ ") == COUPANG_DISCLOSURE


def _lines_start_with_disclosure(body_lines) -> bool:
    lines = [str(line).strip() for line in (body_lines or []) if str(line).strip()]
    return bool(lines) and lines[0].strip("*_ ") == COUPANG_DISCLOSURE


def _html_starts_with_disclosure(html: str) -> bool:
    body = re.sub(r"<h1[^>]*>.*?</h1>", "", html or "", count=1, flags=re.S | re.I)
    body = re.sub(r"^\s*<article\b[^>]*>", "", body, flags=re.I)
    body = re.sub(r"^\s*<div\b[^>]*class=\"nexus-jtrends-post\"[^>]*>", "", body, flags=re.I)
    body = body.lstrip()
    tag = re.match(r"<(p|div)\b[^>]*>", body, flags=re.I)
    if not tag:
        return False
    opening = tag.group(0)
    if not re.search(r"affiliate-disclosure|coupang-disclosure", opening, re.I):
        return False
    closing = f"</{tag.group(1)}>"
    end = body.lower().find(closing, tag.end())
    inner = body[tag.end():end] if end >= 0 else body[tag.end():tag.end() + 2000]
    text = html_lib.unescape(re.sub(r"<[^>]+>", "", inner)).strip()
    return text.strip("*_ ") == COUPANG_DISCLOSURE


def _disclosure_is_at_top(*, html: str = "", markdown: str = "", body_lines=None) -> bool:
    if (html or "").strip():
        return _html_starts_with_disclosure(html)
    if (markdown or "").strip():
        return _markdown_starts_with_disclosure(markdown)
    return _lines_start_with_disclosure(body_lines)


def _first_image_index(text: str) -> int:
    indexes = []
    for marker in IMAGE_MARKERS:
        found = re.search(marker, text or "", re.I)
        if found:
            indexes.append(found.start())
    return min(indexes) if indexes else -1


def _notice_precedes_first_image(text: str, notice: str) -> bool:
    index = (text or "").find(notice)
    if index < 0:
        return False
    image_index = _first_image_index(text)
    return image_index < 0 or index < image_index


def blog_compliance_issues(
    *,
    html: str = "",
    markdown: str = "",
    body_lines=None,
    ai_virtual_person: bool = False,
    has_coupang_affiliate=None,
) -> list[str]:
    """Return blocking issue codes for the 2026-12-31 blog disclosure rules."""
    body_lines = [str(line) for line in (body_lines or [])]
    combined = "\n".join([html or "", markdown or "", "\n".join(body_lines)])
    if has_coupang_affiliate is None:
        has_coupang_affiliate = bool(COUPANG_LINK.search(combined))
    issues: list[str] = []
    if has_coupang_affiliate:
        if COUPANG_DISCLOSURE not in combined:
            issues.append("missing_coupang_disclosure")
        if CONDITIONAL_AFFILIATE_WORDING.search(combined):
            issues.append("conditional_affiliate_wording")
        if not _disclosure_is_at_top(html=html, markdown=markdown, body_lines=body_lines):
            issues.append("coupang_disclosure_not_at_top")
    if ai_virtual_person:
        if AI_VIRTUAL_PERSON_NOTICE not in combined:
            issues.append("missing_ai_virtual_person_notice")
        elif not any(_notice_precedes_first_image(part, AI_VIRTUAL_PERSON_NOTICE) for part in [html, markdown, "\n".join(body_lines)] if part):
            issues.append("ai_virtual_person_notice_not_at_top")
        if AI_VIRTUAL_PERSON_LABEL not in combined:
            issues.append("missing_ai_virtual_person_image_label")
    return issues


def assert_blog_compliance(**kwargs) -> None:
    issues = blog_compliance_issues(**kwargs)
    if issues:
        raise ValueError("blog compliance issues: " + ", ".join(issues))


if __name__ == "__main__":
    args = [arg for arg in sys.argv[1:] if arg != "--ai-virtual-person"]
    ai_person = "--ai-virtual-person" in sys.argv[1:]
    content = open(args[0], encoding="utf-8").read() if args else sys.stdin.read()
    try:
        assert_no_unresolved_placeholders(content)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
    is_html = bool(re.search(r"<(?:p|div|article|figure|img)\b", content, re.I))
    issues = blog_compliance_issues(
        html=content if is_html else "",
        markdown="" if is_html else content,
        ai_virtual_person=ai_person,
    )
    if issues:
        print("blog compliance issues: " + ", ".join(issues), file=sys.stderr)
        raise SystemExit(1)
    print("no unresolved placeholders")
