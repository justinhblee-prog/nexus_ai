from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostedAnalyticsContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_analytics_route_is_workspace_member_scoped(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn('client.select("workspace_members"', route)
        self.assertIn('"workspace_id": f"eq.{workspace_id}"', route)
        self.assertIn('"user_id": f"eq.{user[\'user_id\']}"', route)
        self.assertIn('client.select("youtube_connections"', route)
        self.assertIn('"provider": "eq.youtube"', route)
        self.assertIn('"status": "in.(connected,reauth_required)"', route)

    def test_analytics_uses_encrypted_server_credentials_and_read_only_scopes(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("admin.get_credential(connection_id)", route)
        self.assertIn("decrypt_refresh_token(", route)
        self.assertIn("yt-analytics.readonly", route)
        self.assertIn("youtube.readonly", route)
        self.assertIn('build("youtubeAnalytics", "v2"', route)
        self.assertNotIn("youtube.upload", route)
        self.assertNotIn('refresh_token": refresh_token', route)

    def test_analytics_never_reports_metrics_without_workspace_channel_match(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("if not matched_channels:", route)
        self.assertIn('"status": "channel_mismatch"', route)
        self.assertNotIn("if channel_rows and not matched_channels:", route)

    def test_rotated_google_refresh_tokens_are_reencrypted_and_persisted(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("rotated_refresh_token = credentials.refresh_token", route)
        self.assertIn("if rotated_refresh_token and rotated_refresh_token != refresh_token:", route)
        self.assertIn("encrypted_refresh = encrypt_refresh_token(rotated_refresh_token)", route)
        self.assertIn("admin.upsert_credential(", route)
        self.assertIn("credentials.expiry.isoformat() if credentials.expiry else None", route)

    def test_analytics_reports_snapshot_persistence_failures_as_partial(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("snapshot_persisted = True", route)
        self.assertIn("snapshot_persisted = False", route)
        self.assertIn('"snapshot_persisted": snapshot_persisted', route)
        self.assertIn('"snapshot_persistence": "partial" if snapshot_persistence_failed else "saved"', route)
        self.assertIn('"status": "partial" if failed_count or snapshot_persistence_failed else "connected"', route)

    def test_metrics_are_real_and_unavailable_values_are_null(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn('"source": "YouTube Analytics API"', route)
        self.assertIn('"views": None', route)
        self.assertIn('"engagement_rate": None', route)
        self.assertIn('"status": "partial"', route)
        self.assertIn('"status": "scope_required"', route)
        self.assertIn("최근 완료된 28일", route)

    def test_dashboard_and_analytics_views_consume_tenant_metrics(self):
        self.assertIn("/api/hosted/workspaces/'+id+'/analytics", self.workspace)
        self.assertIn("an.views", self.workspace)
        self.assertIn("an.subscriber_count", self.workspace)
        self.assertIn("an.watch_minutes", self.workspace)
        self.assertIn("dashboard-analytics", self.workspace)
        self.assertIn("analytics-status", self.workspace)
        self.assertIn("reauth_required", self.workspace)

    def test_saved_analytics_snapshot_cache_is_workspace_channel_and_provider_scoped(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("and channel_rows and cache_channel_mapping_complete and not refresh", route)
        self.assertIn("cache_channel_mapping_complete", route)
        self.assertIn("len(set(cached_connection_ids)) == len(cached_connection_ids)", route)
        self.assertIn("timedelta(hours=12)", route)
        self.assertIn('client.select("shorts_analytics_snapshots"', route)
        self.assertIn('"workspace_id": f"eq.{workspace_id}"', route)
        self.assertIn('"channel_id": "in.(" + ",".join(channel_ids) + ")"', route)
        self.assertIn('"period": "eq.month"', route)
        self.assertIn('"fetched_at": f"gte.{cutoff}"', route)
        self.assertIn('metric.get("provider_channel_id") != channel.get("provider_channel_id")', route)
        self.assertIn("if len(cached_channels) == len(channel_rows) and len(cached_periods) == 1:", route)
        self.assertIn('"source": "YouTube Analytics API · saved snapshot"', route)
        self.assertIn('"updated_at": max(item["fetched_at"] for item in latest.values())', route)

    def test_initial_workspace_load_reads_saved_analytics_and_renders_cached_metrics(self):
        load_start = self.workspace.index("async function load(){")
        load_end = self.workspace.index("$('refresh').onclick=load", load_start)
        load = self.workspace[load_start:load_end]
        self.assertIn("api('/api/hosted/workspaces/'+id+'/analytics')", load)
        self.assertIn("analytics=analyticsResult.status==='fulfilled'?analyticsResult.value", load)
        self.assertIn("data={overview:o,channels:c.items||[],jobs:j.items||[],schedules,topics,trends,trendApprovals,analytics}", load)
        render_start = self.workspace.index("function render(){")
        render_end = self.workspace.index("\n }", render_start)
        render = self.workspace[render_start:render_end]
        self.assertIn("an.views", render)
        self.assertIn("an.watch_minutes", render)
        self.assertIn("['구독자 수',fmt(an.subscriber_count)]", render)
        self.assertIn("const netSubscribers=an.subscribers_gained!=null&&an.subscribers_lost!=null?", render)
        self.assertIn("['구독자 순증',fmt(netSubscribers)]", render)
        self.assertIn("const fmt=v=>v==null?'—':formatUiNumber(v,{maximumFractionDigits:1})", render)
        self.assertEqual(render.count("['구독자 수',fmt(an.subscriber_count)]"), 1)
        self.assertIn("analytics-status", render)
        self.assertIn("analytics-channels", render)

    def test_discovery_scan_preserves_a_real_zero_item_count(self):
        start = self.workspace.index("function renderTrends(){")
        end = self.workspace.index("\nfunction localDateTimeValue", start)
        render = self.workspace[start:end]
        self.assertIn("scan.item_count??items.length", render)
        self.assertIn("scan.completed_at||scan.updated_at", render)
        self.assertNotIn("scan.item_count||items.length", render)

    def test_cached_analytics_preserves_uncollected_metrics_as_null(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("cached_metric_values[key].append(metric.get(key))", route)
        self.assertIn("all(value is not None for value in values)", route)
        self.assertIn("sum(float(value) for value in values)", route)
        self.assertNotIn("float(metric.get(key) or 0)", route)
        self.assertIn("else None", route)
        self.assertIn("cached_subscribers and all(value is not None for value in cached_subscribers)", route)
        self.assertIn("if cached_duration_complete and cached_views_for_duration > 0", route)
        self.assertIn("engagement = None", route)
        self.assertIn('and cached_totals["views"] > 0', route)

    def test_invalid_google_refresh_grant_is_reported_as_reauthorization_required(self):
        start = self.api.index("def hosted_workspace_analytics(")
        end = self.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        route = self.api[start:end]
        self.assertIn("from google.auth.exceptions import RefreshError", route)
        self.assertIn('"invalid_grant" in error_text', route)
        self.assertIn('"status": "reauth_required" if reauth_required else "error"', route)
        self.assertIn('"status": "in.(connected,reauth_required)"', route)
        self.assertIn('all(item.get("status") == "connected" and analytics_required_scopes.issubset(set(item.get("scopes") or [])) for item in connections)', route)
        self.assertIn("admin.update_connection(", route)
        self.assertIn('{"status": "reauth_required"}', route)
        self.assertIn('if connection.get("status") == "reauth_required":', route)
        self.assertIn('"status": "error"', route)

    def test_discovery_preserves_scan_metadata_and_source_rankings(self):
        self.assertIn("trends=tr", self.workspace)
        self.assertIn("result.scan||{}", self.workspace)
        self.assertIn("t.rank_no", self.workspace)
        self.assertIn("t.source_score", self.workspace)
        self.assertIn("t.growth_pct", self.workspace)
        self.assertIn('rel="noopener noreferrer"', self.workspace)


if __name__ == "__main__":
    unittest.main()
