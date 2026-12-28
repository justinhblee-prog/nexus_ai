from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPLAY = (ROOT / "frontend" / "nexus-spread-replay.js").read_text(encoding="utf-8")
WORKSPACE = (ROOT / "workspace.html").read_text(encoding="utf-8")
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
MODULE = (ROOT / "topic_spread_lookup.py").read_text(encoding="utf-8")


def test_button_dispatches_event_and_panel_never_calls_the_network_itself():
    assert "data-nxs-lookup" in REPLAY
    assert 'new CustomEvent("nexus:spread-lookup"' in REPLAY
    assert 'addEventListener("nexus:spread-lookup-result"' in REPLAY
    assert "fetch(" not in REPLAY  # the page's own api() does the request


def test_cooldown_and_daily_limit_messages_are_shown_to_the_user():
    assert "이미 " in REPLAY and "뒤에 다시 조회할 수 있어요" in REPLAY
    assert "오늘 조회 한도에 도달했습니다" in REPLAY
    assert "관측 순서일 뿐 인과가 아닙니다" in REPLAY


def test_lookup_values_are_not_mixed_with_collection_time():
    # countries the lookup did not return become unknown instead of keeping a batch time
    assert "Number.isFinite(known[m.code]) ? known[m.code] : null" in REPLAY


def test_workspace_bridges_the_event_to_the_guarded_api_with_post():
    assert "document.addEventListener('nexus:spread-lookup'" in WORKSPACE
    assert "/topic-spread-lookup'" in WORKSPACE
    assert "method:'POST'" in WORKSPACE.split("nexus:spread-lookup'")[1][:900]
    assert "nexus:spread-lookup-result" in WORKSPACE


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
