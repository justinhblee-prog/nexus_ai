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
MAX_AGENT_TURNS = 48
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
        if int(task.get("max_attempts", 2)) < 1:
            raise ValueError("max_attempts must be positive")
    _assert_acyclic(tasks)
    return data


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
        return {"version": 1, "updated_at": now(), "tasks": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("version") != 1 or not isinstance(state.get("tasks"), dict):
        raise ValueError("unsupported or corrupt autopilot state")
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


def _ollama_tool_call(name: str, args: dict[str, Any], cwd: Path) -> str:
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
            return "\n".join(entries[:250])
        if name == "read_file":
            path = _safe_repo_path(cwd, str(args["path"]))
            if not path.is_file():
                return "ERROR: file not found"
            if path.stat().st_size > 500_000:
                return "ERROR: file exceeds 500 KB limit"
            text = path.read_text(encoding="utf-8")
            return text[-30000:] if args.get("tail") is True else text[:30000]
        if name == "write_file":
            if str(args.get("path", "")).replace(chr(92), "/") == "docs/DEVELOPMENT_WORK_LEDGER.md":
                return "ERROR: use append_file for the large development ledger; replacement is disabled"
            path = _safe_repo_path(cwd, str(args["path"]))
            content = args.get("content")
            if not isinstance(content, str) or len(content.encode("utf-8")) > 250_000:
                return "ERROR: content must be text no larger than 250 KB"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
            return f"OK: wrote {path.relative_to(cwd)} ({len(content)} characters)"
        if name == "append_file":
            relative = str(args.get("path", "")).replace(chr(92), "/")
            if relative != "docs/DEVELOPMENT_WORK_LEDGER.md":
                return "ERROR: append_file is restricted to docs/DEVELOPMENT_WORK_LEDGER.md"
            path = _safe_repo_path(cwd, relative)
            content = args.get("content")
            if not path.is_file():
                return "ERROR: ledger file not found"
            if not isinstance(content, str) or not content.strip() or len(content.encode("utf-8")) > 20_000:
                return "ERROR: appended text must be non-empty and no larger than 20 KB"
            if path.stat().st_size > 1_000_000:
                return "ERROR: ledger exceeds 1 MB safety limit"
            needs_newline = path.stat().st_size > 0 and not path.read_bytes().endswith(b"\n")
            with path.open("a", encoding="utf-8", newline="\n") as stream:
                if needs_newline:
                    stream.write("\n")
                stream.write(content.rstrip() + "\n")
            return f"OK: appended {len(content)} characters to {relative}"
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
            return f"EXIT {result.returncode}\n{result.stdout[-12000:]}"
    except Exception as exc:
        return f"ERROR: {type(exc).__name__}: {exc}"
    return "ERROR: unsupported tool"



def _extract_text_tool_calls(content: str) -> list[dict[str, Any]]:
    """Extract Qwen's JSON-in-content tool calls without interpreting arbitrary text."""
    decoder = json.JSONDecoder()
    allowed = {"list_files", "read_file", "write_file", "append_file", "run_check"}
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
    tool_defs = [
        {"type": "function", "function": {"name": "list_files", "description": "List repository files in a relative directory.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {"name": "read_file", "description": "Read a UTF-8 repository file (max 500 KB; returns the first 30,000 characters).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "tail": {"type": "boolean"}}, "required": ["path"]}}},
        {"type": "function", "function": {"name": "write_file", "description": "Create or replace a UTF-8 repository file. Deletion and protected paths are unavailable.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
        {"type": "function", "function": {"name": "append_file", "description": "Append a short UTF-8 progress entry only to docs/DEVELOPMENT_WORK_LEDGER.md; preserves all existing ledger content.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
        {"type": "function", "function": {"name": "run_check", "description": "Run one predefined safe repository check.", "parameters": {"type": "object", "properties": {"check": {"type": "string", "enum": ["python_tests", "python_compile", "git_diff_check", "frontend_index"]}}, "required": ["check"]}}},
    ]
    prior = task.get("_previous_attempts", [])
    prior_text = ("Previous cycle returned without running the required post-edit checks. Do not repeat that: make one bounded implementation increment, append the ledger, then run BOTH required checks after the final edit." if prior else "None")
    messages = [
        {"role": "system", "content": (
            "You are the local NEXUS repository coding agent. Read AGENTS.md, "
            "docs/DEVELOPMENT_OPERATING_PROCESS.md and docs/DEVELOPMENT_WORK_LEDGER.md first. "
            "Do not use Codex, Claude, hosted model APIs, paid services, secrets, production, "
            "live Supabase writes, deployments, publishing, git reset/clean/stash/checkout, "
            "or destructive commands. Do not repeat VERIFIED ledger items. Inspect before "
            "editing; make small complete changes, add regression tests, run relevant checks. "
            "The current supervisor-verified target is branch feat/nexus-studio-persistent-undo-redo-20261207 / PR #131; if AGENTS.md contains stale branch or PR references, this target overrides only those references. Keep all other repository guardrails. The work ledger may be large; read_file returns at most 30,000 characters. Read AGENTS.md and docs/DEVELOPMENT_OPERATING_PROCESS.md once each, then read docs/DEVELOPMENT_WORK_LEDGER.md once with tail=true to inspect the newest entries. Do not reread guidance files or guess paths. NEVER rewrite the large work ledger with write_file. Append one concise ledger entry using append_file only. Use only the provided repository tools. Never claim a check passed unless its "
            "tool result shows exit 0. If blocked by approval/device/provider, explain and stop. "
            "If native tool_calls are unavailable, emit exactly one JSON object in message content "
            "with keys name and arguments, using only list_files/read_file/write_file/append_file/run_check; "
            "do not wrap it in markdown or invent tool names."
        )},
        {"role": "user", "content": prompt + "\n\nPrevious failed attempts (diagnose and avoid repeating the same failure):\n" + prior_text},
    ]
    deadline = time.monotonic() + timeout
    transcript: list[str] = []
    verified_checks: set[str] = set()
    required_checks = set(task.get("required_checks", []))
    changes_since_check = False
    for _ in range(MAX_AGENT_TURNS):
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
            checks_satisfied = required_checks.issubset(verified_checks) if required_checks else bool(verified_checks)
            if not final:
                return 1, "Agent returned an empty final response.\n" + "\n".join(transcript)[-16000:]
            if not changes_since_check and not required_checks.issubset(verified_checks):
                # A no-op/blocked cycle still runs the required checks, but is not
                # misreported as an implementation success.
                for check in sorted(required_checks - verified_checks):
                    output = _ollama_tool_call("run_check", {"check": check}, cwd)
                    transcript.append(f"run_check({check}): {output[:2000]}")
                    if output.startswith("EXIT 0"):
                        verified_checks.add(check)
                    else:
                        return 1, "No code changes were made and required check failed: " + check + "\n" + "\n".join(transcript)[-16000:]
                return 125, "NO_SAFE_WORK: Agent made no repository file changes; no implementation was claimed. Required checks passed.\n" + "\n".join(transcript)[-16000:]
            if not checks_satisfied or changes_since_check:
                missing = sorted(required_checks - verified_checks)
                return 1, "Agent must run every required passing check after its last file edit before the job can complete. Missing: " + str(missing) + "\n" + "\n".join(transcript)[-16000:]
            return 0, "\n".join(transcript)[-16000:]
        for call in tool_calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            args = fn.get("arguments", {})
            if not isinstance(args, dict):
                args = {}
            output = _ollama_tool_call(name, args, cwd)
            if (name == "write_file" and output.startswith("OK: wrote ")) or (name == "append_file" and output.startswith("OK: appended ")):
                changes_since_check = True
                verified_checks.clear()
            if name == "run_check" and output.startswith("EXIT 0"):
                verified_checks.add(str(args.get("check", "")))
                changes_since_check = False
            transcript.append(f"{name}: {output[:2000]}")
            messages.append({"role": "tool", "name": name, "content": output})
    return 1, f"local Ollama agent reached the {MAX_AGENT_TURNS}-turn tool-call limit\n" + "\n".join(transcript)[-12000:]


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
        repair_task = {
            "kind": "agent",
            "prompt": (
                "A declared NEXUS validation job failed. Diagnose the root cause, "
                "make the smallest safe correction, and run a passing predefined check "
                "after the final edit. Do not weaken tests or repository guardrails.\n"
                f"Failed job: {task.get('id')} / {task.get('title', '')}\n"
                f"Command: {task.get('command', [])}\n"
                f"Exit code: {code}\nOutput:\n{output[-10000:]}"
            ),
        }
        repair_code, repair_output = run_agent(repair_task, cwd, timeout)
        if repair_code != 0:
            return repair_code, output + "\n[repair attempt]\n" + repair_output
        retry_code, retry_output = run_command(task.get("command", []), cwd, timeout)
        return retry_code, output + "\n[repair applied]\n" + repair_output + "\n[retest]\n" + retry_output
    return code, output



def reset_state_for_source(state: dict[str, Any], backlog: dict[str, Any], source_head: str) -> bool:
    """Invalidate non-approval task results when the checked-out source commit changes."""
    if not source_head or state.get("source_head") == source_head:
        return False
    states = state.setdefault("tasks", {})
    for task in backlog["tasks"]:
        if task.get("kind") == "approval":
            continue
        entry = states.setdefault(task["id"], {"status": "pending", "attempts": 0, "history": []})
        previous = entry.get("status", "pending")
        if previous != "pending" or int(entry.get("attempts", 0)) != 0:
            entry.update(status="pending", attempts=0, invalidated_by_source=source_head)
            entry.setdefault("history", []).append({
                "status": "pending", "kind": "source-head-invalidation",
                "previous_status": previous, "source_head": source_head, "at": now(),
            })
    state["source_head"] = source_head
    state.setdefault("history", []).append({
        "kind": "source-head-change", "source_head": source_head, "at": now(),
    })
    return True


def _backlog_digest(backlog: dict[str, Any]) -> str:
    encoded = json.dumps(backlog, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def repeat_agent_task(backlog: dict[str, Any], state: dict[str, Any], task_id: str) -> int:
    """Requeue one recurring agent task while preserving its complete history."""
    task = next((item for item in backlog["tasks"] if item["id"] == task_id), None)
    if task is None or task.get("kind") != "agent":
        raise ValueError(f"repeat task must name an agent backlog item: {task_id}")
    entry = state.setdefault("tasks", {}).setdefault(
        task_id, {"status": "pending", "attempts": 0, "history": []}
    )
    history = entry.get("history", [])
    if (entry.get("status") == "blocked" and history
            and history[-1].get("kind") == "no-safe-work"
            and history[-1].get("backlog_digest") == _backlog_digest(backlog)):
        return 0
    if entry.get("status") in {"succeeded", "failed", "blocked"}:
        previous_status = entry.get("status")
        previous_attempts = int(entry.get("attempts", 0))
        entry.update(status="pending", attempts=0, requeued_at=now())
        entry.setdefault("history", []).append({
            "status": "pending", "kind": "recurring-agent-cycle",
            "previous_status": previous_status,
            "previous_attempts": previous_attempts, "at": now(),
        })
        return 1
    return 0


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


def run(backlog: dict[str, Any], state: dict[str, Any], *,
        enable_agent: bool = False, max_jobs: int = 100,
        workers: int = 1, timeout: int = 1800,
        state_path: Path = STATE_FILE) -> int:
    tasks = backlog["tasks"]
    states = state.setdefault("tasks", {})
    for task in tasks:
        states.setdefault(task["id"], {"status": "pending", "attempts": 0, "history": []})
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
                    history_item = {
                        "attempt": entry["attempts"], "status": status,
                        "exit_code": code, "output": output, "at": now(),
                    }
                    if code == 125 and output.startswith("NO_SAFE_WORK:"):
                        history_item["kind"] = "no-safe-work"
                        history_item["backlog_digest"] = _backlog_digest(backlog)
                    entry.setdefault("history", []).append(history_item)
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


def _process_is_alive(pid: int) -> bool:
    """Check a process ID portably; Windows os.kill(pid, 0) does not map
    missing processes to ProcessLookupError consistently.
    """
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            error = ctypes.get_last_error()
            if error in {87, 1168}:  # ERROR_INVALID_PARAMETER / ERROR_NOT_FOUND
                return False
            if error == 5:  # ERROR_ACCESS_DENIED: fail closed
                raise PermissionError(error, ctypes.FormatError(error))
            raise OSError(error, ctypes.FormatError(error))
        try:
            exit_code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                error = ctypes.get_last_error()
                if error == 5:
                    raise PermissionError(error, ctypes.FormatError(error))
                raise OSError(error, ctypes.FormatError(error))
            return exit_code.value == 259  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)

    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


@contextlib.contextmanager
def queue_lock(state_path: Path):
    """A small cross-platform exclusive lock with stale-process recovery."""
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
                if _process_is_alive(owner_pid):
                    raise RuntimeError("another NEXUS autopilot process holds the queue lock")
                lock_path.unlink(missing_ok=True)
            except PermissionError:
                raise RuntimeError("queue lock belongs to another process")
            except (ValueError, OSError):
                raise RuntimeError("queue lock exists but its owner cannot be verified")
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


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXUS resumable continuous job runner")
    parser.add_argument("--backlog", type=Path, default=BACKLOG)
    parser.add_argument("--state", type=Path, default=STATE_FILE)
    parser.add_argument("--enable-agent", action="store_true",
                        help="allow manifest-defined local Ollama/Qwen code-edit jobs")
    parser.add_argument("--retry-failed", action="store_true",
                        help="requeue failed tasks only; retain their complete history")
    parser.add_argument("--repeat-agent-task",
                        help="requeue one named recurring agent task; preserve all prior history")
    parser.add_argument("--source-head",
                        help="invalidate prior non-approval task results when the source commit changes")
    parser.add_argument("--approve-task", action="append", default=[],
                        help="explicitly approve a named approval-gated backlog task; repeat as needed")
    parser.add_argument("--max-jobs", type=int, default=100,
                        help="bounded maximum number of successful jobs per invocation")
    parser.add_argument("--workers", type=int, default=2,
                        help="parallel independent validation jobs; local code agents remain explicit opt-in")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--plan", action="store_true", help="show dependency-ready jobs without executing")
    args = parser.parse_args()
    if args.max_jobs < 1 or not 1 <= args.workers <= 6 or args.timeout < 1:
        parser.error("max-jobs and timeout must be positive; workers must be between 1 and 6")
    backlog = load_backlog(args.backlog)
    if args.plan:
        state = load_state(args.state)
        states = state.get("tasks", {})
        for task in sorted(backlog["tasks"], key=lambda t: int(t.get("priority", 100))):
            status = states.get(task["id"], {}).get("status", "pending")
            ready = dependencies_done(task, states)
            print(f"{'READY' if ready and status == 'pending' else status.upper():8} {task['id']} [{task['kind']}]")
        return 0
    try:
        with queue_lock(args.state):
            state = load_state(args.state)
            if args.retry_failed:
                requeued = requeue_failed_tasks(state)
                print(f"Requeued {requeued} failed task(s); prior history preserved.")
                save_state(state, args.state)
            if args.source_head:
                invalidated = reset_state_for_source(state, backlog, args.source_head)
                if invalidated:
                    print(f"Invalidated stale non-approval task results for source HEAD {args.source_head}.")
                save_state(state, args.state)
            if args.repeat_agent_task:
                requeued = repeat_agent_task(backlog, state, args.repeat_agent_task)
                print(f"Requeued recurring agent task {args.repeat_agent_task}: {requeued}; prior history preserved.")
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
