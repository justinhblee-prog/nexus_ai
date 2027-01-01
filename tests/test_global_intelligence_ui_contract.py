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
    assert "window.NEXUS_I18N?.apply(root)" in source
    assert 'data-i18n="글로벌 트렌드 데이터를 불러오는 중…"' in source
    assert 'root.querySelectorAll(".ngi-detail-loading[data-i18n], .ngi-loading-label[data-i18n], [data-gdelt-evidence][data-i18n]")' in source
    # Country selection is served from the loaded session snapshot: no per-country
    # loading box or busy state is created when a country is clicked.
    assert 'loading.setAttribute("data-i18n", "선택 국가 데이터를 불러오는 중…")' not in source
    assert "const snapshot = samplePayload || localSnapshotFor(normalizedRegion);" in source
    assert "applyRegionView(payload, normalizedRegion);" in source


def test_workspace_network_loader_tracks_api_supabase_and_local_services():
    workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    assert 'id="nexus-network-loading"' in workspace
    assert 'role="status" aria-live="polite" aria-hidden="true" hidden' in workspace
    assert "requestUrl.pathname.startsWith('/api/')" in workspace
    assert "supabaseDataEndpoint=/^" in workspace
    assert "(?:auth|rest|storage|functions)" in workspace
    assert "v1(?:" in workspace
    for port in ("8503", "8765", "8766", "11434"):
        assert f"127.0.0.1:{port}" in workspace
        assert f"localhost:{port}" in workspace
    assert "activeNetworkRequests+=1" in workspace
    assert "activeNetworkRequests=Math.max(0,activeNetworkRequests-1)" in workspace
    assert 'dictionaries.en["데이터 불러오는 중…"]' in i18n
    assert 'dictionaries.ja["데이터 불러오는 중…"]' in i18n


def test_global_intelligence_loading_animation_respects_reduced_motion():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert "@keyframes ngi-loading-sheen" in styles
    assert "animation:ngi-loading-sheen" in styles
    assert "@media(prefers-reduced-motion:reduce)" in styles
    assert "#global-intelligence-root .ngi-loading-skeleton span{animation:none" in styles
    assert ".ngi-map-points circle,.ngi-map-points text{pointer-events:none}" in styles


def test_country_selection_renders_adjacent_market_intelligence_panel():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert 'class="ngi-map-layout"' in source
    # The 2026-12-18 artwork pass adds an is-idle modifier while the rail waits for a
    # country, so the panel is matched by its data hook plus the base class.
    assert 'class="ngi-map-detail${selectedRegion ? "" : " is-idle"}" data-map-detail' in source
    assert 'data-map-summary' in source
    assert 'ngi-map-detail-metrics' in source
    assert 'ngi-map-detail-trends' in source
    assert 'point.addEventListener("click", selectCountry)' in source
    assert '.ngi-market-map .ngi-map-layout{display:grid' in styles
    assert '@media(max-width:760px){.ngi-market-map .ngi-map-layout' in styles


def test_unconfigured_country_detail_copy_is_translated_in_all_locales():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert "summary.dataset.i18n = unconfiguredSummary; summary.textContent = tr(unconfiguredSummary);" in source
    for label in ("최신 신호", "이력 관측", "수집 소스", "이 국가의 수집 데이터가 구성되어 있지 않습니다."):
        assert label in source
        assert f'dictionaries.en["{label}"]' in locale
        assert f'dictionaries.ja["{label}"]' in locale


def test_unconfigured_country_does_not_show_invented_market_signals():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert "국가 경계만 표시하며 수집 신호를 추정하지 않습니다." in source
    assert 'if (metrics) metrics.innerHTML' in source
    assert 'const marketWords = detail.querySelector(".ngi-market-word-list");' in source
    assert 'if (marketWords) marketWords.innerHTML' in source
    assert 'if (wordInsight) { wordInsight.dataset.i18n = noWords;' in source
    assert 'if (naverButton) naverButton.disabled = true;' in source
    assert 'if (naverResults) { naverResults.innerHTML' in source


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
    import json
    import re

    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    match = re.search(r"const dictionaries=(\{.*?\});", source, re.S)
    assert match is not None
    dictionaries = json.loads(match.group(1))
    assignment_pattern = r'dictionaries\.(en|ja)\[("(?:[^"\\]|\\.)*")\]\s*=\s*("(?:[^"\\]|\\.)*")\s*;'
    for locale, raw_key, raw_value in re.findall(assignment_pattern, source):
        dictionaries[locale][json.loads(raw_key)] = json.loads(raw_value)
    assert set(dictionaries["en"]) == set(dictionaries["ja"])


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


def test_country_detail_counts_provider_source_name_and_legacy_source_fields():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'String(trend.source_name || trend.source || "").trim()' in source


