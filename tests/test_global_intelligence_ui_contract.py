"""Regression checks for the Global Intelligence loading experience."""
from pathlib import Path
import unittest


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
        "글로벌 트렌드 확산 지도",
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


def test_agreed_dashboard_uses_map_first_command_center_hierarchy():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    # The world map is the primary intelligence surface; cross-market panels
    # follow it instead of competing for the map's right-hand detail rail.
    assert "#global-intelligence-root .ngi-map-intelligence{\n  display:grid;\n  grid-template-columns:minmax(0,1fr);" in styles
    assert "#global-intelligence-root .ngi-market-map .ngi-map-layout{\n  grid-template-columns:minmax(0,1.72fr) minmax(270px,.78fr);" in styles
    assert "class=\"ngi-map-detail\" data-map-detail" in source
    assert "class=\"ngi-cross-market\"" in source
    assert "class=\"ngi-cross-language\"" in source
    assert "@media(max-width:900px)" in styles
    assert "@media(max-width:620px)" in styles


def test_selected_trend_propagation_panel_is_mounted_in_dashboard_dom():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'data-propagation-panel' in source
    assert '<div class="ngi-map-intelligence">${mapMarkup}${trendPropagationPanel}' in source
    assert 'const propagationPanel = root.querySelector("[data-propagation-panel]")' in source
    assert 'const showPropagation = (trend) =>' in source
    assert 'propagationPanel.innerHTML =' in source


def test_selected_market_analysis_uses_measured_momentum_and_source_data():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert "const selectedMarketMomentum = selectedMarketTrends" in source
    assert "selectedMarketMomentum.filter((trend) => trend._velocity > 0)" in source
    assert "selectedMarketMomentum.filter((trend) => trend._velocity < 0)" in source
    assert "selectedMarketSources" in source and "selectedMarketLeadingCategory" in source
    assert "selectedMarketLeaders" in source and "${selectedMarketAnalysisMarkup}" in source
    assert ".ngi-market-analysis-grid" in styles
    assert "변화율 자료 미제공" in source


def test_unconfigured_country_clears_selected_market_analysis():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'const analysis = mapDetail.querySelector(".ngi-market-analysis")' in source
    assert "if (analysis) analysis.innerHTML" in source


def test_selected_market_analysis_copy_is_localized_in_english_and_japanese():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for phrase in ("시장 변화 분석", "변화율 측정", "상승 신호", "하락 신호", "주요 카테고리", "관측 출처 수", "시장 내 주요 변화 신호"):
        assert phrase in source

def test_remaining_global_intelligence_dynamic_copy_is_translated_in_english_and_japanese():
    import json
    import re

    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    match = re.search(r"const dictionaries=(\\{.*?\\});", source, re.S)
    assert match is not None
    dictionaries = json.loads(match.group(1))

    required_copy = (
        "공개 피드 수집 상태",
        "성공 소스",
        "실패 소스",
        "날짜별 시장 관측 재생",
        "전체 작업 진행 현황",
        "워크스페이스 작업 API와 승인 목록 기준",
        "수집·제작 실패",
        "승인 요청",
        "승인·전결 관리 ↗",
        "국가 간 공통 관측 트렌드",
        "다국어 동일 주제 분석",
        "다국어 엔티티 검토 후보",
        "지역별 주요 관측",
        "수집 소스 상태",
        "수집된 주요 신호",
        "글로벌 관측 추이",
        "국가별 수집 현황",
        "수집된 트렌드 신호",
        "전체 카테고리",
        "필터 초기화",
        "관측 출처 ↗",
        "식별 근거 ↗",
        "원문 링크 미제공",
        "글로벌 트렌드 확산 지도",
        "날짜별 관측 기록 재생",
        "데이터 불러오는 중…",
        "시장 관측 이력 재생",
        "글로벌 상승 신호",
        "표준 주제 식별 분석",
        "사람 검토 필요",
        "주제 식별 후보",
        "트렌드 확산 분석",
        "지역별 신호",
        "출처 네트워크",
        "발견된 주제",
        "작업 진행 관리",
        "NEXUS / 신호 인텔리전스",
        "발견 신호",
        "시장 수집 범위",
        "글로벌 신호 변화",
        "콘텐츠 카테고리 분포",
        "출처 기반 트렌드 탐색",
        "검증된 표준 주제",
        "선택 트렌드",
        "관측 신호 · 최초 발원 확정 아님",
        "아메리카",
        "유럽·아프리카",
        "아시아·태평양",
        "시장 분석",
        "세계 시장 지도",
        "탐색",
        "제작",
        "활성 출처",
        "편집 작업 공간",
        "최초 관측",
    )
    for locale in ("en", "ja"):
        for phrase in required_copy:
            assert dictionaries[locale].get(phrase), f"Missing {locale} translation: {phrase}"
            assert dictionaries[locale][phrase] != phrase


