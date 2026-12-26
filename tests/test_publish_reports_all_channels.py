"""All-channel publish record contract tests (no live DB, no secrets)."""
import importlib.util
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
MIGRATION = (ROOT / "supabase/migrations/20261226120000_nexus_publish_reports_all_channels.sql").read_text(encoding="utf-8")
UI = (ROOT / "frontend/publish-status.js").read_text(encoding="utf-8")


def test_all_six_channels_in_api_and_ui():
    for channel in ("tistory", "naver_blog", "youtube", "tiktok", "instagram", "threads"):
        assert f'"{channel}"' in API
        assert channel in UI


def test_record_fields_exist():
    for field in ("platform", "url", "category", "coupang_links", "published_at", "error"):
        assert field in API
    for column in ("category", "coupang_links", "published_at"):
        assert column in MIGRATION


def test_today_summary_kst():
    assert "today_published" in API and "timedelta(hours=9)" in API
    assert "today_published" in UI and "Asia/Seoul" in UI


def test_placeholder_guard_blocks_both_forms():
    spec = importlib.util.spec_from_file_location(
        "poster", ROOT / "scripts/naver_blog_auto_poster.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["poster"] = module
    spec.loader.exec_module(module)
    assert module.find_unresolved_placeholders("{{LINK_1}} {{COUPANG_LINK_2}}") == [
        "{{COUPANG_LINK_2}}", "{{LINK_1}}"]
    assert module.find_unresolved_placeholders("https://link.coupang.com/a/abc") == []


def test_backfill_seed_has_tistory_three():
    text = (ROOT / "scripts/backfill_publish_reports.py").read_text(encoding="utf-8")
    for slug in ("winter-car-battery-black-ice-checklist-2026",
                 "year-end-2026-car-tax-card-points-checklist",
                 "car-deicer-spray-vs-jump-starter-2026"):
        assert slug in text
    assert "jMBk5azANo" in text and "jMBom7D9hs" in text


def test_launcher_hardening():
    ps1 = (ROOT / "scripts/start_naver_poster.ps1").read_text(encoding="utf-8")
    bat = (ROOT / "scripts/start_naver_poster.bat").read_text(encoding="utf-8")
    assert "Singleton" in ps1 and "45" in ps1 and "9222" in ps1
    assert "-ExecutionPolicy Bypass" in bat
    assert not re.search(r"nxk_[A-Za-z0-9_-]{40,}", ps1 + bat)
