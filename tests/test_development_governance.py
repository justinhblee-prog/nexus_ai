import os
import pathlib
import subprocess
import sys
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check-development-governance.py"


class DevelopmentGovernanceTests(unittest.TestCase):
    def test_governance_guard_accepts_the_required_draft_pr_and_safe_defaults(self):
        env = os.environ.copy()
        env.update({
            "PR_DRAFT": "true",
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
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS:", result.stdout)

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
