from pathlib import Path
import json
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


def parse_locale_dictionaries(content):
    dictionary_line = next(
        line for line in content.splitlines()
        if line.strip().startswith("const dictionaries=")
    )
    dictionaries = json.loads(dictionary_line.strip().split("=", 1)[1].rstrip(";"))
    assignment_pattern = re.compile(
        r'dictionaries\.(en|ja)\[("(?:\\.|[^"\\])*")\]\s*=\s*("(?:\\.|[^"\\])*")\s*;'
    )
    for match in assignment_pattern.finditer(content):
        dictionaries[match.group(1)][json.loads(match.group(2))] = json.loads(match.group(3))
    return dictionaries



class GlobalIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_command_center_renders_source_backed_regional_source_and_signal_panels(self):
        self.assertIn('aria-label="${esc(tr("글로벌 인텔리전스 분석"))}"', self.js)
        self.assertIn('지역별 신호', self.js)
        self.assertIn('출처 네트워크', self.js)
        self.assertIn('발견된 주제', self.js)
        self.assertIn('regionalLeaders = coverage', self.js)
        self.assertIn('sourceEntries.slice(0, 7)', self.js)
        self.assertIn('trends.slice(0, 6)', self.js)
        self.assertIn('.ngi-intelligence-panels', self.css)
        self.assertIn('.ngi-region-row', self.css)
        self.assertIn('.ngi-source-row', self.css)
        self.assertIn('.ngi-signal-row', self.css)
        self.assertIn('.ngi-gdelt-evidence', self.css)
        self.assertIn('.ngi-gdelt-item', self.css)
        self.assertIn('@media(max-width:680px)', self.css)

    def test_all_static_global_intelligence_tr_labels_are_localized(self):
        sources = {
            json.loads('"' + match.group(1) + '"')
            for match in re.finditer(r'\btr\("((?:\\.|[^"\\])*)"\)', self.js)
        }
        self.assertGreater(len(sources), 0)
        dictionaries = parse_locale_dictionaries(self.i18n)
        for source in sorted(sources):
            with self.subTest(source=source):
                self.assertIn(source, dictionaries["en"])
                self.assertIn(source, dictionaries["ja"])

    def test_global_intelligence_map_copy_has_english_and_japanese_translations(self):
        dictionary = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        dictionaries = parse_locale_dictionaries(dictionary)
        for source in ("아메리카", "유럽·아프리카", "아시아·태평양", "선택 국가 트렌드 단어 구름",
                       "전 세계 트렌드 단어 구름", "국가별 트렌드 단어", "국가별 주요 단어",
                       "전 세계 주요 단어", "단어를 선택하면 관련 트렌드와 국가를 확인할 수 있습니다.",
                       "시장별 출처 근거 미제공", "원문 근거 미제공", "원문 링크 미제공",
                       "글로벌 트렌드 인텔리전스 대시보드"):
            self.assertIn(source, dictionaries["en"])
            self.assertIn(source, dictionaries["ja"])

    def test_studio_media_bin_runtime_messages_are_localized(self):
        dictionaries = parse_locale_dictionaries(self.i18n)
        for source in (
            "프로젝트가 선택되지 않았습니다.",
            "비공개 미디어 목록을 불러오는 중…",
            "검색 결과가 없습니다.",
            "보관함이 비어 있습니다. 미디어를 업로드해 보세요.",
            "동영상",
            "이미지",
            "오디오",
            "미디어",
            "미디어 목록을 불러오지 못했습니다: ",
            "비공개 미디어 미리보기 링크를 생성하고 있습니다…",
            "지원하지 않는 미디어 유형입니다.",
            "미리보기 실패: ",
            "타임라인 삽입",
            "보관함 미디어를 타임라인에 삽입했습니다.",
            "타임라인 삽입 실패: ",
            "삭제할 수 없습니다: 타임라인에서 사용 중이거나 권한이 없습니다. ",
            "파일은 50MB 이하여야 합니다.",
            "MP4, PNG, JPEG, MP3, WAV 형식만 지원합니다.",
            "서버가 저장된 미디어 ID를 반환하지 않았습니다.",
            "비공개 파일을 열 수 없습니다.",
            "미디어 업로드 실패: ",
            "업로드 오류",
        ):
            with self.subTest(source=source):
                self.assertIn(source, dictionaries["en"])
                self.assertIn(source, dictionaries["ja"])
        self.assertIn("const studioMediaText=key=>window.NEXUS_I18N?.translate(key)||key;", self.workspace)

    def test_public_interest_trends_cannot_request_shorts_approval(self):
        self.assertIn('const shortsExcluded = trend.content_category === "public_interest"', self.js)
        self.assertIn('|| trend.shorts_recommendation_status === "excluded_public_interest";', self.js)
        self.assertIn('const actionLabel = shortsExcluded', self.js)
        self.assertIn('${shortsExcluded ? "disabled" : ""}', self.js)
        self.assertIn('shortsEvidenceStatusLabel("excluded_public_interest")', self.js)

    def test_dashboard_renders_real_global_observation_timeline(self):
        self.assertIn('Array.isArray(data.global_timeseries)', self.js)
        self.assertIn('글로벌 신호 변화', self.js)
        self.assertIn('ngi-timeline-svg', self.js)
        self.assertIn('날짜별 전체 시장 관측 건수', self.js)
        self.assertIn('실제 저장된 시장별 관측 건수의 합계', self.js)
        self.assertIn('아직 그래프를 만들 관측 데이터가 없습니다', self.js)
        self.assertIn('.ngi-timeline-line', self.css)
        self.assertIn('.ngi-chart-grid', self.css)

    def test_dashboard_renders_category_distribution_from_source_aggregates(self):
        self.assertIn('Array.isArray(data.category_summary)', self.js)
        self.assertIn('콘텐츠 카테고리 분포', self.js)
        self.assertIn('ngi-category-track', self.js)
        self.assertIn('.ngi-category-track i', self.css)

    def test_dashboard_shows_actual_coverage_note_and_cross_market_regions(self):
        self.assertIn('국가별 미관측은 트렌드 부재를 의미하지 않습니다', self.js)
        self.assertIn('item.regions', self.js)
        self.assertIn('cross_market_topics', self.api)
        self.assertIn('tr("국가별 미관측은 트렌드 부재를 의미하지 않습니다.', self.js)
        self.assertNotIn('global.coverage_note', self.js)

    def test_category_distribution_is_empty_when_source_aggregate_is_absent(self):
        self.assertIn('const categorySection = categoryRows', self.js)
        self.assertIn('`<section class="ngi-section" aria-label="${esc(tr("카테고리별 신호 분포"))}" data-i18n-aria-label="카테고리별 신호 분포">', self.js)
        self.assertIn(': compactStateLine("카테고리별 신호 분포", "집계된 카테고리 신호가 없습니다");', self.js)
        self.assertIn('const categoryRows = categories.slice(0, 8).map', self.js)

    def test_selected_market_displays_only_observed_source_status_and_naver_gate(self):
        self.assertIn('class="ngi-market-source-status"', self.js)
        self.assertIn('selectedScan.source_summary', self.js)
        self.assertIn('String(item.region || "").trim().toUpperCase() === selectedRegion', self.js)
        self.assertIn('data.naver_datalab_enabled === true', self.js)
        self.assertIn('selectedScan.completed_at || selectedScan.updated_at || null', self.js)
        self.assertIn('recordedTimeLabel(selectedScanTimestamp)', self.js)
        self.assertIn('class="ngi-market-source-time"', self.js)
        for label in ("최근 수집 확인", "수집 확인 시각 미제공"):
            self.assertIn(label, self.js)
            self.assertIn(f'dictionaries.en["{label}"]', self.i18n)
            self.assertIn(f'dictionaries.ja["{label}"]', self.i18n)
        self.assertIn('.ngi-market-source-time', self.css)
        self.assertIn('이번 실행 기록 없음', self.js)
        self.assertIn('googleTrendEntries = selectedSourceEntries.filter(([name]) => /google.*trends/i.test(name))', self.js)
        self.assertIn('item_count', self.js)
        self.assertIn('data-naver-provider-status', self.js)
        self.assertIn('NAVER 조회 성공', self.js)
        self.assertIn('NAVER 조회 실패', self.js)
        for label in ("Google Trends 실행 결과", "NAVER 요청 진행 중", "NAVER 조회 성공", "NAVER 조회 실패"):
            self.assertIn(f'dictionaries.en["{label}"]', self.i18n)
            self.assertIn(f'dictionaries.ja["{label}"]', self.i18n)
        self.assertIn('기능 활성은 실제 수집 성공을 뜻하지 않습니다.', self.js)
        self.assertIn("상업 라이선스 미확인 · 자동 수집 제외", self.js)
        self.assertIn("유료 데이터 제공 · 자동 수집 제외", self.js)
        self.assertIn("상업 라이선스 미확인 · 자동 수집 제외", self.i18n)
        self.assertIn("유료 데이터 제공 · 자동 수집 제외", self.i18n)
        for label in ("시장별 소스 상태", "이번 API 응답에 포함된 실행 기록만 표시합니다.", "기능 비활성 · 관리자 설정 필요"):
            self.assertIn(label, self.js)
            self.assertIn(f'dictionaries.en["{label}"]', self.i18n)
            self.assertIn(f'dictionaries.ja["{label}"]', self.i18n)
        self.assertIn('.ngi-market-source-status', self.css)
        self.assertIn('@media(max-width:680px)', self.css)

    def test_selected_market_exposes_on_demand_naver_search_interest_comparison(self):
        self.assertIn('class="ngi-naver-panel"', self.js)
        self.assertIn('data-naver-datalab', self.js)
        self.assertIn('baseUrl + "/naver-datalab"', self.js)
        self.assertIn('method: "POST"', self.js)
        self.assertIn('time_unit: "date"', self.js)
        self.assertIn('slice(0, 5)', self.js)
        self.assertIn('normalization_scope', (ROOT / "naver_datalab.py").read_text(encoding="utf-8"))
        self.assertIn('ephemeral_only_no_persistence_or_cache', (ROOT / "naver_datalab.py").read_text(encoding="utf-8"))
        self.assertIn('.ngi-naver-point', self.css)
        self.assertIn('@media(max-width:680px)', self.css)

    def test_naver_comparison_copy_is_localized_in_english_and_japanese(self):
        for source in ("NAVER 검색 트렌드 비교", "NAVER 데이터 조회",
                       "선택 국가에서 실제 관측된 상위 트렌드를 검색어로 비교합니다.",
                       "NAVER 조회 중…", "NAVER 검색 관심도를 조회하고 있습니다.",
                       "NAVER DataLab 조회가 비활성화되어 있습니다.",
                       "각 검색어 그룹의 최고 관심도를 100으로 표시한 상대지수입니다. 결과는 저장되지 않았습니다."):
            key = json.dumps(source, ensure_ascii=False)
            self.assertIn("dictionaries.en[" + key + "]", self.i18n)
            self.assertIn("dictionaries.ja[" + key + "]", self.i18n)

    def test_relationship_evidence_ids_must_cover_both_endpoint_markets(self):
        # A trend can contain KR and US observations while a relationship cites
        # two KR evidence IDs only. Those IDs do not substantiate a KR-to-US route.
        self.assertIn("const selectedEvidenceMarketsById = new Map();", self.js)
        self.assertIn("selectedEvidenceMarketsById.get(evidenceId).add(marketCode)", self.js)
        self.assertIn("const evidenceCoversBothEndpoints = evidenceIds.some((id) => selectedEvidenceMarketsById.get(id)?.has(from))", self.js)
        self.assertIn("&& evidenceIds.some((id) => selectedEvidenceMarketsById.get(id)?.has(to))", self.js)
        self.assertIn("&& evidenceMatchesSelectedTrend && evidenceCoversBothEndpoints", self.js)

    def test_country_filter_includes_unobserved_markets_and_retry_keeps_pipeline(self):
        self.assertIn('...coverage.map(country => country.region)', self.js)
        self.assertIn('render(root, data, selectTrend, pipeline, selection, (nextRegion) => load(nextRegion), fetchEvidence);', self.js)
        self.assertIn('() => load(normalizedRegion, { initial: true })', self.js)
        self.assertIn('const detached = document.createElement("div")', self.js)
        self.assertIn('liveSide.replaceWith(nextSide)', self.js)
        self.assertIn('fetchEvidence', self.js)
        self.assertIn('const coverageByRegion = new Map', self.js)
        self.assertIn('const market = coverageByRegion.get(country.code)', self.js)

    def test_filter_feedback_reports_zero_matches_and_can_reset(self):
        self.assertIn('class="ngi-filter-summary" aria-live="polite"', self.js)
        self.assertIn('class="ngi-filter-empty" role="status" hidden', self.js)
        self.assertIn('resetFilters.addEventListener("click"', self.js)
        self.assertIn('filterEmpty.hidden = trends.length === 0 || visible > 0', self.js)

    def test_market_kpi_separates_fresh_observations_from_stale_history(self):
        self.assertIn("global.fresh_observed_market_count", self.js)
        self.assertIn("global.stale_only_market_count", self.js)
        self.assertIn('${esc(tr("최신 신호"))} ${number(freshMarkets)} · ${esc(tr("과거 신호만"))} ${number(staleOnlyMarkets)}', self.js)
        self.assertIn("ngi-kpi-detail", self.css)

    def test_source_kpi_does_not_claim_observed_sources_are_active(self):
        self.assertIn("관측 출처", self.js)
        self.assertNotIn("활성 출처", self.js)

    def test_dashboard_displays_on_demand_scanned_market_scope(self):
        self.assertIn("fallback_scanned_regions", self.js)
        self.assertIn("fallback_regions", self.js)
        self.assertIn("이번 요청에서 검사한 시장", self.js)

    def test_dashboard_renders_source_health_and_failed_feed_details(self):
        self.assertIn('aria-label="${esc(tr("수집 소스 상태"))}"', self.js)
        key = json.dumps("수집 소스 상태", ensure_ascii=False)
        self.assertIn(f'dictionaries.en[{key}]', self.i18n)
        self.assertIn(f'dictionaries.ja[{key}]', self.i18n)
        self.assertIn('scan.source_summary', self.js)
        self.assertIn('failedSourceEntries', self.js)
        self.assertIn('수집 소스 상태', self.js)
        self.assertIn('.ngi-health-failures', self.css)
        self.assertIn('.ngi-health-metrics', self.css)

    def test_dashboard_prefers_on_demand_fallback_scan_health_when_present(self):
        self.assertIn("const scanCandidate = data.fallback_scan || data.scan;", self.js)
        self.assertIn("const scan = scanCandidate && typeof scanCandidate === \"object\" ? scanCandidate : {};", self.js)

    def test_dashboard_labels_signals_as_collected_not_streaming(self):
        self.assertIn("수집된 트렌드 신호", self.js)
        self.assertNotIn("실시간 트렌드 신호", self.js)

    def test_source_links_reject_credentials_whitespace_and_backslashes(self):
        self.assertIn('value.trim() !== value', self.js)
        self.assertIn('url.username || url.password', self.js)
        self.assertIn(r'/[\s\\]/.test(value)', self.js)
        self.assertIn('url.protocol !== "https:"', self.js)
        self.assertIn(r'/[\u0000-\u001f\u007f]/.test(value)', self.js)

    def test_four_product_layouts_have_distinct_navigation_presets(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn(f'data-layout-choice="{layout}"', workspace)
            self.assertIn(f'<option value="{layout}">', workspace)
        self.assertIn("document.documentElement.dataset.layout=layout", workspace)
        self.assertIn(":root[data-layout=\"operations\"]", workspace)

    def test_studio_exposes_script_storyboard_voice_and_caption_editing_workspace(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for control in ('id="studio-title"', 'id="studio-script"',
                        'id="studio-scenes"', 'id="studio-voice"',
                        'id="studio-caption"', 'id="studio-scene-timeline"'):
            self.assertIn(control, workspace)
        self.assertIn(".studio-editor>aside", self.css)
        self.assertIn(".studio-stage-phone", self.css)
        self.assertIn("콘텐츠 편집 작업 공간", workspace)
        self.assertIn("편집 작업 공간", workspace)
        self.assertIn("EDITING WORKSPACE", workspace)

    def test_operations_layout_places_navigation_on_the_right(self):
        self.assertIn(':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 218px}', self.css)
        self.assertIn(':root[data-layout="operations"] .sidebar{grid-column:2;grid-row:1', self.css)


    def test_dashboard_uses_one_intelligence_surface_without_legacy_duplicates(self):
        for selector in (
            "#view-dashboard > .nexus-global-banner",
            "#view-dashboard > .market-hero",
            "#view-dashboard > .global-analysis-grid",
            "#view-dashboard > #metrics",
            "#view-dashboard > #dashboard-main",
        ):
            self.assertIn(selector, self.css)
        self.assertIn("display: none !important", self.css)
        self.assertIn("#global-intelligence-root .ngi-shell", self.css)

    def test_dashboard_mobile_and_fold_widths_prevent_intrinsic_overflow(self):
        self.assertIn("@media (max-width: 980px)", self.css)
        self.assertIn("@media (max-width: 760px)", self.css)
        self.assertIn("@media (max-width: 420px)", self.css)
        self.assertIn("grid-template-columns: minmax(0, 1fr) !important", self.css)
        self.assertIn(".ngi-world-map", self.css)
        self.assertIn("max-width: 100%", self.css)
        self.assertIn("overflow-wrap: anywhere", self.css)

    def test_header_exposes_four_product_layouts_and_fixed_nexus_theme(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="header-layout"', workspace)
        self.assertIn('aria-label="빠른 레이아웃 전환"', workspace)
        layout = re.search(r'<select id="header-layout".*?</select>', workspace, re.S)
        self.assertIsNotNone(layout)
        self.assertEqual(re.findall(r'<option value="([^"]+)"', layout.group(0)),
                         ["intelligence", "creator", "global", "operations"])
        for label in ("A · Intelligence", "B · Creator", "C · Global Analytics", "D · Executive"):
            self.assertIn(label, workspace)
        self.assertNotIn('id="header-theme"', workspace)
        self.assertIn("document.documentElement.dataset.theme='nexus'", workspace)
        self.assertIn("--bg:#050811;--panel:#0b101d;--inset:#060a14", workspace)
        self.assertIn("document.documentElement.style.setProperty('--accent',themeAccent(currentThemeName()))", workspace)
        self.assertIn("'deep-blue':'#4d8dff'", workspace)

    def test_world_map_has_visible_landmass_and_status_specific_markers(self):
        self.assertIn(".ngi-landmass path", self.css)
        self.assertIn("fill:#183653", self.css)
        self.assertIn(".ngi-map-point.is-observed .ngi-map-dot", self.css)
        self.assertIn(".ngi-map-point.is-source_failed .ngi-map-dot", self.css)
        self.assertIn(".ngi-map-gridline", self.css)
        self.assertIn(".ngi-map-point:hover text", self.css)
        self.assertIn(".ngi-map-point.is-not_observed .ngi-map-dot", self.css)

    def test_world_map_covers_all_nonstandard_configured_markets(self):
        for code in ("MY", "NO", "DK", "FI", "CH", "AT", "BE", "PT", "IL", "KE"):
            self.assertIn(f"{code}:[", self.js)
    def test_every_configured_market_has_a_world_map_marker(self):
        radar = (ROOT / "trend_radar.py").read_text(encoding="utf-8")
        market_match = re.search(r"MARKET_REGIONS = \(([\s\S]*?)\n\)", radar)
        coordinate_match = re.search(
            r"const NEXUS_MARKET_COORDINATES = \{([\s\S]*?)\n    \};",
            self.js,
        )
        self.assertIsNotNone(market_match)
        self.assertIsNotNone(coordinate_match)
        configured = set(re.findall(r'\("([A-Z]{2})",', market_match.group(1)))
        mapped = set(re.findall(r"\b([A-Z]{2}):\[", coordinate_match.group(1)))
        self.assertEqual(len(configured), 46)
        self.assertEqual(mapped, configured)

    def test_market_observation_replay_counts_are_localized_in_ko_en_ja(self):
        replay_start = self.js.find("const renderReplayDay = (index) =>")
        replay_end = self.js.find("replayControl?.addEventListener", replay_start)
        self.assertGreaterEqual(replay_start, 0)
        replay = self.js[replay_start:replay_end]
        self.assertIn('countLabel(rows.reduce((sum, row) => sum + Number(row.observation_count), 0), "개 관측")', replay)
        self.assertIn('countLabel(rows.length, "개 시장")', replay)
        self.assertIn('countLabel(row.observation_count, "개 관측")', replay)
        self.assertNotIn('observations</span>', replay)
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        self.assertIn('Observations: ${observations} · Markets: ${markets}', locale)
        self.assertIn('${count} observations', locale)
        self.assertIn('観測: ${observations} · 市場: ${markets}', locale)
        self.assertIn('${count}件の観測', locale)

    def test_country_selection_renders_from_session_snapshot_without_loading_box(self):
        load_start = self.js.find('const load = async (region = "", options = {})')
        load_end = self.js.find('root.__nexusRefreshIntelligence = () => {', load_start)
        self.assertGreaterEqual(load_start, 0)
        self.assertGreater(load_end, load_start)
        load_block = self.js[load_start:load_end]
        local_start = load_block.index('if (!globalReload) {')
        local_end = load_block.index('const requestId = ++requestSequence;', local_start)
        local_block = load_block[local_start:local_end]
        # Country click / back to Top Markets: local snapshot render only.
        self.assertIn('const snapshot = samplePayload || localSnapshotFor(normalizedRegion);', local_block)
        self.assertIn('applyRegionView(payload, normalizedRegion);', local_block)
        self.assertNotIn('fetchIntelligence', local_block)
        self.assertNotIn('ngi-detail-loading', local_block)
        self.assertNotIn('aria-busy', local_block)
        self.assertNotIn('root.innerHTML =', local_block)
        self.assertIn('root.querySelectorAll("[data-map-country]")', load_block)
        # Explicit refresh keeps the painted screen and shows non-blocking feedback.
        self.assertIn('keepPainted: true', self.js)
        self.assertIn('applyRefreshFeedback("loading")', load_block)

    def test_map_country_controls_expose_and_update_pressed_state_accessibly(self):
        self.assertIn('role="button" tabindex="0" aria-pressed="${point.code === selectedRegion}"', self.js)
        self.assertIn('point.setAttribute("aria-pressed", String(selected));', self.js)
        self.assertIn('marker.setAttribute("aria-pressed", String(selected));', self.js)
        self.assertIn('event.key === "Enter" || event.key === " "', self.js)
        self.assertNotIn('loading.className = "ngi-detail-loading"', self.js)

    def test_world_map_is_primary_and_country_selection_uses_loaded_snapshot_without_refetch(self):
        self.assertIn("ngi-map-intelligence", self.js)
        self.assertIn("글로벌 상승 신호", self.js)
        self.assertIn("data-cross-topic", self.js)
        self.assertIn("relatedTrend = trends.find", self.js)
        self.assertIn("if (relatedTrend) el.addEventListener", self.js)
        self.assertIn('String(trend.country_code || trend.region || "").trim().toUpperCase()', self.js)
        self.assertIn("글로벌 트렌드 인텔리전스", self.js)
        self.assertIn('url.searchParams.set("region", region)', self.js)
        self.assertIn('render(detached, data, selectTrend, pipeline, normalizedRegion, (nextRegion) => load(nextRegion), fetchEvidence, root)', self.js)
        self.assertIn("onMultiFilterChange(countryFilter)", self.js)
        self.assertIn("multiSetValues(countryFilter", self.js)
        self.assertIn("root.__nexusApplyTrendFilters = applyFilters", self.js)
        self.assertIn("root.__nexusApplyTrendFilters?.()", self.js)
        self.assertIn("selectedRegion", self.js)
        self.assertIn("#global-intelligence-root .ngi-map-intelligence", self.css)
        self.assertIn("#global-intelligence-root .ngi-map-frame{min-height:clamp(330px", self.css)
        self.assertIn('esc(tr("글로벌 인텔리전스 분석"))', self.js)
        # The workspace-wide snapshot is fetched once; a country click never requests /intelligence?region=.
        self.assertIn('const data = await fetchIntelligence("");', self.js)
        self.assertNotIn('fetchIntelligence(normalizedRegion)', self.js)

    def test_cross_market_cards_expose_market_level_source_provenance(self):
        self.assertIn("item.market_evidence", self.js)
        self.assertIn("entry.source_url", self.js)
        self.assertIn("ngi-overlap-evidence", self.js)
        self.assertIn("시장별 관측 출처", self.js)
        self.assertIn('entry.timestamp_basis === "source_observed_at"', self.js)
        self.assertIn("recordedTimeLabel(entry.recorded_at)", self.js)
        self.assertIn("ngi-overlap-source", self.js)
        self.assertIn("markets_without_source_evidence", self.js)
        self.assertIn("시장 목록 중 일부는 출처별 근거가 없습니다.", self.js)
        self.assertIn('"시장 목록 중 일부는 출처별 근거가 없습니다.":["Some listed markets do not have individual source evidence.","一覧の一部市場には個別の情報源根拠がありません。"]', self.i18n)
        self.assertIn("신호 저장 시각 · 출처 관측 시각 미제공", self.js)
        self.assertIn("동시 관측만으로 국가 간 전파 경로나 인과관계가 입증되지는 않습니다", self.js)
        self.assertIn("cross_language_topics", self.js)
        self.assertIn("검증된 표준 주제", self.js)
        self.assertIn("data-canonical-topic", self.js)
        self.assertIn("canonical_identity_metadata_available", self.js)
        self.assertIn("다국어 식별 메타데이터 스키마가 아직 활성화되지 않았습니다", self.js)
        self.assertIn("showPropagation(relatedTrend)", self.js)
        self.assertIn("현재 표시된 신호 목록에서 이 canonical ID", self.js)
        self.assertIn("crossLanguageMarkup", self.js)
        self.assertIn("검증된 표준 주제", self.js)
        self.assertIn("canonicalEvidence.map", self.js)
        self.assertIn("동일 canonical ID와 검증 근거로 연결된 현지어 관측입니다", self.js)
        self.assertIn("noopener noreferrer", self.js)

    def test_country_cards_preserve_unknown_source_health_counts(self):
        self.assertIn("number(signalCount(country.successful_source_count))", self.js)
        self.assertIn("number(signalCount(country.configured_source_count))", self.js)
        self.assertIn("number(signalCount(country.stale_signal_count))", self.js)

    def test_world_map_and_market_cards_preserve_unknown_signal_counts(self):
        self.assertIn("const signalCount = (value) => value === null", self.js)
        self.assertIn("signals: signalCount(country?.fresh_signal_count)", self.js)
        self.assertIn("const signals = signalCount(market?.signal_count);", self.js)
        self.assertIn("number(signalCount(country.signal_count))", self.js)
        self.assertNotIn("Number(country?.signal_count || 0)", self.js)
        self.assertNotIn("Number(market?.signal_count || 0)", self.js)
        self.assertNotIn("number(country.signal_count || 0)", self.js)

    def test_selected_market_detail_preserves_unknown_metrics_and_coverage(self):
        self.assertIn("?.fresh_signal_count ?? (selectedRegion ? selectedMarketFreshTrends.length : null)", self.js)
        self.assertIn("const selectedMarketTrends = selectedRegion", self.js)
        self.assertIn("trends.filter((trend)", self.js)
        # The selected-market detail pane lists the whole returned market inventory
        # (Top 10 visible, overflow hidden until the 최신 신호 card expands it).
        self.assertIn("selectedMarketTrends.map((trend, index)", self.js)
        self.assertIn("const MARKET_TOP_LIMIT = 10;", self.js)
        self.assertIn("data-market-signals-btn aria-expanded=\"false\"", self.js)
        self.assertIn("data-market-row-overflow", self.js)
        self.assertIn("?.observation_count", self.js)
        self.assertIn("?.successful_source_count", self.js)
        self.assertIn("liveDetail.replaceWith(nextDetail)", self.js)
        self.assertIn("nextDetail.removeAttribute(\"aria-busy\")", self.js)
        self.assertNotIn('number(market.signal_count || 0)', self.js)
        self.assertNotIn('coverageLabel(market.coverage_status || "not_observed")', self.js)
        self.assertIn('countLabel(count, "개 신호")', self.js)
        self.assertIn('number(signalCount(country.successful_source_count))}/${number(signalCount(country.configured_source_count))', self.js)
        self.assertIn('coverageLabel(market.status)', self.js)

    def test_cross_market_selection_normalizes_case_and_whitespace_consistently(self):
        self.assertIn("const normalizeTopic = (value)", self.js)
        self.assertIn("normalizeTopic(item.topic) === normalizeTopic(topic)", self.js)
        self.assertIn("normalizeTopic(trend.topic) === normalizeTopic(el.dataset.crossTopic)", self.js)

    def test_selected_trend_shows_chronological_evidence_without_claiming_propagation(self):
        self.assertIn("recordedTimeLabel", self.js)
        self.assertIn("timestampBasisLabel", self.js)
        self.assertIn("출처 관측 시각", self.js)
        self.assertIn("신호 저장 시각 · 출처 관측 시각 미제공", self.js)
        self.assertIn("시간순 출처 관측", self.js)
        self.assertIn("관측 기록 타임라인", self.js)
        self.assertIn("시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님", self.js)
        self.assertIn("safeUrl(entry.source_url)", self.js)
        self.assertIn(".ngi-evidence-timeline", self.css)
        self.assertIn(".ngi-evidence-event time", self.css)

    def test_selected_trend_exposes_manual_gdelt_lookup_only_when_server_flag_is_enabled(self):
        self.assertIn('data.gdelt_evidence_enabled ? `<button type="button" data-gdelt-evidence>', self.js)
        self.assertIn('onFetchNewsEvidence(trend)', self.js)
        self.assertIn('function render(root, data, onSelect, pipeline = {}, selectedRegion = "", onRegionSelect, onFetchNewsEvidence, mapRoot = root)', self.js)
        self.assertIn('timespan", "7d"', self.js)
        self.assertIn('persisted', self.api)
        self.assertIn('snapshot["gdelt_evidence_enabled"]', self.api)
        self.assertIn('GDELT 뉴스 출처를 조회하고 있습니다', self.js)
        self.assertIn('결과는 저장되지 않았습니다', self.js)
        self.assertIn('results.dataset.requestToken = requestToken', self.js)
        self.assertIn('!results.isConnected || results.dataset.requestToken !== requestToken', self.js)
        self.assertIn('window.NEXUS_I18N?.translate?.(copy)', self.js)
        self.assertIn('button.setAttribute("aria-busy", "true")', self.js)
        self.assertIn('button.removeAttribute("aria-busy")', self.js)
        self.assertIn('button.dataset.i18n = "다시 조회 · 최근 7일"', self.js)
        self.assertIn('[data-gdelt-evidence][data-i18n]', self.js)

    def test_dashboard_replays_persisted_market_history_by_date(self):
        self.assertIn('data.market_timeseries', self.js)
        self.assertIn(r'/^\d{4}-\d{2}-\d{2}$/', self.js)
        self.assertIn('data-market-replay', self.js)
        self.assertIn('data-replay-day', self.js)
        self.assertIn('data-replay-region', self.js)
        self.assertIn('renderReplayDay', self.js)
        self.assertIn('is-replay-active', self.js)
        self.assertIn('미수집 날짜·시장은 0으로 보간하지 않습니다', self.js)
        self.assertIn('.ngi-replay-summary', self.css)
        self.assertIn('.ngi-map-point.is-replay-active', self.css)

    def test_selected_trend_evidence_timeline_can_be_scrubbed_without_claiming_causality(self):
        self.assertIn('data-evidence-replay', self.js)
        self.assertIn('data-evidence-scrubber', self.js)
        self.assertIn('data-evidence-prev', self.js)
        self.assertIn('data-evidence-next', self.js)
        self.assertIn('renderEvidenceStep', self.js)
        self.assertIn('if (focusButton) focusButton.disabled = !focusMarketCode;', self.js)
        self.assertIn('is-evidence-active', self.js)
        self.assertIn('시간순 재생은 전파 경로를 뜻하지 않습니다.', self.js)
        self.assertIn('.ngi-evidence-event.is-replay-active', self.css)
        self.assertIn('.ngi-map-point.is-evidence-active', self.css)

    def test_selected_trend_timeline_marks_earliest_and_first_observation_per_market(self):
        self.assertIn("rawEvidenceTimeline", self.js)
        self.assertIn("earliestEvidenceTime", self.js)
        self.assertIn("firstObservedByMarket", self.js)
        self.assertIn("시간상 가장 이른 출처 관측", self.js)
        self.assertIn("이 시장의 첫 출처 관측", self.js)
        self.assertIn("추가 출처 관측", self.js)
        self.assertIn("저장 시각만 확인 · 출처 관측 순서 미확인", self.js)
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for label in ("시간상 가장 이른 출처 관측", "이 시장의 첫 출처 관측", "추가 출처 관측", "저장 시각만 확인 · 출처 관측 순서 미확인"):
            self.assertIn(f'"{label}"', locale)
        self.assertIn("기준 기록 이후", self.js)
        self.assertIn('is-market-first', self.js)
        self.assertIn('is-earliest-record', self.js)
        self.assertIn("최초 관측", self.js)
        self.assertIn('entry.timestamp_basis === "source_observed_at" && Number.isFinite(entry._time)', self.js)
        self.assertIn('const isSourceObservation = entry.timestamp_basis === "source_observed_at" && Number.isFinite(entry._time);', self.js)
        self.assertIn('저장 시각만 확인 · 출처 관측 순서 미확인', self.js)
        self.assertIn('시간상 가장 이른 출처 관측', self.js)
        self.assertIn('이 시장의 첫 출처 관측', self.js)
        self.assertNotIn("EARLIEST OBSERVED", self.css)
        self.assertIn("prefers-reduced-motion: no-preference", self.css)

    def test_selected_trend_propagation_panel_uses_observed_market_evidence_only(self):
        self.assertIn('data-propagation-panel', self.js)
        self.assertIn('트렌드 확산 분석', self.js)
        self.assertIn('crossMarket.find', self.js)
        self.assertIn('다중 시장 공통 관측', self.js)
        self.assertIn('최초 발원 확정 아님', self.js)
        self.assertIn('국가 간 전파 순서·인과관계 또는 의미상 동일 주제를 입증하지 않습니다.', self.js)
        self.assertIn('shared?.match_method === "normalized_exact_title"', self.js)
        self.assertIn('if (relatedTrend) el.addEventListener("click", () => {', self.js)
        self.assertIn('showPropagation(relatedTrend);', self.js)
        self.assertIn('정규화 제목 일치', self.js)
        self.assertIn('어휘 기반 공통 관측 현황', self.js)
        self.assertIn('const marketCode = /^[A-Z]{2}$/.test(marketCandidate) ? marketCandidate : "";', self.js)
        self.assertIn('Only ISO-3166 alpha-2 codes may drive map selection', self.js)
        self.assertIn('rawSignals === null || rawSignals === undefined', self.js)
        self.assertIn('market.signals === null ? tr("수치 미제공")', self.js)
        self.assertIn('trend.observed_at || tr("관측 시각 미제공")', self.js)
        self.assertIn('수집 성공', self.js)
        self.assertIn('.filter((code) => /^[A-Z]{2}$/.test(code))', self.js)
        self.assertIn('.ngi-propagation-network', self.css)
        self.assertIn('.ngi-propagation-origin', self.css)
        self.assertIn('const selectedEvidenceIds = new Set', self.js)
        self.assertIn('const selectedEvidenceMarkets = new Set', self.js)
        self.assertIn('evidenceIds.length >= 2 && evidenceIds.every((id) => selectedEvidenceIds.has(id))', self.js)
        self.assertIn('selectedEvidenceMarkets.has(from) && selectedEvidenceMarkets.has(to)', self.js)
        self.assertIn('Relationship rows are workspace-wide; only show one on this trend', self.js)
        self.assertIn("실제 확산이나 인과관계를 증명하지 않습니다", self.js)
        self.assertIn('"이 연결은 문서에 기록된 시장 간 관계이며, 실제 확산이나 인과관계를 증명하지 않습니다."', self.i18n)
        self.assertIn('tr("선택 트렌드 글로벌 전파 분석")', self.js)
        self.assertIn('const signalText = market.signals === null ? tr("수치 미제공")', self.js)
        self.assertIn('tr("실제 신호 관측 시각 미제공")', self.js)

    def test_pipeline_stages_render_as_readable_status_cards(self):
        self.assertIn(".ngi-pipeline-flow{display:grid", self.css)
        self.assertIn(".ngi-pipeline-stage{", self.css)
        self.assertIn(".ngi-pipeline-recent{", self.css)
        self.assertIn(".ngi-job-state.state-review_pending", self.css)

    def test_dashboard_uses_single_title_and_exposes_sample_preview_control(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('class="view-head dashboard-toolbar"', workspace)
        self.assertIn("#view-dashboard>.dashboard-toolbar>div:first-child{display:none}", self.css)
        self.assertIn("#view-dashboard #sample-toggle{display:inline-flex!important}", self.css)
        self.assertIn('id="sample-toggle"', workspace)

    def test_dashboard_exposes_direct_navigation_to_approval_and_delegation_controls(self):
        self.assertIn('data-open-operations', self.js)
        self.assertIn('onNavigate?.("operations")', self.js)
        self.assertIn("onNavigate:view=>go(view)", (ROOT / "workspace.html").read_text(encoding="utf-8"))
        self.assertIn(".ngi-approval-link", self.css)

    def test_dashboard_pipeline_receives_live_workspace_jobs_and_approvals(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("pipeline:{overview:data.overview,jobs:data.jobs,trendApprovals:data.trendApprovals,renderQueue:data.renderQueue}", workspace)
        self.assertIn("const jobs = Array.isArray(pipeline.jobs) ? pipeline.jobs : [];", self.js)
        self.assertIn("const approvals = Array.isArray(pipeline.trendApprovals) ? pipeline.trendApprovals : [];", self.js)


    def test_world_map_renders_full_natural_earth_country_shapes(self):
        match = re.search(r"const NEXUS_WORLD_COUNTRIES = (\[.*?\]);", self.js, re.S)
        self.assertIsNotNone(match, "Natural Earth country boundary data must be embedded in the map module")
        countries = json.loads(match.group(1))
        self.assertGreaterEqual(len(countries), 170)
        codes = {country["code"] for country in countries}
        self.assertTrue({"US", "KR", "JP", "GB", "BR", "ZA"}.issubset(codes))
        self.assertIn("ngi-country-shape", self.js)
        self.assertIn("data-map-country", self.js)
        self.assertIn("현재 구성된 수집 대상 시장에 포함되지 않았습니다.", self.js)
        self.assertIn(".ngi-country-shape.is-observed", self.css)
        self.assertIn(".ngi-country-shape.is-selected", self.css)


    def test_pc_dashboard_gives_world_map_full_width_and_keeps_country_selection_detail(self):
        self.assertIn("#global-intelligence-root .ngi-map-intelligence {", self.css)
        self.assertIn("grid-template-columns: minmax(0, 1fr) !important;", self.css)
        self.assertIn("aspect-ratio: 2 / 1;", self.css)
        self.assertIn('data-map-detail aria-live="polite"', self.js)
        self.assertIn('url.searchParams.set("region", region)', self.js)
        self.assertIn("render(detached, data, selectTrend, pipeline, normalizedRegion, (nextRegion) => load(nextRegion), fetchEvidence, root)", self.js)
        self.assertIn("onFetchNewsEvidence, mapRoot = root", self.js)
        self.assertIn('const routeLayer = root.querySelector(".ngi-market-map [data-map-propagation-routes]")', self.js)
        self.assertIn('mapRoot.querySelectorAll(".ngi-map-point.is-evidence-active")', self.js)
        self.assertIn("fetchEvidence, root);", self.js)
        self.assertIn('const market = coverageByRegion.get(code);', self.js)

    def test_global_map_can_render_explicit_demo_data_without_api_fetch(self):
        self.assertIn('sampleData:samplePreview?demoGlobalIntelligenceSnapshot():null', (ROOT / "workspace.html").read_text(encoding="utf-8"))
        self.assertIn('sampleData = null', self.js)
        self.assertIn('if (sampleData && typeof sampleData === "object")', self.js)
        self.assertIn('DEMO PREVIEW', (ROOT / "workspace.html").read_text(encoding="utf-8"))
        self.assertIn('DEMO 샘플 미리보기입니다. 실제 승인·제작 요청은 전송하지 않습니다.', (ROOT / "workspace.html").read_text(encoding="utf-8"))

    def test_world_map_distinguishes_unconfigured_countries_from_unobserved_markets(self):
        script = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        styles = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        self.assertIn('const coverageLabel = (status) => tr(({', script)
        self.assertIn('not_configured: "수집 대상 미설정"', script)
        self.assertIn('country ? (country.coverage_status || "not_observed") : "not_configured"', script)
        self.assertIn('market ? (market.coverage_status || "not_observed") : "not_configured"', script)
        self.assertIn('["observed", "stale_only", "scanned_no_signals", "source_failed", "not_observed", "not_configured"]', script)
        self.assertIn(".ngi-country-shape.is-not_configured", styles)
        self.assertIn("수집 대상 미설정", script)
        self.assertIn("수집 대상 · 아직 미관측", script)

    def test_global_intelligence_shows_unverified_multilingual_entity_candidates_separately(self):
        self.assertIn("identity_candidates", self.js)
        self.assertIn("주제 식별 후보", self.js)
        self.assertIn("pending_human_review", self.js)
        self.assertIn("공통 고유명사 기반의 조사 후보", self.js)
        self.assertIn("canonical ID를 부여하지 않으며 전파 증거로 취급하지 않습니다", self.js)
        self.assertIn(".ngi-identity-candidate-grid", self.css)
        self.assertIn("사람 검토 필요", self.js)

    def test_demo_preview_topic_queue_and_save_form_are_read_only(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("if(samplePreview){", workspace)
        self.assertIn("DEMO · 읽기 전용", workspace)
        self.assertIn("form.querySelectorAll('input,button').forEach(control=>control.disabled=true)", workspace)
        self.assertIn("DEMO 샘플 미리보기에서는 주제 저장이 비활성화됩니다.", workspace)


    def test_workspace_navigation_resets_scroll_and_exposes_four_approved_placements(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("function go(name)", workspace)
        self.assertIn("window.scrollTo({top:0,behavior:'auto'})", workspace)
        self.assertIn('id="header-layout"', workspace)
        self.assertNotIn('id="header-theme"', workspace)
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn(f'<option value="{layout}">', workspace)
        for label in ("Intelligence", "Creator", "Global Analytics", "Executive"):
            self.assertIn(label, workspace)

    def test_hosted_job_creation_opens_its_studio_project_once(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        handlers = [
            line for line in workspace.splitlines()
            if line.startswith("$('create-form').onsubmit=")
        ]
        self.assertEqual(len(handlers), 1, "the Studio create form must have one authoritative submit handler")
        self.assertEqual(
            handlers[0].count("await loadStudioProject(result.job.job_id,result.job.stage)"),
            1,
            "a newly created hosted job must open its Studio project exactly once",
        )


    def test_workspace_dom_event_handlers_are_assigned_once(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        assignments = re.findall(
            r"\$\('([^']+)'\)\.(on(?:click|submit|change|input|keydown|keyup|focus|blur))\s*=",
            workspace,
        )
        counts = {}
        for target, event in assignments:
            key = f"{target}.{event}"
            counts[key] = counts.get(key, 0) + 1
        duplicates = sorted(key for key, count in counts.items() if count > 1)
        self.assertEqual(duplicates, [], "each workspace DOM event handler must have one assignment")


    def test_intelligence_api_error_displays_only_allowlisted_public_details(self):
        self.assertIn('const payload = await response.json()', self.js)
        self.assertIn('const detail = typeof payload?.detail === "string" ? payload.detail : ""', self.js)
        self.assertIn('safe.has(detail)', self.js)
        self.assertIn('"Supabase rejected the workspace data request"', self.js)
        self.assertIn('"Workspace access denied by Supabase RLS"', self.js)
        self.assertIn('let message = "Intelligence API returned " + response.status', self.js)


    def test_dashboard_hides_legacy_duplicate_market_hero_and_country_coverage_panels(self):
        self.assertIn('id="nexus-global-banner"', self.workspace)
        self.assertIn('class="market-hero"', self.workspace)
        self.assertIn('id="country-coverage-list"', self.workspace)
        self.assertIn('#view-dashboard > .nexus-global-banner', self.workspace)
        self.assertIn('#view-dashboard > .market-hero', self.workspace)
        self.assertIn('#view-dashboard > .global-analysis-grid', self.workspace)
        self.assertIn('display:none !important;', self.workspace)
        self.assertIn('id="global-intelligence-root"', self.workspace)

    def test_shared_network_loading_indicator_tracks_api_and_local_agent_requests(self):
        self.assertIn('id="nexus-network-loading"', self.workspace)
        self.assertIn("const nativeFetch=window.fetch.bind(window)", self.workspace)
        self.assertIn("activeNetworkRequests+=1", self.workspace)
        self.assertIn("activeNetworkRequests===0", self.workspace)
        self.assertIn("http://127.0.0.1:8503", self.workspace)
        self.assertIn("@keyframes nexus-network-progress", self.workspace)
        self.assertIn("prefers-reduced-motion:reduce", self.workspace)


    def test_intelligence_snapshot_stays_in_session_memory_until_explicit_refresh(self):
        for marker in (
            "const sessionGlobalSnapshots = new Map();",
            "const sessionRegionPayloads = new Map();",
            "const sessionGlobalSnapshots = new Map();\n  const sessionRegionPayloads = new Map();",
            "if (!parsed || !parsed.payload) return null;",
            "if (memorySnapshot && !forceLiveFetch && !samplePayload) {",
            "const forceLiveFetch = Boolean(options.skipCache) || Boolean(options.refreshGlobal) || cacheBypassed || Boolean(forceRefresh);",
            "sessionGlobalSnapshots.set(workspaceId, data);",
            "if (!region) writeIntelligenceCache(workspaceId, payload);",
            "cacheBypassed = true; const liveRegion = String(root.__nexusCurrentRegion ?? currentRegion ?? \"\").toUpperCase(); try { window.sessionStorage.removeItem(intelligenceCacheKey(workspaceId)); }",
            "const snapshot = samplePayload || localSnapshotFor(normalizedRegion);",
        ):
            self.assertIn(marker, self.js)
        self.assertNotIn("INTELLIGENCE_CACHE_TTL_MS", self.js)
        self.assertNotIn("Date.now() - Number(parsed.savedAt", self.js)

    def test_map_calls_and_hub_dots_select_their_market_in_the_right_panel(self):
        self.assertIn('class=\"ngi-map-callout\" transform=\"translate(${point.x.toFixed(1)} ${point.y.toFixed(1)})\" data-map-country=\"${esc(point.code)}\" role=\"button\" tabindex=\"0\" aria-label=\"${esc(point.name)} · ${esc(tr(\"시장 분석 보기\"))}\"', self.js)
        self.assertIn('<g class=\"ngi-map-callouts\">${calloutMarkup}</g>', self.js)
        self.assertIn("#global-intelligence-root .ngi-map-point .ngi-map-dot{pointer-events:all;cursor:pointer}", self.workspace)
        self.assertIn("#global-intelligence-root .ngi-map-callout rect{pointer-events:all", self.workspace)

    def test_country_panel_requests_reuse_workspace_scoped_snapshot_after_membership_check(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn("_HOSTED_TREND_SNAPSHOT_CACHE_TTL_SECONDS = 20", api)
        self.assertIn("_HOSTED_TREND_SNAPSHOT_CACHE_MAX_ENTRIES = 256", api)
        self.assertIn("_HOSTED_TREND_SNAPSHOT_CACHE.pop(cache_key, None)", api)
        self.assertIn("while len(_HOSTED_TREND_SNAPSHOT_CACHE) > _HOSTED_TREND_SNAPSHOT_CACHE_MAX_ENTRIES", api)
        self.assertIn("next(iter(_HOSTED_TREND_SNAPSHOT_CACHE))", api)
        self.assertIn("def _cached_hosted_workspace_trends", api)
        self.assertIn("cache_key = (str(workspace_id), str(period))", api)
        self.assertIn("_HOSTED_TREND_SNAPSHOT_CACHE.get(cache_key)", api)
        self.assertIn("copy.deepcopy(cached[1])", api)
        self.assertIn("for key, value in _HOSTED_TREND_SNAPSHOT_CACHE.items()", api)
        self.assertIn('trend_data = _cached_hosted_workspace_trends(workspace_id, request, period="daily")', api)
        endpoint = api.split('def hosted_workspace_global_intelligence', 1)[1].split('@app.get("/api/hosted/workspaces/{workspace_id}/analytics")', 1)[0]
        self.assertLess(endpoint.index("_require_workspace_member"), endpoint.index("_cached_hosted_workspace_trends"))


    def test_map_and_global_intelligence_kickers_have_korean_source_copy_and_locale_translations(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for english_label in ("COLLECTOR HEALTH", "MARKET HISTORY REPLAY", "AMERICAS", "EUROPE / AFRICA", "ASIA PACIFIC", "SELECTED SIGNAL", "REGIONAL SIGNALS", "SOURCE NETWORK", "DISCOVERED TOPICS", "GLOBAL SIGNAL MOMENTUM", "CONTENT LANDSCAPE", "TREND PROPAGATION INTELLIGENCE"):
            self.assertNotIn(english_label, source)
        for korean_label in ("아메리카", "유럽·아프리카", "아시아·태평양", "시장 분석", "선택 트렌드"):
            self.assertIn(korean_label, source)
            self.assertIn(korean_label, locale)


    def test_market_coverage_metrics_use_korean_source_copy_with_en_ja_translations(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for korean_label in ("신규 신호", "전체 신호", "이전 신호", "수집 출처"):
            self.assertIn(korean_label, source)
            self.assertIn(f'dictionaries.en["{korean_label}"]', locale)
            self.assertIn(f'dictionaries.ja["{korean_label}"]', locale)
        self.assertIn('${number(signalCount(country.fresh_signal_count))} ${esc(tr("신규 신호"))} / ${number(signalCount(country.signal_count))} ${esc(tr("전체 신호"))}', source)
        self.assertNotIn("<small>signals</small>", source)
        self.assertIn('<small>${esc(tr(" 신호"))}</small>', source)
        self.assertIn("이전 신호", source)
        self.assertIn("country.latest_observed_at", source)
        self.assertIn("실제 신호 관측 시각 미제공", source)
        self.assertIn('dictionaries.en["실제 신호 관측"]', locale)
        self.assertIn('dictionaries.ja["실제 신호 관측"]', locale)
        self.assertIn("dictionaries.en[\"이전\"]=\"Previous\"", locale)
        self.assertIn("dictionaries.ja[\"이전\"]=\"前へ\"", locale)
        self.assertNotIn(" fresh / ", source)
        self.assertNotIn("${number(signalCount(country.stale_signal_count))} stale", source)
        self.assertNotIn("${number(signalCount(country.successful_source_count))}/${number(signalCount(country.configured_source_count))} sources", source)


    def test_global_intelligence_empty_states_and_dynamic_market_copy_are_localized(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        static_copy = (
            "변화율이 실제 제공된 신호만 집계합니다.",
            "시장 내 주요 변화 신호",
            "변화율 자료 미제공",
            "저장된 일별 관측만 표시합니다. 미수집 날짜·시장은 0으로 보간하지 않습니다.",
            "이 단어와 연결된 개별 관측 신호가 없습니다.",
            "첫 번째 기록을 선택했습니다. 순서는 관측 시각의 정렬이며 전파 경로를 의미하지 않습니다.",
            "GDELT 뉴스 출처를 조회하고 있습니다. 요청 간격 제한이 적용됩니다.",
            "글로벌 트렌드 데이터를 불러오는 중…",
            "글로벌 상승 신호", "표준 주제 식별 분석",
            "검증된 다국어 주제 연결 근거가 아직 없습니다.", "주제 식별 후보",
            "공통 관측 트렌드 선택:", "언어별 원문 관측",
            "공통 엔티티 문자열이 발견된 검토 후보입니다. 동일 주제 또는 전파를 증명하지 않습니다.",
            "수집 성공", "근거 설명 미제공", "정규화 제목 일치", "매칭 방식 미확인",
            "시장 미확인", "커버리지 미확인", "수치 미제공", " 신호",
            "다중 시장 공통 관측", "단일 시장 관측",
            "뉴스 근거 조회가 비활성화되어 있습니다.",
            "이 작업공간의 뉴스 근거 조회 권한을 확인할 수 없습니다.",
            "뉴스 근거 조회에 실패했습니다. 잠시 후 다시 시도해 주세요.",
            "현재 구성된 수집 대상 시장에 포함되지 않았습니다. 국가 경계만 표시하며 수집 신호를 추정하지 않습니다.",
            "트렌드 데이터를 불러오지 못했습니다.",
            "트렌드 카드를 선택해 글로벌 전파 분석을 시작하세요.",
        )
        for korean_copy in static_copy:
            self.assertIn(korean_copy, source)
            self.assertIn(f'"{korean_copy}"', locale)
            self.assertIn(f'dictionaries.en[ko]', locale)
            self.assertIn(f'dictionaries.ja[ko]', locale)
        for dynamic_copy in (
            "최신 신호 (\d+) · 과거 신호만",
            "상위 (\d+)개 카테고리",
            "관측 기록 (\d+)",
        ):
            self.assertIn(dynamic_copy, locale)


    def test_evidence_timeline_replay_controls_use_active_locale(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        for label in ("재생", "일시정지", "이전", "다음", "관측 순서 탐색", "관측 시장 지도에서 보기"):
            self.assertIn(f'tr("{label}")', source)
        self.assertNotIn('play.textContent = "재생"', source)
        self.assertNotIn('play.textContent = "일시정지"', source)
        self.assertIn('aria-label="${esc(tr("동일 주제가 관측된 시장"))}"', source)
        self.assertIn('aria-label="${esc(tr("시간순 출처 관측"))}"', source)
        self.assertIn('${esc(tr("시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님"))}', source)
        self.assertIn('aria-label="${esc(tr("속도"))}"', source)
        self.assertIn('${esc(tr("첫 번째 기록을 선택했습니다. 순서는 관측 시각의 정렬이며 전파 경로를 의미하지 않습니다."))}', source)
        self.assertIn('${tr("시간순 재생은 전파 경로를 뜻하지 않습니다.")}', source)
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for label in ("관측 기록", "시간순 재생은 전파 경로를 뜻하지 않습니다."):
            self.assertIn(f'dictionaries.en["{label}"]', locale)
            self.assertIn(f'dictionaries.ja["{label}"]', locale)

    def test_global_intelligence_source_and_evidence_link_labels_are_localized(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for korean_label in ("출처 ↗", "관측 출처 ↗", "식별 근거 ↗"):
            self.assertIn(korean_label, source)
            self.assertIn(f'dictionaries.en["{korean_label}"]', locale)
            self.assertIn(f'dictionaries.ja["{korean_label}"]', locale)

    def test_stale_trend_card_observation_badge_is_localized(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        self.assertIn('" · 이전 관측"', source)
        self.assertIn('dictionaries.en["· 이전 관측"]="· Historical observation"', locale)
        self.assertIn('dictionaries.ja["· 이전 관측"]="· 過去の観測"', locale)

    def test_global_intelligence_metric_units_use_localized_korean_source_copy(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for korean_copy in ("개 시장", "개 출처", "개 표시", "개 신호", "개 관측", "출처 점수", "순위"):
            self.assertIn(korean_copy, source)
        self.assertIn(r"/^(\d+)개 시장$/", locale)
        self.assertIn(r"/^(\d+)개 신호 · (\d+)개 시장$/", locale)
        self.assertIn(r"/^(\d+)개 관측 · (\d+)개 시장$/", locale)
        self.assertIn(r"/^(\d+)개 시장$/", locale)

    def test_global_intelligence_fallback_labels_are_localized(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for label in ("전 세계", "제목 미확인", "출처 점수", "수집 소스", "선택 트렌드 뉴스 근거 조회 · 최근 7일"):
            self.assertIn(label, source)
            self.assertIn(f'dictionaries.en["{label}"]', locale)
            self.assertIn(f'dictionaries.ja["{label}"]', locale)


    def test_cross_market_lead_lag_requires_comparable_timestamp_basis(self):
        self.assertIn('marketMetrics.first_observation_gap_status', self.js)
        self.assertIn('gapStatus === "comparable_timestamp_basis"', self.js)
        self.assertIn('["source_observed_at", "signal_record_created_at"].includes(gap.basis)', self.js)
        self.assertIn('gapStatus === "mixed_or_missing_timestamp_basis"', self.js)
        self.assertIn('gapStatus === "insufficient_markets"', self.js)
        self.assertIn('시간 기준이 서로 다르거나 누락되어 시장 간 시간 차이를 계산하지 않습니다.', self.js)
        self.assertIn('비교 가능한 시장 관측 기록이 2개 미만입니다.', self.js)
        self.assertIn('출처 관측 시각 기준', self.i18n)
        self.assertIn('NEXUS 저장 시각 기준', self.i18n)

    def test_cross_language_cards_show_timestamp_provenance_and_recorded_time(self):
        self.assertIn('const timestampBasisLabel = isSourceObservation', self.js)
        self.assertIn('entry.timestamp_basis === "signal_record_created_at"', self.js)
        self.assertIn('"혼합 시간 기준 · 관측 시각 비교 불가"', self.js)
        self.assertIn('recordedTimeLabel(entry.recorded_at)', self.js)
        self.assertIn('<div class="ngi-overlap-source"><a href="${esc(url)}"', self.js)
        self.assertIn('<div class="ngi-overlap-source"><span>${esc(label)} · 링크 미제공</span>${timestampMarkup}</div>', self.js)
        self.assertIn('const timestampMarkup = `<small>${esc(timestampBasisLabel)} · ${esc(timestampLabel)}</small>${evidenceIdMarkup}`;', self.js)
        self.assertIn('신호 저장 시각 · 출처 관측 시각 미제공', self.js)
        self.assertIn('출처 관측 시각', self.i18n)

    def test_map_routes_read_workspace_relationships_and_filter_by_selected_evidence(self):
        self.assertIn('Array.isArray(data.relationships) ? data.relationships : []', self.js)
        self.assertNotIn('Array.isArray(shared?.relationships)', self.js)
        self.assertIn('evidenceIds.every((id) => selectedEvidenceIds.has(id))', self.js)
        self.assertIn('selectedEvidenceMarkets.has(from) && selectedEvidenceMarkets.has(to)', self.js)

    def test_cross_market_panel_names_markets_missing_individual_source_evidence(self):
        self.assertIn("shared?.markets_without_source_evidence", self.js)
        self.assertIn("marketsWithoutEvidenceLabel", self.js)
        self.assertIn('data-i18n="개별 출처 근거 미확인 시장"', self.js)
        dictionary = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        key = json.dumps("개별 출처 근거 미확인 시장", ensure_ascii=False)
        self.assertIn('"개별 출처 근거 미확인 시장":"Markets without individual source evidence"', dictionary)
        self.assertIn('"개별 출처 근거 미확인 시장":"個別の情報源根拠がない市場"', dictionary)



    def test_global_intelligence_dashboard_evidence_copy_has_explicit_en_ja_translations(self):
        locale = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        required = (
            "국가 간 공통 관측 트렌드",
            "동일 제목의 다중 국가 관측입니다. 동시 관측만으로 국가 간 전파 경로나 인과관계가 입증되지는 않습니다.",
            "시장 목록 중 일부는 출처별 근거가 없습니다.",
            "트렌드 선택 대기",
            "트렌드를 선택하면 실제 관측 시장과 출처를 연결합니다. 시간 순서와 전파 근거가 확인되지 않은 시장 간 방향성은 임의로 그리지 않습니다.",
            "실제 저장된 시장별 관측 건수의 합계이며, 조회수나 인기도 점수가 아닙니다.",
            "국가별 미관측은 트렌드 부재를 의미하지 않습니다. 출처별 점수와 순위는 서로 다른 소스 간 직접 비교하지 않습니다.",
            "동일 canonical ID와 검증 근거로 연결된 현지어 관측입니다. 이는 엔티티 동일성 근거이며 국가 간 전파 순서를 뜻하지 않습니다.",
            "현재 자료에서는 이 주제의 다중 시장 관측 관계가 확인되지 않았습니다. 다른 시장의 데이터가 없다는 뜻은 아니며, 확인 가능한 근거가 부족합니다.",
            "국가", "카테고리", "필터 초기화", "다음", "링크 미제공",
            "지역 미확인", "카테고리 미분류", "출처 상태 미확인", "출처 관측 시각",
            "신호 저장 시각 · 출처 관측 시각 미제공", "관측 시각 없음 · 데이터 대기 중", "이력 대기 중",
            "저장 시각만 확인 · 출처 관측 순서 미확인", "시간상 가장 이른 출처 관측",
            "이 시장의 첫 출처 관측", "추가 출처 관측", "선택한 기간에 확인 가능한 뉴스 기사 근거가 없습니다.",
            "출처 국가 미제공", "언어 미제공", "관측 시각 미제공",
            "기사 언급 근거이며, 트렌드 발원·인기도·국가 간 전파 인과관계를 증명하지 않습니다. 결과는 저장되지 않았습니다.",
            "뉴스 근거를 조회하지 못했습니다.", "다시 조회 · 최근 7일",
            "현재 표시된 신호 목록에서 이 canonical ID의 개별 관측을 찾을 수 없습니다.",
            "승인 요청에 필요한 개별 출처 신호가 아직 없습니다.", "날짜별 전체 시장 관측 건수",
            "글로벌 트렌드 데이터를 불러오는 중…",
        )
        self.assertIn('countLabel(Math.min(8, categories.length), "개 카테고리")', self.js)
        self.assertIn('countLabel(total, "개 신호")', self.js)
        for copy in required:
            self.assertIn(f'dictionaries.en[{json.dumps(copy, ensure_ascii=False)}]', locale, copy)
            self.assertIn(f'dictionaries.ja[{json.dumps(copy, ensure_ascii=False)}]', locale, copy)

    def test_naver_query_dates_use_local_calendar_day_not_utc_date(self):
        source = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        self.assertIn("const localCalendarDate = (date) => [", source)
        self.assertIn("date.getFullYear()", source)
        self.assertIn("date.getMonth() + 1", source)
        self.assertIn("date.getDate()", source)
        self.assertIn("new Date(today.getFullYear(), today.getMonth(), today.getDate() - 29)", source)
        self.assertNotIn("today.toISOString().slice(0, 10)", source)
        self.assertNotIn("start.toISOString().slice(0, 10)", source)
    def test_global_intelligence_source_urls_reject_control_bytes_and_oversized_values(self):
        self.assertIn('value.length > 2048', self.js)
        self.assertIn(r'/[\u0000-\u001f\u007f]/.test(value)', self.js)
        self.assertIn(r'/[\s\\]/.test(value)', self.js)
        self.assertIn('url.protocol !== "https:"', self.js)
        self.assertIn('url.username || url.password', self.js)


    def test_trend_explorer_toolbar_and_empty_states_use_locale_dictionary(self):
        required = (
            "글로벌 신호 변화", "글로벌 관측 추이",
            "실제 저장된 시장별 관측 건수의 합계이며, 조회수나 인기도 점수가 아닙니다.",
            "일 관측 이력", "이력 대기 중", "콘텐츠 카테고리 분포",
            "카테고리별 신호 분포", "상위",
            "출처 기반 트렌드 탐색", "수집된 트렌드 신호",
            "국가", "전체 국가", "카테고리", "전체 카테고리", "필터 초기화",
            "표시할 트렌드 데이터가 없습니다. 수집된 실제 소스가 연결되면 이곳에 표시됩니다.",
            "조건에 맞는 트렌드가 없습니다. 필터를 변경하거나 초기화하세요.",
            "국가별 미관측은 트렌드 부재를 의미하지 않습니다. 출처별 점수와 순위는 서로 다른 소스 간 직접 비교하지 않습니다.",
        )
        self.assertIn('countLabel(Math.min(8, categories.length), "개 카테고리")', self.js)
        self.assertIn('countLabel(total, "개 신호")', self.js)
        for copy in required:
            # copy may reach tr() directly or through compactStateLine(), which localizes its arguments
            self.assertTrue(f'tr("{copy}")' in self.js or f'compactStateLine("수집된 트렌드 신호", "{copy}")' in self.js, copy)
            key = json.dumps(copy, ensure_ascii=False)
            self.assertIn(f'dictionaries.en[{key}]', self.i18n)
            self.assertIn(f'dictionaries.ja[{key}]', self.i18n)


    def test_market_source_status_panel_uses_locale_dictionary(self):
        required = (
            "이번 요청에서 검사한 시장", "대체 수집 대상", "수집 소스 상태",
            "공개 피드 수집 상태", "성공 소스", "실패 소스", "수집 신호",
            "확인 필요한 소스", "선택 시장별 수집 소스 상태",
            "이번 API 응답에 포함된 실행 기록만 표시합니다.",
            "선택 시장의 이번 실행별 소스 상태 기록이 없습니다.",
            "시장별 소스 상태", "수집 확인 시각 미제공",
            "상업 라이선스 미확인 · 자동 수집 제외", "유료 데이터 제공 · 자동 수집 제외",
            "기능 활성은 실제 수집 성공을 뜻하지 않습니다. NAVER 조회는 사용자가 직접 실행할 때만 요청됩니다.",
        )
        self.assertIn('countLabel(Math.min(8, categories.length), "개 카테고리")', self.js)
        self.assertIn('countLabel(total, "개 신호")', self.js)
        for copy in required:
            # copy may reach tr() directly or through compactStateLine(), which localizes its arguments
            self.assertTrue(f'tr("{copy}")' in self.js or f'compactStateLine("수집된 트렌드 신호", "{copy}")' in self.js, copy)
            key = json.dumps(copy, ensure_ascii=False)
            self.assertIn(f'dictionaries.en[{key}]', self.i18n)
            self.assertIn(f'dictionaries.ja[{key}]', self.i18n)

    
    def test_recorded_time_missing_fallback_uses_active_locale(self):
        self.assertIn('if (!value) return tr("실제 신호 관측 시각 미제공");', self.js)
        key = json.dumps("실제 신호 관측 시각 미제공", ensure_ascii=False)
        self.assertIn(f'dictionaries.en[{key}]', self.i18n)
        self.assertIn(f'dictionaries.ja[{key}]', self.i18n)



    def test_dynamic_count_labels_use_locale_aware_units(self):
        self.assertIn('const countLabel = (value, unitKey)', self.js)
        self.assertIn('activeLocale() === "en" ? " " : ""', self.js)
        self.assertNotRegex(self.js, r'\btr\(`')
        self.assertIn('countLabel(point.observation_count, "개 관측")', self.js)
        self.assertIn('countLabel(rows.length, "개 시장")', self.js)
        self.assertIn('tr("글로벌 시장 지도")', self.js)
        self.assertIn('tr("동일 주제가 관측된 시장")', self.js)
        self.assertIn('tr("시간순 출처 관측")', self.js)
        self.assertNotIn('Markets with the same observed topic', self.js)
        self.assertNotIn('Chronological source observations', self.js)

    def test_global_and_market_word_clouds_only_use_fresh_successful_trends(self):
        # Both map vocabulary layers must share the same freshness filter.
        self.assertIn("const freshTrends = trends.filter(isFreshSignal);", self.js)
        self.assertIn("const selectedMarketFreshTrends = selectedMarketTrends.filter(isFreshSignal);", self.js)
        self.assertIn(
            "const wordCloudItems = selectedRegion ? selectedMarketFreshTrends : freshTrends;",
            self.js,
        )
        self.assertIn(
            "const marketWordSource = selectedRegion ? selectedMarketFreshTrends : freshTrends;",
            self.js,
        )
        self.assertNotIn("collectTrendWords(trends)", self.js)
        self.assertNotIn("collectTrendWords(selectedMarketTrends)", self.js)



    def test_studio_media_bin_search_and_refresh_enable_only_for_selected_project(self):
        self.assertIn("search.disabled=true;$('studio-media-bin-refresh').disabled=true;", self.workspace)
        self.assertIn("search.disabled=false;$('studio-media-bin-refresh').disabled=false;", self.workspace)

    def test_dynamic_locale_count_dictionaries_remain_inside_i18n_module_scope(self):
        final_count_translation = self.i18n.rfind('dictionaries.ja["시간순 출처 관측"]')
        module_close = self.i18n.rfind("})();")
        self.assertGreaterEqual(final_count_translation, 0)
        self.assertGreater(module_close, final_count_translation)

    def test_new_shorts_interest_categories_are_rendered_and_localized(self):
        for category_id, korean_label in (
            ("movies_anime_tv", "영화·애니·TV"),
            ("family_parenting", "가족·육아"),
            ("business_finance", "비즈니스·금융"),
            ("automotive", "자동차"),
            ("music_audio", "음악·오디오"),
        ):
            with self.subTest(category=category_id):
                self.assertIn(f'{category_id}: "{korean_label}"', self.js)
                self.assertIn(korean_label, self.i18n)
        dictionaries = parse_locale_dictionaries(self.i18n)
        for korean_label in ("영화·애니·TV", "가족·육아", "비즈니스·금융", "자동차", "음악·오디오"):
            with self.subTest(label=korean_label):
                self.assertIn(korean_label, dictionaries["en"])
                self.assertIn(korean_label, dictionaries["ja"])

    def test_selected_trend_handoff_preserves_normalized_interest_category(self):
        self.assertIn("category:trend.content_category||trend.category||'',", self.workspace)
        self.assertIn("category:approval.category||trend.content_category||trend.category||'',", self.workspace)
        self.assertIn("method:'POST',", self.workspace)
        self.assertIn("'/trend-approvals'", self.workspace)
        self.assertIn("if(approval.status==='approved')", self.workspace)
        self.assertIn("go('studio')", self.workspace)

    def test_dynamic_dashboard_accessible_labels_follow_locale_changes(self):
        self.assertIn('data-i18n-aria-label="국가 간 공통 관측 트렌드"', self.js)
        self.assertIn('data-i18n-aria-label="날짜별 전체 시장 관측 건수"', self.js)
        self.assertIn('data-i18n-aria-label="카테고리별 신호 분포"', self.js)
        self.assertIn('root.querySelectorAll("[data-i18n-aria-label]")', self.js)
        self.assertIn('root.querySelectorAll("h3[data-i18n], .ngi-kicker[data-i18n], .ngi-disclaimer[data-i18n]")', self.js)
        self.assertIn('node.setAttribute("aria-label", window.NEXUS_I18N?.translate?.(sourceLabel) || sourceLabel)', self.js)

    def test_each_reference_theme_has_a_distinct_dashboard_composition(self):
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(f':root[data-theme="{theme}"] .ngi-shell', self.css)
            self.assertIn(f':root[data-theme="{theme}"] .ngi-grid', self.css)
        self.assertIn(':root[data-theme="spotify"] .ngi-pipeline', self.css)
        self.assertIn(':root[data-theme="pinterest"] .ngi-market-grid', self.css)
        self.assertIn(':root[data-theme="runwayml"] .ngi-kpis', self.css)
        self.assertIn(':root[data-theme="apple"] .ngi-header', self.css)

    def test_header_exposes_four_layouts_and_keeps_the_dark_theme_fixed(self):
        # The approved product rule is one editorial dark theme with four
        # independent navigation layouts; a user-selectable palette is not offered.
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="header-layout"', workspace)
        header = re.search(r'<select id="header-layout".*?</select>', workspace, re.S)
        self.assertIsNotNone(header)
        values = re.findall(r'<option value="([^"]+)"', header.group(0))
        self.assertEqual(values, ["intelligence", "creator", "global", "operations"])
        self.assertNotIn('id="header-theme"', workspace)
        self.assertIn("document.documentElement.dataset.theme='nexus'", workspace)
        self.assertIn("$('header-layout').onchange=async()=>", workspace)
        self.assertIn("await persistWorkspaceSettings()", workspace)
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn(':root[data-layout="' + layout + '"]', workspace)

    def test_workspace_navigation_resets_scroll_and_exposes_only_four_approved_layouts(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("function go(name)", workspace)
        self.assertIn("main.scrollTo({top:0,behavior:'auto'})", workspace)
        self.assertIn("document.documentElement.scrollTo({top:0,behavior:'auto'})", workspace)
        self.assertIn("window.scrollTo({top:0,behavior:'auto'})", workspace)
        match = re.search(r'<select id="header-layout".*?</select>', workspace, re.S)
        self.assertIsNotNone(match)
        values = re.findall(r'<option value="([^"]+)"', match.group(0))
        self.assertEqual(values, ["intelligence", "creator", "global", "operations"])
        self.assertNotIn('id="header-theme"', workspace)
        self.assertNotIn("aurora", workspace.lower())


if __name__ == "__main__":
    unittest.main()
