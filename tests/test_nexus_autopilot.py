import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from scripts import nexus_autopilot as autopilot


class AutopilotContractTests(unittest.TestCase):
    def test_backlog_has_valid_dag(self):
        data = autopilot.load_backlog()
        self.assertGreaterEqual(len(data["tasks"]), 8)

    def test_l2_and_l3_are_gated_by_all_six_l1_tracks(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        l1 = {
            "l1-frontend-track",
            "l1-backend-track",
            "l1-engine-track",
            "l1-automation-track",
            "l1-platform-track",
            "l1-quality-track",
        }
        self.assertTrue(l1.issubset(tasks))
        self.assertIn("quality-preflight", tasks)
        self.assertEqual(tasks["quality-preflight"]["depends_on"], ["baseline-validation"])
        self.assertIn("quality-preflight", tasks["l1-quality-track"]["depends_on"])
        self.assertEqual(set(tasks["l2-process-integration"]["depends_on"]), l1)
        self.assertEqual(tasks["l3-activity-task-validation"]["depends_on"], ["l2-process-integration"])
        self.assertEqual(tasks["integration-regression"]["depends_on"], ["l3-activity-task-validation"])

    def test_l0_final_acceptance_waits_for_all_tracks_and_end_to_end_regression(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        required = {
            "l1-frontend-track",
            "l1-backend-track",
            "l1-engine-track",
            "l1-automation-track",
            "l1-platform-track",
            "l1-quality-track",
            "l2-process-integration",
            "l3-activity-task-validation",
            "integration-regression",
        }
        self.assertEqual(set(tasks["l0-nexus-product-completion"]["depends_on"]), required)


    def test_track_acceptance_runner_covers_l0_l3_and_all_six_tracks(self):
        from scripts.nexus_track_acceptance import TRACK_TEST_PATTERNS

        expected = {
            "frontend", "backend", "studio", "automation", "publishing",
            "quality", "l2", "l3", "l0",
        }
        self.assertTrue(expected.issubset(TRACK_TEST_PATTERNS))
        self.assertTrue(TRACK_TEST_PATTERNS["l2"])
        self.assertTrue(TRACK_TEST_PATTERNS["l3"])

    def test_repository_backlog_uses_explicit_repair_allowlist_only_for_runner(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        self.assertEqual(
            tasks["automation-runner-completion"]["auto_repair_write_paths"],
            ["scripts/nexus_autopilot.py", "tests/test_nexus_autopilot.py"],
        )
        self.assertFalse(any(
            "auto_repair_write_paths" in task
            for task_id, task in tasks.items()
            if task_id != "automation-runner-completion"
        ))

    def test_failed_opted_in_check_expands_to_one_persistent_repair_task(self):
        backlog = {"tasks": [{
            "id": "automation-check", "kind": "command", "command": ["python", "-m", "compileall"],
            "depends_on": ["baseline"], "priority": 20, "max_attempts": 2,
            "auto_repair_write_paths": ["scripts/nexus_autopilot.py", "tests/test_nexus_autopilot.py"],
        }, {"id": "baseline", "kind": "command", "command": ["git", "diff", "--check"]}]}
        state = {"version": 1, "tasks": {
            "automation-check": {"status": "failed", "attempts": 1, "history": [{"status": "failed"}]}
        }, "generated_tasks": []}
        created = autopilot.expand_failed_tasks(backlog, state)
        self.assertEqual(created, 1)
        self.assertEqual(len(state["generated_tasks"]), 1)
        generated = state["generated_tasks"][0]["task"]
        self.assertEqual(generated["id"], "auto-repair-automation-check")
        self.assertEqual(generated["kind"], "agent")
        self.assertEqual(generated["write_paths"], ["scripts/nexus_autopilot.py", "tests/test_nexus_autopilot.py"])
        target = next(task for task in backlog["tasks"] if task["id"] == "automation-check")
        self.assertEqual(target["depends_on"], ["baseline", generated["id"]])
        self.assertEqual(autopilot.expand_failed_tasks(backlog, state), 0)
        restored = {"tasks": [{"id": "automation-check", "kind": "command", "command": ["python", "-m", "compileall"], "depends_on": ["baseline"], "priority": 20, "max_attempts": 2, "auto_repair_write_paths": ["scripts/nexus_autopilot.py", "tests/test_nexus_autopilot.py"]}, {"id": "baseline", "kind": "command", "command": ["git", "diff", "--check"]}], "generated_tasks": []}
        self.assertEqual(autopilot.merge_generated_tasks(restored, state), 1)
        self.assertEqual(autopilot.merge_generated_tasks(restored, state), 0)
        restored_target = next(task for task in restored["tasks"] if task["id"] == "automation-check")
        self.assertIn(generated["id"], restored_target["depends_on"])

    def test_failed_check_requires_opt_in_but_can_repair_after_retry_budget(self):
        task = {"id": "check", "kind": "command", "command": ["git", "diff", "--check"], "max_attempts": 1}
        backlog = {"tasks": [task]}
        state = {"tasks": {"check": {"status": "failed", "attempts": 1}}, "generated_tasks": []}
        self.assertEqual(autopilot.expand_failed_tasks(backlog, state), 0)
        self.assertEqual(state["generated_tasks"], [])
        task["auto_repair_write_paths"] = ["scripts/nexus_autopilot.py"]
        self.assertEqual(autopilot.expand_failed_tasks(backlog, state), 1)
        self.assertEqual(len(state["generated_tasks"]), 1)

    def test_windows_logon_resume_installer_is_opt_in_and_user_scoped(self):
        installer = (Path(__file__).resolve().parents[1] / "scripts" / "install_nexus_autopilot_task.ps1").read_text(encoding="utf-8")
        self.assertIn("[switch]$Uninstall", installer)
        self.assertIn("New-ScheduledTaskTrigger -AtLogOn -User $userId", installer)
        self.assertIn("New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited", installer)
        self.assertIn("-ExecutionTimeLimit ([TimeSpan]::Zero)", installer)
        self.assertIn("-RestartCount 999", installer)
        self.assertIn('"-WindowStyle", "Hidden"', installer)
        self.assertIn('"-PythonPath", "`"$PythonPath`""', installer)
        launcher = (Path(__file__).resolve().parents[1] / "scripts" / "nexus_autopilot.ps1").read_text(encoding="utf-8")
        self.assertIn("[string]$PythonPath = \"\"", launcher)
        self.assertIn("& $pythonSource @argsList", launcher)
        self.assertIn("Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false", installer)
        self.assertNotIn("-RunLevel Highest", installer)
        self.assertNotIn("Register-ScheduledTask", installer.split("if ($Uninstall)")[0])

    def test_watch_mode_reloads_backlog_and_runs_repeated_bounded_cycles(self):
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            backlog = {"tasks": []}
            with patch.object(autopilot, "load_backlog", side_effect=[backlog, backlog]) as load_backlog, \
                 patch.object(autopilot, "run", side_effect=[0, 1]) as run, \
                 patch.object(autopilot.time, "sleep") as sleep:
                result = autopilot.watch(
                    Path("automation/backlog.json"), state_path,
                    interval_seconds=60, max_cycles=2,
                )
            self.assertEqual(result, 1)
            self.assertEqual(load_backlog.call_count, 2)
            self.assertEqual(run.call_count, 2)
            sleep.assert_called_once_with(60)

    def test_watch_mode_exits_when_runner_reports_operator_interrupt(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(autopilot, "load_backlog", return_value={"tasks": []}), \
                 patch.object(autopilot, "run", return_value=130), \
                 patch.object(autopilot.time, "sleep") as sleep:
                result = autopilot.watch(
                    Path("automation/backlog.json"), Path(folder) / "state.json",
                    interval_seconds=60, max_cycles=3,
                )
            self.assertEqual(result, 130)
            sleep.assert_not_called()

    def test_watch_mode_rejects_too_short_polling_interval(self):
        with self.assertRaisesRegex(ValueError, "at least 10 seconds"):
            autopilot.watch(
                Path("automation/backlog.json"), Path("state.json"),
                interval_seconds=5, max_cycles=1,
            )

    def test_cycle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "cycle"):
            autopilot._assert_acyclic([
                {"id": "a", "depends_on": ["b"]},
                {"id": "b", "depends_on": ["a"]},
            ])

    def test_unknown_dependency_is_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backlog.json"
            path.write_text(json.dumps({"tasks": [
                {"id": "a", "kind": "command", "depends_on": ["missing"]}
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dependencies"):
                autopilot.load_backlog(path)

    def test_only_allowlisted_commands_are_runnable(self):
        self.assertTrue(autopilot.command_is_allowed(["python", "-m", "pytest"]))
        self.assertTrue(autopilot.command_is_allowed(["git", "diff", "--check"]))
        self.assertTrue(autopilot.command_is_allowed(["python", "scripts/nexus_track_acceptance.py", "--track", "frontend"]))
        self.assertFalse(autopilot.command_is_allowed(["python", "scripts/nexus_track_acceptance.py", "--track", "unknown"]))
        self.assertFalse(autopilot.command_is_allowed(["python", "-c", "print('unsafe')"]))
        self.assertFalse(autopilot.command_is_allowed(["powershell", "-Command", "Remove-Item"]))

    def test_state_is_atomic_and_recoverable(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            state = {"version": 1, "tasks": {"job": {"status": "running", "attempts": 1}}}
            autopilot.save_state(state, path)
            loaded = autopilot.load_state(path)
            self.assertEqual(loaded["tasks"]["job"]["status"], "pending")
            self.assertIn("interrupted_at", loaded["tasks"]["job"])

    def test_interrupted_running_job_is_requeued_with_audit_history(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "state.json"
            autopilot.save_state({
                "version": 1,
                "tasks": {"job": {
                    "status": "running", "attempts": 2,
                    "history": [{"attempt": 1, "status": "failed", "exit_code": 1}],
                }},
            }, path)
            recovered = autopilot.load_state(path)
            entry = recovered["tasks"]["job"]
            self.assertEqual(entry["status"], "pending")
            self.assertEqual(entry["attempts"], 2)
            self.assertEqual(len(entry["history"]), 2)
            self.assertEqual(entry["history"][-1]["kind"], "process-interruption-recovery")
            self.assertEqual(entry["history"][-1]["attempt"], 2)
            self.assertIn("interrupted_at", entry)

    def test_task_definition_change_requeues_only_changed_task_and_preserves_history(self):
        old_task = {"id": "frontend-world-map", "kind": "agent", "prompt": "old task"}
        new_task = {"id": "frontend-world-map", "kind": "command",
                    "command": ["python", "-m", "compileall"]}
        history = [{"attempt": 2, "status": "failed", "output": "Ollama connection refused"}]
        entry = {
            "status": "failed", "attempts": 2, "history": list(history),
            "task_fingerprint": autopilot.task_definition_fingerprint(old_task),
            "exit_code": 1,
        }

        autopilot.reconcile_task_state(new_task, entry)

        self.assertEqual(entry["status"], "pending")
        self.assertEqual(entry["attempts"], 0)
        self.assertEqual(entry["history"][0], history[0])
        self.assertEqual(entry["history"][-1]["kind"], "task-definition-migration")
        self.assertEqual(entry["history"][-1]["previous_state"]["status"], "failed")
        self.assertEqual(entry["task_fingerprint"], autopilot.task_definition_fingerprint(new_task))

        migrated_fingerprint = entry["task_fingerprint"]
        autopilot.reconcile_task_state(new_task, entry)
        self.assertEqual(entry["status"], "pending")
        self.assertEqual(entry["task_fingerprint"], migrated_fingerprint)
        self.assertEqual(len(entry["history"]), 2)

    def test_explicit_legacy_state_revision_migration_is_one_time(self):
        task = {"id": "frontend-world-map", "kind": "command",
                "command": ["python", "scripts/nexus_track_acceptance.py", "--track", "frontend"],
                "state_revision": 2}
        entry = {
            "status": "failed", "attempts": 2,
            "history": [{"attempt": 1, "status": "failed", "output": "legacy agent run"}],
        }

        autopilot.reconcile_task_state(task, entry)

        self.assertEqual(entry["status"], "pending")
        self.assertEqual(entry["attempts"], 0)
        self.assertEqual(entry["history"][-1]["kind"], "task-definition-migration")
        self.assertEqual(entry["history"][-1]["previous_state"]["attempts"], 2)

        autopilot.reconcile_task_state(task, entry)
        self.assertEqual(len(entry["history"]), 2)

    def test_legacy_state_without_migration_marker_is_preserved(self):
        task = {"id": "already-verified", "kind": "command",
                "command": ["python", "-m", "compileall"]}
        entry = {"status": "succeeded", "attempts": 1, "history": []}

        autopilot.reconcile_task_state(task, entry)

        self.assertEqual(entry["status"], "succeeded")
        self.assertEqual(entry["attempts"], 1)
        self.assertTrue(entry["task_fingerprint"])

    def test_dependencies_require_success(self):
        task = {"depends_on": ["first"]}
        self.assertFalse(autopilot.dependencies_done(task, {"first": {"status": "failed"}}))
        self.assertTrue(autopilot.dependencies_done(task, {"first": {"status": "succeeded"}}))

    def test_agent_path_guard_blocks_secrets_and_parent_traversal(self):
        for unsafe in ("../outside.txt", ".env.production", "data/studio_data.db", "tokens/youtube.pickle"):
            with self.subTest(path=unsafe), self.assertRaises(ValueError):
                autopilot._safe_repo_path(Path.cwd(), unsafe)


    def test_completed_job_automatically_unlocks_next_job(self):
        import tempfile
        backlog = {"tasks": [
            {"id": "first", "kind": "command", "command": ["python", "-m", "compileall"]},
            {"id": "second", "kind": "command", "depends_on": ["first"], "command": ["python", "-m", "compileall"]},
            {"id": "approval", "kind": "approval", "depends_on": ["second"]},
        ]}
        state = {"version": 1, "tasks": {}}
        with tempfile.TemporaryDirectory() as folder, patch.object(
            autopilot, "run_command", return_value=(0, "checks passed")
        ):
            result = autopilot.run(backlog, state, max_jobs=5, workers=2,
                                   state_path=Path(folder) / "state.json")
        self.assertEqual(result, 0)
        self.assertEqual(state["tasks"]["first"]["status"], "succeeded")
        self.assertEqual(state["tasks"]["second"]["status"], "succeeded")
        self.assertEqual(state["tasks"]["approval"]["status"], "blocked")


    def test_independent_validation_tasks_run_in_parallel(self):
        import tempfile
        import threading

        backlog = {"tasks": [
            {"id": "frontend-check", "kind": "command", "command": ["python", "-m", "compileall"]},
            {"id": "backend-check", "kind": "command", "command": ["python", "-m", "compileall"]},
        ]}
        state = {"version": 1, "tasks": {}}
        barrier = threading.Barrier(2)

        def parallel_check(*_args, **_kwargs):
            barrier.wait(timeout=5)
            return 0, "parallel validation passed"

        with tempfile.TemporaryDirectory() as folder, patch.object(
            autopilot, "run_command", side_effect=parallel_check
        ):
            result = autopilot.run(
                backlog, state, max_jobs=2, workers=2,
                state_path=Path(folder) / "state.json",
            )

        self.assertEqual(result, 0)
        self.assertEqual(state["tasks"]["frontend-check"]["status"], "succeeded")
        self.assertEqual(state["tasks"]["backend-check"]["status"], "succeeded")

    def test_failed_validation_invokes_local_repair_then_retests(self):
        task = {"id": "broken-check", "title": "Broken check", "kind": "command",
                "command": ["python", "-m", "compileall"],
                "repair_write_paths": ["scripts/nexus_autopilot.py"]}
        with patch.object(autopilot, "run_command", side_effect=[(1, "syntax error"), (0, "passed")]) as command:
            with patch.object(autopilot, "run_agent", return_value=(0, "fixed source")) as agent:
                code, output = autopilot.execute_task(task, Path.cwd(), True, 60)
        self.assertEqual(code, 0)
        self.assertIn("[retest]", output)
        self.assertEqual(command.call_count, 2)
        self.assertEqual(agent.call_count, 1)

    def test_failed_validation_without_repair_scope_never_invokes_agent(self):
        task = {"id": "unscoped-check", "kind": "command",
                "command": ["python", "-m", "compileall"]}
        with patch.object(autopilot, "run_command", return_value=(1, "syntax error")):
            with patch.object(autopilot, "run_agent") as agent:
                code, output = autopilot.execute_task(task, Path.cwd(), True, 60)
        self.assertEqual(code, 1)
        self.assertIn("repair blocked", output)
        agent.assert_not_called()

    def test_failed_job_is_retried_before_queue_advances(self):
        import tempfile
        backlog = {"tasks": [
            {"id": "retry", "kind": "command", "command": ["python", "-m", "compileall"], "max_attempts": 2}
        ]}
        state = {"version": 1, "tasks": {}}
        with tempfile.TemporaryDirectory() as folder, patch.object(
            autopilot, "run_command", side_effect=[(1, "first failure"), (0, "recovered")]
        ):
            result = autopilot.run(backlog, state, max_jobs=5, workers=1,
                                   state_path=Path(folder) / "state.json")
        self.assertEqual(result, 0)
        self.assertEqual(state["tasks"]["retry"]["attempts"], 2)
        self.assertEqual(state["tasks"]["retry"]["status"], "succeeded")



    def test_keyboard_interrupt_checkpoints_running_jobs_for_resume(self):
        import tempfile
        backlog = {"tasks": [
            {"id": "long-job", "kind": "command",
             "command": ["python", "-m", "compileall"]}
        ]}
        state = {"version": 1, "tasks": {}}
        with tempfile.TemporaryDirectory() as folder, patch.object(
            autopilot, "run_command", return_value=(0, "finished")
        ), patch.object(
            autopilot.concurrent.futures, "as_completed",
            side_effect=KeyboardInterrupt,
        ):
            result = autopilot.run(
                backlog, state, max_jobs=1, workers=1,
                state_path=Path(folder) / "state.json",
            )
        entry = state["tasks"]["long-job"]
        self.assertEqual(result, 130)
        self.assertEqual(entry["status"], "pending")
        self.assertIn("interrupted_at", entry)
        self.assertEqual(entry["history"][-1]["kind"], "keyboard-interrupt-checkpoint")


    def test_powershell_launcher_treats_checkpointed_interrupt_as_normal_stop(self):
        launcher = Path(__file__).resolve().parents[1] / "scripts" / "nexus_autopilot.ps1"
        source = launcher.read_text(encoding="utf-8")
        self.assertIn("$exitCode -eq 130", source)
        self.assertIn("unfinished jobs were checkpointed and can be resumed", source.lower())
        self.assertIn("if (-not $Watch)", source)

    def test_watch_launcher_restarts_only_unexpected_nonzero_exits(self):
        launcher = Path(__file__).resolve().parents[1] / "scripts" / "nexus_autopilot.ps1"
        source = launcher.read_text(encoding="utf-8")
        self.assertIn("$exitCode -ne 0", source)
        self.assertIn("$RestartDelaySeconds", source)
        self.assertIn("$MaxRestarts", source)
        self.assertIn("Start-Sleep -Seconds $RestartDelaySeconds", source)
        self.assertIn("$exitCode -eq 130", source)
        self.assertIn("checkpointed work will be resumed", source.lower())

    def test_only_one_runner_can_hold_the_queue_lock(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            with autopilot.queue_lock(state_path):
                with self.assertRaisesRegex(RuntimeError, "holds the queue lock"):
                    with autopilot.queue_lock(state_path):
                        pass
            self.assertFalse(state_path.with_suffix(".json.lock").exists())

    def test_only_named_approval_tasks_can_be_approved(self):
        backlog = autopilot.load_backlog()
        state = {"version": 1, "tasks": {}}
        autopilot.apply_approvals(backlog, state, ["local-gpu-sampling-approval"])
        self.assertEqual(state["tasks"]["local-gpu-sampling-approval"]["status"], "succeeded")
        self.assertEqual(state["tasks"]["local-gpu-sampling-approval"]["approval_source"], "explicit CLI flag")
        with self.assertRaisesRegex(ValueError, "not an approval task"):
            autopilot.apply_approvals(backlog, state, ["frontend-world-map"])

    def test_ollama_endpoint_must_be_exact_loopback(self):
        self.assertTrue(autopilot._is_local_ollama_endpoint("http://127.0.0.1:11434/api/chat"))
        self.assertTrue(autopilot._is_local_ollama_endpoint("http://localhost:11434/api/chat"))
        self.assertFalse(autopilot._is_local_ollama_endpoint("https://127.0.0.1:11434/api/chat"))
        self.assertFalse(autopilot._is_local_ollama_endpoint("http://127.0.0.1:11434@evil.example/api/chat"))
        self.assertFalse(autopilot._is_local_ollama_endpoint("http://10.0.0.2:11434/api/chat"))


    def test_extracts_qwen_json_tool_calls_and_rejects_unknown_shapes(self):
        content = (
            'Need inspect first. {"name":"read_file","arguments":{"path":"AGENTS.md"}} '
            '```json {"name":"run_check","arguments":{"check":"python_compile"}} ``` '
            '{"name":"delete_file","arguments":{"path":"important.txt"}} '
            '{"name":"read_file","arguments":"not-an-object"}'
        )
        calls = autopilot._extract_text_tool_calls(content)
        self.assertEqual([call["function"]["name"] for call in calls],
                         ["read_file", "run_check"])
        self.assertEqual(calls[0]["function"]["arguments"], {"path": "AGENTS.md"})

    def test_run_agent_executes_text_tool_calls_and_requires_post_edit_check(self):
        class FakeResponse:
            def __init__(self, message):
                self.payload = json.dumps({"message": {"content": message}}).encode("utf-8")
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return self.payload

        responses = [
            FakeResponse('{"name":"read_file","arguments":{"path":"AGENTS.md"}}'),
            FakeResponse('{"name":"run_check","arguments":{"check":"python_compile"}}'),
            FakeResponse("Implementation complete."),
        ]
        with patch.object(autopilot.urllib.request, "urlopen", side_effect=responses):
            with patch.object(autopilot, "_ollama_tool_call",
                              side_effect=["repository guidance", "EXIT 0\\ncompile passed"]) as tool:
                code, output = autopilot.run_agent(
                    {"prompt": "Inspect the repository and validate.", "write_paths": ["tests/test_nexus_autopilot.py"]}, Path.cwd(), 60
                )
        self.assertEqual(code, 0, output)
        self.assertEqual([call.args[0] for call in tool.call_args_list],
                         ["read_file", "run_check"])
        self.assertIn("Implementation complete", output)

    def test_run_agent_continues_after_premature_final_before_validation(self):
        class FakeResponse:
            def __init__(self, message):
                self.payload = json.dumps({"message": {"content": message}}).encode("utf-8")
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return self.payload

        responses = [
            FakeResponse('{"name":"read_file","arguments":{"path":"AGENTS.md"}}'),
            FakeResponse("I have read the repository guidance and work ledger."),
            FakeResponse('{"name":"write_file","arguments":{"path":"frontend/global-intelligence.js","content":"updated"}}'),
            FakeResponse('{"name":"run_check","arguments":{"check":"frontend_index"}}'),
            FakeResponse("Implementation complete; focused check passed."),
        ]
        with patch.object(autopilot.urllib.request, "urlopen", side_effect=responses) as request:
            with patch.object(
                autopilot, "_ollama_tool_call",
                side_effect=["repository guidance", "OK: wrote frontend/global-intelligence.js", "EXIT 0\\nfrontend check passed"],
            ) as tool:
                code, output = autopilot.run_agent(
                    {"prompt": "Inspect and improve the frontend.", "write_paths": ["frontend/global-intelligence.js"]},
                    Path.cwd(), 60,
                )

        self.assertEqual(code, 0, output)
        self.assertIn("completion continuation requested 1/2", output)
        self.assertIn("Implementation complete", output)
        self.assertEqual(request.call_count, 5)
        self.assertEqual([call.args[0] for call in tool.call_args_list],
                         ["read_file", "write_file", "run_check"])

    def test_run_agent_stops_after_two_premature_completion_nudges(self):
        class FakeResponse:
            def __init__(self, message):
                self.payload = json.dumps({"message": {"content": message}}).encode("utf-8")
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return self.payload

        responses = [
            FakeResponse("I have read the instructions."),
            FakeResponse("I am done."),
            FakeResponse("Still done without running a check."),
        ]
        with patch.object(autopilot.urllib.request, "urlopen", side_effect=responses) as request:
            code, output = autopilot.run_agent(
                {"prompt": "Inspect and improve the frontend.", "write_paths": ["frontend/global-intelligence.js"]},
                Path.cwd(), 60,
            )

        self.assertEqual(code, 1)
        self.assertIn("completion continuation requested 1/2", output)
        self.assertIn("completion continuation requested 2/2", output)
        self.assertIn("Agent must run a passing check", output)
        self.assertEqual(request.call_count, 3)

    def test_retry_failed_tasks_preserves_history_and_only_requeues_failures(self):
        state = {"version": 1, "tasks": {
            "failed-job": {"status": "failed", "attempts": 2,
                           "history": [{"status": "failed", "exit_code": 1}]},
            "done-job": {"status": "succeeded", "attempts": 1,
                         "history": [{"status": "succeeded", "exit_code": 0}]},
        }}
        count = autopilot.requeue_failed_tasks(state)
        failed = state["tasks"]["failed-job"]
        self.assertEqual(count, 1)
        self.assertEqual(failed["status"], "pending")
        self.assertEqual(failed["attempts"], 0)
        self.assertEqual(len(failed["history"]), 2)
        self.assertEqual(failed["history"][0]["exit_code"], 1)
        self.assertEqual(state["tasks"]["done-job"]["status"], "succeeded")


    def test_coding_agent_never_shares_batch_with_validation_commands(self):
        import tempfile
        import threading
        import time

        backlog = {"tasks": [
            {"id": "validate", "kind": "command", "priority": 1,
             "command": ["python", "-m", "compileall"]},
            {"id": "edit", "kind": "agent", "priority": 2, "prompt": "Make a safe change."},
        ]}
        state = {"version": 1, "tasks": {}}
        active = set()
        overlap = []
        lock = threading.Lock()

        def fake_execute(task, cwd, enable_agent, timeout):
            with lock:
                active.add(task["id"])
                if "edit" in active and "validate" in active:
                    overlap.append(True)
            time.sleep(0.03)
            with lock:
                active.remove(task["id"])
            return 0, "ok"

        with tempfile.TemporaryDirectory() as folder, patch.object(
            autopilot, "execute_task", side_effect=fake_execute
        ):
            result = autopilot.run(
                backlog, state, enable_agent=True, max_jobs=2, workers=2,
                state_path=Path(folder) / "state.json",
            )

        self.assertEqual(result, 0)
        self.assertEqual(state["tasks"]["validate"]["status"], "succeeded")
        self.assertEqual(state["tasks"]["edit"]["status"], "succeeded")
        self.assertEqual(overlap, [])

class AgentWriteScopeTests(unittest.TestCase):
    def test_agent_cannot_write_outside_declared_task_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            blocked = root / "api_server.py"
            blocked.write_text("keep", encoding="utf-8")
            result = autopilot._ollama_tool_call(
                "write_file", {"path": "api_server.py", "content": "changed"},
                root, ["frontend/app.js"],
            )
            self.assertIn("outside this agent task allowlist", result)
            self.assertEqual(blocked.read_text(encoding="utf-8"), "keep")

    def test_agent_can_write_exactly_declared_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = autopilot._ollama_tool_call(
                "write_file", {"path": "frontend/app.js", "content": "updated"},
                root, ["frontend/app.js"],
            )
            self.assertTrue(result.startswith("OK: wrote"), result)
            self.assertEqual((root / "frontend/app.js").read_text(encoding="utf-8"), "updated")

    def test_agent_cannot_escape_scope_with_normalized_parent_segments(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            blocked = root / "api_server.py"
            blocked.write_text("keep", encoding="utf-8")
            result = autopilot._ollama_tool_call(
                "write_file", {"path": "frontend/../api_server.py", "content": "changed"},
                root, ["frontend"],
            )
            self.assertIn("outside this agent task allowlist", result)
            self.assertEqual(blocked.read_text(encoding="utf-8"), "keep")

    def test_agent_write_is_denied_without_declared_scope(self):
        with tempfile.TemporaryDirectory() as folder:
            result = autopilot._ollama_tool_call(
                "write_file", {"path": "frontend/app.js", "content": "no"},
                Path(folder), None,
            )
            self.assertIn("outside this agent task allowlist", result)

    def test_run_agent_requires_write_scope_before_contacting_ollama(self):
        with patch.dict("os.environ", {"NEXUS_OLLAMA_URL": "http://127.0.0.1:11434/api/chat"}):
            code, output = autopilot.run_agent(
                {"prompt": "inspect and fix", "write_paths": []}, Path.cwd(), 5
            )
        self.assertEqual(code, 2)
        self.assertIn("write_paths", output)


class LocalAgentBacklogContractTests(unittest.TestCase):
    def test_all_manifest_agent_tasks_have_prompts_and_scoped_writes(self):
        backlog = autopilot.load_backlog()
        agent_tasks = [task for task in backlog["tasks"] if task["kind"] == "agent"]
        self.assertGreaterEqual(len(agent_tasks), 4)
        for task in agent_tasks:
            with self.subTest(task=task["id"]):
                self.assertTrue(task.get("prompt", "").strip())
                self.assertTrue(task.get("write_paths"))
                self.assertTrue(all(isinstance(path, str) and path.strip()
                                    for path in task["write_paths"]))
                self.assertEqual(task.get("max_attempts"), 1)

    def test_agent_tasks_are_not_dependencies_of_hosted_l0_acceptance(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        l0_dependencies = set(tasks["l0-nexus-product-completion"]["depends_on"])
        agent_ids = {task_id for task_id, task in tasks.items() if task["kind"] == "agent"}
        self.assertTrue(agent_ids.isdisjoint(l0_dependencies))

    def test_backlog_rejects_agent_task_without_write_scope(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backlog.json"
            path.write_text(json.dumps({"tasks": [{
                "id": "unsafe-agent", "kind": "agent", "prompt": "make a change"
            }]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "write_paths"):
                autopilot.load_backlog(path)

    def test_agent_task_is_blocked_without_opt_in_and_never_contacts_ollama(self):
        task = {
            "id": "local-agent", "kind": "agent", "prompt": "safe task",
            "write_paths": ["frontend/global-intelligence.js"],
        }
        with patch.object(autopilot, "run_agent") as run_agent:
            code, output = autopilot.execute_task(task, Path.cwd(), False, 10)
        self.assertEqual(code, 125)
        self.assertIn("--enable-agent", output)
        run_agent.assert_not_called()



    def test_stale_queue_lock_is_recovered_without_touching_state(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            lock_path = state_path.with_suffix(".json.lock")
            state_path.write_text('{"version":1,"tasks":{"kept":{"status":"succeeded"}}}', encoding="utf-8")
            lock_path.write_text("25632", encoding="ascii")
            with patch.object(autopilot, "_pid_is_running", return_value=False):
                with autopilot.queue_lock(state_path):
                    self.assertTrue(lock_path.exists())
            self.assertFalse(lock_path.exists())
            self.assertIn('"kept"', state_path.read_text(encoding="utf-8"))

    def test_live_queue_lock_owner_is_never_removed(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            lock_path = state_path.with_suffix(".json.lock")
            lock_path.write_text("25632", encoding="ascii")
            with patch.object(autopilot, "_pid_is_running", return_value=True):
                with self.assertRaisesRegex(RuntimeError, "holds the queue lock"):
                    with autopilot.queue_lock(state_path):
                        pass
            self.assertEqual(lock_path.read_text(encoding="ascii"), "25632")


    def test_status_snapshot_is_read_only_and_reports_task_and_lock_health(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            lock_path = state_path.with_suffix(".json.lock")
            state_path.write_text(json.dumps({
                "version": 1,
                "updated_at": "2026-12-06T00:00:00+00:00",
                "tasks": {
                    "done": {"status": "succeeded"},
                    "active": {"status": "running"},
                    "broken": {"status": "failed"},
                    "waiting": {"status": "pending"},
                },
                "generated_tasks": [],
            }), encoding="utf-8")
            lock_path.write_text("12345", encoding="ascii")
            original_state = state_path.read_text(encoding="utf-8")
            original_lock = lock_path.read_text(encoding="ascii")
            backlog = {"tasks": [
                {"id": "done", "kind": "command", "depends_on": []},
                {"id": "active", "kind": "command", "depends_on": ["done"]},
                {"id": "broken", "kind": "command", "depends_on": []},
                {"id": "waiting", "kind": "command", "depends_on": ["done"]},
            ]}
            with patch.object(autopilot, "_pid_is_running", return_value=True):
                snapshot = autopilot.status_snapshot(backlog, state_path)
            self.assertTrue(snapshot["read_only"])
            self.assertEqual(snapshot["status_counts"], {
                "succeeded": 1, "running": 1, "failed": 1, "pending": 1,
            })
            self.assertEqual(snapshot["ready_tasks"], ["waiting"])
            self.assertEqual(snapshot["running_tasks"], ["active"])
            self.assertEqual(snapshot["failed_tasks"], ["broken"])
            self.assertEqual(snapshot["queue_lock"]["owner_pid"], 12345)
            self.assertTrue(snapshot["queue_lock"]["owner_running"])
            self.assertEqual(state_path.read_text(encoding="utf-8"), original_state)
            self.assertEqual(lock_path.read_text(encoding="ascii"), original_lock)

    def test_status_snapshot_marks_running_tasks_orphaned_without_live_lock(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            state_path.write_text(json.dumps({
                "version": 1,
                "updated_at": "2026-12-06T00:00:00+00:00",
                "tasks": {"interrupted": {"status": "running"}},
                "generated_tasks": [],
            }), encoding="utf-8")
            backlog = {"tasks": [
                {"id": "interrupted", "kind": "command", "depends_on": []},
            ]}

            snapshot = autopilot.status_snapshot(backlog, state_path)

            self.assertEqual(snapshot["process_health"], "orphaned")
            self.assertEqual(snapshot["orphaned_running_tasks"], ["interrupted"])
            self.assertEqual(snapshot["running_tasks"], ["interrupted"])
            self.assertTrue(snapshot["read_only"])
            self.assertFalse(state_path.with_suffix(".json.lock").exists())

    def test_status_snapshot_handles_missing_state_without_creating_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "missing.json"
            snapshot = autopilot.status_snapshot({
                "tasks": [{"id": "first", "kind": "command", "depends_on": []}]
            }, state_path)
            self.assertFalse(snapshot["state_exists"])
            self.assertEqual(snapshot["ready_tasks"], ["first"])
            self.assertFalse(state_path.exists())
            self.assertFalse(state_path.with_suffix(".json.lock").exists())


if __name__ == "__main__":
    unittest.main()
