"""Regression contract for the 2026-12-19 map-first hero + drill-down pass.

Covers:
  * compact KPI chip bar and folded Pipeline Overview (map is the first-screen hero)
  * KR click reliability (enlarged pin hit circle, clickable topic pills/callouts,
    map pan handler ignoring overlay controls)
  * selected-market brief + Top 10 drill-down accordion (original link, Korean
    summary, co-observed markets, monetisation points, one-click blog/Shorts)
  * creator-first ranking (video / monetisable / viral above news & sports)
  * empty-link sentence guard in the Naver blog package
  * mobile expanded map without the 0% progress ring overlap
"""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_kpi_bar_is_compact_and_pipeline_starts_folded():
    js = read("frontend/global-intelligence.js")
    html = read("workspace.html")
    assert "const pipelineOpen = (mapRoot && typeof mapRoot.__nexusPipelineOpen === \"boolean\") ? mapRoot.__nexusPipelineOpen : false;" in js
    assert 'id="nexus-hero-polish-styles"' in html
    assert "#global-intelligence-root .ngi-kpis>div.ngi-kpi-card{" in html
    assert "height:34px;padding:3px 12px 3px 6px!important;" in html
    assert "#global-intelligence-root .ngi-kpi-card .ngi-kpi-sparkline," in html
    # Empty ops-row sections collapse instead of leaving 0%/0건 boxes on the dashboard.
    assert "const pipelineMarkup = `<section class=\"ngi-section ngi-pipeline\" aria-label=\"${esc(tr(\"전체 작업 진행 현황\"))}\"${totalJobs === 0 && approvals.length === 0 && publishedTotal === 0 && failedJobs === 0 ? \" hidden\" : \"\"}>" in js
    assert "const activityMarkup = `<section class=\"ngi-section ngi-activity\" aria-label=\"${esc(tr(\"최근 활동\"))}\"${jobs.length === 0 && approvals.length === 0 && publishReports.length === 0 ? \" hidden\" : \"\"}>" in js


def test_kr_click_targets_are_clickable_and_not_blocked_by_overlays():
    js = read("frontend/global-intelligence.js")
    html = read("workspace.html")
    cmap = read("frontend/nexus-command-map.js")
    assert '<circle class="ngi-map-hit" r="17" aria-hidden="true"/>' in js
    assert 'data-topic-market="${esc(code)}" data-map-country="${esc(code)}"' in js
    assert "#global-intelligence-root .ngi-map-point .ngi-map-hit{fill:transparent!important;stroke:none!important;pointer-events:all!important;cursor:pointer}" in html
    assert "#global-intelligence-root .ngi-topic-label{pointer-events:auto!important;cursor:pointer}" in html
    assert "#global-intelligence-root .ngi-map-replay-overlay,\n#global-intelligence-root .ngi-map-replay-overlay *{pointer-events:none!important}" in html
    # A hub tap (the neon pin dot) also selects the market and opens its right panel.
    assert "if (hit?.kind === \"hub\" && clueCode) {" in js
    assert "onRegionSelect?.(clueCode);" in js
    assert "if (trend) showSpreadFocus(trend, { from: clueCode, to: \"\" });" in js
    # Overlay controls keep their own click target instead of triggering a hub underneath,
    # while still taking part in pan/pinch gestures (only the hub hit-test is skipped).
    assert "const overlayControl = event.target instanceof Element && event.target.closest(\".ngi-topic-label, .ngi-map-callout, .ngi-map-bubble, .ngi-map-word\");" in cmap
    assert "hit: overlayControl ? null : hitTest(event.clientX, event.clientY)" in cmap


