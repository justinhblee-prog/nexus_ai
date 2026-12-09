import unittest
from unittest.mock import Mock

import requests

from gdelt_doc import GDELTDocClient, GDELTDocError


class FakeResponse:
    def __init__(self, payload=None, *, status_code=200, headers=None):
        self.payload = payload
        self.status_code = status_code
        self.headers = headers or {"Content-Type": "application/json"}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class GDELTDocClientTests(unittest.TestCase):
    def client(self, session, sleeps=None):
        clock = {"now": 0.0}
        waits = sleeps if sleeps is not None else []
        def sleep(seconds):
            waits.append(seconds)
            clock["now"] += seconds
        return GDELTDocClient(
            session=session,
            sleep=sleep,
            monotonic=lambda: clock["now"],
            max_retries=1,
        ), waits

    def test_rejects_non_finite_or_non_numeric_client_limits(self):
        session = Mock()
        invalid_options = (
            {"min_interval_seconds": float("nan")},
            {"min_interval_seconds": float("inf")},
            {"min_interval_seconds": True},
            {"min_interval_seconds": "5"},
            {"min_interval_seconds": 10**1000},
            {"timeout_seconds": float("nan")},
            {"timeout_seconds": float("inf")},
            {"timeout_seconds": False},
            {"timeout_seconds": 10**1000},
            {"max_retries": True},
            {"max_retries": 1.5},
        )
        for options in invalid_options:
            with self.subTest(options=options), self.assertRaises(ValueError):
                GDELTDocClient(session=session, **options)
        session.get.assert_not_called()

    def test_normalizes_source_attributed_article_evidence_without_inventing_metrics(self):
        session = Mock()
        session.get.return_value = FakeResponse({"articles": [{
            "title": "Global trend story",
            "url": "https://example.com/story",
            "domain": "example.com",
            "language": "English",
            "sourcecountry": "United States",
            "seendate": "20261209T120000Z",
        }]})
        client, _ = self.client(session)
        rows = client.search_articles('"global trend"', timespan="7d", max_records=20)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_id"], "gdelt_doc")
        self.assertEqual(rows[0]["source_country"], "United States")
        self.assertEqual(rows[0]["seen_at"], "20261209T120000Z")
        self.assertNotIn("score", rows[0])
        self.assertEqual(session.get.call_args.kwargs["params"]["maxrecords"], 20)

    def test_rejects_invalid_arguments_before_network_request(self):
        session = Mock()
        client, _ = self.client(session)
        for kwargs in (
            {"query": ""},
            {"query": "topic", "timespan": "0d"},
            {"query": "topic", "max_records": 251},
            {"query": "topic", "max_records": True},
            {"query": "topic", "sort": "random"},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                query = kwargs.pop("query")
                client.search_articles(query, **kwargs)
        session.get.assert_not_called()

    def test_enforces_minimum_five_second_spacing(self):
        session = Mock()
        session.get.side_effect = [FakeResponse({"articles": []}), FakeResponse({"articles": []})]
        client, waits = self.client(session)
        client.search_articles("climate")
        client.search_articles("climate")
        self.assertGreaterEqual(sum(waits), 5.0)

    def test_retries_rate_limit_once_with_bounded_wait(self):
        session = Mock()
        session.get.side_effect = [
            FakeResponse(status_code=429, headers={"Retry-After": "2"}),
            FakeResponse({"articles": []}),
        ]
        client, waits = self.client(session)
        self.assertEqual(client.search_articles("climate"), [])
        self.assertGreaterEqual(sum(waits), 5.0)
        self.assertEqual(session.get.call_count, 2)

    def test_rejects_non_json_error_body_even_when_provider_returns_http_200(self):
        session = Mock()
        session.get.return_value = FakeResponse("rate limited", headers={"Content-Type": "text/html"})
        client, _ = self.client(session)
        with self.assertRaises(GDELTDocError):
            client.search_articles("climate")

    def test_rejects_invalid_article_urls_and_non_article_rows(self):
        session = Mock()
        session.get.return_value = FakeResponse({"articles": [
            {"title": "Unsafe", "url": "javascript:alert(1)"},
            None,
            {"title": "Valid", "url": "https://example.com/valid"},
        ]})
        client, _ = self.client(session)
        rows = client.search_articles("climate")
        self.assertEqual([row["title"] for row in rows], ["Valid"])


if __name__ == "__main__":
    unittest.main()
