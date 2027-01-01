-- NEXUS: the AI may order home-PC videos by itself, within limits the owner sets. OFF until the owner turns it on.
--
-- The collector (service role) asks which workspaces want videos today and places orders; this file decides how many.
-- An order only asks for a video to be MADE. Final approval stays with a signed-in owner/admin
-- (production_requests_lipsync_approval_guard) and nothing here approves or publishes.
--
-- ADDITIVE: one table, two service-only functions. No existing object changes.
-- NOT applied to the live project without a separately approved migration window.

CREATE TABLE IF NOT EXISTS public.workspace_auto_make (
  workspace_id text PRIMARY KEY REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  enabled boolean NOT NULL DEFAULT false,
  per_day integer NOT NULL DEFAULT 3 CHECK (per_day BETWEEN 1 AND 10),
  announcer text NOT NULL DEFAULT 'cg10_front' CHECK (announcer ~ '^[A-Za-z0-9_-]{1,80}$'),
  voice text NOT NULL DEFAULT '' CHECK (voice ~ '^[A-Za-z0-9_-]{0,40}$'),
  updated_by uuid DEFAULT auth.uid() REFERENCES auth.users(id) ON DELETE SET NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.workspace_auto_make ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_auto_make FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.workspace_auto_make TO authenticated;
CREATE POLICY workspace_auto_make_member_read ON public.workspace_auto_make FOR SELECT TO authenticated
  USING ((SELECT private.has_workspace_role(workspace_auto_make.workspace_id, ARRAY['owner','admin','editor','viewer'])));
CREATE POLICY workspace_auto_make_owner_insert ON public.workspace_auto_make FOR INSERT TO authenticated
  WITH CHECK ((SELECT private.is_workspace_owner(workspace_auto_make.workspace_id)));
CREATE POLICY workspace_auto_make_owner_update ON public.workspace_auto_make FOR UPDATE TO authenticated
  USING ((SELECT private.is_workspace_owner(workspace_auto_make.workspace_id)))
  WITH CHECK ((SELECT private.is_workspace_owner(workspace_auto_make.workspace_id)));

-- How many more the AI may order now. Per Korean day: at most per_day that did not fail, at most twice per_day
-- attempts, and never more than three days' worth waiting for the person.
CREATE OR REPLACE FUNCTION private.auto_make_remaining(p_workspace_id text)
RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $function$
  SELECT coalesce((
    SELECT greatest(0, least(s.per_day - t.good, 2 * s.per_day - t.tries, 3 * s.per_day - t.waiting))::integer
      FROM public.workspace_auto_make s,
      LATERAL (SELECT count(*) FILTER (WHERE r.created_at >= d.day AND r.order_state NOT IN ('failed','expired')) AS good,
                      count(*) FILTER (WHERE r.created_at >= d.day) AS tries,
                      count(*) FILTER (WHERE r.status = 'review' OR r.order_state IN ('queued','running')) AS waiting
                 FROM (SELECT date_trunc('day', now() AT TIME ZONE 'Asia/Seoul') AT TIME ZONE 'Asia/Seoul' AS day) d
                 LEFT JOIN public.production_requests r ON r.workspace_id = s.workspace_id AND r.kind = 'lipsync_video'
                      AND r.order_spec -> 'auto' ->> 'by' = 'ai' AND r.archived_at IS NULL) t
     WHERE s.workspace_id = p_workspace_id AND s.enabled), 0);
$function$;
REVOKE ALL ON FUNCTION private.auto_make_remaining(text) FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.list_auto_make_plans()
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $function$
  SELECT coalesce(jsonb_agg(jsonb_build_object('workspace_id', s.workspace_id, 'remaining', private.auto_make_remaining(s.workspace_id),
    'recent', (SELECT coalesce(jsonb_agg(x.v), '[]'::jsonb) FROM (
        SELECT r.order_spec -> 'auto' ->> 'title' AS v, r.created_at FROM public.production_requests r
         WHERE r.workspace_id = s.workspace_id AND r.kind = 'lipsync_video' AND r.order_spec ? 'auto' AND r.created_at > now() - interval '30 days'
        UNION ALL
        SELECT r.order_spec -> 'auto' ->> 'url', r.created_at FROM public.production_requests r
         WHERE r.workspace_id = s.workspace_id AND r.kind = 'lipsync_video' AND r.order_spec ? 'auto' AND r.created_at > now() - interval '30 days'
        ORDER BY 2 DESC LIMIT 600) x WHERE x.v <> ''))), '[]'::jsonb)
    FROM public.workspace_auto_make s WHERE s.enabled;
$function$;

-- p_items: [{title, auto:{title,url,...}}], best first. Repeats are skipped; the rest is cut at today's remainder.
CREATE OR REPLACE FUNCTION public.place_auto_make_orders(p_workspace_id text, p_items jsonb)
RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $function$
DECLARE
  s public.workspace_auto_make%ROWTYPE;
  v_item jsonb;
  v_left integer;
  v_done integer := 0;
BEGIN
  IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' OR jsonb_array_length(p_items) > 20 THEN
    RAISE EXCEPTION 'items must be a short list' USING ERRCODE = '22023';
  END IF;
  SELECT * INTO s FROM public.workspace_auto_make WHERE workspace_id = p_workspace_id AND enabled FOR UPDATE;  -- one run at a time
  IF s.workspace_id IS NULL THEN
    RETURN 0;
  END IF;
  v_left := private.auto_make_remaining(p_workspace_id);
  FOR v_item IN SELECT value FROM jsonb_array_elements(p_items) LOOP
    EXIT WHEN v_done >= v_left;
    IF jsonb_typeof(v_item -> 'auto') IS DISTINCT FROM 'object' OR btrim(coalesce(v_item ->> 'title', '')) = ''
       OR coalesce(v_item -> 'auto' ->> 'url', '') !~ '^https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}$' THEN
      RAISE EXCEPTION 'item is invalid' USING ERRCODE = '22023';
    END IF;
    CONTINUE WHEN EXISTS (SELECT 1 FROM public.production_requests r
      WHERE r.workspace_id = p_workspace_id AND r.kind = 'lipsync_video' AND r.order_spec -> 'auto' ->> 'url' = v_item -> 'auto' ->> 'url');
    INSERT INTO public.production_requests (workspace_id, kind, title, normalized_title, region, source_name, status, order_spec, order_state, order_expires_at)
    VALUES (p_workspace_id, 'lipsync_video', left(btrim(v_item ->> 'title'), 200), 'lipsync:' || replace(gen_random_uuid()::text, '-', ''), 'KR', 'ai_choice', 'new',
      jsonb_build_object('announcer', s.announcer, 'voice', s.voice, 'script', '', 'srt', true, 'rights_confirmed', true,
                         'auto', (v_item -> 'auto') || jsonb_build_object('by', 'ai')),
      'queued', now() + interval '24 hours');
    v_done := v_done + 1;
  END LOOP;
  RETURN v_done;
END;
$function$;

REVOKE ALL ON FUNCTION public.list_auto_make_plans() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.place_auto_make_orders(text, jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.list_auto_make_plans() TO service_role;
GRANT EXECUTE ON FUNCTION public.place_auto_make_orders(text, jsonb) TO service_role;
