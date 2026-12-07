import json
import os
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

    def test_dependencies_require_success(self):
        task = {"depends_on": ["first"]}
        self.assertFalse(autopilot.dependencies_done(task, {"first": {"status": "failed"}}))
        self.assertTrue(autopilot.dependencies_done(task, {"first": {"status": "succeeded"}}))

    def test_agent_path_guard_blocks_secrets_and_parent_traversal(self):
        for unsafe in ("../outside.txt", ".env.production", "data/studio_data.db", "tokens/youtube.pickle"):
            with self.subTest(path=unsafe), self.assertRaises(ValueError):
                autopilot._safe_repo_path(Path.cwd(), unsafe)


    def test_agent_tool_outputs_use_real_newline_separators(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "alpha.txt").write_text("a", encoding="utf-8")
            Path(folder, "beta.txt").write_text("b", encoding="utf-8")
            listing = autopilot._ollama_tool_call("list_files", {"path": "."}, Path(folder))
            self.assertEqual(listing, "alpha.txt\nbeta.txt")
            check = autopilot._ollama_tool_call("run_check", {"check": "python_compile"}, Path.cwd())
            self.assertTrue(check.startswith("EXIT 0\n"), check[:200])

    def test_agent_can_read_current_work_ledger_size(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            payload = "NEXUS-ledger\n" + ("x" * 260_000)
            Path(folder, "ledger.md").write_text(payload, encoding="utf-8")
            result = autopilot._ollama_tool_call(
                "read_file", {"path": "ledger.md"}, Path(folder)
            )
            self.assertTrue(result.startswith("NEXUS-ledger\n"))
            self.assertEqual(len(result), 30_000)
            tail_result = autopilot._ollama_tool_call(
                "read_file", {"path": "ledger.md", "tail": True}, Path(folder)
            )
            self.assertEqual(tail_result, payload[-30_000:])

    def test_agent_appends_ledger_without_replacing_existing_large_content(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            ledger = Path(folder, "docs", "DEVELOPMENT_WORK_LEDGER.md")
            ledger.parent.mkdir()
            original = "# Existing ledger\n" + ("verified history\n" * 18000)
            ledger.write_text(original, encoding="utf-8")
            entry = "## New cycle\n- Status: IMPLEMENTED_UNVERIFIED"
            result = autopilot._ollama_tool_call(
                "append_file",
                {"path": "docs/DEVELOPMENT_WORK_LEDGER.md", "content": entry},
                Path(folder),
            )
            self.assertTrue(result.startswith("OK: appended "), result)
            self.assertEqual(ledger.read_text(encoding="utf-8"), original + entry + "\n")

    def test_agent_cannot_replace_the_large_development_ledger(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            ledger = Path(folder, "docs", "DEVELOPMENT_WORK_LEDGER.md")
            ledger.parent.mkdir()
            ledger.write_text("preserve all history", encoding="utf-8")
            result = autopilot._ollama_tool_call(
                "write_file",
                {"path": "docs/DEVELOPMENT_WORK_LEDGER.md", "content": "truncated"},
                Path(folder),
            )
            self.assertIn("use append_file", result)
            self.assertEqual(ledger.read_text(encoding="utf-8"), "preserve all history")

    def test_agent_append_tool_rejects_paths_outside_the_ledger(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            result = autopilot._ollama_tool_call(
                "append_file", {"path": "README.md", "content": "unsafe"}, Path(folder)
            )
            self.assertIn("restricted", result)

    def test_agent_turn_limit_is_bounded_and_exceeds_previous_limit(self):
        self.assertEqual(autopilot.MAX_AGENT_TURNS, 48)

    def test_agent_write_file_accepts_multiline_utf8_content(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            expected = "NEXUS 자동화\n다음 작업\n"
            result = autopilot._ollama_tool_call(
                "write_file", {"path": "notes.txt", "content": expected}, Path(folder)
            )
            self.assertTrue(result.startswith("OK: wrote "), result)
            self.assertEqual((Path(folder) / "notes.txt").read_text(encoding="utf-8"), expected)

    def test_recurring_agent_is_unlocked_after_l1_quality_not_l0(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        agent = tasks["continuous-engineering-agent"]
        self.assertEqual(agent["depends_on"], ["l1-quality-track"])
        self.assertLess(agent["priority"], tasks["l2-process-integration"]["priority"])
        self.assertIn("integration-regression", tasks["l0-nexus-product-completion"]["depends_on"])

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
                "command": ["python", "-m", "compileall"]}
        with patch.object(autopilot, "run_command", side_effect=[(1, "syntax error"), (0, "passed")]) as command:
            with patch.object(autopilot, "run_agent", return_value=(0, "fixed source")) as agent:
                code, output = autopilot.execute_task(task, Path.cwd(), True, 60)
        self.assertEqual(code, 0)
        self.assertIn("[retest]", output)
        self.assertEqual(command.call_count, 2)
        self.assertEqual(agent.call_count, 1)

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
        self.assertIn("$LASTEXITCODE -eq 130", source)
        self.assertIn("unfinished jobs were checkpointed and can be resumed", source.lower())
        self.assertIn("$LASTEXITCODE -ne 0", source)

    def test_process_liveness_detects_current_and_missing_processes(self):
        self.assertTrue(autopilot._process_is_alive(os.getpid()))
        self.assertFalse(autopilot._process_is_alive(2147483647))

    @unittest.skipUnless(os.name == "nt", "Windows API stale-lock recovery")
    def test_queue_lock_recovers_stale_windows_process_id(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            state_path = Path(folder) / "state.json"
            lock_path = state_path.with_suffix(".json.lock")
            lock_path.write_text("2147483647", encoding="ascii")
            with autopilot.queue_lock(state_path):
                self.assertTrue(lock_path.exists())
            self.assertFalse(lock_path.exists())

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
            '{"name":"append_file","arguments":{"path":"docs/DEVELOPMENT_WORK_LEDGER.md","content":"entry"}} '
            '{"name":"delete_file","arguments":{"path":"important.txt"}} '
            '{"name":"read_file","arguments":"not-an-object"}'
        )
        calls = autopilot._extract_text_tool_calls(content)
        self.assertEqual([call["function"]["name"] for call in calls],
                         ["read_file", "run_check", "append_file"])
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
                    {"prompt": "Inspect the repository and validate."}, Path.cwd(), 60
                )
        self.assertEqual(code, 0, output)
        self.assertEqual([call.args[0] for call in tool.call_args_list],
                         ["read_file", "run_check"])
        self.assertIn("Implementation complete", output)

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


    def test_backlog_has_recurring_agent_after_l1_quality_gate(self):
        tasks = {task["id"]: task for task in autopilot.load_backlog()["tasks"]}
        agent = tasks["continuous-engineering-agent"]
        self.assertEqual(agent["kind"], "agent")
        self.assertEqual(agent["depends_on"], ["l1-quality-track"])
        self.assertLess(agent["priority"], tasks["l2-process-integration"]["priority"])
        self.assertEqual(agent["max_attempts"], 1)
        self.assertIn("docs/DEVELOPMENT_WORK_LEDGER.md", agent["prompt"])
        self.assertIn("python_tests", agent["prompt"])
        self.assertIn("frontend_index", agent["prompt"])

    def test_repeat_agent_task_suppresses_same_no_safe_work_until_backlog_changes(self):
        backlog = {"tasks": [{"id": "agent", "kind": "agent", "prompt": "v1"}]}
        digest = autopilot._backlog_digest(backlog)
        state = {"version": 1, "tasks": {"agent": {
            "status": "blocked", "attempts": 1,
            "history": [{"status": "blocked", "kind": "no-safe-work", "backlog_digest": digest}],
        }}}
        self.assertEqual(autopilot.repeat_agent_task(backlog, state, "agent"), 0)
        self.assertEqual(state["tasks"]["agent"]["status"], "blocked")
        backlog["tasks"][0]["prompt"] = "v2"
        self.assertEqual(autopilot.repeat_agent_task(backlog, state, "agent"), 1)
        self.assertEqual(state["tasks"]["agent"]["status"], "pending")

    def test_no_edit_agent_cycle_runs_required_checks_and_returns_blocked(self):
        class FakeResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return json.dumps({"message": {"content": "No safe implementation item remains."}}).encode("utf-8")

        with patch.object(autopilot.urllib.request, "urlopen", return_value=FakeResponse()):
            with patch.object(
                autopilot, "_ollama_tool_call",
                side_effect=["EXIT 0\\npython tests passed", "EXIT 0\\nfrontend syntax passed"],
            ) as tool:
                code, output = autopilot.run_agent(
                    {"prompt": "Inspect and make one safe increment.",
                     "required_checks": ["python_tests", "frontend_index"]},
                    Path.cwd(), 60,
                )
        self.assertEqual(code, 125, output)
        self.assertIn("NO_SAFE_WORK:", output)
        self.assertEqual([call.args[1]["check"] for call in tool.call_args_list],
                         ["frontend_index", "python_tests"])

    def test_repeat_agent_task_requeues_named_agent_and_preserves_history(self):
        backlog = {"tasks": [{"id": "cycle", "kind": "agent"}]}
        state = {"tasks": {"cycle": {"status": "succeeded", "attempts": 1,
                                     "history": [{"status": "succeeded"}]}}}
        count = autopilot.repeat_agent_task(backlog, state, "cycle")
        self.assertEqual(count, 1)
        self.assertEqual(state["tasks"]["cycle"]["status"], "pending")
        self.assertEqual(state["tasks"]["cycle"]["attempts"], 0)
        self.assertEqual(len(state["tasks"]["cycle"]["history"]), 2)


    def test_source_head_change_invalidates_only_non_approval_results(self):
        backlog = {"tasks": [
            {"id": "build", "kind": "command"},
            {"id": "approval", "kind": "approval"},
        ]}
        state = {"source_head": "old", "tasks": {
            "build": {"status": "succeeded", "attempts": 1, "history": [{"status": "succeeded"}]},
            "approval": {"status": "succeeded", "attempts": 1, "history": [{"status": "succeeded"}]},
        }}
        changed = autopilot.reset_state_for_source(state, backlog, "new")
        self.assertTrue(changed)
        self.assertEqual(state["tasks"]["build"]["status"], "pending")
        self.assertEqual(state["tasks"]["build"]["attempts"], 0)
        self.assertEqual(state["tasks"]["approval"]["status"], "succeeded")
        self.assertEqual(state["source_head"], "new")
        self.assertFalse(autopilot.reset_state_for_source(state, backlog, "new"))


    def test_run_agent_requires_every_declared_post_edit_check(self):
        class FakeResponse:
            def __init__(self, message):
                self.payload = json.dumps({"message": {"content": message}}).encode("utf-8")
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return self.payload

        responses = [
            FakeResponse('{"name":"run_check","arguments":{"check":"python_tests"}}'),
            FakeResponse('{"name":"run_check","arguments":{"check":"frontend_index"}}'),
            FakeResponse("Cycle checks complete."),
        ]
        with patch.object(autopilot.urllib.request, "urlopen", side_effect=responses):
            with patch.object(autopilot, "_ollama_tool_call",
                              side_effect=["EXIT 0\\npython tests passed", "EXIT 0\\nfrontend syntax passed"]) as tool:
                code, output = autopilot.run_agent(
                    {"prompt": "Validate both required checks.", "required_checks": ["python_tests", "frontend_index"]},
                    Path.cwd(), 60
                )
        self.assertEqual(code, 0, output)
        self.assertEqual([call.args[1]["check"] for call in tool.call_args_list],
                         ["python_tests", "frontend_index"])


    def test_supervisor_treats_no_safe_work_as_idle_success(self):
        supervisor = Path(__file__).resolve().parents[1] / "scripts" / "run_nexus_autopilot_cycle.ps1"
        source = supervisor.read_text(encoding="utf-8")
        self.assertIn('$lastAgentAttempt.kind -eq "no-safe-work"', source)
        self.assertIn('IDLE: no unblocked implementation item remains', source)
        self.assertIn('waiting for backlog or source-head change', source)

    def test_supervisor_requeues_failed_backlog_jobs_each_cycle(self):
        supervisor = Path(__file__).resolve().parents[1] / "scripts" / "run_nexus_autopilot_cycle.ps1"
        source = supervisor.read_text(encoding="utf-8")
        self.assertIn('"--retry-failed"', source)

    def test_supervisor_forces_utf8_for_windows_python_processes(self):
        supervisor = Path(__file__).resolve().parents[1] / "scripts" / "run_nexus_autopilot_cycle.ps1"
        source = supervisor.read_text(encoding="utf-8")
        self.assertIn("$env:PYTHONUTF8 = '1'", source)
        self.assertIn("$env:PYTHONIOENCODING = 'utf-8'", source)

    def test_supervisor_rechecks_pr_base_before_push(self):
        supervisor = Path(__file__).resolve().parents[1] / "scripts" / "run_nexus_autopilot_cycle.ps1"
        source = supervisor.read_text(encoding="utf-8")
        self.assertEqual(source.count('"state,isDraft,mergedAt,headRefName,headRefOid,baseRefName"'), 2)
        self.assertIn('$prAfter.baseRefName -ne "integration/nexus-safe-stack-20261206"', source)
        self.assertEqual(source.count("finally {"), 1)
        self.assertTrue(source.rstrip().endswith("}"))
        self.assertIn('"NEXUS validation"', source)
        self.assertIn("ConvertFrom-Json -InputObject $json", source)
        self.assertIn("$matchedRun = $null", source)
        self.assertIn("foreach ($run in $runs)", source)

    def test_local_autopilot_scheduler_repeats_every_minute(self):
        installer = Path(__file__).resolve().parents[1] / "scripts" / "install_nexus_autopilot_task.ps1"
        source = installer.read_text(encoding="utf-8")
        self.assertIn("New-TimeSpan -Minutes 1", source)
        self.assertNotIn("New-TimeSpan -Minutes 30", source)

    def test_local_autopilot_state_and_logs_are_gitignored(self):
        ignore = (Path(__file__).resolve().parents[1] / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".nexus-autopilot/", ignore.splitlines())

if __name__ == "__main__":
    unittest.main()
