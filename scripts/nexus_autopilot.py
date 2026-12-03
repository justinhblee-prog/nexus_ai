#!/usr/bin/env python3
"""Resumable, dependency-aware NEXUS job runner.

The runner executes only commands declared in the backlog. Code-editing jobs are
opt-in and require the local Codex CLI; they are never silently simulated.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKLOG = ROOT / "automation" / "backlog.json"
STATE_DIR = ROOT / ".nexus-autopilot"
STATE_FILE = STATE_DIR / "state.json"
ALLOWED_COMMANDS = {
    ("python", "-m", "pytest"),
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
    for item in state["tasks"].values():
        if item.get("status") == "running":
            item.update(status="pending", interrupted_at=now())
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
    return tuple(command[:3]) in ALLOWED_COMMANDS


def run_command(command: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    if not command_is_allowed(command):
        return 126, f"refused command outside allowlist: {shlex.join(command)}"
    result = subprocess.run(
        command, cwd=cwd, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=timeout, check=False,
    )
    return result.returncode, result.stdout[-16000:]


def run_agent(task: dict[str, Any], cwd: Path, timeout: int) -> tuple[int, str]:
    codex = shutil_which("codex")
    if not codex:
        return 127, "Codex CLI not found. Install/authenticate Codex CLI, then resume."
    prompt = task.get("prompt", "").strip()
    if not prompt:
        return 2, "agent task has no prompt"
    # Codex is deliberately invoked only after --enable-agent was supplied.
    result = subprocess.run(
        [codex, "exec", "--full-auto", "-C", str(cwd), prompt],
        cwd=cwd, text=True, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, timeout=timeout, check=False,
    )
    return result.returncode, result.stdout[-16000:]


def shutil_which(name: str) -> str | None:
    from shutil import which
    return which(name)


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
    return run_command(task.get("command", []), cwd, timeout)


def run(backlog: dict[str, Any], state: dict[str, Any], *,
        enable_agent: bool = False, max_jobs: int = 100,
        workers: int = 1, timeout: int = 1800,
        state_path: Path = STATE_FILE) -> int:
    tasks = backlog["tasks"]
    task_by_id = {t["id"]: t for t in tasks}
    states = state.setdefault("tasks", {})
    for task in tasks:
        states.setdefault(task["id"], {"status": "pending", "attempts": 0, "history": []})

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
        batch: list[dict[str, Any]] = []
        agent_in_batch = False
        for task in ready:
            if len(batch) >= max(1, workers):
                break
            if task["kind"] == "agent" and agent_in_batch:
                continue
            if task["kind"] == "agent":
                agent_in_batch = True
            batch.append(task)

        def work(task: dict[str, Any]) -> tuple[str, int, str]:
            return task["id"], *execute_task(task, ROOT, enable_agent, timeout)

        for task in batch:
            entry = states[task["id"]]
            entry["status"] = "running"
            entry["attempts"] += 1
            entry["started_at"] = now()
        save_state(state, state_path)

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


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXUS resumable continuous job runner")
    parser.add_argument("--backlog", type=Path, default=BACKLOG)
    parser.add_argument("--state", type=Path, default=STATE_FILE)
    parser.add_argument("--enable-agent", action="store_true",
                        help="allow manifest-defined Codex code-edit jobs")
    parser.add_argument("--max-jobs", type=int, default=100,
                        help="bounded maximum number of successful jobs per invocation")
    parser.add_argument("--workers", type=int, default=2,
                        help="parallel independent jobs; only one agent edits the worktree at a time")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--plan", action="store_true", help="show dependency-ready jobs without executing")
    args = parser.parse_args()
    if args.max_jobs < 1 or args.workers < 1 or args.timeout < 1:
        parser.error("max-jobs, workers, and timeout must be positive")
    backlog = load_backlog(args.backlog)
    state = load_state(args.state)
    if args.plan:
        states = state.get("tasks", {})
        for task in sorted(backlog["tasks"], key=lambda t: int(t.get("priority", 100))):
            status = states.get(task["id"], {}).get("status", "pending")
            ready = dependencies_done(task, states)
            print(f"{'READY' if ready and status == 'pending' else status.upper():8} {task['id']} [{task['kind']}]")
        return 0
    return run(backlog, state, enable_agent=args.enable_agent,
               max_jobs=args.max_jobs, workers=args.workers,
               timeout=args.timeout, state_path=args.state)


if __name__ == "__main__":
    raise SystemExit(main())
