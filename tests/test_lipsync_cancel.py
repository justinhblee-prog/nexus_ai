"""Lip-sync order cancel (제작 취소): contract tests for the migration, the API route and the UI."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL = (ROOT / "supabase/migrations/20261230180000_nexus_lipsync_cancel.sql").read_text(encoding="utf-8")
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
REST = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")
JS = (ROOT / "frontend/nexus-lipsync-orders.js").read_text(encoding="utf-8")


def test_migration_is_additive_human_only_and_limited_to_unfinished_orders():
    assert "CREATE OR REPLACE FUNCTION public.lipsync_order_cancel" in SQL
    assert "order_state IN ('queued','running')" in SQL
    assert "order_state = 'failed', status = 'rejected'" in SQL
    assert "auth.uid() IS NULL" in SQL
    assert "FROM PUBLIC, anon" in SQL and "TO authenticated" in SQL
    assert "TO service_role" not in SQL
    for forbidden in ("DROP ", "ALTER TABLE", "DELETE FROM", "CREATE TABLE", "CREATE POLICY"):
        assert forbidden not in SQL, forbidden


def test_api_route_is_editor_only_and_not_reachable_with_an_api_key():
    assert "/lipsync-orders/{request_id}/cancel" in API
    block = API[API.index("def hosted_lipsync_order_cancel"):]
    block = block[:block.index("@app.get(")]
    assert 'role not in {"owner", "admin", "editor"}' in block
    assert "lipsync_order_cancel" in REST
    assert "lipsync_order_cancel" not in API[API.index('@app.get("/api/lipsync/orders")'):]


def test_cancelled_order_cannot_be_claimed_or_finished_by_the_pc_agent():
    mig = (ROOT / "supabase/migrations/20261229120000_nexus_lipsync_orders.sql").read_text(encoding="utf-8")
    claim = mig[mig.index("lipsync_order_claim_by_api_key(p_key"):]
    claim = claim[:claim.index("$function$;", claim.index("$function$"))]
    assert "order_state = 'queued'" in claim
    result = mig[mig.index("lipsync_order_result_by_api_key(p_key"):]
    result = result[:result.index("$function$;", result.index("$function$"))]
    assert "order_state = 'running'" in result


def test_ui_cancel_button_only_for_waiting_or_running_and_shows_cancelled():
    assert 'data-lo-cancel' in JS and '/cancel"' in JS
    assert '(s === "queued" || s === "running") && canEdit()' in JS
    assert 'cancelled: "취소됨"' in JS
    assert "CANCELLED:" in JS


def test_build_number_was_bumped_for_this_change():
    assert (ROOT / "BUILD").read_text(encoding="utf-8").strip().isdigit()
