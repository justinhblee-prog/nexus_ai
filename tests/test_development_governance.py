import os
import pathlib
import subprocess
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check-development-governance.py"


def current_pr_shas():
    checkout = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    commit_object = subprocess.run(
        ["git", "cat-file", "-p", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    parents = [
        line.split()[1]
        for line in commit_object.splitlines()
        if line.startswith("parent ") and len(line.split()) == 2
    ]
    if len(parents) == 2:
        return parents[0], parents[1]
    return "1" * 40, checkout


class DevelopmentGovernanceTests(unittest.TestCase):
    def test_governance_guard_accepts_the_required_draft_pr_and_safe_defaults(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "integration/nexus-full-stack-20261127",
            "PR_HEAD_REF": "feat/nexus-user-onboarding-web-oauth-20261127",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_governance_guard_rejects_a_stale_or_mismatched_head_sha(self):
        base_sha, head_sha = current_pr_shas()
        env = os.environ.copy()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "integration/nexus-full-stack-20261127",
            "PR_HEAD_REF": "feat/nexus-user-onboarding-web-oauth-20261127",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": "0" * 40,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("does not contain", result.stderr)

    def test_governance_guard_accepts_the_explicit_onboarding_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/nexus-user-onboarding-web-oauth-20261127",
            "PR_HEAD_REF": "fix/nexus-tiktok-scope-capability-copy-20261130",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_governance_guard_accepts_the_explicit_nexus_delivery_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/nexus-job-event-progress-20261201",
            "PR_HEAD_REF": "feat/nexus-analytics-readmodels-20261201",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_governance_guard_rejects_an_unapproved_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feature/unapproved-base",
            "PR_HEAD_REF": "fix/nexus-tiktok-scope-capability-copy-20261130",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unexpected PR base branch", result.stderr)

    def test_governance_guard_rejects_non_draft_pull_requests(self):
        env = os.environ.copy()
        env.update({
            "PR_DRAFT": "false",
            "PR_BASE_REF": "integration/nexus-full-stack-20261127",
            "PR_HEAD_REF": "feat/nexus-user-onboarding-web-oauth-20261127",
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must remain Draft", result.stderr)


    def test_governance_guard_accepts_the_explicit_world_map_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/nexus-global-world-map-wide-20261203",
            "PR_HEAD_REF": "feat/nexus-demo-preview-safe-20261204",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)


    def test_governance_guard_accepts_the_explicit_shorts_interest_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/shorts-audience-trend-discovery-20261215",
            "PR_HEAD_REF": "feat/shorts-interest-ui-20261215",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)


    def test_governance_guard_accepts_the_explicit_shorts_interest_ui_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/shorts-interest-ui-verify-20261215",
            "PR_HEAD_REF": "feat/shorts-interest-filters-20261215",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)


    def test_governance_guard_accepts_the_explicit_shorts_queue_gate_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/shorts-interest-filters-20261215",
            "PR_HEAD_REF": "fix/shorts-public-interest-queue-gate-20261215",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_governance_guard_accepts_the_integrated_studio_subtitle_runtime_stack_base(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "feat/nexus-integrated-studio-subtitle-runtime-20261216",
            "PR_HEAD_REF": "feat/track-be1-pipeline-20261216",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_governance_guard_accepts_a_release_integration_pr_targeting_main(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "main",
            "PR_HEAD_REF": "integration/nexus-release-main-20261216",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

    def test_governance_guard_rejects_a_non_release_pr_targeting_main(self):
        env = os.environ.copy()
        base_sha, head_sha = current_pr_shas()
        env.update({
            "PR_DRAFT": "true",
            "PR_BASE_REF": "main",
            "PR_HEAD_REF": "feat/nexus-release-candidate-20261216",
            "PR_BASE_SHA": base_sha,
            "PR_HEAD_SHA": head_sha,
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unexpected PR base branch", result.stderr)


if __name__ == "__main__":
    unittest.main()
