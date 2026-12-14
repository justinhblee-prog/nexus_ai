-- Atomic, service-only monthly reservation for optional NAVER API HUB requests.
-- The counter is deliberately global to the provider credentials, not per workspace.
CREATE TABLE IF NOT EXISTS public.naver_search_trend_monthly_usage (
  usage_month text PRIMARY KEY
    CHECK (usage_month ~ '^\d{4}-(0[1-9]|1[0-2])$'),
  request_count integer NOT NULL DEFAULT 0 CHECK (request_count >= 0),
  monthly_budget integer NOT NULL CHECK (monthly_budget BETWEEN 1 AND 50000),
  updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.naver_search_trend_monthly_usage ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.naver_search_trend_monthly_usage FROM PUBLIC, anon, authenticated;
GRANT ALL ON TABLE public.naver_search_trend_monthly_usage TO service_role;

CREATE OR REPLACE FUNCTION public.reserve_naver_search_trend_request(
  p_month text,
  p_budget integer
) RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_current_month text := to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM');
  v_reserved_count integer;
BEGIN
  IF auth.role() IS DISTINCT FROM 'service_role' THEN
    RAISE EXCEPTION 'Service role required' USING ERRCODE = '42501';
  END IF;
  IF p_month IS DISTINCT FROM v_current_month
     OR p_budget IS NULL OR p_budget < 1 OR p_budget > 50000 THEN
    RAISE EXCEPTION 'NAVER monthly budget request is invalid' USING ERRCODE = '22023';
  END IF;

  INSERT INTO public.naver_search_trend_monthly_usage (
    usage_month, request_count, monthly_budget, updated_at
  )
  VALUES (p_month, 1, p_budget, now())
  ON CONFLICT (usage_month) DO UPDATE
  SET request_count = public.naver_search_trend_monthly_usage.request_count + 1,
      monthly_budget = LEAST(
        public.naver_search_trend_monthly_usage.monthly_budget,
        EXCLUDED.monthly_budget
      ),
      updated_at = now()
  WHERE public.naver_search_trend_monthly_usage.request_count
        < LEAST(
          public.naver_search_trend_monthly_usage.monthly_budget,
          EXCLUDED.monthly_budget
        )
  RETURNING request_count INTO v_reserved_count;

  RETURN FOUND;
END;
$function$;

REVOKE ALL ON FUNCTION public.reserve_naver_search_trend_request(text, integer)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_naver_search_trend_request(text, integer)
  TO service_role;
