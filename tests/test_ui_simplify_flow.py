"""Contract for the 2026-12-29 flow cleanup: stale studio title reset + discovery tabs folded behind "More"."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_trend_handoff_replaces_a_title_that_belongs_to_another_topic():
    html = _read("workspace.html")
    assert "titleInput.dataset.autoTitle==='true'" in html
    assert "!titleInput.value.includes(topic.slice(0,12))" in html


def test_discovery_tabs_show_map_and_list_first_and_fold_the_rest():
    js = _read("frontend/global-intelligence.js")
    css = _read("frontend/global-intelligence.css")
    assert "data-ngi-more" in js and "window.__ngiMoreTabs" in js
    for key in ("hot", "dash", "trending", "ops"):
        assert f'.ngi-subtab[data-ngi-tab="{key}"]:not(.is-active)' in css
    for key in ("map", "feed"):
        assert f'.ngi-subtab[data-ngi-tab="{key}"]:not(.is-active)' not in css


def test_more_label_is_localized():
    i18n = _read("frontend/i18n.js")
    assert 'dictionaries.en["더 보기"]' in i18n and 'dictionaries.ja["더 보기"]' in i18n


def test_more_button_is_bound_on_every_render_not_only_inside_set_tab():
    js = _read("frontend/global-intelligence.js")
    bind = js.index('querySelector("[data-ngi-more]")?.addEventListener')
    set_tab = js.index("root.__nexusSetTab = ")
    assert bind < set_tab
