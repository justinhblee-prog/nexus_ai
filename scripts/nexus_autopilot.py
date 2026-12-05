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
from pathlib import Path, PurePosixPath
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


def _normalize_write_path(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("write_set paths must be non-empty relative file paths")
    normalized = value.strip().replace("\\", "/")
    path = PurePosixPath(normalized)
    forbidden = {".git", ".nexus-autopilot", "node_modules", ".venv", "venv",
                 "data", "tokens", "backups", "uploads"}
    lowered = normalized.lower()
    if (path.is_absolute() or (path.parts and path.parts[0].endswith(":")) or normalized.endswith("/") or
            any(part in {"", ".", ".."} for part in path.parts) or
            any(part.lower() in forbidden for part in path.parts) or
            any(token in lowered for token in
                (".env", "secret", "credential", "token", "private_key",
                 ".pickle", ".pkl", ".db", ".sqlite", ".pem", ".key", ".p12", ".pfx"))):
        raise ValueError(f"unsafe isolated-agent write path: {value}")
    return path.as_posix()


def _worktree_task_slug(task_id: str) -> str:
    """Return a safe, stable filesystem/branch identity for an isolated task."""
    slug = "".join(
        ch.lower() if ch.isascii() and ch.isalnum() else "-"
        for ch in task_id
    ).strip("-")
    if not slug:
        return slug
    if len(slug) > 80:
        raise ValueError("isolated agent task worktree identity exceeds 80 characters")
    windows_reserved = {
        "con", "prn", "aux", "nul", "conin", "conout",
        *(f"com{index}" for index in range(1, 10)),
        *(f"lpt{index}" for index in range(1, 10)),
    }
    if slug in windows_reserved:
        raise ValueError(f"isolated agent task worktree identity is reserved on Windows: {slug}")
    return slug


def load_backlog(path: Path = BACKLOG) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tasks = data.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("backlog must contain a non-empty tasks array")
    ids = [t.get("id") for t in tasks]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("task IDs must be unique non-empty strings")
    known = set(ids)
    worktree_ids: dict[str, str] = {}
    for task in tasks:
        deps = task.get("depends_on", [])
        if not isinstance(deps, list) or any(d not in known for d in deps):
            raise ValueError(f"invalid dependencies for task {task['id']}")
        if task.get("kind") not in {"agent", "command", "approval"}:
            raise ValueError(f"unsupported task kind: {task.get('kind')}")
        if int(task.get("max_attempts", 2)) < 1:
            raise ValueError("max_attempts must be positive")
        if task.get("isolated_worktree"):
            if task.get("kind") != "agent":
                raise ValueError("isolated_worktree is supported only for agent tasks")
            worktree_id = _worktree_task_slug(task["id"])
            if not worktree_id:
                raise ValueError(f"isolated agent task {task['id']} has no safe worktree identity")
            previous = worktree_ids.get(worktree_id)
            if previous is not None:
                raise ValueError(
                    f"isolated agent task IDs {previous!r} and {task['id']!r} "
                    "resolve to the same worktree identity"
                )
            worktree_ids[worktree_id] = task["id"]
            write_set = task.get("write_set")
            if not isinstance(write_set, list) or not write_set:
                raise ValueError(f"isolated agent task {task['id']} requires a non-empty write_set")
            normalized = [_normalize_write_path(path) for path in write_set]
            if len(set(normalized)) != len(normalized):
                raise ValueError(f"isolated agent task {task['id']} has duplicate write_set paths")
            task["write_set"] = normalized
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


def _ollama_tool_call(name: str, args: dict[str, Any], cwd: Path,
                      write_allowlist: set[str] | None = None) -> str:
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
            relative = _normalize_write_path(str(args["path"]))
            if write_allowlist is not None and relative not in write_allowlist:
                return "ERROR: write path is outside this isolated task's declared write_set"
            path = _safe_repo_path(cwd, relative)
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
    tool_defs = [
        {"type": "function", "function": {"name": "list_files", "description": "List repository files in a relative directory.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {"name": "read_file", "description": "Read a UTF-8 repository file (max 250 KB).", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
        {"type": "function", "function": {"name": "write_file", "description": "Create or replace a UTF-8 repository file. Deletion and protected paths are unavailable.", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}},
        {"type": "function", "function": {"name": "run_check", "description": "Run one predefined safe repository check.", "parameters": {"type": "object", "properties": {"check": {"type": "string", "enum": ["python_tests", "python_compile", "git_diff_check", "frontend_index"]}}, "required": ["check"]}}},
    ]
    prior = task.get("_previous_attempts", [])
    prior_text = json.dumps(prior, ensure_ascii=False)[-10000:] if prior else "None"
    write_allowlist = set(task.get("write_set", [])) if task.get("isolated_worktree") else None
    if task.get("isolated_worktree") and not write_allowlist:
        return 2, "isolated agent task requires a non-empty write_set"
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
            if not final or not verified_check or changes_since_check:
                return 1, "Agent must run a passing check after its last file edit before the job can complete.\\n" + "\\n".join(transcript)[-16000:]
            return 0, "\\n".join(transcript)[-16000:]
        for call in tool_calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            args = fn.get("arguments", {})
            if not isinstance(args, dict):
                args = {}
            output = _ollama_tool_call(name, args, cwd, write_allowlist=write_allowlist)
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


def _write_sets_overlap(left: list[str], right: list[str]) -> bool:
    for first in left:
        for second in right:
            if (first == second or first.startswith(second.rstrip("/") + "/") or
                    second.startswith(first.rstrip("/") + "/")):
                return True
    return False


def select_ready_batch(ready: list[dict[str, Any]], workers: int) -> list[dict[str, Any]]:
    """Select a safe batch; code agents parallelize only in isolated, disjoint worktrees."""
    if not ready:
        return []
    if ready[0]["kind"] == "agent":
        if not ready[0].get("isolated_worktree"):
            return [ready[0]]
        batch: list[dict[str, Any]] = []
        claimed: list[str] = []
        for task in ready:
            if task.get("kind") != "agent" or not task.get("isolated_worktree"):
                continue
            write_set = task.get("write_set", [])
            if any(_write_sets_overlap(write_set, [path]) for path in claimed):
                continue
            batch.append(task)
            claimed.extend(write_set)
            if len(batch) >= max(1, workers):
                break
        return batch or [ready[0]]

    batch = []
    for task in ready:
        if len(batch) >= max(1, workers):
            break
        if task["kind"] != "agent":
            batch.append(task)
    return batch


def _git_output(cwd: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stdout[-2000:]}")
    return result.stdout.strip()


def prepare_agent_worktree(task: dict[str, Any], root: Path | None = None) -> tuple[Path, str, str]:
    """Create or resume a persistent local branch/worktree for one isolated agent task."""
    root = (root or ROOT).resolve()
    if not task.get("isolated_worktree"):
        raise ValueError("task is not configured for an isolated worktree")
    task_id = str(task.get("id", ""))
    safe_id = _worktree_task_slug(task_id)
    if not safe_id:
        raise ValueError("isolated agent task requires a safe task ID")
    branch = f"nexus/autopilot/{safe_id}"
    worktree_root = root.parent / f".{root.name}-nexus-worktrees"
    path = (worktree_root / safe_id).resolve()
    if worktree_root.resolve() not in path.parents:
        raise ValueError("worktree path escapes its dedicated worktree root")
    worktree_root.mkdir(parents=True, exist_ok=True)

    if path.exists():
        top = Path(_git_output(path, "rev-parse", "--show-toplevel")).resolve()
        current_branch = _git_output(path, "branch", "--show-current")
        if top != path or current_branch != branch:
            raise RuntimeError("existing isolated worktree does not match its task identity")
    else:
        branch_check = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"],
            cwd=root, check=False,
        )
        if branch_check.returncode == 0:
            _git_output(root, "worktree", "add", str(path), branch)
        else:
            _git_output(root, "worktree", "add", "-b", branch, str(path), "HEAD")
    base_sha = _git_output(path, "rev-parse", "HEAD")
    return path, branch, base_sha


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
                "after the final edit. Do not weaken tests or repository guardrails.\\n"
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
        batch = select_ready_batch(ready, workers)

        def work(task: dict[str, Any]) -> tuple[str, int, str, dict[str, str] | None]:
            try:
                task_input = dict(task)
                task_input["_previous_attempts"] = states[task["id"]].get("history", [])[-2:]
                task_cwd = ROOT
                worktree_info = None
                if task.get("kind") == "agent" and task.get("isolated_worktree"):
                    task_cwd, branch, base_sha = prepare_agent_worktree(task)
                    worktree_info = {
                        "path": str(task_cwd),
                        "branch": branch,
                        "base_sha": base_sha,
                    }
                code, output = execute_task(task_input, task_cwd, enable_agent, timeout)
                return task["id"], code, output, worktree_info
            except subprocess.TimeoutExpired as exc:
                return task["id"], 124, f"timeout after {exc.timeout} seconds", None
            except Exception as exc:
                return task["id"], 1, f"{type(exc).__name__}: {exc}", None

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
                    task_id, code, output, worktree_info = future.result()
                    entry = states[task_id]
                    if worktree_info:
                        entry["worktree"] = worktree_info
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
                os.kill(owner_pid, 0)
                raise RuntimeError("another NEXUS autopilot process holds the queue lock")
            except ProcessLookupError:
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
