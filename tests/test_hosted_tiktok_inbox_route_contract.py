from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostedTikTokInboxRouteContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def route(self, marker, end_marker):
        start = self.api.index(marker)
        end = self.api.index(end_marker, start)
        return self.api[start:end]

    def test_variant_context_requires_admin_final_variant_and_parent_approval(self):
        route = self.route(
            "def _hosted_tiktok_inbox_variant_context(",
            "def _tiktok_verified_media_url_prefix(",
        )
        self.assertIn('"role") in {"owner", "admin"}', route)
        self.assertIn('"workspace_id": f"eq.{workspace_id}"', route)
        self.assertIn('"variant_id": f"eq.{variant_id}"', route)
        self.assertIn('variant.get("platform_id") != "tiktok"', route)
        self.assertIn('variant.get("status") != "approved"', route)
        self.assertIn('jobs[0].get("approval_status") != "approved"', route)
        self.assertIn('"provider": "eq.tiktok"', route)
        self.assertIn('"video.upload" not in scopes', route)

    def test_preview_is_private_short_lived_and_operator_gated(self):
        route = self.route(
            'def hosted_tiktok_inbox_preview(',
            '@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/variants/{variant_id}/inbox-deliveries")',
        )
        self.assertIn('admin.create_signed_url(variant["storage_key"], 900)', route)
        self.assertIn('if not config.inbox_upload_enabled:', route)
        self.assertIn('"consent_required": True', route)
        self.assertIn('"publicly_published": False', route)
        self.assertIn('_tiktok_verified_media_url_prefix()', route)

    def test_delivery_requires_explicit_consent_and_fresh_review_digest(self):
        route = self.route(
            'def hosted_tiktok_inbox_delivery(',
            '@app.get("/api/hosted/workspaces/{workspace_id}/tiktok/inbox-deliveries")',
        )
        self.assertIn('req.consent_confirmed is not True', route)
        self.assertIn('req.preview_sha256 != preview_snapshot["content_sha256"]', route)
        self.assertIn('if not config.inbox_upload_enabled:', route)
        self.assertIn('resolve_tiktok_inbox_access_token(', route)
        self.assertIn('decrypt_token=decrypt_refresh_token', route)
        self.assertIn('encrypt_token=encrypt_refresh_token', route)
        self.assertIn('deliver_approved_variant_to_tiktok_inbox(', route)
        self.assertIn('consent_version=TIKTOK_INBOX_CONSENT_VERSION', route)
        self.assertIn('content_sha256=snapshot["content_sha256"]', route)
        self.assertIn('"publicly_published": False', route)

    def test_history_and_reconciliation_are_workspace_and_admin_scoped(self):
        history = self.route(
            'def hosted_tiktok_inbox_delivery_history(',
            '@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/inbox-deliveries/{delivery_id}/reconcile")',
        )
        reconcile = self.route(
            'def hosted_tiktok_inbox_delivery_reconcile(',
            '@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/variants/{variant_id}/retry")',
        )
        for route in (history, reconcile):
            self.assertIn('"role") in {"owner", "admin"}', route)
        self.assertIn('delivery.get("workspace_id") != workspace_id', reconcile)
        self.assertIn('delivery.get("state") not in {"upload_initiated", "pending"}', reconcile)
        self.assertIn('"provider": "eq.tiktok"', reconcile)
        self.assertIn('"video.upload" not in (connection.get("scopes") or [])', reconcile)
        self.assertIn('reconcile_tiktok_inbox_delivery(', reconcile)

    def test_ui_requires_a_per_delivery_confirmation_and_never_auto_posts(self):
        start = self.workspace.index("async function loadTikTokInboxVariants(){")
        end = self.workspace.index("async function loadApprovalGovernance(){", start)
        ui = self.workspace[start:end]
        self.assertIn("data-tiktok-consent", ui)
        self.assertIn("if(!checkbox.checked)", ui)
        self.assertIn("if(!confirm(", ui)
        self.assertIn("consent_confirmed:true", ui)
        self.assertIn("idempotency_key:'nexus-'+crypto.randomUUID()", ui)
        self.assertIn("const messages={", ui)
        for panel_key in ("panelTitle:", "panelIntro:"):
            self.assertIn(panel_key, ui)
        self.assertIn("void loadTikTokInboxVariants()", self.workspace)
        for locale in ("ko:{", "en:{", "ja:{"):
            self.assertIn(locale, ui)
        for key in ("consent:", "confirm:", "sending:", "reconcileNeeded:", "uncertain:", "inboxDone:"):
            self.assertIn(key, ui)
        self.assertIn("Complete final publishing in the TikTok app.", ui)
        self.assertIn("重複防止のため自動再試行は行いません。", ui)


if __name__ == "__main__":
    unittest.main()
