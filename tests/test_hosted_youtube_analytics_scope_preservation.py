from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostedYouTubeAnalyticsScopePreservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        start = cls.api.index('def hosted_workspace_analytics(')
        end = cls.api.index('@app.post("/api/hosted/workspaces/{workspace_id}/jobs")', start)
        cls.route = cls.api[start:end]

    def test_analytics_requires_read_only_scopes(self):
        self.assertIn('"https://www.googleapis.com/auth/yt-analytics.readonly"', self.route)
        self.assertIn('"https://www.googleapis.com/auth/youtube.readonly"', self.route)
        self.assertIn('if not required_scopes.issubset(scopes):', self.route)

    def test_rotated_refresh_token_preserves_all_previously_granted_scopes(self):
        self.assertIn('Credentials(token=None, refresh_token=refresh_token', self.route)
        self.assertIn('scopes=sorted(required_scopes)', self.route)
        self.assertIn('encrypted_refresh["key_version"], sorted(scopes)', self.route)
        self.assertNotIn('encrypted_refresh["key_version"], sorted(required_scopes)', self.route)


    def test_cached_metrics_require_current_analytics_authorization(self):
        self.assertIn('analytics_required_scopes.issubset(set(item.get("scopes") or []))', self.route)
        self.assertIn('required_scopes = analytics_required_scopes', self.route)

    def test_unavailable_analytics_never_fabricates_metrics(self):
        self.assertIn('"status": "scope_required"', self.route)
        self.assertIn('"views": None', self.route)
        self.assertIn('"source": None', self.route)


if __name__ == "__main__":
    unittest.main()
