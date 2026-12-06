-- NEXUS: avoid per-row re-evaluation of auth.uid() in approval RLS policies.
-- This is a semantics-preserving performance fix; workspace role checks remain unchanged.

DROP POLICY IF EXISTS workspace_approval_delegation_admin_insert
  ON public.workspace_approval_delegations;
CREATE POLICY workspace_approval_delegation_admin_insert
  ON public.workspace_approval_delegations FOR INSERT TO authenticated
  WITH CHECK (
    delegator_user_id = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin'])
    AND private.is_workspace_member(workspace_id, delegate_user_id)
  );

DROP POLICY IF EXISTS workspace_approval_policy_admin_insert
  ON public.workspace_approval_policies;
CREATE POLICY workspace_approval_policy_admin_insert
  ON public.workspace_approval_policies FOR INSERT TO authenticated
  WITH CHECK (
    updated_by = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin'])
  );

DROP POLICY IF EXISTS workspace_approval_policy_admin_update
  ON public.workspace_approval_policies;
CREATE POLICY workspace_approval_policy_admin_update
  ON public.workspace_approval_policies FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  WITH CHECK (
    updated_by = (SELECT auth.uid())
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin'])
  );

DROP POLICY IF EXISTS workspace_trend_approvals_member_insert
  ON public.workspace_trend_approvals;
CREATE POLICY workspace_trend_approvals_member_insert
  ON public.workspace_trend_approvals FOR INSERT TO authenticated
  WITH CHECK (
    requested_by = (SELECT auth.uid())
    AND status = 'pending'
    AND reviewed_by IS NULL
    AND reviewed_at IS NULL
    AND private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])
  );