def test_country_detail_filters_trends_to_selected_market_only():
    assert "const selectedMarketTrends = selectedRegion" in (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'String(trend.country_code || trend.region || "").trim().toUpperCase() === selectedRegion' in source
    assert "selectedMarketTrends.map((trend, index)" in source
    assert "const MARKET_TOP_LIMIT = 10;" in source
    assert "selectedMarketFreshTrends.length : null" in source


def test_agreed_dashboard_uses_map_first_command_center_hierarchy():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    # The world map is the primary intelligence surface; cross-market panels
    # follow it instead of competing for the map's right-hand detail rail.
    assert "#global-intelligence-root .ngi-map-intelligence{\n  display:grid;\n  grid-template-columns:minmax(0,1fr);" in styles
    assert "#global-intelligence-root .ngi-market-map .ngi-map-layout{\n  grid-template-columns:minmax(0,1.72fr) minmax(270px,.78fr);" in styles
    # The 2026-12-18 artwork pass adds an is-idle modifier while the rail waits for a
    # country, so the panel is matched by its data hook plus the base class.
    assert 'class="ngi-map-detail${selectedRegion ? "" : " is-idle"}" data-map-detail' in source
    assert "class=\"ngi-section ngi-cross-market\"" in source
    assert "class=\"ngi-section ngi-cross-language\"" in source
    assert "@media(max-width:900px)" in styles
    assert "@media(max-width:620px)" in styles


def test_market_replay_displays_only_comparable_daily_observation_change():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'row.comparison_status === "comparable_adjacent_day"' in source
    assert 'tr("전일 대비")' in source
    assert 'tr("비교 기준 없음")' in source
    assert 'pct(row.day_over_day_change_pct)' in source


def test_cross_market_cards_render_descriptive_market_timing_metrics():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'item.market_metrics' in source
    assert 'metric?.observation_count' in source
    assert 'first_observation_gap' in source
    assert '최초 관측 차이' in source
    assert '기술적 순서, 인과관계 아님' in source


def test_evidence_timeline_never_interleaves_different_timestamp_clocks():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'const clockOrder = (basis) => basis === "source_observed_at" ? 0' in source
    assert 'basis === "signal_record_created_at" ? 1 : 2;' in source
    assert 'if (aBasis !== bBasis) return aBasis - bBasis;' in source
    assert 'entry.timestamp_basis === "source_observed_at"' in source
    assert 'entry.timestamp_basis === "signal_record_created_at"' in source
    assert ': "혼합 시간 기준";' in source
    assert 'tr("시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님")' in source


def test_evidence_timeline_has_play_pause_and_speed_controls():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'data-evidence-play' in source
    assert 'data-evidence-speed' in source
    assert 'window.setInterval' in source
    assert 'window.clearInterval' in source
    assert 'play.setAttribute("aria-pressed"' in source


def test_replacing_selected_trend_stops_previous_evidence_replay_timer():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    stop_before_replace = source.index("propagationPanel.__nexusStopEvidenceReplay?.();")
    replace_panel = source.index("propagationPanel.innerHTML =", stop_before_replace)
    timer_cleanup = source.index("propagationPanel.__nexusStopEvidenceReplay = stopReplay;")
    assert stop_before_replace < replace_panel < timer_cleanup

    stop_body_start = source.index("const stopReplay = () => {")
    stop_body_end = source.index("\n        };", stop_body_start)
    stop_body = source[stop_body_start:stop_body_end]
    assert stop_body_start < timer_cleanup
    assert "window.clearInterval(replayTimer)" in stop_body
    assert "replayTimer = null;" in stop_body
    assert 'play.setAttribute("aria-pressed", "false")' in stop_body
    assert 'play.textContent = tr("재생")' in stop_body


def test_cross_market_evidence_cards_expose_immutable_observation_ids():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'typeof entry.evidence_id === "string"' in source
    assert 'title="Immutable observation evidence identifier"' in source
    assert source.count('ID: ${esc(evidenceId)}') >= 2


def test_evidence_backed_map_routes_have_visible_keyboard_focus():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'tabindex="0" focusable="true" role="img" aria-label="${esc(title)}"' in source
    assert ".ngi-propagation-route:focus-visible{stroke:#fff;stroke-width:4" in styles


def test_selected_trend_propagation_panel_is_mounted_in_dashboard_dom():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'data-propagation-panel' in source
    assert '<div class="ngi-map-intelligence">${mapMarkupWithPipeline}</div>' in source
    assert 'const mapMarkupWithPipeline = mapMarkup.replace("<!--NGI_PIPELINE_SLOT-->", pipelineOverviewMarkup);' in source
    # these panels keep their data but now render inside the collapsed detail drawer
    assert '<details class="ngi-intel-drawer" data-intel-drawer>' in source
    assert '${trendPropagationPanel}${intelligencePanels}${sourceHealthPanel}' in source
    assert '${crossMarketMarkup}${crossLanguageMarkup}${identityCandidateMarkup}' in source
    assert 'const propagationPanel = root.querySelector("[data-propagation-panel]")' in source
    assert 'const showPropagation = (trend) =>' in source
    assert 'propagationPanel.innerHTML =' in source


def test_selected_market_analysis_uses_measured_momentum_and_source_data():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert "const selectedMarketMomentum = selectedMarketFreshTrends" in source
    assert "selectedMarketMomentum.filter((trend) => trend._velocity > 0)" in source
    assert "selectedMarketMomentum.filter((trend) => trend._velocity < 0)" in source
    assert "selectedMarketSources" in source and "selectedMarketLeadingCategory" in source
    assert "selectedMarketLeaders" in source and "${selectedMarketAnalysisMarkup}" in source
    assert ".ngi-market-analysis-grid" in styles
    assert "변화율 자료 미제공" in source


def test_unconfigured_country_clears_selected_market_analysis():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'const analysis = detail.querySelector(".ngi-market-analysis")' in source
    assert "if (analysis) analysis.innerHTML" in source


def test_selected_market_analysis_copy_is_localized_in_english_and_japanese():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for phrase in ("시장 변화 분석", "변화율 측정", "상승 신호", "하락 신호", "주요 카테고리", "관측 출처 수", "시장 내 주요 변화 신호"):
        assert phrase in source

def test_selected_market_analysis_renders_every_label_through_locale_translation():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    for phrase in (
        "시장 변화 분석", "변화율 측정", "상승 신호", "하락 신호",
        "주요 카테고리", "관측 출처 수",
        "변화율이 실제 제공된 신호만 집계합니다.",
        "시장 내 주요 변화 신호", "변화율 자료 미제공",
        "제목 미확인", "상승", "하락", "유지",
    ):
        assert f'tr("{phrase}")' in source
    assert 'aria-label="${esc(tr("시장 변화 분석"))}"' in source

class TestGlobalIntelligenceDynamicCopyTranslations(unittest.TestCase):
    def test_remaining_global_intelligence_dynamic_copy_is_translated_in_english_and_japanese(self):
        import json
        import re
    
        source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        match = re.search(r"const dictionaries=(\{.*?\});", source, re.S)
        assert match is not None
        dictionaries = json.loads(match.group(1))
        # The dictionaries are extended by assignments later in i18n.js.
        # Include those runtime additions rather than testing only the literal.
        assignment_pattern = r'dictionaries\.(en|ja)\[("(?:[^"\\]|\\.)*")\]\s*=\s*("(?:[^"\\]|\\.)*")\s*;'
        for locale, raw_key, raw_value in re.findall(assignment_pattern, source):
            dictionaries[locale][json.loads(raw_key)] = json.loads(raw_value)
    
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
            "글로벌 트렌드 인텔리전스", "전 세계 핵심 단어와 국가별 확산 흐름",
            "전 세계 주요 단어", "국가별 주요 단어",
            "단어를 선택하면 관련 트렌드와 국가를 확인할 수 있습니다.",
            "아직 수집된 트렌드 단어가 없습니다.",
                "단어 크기 = 관측 건수 · 색상과 강조 = 관측 국가 수 · 오른쪽 단어를 선택하면 관련 트렌드를 확인할 수 있습니다.",
                "전 세계 트렌드 단어 구름", "국가별 트렌드 단어", "세계 시장 지도",
                "글로벌 트렌드 인텔리전스 대시보드", "NEXUS / 글로벌 트렌드 인텔리전스",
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
            "기록 시각 미제공",
            "최신 신호 관측",
            "과거 신호만 있음 · 최신 수집 확인 필요",
            "수집 완료 · 신호 없음",
            "소스 수집 실패",
            "수집 대상 · 아직 미관측",
            "수집 대상 미설정",
            "상태 미확인",
            "카테고리 미분류",
            "제목 미확인",
            "변화율 자료 미제공",
            "이번 요청에서 검사한 시장: ",
            " · 대체 수집 대상: ",
            "성공 소스",
            "확인 필요한 소스",
            "지역 미확인",
            "이번 수집 기록에 등록된 피드 실패가 없습니다. 이는 소스의 상시 가용성을 보장하지 않습니다.",
            "시장 관측 날짜 선택",
            "시장별 날짜 관측 이력이 없어 재생할 데이터가 없습니다.",
            "날짜별 전체 시장 관측 건수",
            "실제 관측 이력이 쌓이면 날짜별 글로벌 추이가 표시됩니다. 아직 그래프를 만들 관측 데이터가 없습니다.",
            "출처 상태 미확인",
            " · 이전 관측",
            "트렌드 승인 대기",
            "제작 진행 / 대기",
            "최종 검토 대기",
            "게시 완료",
            "제목 미정",
            "제작 대기",
            "연결된 제작 작업이 없습니다. 트렌드를 선택해 제작 흐름을 시작하세요.",
            "관측 출처 열기: ",
            " · 링크 미제공",
            "공통 관측 트렌드 선택: ",
            "시장별 관측 출처",
            "시장별 출처 근거 미제공",
            "여러 국가에서 공통으로 관측된 트렌드가 아직 없습니다.",
            "검증된 다국어 주제 선택: ",
            "언어별 원문 관측",
            "원문 근거 미제공",
            "검증 방식: ",
            " · 동일 엔티티 식별이며 전파 인과관계가 아닙니다",
            "다국어 동일 주제 분석",
            "검증된 다국어 주제 연결 근거가 아직 없습니다.",
            "다국어 식별 메타데이터 스키마가 아직 활성화되지 않았습니다. 기존 국가별 관측은 계속 표시됩니다.",
            "공통 엔티티 문자열이 발견된 검토 후보입니다. 동일 주제 또는 전파를 증명하지 않습니다.",
            "공통 고유명사 기반의 조사 후보입니다. 검토 전까지 canonical ID를 부여하지 않으며 전파 증거로 취급하지 않습니다.",
            "수집 성공",
            "미분류",
            "실제 관측된 지역 데이터가 아직 없습니다.",
            "확인된 소스 상태가 없습니다.",
            "실제 수집된 트렌드 신호가 아직 없습니다.",
            "국가별 신호와 수집 상태를 한눈에 비교하고 승인된 트렌드만 제작으로 전달합니다.",
            "관측 시각 없음 · 데이터 대기 중",
            "관측 시장",
            "글로벌 관측 추이",
            "실제 저장된 시장별 관측 건수의 합계이며, 조회수나 인기도 점수가 아닙니다.",
            "일 관측 이력",
            "이력 대기 중",
            "카테고리별 신호 분포",
            "전체 국가",
            "전체 카테고리",
            "표시할 트렌드 데이터가 없습니다. 수집된 실제 소스가 연결되면 이곳에 표시됩니다.",
            "개 표시 / 조회된 ",
            " · 전체 관측 ",
            "이 날짜에 저장된 시장별 관측이 없습니다.",
            "근거 설명 미제공",
            "정규화 제목 일치",
            "매칭 방식 미확인",
            "시장 미확인",
            "출처 관측 시각",
            "신호 저장 시각 · 출처 관측 시각 미제공",
            "기록 시각 미확인",
            "시간상 가장 이른 기록",
            "이 시장의 첫 관측",
            "추가 관측",
            " · 기준 기록 이후 ",
            "시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님",
            "관측 기록 타임라인",
            "관측 순서 탐색",
            "저장된 기록 ",
            "관측 기록 순서 선택",
            "첫 번째 기록을 선택했습니다. 순서는 관측 시각의 정렬이며 전파 경로를 의미하지 않습니다.",
            "현재 자료에서는 이 주제의 다중 시장 관측 관계가 확인되지 않았습니다. 다른 시장의 데이터가 없다는 뜻은 아니며, 확인 가능한 근거가 부족합니다.",
            "관측 시장 지도에서 보기",
            "선택 트렌드 뉴스 근거 조회 · 최근 7일",
            "관측 사실과 전파 가설을 분리해 표시합니다.",
            "뉴스 근거 조회 중…",
            "GDELT 뉴스 출처를 조회하고 있습니다. 요청 간격 제한이 적용됩니다.",
            "선택한 기간에 확인 가능한 뉴스 기사 근거가 없습니다.",
            "출처 국가 미제공",
            "언어 미제공",
            "원문 링크 미제공",
            "기사 언급 근거이며, 트렌드 발원·인기도·국가 간 전파 인과관계를 증명하지 않습니다. 결과는 저장되지 않았습니다.",
            "뉴스 근거를 조회하지 못했습니다.",
            "다시 조회 · 최근 7일",
            "현재 표시된 신호 목록에서 이 canonical ID의 개별 관측을 찾을 수 없습니다.",
            "승인 요청에 필요한 개별 출처 신호가 아직 없습니다.",
            "뉴스 근거 조회가 비활성화되어 있습니다.",
            "이 작업공간의 뉴스 근거 조회 권한을 확인할 수 없습니다.",
            "뉴스 근거 조회에 실패했습니다. 잠시 후 다시 시도해 주세요.",
            "현재 구성된 수집 대상 시장에 포함되지 않았습니다. 국가 경계만 표시하며 수집 신호를 추정하지 않습니다.",
            "이 국가의 수집 데이터가 구성되어 있지 않습니다.",
            "트렌드 데이터를 불러오지 못했습니다.",
            "다시 시도",
            "선택 시장의 수집 현황을 불러왔습니다.",
            "지도에서 국가를 선택하면 수집 상태와 해당 시장의 트렌드를 이 패널에서 확인할 수 있습니다.",
            "선택 시장에서 반환된 트렌드 신호가 없습니다.",
            "국가를 선택하면 해당 시장의 주요 트렌드가 표시됩니다.",
            "최신 신호",
            "이력 관측",
            "수집 소스",
            "수집·제작 실패",
            "검수 대기",
            "승인 요청",
            "단일 시장 관측",
            "다중 시장 공통 관측",
            "커버리지 미확인",
            "수치 미제공",
            "실패",
            "관측 시각 미제공",
        )
        for locale in ("en", "ja"):
            for phrase in required_copy:
                assert dictionaries[locale].get(phrase), f"Missing {locale} translation: {phrase}"
                assert dictionaries[locale][phrase] != phrase
    
