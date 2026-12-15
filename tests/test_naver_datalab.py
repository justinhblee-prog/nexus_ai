import os
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

import requests

import naver_datalab


class NaverDataLabAdapterTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "NEXUS_NAVER_DATALAB_ENABLED": "true",
            "NEXUS_NAVER_DATALAB_CLIENT_ID": "test-client-id",
            "NEXUS_NAVER_DATALAB_CLIENT_SECRET": "test-client-secret",
            "NEXUS_NAVER_DATALAB_MONTHLY_BUDGET": "100",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.groups = [{"groupName": "AI", "keywords": ["인공지능", "AI"]}]

    def test_disabled_by_default(self):
        with patch.dict(os.environ, {"NEXUS_NAVER_DATALAB_ENABLED": "false"}):
            with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "disabled"):
                naver_datalab.fetch_naver_datalab_trends(self.groups, start_date="2026-12-01", end_date="2026-12-08")

    def test_enabled_flag_is_whitespace_and_case_insensitive(self):
        for enabled_value in (" true ", " TRUE ", "1", " yes ", "ON"):
            with self.subTest(enabled_value=enabled_value), patch.dict(
                os.environ, {"NEXUS_NAVER_DATALAB_ENABLED": enabled_value}
            ):
                session = Mock()
                response = Mock(status_code=200)
                response.json.return_value = {"results": []}
                session.post.return_value = response
                result = naver_datalab.fetch_naver_datalab_trends(
                    self.groups,
                    start_date="2026-12-01",
                    end_date="2026-12-08",
                    budget_guard=Mock(return_value=True),
                    session=session,
                )
                self.assertEqual(result["storage_policy"], "ephemeral_only_no_persistence_or_cache")
                session.post.assert_called_once()

    def test_supabase_budget_wrapper_uses_same_normalized_enabled_flag(self):
        for enabled_value in (" true ", " TRUE ", "1", " yes ", "ON"):
            with self.subTest(enabled_value=enabled_value), patch.dict(
                os.environ, {"NEXUS_NAVER_DATALAB_ENABLED": enabled_value}
            ):
                session = Mock()
                response = Mock(status_code=200)
                response.json.return_value = {"results": []}
                session.post.return_value = response
                admin = Mock()
                admin.reserve_naver_search_trend_request.return_value = True
                naver_datalab.fetch_naver_datalab_trends_with_supabase_budget(
                    self.groups,
                    start_date="2026-12-01",
                    end_date="2026-12-08",
                    session=session,
                    admin_client=admin,
                )
                admin.reserve_naver_search_trend_request.assert_called_once()
                session.post.assert_called_once()

    def test_rejects_future_and_overlong_ranges_before_budget_or_network(self):
        cases = (
            ("2026-12-01", "2099-01-01"),
            ("2020-01-01", "2021-01-02"),
        )
        for start_date, end_date in cases:
            with self.subTest(start_date=start_date, end_date=end_date):
                session = Mock()
                guard = Mock(return_value=True)
                with self.assertRaisesRegex(ValueError, "at most 366 calendar days"):
                    naver_datalab.fetch_naver_datalab_trends(
                        self.groups,
                        start_date=start_date,
                        end_date=end_date,
                        budget_guard=guard,
                        session=session,
                    )
                guard.assert_not_called()
                session.post.assert_not_called()

    def test_accepts_only_one_day_utc_rollover_for_local_calendar_end_date(self):
        session = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"results": []}
        session.post.return_value = response
        with patch.object(naver_datalab, "datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
            result = naver_datalab.fetch_naver_datalab_trends(
                self.groups,
                start_date="2026-12-01",
                end_date="2026-12-15",
                budget_guard=Mock(return_value=True),
                session=session,
            )
        self.assertEqual(result["results"], [])
        session.post.assert_called_once()

        session.reset_mock()
        guard = Mock(return_value=True)
        with patch.object(naver_datalab, "datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
            with self.assertRaisesRegex(ValueError, "at most 366 calendar days"):
                naver_datalab.fetch_naver_datalab_trends(
                    self.groups,
                    start_date="2026-12-01",
                    end_date="2026-12-16",
                    budget_guard=guard,
                    session=session,
                )
        guard.assert_not_called()
        session.post.assert_not_called()

    def test_requires_durable_budget_guard_before_network_call(self):
        session = Mock()
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "budget guard"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08", session=session
            )
        session.post.assert_not_called()

    def test_sends_api_hub_credentials_and_returns_ephemeral_relative_series(self):
        session = Mock()
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "results": [{
                "title": "AI",
                "keywords": ["인공지능", "AI"],
                "data": [{"period": "2026-12-01", "ratio": 72.5}, {"period": "2026-12-02", "ratio": 100}],
            }]
        }
        session.post.return_value = response
        guard = Mock(return_value=True)

        result = naver_datalab.fetch_naver_datalab_trends(
            self.groups, start_date="2026-12-01", end_date="2026-12-08",
            budget_guard=guard, session=session,
        )

        guard.assert_called_once()
        args, kwargs = session.post.call_args
        self.assertEqual(args[0], naver_datalab.NAVER_SEARCH_TREND_URL)
        self.assertEqual(kwargs["headers"]["X-NCP-APIGW-API-KEY-ID"], "test-client-id")
        self.assertEqual(kwargs["headers"]["X-NCP-APIGW-API-KEY"], "test-client-secret")
        self.assertEqual(kwargs["json"]["keywordGroups"], self.groups)
        self.assertEqual(result["results"][0]["data"][0]["ratio"], 72.5)
        self.assertEqual(result["results"][0]["normalization_scope"], "each keyword group independently; peak=100")
        self.assertEqual(result["storage_policy"], "ephemeral_only_no_persistence_or_cache")

    def test_ignores_provider_ratios_that_overflow_float_conversion(self):
        session = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {
            "results": [{
                "title": "AI",
                "keywords": ["AI"],
                "data": [
                    {"period": "2026-12-01", "ratio": 10 ** 1000},
                    {"period": "2026-12-02", "ratio": 50},
                ],
            }]
        }
        session.post.return_value = response
        result = naver_datalab.fetch_naver_datalab_trends(
            self.groups, start_date="2026-12-01", end_date="2026-12-08",
            budget_guard=Mock(return_value=True), session=session,
        )
        self.assertEqual(result["results"][0]["data"], [{"period": "2026-12-02", "ratio": 50.0}])


    def test_supabase_service_client_is_wired_as_durable_budget_guard(self):
        session = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {"results": []}
        session.post.return_value = response
        admin = Mock()
        admin.reserve_naver_search_trend_request.return_value = True

        result = naver_datalab.fetch_naver_datalab_trends_with_supabase_budget(
            self.groups,
            start_date="2026-12-01",
            end_date="2026-12-08",
            session=session,
            admin_client=admin,
        )

        admin.reserve_naver_search_trend_request.assert_called_once()
        month, budget = admin.reserve_naver_search_trend_request.call_args.args
        self.assertRegex(month, r"^\d{4}-(0[1-9]|1[0-2])$")
        self.assertEqual(budget, 100)
        session.post.assert_called_once()
        self.assertEqual(result["storage_policy"], "ephemeral_only_no_persistence_or_cache")

    def test_supabase_budget_reservation_failure_never_calls_provider(self):
        session = Mock()
        admin = Mock()
        admin.reserve_naver_search_trend_request.return_value = False
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "budget exhausted"):
            naver_datalab.fetch_naver_datalab_trends_with_supabase_budget(
                self.groups,
                start_date="2026-12-01",
                end_date="2026-12-08",
                session=session,
                admin_client=admin,
            )
        session.post.assert_not_called()

    def test_provider_redirect_is_rejected_without_following_or_forwarding_credentials(self):
        session = Mock()
        response = Mock(status_code=302)
        response.headers = {"Location": "https://attacker.example/collect"}
        session.post.return_value = response
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "unexpected redirect"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=Mock(return_value=True), session=session,
            )
        self.assertEqual(session.post.call_args.kwargs["allow_redirects"], False)
        session.get.assert_not_called()
        session.request.assert_not_called()
    def test_rejects_more_provider_result_groups_than_requested(self):
        session = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {
            "results": [
                {"title": "AI", "keywords": ["AI"], "data": []},
                {"title": "unexpected", "keywords": ["unexpected"], "data": []},
            ]
        }
        session.post.return_value = response
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "valid trend results"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups,
                start_date="2026-12-01",
                end_date="2026-12-08",
                budget_guard=Mock(return_value=True),
                session=session,
            )

    def test_budget_exhaustion_prevents_provider_call(self):
        session = Mock()
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "budget exhausted"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda month, limit: False, session=session,
            )
        session.post.assert_not_called()

    def test_rejects_more_than_five_groups_or_twenty_keywords(self):
        too_many_groups = [{"groupName": str(i), "keywords": ["x"]} for i in range(6)]
        with self.assertRaises(ValueError):
            naver_datalab.fetch_naver_datalab_trends(
                too_many_groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda *_: True,
            )
        too_many_keywords = [{"groupName": "x", "keywords": [str(i) for i in range(21)]}]
        with self.assertRaises(ValueError):
            naver_datalab.fetch_naver_datalab_trends(
                too_many_keywords, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda *_: True,
            )

    def test_redacts_provider_authentication_errors(self):
        session = Mock()
        response = Mock()
        response.status_code = 401
        response.raise_for_status.side_effect = requests.HTTPError("bad key test-client-secret", response=response)
        session.post.return_value = response
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "rejected"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda *_: True, session=session,
            )

    def test_sanitizes_non_finite_ratios_and_rejects_unbounded_response_shapes(self):
        session = Mock()
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "results": [{
                "title": "AI",
                "keywords": ["AI"],
                "data": [
                    {"period": "2026-12-01", "ratio": 50},
                    {"period": "2026-12-02", "ratio": float("nan")},
                    {"period": "2026-12-03", "ratio": float("inf")},
                    {"period": "2026-12-04", "ratio": True},
                ],
            }]
        }
        session.post.return_value = response
        result = naver_datalab.fetch_naver_datalab_trends(
            self.groups, start_date="2026-12-01", end_date="2026-12-08",
            budget_guard=lambda *_: True, session=session,
        )
        self.assertEqual(result["results"][0]["data"], [{"period": "2026-12-01", "ratio": 50.0}])

        response.json.return_value = {
            "results": [{"title": "AI", "keywords": "not-a-list", "data": []}]
        }
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "keyword metadata"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda *_: True, session=session,
            )

        response.json.return_value = {"results": [{"title": "AI", "keywords": [], "data": [None] * 5001}]}
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "invalid trend result"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda *_: True, session=session,
            )

    def test_budget_guard_exceptions_are_sanitized(self):
        def broken_guard(*_args):
            raise RuntimeError("secret backend detail")

        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "could not be reserved") as raised:
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=broken_guard,
            )
        self.assertNotIn("secret backend detail", str(raised.exception))

    def test_rejects_invalid_dates_and_time_unit(self):
        with self.assertRaises(ValueError):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-02", end_date="2026-12-01",
                budget_guard=lambda *_: True,
            )
        with self.assertRaises(ValueError):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                time_unit="hour", budget_guard=lambda *_: True,
            )



    def test_rejects_non_string_or_control_character_group_names_and_keywords(self):
        invalid_groups = (
            [{"groupName": {"name": "AI"}, "keywords": ["AI"]}],
            [{"groupName": "AI" * 51, "keywords": ["AI"]}],
            [{"groupName": "AI\x00hidden", "keywords": ["AI"]}],
            [{"groupName": "AI", "keywords": ["AI\x7fhidden"]}],
        )
        for groups in invalid_groups:
            with self.subTest(groups=groups):
                session = Mock()
                guard = Mock(return_value=True)
                with self.assertRaises(ValueError):
                    naver_datalab.fetch_naver_datalab_trends(
                        groups, start_date="2026-12-01", end_date="2026-12-08",
                        budget_guard=guard, session=session,
                    )
                guard.assert_not_called()
                session.post.assert_not_called()

    def test_rejects_malformed_provider_keyword_and_title_metadata(self):
        session = Mock()
        response = Mock(status_code=200)
        session.post.return_value = response
        invalid_results = (
            {"title": "AI", "keywords": ["AI", None], "data": []},
            {"title": "AI", "keywords": ["A\x00I"], "data": []},
            {"title": "AI" * 51, "keywords": ["AI"], "data": []},
            {"title": "AI\x7f", "keywords": ["AI"], "data": []},
        )
        for row in invalid_results:
            with self.subTest(row=row):
                response.json.return_value = {"results": [row]}
                with self.assertRaises(naver_datalab.NaverDataLabError):
                    naver_datalab.fetch_naver_datalab_trends(
                        self.groups, start_date="2026-12-01", end_date="2026-12-08",
                        budget_guard=lambda *_: True, session=session,
                    )


    def test_rejects_provider_keyword_metadata_over_limit(self):
        session = Mock()
        response = Mock(status_code=200)
        response.json.return_value = {
            "results": [{
                "title": "AI",
                "keywords": ["keyword"] * (naver_datalab.NAVER_MAX_KEYWORDS_PER_GROUP + 1),
                "data": [],
            }]
        }
        session.post.return_value = response
        with self.assertRaisesRegex(naver_datalab.NaverDataLabError, "keyword metadata"):
            naver_datalab.fetch_naver_datalab_trends(
                self.groups, start_date="2026-12-01", end_date="2026-12-08",
                budget_guard=lambda *_: True, session=session,
            )


if __name__ == "__main__":
    unittest.main()