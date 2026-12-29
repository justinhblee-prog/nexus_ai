"""Source-level rules for the lip-sync order flow (runs even where api_server cannot be imported)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
REST = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")
ADMIN = (ROOT / "supabase_admin.py").read_text(encoding="utf-8")
SQL = (ROOT / "supabase/migrations/20261229120000_nexus_lipsync_orders.sql").read_text(encoding="utf-8")

KEY_RPCS = [
    "lipsync_orders_by_api_key", "lipsync_order_claim_by_api_key", "lipsync_upload_target_by_api_key",
    "lipsync_order_result_by_api_key", "lipsync_order_fail_by_api_key", "lipsync_approved_by_api_key",
    "lipsync_mark_published_by_api_key",
]


class LipsyncOrdersContractTests(unittest.TestCase):
    def test_every_api_key_rpc_is_allow_listed_and_granted_to_anon_only(self):
        for name in KEY_RPCS:
            self.assertIn(f'"{name}"', REST)
            self.assertRegex(SQL, rf"GRANT EXECUTE ON FUNCTION public\.{name}\(.*?\) TO anon;")
            self.assertRegex(SQL, rf"REVOKE ALL ON FUNCTION public\.{name}\(.*?\) FROM PUBLIC, authenticated;")

    def test_approval_is_not_reachable_with_an_api_key(self):
        self.assertIn('"lipsync_order_approve"', REST.split("_ALLOWED_RPCS")[1].split("\n")[0])
        key_block = REST.split("_API_KEY_RPCS = {")[1].split("}")[0]
        self.assertNotIn("lipsync_order_approve", key_block)
        self.assertRegex(SQL, r"REVOKE ALL ON FUNCTION public\.lipsync_order_approve\(text, uuid\) FROM PUBLIC, anon;")
        self.assertRegex(SQL, r"GRANT EXECUTE ON FUNCTION public\.lipsync_order_approve\(text, uuid\) TO authenticated;")
        # the api-key routes never write status 'approved'
        keyed = API.split("# --- home PC agent (X-Api-Key)")[1].split("def _workspace_preferences_locale_missing")[0]
        self.assertNotIn("'approved'", keyed)
        self.assertNotIn("lipsync_order_approve", keyed)

    def test_publish_requires_prior_human_approval_in_sql(self):
        self.assertRegex(SQL, r"AND status = 'approved' AND approved_at IS NOT NULL\s+RETURNING \* INTO v_row;")
        self.assertIn("only an approved order can be marked published", SQL)
        self.assertIn("status = 'approved' AND order_state = 'done' AND approved_at IS NOT NULL", SQL)

    def test_done_needs_both_files(self):
        self.assertIn("both mp4 and srt must be uploaded and described", SQL)
        self.assertIn("FOREACH v_role IN ARRAY ARRAY['mp4','srt']", SQL)

    def test_migration_is_additive_only(self):
        upper = SQL.upper()
        for forbidden in ("DROP TABLE", "DROP COLUMN", "DELETE FROM", "TRUNCATE", "DROP POLICY"):
            self.assertNotIn(forbidden, upper)
        self.assertIn("CHECK (kind IN ('shorts','blog','lipsync_video'))", SQL)

    def test_paths_are_registered_for_api_key_auth(self):
        for path in ("/api/lipsync/orders", "/api/lipsync/orders/claim", "/api/lipsync/orders/upload",
                     "/api/lipsync/orders/result", "/api/lipsync/orders/fail", "/api/lipsync/approved",
                     "/api/lipsync/file", "/api/lipsync/published"):
            self.assertIn(f'"{path}"', API.split("LIPSYNC_API_KEY_PATHS = {")[1].split("}")[0])

    def test_storage_keys_are_fixed_and_never_taken_from_the_caller(self):
        self.assertIn("_LIPSYNC_KEY = re.compile", ADMIN)
        self.assertNotRegex(API.split("async def lipsync_order_upload")[1].split("@app.post")[0], r"storage_key\s*=\s*req")
        # shorts storage rules were not widened
        self.assertEqual(ADMIN.count(r"-source\.(?:mp4|png|jpg|mp3|wav))"), 4)

    def test_nothing_publishes_or_deletes(self):
        block = API.split("class LipsyncOrderSpec")[1].split("def _workspace_preferences_locale_missing")[0]
        self.assertNotIn("client.delete(", block)
        self.assertNotIn("allow_auto_publish", block)
        self.assertNotIn("youtube", block.lower())


class LipsyncOrdersUiWiringTests(unittest.TestCase):
    def test_review_screen_module_is_wired_into_workspace(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/frontend/nexus-lipsync-orders.js"></script>', html)
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-lipsync-orders.css">', html)
        self.assertIn("window.NexusLipsyncOrders?.init({state:()=>({active}),api,say})", html)
        self.assertTrue((ROOT / "frontend" / "nexus-lipsync-orders.js").is_file())

    def test_browser_module_only_uses_bearer_routes(self):
        js = (ROOT / "frontend" / "nexus-lipsync-orders.js").read_text(encoding="utf-8")
        self.assertIn("/lipsync-orders", js)
        self.assertNotIn("/api/lipsync/", js)  # the X-Api-Key routes are never used from the browser
        self.assertNotIn("X-Api-Key", js)


if __name__ == "__main__":
    unittest.main()
