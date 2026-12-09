#!/usr/bin/env python3
"""Fail-closed checks for the NEXUS development governance contract."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = ("docs/DEVELOPMENT_OPERATING_PROCESS.md", "docs/DEVELOPMENT_WORK_LEDGER.md", "docs/BUILD_STATUS.md", "docs/PROJECT_HANDOVER_CURRENT.md")
REQUIRED_PROCESS_MARKERS = ("inspect before answering or acting", "source-of-truth hierarchy", "dependency analysis and parallel execution", "integration and final verification", "safety and user authorization boundaries", "session-start checklist")
REQUIRED_LEDGER_MARKERS = ("acceptance criteria", "dependencies", "exact branch + commit sha", "exact github actions run ids", "blocker and next safe action")
DISABLED_DEFAULTS = ("NEXUS_HOSTED_WORKER_ENABLED=false", "NEXUS_HOSTED_UPLOAD_ENABLED=false", "NEXUS_TREND_WORKER_ENABLED=false", "NEXUS_TREND_ON_DEMAND_ENABLED=false", "NEXUS_ACCOUNT_DELETION_WORKER_ENABLED=false")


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

    checkout = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False)
    if checkout.returncode != 0:
        fail("could not inspect the checked-out pull request commit")
    if checkout.stdout.strip().lower() == expected_head:
        # actions/checkout can check out the PR head directly for same-repository PRs.
        return

    commit_object = subprocess.run(["git", "cat-file", "-p", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False)
    if commit_object.returncode != 0:
        fail("could not inspect the checked-out pull request merge commit")
    parent_shas = [line.split()[1].lower() for line in commit_object.stdout.splitlines() if line.startswith("parent ") and len(line.split()) == 2]
    if len(parent_shas) != 2:
        fail("CI checkout commit does not contain the exact PR head SHA (checkout SHA mismatch)")
    if parent_shas[1] != expected_head:
        fail("CI checkout merge commit does not contain the exact pull_request event head SHA")

    # GitHub may refresh the base branch while a workflow is queued. Accept a
    # merge commit whose first parent has advanced from the event base, but
    # never accept a different PR head or an unrelated base history.
    if parent_shas[0] != expected_base:
        ancestry = subprocess.run(["git", "merge-base", "--is-ancestor", expected_base, parent_shas[0]], cwd=ROOT, capture_output=True, text=True, check=False)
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
        # Explicit stack base for demo-data and visual-theme completion on the world-map branch.
        "feat/nexus-global-world-map-wide-20261203",
        # Explicit stack base for the core Studio editor/subtitle/dubbing implementation.
        "feat/nexus-demo-data-aurora-theme-20261203",
        # Explicit stack base for the six-track L0-L3 completion integration.
        "feat/nexus-studio-audio-waveform-20261204",
        # Explicit follow-up base for the verified main-based product integration candidate.
        "integration/nexus-main-product-stack-20261205",
        # Explicit isolated benchmark base for bounded hosted render-worker concurrency.
        "fix/engine-benchmark-isolated-runs-20261206",
        # Explicitly permitted stacked bases for the December 5-6 trend approval hardening chain.
        "fix/nexus-product-autopilot-state-reconciliation-20261205",
        "fix/nexus-approved-trend-source-url-validation-20261206",
        "fix/nexus-trend-score-finite-clean-20261206",
        "test/nexus-approved-trend-context-integrity-20261206",
        "fix/nexus-trend-approval-conflict-fail-closed-20261206",
        "fix/nexus-governance-stack-bases-20261206",
        "fix/nexus-approved-trend-row-shape-guard-20261206",
        "fix/nexus-approved-trend-row-integrity-20261206",
        "fix/nexus-trend-context-string-shapes-20261206",
        "feat/nexus-continuous-watch-loop-20261206",
        "feat/nexus-autopilot-process-supervisor-20261206",
        "feat/nexus-autopilot-failure-task-expansion-20261206",
        "feat/nexus-autopilot-logon-resume-20261206",
        # Explicitly permitted stacked bases for the local-agent runtime hardening chain.
        "feat/nexus-local-agent-track-tasks-20261205",
        "feat/nexus-agent-write-scope-guard-v2-20261205",
        "fix/nexus-autopilot-repair-scope-20261205",
        "fix/nexus-agent-continuation-after-read-20261205",
        "integration/nexus-agent-runtime-on-product-stack-20261205",
        # Explicit offline lease-loss regression stack base; no runtime or deployment authorization.
        "test/hosted-render-worker-midflight-lease-loss-20261207",
    }
    # A dedicated main-based integration PR is permitted only while Draft.
    # This does not authorize direct pushes or merging; all existing approval gates remain.
    main_integration = base_ref == "main" and head_ref.startswith("integration/nexus-main-product-stack-")
    if base_ref not in allowed_base_refs and not main_integration:
        fail("unexpected PR base branch; expected the integration base, an explicitly approved stack base, or the dedicated main integration branch")
    if not head_ref or head_ref in {"main", "master"}:
        fail("development work must use a dedicated non-main branch")

    verify_pull_request_checkout()

    tracked_env = subprocess.run(["git", "ls-files", "--error-unmatch", ".env"], cwd=ROOT, capture_output=True, text=True, check=False)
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
