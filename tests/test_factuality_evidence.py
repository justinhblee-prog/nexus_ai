import unittest

from factuality_evidence import build_claim_evidence_ledger, validate_source_record


SOURCE = {
    "source_id": "official-1",
    "title": "공식 기술 문서",
    "source_name": "Official docs",
    "published_at": "Tue, 01 Dec 2026 09:00:00 GMT",
    "url": "https://example.com/technical-guide",
    "retrieved_at": "2026-12-01T10:00:00+09:00",
    "excerpt": "이 문서는 검토 대상 주장을 확인하기 위한 충분한 길이의 원문 발췌입니다.",
}


class FactualityEvidenceTests(unittest.TestCase):
    def test_claims_without_sources_remain_unverified(self):
        result = build_claim_evidence_ledger(["첫 번째 설명입니다.", "두 번째 설명입니다."])
        self.assertEqual(result["claim_count"], 2)
        self.assertEqual(result["unverified_claim_count"], 2)
        self.assertFalse(result["factuality_verified"])
        self.assertTrue(result["human_review_required"])
        self.assertEqual(result["claims"][0]["evidence_sources"], [])

    def test_explicit_source_link_and_human_decision_are_required(self):
        result = build_claim_evidence_ledger(
            ["기술 문서의 설명입니다."],
            sources=[SOURCE],
            source_ids_by_claim={"1": ["official-1"]},
            reviewer_decisions={
                "1": {
                    "decision": "verified",
                    "reviewer": "editor",
                    "reviewed_at": "2026-12-01T10:30:00+09:00",
                    "note": "원문 문맥과 대조함",
                }
            },
        )
        self.assertTrue(result["factuality_verified"])
        self.assertEqual(result["verified_claim_count"], 1)
        self.assertEqual(result["claims"][0]["evidence_sources"][0]["source_id"], "official-1")
        self.assertEqual(result["claims"][0]["evidence_sources"][0]["source_name"], "Official docs")
        self.assertEqual(result["claims"][0]["evidence_sources"][0]["published_at"], "Tue, 01 Dec 2026 09:00:00 GMT")
        self.assertEqual(result["claims"][0]["status"], "verified")
        self.assertIsNone(result["claims"][0]["reviewer_session_id"])

    def test_signed_reviewer_session_fingerprint_is_preserved_and_validated(self):
        fingerprint = "a" * 64
        result = build_claim_evidence_ledger(
            ["검수된 주장입니다."],
            sources=[SOURCE],
            source_ids_by_claim={"1": ["official-1"]},
            reviewer_decisions={
                "1": {
                    "decision": "verified",
                    "reviewer": "editor",
                    "reviewer_session_id": fingerprint,
                    "reviewer_auth_method": "signed_session_cookie",
                    "reviewed_at": "2026-12-01T10:30:00Z",
                }
            },
        )
        claim = result["claims"][0]
        self.assertEqual(claim["reviewer_session_id"], fingerprint)
        self.assertEqual(claim["reviewer_auth_method"], "signed_session_cookie")

    def test_rejects_malformed_reviewer_session_fingerprint(self):
        with self.assertRaisesRegex(ValueError, "reviewer_session_id_invalid"):
            build_claim_evidence_ledger(
                ["검수된 주장입니다."],
                sources=[SOURCE],
                source_ids_by_claim={"1": ["official-1"]},
                reviewer_decisions={
                    "1": {
                        "decision": "verified",
                        "reviewer": "editor",
                        "reviewer_session_id": "not-a-hash",
                        "reviewer_auth_method": "signed_session_cookie",
                        "reviewed_at": "2026-12-01T10:30:00Z",
                    }
                },
            )

    def test_verified_decision_without_evidence_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "verified_requires_source_evidence"):
            build_claim_evidence_ledger(
                ["근거가 없는 주장입니다."],
                reviewer_decisions={
                    "1": {
                        "decision": "verified",
                        "reviewer": "editor",
                        "reviewed_at": "2026-12-01T10:30:00+09:00",
                    }
                },
            )

    def test_rejects_non_https_or_credentialed_source_urls(self):
        for url in ("http://example.com/a", "https://user:pass@example.com/a"):
            source = dict(SOURCE, url=url)
            with self.subTest(url=url):
                with self.assertRaisesRegex(ValueError, "source_url_must_be_https"):
                    validate_source_record(source)

    def test_rejects_unknown_source_ids_and_naive_timestamps(self):
        with self.assertRaisesRegex(ValueError, "unknown_source_ids"):
            build_claim_evidence_ledger(["문장입니다."], sources=[SOURCE], source_ids_by_claim={"1": ["missing"]})
        with self.assertRaisesRegex(ValueError, "must_include_timezone"):
            validate_source_record(dict(SOURCE, retrieved_at="2026-12-01T10:00:00"))

    def test_unsupported_and_needs_review_are_not_verified(self):
        result = build_claim_evidence_ledger(
            ["첫 주장입니다.", "둘째 주장입니다."],
            reviewer_decisions={
                "1": {"decision": "unsupported", "reviewer": "editor", "reviewed_at": "2026-12-01T10:30:00Z"},
                "2": {"decision": "needs_review", "reviewer": "editor", "reviewed_at": "2026-12-01T10:31:00Z"},
            },
        )
        self.assertFalse(result["factuality_verified"])
        self.assertEqual(result["unsupported_claim_count"], 1)
        self.assertEqual(result["needs_review_claim_count"], 1)


if __name__ == "__main__":
    unittest.main()