def test_selected_market_brief_and_drilldown_accordion_exist():
    js = read("frontend/global-intelligence.js")
    html = read("workspace.html")
    assert "const selectedMarketBriefMarkup = selectedRegion ? `<div class=\"ngi-market-brief\" data-market-brief" in js
    assert "${selectedMarketBriefMarkup}" in js
    assert "관측 신호" in js and "최신성" in js and "수익 기회" in js
    for marker in (
        'data-drill-row="${esc(rowKey)}"',
        'data-drill-toggle aria-expanded=',
        'data-drill-panel',
        'class="ngi-drill-panel"',
        'data-drill-source href="${esc(rowUrl)}" target="_blank" rel="noopener noreferrer"',
        'const rowUrl = safeUrl(row.trend?.source_url);',
        "한국어 핵심 요약·맥락",
        "함께 뜨는 나라",
        "왜 수익이 되나",
        "블로그 매거진 제작",
        "쇼츠 제작",
        'data-studio-format="blog"',
        'data-studio-format="video"',
        'data-spread-target="${esc(code)}"',
    ):
        assert marker in js, marker
    assert "#global-intelligence-root .ngi-drill-panel{grid-column:1/-1;" in html
    assert "#global-intelligence-root .ngi-drill-panel[hidden]{display:none!important}" in html
    # 1440 laptops have a ~400px market panel: the 4 drill blocks stack into one readable column.
    assert "On 1440 laptops the market panel is ~400px wide" in html
    assert "#global-intelligence-root .ngi-drill-grid{grid-template-columns:minmax(0,1fr)}" in html
    assert "const stateRoot = mapRoot || root;" in js  # accordion state survives region repaint


def test_creator_first_ranking_puts_video_and_monetisable_above_news_and_sports():
    js = read("frontend/global-intelligence.js")
    assert "const trendPriorityScore = (trend, crossMarketList = []) => {" in js
    assert "if (purpose === \"video\") score += 46;" in js
    assert "if (opp.affiliate_fit) score += 34;" in js
    assert "if (opp.shorts_fit) score += 34;" in js
    assert "if (trendIsLowValueNews(trend)) score -= 120;" in js
    assert "return [...rows.values()].sort((a, b) => (Number(b.priority) - Number(a.priority))" in js
    assert "const priority = marketTrends.reduce((best, trend) => Math.max(best, trendPriorityScore(trend, crossMarket)), -1000);" in js
    assert ".sort((a, b) => (Number(b.priority) - Number(a.priority)) || (b.signals ?? -1) - (a.signals ?? -1)" in js


def test_naver_blog_package_has_no_empty_link_text_hole():
    source = read("frontend/naver-blog-package.js")
    assert "var EMPTY_LINK_GUIDE = '상세 가격과 구성은 아래 비교표와 공식 판매 페이지에서 확인하세요.';" in source
    assert "function tidyLinkText(text)" in source
    assert "function stripLinkTokens(text)" in source
    assert "LINK_DANGLING_PATTERN" in source
    assert "sections[0].paragraphs.map(stripLinkTokens)" in source
    unit = read("tests/test_naver_blog_package.js")
    assert "empty-link sentence guard" in unit
    assert "meta description leaked a link token" in unit


def test_mobile_expanded_map_hides_pipeline_ring():
    html = read("workspace.html")
    assert "#global-intelligence-root .ngi-market-map.is-map-expanded .ngi-pipeline-overview{display:none!important}" in html
    assert "#global-intelligence-root .ngi-pipeline-overview:not(.is-open) .ngi-pipeline-body{display:none!important}" in html


def test_new_intelligence_copy_has_english_and_japanese_keys():
    source = read("frontend/global-intelligence.js")
    content = read("frontend/i18n.js")
    dictionary_line = next(line for line in content.splitlines() if line.strip().startswith("const dictionaries="))
    dictionaries = json.loads(dictionary_line.strip().split("=", 1)[1].rstrip(";"))
    pattern = re.compile(r'dictionaries\.(en|ja)\[("(?:\\.|[^"\\])*")\]\s*=\s*("(?:\\.|[^"\\])*")\s*;')
    for match in pattern.finditer(content):
        dictionaries[match.group(1)][json.loads(match.group(2))] = json.loads(match.group(3))
    keys = {json.loads('"' + match.group(1) + '"') for match in re.finditer(r'\btr\("((?:\\.|[^"\\])*)"\)', source)}
    for key in sorted(keys):
        assert key in dictionaries["en"], key
        assert key in dictionaries["ja"], key
    assert set(dictionaries["en"]) == set(dictionaries["ja"])


def test_playwright_regression_smoke_is_registered_in_ci():
    workflow = read(".github/workflows/nexus-ui-checks.yml")
    assert "node integration_tests/nexus_map_hero_drilldown_smoke.mjs" in workflow
    assert (ROOT / "integration_tests" / "nexus_map_hero_drilldown_smoke.mjs").exists()
