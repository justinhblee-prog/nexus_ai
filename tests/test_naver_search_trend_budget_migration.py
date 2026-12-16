from pathlib import Path


def test_naver_monthly_budget_reservation_is_atomic_and_service_only():
    migration = Path(
        "supabase/migrations/20261208140000_nexus_naver_search_trend_budget.sql"
    ).read_text(encoding="utf-8")
    for marker in (
        "ENABLE ROW LEVEL SECURITY",
        "REVOKE ALL ON TABLE public.naver_search_trend_monthly_usage FROM PUBLIC, anon, authenticated",
        "GRANT ALL ON TABLE public.naver_search_trend_monthly_usage TO service_role",
        "SECURITY DEFINER",
        "SET search_path = ''",
        "auth.role() IS DISTINCT FROM 'service_role'",
        "p_month IS DISTINCT FROM v_current_month",
        "p_budget > 50000",
        "ON CONFLICT (usage_month) DO UPDATE",
        "request_count = public.naver_search_trend_monthly_usage.request_count + 1",
        "monthly_budget = LEAST(",
        "GRANT EXECUTE ON FUNCTION public.reserve_naver_search_trend_request(text, integer)",
        "TO service_role",
    ):
        assert marker in migration

try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
