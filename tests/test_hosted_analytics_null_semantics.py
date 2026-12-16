"""Hosted workspace Analytics: missing provider values stay null, never zero."""
import math
import types
import unittest
from unittest.mock import Mock, patch

try:
    import api_server
except ModuleNotFoundError as exc:  # lightweight CI installs omit provider/generation deps
    raise unittest.SkipTest(f"api_server runtime dependency missing: {exc}") from exc


WORKSPACE_ID = "wsp_aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
USER_ID = "11111111-1111-4111-8111-111111111111"
SCOPES = [
    "https://www.googleapis.com/auth/yt-analytics.readonly",
    "https://www.googleapis.com/auth/youtube.readonly",
]
HEADERS = [
    "views", "estimatedMinutesWatched", "averageViewDuration",
    "likes", "comments", "shares", "subscribersGained", "subscribersLost",
]


class _Request:
    def __init__(self, result):
        self.result = result

    def execute(self):
        return self.result


class _Query:
    def __init__(self, result):
        self.result = result

    def execute(self):
        return self.result


class _Reports:
    def __init__(self, result):
        self.result = result

    def query(self, **_kwargs):
        return _Query(self.result)


class _Analytics:
    def __init__(self, result):
        self.result = result

    def reports(self):
        return _Reports(self.result)


class _Channels:
    def __init__(self, payload):
        self.payload = payload

    def list(self, **_kwargs):
        return _Request(self.payload)


class _YouTube:
    def __init__(self, channel_id, statistics):
        self.payload = {"items": [{"id": channel_id, "statistics": statistics}]}

    def channels(self):
        return _Channels(self.payload)


class _FakeCredentials:
    def __init__(self, **_kwargs):
        self.refresh_token = "refresh-token"
        self.expiry = None

    def refresh(self, _request):
        return None


def _request():
    return types.SimpleNamespace(state=types.SimpleNamespace(
        hosted_user={"user_id": USER_ID},
        hosted_access_token="token",
    ))


def _client(connections, channels):
    client = Mock()

    def select(table, params):
        if table == "workspace_members":
            return [{"role": "owner"}]
        if table == "youtube_connections":
            return connections
        if table == "shorts_channels":
            return channels
        raise AssertionError("Unexpected table read: " + table)

    client.select.side_effect = select
    return client


def _admin():
    admin = Mock()
    admin.get_credential.return_value = {
        "encrypted_refresh_token_hex": "00",
        "encryption_key_version": "v1",
        "encryption_provider": "youtube",
    }
    return admin


def _run(connections, channels, built):
    client = _client(connections, channels)
    admin = _admin()
    config = types.SimpleNamespace(client_id="client-id", client_secret="client-secret")
    with patch.object(api_server, "_hosted_rest_client", return_value=client), \
         patch.object(api_server, "SupabaseAdminRestClient", return_value=admin), \
         patch.object(api_server, "GoogleOAuthConfig") as config_type, \
         patch.object(api_server, "decrypt_refresh_token", return_value="refresh-token"), \
         patch.object(api_server, "encrypt_refresh_token", return_value={"ciphertext_hex": "00", "key_version": "v1"}), \
         patch("google.oauth2.credentials.Credentials", _FakeCredentials), \
         patch("google.auth.transport.requests.Request", lambda: None), \
         patch("googleapiclient.discovery.build", side_effect=built):
        config_type.from_env.return_value = config
        result = api_server.hosted_workspace_analytics(WORKSPACE_ID, _request(), refresh=True)
    return result, admin


def _connection(connection_id):
    return {
        "connection_id": connection_id,
        "display_name": "Channel " + connection_id,
        "status": "connected",
        "scopes": SCOPES,
    }


def _channel(channel_id, connection_id, provider_channel_id):
    return {
        "channel_id": channel_id,
        "connection_id": connection_id,
        "provider_channel_id": provider_channel_id,
        "display_name": "Channel " + channel_id,
    }


