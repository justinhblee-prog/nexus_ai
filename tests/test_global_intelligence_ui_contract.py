"""Regression checks for the Global Intelligence loading experience."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_global_intelligence_loading_state_is_accessible():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'class="ngi-loading ngi-loading-state"' in source
    assert 'role="status"' in source
    assert 'aria-live="polite"' in source
    assert 'aria-busy="true"' in source
    assert 'class="ngi-loading-skeleton" aria-hidden="true"' in source


def test_global_intelligence_loading_animation_respects_reduced_motion():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert "@keyframes ngi-loading-sheen" in styles
    assert "animation:ngi-loading-sheen" in styles
    assert "@media(prefers-reduced-motion:reduce)" in styles
    assert "#global-intelligence-root .ngi-loading-skeleton span{animation:none" in styles


def test_country_selection_renders_adjacent_market_intelligence_panel():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert 'class="ngi-map-layout"' in source
    assert 'class="ngi-map-detail" data-map-detail' in source
    assert 'data-map-summary' in source
    assert 'ngi-map-detail-metrics' in source
    assert 'ngi-map-detail-trends' in source
    assert 'point.addEventListener("click", selectCountry)' in source
    assert '.ngi-market-map .ngi-map-layout{display:grid' in styles
    assert '@media(max-width:760px){.ngi-market-map .ngi-map-layout' in styles


def test_unconfigured_country_does_not_show_invented_market_signals():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert "국가 경계만 표시하며 수집 신호를 추정하지 않습니다." in source
    assert 'if (metrics) metrics.innerHTML' in source


def test_country_intelligence_panel_copy_is_localized():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    for phrase in (
        "MARKET INTELLIGENCE",
        "시장 선택 대기",
        "최신 신호",
        "이력 관측",
        "수집 소스",
        "최신 신호 관측",
        "과거 신호만 있음 · 최신 수집 확인 필요",
        "수집 완료 · 신호 없음",
        "소스 수집 실패",
        "수집 대상 · 아직 미관측",
        "수집 대상 미설정",
    ):
        assert phrase in source


def test_english_and_japanese_locale_dictionaries_have_matching_keys():
    import re

    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    match = re.search(r'const dictionaries=\{"en":\{(.*?)\},"ja":\{(.*?)\}\};', source, re.S)
    assert match is not None
    key_pattern = re.compile(r'(?:^|,)\s*("(?:[^"\\\\]|\\\\.)*")\s*:')
    english_keys = set(key_pattern.findall(match.group(1)))
    japanese_keys = set(key_pattern.findall(match.group(2)))
    assert english_keys == japanese_keys


def test_global_map_headings_and_legend_are_localized():
    source = (ROOT / "frontend/i18n.js").read_text(encoding="utf-8")

    for phrase in (
        "GLOBAL MARKET MAP",
        "국가별 시장 신호 지도",
        "국가를 선택하면 기존 수집 대상 시장의 트렌드와 수집 상태를 확인할 수 있습니다.",
        "최신 신호 관측",
        "과거 신호만 있음",
        "수집 실패",
        "수집 대상 미설정",
        "수집 대상 · 아직 미관측",
    ):
        assert phrase in source


def test_country_detail_filters_trends_to_selected_market_only():
    assert "const selectedMarketTrends = selectedRegion" in (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'String(trend.country_code || trend.region || "").trim().toUpperCase() === selectedRegion' in source
    assert "selectedMarketTrends.slice(0, 4)" in source
    assert "selectedMarketTrends.length : null" in source


def test_shorts_interest_category_and_evidence_gate_are_visible_on_trend_cards():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    translations = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    assert 'class="ngi-interest-meta"' in source
    assert 'class="ngi-interest-category"' in source
    assert 'class="ngi-interest-status"' in source
    assert 'class="ngi-interest-reason"' in source
    assert 'trend.content_category || "unclassified"' in source
    assert 'trend.shorts_recommendation_status || "review_required"' in source
    assert ".ngi-interest-category" in styles
    assert ".ngi-interest-status" in styles
    for label in (
        "동물·자연", "음식·요리", "기술·AI", "공익·사건",
        "영상 성과 확인 필요", "Shorts 형식 확인 필요",
        "일반 Shorts 소재 제외", "분류 검토 필요",
    ):
        assert label in translations


def test_trend_cards_filter_by_audience_interest_and_shorts_evidence_state():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'data-filter="interest"' in source
    assert 'data-filter="shorts"' in source
    assert 'item.content_category || "unclassified"' in source
    assert 'item.shorts_recommendation_status || "review_required"' in source
    assert 'interestFilter.addEventListener("change", applyFilters)' in source
    assert 'shortsFilter.addEventListener("change", applyFilters)' in source
    assert 'interestFilter.value = ""' in source
    assert 'shortsFilter.value = ""' in source
    for label in ("전체 관심 분야", "전체 검증 상태", "필터 초기화"):
        assert label in (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
