"""Source-level rules for the production_requests API (runs even where api_server cannot be imported)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
REST = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")


def _block():
    return API.split("def hosted_production_requests_list")[1].split("def _workspace_preferences_locale_missing")[0]


class ProductionRequestsContractTests(unittest.TestCase):
    def test_table_is_allowed_for_the_hosted_client(self):
        self.assertIn('"production_requests",', REST)

    def test_routes_exist_with_membership_check(self):
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/production-requests")', API)
        self.assertIn('@app.post("/api/hosted/workspaces/{workspace_id}/production-requests/archive")', API)
        self.assertGreaterEqual(_block().count("_require_workspace_member("), 2)

    def test_archive_keeps_rows_and_writes_status_with_archived_at(self):
        block = _block()
        self.assertNotIn("client.delete(", block)
        self.assertIn('"status": "archived"', block)
        self.assertIn('"archived_at": datetime.now(timezone.utc).isoformat()', block)
        self.assertIn('"archived_at": "is.null"', block)  # never re-archives or rewrites an archived row
        self.assertIn("max_length=100", API.split("class ProductionRequestsArchiveReq")[1][:200])

    def test_list_hides_archived_rows_unless_asked(self):
        block = _block()
        self.assertIn("include_archived: bool = False", block)
        self.assertTrue(re.search(r'if not include_archived:\s+params\["archived_at"\] = "is.null"', block))


if __name__ == "__main__":
    unittest.main()