class HostedAnalyticsNullSemanticsTests(unittest.TestCase):
    def test_optional_metric_parser_keeps_uncollected_values_null(self):
        self.assertIsNone(api_server._optional_youtube_metric(None, integer=True))
        self.assertIsNone(api_server._optional_youtube_metric(True, integer=True))
        self.assertIsNone(api_server._optional_youtube_metric("not-a-number"))
        self.assertIsNone(api_server._optional_youtube_metric(float("nan")))
        self.assertIsNone(api_server._optional_youtube_metric(math.inf))
        self.assertEqual(api_server._optional_youtube_metric(0, integer=True), 0)
        self.assertEqual(api_server._optional_youtube_metric("12.9", integer=True), 12)
        self.assertAlmostEqual(api_server._optional_youtube_metric("17.25"), 17.25)

    def test_empty_provider_report_returns_null_metrics_instead_of_zero(self):
        connections = [_connection("c1")]
        channels = [_channel("ch1", "c1", "UC1")]
        analytics = _Analytics({"columnHeaders": [{"name": "views"}], "rows": []})
        youtube = _YouTube("UC1", {"subscriberCount": "1500", "hiddenSubscriberCount": False})
        result, admin = _run(connections, channels, [analytics, youtube])

        self.assertEqual(result["status"], "connected")
        for key in (
            "views", "watch_minutes", "average_view_duration_seconds", "likes",
            "comments", "shares", "subscribers_gained", "subscribers_lost",
            "engagement_rate",
        ):
            self.assertIsNone(result[key], key)
        self.assertEqual(result["subscriber_count"], 1500)
        self.assertIsNone(result["channels"][0]["views"])
        admin.save_analytics_snapshot.assert_called_once()
        saved_metric = admin.save_analytics_snapshot.call_args.args[2]
        self.assertIsNone(saved_metric["views"])
        self.assertEqual(saved_metric["subscriber_count"], 1500)

    def test_zero_views_do_not_fabricate_zero_engagement_or_duration(self):
        connections = [_connection("c1")]
        channels = [_channel("ch1", "c1", "UC1")]
        analytics = _Analytics({
            "columnHeaders": [{"name": name} for name in HEADERS],
            "rows": [[0, 0, 0, 0, 0, 0, 0, 0]],
        })
        youtube = _YouTube("UC1", {"subscriberCount": "1500", "hiddenSubscriberCount": False})
        result, _admin = _run(connections, channels, [analytics, youtube])

        self.assertEqual(result["views"], 0)
        self.assertEqual(result["likes"], 0)
        self.assertIsNone(result["engagement_rate"])
        self.assertIsNone(result["average_view_duration_seconds"])

    def test_partial_channel_metric_coverage_withholds_totals_instead_of_summing_subset(self):
        connections = [_connection("c1"), _connection("c2")]
        channels = [_channel("ch1", "c1", "UC1"), _channel("ch2", "c2", "UC2")]
        complete = _Analytics({
            "columnHeaders": [{"name": name} for name in HEADERS],
            "rows": [[1000, 500, 30, 100, 20, 10, 15, 3]],
        })
        missing = _Analytics({"columnHeaders": [{"name": "views"}], "rows": []})
        youtube_one = _YouTube("UC1", {"subscriberCount": "1500", "hiddenSubscriberCount": False})
        youtube_two = _YouTube("UC2", {"subscriberCount": "200", "hiddenSubscriberCount": False})
        result, _admin = _run(
            connections, channels,
            [complete, youtube_one, missing, youtube_two],
        )

        self.assertEqual(result["status"], "connected")
        self.assertIsNone(result["views"])
        self.assertIsNone(result["likes"])
        self.assertIsNone(result["average_view_duration_seconds"])
        self.assertIsNone(result["engagement_rate"])
        # Subscriber counts were reported by both channels, so that total remains valid.
        self.assertEqual(result["subscriber_count"], 1700)
        self.assertEqual(result["channels"][0]["views"], 1000)
        self.assertIsNone(result["channels"][1]["views"])

    def test_hidden_subscriber_count_is_withheld_from_total(self):
        connections = [_connection("c1"), _connection("c2")]
        channels = [_channel("ch1", "c1", "UC1"), _channel("ch2", "c2", "UC2")]
        report = {
            "columnHeaders": [{"name": name} for name in HEADERS],
            "rows": [[100, 50, 30, 10, 2, 1, 5, 1]],
        }
        result, _admin = _run(
            connections, channels,
            [
                _Analytics(report), _YouTube("UC1", {"subscriberCount": "1500", "hiddenSubscriberCount": False}),
                _Analytics(report), _YouTube("UC2", {"hiddenSubscriberCount": True}),
            ],
        )

        self.assertEqual(result["views"], 200)
        self.assertIsNone(result["subscriber_count"])
        self.assertIsNone(result["channels"][1]["subscriber_count"])


if __name__ == "__main__":
    unittest.main()
