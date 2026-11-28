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
    parents = subprocess.run(
        ["git", "show", "-s", "--format=%P", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip().split()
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
        parents = subprocess.run(
            ["git", "show", "-s", "--format=%P", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip().split()
        self.assertEqual(len(parents), 2, "PR CI must check out the GitHub-generated merge commit")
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
        self.assertIn("head SHA does not match", result.stderr)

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


if __name__ == "__main__":
    unittest.main()
