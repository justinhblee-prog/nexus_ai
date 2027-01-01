-- Restart a missed trend collection. GitHub's own schedule can be hours late or skip a run entirely.
-- Every half hour the database looks at the last 46-country scan. When it is older than the limit it issues
-- a one-time ticket and calls the NEXUS server, which claims the ticket and starts the existing workflow.
-- No key or password is stored here: a ticket is random, lives five minutes and works once.
-- Delivered switched OFF. Turning it on is a separate, deliberate step:
--   UPDATE public.trend_collection_watchdog SET enabled = true;

CREATE EXTENSION IF NOT EXISTS pg_net WITH SCHEMA extensions;
CREATE EXTENSION IF NOT EXISTS pg_cron;

CREATE TABLE IF NOT EXISTS public.trend_collection_watchdog (
  only_row boolean PRIMARY KEY DEFAULT true CHECK (only_row),
  enabled boolean NOT NULL DEFAULT false,
  wake_url text NOT NULL CHECK (wake_url ~ '^https://[a-z0-9.-]+/api/hosted/trend-collection/wake$'),
  stale_hours integer NOT NULL DEFAULT 7 CHECK (stale_hours BETWEEN 2 AND 48),
  max_per_day integer NOT NULL DEFAULT 4 CHECK (max_per_day BETWEEN 1 AND 6)
);
INSERT INTO public.trend_collection_watchdog (wake_url)
VALUES ('https://neural-network-justinhblee-9540.vercel.app/api/hosted/trend-collection/wake')
ON CONFLICT (only_row) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.trend_collection_tickets (
  ticket uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  issued_at timestamptz NOT NULL DEFAULT now(),
  claimed_at timestamptz
);
ALTER TABLE public.trend_collection_watchdog ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trend_collection_tickets ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.trend_collection_watchdog, public.trend_collection_tickets FROM PUBLIC, anon, authenticated, service_role;

-- Run by the schedule only. Answers what it did, so a manual SELECT explains the current state.
CREATE OR REPLACE FUNCTION public.wake_trend_collection_if_stale()
RETURNS text
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $$
DECLARE
  rule public.trend_collection_watchdog%ROWTYPE;
  last_run timestamptz;
  last_ticket timestamptz;
  today integer;
  new_ticket uuid;
BEGIN
  SELECT * INTO rule FROM public.trend_collection_watchdog FOR UPDATE;
  IF NOT FOUND OR NOT rule.enabled THEN
    RETURN 'off';
  END IF;
  DELETE FROM public.trend_collection_tickets WHERE issued_at < now() - interval '7 days';
  SELECT max(run_at) INTO last_run FROM public.public_trend_video_scans;
  IF last_run > now() - make_interval(hours => rule.stale_hours) THEN
    RETURN 'fresh';
  END IF;
  SELECT max(issued_at), count(*) FILTER (WHERE issued_at > now() - interval '24 hours')
    INTO last_ticket, today FROM public.trend_collection_tickets;
  IF last_ticket > now() - interval '55 minutes' THEN
    RETURN 'waiting';
  END IF;
  IF today >= rule.max_per_day THEN
    RETURN 'daily_limit';
  END IF;
  INSERT INTO public.trend_collection_tickets DEFAULT VALUES RETURNING ticket INTO new_ticket;
  PERFORM net.http_post(
    url := rule.wake_url,
    body := jsonb_build_object('ticket', new_ticket),
    headers := '{"Content-Type": "application/json"}'::jsonb,
    timeout_milliseconds := 20000
  );
  RETURN 'sent';
END;
$$;

-- The server has no secret of its own, so it asks with the public key. Only someone holding a ticket issued in
-- the last five minutes gets true, and only once.
CREATE OR REPLACE FUNCTION public.claim_trend_collection_ticket(p_ticket uuid)
RETURNS boolean
LANGUAGE sql
VOLATILE
SECURITY DEFINER
SET search_path = ''
AS $$
  WITH used AS (
    UPDATE public.trend_collection_tickets SET claimed_at = now()
    WHERE ticket = p_ticket AND claimed_at IS NULL AND issued_at > now() - interval '5 minutes'
    RETURNING 1
  )
  SELECT EXISTS (SELECT 1 FROM used);
$$;

REVOKE ALL ON FUNCTION public.wake_trend_collection_if_stale() FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.claim_trend_collection_ticket(uuid) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.claim_trend_collection_ticket(uuid) TO anon;

-- Same name = same job, so applying this again replaces it.
SELECT cron.schedule('nexus-trend-collection-watchdog', '11,41 * * * *', 'SELECT public.wake_trend_collection_if_stale()');