def test_dynamic_global_intelligence_counts_and_evidence_copy_have_locale_formatters():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    for pattern in (
        r"/^변화율 측정 (\\d+) \\/ (\\d+)$/",
        r"/^(\\d+)개 국가 경계 · (\\d+)개 수집 대상 시장$/",
        r"/^(\\d+)개 작업$/",
        r"/^(\\d+)개 시장 · (\\d+)개 출처$/",
        r"/^(\\d+)개 표시 \\/ 조회된 (\\d+)개 · 전체 관측 (\\d+)개$/",
        r"/^검증 방식: (.+) · 동일 엔티티 식별이며 전파 인과관계가 아닙니다$/",
        r"/^시장 간 매칭 기준: (.+) · 의미 기반 주제 군집이나 전파 인과관계가 아닙니다\\.$/",
        r"/^저장된 기록 (\\d+)건 · 전파 경로 아님$/",
    ):
        assert pattern in source

    assert "function translateText(core)" in source
    assert "translate:translateText" in source
    assert "Failed to load country data. " in source
    assert "window.NEXUS_I18N?.translate?.(\"국가 데이터를 불러오지 못했습니다. \")" in (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert "const translated=translateText(core);" in source
    assert "Measured change" in source
    assert "変化率の測定" in source


def test_dynamic_copy_translation_is_shared_by_text_and_accessibility_attributes():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    assert "const translated=translateText(core);" in source
    assert "const next=translateText(state.source);" in source
    assert "const attributes=['title','placeholder','aria-label'];" in source


class TestDynamicGlobalIntelligenceI18n(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    def test_remaining_dynamic_labels_have_english_and_japanese_translations(self):
        import json
        import re

        match = re.search(r"const dictionaries=(\{.*?\});", self.source, re.S)
        self.assertIsNotNone(match)
        dictionaries = json.loads(match.group(1))
        required_copy = (
            "공개 피드 수집 상태", "성공 소스", "실패 소스",
            "날짜별 시장 관측 재생", "전체 작업 진행 현황",
            "워크스페이스 작업 API와 승인 목록 기준", "수집·제작 실패",
            "승인 요청", "승인·전결 관리 ↗", "국가 간 공통 관측 트렌드",
            "다국어 동일 주제 분석", "다국어 엔티티 검토 후보",
            "지역별 주요 관측", "수집 소스 상태", "수집된 주요 신호",
            "글로벌 관측 추이", "국가별 수집 현황", "수집된 트렌드 신호",
            "전체 카테고리", "필터 초기화", "관측 출처 ↗",
            "식별 근거 ↗", "원문 링크 미제공",
        )
        for locale in ("en", "ja"):
            for phrase in required_copy:
                self.assertTrue(dictionaries[locale].get(phrase), f"Missing {locale}: {phrase}")
                self.assertNotEqual(dictionaries[locale][phrase], phrase)

    def test_dynamic_count_and_evidence_patterns_cover_both_locales(self):
        required_patterns = (
            r"/^변화율 측정 (\d+) \/ (\d+)$/",
            r"/^(\d+)개 국가 경계 · (\d+)개 수집 대상 시장$/",
            r"/^(\d+)개 작업$/",
            r"/^(\d+)개 시장 · (\d+)개 출처$/",
            r"/^(\d+)개 표시 \/ 조회된 (\d+)개 · 전체 관측 (\d+)개$/",
            r"/^검증 방식: (.+) · 동일 엔티티 식별이며 전파 인과관계가 아닙니다$/",
            r"/^시장 간 매칭 기준: (.+) · 의미 기반 주제 군집이나 전파 인과관계가 아닙니다\.$/",
            r"/^저장된 기록 (\d+)건 · 전파 경로 아님$/",
        )
        for pattern in required_patterns:
            self.assertIn(pattern, self.source)
        for translation in ("Measured change", "変化率の測定", "country outlines", "か国の国境"):
            self.assertIn(translation, self.source)

    def test_dynamic_translation_is_shared_by_text_and_accessibility_attributes(self):
        self.assertIn("function translateText(core)", self.source)
        self.assertIn("const translated=translateText(core);", self.source)
        self.assertIn("const next=translateText(state.source);", self.source)
        self.assertIn("const attributes=['title','placeholder','aria-label'];", self.source)
        self.assertIn("translateText(method)", self.source)
        self.assertIn("translateText(label)", self.source)


def test_country_selection_refreshes_only_the_detail_panel_and_keeps_map_mounted():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'const existingDetail = root.querySelector("[data-map-detail]")' in source
    assert 'const detached = document.createElement("div")' in source
    assert 'liveDetail.replaceWith(nextDetail)' in source
    assert 'return load("", { initial: true });' in source
    assert 'existingDetail.appendChild(loading)' in source
    assert 'if (requestId !== requestSequence) return data' in source


def test_country_detail_loading_is_inline_and_reduced_motion_safe():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert ".ngi-detail-loading" in styles
    assert "@keyframes ngi-detail-spin" in styles
    assert "@media(prefers-reduced-motion:reduce)" in styles


def test_world_map_country_names_use_active_ko_en_ja_locale():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert "const localizedCountryName = (country) =>" in source
    assert "new Intl.DisplayNames([locale], { type: \"region\" })" in source
    assert "window.NEXUS_I18N?.getLocale?.()" in source


def test_selected_trend_draws_only_timestamp_backed_observation_routes_on_world_map():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert 'data-map-propagation-routes' in source
    assert 'entry.timestamp_basis === "source_observed_at"' in source
    assert 'const routeCodes = []' in source
    assert 'ngi-propagation-route' in source and 'marker-end="url(#ngi-map-route-arrow)"' in source
    assert "does not establish causal propagation" in (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert "@keyframes ngi-route-flow" in styles


def test_duplicate_country_collection_card_is_removed_from_map_first_dashboard():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'aria-label="Country coverage"' not in source
    assert '글로벌 트렌드 확산 지도' in source
    assert '날짜별 관측 기록 재생' in source


def test_market_metrics_and_evidence_timestamps_follow_selected_locale():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'const activeLocale = () => window.NEXUS_I18N?.getLocale?.()' in source
    assert 'new Intl.NumberFormat(activeLocale(),' in source
    assert 'new Intl.DateTimeFormat(activeLocale(),' in source


def test_locale_change_relabels_map_tooltips_and_refreshes_selected_market_metrics():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'document.addEventListener("nexus:localechange"' in source
    assert 'node.querySelector("title")' in source
    assert 'localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code))' in source
    assert 'render(detached, currentData, selectTrend, pipeline, currentRegion' in source
    assert 'liveDetail.replaceWith(nextDetail)' in source
