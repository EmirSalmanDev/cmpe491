import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

from agentvar.runner import matrix
from scripts import experiment


def test_interrupted_steps_keep_their_attempt_without_counting_as_infra(tmp_path):
    path = tmp_path / "episodes.jsonl"
    unit = {"block": 0, "task_id": "f01", "cell": {"D": 0, "S": 0, "E": 0}, "rep": 0}
    infra = {**unit, "type": "episode", "attempt": 0, "outcome": "infra_error"}
    partial = {**unit, "type": "step", "attempt": 1}
    path.write_text(json.dumps(infra) + "\n" + json.dumps(partial) + "\n", encoding="utf-8")

    done, failures, next_attempt = matrix._resume_state(path)

    assert not done
    assert failures == {"0|f01|000|0": 1}
    assert next_attempt == {"0|f01|000|0": 2}


def test_runner_pauses_before_starting_an_episode(monkeypatch, tmp_path):
    out = tmp_path / "runs" / "test"
    out.parent.joinpath("server").mkdir(parents=True)
    out.parent.joinpath("server", "server_cmd.txt").touch()
    ctx = SimpleNamespace(
        config={"domain": "calib", "name": "test", "tasks": ["f01"], "cells": ["D0S0E0"], "reps": [0]},
        config_hash="config",
        git_sha="git",
    )
    runner = Mock()
    monkeypatch.setattr(matrix, "ROOT", tmp_path)
    monkeypatch.setattr(matrix.RunContext, "load", lambda _: ctx)
    monkeypatch.setattr(matrix, "EpisodeRunner", lambda *_: runner)
    monkeypatch.setattr(matrix.signal, "signal", Mock())
    monkeypatch.setattr(matrix.sys, "argv", ["matrix", "--config", "test.yml", "--pause-at", "0"])

    assert matrix.main() == matrix.PAUSED
    runner.run.assert_not_called()
    runner.close.assert_called_once()
    assert json.loads((out / "progress.json").read_text(encoding="utf-8"))["remaining"] == 1
    assert (out / "HEARTBEAT").read_text(encoding="utf-8").strip().endswith("stopped")


def test_hard_deadline_stops_matrix_process_group(monkeypatch, tmp_path):
    proc = Mock(pid=123)
    proc.wait.side_effect = [subprocess.TimeoutExpired("matrix", 1), -9]
    proc.poll.return_value = None
    start = Mock(return_value=proc)
    kill = Mock()
    monkeypatch.setattr(experiment.subprocess, "Popen", start)
    monkeypatch.setattr(experiment.os, "killpg", kill, raising=False)
    monkeypatch.setattr(experiment.signal, "SIGKILL", 9, raising=False)

    assert experiment.run_matrix("config.yml", "test", tmp_path, 1, 3) == experiment.TIMED_OUT
    assert start.call_args.kwargs["start_new_session"]
    assert start.call_args.kwargs["pass_fds"] == (3,)
    kill.assert_called_once_with(123, 9)
    assert proc.wait.call_count == 2
