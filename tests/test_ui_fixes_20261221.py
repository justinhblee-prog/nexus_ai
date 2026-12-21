"""Regression checks for the 2026-12-21 UI fixes (KPI panel, i18n, translate, contrast, full-list batch)."""
from pathlib import Path

import hosted_translation

ROOT = Path(__file__).resolve().parents[1]
GI = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
I18N = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
HTML = (ROOT / "workspace.html").read_text(encoding="utf-8")


def test_kpi_panel_clicks_do_not_match_the_root():
    # root.dataset.kpiDetail is set while a panel is open; a bare selector closed it on every inner click.
    assert 'event.target.closest("button.ngi-kpi-card[data-kpi-detail]")' in GI
    assert 'event.target.closest("[data-kpi-detail]")' not in GI
    assert '.ngi-kpi-summary-grid > div")' in GI


def test_review_filter_is_scoped_to_buttons():
    console = (ROOT / "frontend" / "nexus-console-v3.js").read_text(encoding="utf-8")
    assert 'node.closest("button[data-review-filter]")' in console


def test_i18n_maps_stale_locale_text_back_to_korean():
    assert "function toSource(text)" in I18N
    assert "source:toSource(node.nodeValue)" in I18N
    assert "function translateCore(core,depth)" in I18N
    for key in ("콘텐츠 번역", "지표 상세", "검토·승인", "번역 숨기기"):
        assert f'dictionaries.en["{key}"]' in I18N and f'dictionaries.ja["{key}"]' in I18N


def test_translate_and_contrast_modules_are_wired():
    assert '<script src="/frontend/nexus-content-translate.js"></script>' in HTML
    assert '<script src="/frontend/nexus-contrast-guard.js"></script>' in HTML
    guard = (ROOT / "frontend" / "nexus-contrast-guard.js").read_text(encoding="utf-8")
    # v2: every colour is normalised (color-mix/color(srgb)) and every gradient stop counts.
    assert "getImageData" in guard and "COLOR_RE" in guard and "overlayLayers" in guard
    assert "window.NexusContentTranslate?.init(" in HTML
    assert 'id="header-content-translate"' in HTML
    js = (ROOT / "frontend" / "nexus-content-translate.js").read_text(encoding="utf-8")
    assert "/translate?" in js and "button[data-nx-translate]" in js


def test_full_list_rows_feed_the_batch_hand_off():
    assert 'data-trend-select="feed-${index}"' in GI
    assert "ngi-collected-batch-row" in GI
    assert "seenPicks" in GI


def test_translation_targets_other_than_korean():
    assert hosted_translation.needs_translation("대한민국 트렌드", "en") is True
    assert hosted_translation.needs_translation("nochebuena", "ko") is True
    assert hosted_translation.needs_translation("大韓民国のトレンド", "ja") is False
    assert hosted_translation.needs_translation("12345", "en") is False


def test_pipeline_stage_labels_are_localized():
    root = Path(__file__).resolve().parents[1]
    gi = (root / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert '["Discover","Plan","Create","Review","Approve","Publish"]' not in gi
    assert 'tr("제작 파이프라인")' in gi
    html = (root / "workspace.html").read_text(encoding="utf-8")
    assert "[['Discovery','트렌드 탐색 및 주제 큐']" not in html


def test_menu_tabs_and_theme_picker_fixes():
    css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
    gi = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    # sidebar structure and collapse behaviour stay as they were (colour fixes only)
    assert '.sidebar > :not(.sidebar-toggle){display:none!important}' not in css
    # the « / » toggle is never hidden in the Global layout (could not re-expand)
    assert 'html:root[data-layout="global"][data-nexus-theme] .sidebar .sidebar-toggle,' not in css
    assert 'html:root[data-layout="global"][data-nexus-theme] .sidebar .sidebar-toggle{display:inline-flex!important' in css
    # collapsed rail: text hidden, every item (sub-menus too) keeps its icon
    assert '[data-sidebar="collapsed"]:not([data-layout="creator"]) .sidebar .nav .nav-label' in css
    assert '[data-sidebar="collapsed"]:not([data-layout="creator"]) .sidebar .nav-sub .nav-sub-item{' in css
    # menu hover uses the theme panel, not the old navy #0e1c2e
    assert ".nav button:not(.is-group-active):not(.active):hover" in css
    # theme picker shows a mini screen per theme
    assert '.theme-choice[data-theme-choice="clean-light"] i{background:linear-gradient(#1e40af' in css
    # discovery tabs render above the map pane and tab clicks never scrollIntoView
    assert gi.index('<nav class="ngi-subtabs"') < gi.index('<div class="ngi-command" ${ngiPaneAttrs("map")}>')
    assert 'root.querySelector(".ngi-trending")?.scrollIntoView?.({ block: "nearest" })' not in gi
    # clean-light: nested card heads (blog package etc.) are light panels
    assert ':root[data-layout][data-nexus-theme="clean-light"] .card .view-head,' in css


def test_map_keyword_chips_lines_and_unconfigured_country():
    gi = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    gicss = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    cmap = (ROOT / "frontend" / "nexus-command-map.js").read_text(encoding="utf-8")
    # keyword chips receive clicks (their layer is pointer-events:none) and answer on the map
    assert ".ngi-map-bubbles .ngi-map-bubble{pointer-events:auto" in gicss
    assert 'result.className = "ngi-word-result"' in gi and "is-word-match" in gicss
    # lines: shared topic names, thickness by topic count, arrow from first-seen market
    assert "pair.topicCount = Math.max(1, pair.topics.size)" in cmap
    assert "pair.directed = true" in cmap and "if (arc.directed)" in cmap
    assert 'arcTip.className = "ngi-arc-tip"' in cmap
    assert 'tr("굵기 = 공유 주제 수")' in gi
    # an uncollected country clears the previous market's brief, KPIs and trend list
    assert 'detail.querySelectorAll("[data-market-brief], .ngi-detail-kpis' in gi
    assert "이 나라는 수집된 트렌드가 없어요." in gi


def test_global_layout_toggle_really_expands_and_collapses():
    css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
    # the compact icon rail is the COLLAPSED state only
    assert 'html:root[data-layout="global"][data-nexus-theme][data-sidebar="collapsed"] .app{grid-template-columns:84px minmax(0,1fr)!important}' in css
    assert 'html:root[data-layout="global"][data-nexus-theme] .app{grid-template-columns:84px' not in css
    # expanded shows the full menu like the other layouts
    assert 'html:root[data-layout="global"][data-nexus-theme]:not([data-sidebar="collapsed"]) .app{grid-template-columns:236px minmax(0,1fr)!important}' in css
    assert 'html:root[data-layout="global"][data-nexus-theme]:not([data-sidebar="collapsed"]) .sidebar .nav .nav-flow-label{display:block!important}' in css
