#!/usr/bin/env python3
"""Resumable, dependency-aware NEXUS job runner.

Validation commands are manifest-allowlisted. Code-editing jobs are opt-in and
use the repository-approved local Ollama/Qwen tool loop only.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import datetime as dt
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKLOG = ROOT / "automation" / "backlog.json"
STATE_DIR = ROOT / ".nexus-autopilot"
STATE_FILE = STATE_DIR / "state.json"
ALLOWED_COMMANDS = {
    ("python", "-m", "pytest"),
    ("python", "-m", "unittest"),
    ("python", "-m", "compileall"),
    ("git", "diff", "--check"),
    ("npm", "run", "test"),
    ("npm", "run", "lint"),
    ("npm", "run", "build"),
}


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def load_backlog(path: Path = BACKLOG) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("backlog must contain a non-empty tasks array")
    ids = [t.get("id") for t in tasks]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("task IDs must be unique non-empty strings")
    known = set(ids)
    for task in tasks:
        deps = task.get("depends_on", [])
        if not isinstance(deps, list) or any(d not in known for d in deps):
            raise ValueError(f"invalid dependencies for task {task['id']}")
        if task.get("kind") not in {"agent", "command", "approval"}:
            raise ValueError(f"unsupported task kind: {task.get('kind')}")
        if task.get("kind") == "agent":
            write_paths = task.get("write_paths")
            if not isinstance(task.get("prompt"), str) or not task["prompt"].strip():
                raise ValueError(f"agent task {task['id']} must declare a non-empty prompt")
            if not isinstance(write_paths, list) or not write_paths or any(
                not isinstance(item, str) or not item.strip() for item in write_paths
            ):
                raise ValueError(f"agent task {task['id']} must declare non-empty write_paths")
        if int(task.get("max_attempts", 2)) < 1:
            raise ValueError("max_attempts must be positive")
        repair_paths = task.get("auto_repair_write_paths")
        if repair_paths is not None and (
            task.get("kind") != "command"
            or not isinstance(repair_paths, list) or not repair_paths
            or any(not isinstance(item, str) or not item.strip() for item in repair_paths)
        ):
            raise ValueError(f"invalid auto-repair write allowlist for task {task['id']}")
    _assert_acyclic(tasks)
    return data


def _build_auto_repair_task(target: dict[str, Any]) -> dict[str, Any]:
    """Return the only supported generated-task shape for an opted-in check."""
    target_id = target["id"]
    generated_id = f"auto-repair-{target_id}"
    dependencies = [dep for dep in target.get("depends_on", []) if dep != generated_id]
    paths = target.get("auto_repair_write_paths")
    if not isinstance(paths, list) or not paths:
        raise ValueError(f"task {target_id} has no auto-repair write allowlist")
    return {
        "id": generated_id,
        "kind": "agent",
        "depends_on": dependencies,
        "priority": max(1, int(target.get("priority", 100)) - 1),
        "max_attempts": 1,
        "write_paths": list(paths),
        "prompt": (
            "Repair one failed NEXUS acceptance task. Read AGENTS.md, "
            "docs/DEVELOPMENT_OPERATING_PROCESS.md and docs/DEVELOPMENT_WORK_LEDGER.md first. "
            "Inspect the exact failure, make the smallest safe correction only within the "
            "declared write_paths, add or update a focused regression test, and run the "
            "appropriate predefined check after the final edit. Do not weaken tests, "
            "remove approval gates, use paid or hosted services, publish, or deploy. "
            f"Failed task: {target_id}\\nCommand: {target.get('command', [])}"
        ),
    }


def merge_generated_tasks(backlog: dict[str, Any], state: dict[str, Any]) -> int:
    """Restore only deterministic, manifest-authorized repair tasks from durable state."""
    tasks = backlog["tasks"]
    by_id = {task["id"]: task for task in tasks}
    added = 0
    for generated in state.get("generated_tasks", []):
        if not isinstance(generated, dict) or not isinstance(generated.get("task"), dict):
            raise ValueError("invalid generated task record in autopilot state")
        target_id = generated.get("target_task_id")
        target = by_id.get(target_id)
        if target is None:
            raise ValueError(f"generated task references unknown target: {target_id}")
        expected = _build_auto_repair_task(target)
        task = generated["task"]
        if task != expected:
            raise ValueError(f"generated repair task does not match manifest policy: {target_id}")
        if task["id"] not in by_id:
            tasks.append(task)
            by_id[task["id"]] = task
            added += 1
        deps = target.setdefault("depends_on", [])
        if task["id"] not in deps:
            deps.append(task["id"])
    _assert_acyclic(tasks)
    return added


def expand_failed_tasks(backlog: dict[str, Any], state: dict[str, Any]) -> int:
    """Create one bounded local-agent repair task for explicitly opted-in failed checks."""
    existing = {
        record.get("target_task_id")
        for record in state.setdefault("generated_tasks", [])
        if isinstance(record, dict)
    }
    created = 0
    for task in list(backlog["tasks"]):
        entry = state.setdefault("tasks", {}).get(task["id"], {})
        paths = task.get("auto_repair_write_paths")
        if (task.get("kind") != "command" or entry.get("status") != "failed"
                or not isinstance(paths, list) or not paths
                or task["id"] in existing):
            continue
        generated = _build_auto_repair_task(task)
        state["generated_tasks"].append({
            "target_task_id": task["id"], "task": generated, "created_at": now(),
        })
        existing.add(task["id"])
        created += 1
    if created:
        merge_generated_tasks(backlog, state)
    return created


def _assert_acyclic(tasks: list[dict[str, Any]]) -> None:
    graph = {t["id"]: set(t.get("depends_on", [])) for t in tasks}
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            raise ValueError(f"dependency cycle includes {node}")
        if node in visited:
            return
        visiting.add(node)
        for dep in graph[node]:
            visit(dep)
        visiting.remove(node)
        visited.add(node)

    for node in graph:
        visit(node)


def load_state(path: Path = STATE_FILE) -> dict[str, Any]:
    if not path.exists():
        return {"version": 1, "updated_at": now(), "tasks": {}, "generated_tasks": []}
    state = json.loads(path.read_text(encoding="utf-8"))
    if (state.get("version") != 1 or not isinstance(state.get("tasks"), dict)
            or not isinstance(state.get("generated_tasks", []), list)):
        raise ValueError("unsupported or corrupt autopilot state")
    state.setdefault("generated_tasks", [])
    # A process interruption must not strand a claimed job forever.
    # Preserve the interrupted attempt in history before making it schedulable.
    for task_id, item in state["tasks"].items():
        if item.get("status") != "running":
            continue
        interrupted_at = now()
        attempt = int(item.get("attempts", 0))
        item.update(status="pending", interrupted_at=interrupted_at)
        item.setdefault("history", []).append({
            "attempt": attempt,
            "status": "pending",
            "kind": "process-interruption-recovery",
            "at": interrupted_at,
        })
    return state


def save_state(state: dict[str, Any], path: Path = STATE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = now()
    fd, tmp_name = tempfile.mkstemp(prefix="state-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(state, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def command_is_allowed(command: list[str]) -> bool:
    if len(command) < 3:
        return False
    if tuple(command[:3]) in ALLOWED_COMMANDS:
        return True
    return (
        len(command) == 4
        and command[0] in {"python", "python3"}
        and command[1] == "scripts/nexus_track_acceptance.py"
        and command[2] == "--track"
        and command[3] in {
            "frontend", "localization", "backend", "trends", "analytics", "oauth",
            "publishing", "tts", "studio", "automation", "throughput",
            "quality-preflight", "quality", "l2", "l3", "l0",
        }
    )


def run_command(command: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    if not command_is_allowed(command):
        return 126, f"refused command outside allowlist: {shlex.join(command)}"
    result = subprocess.run(
        command, cwd=cwd, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=timeout, check=False,
    )
    return result.returncode, result.stdout[-16000:]


def _safe_repo_path(cwd: Path, relative: str) -> Path:
    candidate = (cwd / relative).resolve()
    root = cwd.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("path escapes repository")
    parts = Path(relative).parts
    forbidden = {".git", ".nexus-autopilot", "node_modules", ".venv", "venv", "data", "tokens", "backups", "uploads"}
    if any(part in forbidden for part in parts):
        raise ValueError("path is inside a protected directory")
    lowered = relative.lower()
    if any(token in lowered for token in (".env", "secret", "credential", "token", "private_key", ".pickle", ".pkl", ".db", ".sqlite", ".pem", ".key", ".p12", ".pfx")):
        raise ValueError("sensitive paths cannot be accessed by the local agent")
    return candidate


def _ollama_tool_call(name: str, args: dict[str, Any], cwd: Path, write_paths: list[str] | None = None) -> str:
    try:
        if name == "list_files":
            rel = str(args.get("path", "."))
            folder = _safe_repo_path(cwd, rel)
            if not folder.is_dir():
                return "ERROR: directory not found"
            entries = []
            for item in sorted(folder.iterdir()):
                if item.name in {".git", ".nexus-autopilot", ".venv", "venv", "node_modules", "__pycache__"}:
                    continue
                entries.append(item.name + ("/" if item.is_dir() else ""))
            return "\\n".join(entries[:250])
        if name == "read_file":
            path = _safe_repo_path(cwd, str(args["path"]))
            if not path.is_file():
                return "ERROR: file not found"
            if path.stat().st_size > 250_000:
                return "ERROR: file exceeds 250 KB limit"
            return path.read_text(encoding="utf-8")[:30000]
        if name == "write_file":
            relative = str(args["path"])
            path = _safe_repo_path(cwd, relative)
            normalized = path.relative_to(cwd.resolve()).as_posix()
            if not write_paths or not any(
                normalized == allowed or normalized.startswith(allowed.rstrip("/") + "/")
                for allowed in write_paths
            ):
                return "ERROR: write path is outside this agent task allowlist"
            content = args.get("content")
            if not isinstance(content, str) or len(content.encode("utf-8")) > 250_000:
                return "ERROR: content must be text no larger than 250 KB"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
            return f"OK: wrote {path.relative_to(cwd)} ({len(content)} characters)"
        if name == "run_check":
            checks = {
                "python_tests": ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
                "python_compile": ["python", "-m", "compileall", "-q", "scripts"],
                "git_diff_check": ["git", "diff", "--check"],
                "frontend_index": ["node", "--check", "frontend/global-intelligence.js"],
            }
            check = str(args.get("check", ""))
            command = checks.get(check)
            if not command:
                return "ERROR: unknown check name"
            result = subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=900, check=False)
            return f"EXIT {result.returncode}\\n{result.stdout[-12000:]}"
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"
    return "ERROR: unsupported tool"



def _extract_text_tool_calls(content: str) -> list[dict[str, Any]]:
    """Extract Qwen's JSON-in-content tool calls without interpreting arbitrary text."""
    decoder = json.JSONDecoder()
    allowed = {"list_files", "read_file", "write_file", "run_check"}
    calls: list[dict[str, Any]] = []
    cursor = 0
    while cursor < len(content):
        start = content.find("{", cursor)
        if start < 0:
            break
        try:
            value, end = decoder.raw_decode(content, start)
        except json.JSONDecodeError:
            cursor = start + 1
            continue
        cursor = end
        if not isinstance(value, dict):
            continue
        name = value.get("name")
        arguments = value.get("arguments")
        if isinstance(name, str) and name in allowed and isinstance(arguments, dict):
            calls.append({"function": {"name": name, "arguments": arguments}})
    return calls


