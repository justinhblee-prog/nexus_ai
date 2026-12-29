"""Flow polish (2026-12-29): folded past-rejected group, minutes hint on queued videos, consistent blog message."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_rejected_group_module_is_wired_and_never_removes_cards():
    html = _read("workspace.html")
    assert '<script src="/frontend/nexus-review-rejected.js"></script>' in html
    assert '<link rel="stylesheet" href="/frontend/nexus-review-rejected.css">' in html
    assert "window.NexusReviewRejected?.init()" in html
    js = _read("frontend/nexus-review-rejected.js")
    assert "rrj-collapsed" in js and "removeChild" not in js and "innerHTML" not in js
    css = _read("frontend/nexus-review-rejected.css")
    assert ".review-rejected-group.rrj-collapsed > article" in css and "var(--line)" in css


def test_queued_and_rendering_labels_say_it_takes_minutes():
    js = _read("frontend/nexus-production-board.js")
    assert 'label: "제작 대기 · 몇 분"' in js and 'label: "렌더 중 · 몇 분"' in js


def test_blog_package_message_matches_the_approval_path():
    html = _read("workspace.html")
    assert "네이버에는 직접 붙여넣어 주세요" not in html
    assert "네이버 임시저장은 승인 후 집 PC 워처가 처리합니다" in html


def test_sticky_chip_bars_are_released_on_phone_width():
    for css, sel in (("frontend/nexus-settings-nav.css", "#view-settings .st-bar"), ("frontend/nexus-review-nav.css", "#view-review .rv-bar")):
        text = _read(css)
        assert "@media (max-width: 900px)" in text and sel + " { position: static; }" in text
