-- Unified production request (one row per piece of content the team wants to make).
-- Problem solved: topics (shorts_topic_queue), shorts jobs, blog drafts and trend approvals were
-- stored with no shared key; screens re-joined them by title text in the browser and disagreed.
-- This migration is ADDITIVE ONLY: new table + nullable link columns + best-effort backfill.
-- No existing column, row, policy or function is changed or dropped, so the app keeps working
-- unchanged until the code starts reading request_id.
-- DRAFT: apply only after explicit production migration approval (preflight counts, postflight
-- assertions and rollback are in docs/DB_REQUEST_MODEL_DESIGN.md). Never run from the app runtime.

CREATE TABLE IF NOT EXISTS public.production_requests (
  request_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  kind text NOT NULL DEFAULT 'shorts' CHECK (kind IN ('shorts','blog')),
  title text NOT NULL CHECK (length(btrim(title)) > 0),
  normalized_title text NOT NULL,
  region text NOT NULL DEFAULT 'GLOBAL',
  source_name text NOT NULL DEFAULT '',
  -- One vocabulary for every screen. Derived stages are computed from linked job/blog rows;
  -- only 'archived' (hidden by a person) and 'rejected' are stored decisions.
  status text NOT NULL DEFAULT 'new'
    CHECK (status IN ('new','scripting','producing','editing','review','approved','published','rejected','archived')),
  created_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  archived_at timestamptz,
  CONSTRAINT production_requests_archived_consistent
    CHECK ((status = 'archived') = (archived_at IS NOT NULL))
);

-- A topic is requested once per workspace and kind while it is still active.
CREATE UNIQUE INDEX IF NOT EXISTS production_requests_active_title_uniq
  ON public.production_requests (workspace_id, kind, normalized_title)
  WHERE status <> 'archived';
CREATE INDEX IF NOT EXISTS production_requests_workspace_status_idx
  ON public.production_requests (workspace_id, status, created_at DESC);

-- Link columns: nullable, so old rows and old code paths stay valid.
ALTER TABLE public.shorts_topic_queue
  ADD COLUMN IF NOT EXISTS request_id uuid REFERENCES public.production_requests(request_id) ON DELETE SET NULL;
ALTER TABLE public.shorts_jobs
  ADD COLUMN IF NOT EXISTS request_id uuid REFERENCES public.production_requests(request_id) ON DELETE SET NULL;
ALTER TABLE public.naver_blog_drafts
  ADD COLUMN IF NOT EXISTS request_id uuid REFERENCES public.production_requests(request_id) ON DELETE SET NULL;
ALTER TABLE public.workspace_trend_approvals
  ADD COLUMN IF NOT EXISTS request_id uuid REFERENCES public.production_requests(request_id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS shorts_topic_queue_request_idx ON public.shorts_topic_queue (request_id) WHERE request_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS shorts_jobs_request_idx ON public.shorts_jobs (request_id) WHERE request_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS naver_blog_drafts_request_idx ON public.naver_blog_drafts (request_id) WHERE request_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS workspace_trend_approvals_request_idx ON public.workspace_trend_approvals (request_id) WHERE request_id IS NOT NULL;

ALTER TABLE public.production_requests ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.production_requests FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.production_requests TO authenticated;

CREATE POLICY production_requests_member_read ON public.production_requests
  FOR SELECT TO authenticated
  USING ((SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor','viewer'])));
CREATE POLICY production_requests_editor_insert ON public.production_requests
  FOR INSERT TO authenticated
  WITH CHECK ((SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])));
CREATE POLICY production_requests_editor_update ON public.production_requests
  FOR UPDATE TO authenticated
  USING ((SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])))
  WITH CHECK ((SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin','editor'])));
-- No DELETE grant: removing a request from the board is status = 'archived', never a hard delete.

-- Backfill (best effort, idempotent): one request per distinct normalized title per workspace.
-- Rows that cannot be matched keep request_id NULL and keep working as before.
INSERT INTO public.production_requests (workspace_id, kind, title, normalized_title, region, source_name, status, created_at)
SELECT DISTINCT ON (t.workspace_id, lower(btrim(t.topic)))
       t.workspace_id, 'shorts', t.topic, lower(btrim(t.topic)), t.region, t.source_name, 'new', t.created_at
  FROM public.shorts_topic_queue t
 WHERE btrim(t.topic) <> ''
 ORDER BY t.workspace_id, lower(btrim(t.topic)), t.created_at
ON CONFLICT DO NOTHING;

INSERT INTO public.production_requests (workspace_id, kind, title, normalized_title, status, created_at)
SELECT DISTINCT ON (j.workspace_id, lower(btrim(j.topic)))
       j.workspace_id, 'shorts', j.topic, lower(btrim(j.topic)),
       CASE WHEN j.stage IN ('cancelled','rejected') OR j.approval_status = 'rejected' THEN 'rejected'
            WHEN j.stage = 'published' THEN 'published'
            WHEN j.stage IN ('approved','uploading') OR j.approval_status = 'approved' THEN 'approved'
            WHEN j.stage = 'review_pending' THEN 'review'
            WHEN j.stage = 'rendered' THEN 'editing'
            ELSE 'producing' END,
       j.created_at
  FROM public.shorts_jobs j
 WHERE btrim(j.topic) <> ''
 ORDER BY j.workspace_id, lower(btrim(j.topic)), j.created_at DESC
-- A queued topic may already have created this request. The job is the more
-- authoritative lifecycle signal, so reconcile the existing active row instead
-- of silently keeping status='new' from the earlier queue backfill.
ON CONFLICT (workspace_id, kind, normalized_title) WHERE status <> 'archived'
DO UPDATE SET
  status = EXCLUDED.status,
  updated_at = now()
WHERE public.production_requests.status IS DISTINCT FROM EXCLUDED.status;

UPDATE public.shorts_topic_queue t SET request_id = r.request_id
  FROM public.production_requests r
 WHERE t.request_id IS NULL AND r.workspace_id = t.workspace_id AND r.kind = 'shorts'
   AND r.status <> 'archived' AND r.normalized_title = lower(btrim(t.topic));
UPDATE public.shorts_jobs j SET request_id = r.request_id
  FROM public.production_requests r
 WHERE j.request_id IS NULL AND r.workspace_id = j.workspace_id AND r.kind = 'shorts'
   AND r.status <> 'archived' AND r.normalized_title = lower(btrim(j.topic));
UPDATE public.workspace_trend_approvals a SET request_id = r.request_id
  FROM public.production_requests r
 WHERE a.request_id IS NULL AND r.workspace_id = a.workspace_id AND r.kind = 'shorts'
   AND r.status <> 'archived' AND r.normalized_title = lower(btrim(a.topic));