def test_dynamic_global_intelligence_counts_and_evidence_copy_have_locale_formatters():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    for fragment in (
        "변화율 측정",
        "개 국가 경계",
        "개 수집 대상 시장",
        "개 작업",
        "개 시장 ·",
        "개 표시 / 조회된",
        "검증 방식:",
        "시장 간 매칭 기준:",
        "저장된 기록",
        "Measured change",
        "country outlines",
        "か国の国境",
    ):
        assert fragment in source

    assert "function translateText(core)" in source
    assert "translate:translateText" in source
    assert "Failed to load country data. " in source
    js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'window.NEXUS_I18N?.translate?.("트렌드 데이터를 불러오지 못했습니다.")' in js
    assert "국가 데이터를 불러오지 못했습니다." not in js
    assert "const translated=translateText(core);" in source
    assert "Measured change" in source
    assert "変化率の測定" in source


def test_dynamic_copy_translation_is_shared_by_text_and_accessibility_attributes():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    assert "const translated=translateText(core);" in source
    assert "const next=translateText(state.source);" in source
    assert "const attributes=['title','placeholder','aria-label','alt'];" in source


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
            r"/^(.+) · (.+)개 관측$/",
            r"/^(.+) · (.+)개 관측 · (.+)개 국가$/",
            r"/^(\d+)개 단어$/",
        r"/^1차 승인 요청: (.+)$/",
        r"/^관측 출처 열기: (.+)$/",
        r"/^공통 관측 트렌드 선택: (.+)$/",
        r"/^검증된 다국어 주제 선택: (.+)$/",
        )
        for pattern in required_patterns:
            self.assertIn(pattern, self.source)
        for translation in ("Measured change", "変化率の測定", "country outlines", "か国の国境"):
            self.assertIn(translation, self.source)

    def test_dynamic_translation_is_shared_by_text_and_accessibility_attributes(self):
        self.assertIn("function translateText(core)", self.source)
        self.assertIn("const translated=translateText(core);", self.source)
        self.assertIn("const next=translateText(state.source);", self.source)
        self.assertIn("const attributes=['title','placeholder','aria-label','alt'];", self.source)
        self.assertIn("translateText(method)", self.source)
        self.assertIn("translateText(label)", self.source)


def test_global_dashboard_shell_is_korean_and_compact_above_map():
    workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '<h1 id="heading">Global Intelligence</h1>' in workspace
    # the page title reads GLOBAL INTELLIGENCE on the dashboard, as in the approved artwork
    assert "\u200b" not in workspace
    assert 'id="global-intelligence-root"' in workspace
    assert 'id="header-layout"' in workspace
    assert ".top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:12px}" in workspace
    # one slim header row: the compact controls live in the header, not a second toolbar
    assert "#view-dashboard>.dashboard-toolbar{display:none!important}" in workspace
    assert "#view-dashboard > .market-hero" in workspace
    assert "display:none !important;" in workspace

def test_global_word_cloud_is_the_primary_world_map_visual():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert "const tokenizeTrendTopic = (value) =>" in source
    assert "const collectTrendWords = (items) =>" in source
    assert 'new Intl.Segmenter(activeLocale(), { granularity: "word" })' in source
    assert "data-map-word-cloud" in source
    assert 'data-map-visual-word="${esc(word.term)}"' in source
    assert "data-word-market-codes=" in source
    assert 'class="ngi-market-words"' in source
    assert 'class="ngi-word-insight" data-word-insight' in source
    # The 2026-12-18 one-screen pass puts the 4 KPI tiles directly under the header
    # and the map + market panel right below them.
    kpis_first = source.index('<div class="ngi-kpis">')
    map_after_kpis = source.index('class="ngi-map-intelligence">${mapMarkupWithPipeline}</div>', kpis_first)
    assert kpis_first < map_after_kpis
    assert ".ngi-map-word.is-global" in styles
    assert ".ngi-map-word.is-selected-market" in styles
    assert "aspect-ratio:2 / 1" in styles
    assert "#global-intelligence-root .ngi-shell>.ngi-header{padding:8px 14px" in styles
    assert "#global-intelligence-root .ngi-shell{gap:12px}" in styles


