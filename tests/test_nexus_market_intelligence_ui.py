from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class NexusMarketIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        cls.intelligence = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")

    def test_discovery_filter_uses_configured_market_registry_not_four_hardcoded_countries(self):
        self.assertIn('id="trend-region-filter"', self.html)
        self.assertIn('id="trend-source-filter"', self.html)
        self.assertIn('id="trend-search"', self.html)
        self.assertIn('id="trend-period-filter"', self.html)
        self.assertIn("trends?limit=500", self.html)
        self.assertIn("trends?period='+period+'&limit=500", self.html)
        self.assertIn("result.inventory_truncated", self.html)
        self.assertIn('id="trend-category-filter"', self.html)
        self.assertIn('id="trend-momentum-filter"', self.html)
        self.assertIn('id="trend-freshness-filter"', self.html)
        self.assertIn("category==='ALL'||String(t.category||t.topic_category||'other').trim()===category", self.html)
        self.assertIn("momentum==='rising'&&hasGrowth&&growth>0", self.html)
        self.assertIn("momentum==='falling'&&hasGrowth&&growth<0", self.html)
        self.assertIn("isStale=Boolean(t.stale)", self.html)
        self.assertIn("freshness==='stale'&&isStale", self.html)
        self.assertIn("freshness==='failed'&&isFailed", self.html)
        self.assertIn("coverageRegions=Array.isArray(result.country_coverage)", self.html)
        self.assertIn("regionCodes=[...new Set([...coverageRegions,...observedRegions]", self.html)
        self.assertIn("new Intl.DisplayNames([settings.locale||'ko'],{type:'region'})", self.html)
        self.assertNotIn('<option value="KR">대한민국</option>', self.html)
        self.assertNotIn('<option value="US">미국</option>', self.html)
        self.assertIn("function trendSparkline(item)", self.html)
        self.assertIn("source_rank", self.html)
        self.assertIn("growth_pct", self.html)

    def test_dashboard_uses_one_live_intelligence_component_not_duplicate_placeholder_panels(self):
        self.assertIn('id="global-intelligence-root"', self.html)
        self.assertNotIn('id="nexus-global-banner"', self.html)
        self.assertNotIn('id="market-countries"', self.html)
        self.assertNotIn('id="global-market-kpis"', self.html)
        self.assertNotIn("function renderMarketIntelligence()", self.html)
        self.assertIn("window.NexusGlobalIntelligence.mount", self.html)
        self.assertIn("initialData:initialIntelligence", self.html)

    def test_worker_health_and_activation_are_owned_by_operations_not_market_dashboard(self):
        self.assertIn('id="worker-status"', self.html)
        self.assertIn("worker_activation", self.html)
        self.assertIn("프로세스 생존을 의미하지 않습니다", self.html)
        self.assertIn('id="view-operations"', self.html)
        self.assertNotIn('id="market-operational-status"', self.html)

    def test_market_rank_and_growth_labels_preserve_source_provenance(self):
        self.assertIn("source_rank", self.intelligence)
        self.assertIn("sourceRank = item.source_rank", self.intelligence)
        self.assertIn("source_rank_percentile", self.html)
        self.assertIn("velocity_pct", self.html)
        self.assertIn("growth_pct", self.html)
        self.assertIn("same market", self.intelligence)
        self.assertIn("not market-interest scores", self.intelligence)

    def test_selected_signal_moves_to_studio_with_source_context_and_script(self):
        self.assertIn("onSelect:async trend=>", self.html)
        self.assertIn("selectedTrendContext={", self.html)
        self.assertIn("trend_approval_id:approval.approval_id", self.html)
        self.assertIn("go('studio')", self.html)
        self.assertIn('id="studio-script"', self.html)
        self.assertIn('id="studio-scenes"', self.html)
        self.assertIn("const studio_settings={voice_profile:", self.html)
        self.assertIn("payload={channel_id,topic,title,script,platform_ids,platform_locales,studio_settings}", self.html)

    def test_voice_preview_control_calls_tenant_scoped_api_and_plays_ephemeral_audio(self):
        self.assertIn("voice-preview-generate", self.html)
        self.assertIn("/voice-preview", self.html)
        self.assertIn("audio_base64", self.html)
        self.assertIn("player.src=", self.html)
        self.assertIn("voice_rate:", self.html)
        self.assertIn("voice_pitch:", self.html)

    def test_country_map_labels_do_not_block_country_shape_interaction(self):
        self.assertIn('.ngi-map-points text{pointer-events:none!important}', self.css)
        self.assertIn('#global-intelligence-root .ngi-map-pulse{pointer-events:none!important}', self.css)

    def test_country_map_and_global_coverage_render_from_observed_market_data(self):
        self.assertIn("NEXUS_WORLD_COUNTRIES", self.intelligence)
        self.assertIn("ngi-world-map", self.intelligence)
        self.assertIn("data-map-detail", self.intelligence)
        self.assertIn("country_coverage", self.intelligence)
        self.assertIn("coverage_status", self.intelligence)
        self.assertIn('item.velocity_pct !== null && item.velocity_pct !== undefined && item.velocity_pct !== ""', self.intelligence)
        self.assertIn("not_observed", self.intelligence)
        self.assertIn('const status = item.coverage_status || "unknown"', self.intelligence)
        self.assertIn('coverage.filter((item) => ["observed", "scanned_no_signals"].includes(item.coverage_status))', self.intelligence)
        self.assertIn('number(item.signal_count == null ? null : item.signal_count)', self.intelligence)
        self.assertIn('market ? (market.coverage_status || "unknown") : (NEXUS_MARKET_COORDINATES[country.code] ? "not_observed" : "not_configured")', self.intelligence)
        self.assertIn('market ? (market.coverage_status || "unknown") : "not_observed"', self.intelligence)
        self.assertIn('number(market?.signal_count == null ? null : market.signal_count)', self.intelligence)
        self.assertIn('number(selectedMarket?.signal_count == null ? null : selectedMarket.signal_count)', self.intelligence)
        self.assertIn(".ngi-map-point.is-unknown .ngi-map-dot", self.css)
        self.assertIn(".ngi-country-shape.is-unknown", self.css)
        self.assertIn('"Status unknown"', self.intelligence)
        self.assertIn("cross_market_topics", self.intelligence)
        self.assertIn("category_summary:rawTrendData.category_summary||[]", self.html)
        self.assertIn("const categories = Array.isArray(data.category_summary)", self.intelligence)
        self.assertIn("ngi-category-intelligence", self.intelligence)
        self.assertIn("ngi-coverage-details", self.intelligence)
        self.assertIn("global_timeseries:rawTrendData.global_timeseries||[]", self.html)
        self.assertIn("sourceRows", self.intelligence)
        self.assertIn("successRate", self.intelligence)
        self.assertIn("duplicate_signal_count", self.intelligence)
        self.assertIn("item.market_count", self.intelligence)
        self.assertIn("item.source_count", self.intelligence)
        self.assertNotIn("global_rank", self.intelligence)

    def test_global_pipeline_status_shows_four_real_operational_stages(self):
        self.assertIn("const published = pipelineJobs.filter", self.intelligence)
        self.assertIn('localized("게시 완료", "published", "公開済み")', self.intelligence)
        self.assertIn('class="ngi-production-status"', self.intelligence)

    def test_country_signal_can_open_creator_studio_with_selected_topic(self):
        self.assertIn("data-start-trend=", self.html)
        self.assertIn("b.dataset.startTrend", self.html)
        self.assertIn("go('studio')", self.html)

    def test_voice_caption_and_scene_settings_are_submitted_to_backend(self):
        self.assertIn('id="studio-voice"', self.html)
        self.assertIn('id="studio-voice-rate"', self.html)
        self.assertIn('id="studio-voice-pitch"', self.html)
        self.assertIn('id="studio-caption"', self.html)
        self.assertIn('id="studio-caption-language"', self.html)
        self.assertIn("scene_plan:", self.html)
        self.assertIn('id="studio-scene-timeline"', self.html)

    def test_mobile_trend_cards_keep_text_column_full_width(self):
        self.assertIn("@media(max-width:680px)", self.html)
        self.assertIn("#trends .trend{grid-template-columns:minmax(0,1fr);width:100%;min-width:0}", self.html)
        self.assertIn("#trends .trend .item-main{width:100%;min-width:0}", self.html)
        self.assertIn("#trends .trend .toolbar{display:flex;width:100%;min-width:0;flex-wrap:wrap", self.html)


if __name__ == "__main__":
    unittest.main()
