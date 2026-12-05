import json
import subprocess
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


    def test_isolated_agent_tasks_require_a_safe_explicit_write_set(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backlog.json"
            path.write_text(json.dumps({"tasks": [{
                "id": "isolated-agent", "kind": "agent",
                "isolated_worktree": True, "prompt": "Implement safely."
            }]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "write_set"):
                autopilot.load_backlog(path)

            path.write_text(json.dumps({"tasks": [{
                "id": "isolated-agent", "kind": "agent",
                "isolated_worktree": True, "write_set": ["../outside.py"],
                "prompt": "Implement safely."
            }]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unsafe"):
                autopilot.load_backlog(path)

    def test_isolated_agent_worktree_identity_rejects_windows_reserved_names_and_long_ids(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backlog.json"
            for task_id, expected in (("CON", "reserved on Windows"), ("x" * 81, "exceeds 80")):
                path.write_text(json.dumps({"tasks": [{
                    "id": task_id, "kind": "agent", "isolated_worktree": True,
                    "write_set": ["src/task.py"], "prompt": "Safe task."
                }]}), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected):
                    autopilot.load_backlog(path)

    def test_isolated_agent_task_ids_cannot_collapse_to_same_worktree_identity(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "backlog.json"
            path.write_text(json.dumps({"tasks": [
                {"id": "frontend_agent", "kind": "agent", "isolated_worktree": True,
                 "write_set": ["frontend/one.py"], "prompt": "First task."},
                {"id": "frontend-agent", "kind": "agent", "isolated_worktree": True,
                 "write_set": ["backend/two.py"], "prompt": "Second task."},
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "same worktree identity"):
                autopilot.load_backlog(path)

    def test_isolated_agent_write_tool_enforces_declared_write_set(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            allowed = autopilot._ollama_tool_call(
                "write_file", {"path": "src/allowed.py", "content": "value = 1\n"},
                root, write_allowlist={"src/allowed.py"},
            )
            denied = autopilot._ollama_tool_call(
                "write_file", {"path": "src/other.py", "content": "value = 2\n"},
                root, write_allowlist={"src/allowed.py"},
            )
            self.assertTrue(allowed.startswith("OK: wrote"))
            self.assertIn("outside this isolated task", denied)
            self.assertTrue((root / "src" / "allowed.py").is_file())
            self.assertFalse((root / "src" / "other.py").exists())

    def test_ready_isolated_agents_parallelize_only_disjoint_write_sets(self):
        tasks = [
            {"id": "frontend", "kind": "agent", "isolated_worktree": True,
             "write_set": ["frontend"]},
            {"id": "frontend-child", "kind": "agent", "isolated_worktree": True,
             "write_set": ["frontend/app.js"]},
            {"id": "backend", "kind": "agent", "isolated_worktree": True,
             "write_set": ["api/routes.py"]},
        ]
        batch = autopilot.select_ready_batch(tasks, workers=2)
        self.assertEqual([task["id"] for task in batch], ["frontend", "backend"])

    def test_parallel_isolated_agents_receive_distinct_persistent_git_worktrees(self):
        import tempfile
        import threading

        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder) / "repo"
            repo.mkdir()
            def git(*args):
                return subprocess.run(
                    ["git", *args], cwd=repo, check=True, text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                ).stdout.strip()

            git("init", "-q")
            git("config", "user.name", "NEXUS Test")
            git("config", "user.email", "nexus-test@example.invalid")
            (repo / "README.md").write_text("base\n", encoding="utf-8")
            git("add", "README.md")
            git("commit", "-m", "test base")

            backlog = {"tasks": [
                {"id": "frontend-agent", "kind": "agent", "priority": 1,
                 "isolated_worktree": True, "write_set": ["frontend/app.js"],
                 "prompt": "Implement frontend safely."},
                {"id": "backend-agent", "kind": "agent", "priority": 2,
                 "isolated_worktree": True, "write_set": ["api/routes.py"],
                 "prompt": "Implement backend safely."},
            ]}
            state = {"version": 1, "tasks": {}}
            barrier = threading.Barrier(2)
            observed = []
            observed_lock = threading.Lock()

            def fake_execute(task, cwd, enable_agent, timeout):
                barrier.wait(timeout=10)
                with observed_lock:
                    observed.append((task["id"], cwd))
                return 0, "isolated execution passed"

            with patch.object(autopilot, "ROOT", repo), patch.object(
                autopilot, "execute_task", side_effect=fake_execute
            ):
                result = autopilot.run(
                    backlog, state, enable_agent=True, max_jobs=2, workers=2,
                    state_path=Path(folder) / "autopilot-state.json",
                )

            self.assertEqual(result, 0)
            self.assertEqual(state["tasks"]["frontend-agent"]["status"], "succeeded")
            self.assertEqual(state["tasks"]["backend-agent"]["status"], "succeeded")
            self.assertEqual(len({str(cwd) for _, cwd in observed}), 2)
            for task_id, cwd in observed:
                self.assertTrue(cwd.is_dir())
                self.assertEqual(git_from(cwd, "branch", "--show-current"),
                                 f"nexus/autopilot/{task_id}")
            self.assertTrue(state["tasks"]["frontend-agent"]["worktree"]["path"])
            self.assertTrue(state["tasks"]["backend-agent"]["worktree"]["path"])



def git_from(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    ).stdout.strip()


if __name__ == "__main__":
    unittest.main()