def test_country_selection_refreshes_only_the_wide_right_panel_and_keeps_map_mounted():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    load_start = source.index('const load = async (region = "", options = {})')
    load_end = source.index('root.__nexusRefreshIntelligence = () => {', load_start)
    load_block = source[load_start:load_end]
    assert 'const applyRegionView = (data, normalizedRegion) => {' in source
    assert 'const detached = document.createElement("div")' in source
    assert 'if (nextSide && liveSide) liveSide.replaceWith(nextSide);' in source
    assert 'if (nextWordCloud && liveWordCloud) liveWordCloud.replaceWith(nextWordCloud);' in source
    assert 'if (nextPropagationPanel && livePropagationPanel) livePropagationPanel.replaceWith(nextPropagationPanel);' in source
    assert 'return load("", { initial: true });' in source
    local_start = load_block.index('if (!globalReload) {')
    local_end = load_block.index('const requestId = ++requestSequence;', local_start)
    local_block = load_block[local_start:local_end]
    assert 'applyRegionView(payload, normalizedRegion);' in local_block
    assert 'fetchIntelligence' not in local_block
    assert 'ngi-detail-loading' not in local_block
    assert 'aria-busy' not in local_block
    assert 'if (requestId !== requestSequence) return data' in load_block
    assert 'errorBox.className = "ngi-error"' in source
    assert 'errorBox.setAttribute("role", "alert")' in source
    assert 'heading.setAttribute("data-i18n", "트렌드 데이터를 불러오지 못했습니다.")' in source
    assert 'retry.setAttribute("data-i18n", "다시 시도")' in source
    assert 'errorBox.append(heading, message, retry)' in source
    assert 'root.replaceChildren(errorBox)' in source
    assert 'root.innerHTML = \'<div class="ngi-error"' not in source
    assert 'retry.addEventListener("click", () => load(normalizedRegion, { initial: true }))' in source
    assert 'summary.textContent = (window.NEXUS_I18N' not in source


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


