-- Workspace auto-approval rules for the TREND SELECTION stage only.
-- Human review stays mandatory for production start and final review/publishing.
-- DRAFT: apply only after explicit production migration approval (not applied by CI).

CREATE TABLE IF NOT EXISTS public.workspace_auto_approval_rules (
  workspace_id text PRIMARY KEY REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  enabled boolean NOT NULL DEFAULT false,
  scope text NOT NULL DEFAULT 'global_top' CHECK (scope IN ('global_top','country_top')),
  top_n smallint NOT NULL DEFAULT 10 CHECK (top_n IN (5,10)),
  countries text[] NOT NULL DEFAULT '{}'::text[],
  min_evidence smallint NOT NULL DEFAULT 3 CHECK (min_evidence BETWEEN 1 AND 4),
  daily_cap smallint NOT NULL DEFAULT 10 CHECK (daily_cap BETWEEN 1 AND 50),
  banned_categories text[] NOT NULL DEFAULT '{}'::text[],
  updated_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.workspace_auto_approval_rules ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_auto_approval_rules FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.workspace_auto_approval_rules TO authenticated;

DROP POLICY IF EXISTS workspace_auto_rule_member_read ON public.workspace_auto_approval_rules;
CREATE POLICY workspace_auto_rule_member_read
  ON public.workspace_auto_approval_rules FOR SELECT TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer']));
DROP POLICY IF EXISTS workspace_auto_rule_admin_insert ON public.workspace_auto_approval_rules;
CREATE POLICY workspace_auto_rule_admin_insert
  ON public.workspace_auto_approval_rules FOR INSERT TO authenticated
  WITH CHECK (updated_by = auth.uid() AND private.has_workspace_role(workspace_id, ARRAY['owner','admin']));
DROP POLICY IF EXISTS workspace_auto_rule_admin_update ON public.workspace_auto_approval_rules;
CREATE POLICY workspace_auto_rule_admin_update
  ON public.workspace_auto_approval_rules FOR UPDATE TO authenticated
  USING (private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  WITH CHECK (updated_by = auth.uid() AND private.has_workspace_role(workspace_id, ARRAY['owner','admin']));

-- Called by the requester right after a trend approval request is created.
-- Rank and evidence are recomputed here from the shared public trend store;
-- nothing the browser sends is trusted. Returns {auto:false, reason} when the
-- request stays pending for a human.
CREATE OR REPLACE FUNCTION public.auto_approve_workspace_trend(p_approval_id uuid)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_approval public.workspace_trend_approvals%ROWTYPE;
  v_rule public.workspace_auto_approval_rules%ROWTYPE;
  v_sig record;
  v_used integer;
  v_evidence integer := 0;
  v_sources integer;
BEGIN
  IF auth.uid() IS NULL THEN
    RAISE EXCEPTION 'authenticated user required' USING ERRCODE = '42501';
  END IF;
  SELECT * INTO v_approval FROM public.workspace_trend_approvals
   WHERE approval_id = p_approval_id FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('auto',false,'reason','not_found'); END IF;
  IF v_approval.requested_by <> auth.uid()
     OR NOT private.has_workspace_role(v_approval.workspace_id, ARRAY['owner','admin','editor']) THEN
    RAISE EXCEPTION 'only the requesting workspace editor can trigger auto approval' USING ERRCODE = '42501';
  END IF;
  IF v_approval.status <> 'pending' THEN
    RETURN jsonb_build_object('auto',false,'reason','not_pending');
  END IF;
  SELECT * INTO v_rule FROM public.workspace_auto_approval_rules WHERE workspace_id = v_approval.workspace_id;
  IF NOT FOUND OR NOT v_rule.enabled THEN RETURN jsonb_build_object('auto',false,'reason','rule_disabled'); END IF;
  -- the rule owner must still hold owner/admin; otherwise the rule is inert
  IF v_rule.updated_by IS NULL OR NOT EXISTS (
    SELECT 1 FROM public.workspace_members m
     WHERE m.workspace_id = v_approval.workspace_id AND m.user_id = v_rule.updated_by AND m.role IN ('owner','admin')
  ) THEN
    RETURN jsonb_build_object('auto',false,'reason','rule_owner_inactive');
  END IF;
  IF lower(btrim(v_approval.category)) = ANY (SELECT lower(btrim(x)) FROM unnest(v_rule.banned_categories) x) THEN
    RETURN jsonb_build_object('auto',false,'reason','banned_category');
  END IF;
  IF v_rule.scope = 'country_top' AND cardinality(v_rule.countries) > 0
     AND upper(v_approval.region) <> ALL (SELECT upper(x) FROM unnest(v_rule.countries) x) THEN
    RETURN jsonb_build_object('auto',false,'reason','country_out_of_scope');
  END IF;
  SELECT count(*) INTO v_used FROM public.workspace_approval_events e
   WHERE e.workspace_id = v_approval.workspace_id AND e.stage = 'trend_selection'
     AND e.details->>'auto_rule' = 'true' AND e.created_at >= now() - interval '24 hours';
  IF v_used >= v_rule.daily_cap THEN RETURN jsonb_build_object('auto',false,'reason','daily_cap_reached'); END IF;

  SELECT s.* INTO v_sig FROM public.public_trend_signals s
   WHERE s.period_type = 'daily'
     AND lower(btrim(s.topic)) = lower(btrim(v_approval.topic))
     AND (upper(v_approval.region) = 'GLOBAL' OR upper(s.region) = upper(v_approval.region))
     AND s.created_at >= now() - interval '48 hours'
   ORDER BY s.rank_no ASC LIMIT 1;
  IF NOT FOUND THEN RETURN jsonb_build_object('auto',false,'reason','not_in_collected_store'); END IF;
  IF v_sig.rank_no > v_rule.top_n THEN RETURN jsonb_build_object('auto',false,'reason','rank_below_top_n'); END IF;

  SELECT count(DISTINCT lower(btrim(s2.source_name))) INTO v_sources FROM public.public_trend_signals s2
   WHERE s2.period_type = 'daily' AND lower(btrim(s2.topic)) = lower(btrim(v_approval.topic))
     AND s2.created_at >= now() - interval '48 hours';
  IF v_sig.source_url IS NOT NULL THEN v_evidence := v_evidence + 1; END IF;
  IF v_sig.views IS NOT NULL OR v_sig.source_score IS NOT NULL THEN v_evidence := v_evidence + 1; END IF;
  IF v_sources >= 2 THEN v_evidence := v_evidence + 1; END IF;
  IF (COALESCE(v_sig.outlier_eligible,false) AND COALESCE(v_sig.outlier_ratio,0) >= 3) OR COALESCE(v_sig.growth_pct,0) >= 20 THEN
    v_evidence := v_evidence + 1;
  END IF;
  IF v_evidence < v_rule.min_evidence THEN
    RETURN jsonb_build_object('auto',false,'reason','evidence_below_minimum','evidence',v_evidence);
  END IF;

  UPDATE public.workspace_trend_approvals
     SET status = 'approved', reviewed_by = v_rule.updated_by, reviewed_at = now(), updated_at = now()
   WHERE approval_id = p_approval_id RETURNING * INTO v_approval;
  INSERT INTO public.workspace_approval_events (workspace_id, trend_approval_id, actor_user_id, decision, stage, details)
  VALUES (v_approval.workspace_id, p_approval_id, v_rule.updated_by, 'approved', 'trend_selection',
    jsonb_build_object('auto_rule', true, 'trend_key', v_approval.trend_key, 'topic', v_approval.topic,
      'region', v_approval.region, 'rank_no', v_sig.rank_no, 'evidence', v_evidence, 'requested_by', v_approval.requested_by,
      'rule', jsonb_build_object('scope', v_rule.scope, 'top_n', v_rule.top_n, 'min_evidence', v_rule.min_evidence, 'daily_cap', v_rule.daily_cap)));
  RETURN jsonb_build_object('auto',true,'approval',to_jsonb(v_approval));
END;
$function$;
REVOKE ALL ON FUNCTION public.auto_approve_workspace_trend(uuid) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.auto_approve_workspace_trend(uuid) TO authenticated;
