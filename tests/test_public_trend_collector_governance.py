from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "nexus-public-trend-collector.yml"


def test_scheduled_writes_require_a_second_explicit_approval():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "NEXUS_TREND_COLLECTOR_ENABLED" in workflow
    assert "NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED" in workflow
    assert 'GITHUB_EVENT_NAME" == "schedule"' in workflow
    assert 'NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED,,}" != "true"' in workflow
    assert "Scheduled Supabase writes are disabled" in workflow


def test_manual_writes_require_one_run_confirmation():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "confirm_live_write:" in workflow
    assert 'GITHUB_EVENT_NAME" == "workflow_dispatch"' in workflow
    assert 'CONFIRM_LIVE_WRITE,,}" != "true"' in workflow


def test_push_events_only_run_a_public_feed_dry_run():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "Dry-run public feed scan without Supabase writes" in workflow
    assert "dry_run_no_supabase_writes" in workflow
    assert "Push events are validation-only; live Supabase writes are disabled." in workflow


def test_supabase_secrets_are_scoped_to_guard_and_write_steps():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert workflow.count("NEXUS_SUPABASE_SECRET_KEY: ${{ secrets.NEXUS_SUPABASE_SECRET_KEY }}") == 2
    assert workflow.count("NEXUS_SUPABASE_URL: ${{ secrets.NEXUS_SUPABASE_URL }}") == 2

def test_provider_policy_preserves_free_only_and_licensing_boundaries():
    policy = (ROOT / "docs" / "NEXUS_TREND_SOURCE_COMPLIANCE.md").read_text(encoding="utf-8")
    for phrase in (
        "free access only",
        "limited set of accepted testers",
        "NEXUS_NAVER_DATALAB_ENABLED=true",
        "non-commercial personal purposes",
        "KRW 1,000 per barcode plus VAT",
        "never compare a normalized ratio",
        "No Naver API HUB credentials are assumed to exist",
    ):
        assert phrase in policy
