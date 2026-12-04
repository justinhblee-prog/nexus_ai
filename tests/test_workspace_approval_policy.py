from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase/migrations/20261203030000_nexus_workspace_approval_policy.sql"
PRODUCTION_MIGRATION = ROOT / "supabase/migrations/20261203050000_nexus_production_start_approval.sql"


class WorkspaceApprovalPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.ui = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_policy_is_tenant_scoped_and_safe(self):
        self.assertIn("workspace_id text PRIMARY KEY REFERENCES public.workspaces", self.sql)
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.sql)
        self.assertIn("private.has_workspace_role(workspace_id, ARRAY['owner','admin'])", self.sql)
        self.assertIn("CHECK (allow_auto_publish = false)", self.sql)
        self.assertIn("CHECK (youtube_privacy_status = 'private')", self.sql)
        self.assertIn("prevent_self_approval boolean NOT NULL DEFAULT true", self.sql)
        self.assertIn("prevent_self_approval: bool = True", self.api)
        self.assertIn("approval-prevent-self", self.ui)

    def test_delegation_is_expiring_revocable_and_scoped(self):
        self.assertIn("delegate_user_id uuid NOT NULL,", self.sql)
        self.assertIn("expires_at timestamptz NOT NULL", self.sql)
        self.assertIn("revoked_at timestamptz", self.sql)
        for dimension in ("countries", "platforms", "channels", "categories"):
            self.assertIn(dimension, self.sql)
        self.assertIn("private.has_workspace_approval_authority", self.sql)
        self.assertIn("d.expires_at > now()", self.sql)
        self.assertIn("d.revoked_at IS NULL", self.sql)
        self.assertIn("delegator_membership.user_id = d.delegator_user_id", self.sql)
        self.assertIn("delegator_membership.role IN ('owner','admin')", self.sql)
        self.assertIn('"select": "scope,expires_at,delegator_user_id"', self.api)
        self.assertIn('"role": "in.(owner,admin)"', self.api)
        self.assertIn("CREATE OR REPLACE FUNCTION public.revoke_workspace_approval_delegation", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION public.revoke_workspace_approval_delegation(uuid)", self.sql)
        self.assertIn("GRANT SELECT, INSERT ON public.workspace_approval_delegations TO authenticated", self.sql)
        self.assertIn(
            "REVOKE ALL ON FUNCTION private.has_workspace_approval_authority(text,jsonb) FROM PUBLIC, anon, authenticated",
            self.sql,
        )

    def test_api_and_ui_expose_policy_workflow(self):
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/approval-policy")', self.api)
        self.assertIn('@app.put("/api/hosted/workspaces/{workspace_id}/approval-policy")', self.api)
        self.assertIn('@app.post("/api/hosted/workspaces/{workspace_id}/approval-delegations")', self.api)
        self.assertIn("자동 공개 게시 기능은 안전 정책상 현재 활성화할 수 없습니다.", self.api)
        self.assertIn("Approval Governance", self.ui)
        self.assertIn("loadApprovalGovernance", self.ui)
        self.assertIn("approvalCanReview", self.ui)
        self.assertIn("approval-delegations", self.ui)

    def test_final_review_writes_immutable_audit_event(self):
        self.assertIn("CREATE TABLE IF NOT EXISTS public.workspace_approval_events", self.sql)
        self.assertIn("actor_user_id uuid NOT NULL,", self.sql)
        self.assertIn("decision text NOT NULL CHECK (decision IN ('approved','rejected'))", self.sql)
        self.assertIn("INSERT INTO public.workspace_approval_events", self.sql)
        self.assertIn("v_job.created_by = auth.uid()", self.sql)
        self.assertIn("v_approval.requested_by = auth.uid()", self.sql)
        self.assertIn("v_job.workspace_id, p_job_id, auth.uid(), v_status, 'final_review'", self.sql)
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/approval-events")', self.api)
        self.assertIn("workspace_approval_events", self.api)
        self.assertIn("approval-event-list", self.ui)
        self.assertIn("/approval-events?limit=50", self.ui)

    def test_review_rpc_checks_policy_before_writing_event(self):
        gate = "IF NOT private.has_workspace_role(v_job.workspace_id, ARRAY['owner','admin'])"
        self.assertIn(gate, self.sql)
        self.assertIn("v_mode <> 'delegated'", self.sql)
        self.assertIn("NOT private.has_workspace_approval_authority(v_job.workspace_id, to_jsonb(v_job))", self.sql)
        final_review = self.sql.index("CREATE OR REPLACE FUNCTION public.review_hosted_shorts_job")
        self.assertLess(
            self.sql.index(gate, final_review),
            self.sql.index("INSERT INTO public.workspace_approval_events", final_review),
        )

    def test_trend_selection_requires_a_first_stage_approval(self):
        self.assertIn("CREATE TABLE IF NOT EXISTS public.workspace_trend_approvals", self.sql)
        self.assertIn("CREATE OR REPLACE FUNCTION public.review_workspace_trend_approval", self.sql)
        self.assertIn("status = 'pending'", self.sql)
        self.assertIn('"status": "eq.approved"', self.api)
        self.assertIn('@app.post("/api/hosted/workspaces/{workspace_id}/trend-approvals")', self.api)
        self.assertIn(
            '@app.post("/api/hosted/workspaces/{workspace_id}/trend-approvals/{approval_id}/review")', self.api
        )
        self.assertIn("trend_approval_id", self.api)
        self.assertIn('category: str = Field(default="", max_length=128)', self.api)
        self.assertIn("data-request-trend-category", self.ui)
        self.assertIn("data-request-trend", self.ui)
        self.assertIn("trend-approval-queue", self.ui)
        self.assertIn("trend_approval_id:b.dataset.trendApprovalId", self.ui)

    def test_direct_trend_approval_insert_is_forced_pending(self):
        self.assertIn("AND status = 'pending'", self.sql)
        self.assertIn("AND reviewed_by IS NULL", self.sql)
        self.assertIn("AND reviewed_at IS NULL", self.sql)
        self.assertIn("REVOKE ALL ON public.workspace_trend_approvals FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("private.is_workspace_member(workspace_id, delegate_user_id)", self.sql)

    def test_delegated_scopes_use_persisted_channel_country_category_and_platform_data(self):
        self.assertIn("shorts_job_studio_settings AS s", self.sql)
        self.assertIn("shorts_job_platform_variants AS v", self.sql)
        self.assertIn("settings->'trend_context'->>'region'", self.sql)
        self.assertIn("settings->'trend_context'->>'category'", self.sql)
        self.assertIn("private.is_workspace_member(workspace_id, delegate_user_id)", self.sql)
        authority_start = self.sql.index("CREATE OR REPLACE FUNCTION private.has_workspace_approval_authority")
        trend_review_start = self.sql.index("CREATE OR REPLACE FUNCTION public.review_workspace_trend_approval")
        authority_end = self.sql.index("$function$;", authority_start)
        scoped_trend_gates = [
            index
            for index in range(authority_start, authority_end)
            if self.sql.startswith("IF COALESCE(p_job->>'approval_stage','') <> 'trend_selection' THEN", index)
        ]
        self.assertGreaterEqual(len(scoped_trend_gates), 2)
        self.assertLess(authority_start, scoped_trend_gates[0])
        self.assertLess(scoped_trend_gates[-1], authority_end)
        self.assertLess(authority_end, trend_review_start)
        self.assertIn("country/category only", self.sql)

    def test_saved_topic_queue_preserves_trend_category(self):
        topic_migration = (ROOT / "supabase/migrations/20261203040000_nexus_topic_queue_category.sql").read_text(
            encoding="utf-8"
        )
        self.assertIn("ADD COLUMN IF NOT EXISTS category text NOT NULL DEFAULT ''", topic_migration)
        self.assertIn('category: str = Field(default="", max_length=128)', self.api)
        self.assertIn("topic_id,topic,source,region,category,source_name,source_url,created_at", self.api)

    def test_approved_trend_is_required_before_creator_can_start_production(self):
        self.assertIn(
            'if member_role not in ("owner", "admin") and production_mode == "required" and not trend_context_for_scope:',
            self.api,
        )
        self.assertIn('approval_id = str(trend_context_for_scope.get("trend_approval_id") or "")', self.api)
        self.assertIn('"status": "eq.approved"', self.api)
        self.assertIn("승인된 트렌드와 제작 주제가 일치하지 않습니다.", self.api)
        self.assertIn("수동 주제는 관리자 승인 또는 전결 권한이 필요합니다.", self.api)

    def test_trend_review_controls_follow_each_delegation_scope(self):
        self.assertIn('item["can_review"] = can_review', self.api)
        self.assertIn("trend_approval_mode", self.api)
        self.assertIn('countries = scope.get("countries", [])', self.api)
        self.assertIn('categories = scope.get("categories", [])', self.api)
        self.assertIn("t.can_review===true", self.ui)
        self.assertIn("검토 대기 · 범위 외", self.ui)

    def test_production_start_has_an_independent_worker_blocking_approval_gate(self):
        sql = PRODUCTION_MIGRATION.read_text(encoding="utf-8")
        self.assertIn("production_approval_pending", sql)
        self.assertIn("CREATE TABLE IF NOT EXISTS public.workspace_production_approvals", sql)
        self.assertIn("UNIQUE (workspace_id, job_id)", sql)
        self.assertIn("CREATE OR REPLACE FUNCTION public.review_workspace_production_approval", sql)
        self.assertIn("v_approval.requested_by = auth.uid()", sql)
        self.assertIn("v_mode <> 'delegated'", sql)
        self.assertIn("'production_start'", sql)
        self.assertIn("THEN 'queued' ELSE 'cancelled' END", sql)
        self.assertIn("SET stage = 'production_approval_pending'", sql)
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION public.review_workspace_production_approval(uuid,text) TO authenticated", sql
        )
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/production-approvals")', self.api)
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/production-approvals")', self.api)
        self.assertIn(
            '@app.post("/api/hosted/workspaces/{workspace_id}/production-approvals/{approval_id}/review")', self.api
        )
        self.assertIn("review_workspace_production_approval", self.api)
        self.assertIn("production-approval-queue", self.ui)
        self.assertIn("can_review_production_delegated", self.api)

    def test_idempotent_retry_cannot_bypass_production_start_approval(self):
        sql = PRODUCTION_MIGRATION.read_text(encoding="utf-8")
        create_gate = sql[
            sql.index("IF v_role NOT IN ('owner','admin') THEN") : sql.index(
                "$function$;", sql.index("IF v_role NOT IN ('owner','admin') THEN")
            )
        ]
        self.assertIn("v_approval_found := FOUND", create_gate)
        self.assertLess(create_gate.index("FOR UPDATE;"), create_gate.index("SELECT status INTO v_approval_status"))
        self.assertIn("IF NOT v_approval_found AND v_job_stage = 'queued' THEN", create_gate)
        self.assertIn("SET stage = 'production_approval_pending'", create_gate)
        self.assertIn("INSERT INTO public.workspace_production_approvals", create_gate)
        self.assertIn("ELSIF NOT v_approval_found AND v_job_stage = 'production_approval_pending' THEN", create_gate)
        self.assertIn("production approval record is missing", create_gate)
        self.assertNotIn("IF NOT FOUND AND NOT v_replay", create_gate)

    def test_production_approval_create_and_review_use_consistent_job_first_lock_order(self):
        sql = PRODUCTION_MIGRATION.read_text(encoding="utf-8")
        create_gate = sql[
            sql.index("IF v_role NOT IN ('owner','admin') THEN") : sql.index(
                "$function$;", sql.index("IF v_role NOT IN ('owner','admin') THEN")
            )
        ]
        review = sql[sql.index("CREATE OR REPLACE FUNCTION public.review_workspace_production_approval") :]
        self.assertLess(create_gate.index("FOR UPDATE;"), create_gate.index("SELECT status INTO v_approval_status"))
        self.assertLess(review.index("SELECT * INTO v_job"), review.index("SELECT * INTO v_approval"))
        self.assertIn("AND workspace_id = v_workspace_id AND job_id = v_job_id FOR UPDATE", review)

    def test_production_approval_releases_worker_only_after_approval(self):
        sql = PRODUCTION_MIGRATION.read_text(encoding="utf-8")
        review = sql[sql.index("CREATE OR REPLACE FUNCTION public.review_workspace_production_approval") :]
        self.assertLess(
            review.index("IF v_approval.status <> 'pending'"),
            review.index("UPDATE public.workspace_production_approvals"),
        )
        self.assertIn("stage=CASE WHEN p_decision='approve' THEN 'queued' ELSE 'cancelled' END", review)
        worker = (ROOT / "supabase/migrations/20261127093911_nexus_hosted_render_worker.sql").read_text(
            encoding="utf-8"
        )
        self.assertIn("WHERE j.stage IN ('queued', 'drafting', 'rendering', 'quality_review')", worker)
        self.assertNotIn("'production_approval_pending'", worker)


if __name__ == "__main__":
    unittest.main()
