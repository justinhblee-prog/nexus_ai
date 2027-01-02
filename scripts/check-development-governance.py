#!/usr/bin/env python3
"""Fail-closed checks for the NEXUS development governance contract."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    "docs/DEVELOPMENT_OPERATING_PROCESS.md",
    "docs/DEVELOPMENT_WORK_LEDGER.md",
    "docs/BUILD_STATUS.md",
    "docs/PROJECT_HANDOVER_CURRENT.md",
)
REQUIRED_PROCESS_MARKERS = (
    "inspect before answering or acting",
    "source-of-truth hierarchy",
    "dependency analysis and parallel execution",
    "integration and final verification",
    "safety and user authorization boundaries",
    "session-start checklist",
)
REQUIRED_LEDGER_MARKERS = (
    "acceptance criteria",
    "dependencies",
    "exact branch + commit sha",
    "exact github actions run ids",
    "blocker and next safe action",
)
DISABLED_DEFAULTS = (
    "NEXUS_HOSTED_WORKER_ENABLED=false",
    "NEXUS_HOSTED_UPLOAD_ENABLED=false",
    "NEXUS_TREND_WORKER_ENABLED=false",
    "NEXUS_TREND_ON_DEMAND_ENABLED=false",
    "NEXUS_ACCOUNT_DELETION_WORKER_ENABLED=false",
)


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def verify_pull_request_checkout() -> None:
    expected_head = os.getenv("PR_HEAD_SHA", "").strip().lower()
    expected_base = os.getenv("PR_BASE_SHA", "").strip().lower()
    if not expected_head or not expected_base:
        fail("PR head/base commit SHAs must be supplied by the GitHub pull_request event")
    for label, sha in (("head", expected_head), ("base", expected_base)):
        if len(sha) != 40 or any(char not in "0123456789abcdef" for char in sha):
            fail(f"PR {label} SHA from the GitHub event is malformed")

    checkout = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if checkout.returncode != 0:
        fail("could not inspect the checked-out pull request commit")
    if checkout.stdout.strip().lower() == expected_head:
        # actions/checkout can check out the PR head directly for same-repository PRs.
        return

    commit_object = subprocess.run(
        ["git", "cat-file", "-p", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if commit_object.returncode != 0:
        fail("could not inspect the checked-out pull request merge commit")
    parent_shas = [
        line.split()[1].lower()
        for line in commit_object.stdout.splitlines()
        if line.startswith("parent ") and len(line.split()) == 2
    ]
    if len(parent_shas) != 2:
        fail("CI checkout commit does not contain the exact PR head SHA (checkout SHA mismatch)")
    if parent_shas[1] != expected_head:
        fail("CI checkout merge commit does not contain the exact pull_request event head SHA")

    # GitHub may refresh the base branch while a workflow is queued. Accept a
    # merge commit whose first parent has advanced from the event base, but
    # never accept a different PR head or an unrelated base history.
    if parent_shas[0] != expected_base:
        ancestry = subprocess.run(
            ["git", "merge-base", "--is-ancestor", expected_base, parent_shas[0]],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if ancestry.returncode != 0:
            fail("CI checkout merge base is not the event base or its descendant")


def main() -> None:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
    if missing:
        fail("required governance documents missing: " + ", ".join(missing))

    process = (ROOT / REQUIRED_FILES[0]).read_text(encoding="utf-8").lower()
    ledger = (ROOT / REQUIRED_FILES[1]).read_text(encoding="utf-8").lower()
    for marker in REQUIRED_PROCESS_MARKERS:
        if marker not in process:
            fail(f"operating process is missing required rule: {marker}")
    for marker in REQUIRED_LEDGER_MARKERS:
        if marker not in ledger:
            fail(f"work ledger is missing required evidence field: {marker}")

    draft = os.getenv("PR_DRAFT", "").strip().lower()
    base_ref = os.getenv("PR_BASE_REF", "").strip()
    head_ref = os.getenv("PR_HEAD_REF", "").strip()
    if draft != "true":
        fail("NEXUS pull requests must remain Draft until explicitly approved")
    # The onboarding branch is an explicitly permitted stack base for
    # provider-capability follow-up PRs that depend on its social-account schema.
    allowed_base_refs = {
        # Current Vercel-free hosted API integration base for trend-source reconciliation.
        "fix/nexus-platform-neutral-hosted-api-20261209",
        "fix/nexus-vercel-runtime-trend-recovery-20261210",
        "integration/nexus-combined-runtime-studio-20261210",
        "integration/nexus-full-stack-20261127",
        "feat/nexus-user-onboarding-web-oauth-20261127",
        # Explicit stack base for NEXUS delivery feature PRs; never allow main writes.
        "feat/nexus-job-event-progress-20261201",
        "integration/nexus-parallel-stack-reconcile-20261202",
        # Isolated visual/product baseline for the global command-center feature stack.
        "feat/nexus-frontend-theme-layout-20261203",
        # Explicit command-center integration base for the source-backed intelligence stack.
        "feat/nexus-global-command-center-20261203",
        # Explicit stack base for the PC-first full-width world-map presentation pass.
        "integration/nexus-global-intelligence-safe-rebase-20261203",
        # Explicit stack base for the read-only demo-preview pass on the world-map branch.
        "feat/nexus-global-world-map-wide-20261203",
        # Explicit stacked base for the command-center dashboard detail panels.
        "feat/nexus-demo-preview-safe-20261204",
        # Explicit stack base for the restored Vercel runtime and global trend pipeline.
        "feat/nexus-global-intelligence-command-center-20261208",
        # Explicit stacked base for audience-interest UI built on the taxonomy/API PR.
        "feat/shorts-audience-trend-discovery-20261215",
        "feat/shorts-interest-ui-verify-20261215",
        "feat/shorts-interest-filters-20261215",
        "fix/shorts-public-interest-queue-gate-20261215",
        "feat/shorts-interest-discovery-coverage-20261215",
        "fix/youtube-shorts-metric-integrity-20261215",
        # Explicit stack base for the multilingual sports/gaming taxonomy expansion.
        "feat/shorts-sports-after-map-localization-20261216",
        # Explicit stack base for the multilingual music and audio audience-interest expansion.
        "feat/shorts-interest-depth-after-map-localization-20261216",
        # Explicit stack base for multilingual music taxonomy false-positive hardening.
        "feat/shorts-music-audio-interest-20261216",
        # Explicit stack base for the human-approval gate before local auto-production.
        "fix/shorts-multilingual-music-false-positives-20261216",
        # Forward-port Studio subtitle and encoder runtime hardening onto the approved music candidate.
        "feat/nexus-shorts-music-approval-integrated-20261216",
        # Explicit stack base for the integrated audience-interest and Studio runtime candidate.
        "feat/nexus-integrated-studio-subtitle-runtime-20261216",
        # Explicit stack base for the trend field-propagation follow-up (PR #285
        # stacked on the gathering overhaul, PR #283).
        "feat/trend-gathering-overhaul-20261226",
    }
    # A release-integration PR may target main directly: its only effect is to stage the
    # integration candidate for a human-approved main merge. main itself stays out of the
    # allowlist so ordinary feature PRs still cannot open against it.
    release_integration_head = head_ref.startswith("integration/nexus-release-main-")
    # Explicitly commissioned publish-reports PR (#282) targets main as a Draft.
    # Its producer follow-up stacks on the #282 branch, then retargets main
    # after #282 merges, so both bases are commissioned for that head only.
    commissioned_main_head = head_ref in {
        "feat/publish-reports-all-channels-20261226",
        "feat/publish-report-producers-20261226",
        # Trend field-propagation follow-up (#285), retargeted to main after
        # the gathering overhaul (#283) merged.
        "fix/trend-field-propagation-20261226",
        # YouTube Outlier score (views / subscribers) + auto-music noise guard,
        # commissioned directly on main (Draft PR until user approval).
        "feat/youtube-outlier-score-20261227",
        # Client-side trend freshness / min-views / views-per-hour filters and
        # live summary stats on the discovery list, commissioned directly on main.
        "feat/trend-freshness-velocity-stats-20261227",
        # Rule-based auto approval for trend selection / production start (human
        # review stays mandatory for final review and publishing). Commissioned
        # directly on main; Draft PRs until the user explicitly approves the merge.
        "feat/auto-approval-rules",
        "feat/auto-production-start",
        # NEXUS trend collector PR-1 (quota block, rotation bug, KR charts,
        # morning cron + freshness guard). Commissioned directly on main as a
        # Draft PR until the user explicitly approves the merge.
        "feat/nexus-trend-collector-pr1-20261229",
        # Manual channel expansion (Facebook/LinkedIn/Threads/X presets + 기타 직접
        # 입력) and Korean guidance instead of raw English OAuth setup errors.
        # Commissioned directly on main as a Draft PR until the user approves.
        "feat/nexus-manual-channel-expand-20261230",
        # Lip-sync video orders (stage 1: migration draft + API). Commissioned directly
        # on main as a Draft PR; no production DB apply or deploy without separate approval.
        "feat/lipsync-orders-api",
        # Lip-sync order / review screen (stage 2), Draft PR on main like stage 1.
        "feat/lipsync-orders-ui",
        "feat/lipsync-orders-picker",
        "feat/lipsync-orders-thumbs",
        "feat/review-screen-nav",
        "feat/lipsync-storage-mime",
        "feat/lipsync-srt-download",
        "feat/settings-screen-nav",
        "feat/discovery-ui-fixes",
        "feat/ui-simplify-flow",
        "feat/ui-more-tabs-fix",
        "feat/naming-rules",
        "feat/flow-polish-2",
        "fix/settings-nav-mobile",
        "feat/lipsync-reject",
        "fix/session-expired-hint",
        "feat/announcer-group-search",
        "fix/announcer-group-standing",
        "fix/lipsync-preview-fullscreen",
        "feat/announcer-picker-compact",
        "feat/api-keys-fold-revoked",
        "feat/version-1-0-0",
        "fix/lipsync-enlarge-reject-keep",
        "feat/lipsync-orders-no-rights-box",
        "feat/build-number-label",
        "feat/lipsync-cancel",
        "feat/mobile-nav-static",
        "fix/mobile-guide-left",
        "fix/mobile-brand-clip",
        "fix/mobile-nav-row", "fix/mobile-version-card", "feat/spread-map", "feat/unified-map", "feat/production-editor",
        "fix/trend-category-and-daily-save", "fix/sync-time-label", "fix/map-one-basis", "feat/collect-now-button", "feat/wide-category-discovery", "feat/simulation", "feat/data-experts", "feat/graph-simulation", "feat/collection-watchdog", "feat/simulation-views", "feat/rising-candidates", "fix/simulation-big-screen", "fix/map-text-size", "feat/workspace-invites", "feat/ai-topic-orders",
    }
    # Search / multi-select filters + collector de-duplication (2027-01-02),
    # commissioned directly on main as a Draft PR until the user approves the merge.
    # Kept off the long allowlist line above so PR #400's edit of that line
    # merges cleanly.
    if head_ref == "feat/nexus-search-multifilter-collector-20270102":
        commissioned_main_head = True
    # API key re-view/copy for workspace owner/admin (encrypted copy + reveal endpoint),
    # commissioned directly on main as a Draft PR until the user approves the merge.
    if head_ref == "feat/nexus-api-key-reveal-20270102":
        commissioned_main_head = True
    # Global-first (KR 미진입) radar: observation-history aggregation RPC + Discovery chip (2027-01-02).
    if head_ref == "feat/nexus-global-first-radar-20270102":
        commissioned_main_head = True
    # Menu re-entry 60s cache (repeated tab clicks skip API reads; actions force fresh) (2027-01-02).
    if head_ref == "feat/nexus-menu-cache-20270102":
        commissioned_main_head = True
    # Rising candidates stayed at zero: decouple candidate collection from the wide
    # chart save/purge and harden the save path (2027-01-02), Draft PR on main.
    if head_ref == "fix/rising-candidates-collection-20270102":
        commissioned_main_head = True
    # YouTube unlisted (link-only) upload option, private default kept and
    # public still rejected (2027-01-02), Draft PR on main.
    if head_ref == "feat/youtube-unlisted-upload-20270102":
        commissioned_main_head = True
    # YouTube public upload option, private default kept and public only on
    # explicit job/worker selection (2027-01-02), Draft PR on main.
    if head_ref == "feat/youtube-public-upload-20270102":
        commissioned_main_head = True
    # Spread velocity seeds + related-upload search + song-guarded hand-off to automatic
    # production (2027-01-02), Draft PR on main until the user approves the merge.
    if head_ref == "feat/nexus-spread-velocity-auto-make-20270102":
        commissioned_main_head = True
    if head_ref == "feat/publish-report-producers-20261226":
        allowed_base_refs = allowed_base_refs | {"feat/publish-reports-all-channels-20261226"}
    if base_ref == "main" and (release_integration_head or commissioned_main_head):
        pass
    elif base_ref not in allowed_base_refs:
        fail("unexpected PR base branch; expected the integration base or an explicitly approved stack base")
    if not head_ref or head_ref in {"main", "master"}:
        fail("development work must use a dedicated non-main branch")

    verify_pull_request_checkout()

    tracked_env = subprocess.run(
        ["git", "ls-files", "--error-unmatch", ".env"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if tracked_env.returncode == 0:
        fail(".env is tracked by Git; remove secrets from version control")

    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    for setting in DISABLED_DEFAULTS:
        if setting not in env_example:
            fail(f".env.example must keep {setting} disabled by default")
    for setting in (
        "NEXUS_HOSTED_WORKER_ENABLED: ${NEXUS_HOSTED_WORKER_ENABLED:-false}",
        "NEXUS_HOSTED_UPLOAD_ENABLED: ${NEXUS_HOSTED_UPLOAD_ENABLED:-false}",
        "NEXUS_TREND_WORKER_ENABLED: ${NEXUS_TREND_WORKER_ENABLED:-false}",
        "NEXUS_TREND_ON_DEMAND_ENABLED: ${NEXUS_TREND_ON_DEMAND_ENABLED:-false}",
        "NEXUS_ACCOUNT_DELETION_WORKER_ENABLED: ${NEXUS_ACCOUNT_DELETION_WORKER_ENABLED:-false}",
    ):
        if setting not in compose:
            fail(f"Compose must keep {setting.split(':', 1)[0]} disabled by default")

    print("PASS: NEXUS governance documents, Draft PR policy, secret hygiene, and worker safety defaults")


if __name__ == "__main__":
    main()
