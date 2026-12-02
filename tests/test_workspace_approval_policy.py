from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase/migrations/20261203030000_nexus_workspace_approval_policy.sql"


def test_workspace_approval_policy_is_tenant_scoped_and_safe():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "workspace_id text PRIMARY KEY REFERENCES public.workspaces" in sql
    assert "ENABLE ROW LEVEL SECURITY" in sql
    assert "private.has_workspace_role(workspace_id, ARRAY['owner','admin'])" in sql
    assert "CHECK (allow_auto_publish = false)" in sql
    assert "CHECK (youtube_privacy_status = 'private')" in sql


def test_delegated_authority_is_expiring_revocable_and_scoped():
    sql = MIGRATION.read_text(encoding="utf-8")
    assert "delegate_user_id uuid NOT NULL REFERENCES auth.users(id)" in sql
    assert "expires_at timestamptz NOT NULL" in sql
    assert "revoked_at timestamptz" in sql
    assert "countries" in sql and "platforms" in sql and "channels" in sql and "categories" in sql
    assert "private.has_workspace_approval_authority" in sql
    assert "d.expires_at > now()" in sql
    assert "d.revoked_at IS NULL" in sql


def test_hosted_api_and_workspace_ui_expose_real_policy_workflow():
    api = (ROOT / "api_server.py").read_text(encoding="utf-8")
    ui = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert '@app.get("/api/hosted/workspaces/{workspace_id}/approval-policy")' in api
    assert '@app.put("/api/hosted/workspaces/{workspace_id}/approval-policy")' in api
    assert '@app.post("/api/hosted/workspaces/{workspace_id}/approval-delegations")' in api
    assert 'allow_auto_publish' in api and "자동 공개 게시 기능은 안전 정책상 현재 활성화할 수 없습니다." in api
    assert "Approval Governance" in ui
    assert "loadApprovalGovernance" in ui
    assert "approvalCanReview" in ui
    assert "approval-delegations" in ui



def test_final_review_writes_immutable_audit_event():
    sql = MIGRATION.read_text(encoding="utf-8")
    api = (ROOT / "api_server.py").read_text(encoding="utf-8")
    ui = (ROOT / "workspace.html").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS public.workspace_approval_events" in sql
    assert "actor_user_id uuid NOT NULL REFERENCES auth.users(id)" in sql
    assert "decision text NOT NULL CHECK (decision IN ('approved','rejected'))" in sql
    assert "INSERT INTO public.workspace_approval_events" in sql
    assert "v_job.workspace_id, p_job_id, auth.uid(), v_status, 'final_review'" in sql
    assert '@app.get("/api/hosted/workspaces/{workspace_id}/approval-events")' in api
    assert "workspace_approval_events" in api
    assert "approval-event-list" in ui
    assert "/approval-events?limit=50" in ui


def test_approval_review_rpc_checks_policy_and_delegation_before_writing():
    sql = MIGRATION.read_text(encoding="utf-8")
    gate = "IF NOT private.has_workspace_role(v_job.workspace_id, ARRAY['owner','admin'])"
    assert gate in sql
    assert "v_mode <> 'delegated'" in sql
    assert "NOT private.has_workspace_approval_authority(v_job.workspace_id, to_jsonb(v_job))" in sql
    assert sql.index(gate) < sql.index("INSERT INTO public.workspace_approval_events")
