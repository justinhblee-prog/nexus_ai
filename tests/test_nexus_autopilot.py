import json
from pathlib import Path

import pytest

from scripts import nexus_autopilot as autopilot


def test_backlog_has_valid_dag():
    data = autopilot.load_backlog()
    assert len(data["tasks"]) >= 8


def test_cycle_is_rejected():
    with pytest.raises(ValueError, match="cycle"):
        autopilot._assert_acyclic([
            {"id": "a", "depends_on": ["b"]},
            {"id": "b", "depends_on": ["a"]},
        ])


def test_unknown_dependency_is_rejected(tmp_path):
    path = tmp_path / "backlog.json"
    path.write_text(json.dumps({"tasks": [
        {"id": "a", "kind": "command", "depends_on": ["missing"]}
    ]}), encoding="utf-8")
    with pytest.raises(ValueError, match="dependencies"):
        autopilot.load_backlog(path)


def test_only_allowlisted_commands_are_runnable():
    assert autopilot.command_is_allowed(["python", "-m", "pytest"])
    assert autopilot.command_is_allowed(["git", "diff", "--check"])
    assert not autopilot.command_is_allowed(["python", "-c", "print('unsafe')"])
    assert not autopilot.command_is_allowed(["powershell", "-Command", "Remove-Item"])


def test_state_is_atomic_and_recoverable(tmp_path):
    path = tmp_path / "state.json"
    state = {"version": 1, "tasks": {"job": {"status": "running", "attempts": 1}}}
    autopilot.save_state(state, path)
    loaded = autopilot.load_state(path)
    assert loaded["tasks"]["job"]["status"] == "pending"
    assert "interrupted_at" in loaded["tasks"]["job"]


def test_dependencies_require_success():
    task = {"depends_on": ["first"]}
    assert not autopilot.dependencies_done(task, {"first": {"status": "failed"}})
    assert autopilot.dependencies_done(task, {"first": {"status": "succeeded"}})
