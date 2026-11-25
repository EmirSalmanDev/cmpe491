"""Bound the run window of the main or demo matrix on macOS/Linux."""

from __future__ import annotations

import argparse
import json
import os
import platform
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import yaml

from agentvar.runner.context import ROOT, git_sha
from agentvar.runner.matrix import MAX_ATTEMPTS, PAUSED, server_healthy
from agentvar.tracelog.writer import config_hash

PROFILES = {"main": ("configs/main.yaml", "main"), "demo": ("configs/demo6.yaml", "demo/long")}
SERVER = ROOT / "third_party/llama.cpp/build/bin/llama-server"
HARD_LIMIT = 36_000
TIMED_OUT = 124


def preflight(config: str, out: Path, *, main: bool) -> None:
    if main and (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise RuntimeError("the main matrix requires Apple Silicon and Metal")
    sha = git_sha()
    if sha == "unknown" or sha.endswith("-dirty"):
        raise RuntimeError("run from a clean Git checkout so integrity can verify its provenance")
    cfg = yaml.safe_load((ROOT / config).read_text(encoding="utf-8"))
    server_cfg = cfg["server"]
    if not SERVER.is_file():
        raise RuntimeError("llama-server is missing; initialise the submodule and run make llama")
    version = subprocess.run([str(SERVER), "--version"], capture_output=True, text=True, check=True, timeout=30)
    if server_cfg["commit"][:9] not in version.stdout + version.stderr:
        raise RuntimeError(f"llama-server must be built from {server_cfg['commit']}")
    if main and "GGML_METAL:BOOL=ON" not in (SERVER.parent.parent / "CMakeCache.txt").read_text(encoding="utf-8"):
        raise RuntimeError("llama-server must be built with GGML_METAL=ON")
    if not (ROOT / cfg["model"]["file"]).is_file():
        raise RuntimeError("download the pinned GGUF using scripts/fetch_models.sh qwen3-4b")
    # 'status' ties the health endpoint to the repository launcher and its PID file.
    status = subprocess.run([str(ROOT / "scripts/serve.sh"), "status"], capture_output=True, check=False, timeout=15)
    if status.returncode or not server_healthy(server_cfg["url"]):
        raise RuntimeError("start the dedicated server with make -f Makefile.experiment server")

    config_used = out / "config_used.json"
    if config_used.exists():
        previous = json.loads(config_used.read_text(encoding="utf-8"))
        if previous["config_hash"] != config_hash(ROOT / config) or previous["git_sha"] != sha:
            raise RuntimeError(f"{out} belongs to a different config or Git revision")
    machine = out / "machine.log"
    identity = f"{platform.system()} {platform.machine()} {platform.node()}\n"
    if machine.exists():
        if machine.read_text(encoding="utf-8") != identity:
            raise RuntimeError(f"resume {out} on the same machine")
    else:
        machine.write_text(identity, encoding="utf-8")


def run_matrix(config: str, name: str, out: Path, seconds: int, lock_fd: int) -> int:
    deadline = time.monotonic() + seconds
    pause_at = deadline - min(120, seconds * 0.1)
    log_path = out / "runner.log"
    print(f"Running {name} for up to {seconds}s. Log: {log_path}", flush=True)
    command = [
        sys.executable,
        "-u",
        "-m",
        "agentvar.runner.matrix",
        "--config",
        config,
        "--name",
        name,
        "--pause-at",
        str(pause_at),
    ]
    with log_path.open("ab") as log:
        for _ in range(MAX_ATTEMPTS):
            if time.monotonic() >= pause_at:
                return PAUSED
            proc = subprocess.Popen(
                command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(lock_fd,)
            )
            try:
                try:
                    result = proc.wait(timeout=max(0, deadline - time.monotonic()))
                except KeyboardInterrupt:
                    with suppress(ProcessLookupError):
                        proc.send_signal(signal.SIGINT)
                    result = proc.wait(timeout=max(0, deadline - time.monotonic()))
                    return PAUSED if result == 0 else result
            except subprocess.TimeoutExpired:
                return TIMED_OUT
            finally:
                if proc.poll() is None:
                    with suppress(ProcessLookupError):
                        os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
            if result:
                return result
            progress = json.loads((out / "progress.json").read_text(encoding="utf-8"))
            if not progress["remaining"]:
                return 0 if progress["done"] == progress["total"] else 1
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args()
    config, name = PROFILES[args.profile]
    out = ROOT / "runs" / name
    if args.status:
        for filename in ("progress.json", "HEARTBEAT"):
            path = out / filename
            if path.exists():
                print(path.read_text(encoding="utf-8").rstrip())
            else:
                print(f"{path}: no data yet")
        return 0
    if os.name != "posix":
        parser.error("use WSL2 or macOS")
    import fcntl

    try:
        seconds = int(os.environ.get("MAX_SECONDS", str(HARD_LIMIT)))
        if not 1 <= seconds <= HARD_LIMIT:
            raise ValueError(f"MAX_SECONDS must be in 1..{HARD_LIMIT}")
        with (ROOT / "runs" / "experiment.lock.log").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError("another experiment is using the dedicated server") from exc
            out.mkdir(parents=True, exist_ok=True)
            preflight(config, out, main=args.profile == "main")
            result = run_matrix(config, name, out, seconds, lock.fileno())
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Experiment setup failed: {exc}", file=sys.stderr)
        return 2
    if result in (PAUSED, TIMED_OUT):
        print(f"Run paused ({result}). Resume with the same target, machine and Git revision.")
    elif result:
        print(f"Run incomplete ({result}). Inspect {out / 'runner.log'}.", file=sys.stderr)
    else:
        print(f"Runner finished. Verify with make -f Makefile.experiment {args.profile}-check.")
    return result


if __name__ == "__main__":
    sys.exit(main())
