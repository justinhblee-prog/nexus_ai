from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_member_scoped_trend_context_reader_keeps_settings_table_private():
    sql = (
        ROOT / "supabase" / "migrations"
        / "20261211140000_nexus_member_scoped_studio_trend_context.sql"
    ).read_text(encoding="utf-8")

    assert "CREATE OR REPLACE FUNCTION public.read_hosted_shorts_job_trend_context" in sql
    assert "SECURITY DEFINER" in sql
    assert "SET search_path = ''" in sql
    assert "auth.uid()" in sql
    assert "private.has_workspace_role(" in sql
    assert "ARRAY['owner','admin','editor']" in sql
    assert "cardinality(p_job_ids) > 100" in sql
    assert "JOIN public.shorts_jobs AS jobs" in sql
    assert "settings.settings -> 'trend_context'" in sql
    assert "settings.job_id = ANY(p_job_ids)" in sql
    assert "REVOKE ALL ON FUNCTION public.read_hosted_shorts_job_trend_context" in sql
    assert "GRANT EXECUTE ON FUNCTION public.read_hosted_shorts_job_trend_context" in sql
    assert "GRANT SELECT ON TABLE public.shorts_job_studio_settings TO authenticated" not in sql