def test_selected_trend_draws_only_explicit_evidence_backed_market_relationships():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert 'data-map-propagation-routes' in source
    assert 'Array.isArray(data.relationships) ? data.relationships : []' in source
    assert 'shared?.relationships' not in source
    assert '["source_link", "documented_association"].includes(relationship?.kind)' in source
    assert 'relationship?.status === "observed_relationship"' in source
    assert 'const relationGlyph = isDirectedSourceLink ? "→" : "—";' in source
    assert 'const selectedEvidenceIds = new Set' in source
    assert 'const selectedEvidenceMarkets = new Set' in source
    assert 'evidenceIds.length >= 2 && evidenceIds.every((id) => selectedEvidenceIds.has(id))' in source
    assert 'selectedEvidenceMarkets.has(from) && selectedEvidenceMarkets.has(to)' in source
    assert 'const routeCodes = []' not in source
    assert 'ngi-propagation-route is-evidence-backed' in source
    assert 'const isDirectedSourceLink = relationship.kind === "source_link"' in source
    assert 'data-relationship-kind="${esc(relationship.kind)}"' in source
    assert "const particleMarkup = isDirectedSourceLink" in source
    assert '<animateMotion dur="4s" begin="${revealDelay}ms" repeatCount="indefinite" rotate="auto"><mpath href="#${routeId}"></mpath></animateMotion>' in source
    assert ".ngi-propagation-particle{pointer-events:none" in styles
    assert "@media(prefers-reduced-motion:reduce){#global-intelligence-root .ngi-propagation-particle{display:none}}" in styles
    assert 'marker-end="url(#ngi-map-route-arrow)"' in source
    assert 'tabindex="0" focusable="true" role="img" aria-label="${esc(title)}"' in source
    assert 'data-map-propagation-routes aria-hidden="true"' not in source
    assert "국가 간 연결 근거가 없어 지도에 전파 경로를 그리지 않습니다." in source
    assert "시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님" in (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    assert "@keyframes ngi-route-flow" in styles
    assert "@keyframes ngi-route-reveal" in styles
    assert 'pathLength="1"' in source
    assert "stroke-dasharray:.08 .04;stroke-dashoffset:1" in styles
    assert "@keyframes ngi-route-flow{to{stroke-dashoffset:-.06}}" in styles
    assert 'data-route-order="${routeIndex + 1}"' in source
    assert 'style="--ngi-route-delay:${revealDelay}ms"' in source
    assert "Math.min(routeIndex * 180, 1800)" in source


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
    assert 'render(detached, liveData, selectTrend, pipeline, liveRegion' in source
    assert 'liveDetail.replaceWith(nextDetail)' in source

class TestGlobalIntelligenceFunctionContracts(unittest.TestCase):
    """Run pytest-style module contracts under the repository's unittest CI."""

    def test_global_intelligence_empty_loading_and_evidence_copy_is_localized(self):
        source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        required = [
        '이번 수집 기록에 등록된 피드 실패가 없습니다. 이는 소스의 상시 가용성을 보장하지 않습니다.',
        '실제 관측 이력이 쌓이면 날짜별 글로벌 추이가 표시됩니다. 아직 그래프를 만들 관측 데이터가 없습니다.',
        '연결된 제작 작업이 없습니다. 트렌드를 선택해 제작 흐름을 시작하세요.',
        '여러 국가에서 공통으로 관측된 트렌드가 아직 없습니다.',
        '검증된 다국어 주제 연결 근거가 아직 없습니다.',
        '다국어 식별 메타데이터 스키마가 아직 활성화되지 않았습니다. 기존 국가별 관측은 계속 표시됩니다.',
        '공통 고유명사 기반의 조사 후보입니다. 검토 전까지 canonical ID를 부여하지 않으며 전파 증거로 취급하지 않습니다.',
        '실제 관측된 지역 데이터가 아직 없습니다.',
        '확인된 소스 상태가 없습니다.',
        '실제 수집된 트렌드 신호가 아직 없습니다.',
        '콘텐츠 카테고리 분포',
        '카테고리별 신호 분포',
        '전체 국가',
        '전체 카테고리',
        '표시할 트렌드 데이터가 없습니다. 수집된 실제 소스가 연결되면 이곳에 표시됩니다.',
        '이 단어와 연결된 개별 관측 신호가 없습니다.',
        '이 날짜에 저장된 시장별 관측이 없습니다.',
        '관측 시장 지도에서 보기',
        '관측 사실과 전파 가설을 분리해 표시합니다.',
        '글로벌 트렌드 데이터를 불러오는 중…',
        '이 국가의 수집 데이터가 구성되어 있지 않습니다.',
        '트렌드 데이터를 불러오지 못했습니다.',
        '다시 시도',
        '선택 단어',
            "시장 변화 분석",
            "상승 신호",
            "하락 신호",
            "주요 카테고리",
            "변화율이 실제 제공된 신호만 집계합니다.",
            "시장 내 주요 변화 신호",
            "상승",
            "하락",
            "유지",
            "변화율 자료 미제공",
            "공개 피드 수집 상태",
            "성공 소스",
            "실패 소스",
            "수집 신호",
            "저장된 일별 관측만 표시합니다. 미수집 날짜·시장은 0으로 보간하지 않습니다.",
            "시장별 날짜 관측 이력이 없어 재생할 데이터가 없습니다.",
            "시장 관측 날짜 선택",
            "글로벌 관측 추이",
            "시장 선택 대기",
            "선택 시장의 수집 현황을 불러왔습니다.",
            "지도에서 국가를 선택하면 수집 상태와 해당 시장의 트렌드를 이 패널에서 확인할 수 있습니다.",
            "최신 신호",
            "이력 관측",
            "선택 시장에서 반환된 트렌드 신호가 없습니다.",
            "국가를 선택하면 해당 시장의 주요 트렌드가 표시됩니다.",
            "최신 신호 관측",
            "과거 신호만 있음",
            "수집 완료 · 신호 없음",
            "수집 대상 미설정",
            "수집 대상 · 아직 미관측",
            "전체 작업 진행 현황",
            "워크스페이스 작업 API와 승인 목록 기준",
            "수집·제작 실패",
            "검수 대기",
            "승인 요청",
            "승인·전결 관리 ↗",
            "공통 관측 트렌드 선택: ",
            "시장별 관측 출처",
            "다국어 동일 주제 분석",
            "명시적 canonical ID와 근거가 있는 항목만 묶습니다. 번역 유사도나 동시 유행만으로는 자동 통합하지 않습니다.",
            "다국어 엔티티 검토 후보",
            "트렌드 카드 선택 대기",
            "선택 트렌드 글로벌 전파 분석",
            "지역별 주요 관측",
            "수집된 주요 신호",
            "조건에 맞는 트렌드가 없습니다. 필터를 변경하거나 초기화하세요.",
            "관측 순서 탐색",
            "관측 기록 타임라인",
            "시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님",
            "첫 번째 기록을 선택했습니다. 순서는 관측 시각의 정렬이며 전파 경로를 의미하지 않습니다.",
            "관측 기록 순서 선택",
            "동일 제목(공백·대소문자 정규화)이 ",
            "개 시장에서 관측되었습니다. 이는 어휘 기반 공통 관측 현황이며, 국가 간 전파 순서·인과관계 또는 의미상 동일 주제를 입증하지 않습니다.",
        ]
        for korean in required:
            with self.subTest(korean=korean):
                self.assertIn(f'dictionaries.en["{korean}"]=', source)
                self.assertIn(f'dictionaries.ja["{korean}"]=', source)


def _bind_global_intelligence_contract(test):
    def run(self):
        test()
    return run


def test_global_intelligence_accessible_aria_labels_are_localized_in_japanese():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    expected = {
        "Selected trend propagation": "選択したトレンドの拡散分析",
        "Markets with the same observed topic": "同じトピックが観測された市場",
        "Chronological source observations": "出典の時系列観測",
    }

    for phrase, translation in expected.items():
        assert f'dictionaries.ja["{phrase}"]="{translation}"' in source

for _contract_name, _contract_test in tuple(globals().items()):
    if _contract_name.startswith("test_") and callable(_contract_test):
        setattr(
            TestGlobalIntelligenceFunctionContracts,
            _contract_name,
            _bind_global_intelligence_contract(_contract_test),
        )


def test_global_intelligence_source_link_and_first_observation_suffix_are_localized():
    source = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    expected = {
        "원문 ↗": ("Original ↗", "原文 ↗"),
        "· 최초 관측": ("· First observed", "· 初回観測"),
    }
    for korean, (english, japanese) in expected.items():
        assert f'dictionaries.en["{korean}"]="{english}"' in source
        assert f'dictionaries.ja["{korean}"]="{japanese}"' in source


def test_browser_smoke_exercises_real_pointer_hit_inside_country_shape():
    smoke = (ROOT / "integration_tests" / "hosted_global_intelligence_smoke.mjs").read_text(encoding="utf-8")

    assert "path.getBBox()" in smoke
    assert 'typeof path.isPointInFill !== "function"' in smoke
    assert "point.matrixTransform(matrix)" in smoke
    assert 'usaPath.click({ position: pointerTarget })' in smoke
    assert "A real pointer click inside the USA country shape did not select that country" in smoke

def test_decorative_propagation_routes_do_not_block_country_pointer_hits():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert ".ngi-map-propagation-routes{pointer-events:none}" in styles



def test_global_map_labels_and_region_names_use_active_locale():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    for key in (
        "세계 시장 지도", "글로벌 트렌드 확산 지도", "아메리카", "유럽·아프리카",
        "아시아·태평양", "시장 분석", "최신 신호 관측", "과거 신호만 있음",
        "수집 완료 · 신호 없음", "수집 대상 · 아직 미관측",
    ):
        assert f'tr("{key}")' in source or f'tr(\'{key}\')' in source
    assert 'aria-label="${esc(tr("세계 시장 지도"))}"' in source

def test_map_and_big_data_keyword_visualization_are_separate_layers():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    map_start = source.index('const mapMarkup =')
    map_end = source.index('const wordAnalyticsMarkup =', map_start)
    map_markup = source[map_start:map_end]
    assert 'data-map-word-cloud' not in map_markup
    assert 'ngi-map-word-cloud' not in map_markup
    assert 'const wordAnalyticsMarkup =' in source
    analytics_end = source.index('const jobs = Array.isArray(pipeline.jobs)', map_end)
    assert 'data-map-word-cloud' in source[map_end:analytics_end]
    assert 'class="ngi-word-analytics-layout"' in source
    assert 'class="ngi-word-ranking"' in source
    assert '$' + '{wordAnalyticsMarkup}' in source
    assert 'collectTrendWords(wordCloudItems)' in source
    assert 'word.count' in source and 'word.marketCount' in source
    assert '#global-intelligence-root .ngi-word-analytics .ngi-map-word-cloud' in styles
    assert 'prefers-reduced-motion:reduce' in styles
    assert 'position:relative;inset:auto;transform:none' in styles


def test_keyword_analytics_copy_is_localized_for_all_supported_locales():
    source = (ROOT / "frontend/i18n.js").read_text(encoding="utf-8")
    required = (
        "국가별 신호와 근거가 확인된 전파 경로를 표시합니다. 키워드 분석은 지도와 분리해 아래에서 확인할 수 있습니다.",
        "실제 관측 키워드 분석",
        "수집된 트렌드 제목에서 추출한 키워드입니다. 크기는 관측 트렌드 수, 국가 수는 해당 키워드가 관측된 시장 수를 나타냅니다.",
        "실제 관측 키워드 시각화",
        "관측 빈도 상위 키워드",
        "분석할 실제 키워드 데이터가 없습니다.",
    )
    for phrase in required:
        assert 'dictionaries.en["' + phrase + '"]' in source
        assert 'dictionaries.ja["' + phrase + '"]' in source


def test_market_observation_replay_controls_and_accessibility_are_localized():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locales = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    for key in (
        "시장 관측 이력 재생",
        "날짜별 관측 기록 재생",
        "저장된 일별 관측만 표시합니다. 미수집 날짜·시장은 0으로 보간하지 않습니다.",
        "시장 관측 날짜 선택",
        "시장별 날짜 관측 이력이 없어 재생할 데이터가 없습니다.",
        "이 날짜에 저장된 시장별 관측이 없습니다.",
        "날짜별 전체 시장 관측 건수",
        "세계 시장 지도",
    ):
        assert f'tr("{key}")' in source or f'tr(\'{key}\')' in source

    for key in (
        "날짜별 관측 기록 재생",
        "저장된 일별 관측만 표시합니다. 미수집 날짜·시장은 0으로 보간하지 않습니다.",
        "시장 관측 날짜 선택",
        "시장별 날짜 관측 이력이 없어 재생할 데이터가 없습니다.",
        "이 날짜에 저장된 시장별 관측이 없습니다.",
    ):
        assert f'dictionaries.en["{key}"]' in locales
        assert f'dictionaries.ja["{key}"]' in locales


def test_market_day_replay_animates_evidence_on_the_world_map():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    assert 'data-map-replay-overlay' in source
    map_start = source.index('const mapMarkup =')
    map_end = source.index('const wordAnalyticsMarkup =', map_start)
    map_markup = source[map_start:map_end]
    assert 'class="ngi-map-replay-overlay" data-map-replay-overlay' in map_markup
    assert '</svg><div class="ngi-map-replay-overlay"' in map_markup
    assert 'data-replay-toggle' in source
    assert 'data-replay-speed' in source
    assert 'window.setInterval(tick' in source
    assert 'stopMarketReplay' in source
    assert 'ngi-map-point.is-replay-active .ngi-map-dot' in styles
    assert 'prefers-reduced-motion:reduce' in styles


def test_market_selection_stops_active_map_day_replay():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'mapRoot.addEventListener("nexus:market-selection", () => mapRoot.__nexusStopMarketReplay?.())' in source
    assert source.count('root.dispatchEvent(new CustomEvent("nexus:market-selection"') == 2
    assert '      root.dispatchEvent(new CustomEvent("nexus:market-selection", { detail: { region: normalizedRegion } }));' in source
    assert source.index('root.dispatchEvent(new CustomEvent("nexus:market-selection"') < source.index("currentRegion = normalizedRegion;")
    # Every selection route (pointer, keyboard, delegated early handler, and the 확산
    # 트렌드 chip's __nexusSelectCountry hook) funnels an unconfigured country into the
    # one branch that handles outside coverage.
    assert source.count("selectUnconfiguredMarket(code);") == 4
    assert source.count("if (NEXUS_MARKET_COORDINATES[code]) load(code);") == 2
    assert source.count("else selectUnconfiguredMarket(code);") == 2
    assert 'root.dispatchEvent(new CustomEvent("nexus:market-selection", { detail: { region: code } }))' in source
    assert source.index('root.dispatchEvent(new CustomEvent("nexus:market-selection", { detail: { region: code } }))') < source.index("currentRegion = code;")
    assert source.index('requestSequence += 1; // this branch bypasses load()') < source.index("currentRegion = code;")
    # Unconfigured selection keeps the loaded snapshot (no clearing) so "← Top Markets" works locally.
    branch_start = source.index("const selectUnconfiguredMarket = (inputCode) =>")
    branch_end = source.index("\n    };\n", branch_start)
    assert "currentData = null" not in source[branch_start:branch_end]


def test_evidence_backed_map_routes_and_relationship_copy_are_localized():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locales = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    for phrase in (
        "지도 연결선은 명시적 출처 연결과 근거 ID가 확인된 관계만 표시합니다.",
        "국가 간 연결 근거가 없어 지도에 전파 경로를 그리지 않습니다. 관측 타임라인은 별도로 확인할 수 있습니다.",
        "출처 문서의 직접 연결",
        "문서에 명시된 시장 연관성",
        "관계 근거 문서 ↗",
        "근거 링크 미제공",
        "지도 연결선의 출처 근거",
    ):
        assert f'tr("{phrase}")' in source
        assert f'dictionaries.en["{phrase}"]' in locales
        assert f'dictionaries.ja["{phrase}"]' in locales

    assert 'url.protocol !== "https:"' in source
    assert 'class="ngi-propagation-route is-evidence-backed"' in source
    assert 'relationship?.status === "observed_relationship"' in source
    assert 'aria-label="${esc(tr("동일 주제가 관측된 시장"))}"' in source
    assert 'aria-label="${esc(tr("시간순 출처 관측"))}"' in source
    assert '<strong>${esc(tr("관측 기록 타임라인"))}</strong>' in source
    assert '<strong>${esc(tr("관측 순서 탐색"))}</strong>' in source
    assert 'data-evidence-play ${rawEvidenceTimeline.length < 2 ? "disabled" : ""} aria-pressed="false">${esc(tr("재생"))}' in source
    assert 'play.textContent = tr("일시정지")' in source
    for phrase in ("Markets with the same observed topic", "Chronological source observations"):
        assert phrase in locales


def test_market_replay_controls_and_map_overlay_are_localized():
    locales = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for key in ("관측 이력 재생 대기", "날짜를 선택하면 해당 날짜에 관측된 시장이 지도에서 강조됩니다.", "선택 날짜 관측", "재생", "일시정지", "속도", "재생 속도"):
        assert f'dictionaries.en["{key}"]' in locales
        assert f'dictionaries.ja["{key}"]' in locales


def test_propagation_experience_docs_do_not_describe_timestamp_routes():
    experience = (ROOT / "docs" / "global-trend-propagation-experience.md").read_text(encoding="utf-8")
    assert "It does not draw directional arcs, infer a causal origin, or claim that an earlier recorded observation transmitted the topic to a later market." in experience
    assert "Those capabilities remain gated on explicit source-linked relationships or defensible canonical topic/entity evidence." in experience
    assert "This ledger is intentionally labelled **observation order — not a propagation path**." in experience
    assert "dashed animated paths represent chronological source-observation order" not in experience


def test_selected_market_empty_trend_messages_interpolate_and_localize():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert '${esc(tr("선택 시장에서 반환된 트렌드 신호가 없습니다."))}' in source
    assert '${esc(tr("국가를 선택하면 해당 시장의 주요 트렌드가 표시됩니다."))}' in source
    assert "|| `<p>${esc(tr(\"선택 시장에서 반환된 트렌드 신호가 없습니다.\"))}</p>`" in source
    assert ": `<p>${esc(tr(\"국가를 선택하면 해당 시장의 주요 트렌드가 표시됩니다.\"))}</p>`" in source
    assert "|| '<p>" not in source
    assert ": '<p>" not in source


def test_global_market_map_has_high_contrast_keyboard_focus_indicators():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert ".ngi-country-shape:focus-visible{filter:drop-shadow(0 0 5px #8bdcff)" in styles
    assert ".ngi-country-shape:focus-visible{filter:drop-shadow(0 0 5px #8bdcff);stroke-width:2.8;stroke-opacity:1}" in styles
    assert ".ngi-map-point:focus-visible .ngi-map-pulse" in styles
    assert ".ngi-map-point:focus-visible .ngi-map-dot" in styles
    assert 'point.addEventListener("keydown"' in source
    assert 'event.key === "Enter" || event.key === " "' in source


def test_naver_lookup_busy_animation_respects_reduced_motion():
    styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    assert '#global-intelligence-root .ngi-naver-query[aria-busy="true"]{animation:ngi-naver-pulse 1.15s ease-in-out infinite}' in styles
    assert '@media(prefers-reduced-motion:reduce){#global-intelligence-root .ngi-naver-query[aria-busy="true"]{animation:none}}' in styles

def test_market_selection_listener_uses_latest_replay_controller_after_rerender():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert "mapRoot.__nexusStopMarketReplay = stopMarketReplay;" in source
    assert 'mapRoot.addEventListener("nexus:market-selection", () => mapRoot.__nexusStopMarketReplay?.())' in source
    assert 'mapRoot.addEventListener("nexus:market-selection", stopMarketReplay)' not in source


def test_word_insight_dynamic_states_use_active_locale():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locales = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for copy in (
        "국가 정보 미제공",
        "연관 트렌드 정보가 없습니다.", "선택 단어",
        "이 단어와 연결된 개별 관측 신호가 없습니다.",
    ):
        assert f'tr("{copy}")' in source
        assert f'dictionaries.en["{copy}"]' in locales
        assert f'dictionaries.ja["{copy}"]' in locales
    # Counting units stay dictionary keys through countLabel, never inline text.
    for unit in ("개 관측", "개 국가"):
        assert f'"{unit}")' in source
        assert f'dictionaries.en["{unit}"]' in locales
        assert f'dictionaries.ja["{unit}"]' in locales


def test_market_keyword_empty_state_interpolates_localized_copy():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert ': `<span class="ngi-market-words-empty">${esc(tr("아직 수집된 트렌드 단어가 없습니다."))}</span>`' in source
    assert ': \'<span class="ngi-market-words-empty">${esc(tr("아직 수집된 트렌드 단어가 없습니다."))}</span>\'' not in source

def test_naver_keyword_groups_respect_provider_keyword_length_limit():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'keyword_groups: sourceTopics.map((topic) => { const keyword = topic.slice(0, 100).trim(); return { groupName: keyword, keywords: [keyword] }; })' in source


def test_market_replay_discloses_timestamp_basis_and_blocks_mixed_clock_comparisons():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locales = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    assert 'row.comparison_status === "incomparable_timestamp_basis"' in source
    assert 'row.comparison_status === "mixed_or_missing_timestamp_basis"' in source
    assert 'row.timestamp_basis === "source_observed_at"' in source
    assert 'row.timestamp_basis === "signal_record_created_at"' in source
    for phrase in ("시간 기준 불일치", "출처 관측 시각", "NEXUS 저장 시각", "혼합 시간 기준"):
        assert f'dictionaries.en["{phrase}"]' in locales
        assert f'dictionaries.ja["{phrase}"]' in locales

def test_selected_market_word_insights_stay_scoped_to_selected_market():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert 'const wordSourceTrends = selectedRegion ? selectedMarketFreshTrends : freshTrends;' in source
    assert 'const related = wordSourceTrends.filter((trend) => tokenizeTrendTopic(trend.topic).includes(term));' in source

def test_stale_signals_never_contribute_to_live_map_or_market_momentum():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert "const isFreshSignal = (trend) => trend?.stale !== true && String(trend?.source_status || \"\").trim().toLowerCase() === \"success\";" in source
    assert "const freshTrends = trends.filter(isFreshSignal);" in source
    assert "const selectedMarketFreshTrends = selectedMarketTrends.filter(isFreshSignal);" in source
    assert "selectedMarketFreshTrends.map((trend) => ({ ...trend, _velocity: signalCount(trend.velocity_pct) }))" in source
    assert "const wordCloudItems = selectedRegion ? selectedMarketFreshTrends : freshTrends;" in source
    assert "signals: signalCount(country?.fresh_signal_count)" in source
    assert "?.fresh_signal_count ?? (selectedRegion ? selectedMarketFreshTrends.length : null)" in source
    assert "const wordSourceTrends = selectedRegion ? selectedMarketFreshTrends : freshTrends;" in source
    assert "selectedMarketFreshTrends.length ? \"\" : \"disabled\"" in source


def test_stale_naver_request_cannot_reenable_button_after_market_switch():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    assert "if (button.isConnected && currentRegion === region)" in source
    assert "if (button.isConnected) {\n          button.disabled = false;" not in source

def test_map_country_selection_syncs_country_filter_and_clears_unconfigured_choice():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    load_start = source.index('const load = async (region = "", options = {})')
    load_end = source.index('root.addEventListener("click", async (event) => {', load_start)
    load_block = source[load_start:load_end]

    assert "const countryFilter = root.querySelector('[data-filter=\"country\"]');" in load_block
    assert "option.value === normalizedRegion" in load_block
    assert ' ? [normalizedRegion] : []' in load_block
    assert load_block.index("multiSetValues(countryFilter") < load_block.index("const requestId = ++requestSequence")

def test_country_selection_preserves_map_and_updates_only_right_panels_from_snapshot():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    load_start = source.index('const load = async (region = "", options = {})')
    load_end = source.index('root.__nexusRefreshIntelligence = () => {', load_start)
    load_block = source[load_start:load_end]
    local_start = load_block.index('if (!globalReload) {')
    local_end = load_block.index('const requestId = ++requestSequence;', local_start)
    local = load_block[local_start:local_end]
    assert 'applyRegionView(payload, normalizedRegion);' in local
    assert 'liveSide.replaceWith(nextSide)' in source
    assert 'liveWordCloud.replaceWith(nextWordCloud)' in source
    assert 'livePropagationPanel.replaceWith(nextPropagationPanel)' in source
    assert 'root.replaceChildren(' not in local
    assert 'root.innerHTML =' not in local
    assert 'root.querySelectorAll("[data-map-country]")' in source
    # The wide right panel includes Top Markets (hidden while detail is open) and
    # the "← Top Markets" return control so the list is one local click away.
    assert 'class="ngi-side-top" data-side-top' in source
    assert 'data-market-back' in source


def test_global_map_evidence_and_timeline_copy_has_english_and_japanese_translations():
    i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    required = (
        "국가별 신호와 근거가 확인된 전파 경로를 표시합니다. 키워드 분석은 지도와 분리해 아래에서 확인할 수 있습니다.",
        "시간 기준이 서로 다르거나 누락되어 시장 간 시간 차이를 계산하지 않습니다.",
        "비교 가능한 시장 관측 기록이 2개 미만입니다.",
        "지도 연결선은 명시적 출처 연결과 근거 ID가 확인된 관계만 표시합니다.",
        "국가 간 연결 근거가 없어 지도에 전파 경로를 그리지 않습니다. 관측 타임라인은 별도로 확인할 수 있습니다.",
        "이 연결은 문서에 기록된 시장 간 관계이며, 실제 확산이나 인과관계를 증명하지 않습니다.",
        "검증된 시장 관계",
        "시간순 재생은 전파 경로를 뜻하지 않습니다.",
    )
    for source in required:
        assert f'dictionaries.en["{source}"]' in i18n
        assert f'dictionaries.ja["{source}"]' in i18n


def test_global_intelligence_section_accessible_names_follow_active_locale():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    translated_sections = {
        "NAVER 검색 트렌드 비교",
        "실제 관측 키워드 분석",
        "전체 작업 진행 현황",
        "국가 간 공통 관측 트렌드",
        "다국어 동일 주제 분석",
        "다국어 엔티티 검토 후보",
        "선택 트렌드 글로벌 전파 분석",
        "글로벌 인텔리전스 분석",
    }
    for label in translated_sections:
        assert f'tr("{label}")' in source
        assert f'dictionaries.en["{label}"]' in locale
        assert f'dictionaries.ja["{label}"]' in locale
    assert 'OBSERVED VOCABULARY / DATA LAYER' not in source
    assert 'pending candidates' not in source
    for label in ("발견 신호", "관측 시장", "최신 신호", "과거 신호만", "관측 출처", "시장 수집 범위", "카테고리별 신호 분포"):
        assert f'tr("{label}")' in source
        assert f'dictionaries.en["{label}"]' in locale
        assert f'dictionaries.ja["{label}"]' in locale


def test_naver_country_lookup_button_fails_closed_when_optional_provider_is_disabled():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert "const naverGateEnabled = data.naver_datalab_enabled === true;" in source
    assert 'data-naver-datalab ${naverGateEnabled && selectedMarketFreshTrends.length ? "" : "disabled"}' in source


def test_commercially_restricted_sources_are_explicitly_excluded_and_localized():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for label in ("상업 라이선스 미확인 · 자동 수집 제외", "유료 데이터 제공 · 자동 수집 제외"):
        assert f'tr("{label}")' in source
        assert f'dictionaries.en["{label}"]' in locale
        assert f'dictionaries.ja["{label}"]' in locale

def test_naver_lookup_uses_only_fresh_successful_selected_market_topics():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert '.filter((item) => String(item.country_code || item.region || "").toUpperCase() === region && isFreshSignal(item))' in source

def test_propagation_detail_labels_are_localized_in_all_supported_locales():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for label in (
        "선택 트렌드", "다중 시장 공통 관측", "단일 시장 관측",
        "관측 신호 · 최초 발원 확정 아님", "혼합 시간 기준 · 관측 시각 비교 불가",
        "시장 간 매칭 기준", "출처 미확인", "시간상 가장 이른 출처 관측",
        "이 시장의 첫 출처 관측", "추가 출처 관측",
    ):
        assert f'tr("{label}")' in source
        assert f'dictionaries.en["{label}"]' in locale
        assert f'dictionaries.ja["{label}"]' in locale

def test_propagation_timeline_localized_markup_interpolates_translations():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert '? tr("출처 관측 시각")' in source
    assert 'esc(tr("최초 관측")) + "</em>"' in source
    assert 'esc(tr("링크 미제공")) + "</span>"' in source
    assert "'<span class=" not in source
    assert "'<em class=" not in source

def test_propagation_route_summary_uses_locale_dictionary():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
    for label in ("출처 연결", "문서화된 연관 관계", "전체"):
        assert f'tr("{label}")' in source
        assert f'dictionaries.en["{label}"]' in locale
        assert f'dictionaries.ja["{label}"]' in locale
    assert 'countLabel(relationship.evidence_ids.length, "개 근거")' in source
    assert 'dictionaries.en["개 근거"]' in locale
    assert 'dictionaries.ja["개 근거"]' in locale

def test_naver_prompt_requires_fresh_market_trends():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    assert 'tr(selectedMarketFreshTrends.length ? "조회하면 최근 30일의 검색 관심도 상대지수를 표시합니다." : "비교할 최신 관측 트렌드가 없어 조회할 수 없습니다.")' in source



def test_global_intelligence_map_pipeline_and_market_cards_use_locale_copy():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    for phrase in (
        "1차 승인 요청", "작업 진행 관리", "전체 작업 진행 현황",
        "워크스페이스 작업 API와 승인 목록 기준", "신규 신호",
        "전체 신호", "이전 신호", "수집 출처",
        "신호 저장 시각 · 출처 관측 시각 미제공",
    ):
        assert f'tr("{phrase}")' in source
        assert f'dictionaries.en["{phrase}"]' in locale
        assert f'dictionaries.ja["{phrase}"]' in locale

def test_initial_trend_propagation_panel_uses_locale_translations():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    panel_start = source.index("const trendPropagationPanel =")
    panel_end = source.index("\n    const intelligencePanels =", panel_start)
    panel = source[panel_start:panel_end]

    for phrase in (
        "트렌드 확산 분석",
        "선택 트렌드 글로벌 전파 분석",
        "트렌드 선택 대기",
        "트렌드를 선택하면 실제 관측 시장과 출처를 연결합니다. 시간 순서와 전파 근거가 확인되지 않은 시장 간 방향성은 임의로 그리지 않습니다.",
        "트렌드 카드를 선택해 글로벌 전파 분석을 시작하세요.",
    ):
        assert f'tr("{phrase}")' in panel

def test_locale_change_refreshes_dynamic_map_wordcloud_and_propagation_copy():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    locale_handler = source[source.index('document.addEventListener("nexus:localechange"'):]

    assert 'render(detached, liveData, selectTrend, pipeline, liveRegion' in locale_handler
    assert 'const nextWordCloud = detached.querySelector("[data-map-word-cloud]")' in locale_handler
    assert 'const nextPropagationPanel = detached.querySelector("[data-propagation-panel]")' in locale_handler
    assert 'if (nextWordCloud && liveWordCloud) liveWordCloud.replaceWith(nextWordCloud);' in locale_handler
    assert 'if (nextPropagationPanel && livePropagationPanel) livePropagationPanel.replaceWith(nextPropagationPanel);' in locale_handler


def test_unconfigured_map_country_clears_stale_trend_country_filter():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    branch_start = source.index("const selectUnconfiguredMarket = (inputCode) =>")
    branch_end = source.index("\n    };\n", branch_start)
    branch = source[branch_start:branch_end]

    assert 'const countryFilter = root.querySelector(\'[data-filter="country"]\')' in branch
    assert 'multiSetValues(countryFilter, multiInputs(countryFilter).some((option) => option.value === code) ? [code] : [])' in branch
    assert 'requestSequence += 1;' in branch
    assert branch.index("requestSequence += 1;") < branch.index("currentRegion = code;")
    assert 'detail.querySelector(".ngi-detail-loading")?.remove();' in branch
    assert 'detail.removeAttribute("aria-busy")' in branch
    # The unconfigured country detail replaces the Top Markets list in the wide panel.
    assert 'root.querySelector("[data-side-top]")?.setAttribute("hidden", "");' in branch
    assert 'side?.classList.add("has-detail"); side?.classList.remove("is-idle");' in branch


def test_dashboard_keeps_global_intelligence_map_as_the_only_primary_surface():
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '#view-dashboard > .nexus-global-banner' in html
    assert '#view-dashboard > .market-hero' in html
    assert '#view-dashboard > .global-analysis-grid' in html
    assert '#view-dashboard > #metrics' in html
    assert '#view-dashboard > #global-intelligence-root { margin-top:0; }' in html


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
        "동물·자연", "음식·요리", "기술·AI", "음악·오디오", "공익·사건",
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
    assert 'interestFilter.addEventListener("change", onMultiFilterChange(interestFilter))' in source
    assert 'shortsFilter.addEventListener("change", onMultiFilterChange(shortsFilter))' in source
    assert 'multiSelected(interestFilter)' in source and 'multiSelected(shortsFilter)' in source
    assert 'multiSetAll(interestFilter, true)' in source
    assert 'multiSetAll(shortsFilter, true)' in source
    for label in ("전체 관심 분야", "전체 검증 상태", "필터 초기화"):
        assert label in (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")


# pytest-style module contracts: register the plain ``test_*`` functions with
# ``unittest discover`` so they actually execute in CI.
try:
    from unittest_compat import load_tests_for
except ImportError:
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())


def test_right_panel_restructure_top10_accordion_wide_detail_and_compact_pipeline():
    source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
    html = (ROOT / "workspace.html").read_text(encoding="utf-8")

    # Top Markets lists up to 10 markets; rows 6-10 are accordion-hidden until expanded.
    assert ".slice(0, 10);" in source
    assert 'data-top-markets-toggle' in source
    assert 'data-top-market-extra hidden' in source
    assert "Top 10 전체 펼치기" in source
    assert "Top 5만 보기" in source
    assert source.count("${selectedRegion ? topMarketsMarkup : \"\"}") == 0
    assert '<div class="ngi-side-top" data-side-top${selectedRegion ? " hidden" : ""}>${topMarketsMarkup}</div>' in source

    # The selected market detail opens wide with a back-to-Top-Markets control.
    assert 'data-market-back' in source
    assert "Top Markets로 돌아가기" in source
    assert 'class="ngi-detail-topbar-title"' in source
    assert "onRegionSelect?.(\"\");" in source

    # Empty pipeline collapses to a compact accordion bar with the 전체 보기 link.
    assert "const pipelineIsEmpty =" in source
    assert 'data-pipeline-overview' in source
    assert 'data-pipeline-toggle' in source
    assert 'class="ngi-pipeline-summary"' in source
    assert 'class="ngi-pipeline-body"' in source
    assert 'data-rail-operations>' in source
    assert "진행 중 작업 없음" in source
    # The wide command row no longer reserves a separate pipeline column.
    assert '<div class="ngi-map-intelligence">${mapMarkupWithPipeline}</div>' in source
    assert "grid-template-columns:minmax(0,1fr)!important" in html
    assert "clamp(340px,34%,560px)" in html
    assert ".ngi-pipeline-overview.is-empty .ngi-pipeline-dot" in html

    # Country selection / tab switches read the session snapshot and never refetch.
    assert "const data = await fetchIntelligence(\"\");" in source
    assert "sessionGlobalSnapshots.set(workspaceId, data);" in source
    assert "const regionCache = sessionRegionPayloads.get(workspaceId) || new Map();" in source