def _is_local_ollama_endpoint(endpoint: str) -> bool:
    try:
        parsed = urlsplit(endpoint)
        return (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}
                and parsed.port == 11434 and parsed.path == "/api/chat"
                and parsed.username is None and parsed.password is None)
    except ValueError:
        return False


def run_agent(task: dict[str, Any], cwd: Path, timeout: int) -> tuple[int, str]:
    """Run a local Ollama/Qwen tool-using coding loop; never calls a hosted LLM."""
    model = os.environ.get("NEXUS_AUTOPILOT_MODEL", "qwen2.5-coder:7b")
    endpoint = os.environ.get("NEXUS_OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
    if not _is_local_ollama_endpoint(endpoint):
        return 126, "refused non-loopback or nonstandard Ollama endpoint"
    prompt = task.get("prompt", "").strip()
    if not prompt:
        return 2, "agent task has no prompt"
    write_paths = task.get("write_paths")
    if not isinstance(write_paths, list) or not write_paths or any(
        not isinstance(item, str) or not item.strip() for item in write_paths
    ):
        return 2, "agent task must declare a non-empty write_paths allowlist"
    tool_defs = [
        {"type": "function", "function": {"name": "list_files", "description": "List repository files in a relative directory.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {"name": "read_file", "description": "Read a UTF-8 repository file (max 250 KB).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {"name": "write_file", "description": "Create or replace a UTF-8 repository file only within this task write_paths allowlist. Deletion and protected paths are unavailable.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
        {"type": "function", "function": {"name": "run_check", "description": "Run one predefined safe repository check.", "parameters": {"type": "object", "properties": {"check": {"type": "string", "enum": ["python_tests", "python_compile", "git_diff_check", "frontend_index"]}}, "required": ["check"]}}},
    ]
    prior = task.get("_previous_attempts", [])
    prior_text = json.dumps(prior, ensure_ascii=False)[-10000:] if prior else "None"
    messages = [
        {"role": "system", "content": (
            "You are the local NEXUS repository coding agent. Read AGENTS.md, "
            "docs/DEVELOPMENT_OPERATING_PROCESS.md and docs/DEVELOPMENT_WORK_LEDGER.md first. "
            "Do not use Codex, Claude, hosted model APIs, paid services, secrets, production, "
            "live Supabase writes, deployments, publishing, git reset/clean/stash/checkout, "
            "or destructive commands. Do not repeat VERIFIED ledger items. Inspect before "
            "editing; make small complete changes, add regression tests, run relevant checks. "
            "Use only the provided repository tools. Never claim a check passed unless its "
            "tool result shows exit 0. If blocked by approval/device/provider, explain and stop. "
            "If native tool_calls are unavailable, emit exactly one JSON object in message content "
            "with keys name and arguments, using only list_files/read_file/write_file/run_check; "
            "do not wrap it in markdown or invent tool names."
        )},
        {"role": "user", "content": prompt + "\\n\\nPrevious failed attempts (diagnose and avoid repeating the same failure):\\n" + prior_text},
    ]
    deadline = time.monotonic() + timeout
    transcript: list[str] = []
    verified_check = False
    changes_since_check = False
    completion_nudges = 0
    for _ in range(24):
        if time.monotonic() >= deadline:
            return 124, "local Ollama agent exceeded its time budget"
        payload = json.dumps({"model": model, "messages": messages, "tools": tool_defs,
                              "stream": False, "options": {"temperature": 0.1}}).encode()
        request = urllib.request.Request(endpoint, data=payload,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=min(120, max(1, int(deadline-time.monotonic())))) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            return 125, f"local Ollama unavailable at {endpoint}: {exc}"
        except Exception as exc:
            return 1, f"Ollama request failed: {type(exc).__name__}: {exc}"
        message = result.get("message", {})
        messages.append(message)
        tool_calls = message.get("tool_calls", [])
        if not isinstance(tool_calls, list) or not tool_calls:
            tool_calls = _extract_text_tool_calls(str(message.get("content", "")))
        if not tool_calls:
            final = message.get("content", "")
            transcript.append(final)
            if not final:
                return 1, "Local agent returned an empty final response.\\n" + "\\n".join(transcript)[-16000:]
            if not verified_check or changes_since_check:
                if completion_nudges < 2:
                    completion_nudges += 1
                    messages.append({
                        "role": "user",
                        "content": (
                            "Your previous response ended before this task met its completion contract. "
                            "Continue the task now using only the provided repository tools. Do not repeat "
                            "the repository-guidance reads already completed. Inspect the task-specific "
                            "implementation, make a minimal scoped change if a concrete gap exists, and run "
                            "the required predefined check or checks after the final edit. If you already "
                            "edited files, run the appropriate check now. Do not claim completion unless "
                            "the tool result shows EXIT 0."
                        ),
                    })
                    transcript.append(f"[completion continuation requested {completion_nudges}/2]")
                    continue
                return 1, "Agent must run a passing check after its last file edit before the job can complete.\\n" + "\\n".join(transcript)[-16000:]
            return 0, "\\n".join(transcript)[-16000:]
        for call in tool_calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            args = fn.get("arguments", {})
            if not isinstance(args, dict):
                args = {}
            output = _ollama_tool_call(name, args, cwd, task.get("write_paths"))
            if name == "write_file" and output.startswith("OK: wrote "):
                changes_since_check = True
            if name == "run_check" and output.startswith("EXIT 0"):
                verified_check = True
                changes_since_check = False
            transcript.append(f"{name}: {output[:2000]}")
            messages.append({"role": "tool", "name": name, "content": output})
    return 1, "local Ollama agent reached the 24-turn tool-call limit\\n" + "\\n".join(transcript)[-12000:]


def apply_approvals(backlog: dict[str, Any], state: dict[str, Any],
                    task_ids: list[str]) -> None:
    task_by_id = {task["id"]: task for task in backlog["tasks"]}
    for task_id in task_ids:
        task = task_by_id.get(task_id)
        if task is None or task.get("kind") != "approval":
            raise ValueError(f"approval ID is not an approval task in the backlog: {task_id}")
        entry = state.setdefault("tasks", {}).setdefault(
            task_id, {"status": "pending", "attempts": 0, "history": []}
        )
        if entry.get("status") != "succeeded":
            entry.update(status="succeeded", approved_at=now(), approval_source="explicit CLI flag")
            entry.setdefault("history", []).append({
                "status": "succeeded", "kind": "explicit-owner-approval", "at": now()
            })


def dependencies_done(task: dict[str, Any], states: dict[str, Any]) -> bool:
    return all(states.get(dep, {}).get("status") == "succeeded"
               for dep in task.get("depends_on", []))


def execute_task(task: dict[str, Any], cwd: Path, enable_agent: bool,
                 timeout: int) -> tuple[int, str]:
    kind = task["kind"]
    if kind == "approval":
        return 125, "blocked: explicit user approval required"
    if kind == "agent":
        if not enable_agent:
            return 125, "blocked: code-editing agent requires --enable-agent"
        return run_agent(task, cwd, timeout)
    code, output = run_command(task.get("command", []), cwd, timeout)
    if code != 0 and enable_agent:
        repair_paths = task.get("repair_write_paths") or task.get("write_paths")
        if not isinstance(repair_paths, list) or not repair_paths or any(
            not isinstance(item, str) or not item.strip() for item in repair_paths
        ):
            return code, output + "\\n[repair blocked] task has no explicit repair_write_paths allowlist"
        repair_task = {
            "kind": "agent",
            "write_paths": repair_paths,
            "prompt": (
                "A declared NEXUS validation job failed. Diagnose the root cause, "
                "make the smallest safe correction only within the declared write_paths, "
                "and run a passing predefined check after the final edit. "
                "Do not weaken tests or repository guardrails.\\n"
                f"Failed job: {task.get('id')} / {task.get('title', '')}\\n"
                f"Command: {task.get('command', [])}\\n"
                f"Exit code: {code}\\nOutput:\\n{output[-10000:]}"
            ),
        }
        repair_code, repair_output = run_agent(repair_task, cwd, timeout)
        if repair_code != 0:
            return repair_code, output + "\\n[repair attempt]\\n" + repair_output
        retry_code, retry_output = run_command(task.get("command", []), cwd, timeout)
        return retry_code, output + "\\n[repair applied]\\n" + repair_output + "\\n[retest]\\n" + retry_output
    return code, output



def requeue_failed_tasks(state: dict[str, Any]) -> int:
    """Explicitly requeue failed tasks while retaining every prior attempt record."""
    count = 0
    for task_id, entry in state.setdefault("tasks", {}).items():
        if entry.get("status") != "failed":
            continue
        previous_attempts = int(entry.get("attempts", 0))
        entry.update(status="pending", attempts=0, retry_requested_at=now())
        entry.setdefault("history", []).append({
            "status": "pending", "kind": "explicit-retry-request",
            "previous_attempts": previous_attempts, "at": now(),
        })
        count += 1
    return count



def task_definition_fingerprint(task: dict[str, Any]) -> str:
    """Stable identity for the executable definition of a backlog task."""
    payload = json.dumps(task, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def reconcile_task_state(task: dict[str, Any], entry: dict[str, Any]) -> None:
    """Preserve history while requeueing a task whose declared definition changed."""
    fingerprint = task_definition_fingerprint(task)
    previous = entry.get("task_fingerprint")
    legacy_revision_migration = previous is None and task.get("state_revision") is not None
    definition_changed = previous is not None and previous != fingerprint
    if legacy_revision_migration or definition_changed:
        old_snapshot = {
            key: value for key, value in entry.items()
            if key not in {"history", "task_fingerprint"}
        }
        history = entry.setdefault("history", [])
        history.append({
            "status": "pending",
            "kind": "task-definition-migration",
            "task_id": task["id"],
            "previous_state": old_snapshot,
            "previous_fingerprint": previous,
            "new_fingerprint": fingerprint,
            "at": now(),
        })
        entry.clear()
        entry.update(status="pending", attempts=0, history=history)
    entry["task_fingerprint"] = fingerprint


def run(backlog: dict[str, Any], state: dict[str, Any], *,
        enable_agent: bool = False, max_jobs: int = 100,
        workers: int = 1, timeout: int = 1800,
        state_path: Path = STATE_FILE) -> int:
    tasks = backlog["tasks"]
    states = state.setdefault("tasks", {})
    for task in tasks:
        states.setdefault(task["id"], {"status": "pending", "attempts": 0, "history": []})
        reconcile_task_state(task, states[task["id"]])
        if enable_agent and task["kind"] == "agent" and states[task["id"]]["status"] == "blocked":
            states[task["id"]]["status"] = "pending"

    completed_this_run = 0
    while completed_this_run < max_jobs:
        # Do not launch multiple code-writing agents against one working tree.
        ready = [
            t for t in tasks
            if states[t["id"]]["status"] in {"pending", "failed"}
            and states[t["id"]]["attempts"] < int(t.get("max_attempts", 2))
            and dependencies_done(t, states)
        ]
        if not ready:
            break
        ready.sort(key=lambda t: (int(t.get("priority", 100)), tasks.index(t)))
        # A coding agent mutates the shared working tree. Never run it beside
        # validation commands or another task that may inspect the same files.
        # Independent read-only/validation commands may still use worker parallelism.
        if ready[0]["kind"] == "agent":
            batch = [ready[0]]
        else:
            batch: list[dict[str, Any]] = []
            for task in ready:
                if len(batch) >= max(1, workers):
                    break
                if task["kind"] == "agent":
                    continue
                batch.append(task)

        def work(task: dict[str, Any]) -> tuple[str, int, str]:
            try:
                task_input = dict(task)
                task_input["_previous_attempts"] = states[task["id"]].get("history", [])[-2:]
                return task["id"], *execute_task(task_input, ROOT, enable_agent, timeout)
            except subprocess.TimeoutExpired as exc:
                return task["id"], 124, f"timeout after {exc.timeout} seconds"
            except Exception as exc:
                return task["id"], 1, f"{type(exc).__name__}: {exc}"

        for task in batch:
            entry = states[task["id"]]
            entry["status"] = "running"
            entry["attempts"] += 1
            entry["started_at"] = now()
        save_state(state, state_path)

        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(batch)) as pool:
                futures = [pool.submit(work, task) for task in batch]
                for future in concurrent.futures.as_completed(futures):
                    task_id, code, output = future.result()
                    entry = states[task_id]
                    status = "succeeded" if code == 0 else ("blocked" if code == 125 else "failed")
                    entry.update(status=status, finished_at=now(), exit_code=code)
                    entry.setdefault("history", []).append({
                        "attempt": entry["attempts"], "status": status,
                        "exit_code": code, "output": output, "at": now(),
                    })
                    if status == "succeeded":
                        completed_this_run += 1
                    save_state(state, state_path)
                    print(f"[{status.upper()}] {task_id}")
                    if output:
                        print(output)
        except KeyboardInterrupt:
            # The executor waits for already-running jobs before leaving its
            # context. Preserve a resumable checkpoint rather than leaking a
            # traceback or leaving claimed jobs permanently marked as running.
            interrupted_at = now()
            for task in batch:
                task_id = task["id"]
                entry = states[task_id]
                if entry.get("status") != "running":
                    continue
                entry.update(status="pending", interrupted_at=interrupted_at)
                entry.setdefault("history", []).append({
                    "attempt": entry["attempts"],
                    "status": "pending",
                    "kind": "keyboard-interrupt-checkpoint",
                    "at": interrupted_at,
                })
            save_state(state, state_path)
            print("Interrupted: unfinished jobs were checkpointed as pending and can be resumed.")
            return 130

        # A blocked task or exhausted retries must not prevent independent work.
        if all(states[t["id"]]["status"] in {"blocked", "succeeded"} or
               states[t["id"]]["attempts"] >= int(t.get("max_attempts", 2))
               for t in tasks):
            break

    pending = [t["id"] for t in tasks if states[t["id"]]["status"] == "pending"]
    failed = [t["id"] for t in tasks if states[t["id"]]["status"] == "failed"]
    blocked = [t["id"] for t in tasks if states[t["id"]]["status"] == "blocked"]
    print(json.dumps({
        "completed_this_run": completed_this_run,
        "succeeded": [t["id"] for t in tasks if states[t["id"]]["status"] == "succeeded"],
        "pending": pending, "failed": failed, "blocked": blocked,
        "state_file": str(state_path),
    }, ensure_ascii=False, indent=2))
    return 1 if failed else 0



def watch(backlog_path: Path, state_path: Path, *, enable_agent: bool = False,
          max_jobs: int = 100, workers: int = 1, timeout: int = 1800,
          interval_seconds: int = 60, approve_tasks: list[str] | None = None,
          retry_failed: bool = False, max_cycles: int | None = None) -> int:
    """Keep reconciling and draining the durable backlog until interrupted.

    Each cycle reloads the manifest and takes the same cross-process lock as a
    one-shot run. Failed/blocked/approval-gated tasks retain their normal bounds;
    the watch loop never silently approves or resets exhausted failures.
    max_cycles exists for deterministic tests; production watch mode is unbounded.
    """
    if interval_seconds < 10:
        raise ValueError("watch interval must be at least 10 seconds")
    cycle = 0
    last_code = 0
    approvals = approve_tasks or []
    while max_cycles is None or cycle < max_cycles:
        try:
            backlog = load_backlog(backlog_path)
            with queue_lock(state_path):
                state = load_state(state_path)
                if retry_failed and cycle == 0:
                    requeued = requeue_failed_tasks(state)
                    print(f"Requeued {requeued} failed task(s); prior history preserved.")
                    save_state(state, state_path)
                apply_approvals(backlog, state, approvals)
                if approvals:
                    save_state(state, state_path)
                merge_generated_tasks(backlog, state)
                last_code = run(
                    backlog, state, enable_agent=enable_agent,
                    max_jobs=max_jobs, workers=workers, timeout=timeout,
                    state_path=state_path,
                )
                if enable_agent and last_code != 130:
                    generated_count = expand_failed_tasks(backlog, state)
                    if generated_count:
                        save_state(state, state_path)
                        print(f"[AUTOPILOT] generated {generated_count} bounded repair task(s) for the next cycle")
            if last_code == 130:
                return 130
            cycle += 1
            if max_cycles is not None and cycle >= max_cycles:
                break
            print(f"[WATCHDOG] cycle {cycle} finished (exit={last_code}); next scan in {interval_seconds}s")
        except KeyboardInterrupt:
            print("[WATCHDOG] stopped; durable task checkpoints were preserved.")
            return 130
        except Exception as exc:
            cycle += 1
            last_code = 1
            print(f"[WATCHDOG] cycle {cycle} error: {type(exc).__name__}: {exc}")
            if max_cycles is not None and cycle >= max_cycles:
                break
        try:
            time.sleep(interval_seconds)
        except KeyboardInterrupt:
            print("[WATCHDOG] stopped; durable task checkpoints were preserved.")
            return 130
    return last_code


def _pid_is_running(pid: int) -> bool:
    """Return whether a PID exists, including Windows' non-POSIX error semantics."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        process_query_limited_information = 0x1000
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.OpenProcess(
            process_query_limited_information, False, wintypes.DWORD(pid)
        )
        if handle:
            kernel32.CloseHandle(handle)
            return True
        error = ctypes.get_last_error()
        # ERROR_INVALID_PARAMETER / ERROR_NOT_FOUND mean the PID is not present.
        if error in {87, 1168}:
            return False
        # Access denied means the process exists but cannot be inspected safely.
        if error == 5:
            return True
        raise OSError(error, f"OpenProcess failed while checking PID {pid}")
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


@contextlib.contextmanager
def queue_lock(state_path: Path):
    """A cross-platform exclusive lock with conservative stale-process recovery."""
    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = None
    for _ in range(2):
        try:
            descriptor = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(descriptor, str(os.getpid()).encode("ascii"))
            break
        except FileExistsError:
            try:
                owner_pid = int(lock_path.read_text(encoding="ascii").strip())
            except (ValueError, OSError) as exc:
                raise RuntimeError("queue lock exists but its owner cannot be verified") from exc
            try:
                owner_running = _pid_is_running(owner_pid)
            except OSError as exc:
                raise RuntimeError("queue lock exists but its owner cannot be verified") from exc
            if owner_running:
                raise RuntimeError("another NEXUS autopilot process holds the queue lock")
            # Only the lock is stale; state.json and its audit history are untouched.
            lock_path.unlink(missing_ok=True)
    if descriptor is None:
        raise RuntimeError("could not acquire the NEXUS autopilot queue lock")
    try:
        yield
    finally:
        os.close(descriptor)
        try:
            if int(lock_path.read_text(encoding="ascii").strip()) == os.getpid():
                lock_path.unlink(missing_ok=True)
        except (OSError, ValueError):
            pass


def status_snapshot(backlog: dict[str, Any], state_path: Path = STATE_FILE) -> dict[str, Any]:
    """Build a read-only operational snapshot without acquiring or changing the queue."""
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if (not isinstance(state, dict) or state.get("version") != 1
                or not isinstance(state.get("tasks"), dict)):
            raise ValueError("unsupported or corrupt autopilot state")
    else:
        state = {"version": 1, "tasks": {}, "generated_tasks": []}

    tasks = list(backlog["tasks"])
    known = {task["id"] for task in tasks}
    for record in state.get("generated_tasks", []):
        task = record.get("task") if isinstance(record, dict) else None
        if isinstance(task, dict) and isinstance(task.get("id"), str) and task["id"] not in known:
            tasks.append(task)
            known.add(task["id"])

    states = state.get("tasks", {})
    counts: dict[str, int] = {}
    ready: list[str] = []
    running: list[str] = []
    failed: list[str] = []
    blocked: list[str] = []
    for task in tasks:
        entry = states.get(task["id"], {})
        status = entry.get("status", "pending")
        counts[status] = counts.get(status, 0) + 1
        if status == "running":
            running.append(task["id"])
        elif status == "failed":
            failed.append(task["id"])
        elif status == "blocked":
            blocked.append(task["id"])
        elif status == "pending" and dependencies_done(task, states):
            ready.append(task["id"])

    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    lock: dict[str, Any] = {"exists": lock_path.exists(), "owner_pid": None, "owner_running": None}
    if lock["exists"]:
        try:
            owner_pid = int(lock_path.read_text(encoding="ascii").strip())
            lock.update(owner_pid=owner_pid, owner_running=_pid_is_running(owner_pid))
        except (ValueError, OSError) as exc:
            lock["inspection_error"] = f"{type(exc).__name__}: {exc}"

    updated_at = state.get("updated_at")
    state_age_seconds = None
    if isinstance(updated_at, str):
        try:
            updated = dt.datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=dt.timezone.utc)
            state_age_seconds = max(
                0, int((dt.datetime.now(dt.timezone.utc) - updated).total_seconds())
            )
        except ValueError:
            pass

    if lock.get("inspection_error"):
        process_health = "unknown"
        orphaned_running = []
    elif lock["exists"] and lock.get("owner_running") is True:
        process_health = "active"
        orphaned_running = []
    elif running:
        process_health = "orphaned"
        orphaned_running = sorted(running)
    else:
        process_health = "idle"
        orphaned_running = []

    return {
        "state_file": str(state_path),
        "state_exists": state_path.exists(),
        "updated_at": updated_at,
        "state_age_seconds": state_age_seconds,
        "task_total": len(tasks),
        "status_counts": counts,
        "ready_tasks": sorted(ready),
        "running_tasks": sorted(running),
        "orphaned_running_tasks": orphaned_running,
        "failed_tasks": sorted(failed),
        "blocked_tasks": sorted(blocked),
        "queue_lock": lock,
        "process_health": process_health,
        "read_only": True,
    }



def main() -> int:
    parser = argparse.ArgumentParser(description="NEXUS resumable continuous job runner")
    parser.add_argument("--backlog", type=Path, default=BACKLOG)
    parser.add_argument("--state", type=Path, default=STATE_FILE)
    parser.add_argument("--enable-agent", action="store_true",
                        help="allow manifest-defined local Ollama/Qwen code-edit jobs")
    parser.add_argument("--retry-failed", action="store_true",
                        help="requeue failed tasks only; retain their complete history")
    parser.add_argument("--approve-task", action="append", default=[],
                        help="explicitly approve a named approval-gated backlog task; repeat as needed")
    parser.add_argument("--max-jobs", type=int, default=100,
                        help="bounded maximum number of successful jobs per invocation")
    parser.add_argument("--workers", type=int, default=2,
                        help="parallel independent validation jobs; local code agents remain explicit opt-in")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--plan", action="store_true", help="show dependency-ready jobs without executing")
    parser.add_argument("--status", action="store_true", help="show read-only queue, task, and lock health")
    parser.add_argument("--watch", action="store_true", help="reconcile and drain the backlog continuously until interrupted")
    parser.add_argument("--interval-seconds", type=int, default=60, help="delay between watch cycles (minimum 10 seconds)")
    args = parser.parse_args()
    if args.max_jobs < 1 or not 1 <= args.workers <= 6 or args.timeout < 1:
        parser.error("max-jobs and timeout must be positive; workers must be between 1 and 6")
    if args.interval_seconds < 10:
        parser.error("interval-seconds must be at least 10")
    if sum((args.plan, args.status, args.watch)) > 1:
        parser.error("--plan, --status, and --watch are mutually exclusive")
    backlog = load_backlog(args.backlog)
    if args.status:
        try:
            print(json.dumps(status_snapshot(backlog, args.state), ensure_ascii=False, indent=2))
            return 0
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Unable to read autopilot status: {exc}", file=sys.stderr)
            return 2
    if args.plan:
        state = load_state(args.state)
        states = state.get("tasks", {})
        for task in sorted(backlog["tasks"], key=lambda t: int(t.get("priority", 100))):
            status = states.get(task["id"], {}).get("status", "pending")
            ready = dependencies_done(task, states)
            print(f"{'READY' if ready and status == 'pending' else status.upper():8} {task['id']} [{task['kind']}]")
        return 0
    if args.watch:
        try:
            return watch(
                args.backlog, args.state, enable_agent=args.enable_agent,
                max_jobs=args.max_jobs, workers=args.workers, timeout=args.timeout,
                interval_seconds=args.interval_seconds, approve_tasks=args.approve_task,
                retry_failed=args.retry_failed,
            )
        except ValueError as exc:
            parser.error(str(exc))
    try:
        with queue_lock(args.state):
            state = load_state(args.state)
            if args.retry_failed:
                requeued = requeue_failed_tasks(state)
                print(f"Requeued {requeued} failed task(s); prior history preserved.")
                save_state(state, args.state)
            try:
                apply_approvals(backlog, state, args.approve_task)
            except ValueError as exc:
                parser.error(str(exc))
            if args.approve_task:
                save_state(state, args.state)
            return run(backlog, state, enable_agent=args.enable_agent,
                       max_jobs=args.max_jobs, workers=args.workers,
                       timeout=args.timeout, state_path=args.state)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
