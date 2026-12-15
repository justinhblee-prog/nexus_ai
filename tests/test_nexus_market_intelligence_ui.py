from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class NexusMarketIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")

    def test_country_market_panels_and_filters_are_present(self):
        for region in ("KR", "US", "JP", "GB"):
            self.assertIn("'" + region + "'", self.html)
            self.assertIn('value="' + region + '"', self.html)
        self.assertIn("function renderMarketIntelligence()", self.html)
        self.assertIn("market?.signal_count", self.js)
        self.assertIn("market?.observation_count", self.js)
        self.assertIn("successful_source_count", self.js)
        self.assertIn("실시간 공개 피드", self.html)
        self.assertIn("현재 시점 스냅샷만 제공", self.html)
        self.assertIn("signal_count", self.html)
        self.assertIn('id="trend-source-filter"', self.html)
        self.assertIn("source===", self.html)
        self.assertIn("velocity_pct", self.js)
        self.assertIn("function trendSparkline(item)", self.html)
        self.assertIn("b.closest('.item')?.querySelector", self.html)
        self.assertIn("동일 출처 성장", self.html)

    def test_dashboard_discloses_worker_activation_and_missing_live_scan(self):
        self.assertIn('id="market-operational-status"', self.html)
        self.assertIn('#view-dashboard > .market-hero', self.html)
        self.assertIn('display:none !important;', self.html)
        self.assertIn("worker_activation", self.api)
        self.assertIn("fallback_scan", self.js)
        self.assertIn("source_summary", self.js)

    def test_market_rank_is_not_misrepresented_as_cross_source_viral_rank(self):
        self.assertIn("서로 다른 소스 간 직접 비교하지 않습니다", self.js)
        self.assertIn("변화율 자료 미제공", self.js)
        self.assertIn("timestamp_basis", self.js)

    def test_selected_signal_moves_to_studio_and_is_submitted_with_script(self):
        self.assertIn("data-start-trend=", self.html)
        self.assertIn("go('studio')", self.html)
        self.assertIn('id="studio-script"', self.html)
        self.assertIn('id="studio-scenes"', self.html)
        self.assertIn("const studio_settings={voice_profile:", self.html)
        self.assertIn("payload={channel_id,topic,title,script,platform_ids,platform_locales,studio_settings}", self.html)

    def test_voice_preview_control_calls_tenant_scoped_api_and_plays_ephemeral_audio(self):
        self.assertIn('voice-preview-generate', self.html)
        self.assertIn('/voice-preview', self.html)
        self.assertIn('audio_base64', self.html)
        self.assertIn('player.src=', self.html)
        self.assertIn('voice_rate:', self.html)
        self.assertIn('voice_pitch:', self.html)

    def test_country_signal_can_open_creator_studio_with_selected_topic(self):
        self.assertIn('data-start-trend=', self.html)
        self.assertIn('b.dataset.startTrend', self.html)
        self.assertIn("go('studio')", self.html)

    def test_voice_caption_and_scene_settings_are_submitted_to_backend(self):
        self.assertIn('id="studio-voice"', self.html)
        self.assertIn('id="studio-voice-rate"', self.html)
        self.assertIn('id="studio-voice-pitch"', self.html)
        self.assertIn('id="studio-caption"', self.html)
        self.assertIn('id="studio-caption-language"', self.html)
        self.assertIn('scene_plan:', self.html)
        self.assertIn('id="studio-scene-timeline"', self.html)


    def test_global_coverage_and_cross_market_analytics_are_present(self):
        self.assertIn('data-map-detail aria-live="polite"', self.js)
        self.assertIn('country_coverage', self.js)
        self.assertIn('coverage_status', self.js)
        self.assertIn('cross_market_topics', self.js)
        self.assertIn('market_timeseries', self.js)
        self.assertIn('market_evidence', self.js)
        self.assertIn('id="country-coverage-list"', self.html)
        self.assertIn('#view-dashboard > .global-analysis-grid', self.html)
        self.assertIn('display:none !important;', self.html)

    def test_dashboard_is_map_first_and_word_cloud_follows_selected_market(self):
        self.assertIn("const wordCloudItems = selectedRegion ? selectedMarketFreshTrends : freshTrends;", self.js)
        self.assertIn('class="ngi-map-word ${marketClass}${selectedClass}" data-map-word="', self.js)
        self.assertIn("const nextWordCloud = detached.querySelector", self.js)
        self.assertIn("if (related.length) showPropagation(related[0]);", self.js)
        self.assertIn("이 단어와 연결된 개별 관측 신호가 없습니다.", self.js)
        self.assertIn("liveWordCloud.replaceWith(nextWordCloud)", self.js)
        self.assertIn("const nextPropagationPanel = detached.querySelector", self.js)
        self.assertIn("livePropagationPanel.replaceWith(nextPropagationPanel)", self.js)
        self.assertIn("normalizedRegion, (nextRegion) => load(nextRegion), fetchEvidence", self.js)
        self.assertIn("overlapsCountryTarget", self.js)
        self.assertIn('aria-label="${esc(tr(selectedRegion ? "선택 국가 트렌드 단어 구름" : "전 세계 트렌드 단어 구름"))}"', self.js)
        self.assertIn("선택 국가 트렌드 단어 구름", self.js)
        self.assertIn("#view-dashboard>#metrics", (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8"))
        self.assertIn("#view-dashboard>#dashboard-main", (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8"))
        self.assertIn(".ngi-map-word-cloud", (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8"))

    def test_global_diffusion_evidence_and_playback_copy_is_localized(self):
        i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for phrase in ("관측 기록 타임라인", "시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님", "지도 경로는 출처 관측 시각이 제공된 시장의 시간순 관측 연결입니다.", "출처 관측 시각이 포함된 복수 시장 기록이 부족해 지도 경로를 표시하지 않습니다.", "관측 순서 탐색"):
            self.assertIn(phrase, i18n)
        self.assertIn('dictionaries.en[ko] = values[0]', i18n)
        self.assertIn('dictionaries.ja[ko] = values[1]', i18n)
        self.assertIn('dynamicPatterns.en.push', i18n)
        self.assertIn('dynamicPatterns.ja.push', i18n)
        self.assertIn('class="ngi-route-evidence-list is-empty" role="status"', self.js)
        self.assertIn("검증된 시장 관계", self.js)
        self.assertIn('tr("개 관계")', self.js)
        self.assertIn('${number(supportedRelationships.length)}${tr("개 관계")}', self.js)
        self.assertIn('${number(relationship.evidence_ids.length)}${tr("개 관측 근거")}', self.js)
        self.assertIn('dictionaries.en["개 관측 근거"]', i18n)
        self.assertIn('dictionaries.ja["개 관측 근거"]', i18n)
        self.assertIn('dictionaries.en["개 관계"]', i18n)
        self.assertIn("아직 검토·등록된 시장 간 관계가 없습니다.", self.js)
        self.assertIn("동일 제목이나 시간순 관측만으로 관계를 만들지 않습니다.", i18n)
        self.assertIn("No cross-market relationships have been reviewed and recorded yet.", i18n)

    def test_mobile_trend_cards_keep_text_column_full_width(self):
        self.assertIn("@media(max-width:680px)", self.html)
        self.assertIn("#trends .trend{grid-template-columns:minmax(0,1fr);width:100%;min-width:0}", self.html)
        self.assertIn("#trends .trend .item-main{width:100%;min-width:0}", self.html)
        self.assertIn("#trends .trend .toolbar{display:flex;width:100%;min-width:0;flex-wrap:wrap", self.html)

if __name__ == "__main__":
    unittest.main()

