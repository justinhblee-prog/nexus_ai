"""Naming rules (2026-12-29): stage names are nouns, buttons are verb + result, "approval" only where a human approves."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_hot_tab_buttons_say_they_ask_for_approval():
    js = _read("frontend/global-intelligence.js")
    assert 'tr("제작 승인 요청")' in js and 'tr("선택 항목 제작 승인 요청")' in js
    assert 'tr("제작 요청")' not in js


def test_studio_save_button_says_it_starts_production():
    html = _read("workspace.html")
    assert "대본 저장 후 제작 시작" in html
    assert "대본 저장 및 제작 요청" not in html


def test_sub_menu_is_named_by_what_it_filters():
    shell = _read("frontend/nexus-shell.js")
    html = _read("workspace.html")
    assert "국가·소스별 탐색" in shell and "국가·소스별 탐색" in html
    assert "국가·트렌드 탐색" not in shell + html


def test_new_labels_are_localized():
    i18n = _read("frontend/i18n.js")
    assert 'dictionaries.en["제작 승인 요청"]' in i18n and 'dictionaries.ja["제작 승인 요청"]' in i18n
