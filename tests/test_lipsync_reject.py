"""Lip-sync order rejection (반려): contract tests for the migration, the API route and the UI."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL = (ROOT / "supabase/migrations/20261229160000_nexus_lipsync_reject.sql").read_text(encoding="utf-8")
API = (ROOT / "api_server.py").read_text(encoding="utf-8")
REST = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")
JS = (ROOT / "frontend/nexus-lipsync-orders.js").read_text(encoding="utf-8")


def test_migration_is_additive_and_human_only():
    assert "CREATE OR REPLACE FUNCTION public.lipsync_order_reject" in SQL
    assert "status = 'rejected'" in SQL and "status = 'review' AND order_state = 'done'" in SQL
    assert "auth.uid() IS NULL" in SQL
    assert "FROM PUBLIC, anon" in SQL and "TO authenticated" in SQL
    assert "TO service_role" not in SQL
    for forbidden in ("DROP ", "ALTER TABLE", "DELETE FROM", "CREATE TABLE", "CREATE POLICY"):
        assert forbidden not in SQL, forbidden


def test_reason_is_required_and_bounded():
    assert "char_length(v_reason) > 500" in SQL
    assert "reason: str = Field(min_length=1, max_length=500)" in API


def test_api_route_is_editor_only_and_rpc_allowlisted():
    assert "/lipsync-orders/{request_id}/reject" in API
    block = API[API.index("def hosted_lipsync_order_reject"):]
    block = block[:block.index("@app.get(")]
    assert 'role not in {"owner", "admin", "editor"}' in block
    assert "lipsync_order_reject" in REST
    # the home-PC (X-Api-Key) routes must not be able to reject
    assert "lipsync_order_reject" not in API[API.index('@app.get("/api/lipsync/orders")'):]


def test_rejected_order_never_reaches_the_publishing_assistant():
    mig = (ROOT / "supabase/migrations/20261229120000_nexus_lipsync_orders.sql").read_text(encoding="utf-8")
    fn = mig[mig.index("lipsync_approved_by_api_key(p_key"):]
    fn = fn[:fn.index("$function$;", fn.index("$function$"))]
    assert "status = 'approved'" in fn


def test_ui_has_reject_with_required_reason_and_redo():
    assert "data-lo-reject-open" in JS and "data-lo-reject-submit" in JS and "data-lo-redo" in JS
    assert '/reject"' in JS
    assert "반려 사유" in JS and "보완 필요" in JS and "수정해서 다시 주문" in JS
    assert 'item.status === "rejected" && os === "done"' in JS
    # the reject button only exists for review-state rows
    assert re.search(r's === "review" && canApprove\(\) \? \'<button class="btn" type="button" data-lo-reject-open', JS)
