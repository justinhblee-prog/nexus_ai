import unittest
from pathlib import Path


class NexusWatchdogContractTests(unittest.TestCase):
    def test_watchdog_uses_one_minute_floor_and_local_agent(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "scripts" / "nexus_watchdog.ps1").read_text(encoding="utf-8")
        self.assertIn("$IntervalSeconds = 60", source)
        self.assertIn("IntervalSeconds -lt 60", source)
        self.assertIn("-EnableAgent -MaxJobs 3 -Workers $Workers", source)
        self.assertIn("Start-Sleep -Seconds $sleep", source)
        self.assertIn("$nextTick = [DateTimeOffset]::UtcNow", source)
        self.assertIn("$nextTick = $nextTick.AddSeconds($IntervalSeconds)", source)
        self.assertIn("while ($nextTick -le $now)", source)
        self.assertIn("$missedTicks++", source)
        self.assertNotIn("$IntervalSeconds - $elapsed", source)
        self.assertIn("watchdog-continuous-engineering", source)
        self.assertIn("cross-process queue lock", source)
        self.assertNotIn("Reset-AgentCycle", source)
        continuity = (root / "docs" / "NEXUS_SESSION_CONTINUITY.md").read_text(encoding="utf-8")
        self.assertIn("six parallel l1 tracks", continuity.lower())
        self.assertIn("new ChatGPT conversation", continuity)

    def test_runner_prefers_repository_virtualenv_for_scheduled_execution(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "scripts" / "nexus_autopilot.ps1").read_text(encoding="utf-8")
        self.assertIn("$env:NEXUS_PYTHON", source)
        self.assertIn('.venv\\Scripts\\python.exe', source)
        self.assertIn('venv\\Scripts\\python.exe', source)
        self.assertLess(source.index('.venv\\Scripts\\python.exe'), source.index('Get-Command python.exe'))
        self.assertIn("& $pythonPath @argsList", source)

    def test_runner_rejects_invalid_override_and_falls_back_to_system_python(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "scripts" / "nexus_autopilot.ps1").read_text(encoding="utf-8")
        self.assertIn("if ($env:NEXUS_PYTHON)", source)
        self.assertIn("does not point to an existing Python executable", source)
        self.assertLess(source.index("if ($env:NEXUS_PYTHON)"), source.index("$venvCandidates"))
        self.assertIn('Get-Command python.exe -ErrorAction SilentlyContinue', source)
        self.assertIn('Get-Command python -ErrorAction SilentlyContinue', source)
        self.assertIn("Python 3 was not found", source)

    def test_installer_registers_logon_task_without_elevation(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "scripts" / "install_nexus_watchdog.ps1").read_text(encoding="utf-8")
        self.assertIn("New-ScheduledTaskTrigger -AtLogOn", source)
        self.assertIn("RunLevel Limited", source)
        self.assertIn("NEXUS One-Minute Engineering Watchdog", source)
        self.assertIn("Join-Path $PSHOME \"pwsh.exe\"", source)
        self.assertIn("-WorkingDirectory $repo", source)

