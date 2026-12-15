import importlib.util
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "curate_market_relationship.py"
SPEC = importlib.util.spec_from_file_location("curate_market_relationship", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

KR_ID = "123e4567-e89b-12d3-a456-426614174000"
US_ID = "123e4567-e89b-12d3-a456-426614174001"


class MarketRelationshipWriterTests(unittest.TestCase):
    def candidate(self):
        return {
            "explicit_relationship_confirmed": True,
            "reviewer": "curator@example",
            "review_note": "The cited report explicitly documents the KR to US relationship.",
            "from_region": "kr",
            "to_region": "us",
            "relationship_kind": "documented_association",
            "evidence_observation_ids": [KR_ID, US_ID],
            "evidence_url": "https://example.org/report",
        }

    def test_normalizes_and_builds_only_database_columns(self):
        row = MODULE.validate_candidate(self.candidate())
        self.assertEqual(row["from_region"], "KR")
        self.assertEqual(row["to_region"], "US")
        self.assertEqual(row["relationship_status"], "observed_relationship")
        self.assertEqual(row["reviewed_by"], "curator@example")
        self.assertEqual(row["review_note"], "The cited report explicitly documents the KR to US relationship.")
        self.assertEqual(row["evidence_observation_ids"], [KR_ID, US_ID])

    def test_requires_human_explicit_relationship_attestation(self):
        candidate = self.candidate()
        candidate["explicit_relationship_confirmed"] = False
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)

    def test_rejects_same_market_or_unconfigured_market(self):
        candidate = self.candidate()
        candidate["to_region"] = "KR"
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)
        candidate["to_region"] = "ZZ"
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)

    def test_rejects_duplicate_or_non_uuid_observations(self):
        candidate = self.candidate()
        candidate["evidence_observation_ids"] = [KR_ID, KR_ID]
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)
        candidate["evidence_observation_ids"] = [KR_ID.upper(), KR_ID]
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)
        candidate["evidence_observation_ids"] = [KR_ID, "not-a-uuid"]
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)

    def test_rejects_untrusted_url_and_unsupported_kind(self):
        candidate = self.candidate()
        candidate["evidence_url"] = "javascript:alert(1)"
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)
        candidate = self.candidate()
        candidate["evidence_url"] = "http://example.org/report"
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)
        for invalid_url in (
            "https://",
            "https://user:secret@example.org/report",
            "https://example.org:99999/report",
            "https://example.org\\\\private",
            "https://example.org/\x00hidden",
            "https://example.org/\x7fhidden",
            "https://example.org/" + ("x" * 2049),
        ):
            candidate = self.candidate()
            candidate["evidence_url"] = invalid_url
            with self.subTest(evidence_url=invalid_url), self.assertRaises(ValueError):
                MODULE.validate_candidate(candidate)
        candidate = self.candidate()
        candidate["relationship_kind"] = "exact_title_match"
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)

    def test_supabase_base_url_must_be_a_clean_https_origin(self):
        for value in (
            "",
            "http://project.supabase.co",
            "https://user:secret@project.supabase.co",
            "https://project.supabase.co/rest/v1",
            "https://project.supabase.co?apikey=secret",
            "https://project.supabase.co#fragment",
            "https://project.supabase.co:99999",
            "https://attacker.example",
            "https://supabase.co.evil.example",
            "https://project.supabase.com",
            "https://project.other.supabase.co",
            "https://project.supabase.co:8443",
            "https://project.supabase.co/\x00hidden",
            "https://project.supabase.co/" + ("x" * 600),
        ):
            with self.subTest(base_url=value), self.assertRaises(ValueError):
                MODULE.validate_supabase_base_url(value)

        self.assertEqual(
            MODULE.validate_supabase_base_url("https://project.supabase.co/"),
            "https://project.supabase.co",
        )

    def test_dry_run_never_persists_even_when_write_environment_is_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate_path = Path(directory) / "candidate.json"
            candidate_path.write_text(json.dumps(self.candidate()), encoding="utf-8")
            with patch.dict(os.environ, {
                "NEXUS_MARKET_RELATIONSHIP_WRITE_ENABLED": "true",
                "NEXUS_SUPABASE_URL": "https://project.supabase.co",
                "SUPABASE_SERVICE_ROLE_KEY": "test-only",
            }), patch.object(MODULE, "persist") as persist:
                self.assertEqual(MODULE.main([str(candidate_path)]), 0)
                persist.assert_not_called()

    def test_apply_requires_secondary_write_opt_in_before_network_or_database_access(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate_path = Path(directory) / "candidate.json"
            candidate_path.write_text(json.dumps(self.candidate()), encoding="utf-8")
            with patch.dict(os.environ, {
                "NEXUS_SUPABASE_URL": "https://project.supabase.co",
                "SUPABASE_SERVICE_ROLE_KEY": "test-only",
            }, clear=True), patch.object(MODULE, "persist") as persist:
                self.assertEqual(MODULE.main([str(candidate_path), "--apply"]), 2)
                persist.assert_not_called()

    def test_requires_review_note(self):
        candidate = self.candidate()
        candidate["review_note"] = "same topic"
        with self.assertRaises(ValueError):
            MODULE.validate_candidate(candidate)


if __name__ == "__main__":
    unittest.main()
