"""Run focused, local-only acceptance suites for NEXUS work tracks."""

from __future__ import annotations

import argparse
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
TESTS = ROOT / "tests"

TRACK_TEST_PATTERNS = {
    "frontend": (
        "test_*global*intelligence*.py",
        "test_*world*map*.py",
        "test_*locale*.py",
        "test_nexus_ui_contract.py",
        "test_workspace_preferences_ui.py",
        "test_signup_page.py",
        "test_studio_timeline_ui_contract.py",
    ),
    "localization": (
        "test_workspace_preferences_ui.py",
        "test_studio_timeline_ui_contract.py",
        "test_local_ollama.py",
    ),
    "backend": (
        "test_*trend*.py",
        "test_*topic*.py",
        "test_*source*.py",
        "test_*approval*.py",
        "test_supabase_rest.py",
    ),
    "trends": ("test_*trend*.py", "test_*source*.py", "test_*topic*.py"),
    "analytics": ("test_youtube_analytics.py", "test_*analytics*.py", "test_youtube_oauth.py"),
    "oauth": ("test_*oauth*.py", "test_signup_page.py"),
    "publishing": (
        "test_*youtube*.py",
        "test_*publish*.py",
        "test_platform_delivery_state.py",
        "test_tiktok_inbox_consent.py",
        "test_tiktok_inbox_delivery.py",
        "test_tiktok_inbox_upload.py",
        "test_tiktok_hosted_credentials.py",
        "test_youtube_oauth.py",
    ),
    "tts": ("test_*tts*.py",),
    "studio": (
        "test_studio_project.py",
        "test_studio_timeline_renderer.py",
        "test_studio_asr_server_contract.py",
        "test_studio_timeline_ui_contract.py",
        "test_local_ollama.py",
    ),
    "automation": ("test_*autopilot*.py", "test_*queue*.py"),
    "throughput": (
        "test_*throughput*.py",
        "test_*adaptation*.py",
        "test_*queue*.py",
        "test_tiktok_inbox_delivery.py",
        "test_engine_benchmark.py",
    ),
    "quality-preflight": (
        "test_*security*.py",
        "test_*secret*.py",
        "test_nexus_backup.py",
        "test_token_vault.py",
        "test_supabase_rest.py",
    ),
    "quality": ("test_*.py",),
    "l2": ("test_*.py",),
    "l3": (
        "test_nexus_ui_contract.py",
        "test_platform_delivery_state.py",
        "test_upload_uncertain_quarantine_migration.py",
        "test_studio_timeline_renderer.py",
        "test_trend_radar.py",
        "test_topic_queue.py",
    ),
    "l0": ("test_*.py",),
}


def _iter_cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_cases(item)
        else:
            yield item


def build_track_suite(track: str) -> unittest.TestSuite:
    if track not in TRACK_TEST_PATTERNS:
        raise ValueError(f"unknown NEXUS track: {track}")
    loader = unittest.defaultTestLoader
    cases = []
    seen = set()
    for pattern in TRACK_TEST_PATTERNS[track]:
        if not any(TESTS.glob(pattern)):
            continue
        discovered = loader.discover(str(TESTS), pattern=pattern)
        for case in _iter_cases(discovered):
            case_id = case.id()
            if case_id not in seen:
                seen.add(case_id)
                cases.append(case)
    if not cases:
        raise RuntimeError(f"no acceptance tests discovered for track: {track}")
    return unittest.TestSuite(cases)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--track", choices=sorted(TRACK_TEST_PATTERNS), required=True)
    args = parser.parse_args(argv)
    suite = build_track_suite(args.track)
    print(f"[NEXUS track acceptance] {args.track}: {suite.countTestCases()} tests")
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
