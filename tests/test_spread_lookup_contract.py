from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
MODULE = (ROOT / "topic_spread_lookup.py").read_text(encoding="utf-8")


def test_api_route_checks_membership_and_has_no_db_write():
    block = API.split('"/api/hosted/workspaces/{workspace_id}/topic-spread-lookup"')[1][:1500]
    assert "_require_workspace_member(" in block
    assert "lookup_topic_spread" in block
    assert ".insert(" not in block and ".upsert(" not in block and ".update(" not in block


def test_module_uses_only_the_official_api_with_a_cost_guard():
    assert "googleapis.com/youtube/v3/search" in MODULE
    assert "DEFAULT_DAILY_UNITS" in MODULE and "DEFAULT_COOLDOWN_MIN" in MODULE
    lowered = MODULE.lower()
    for banned in ("beautifulsoup", "selenium", "playwright", "scrape", "yt-dlp", "youtube-dl"):
        assert banned not in lowered
