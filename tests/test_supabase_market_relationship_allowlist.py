import unittest
from unittest.mock import Mock

from supabase_rest import SupabaseRestClient


ENV = {
    "NEXUS_HOSTED_AUTH_ENABLED": "true",
    "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
    "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
}


class SupabaseMarketRelationshipAllowlistTests(unittest.TestCase):
    def test_authenticated_client_can_read_explicit_market_relationships(self):
        http = Mock()
        response = Mock(status_code=200)
        response.json.return_value = [{
            "from_region": "KR",
            "to_region": "US",
            "relationship_kind": "source_link",
            "relationship_status": "observed_relationship",
            "evidence_observation_ids": ["observation-kr", "observation-us"],
            "evidence_url": "https://example.test/report",
        }]
        http.return_value = response

        client = SupabaseRestClient(
            "verified.user.jwt", env=ENV, http_request=http
        )
        rows = client.select("public_trend_market_relationships", {
            "select": "from_region,to_region,relationship_kind,relationship_status,evidence_observation_ids,evidence_url",
            "order": "created_at.desc",
            "limit": "100",
        })

        self.assertEqual(rows[0]["from_region"], "KR")
        self.assertEqual(rows[0]["to_region"], "US")
        args, kwargs = http.call_args
        self.assertEqual(args[0], "GET")
        self.assertTrue(args[1].endswith(
            "/rest/v1/public_trend_market_relationships"
        ))
        self.assertEqual(
            kwargs["headers"]["Authorization"], "Bearer verified.user.jwt"
        )
        self.assertEqual(
            kwargs["headers"]["apikey"], ENV["NEXUS_SUPABASE_PUBLISHABLE_KEY"]
        )
        self.assertEqual(kwargs["params"]["limit"], "100")
        self.assertNotIn("service_role", str(kwargs["headers"]).lower())


if __name__ == "__main__":
    unittest.main()
