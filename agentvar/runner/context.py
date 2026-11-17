"""Run context: config loading and provenance (git sha, model sha, server flags hash)."""

from __future__ import annotations

import hashlib
import pathlib
import subprocess
from dataclasses import dataclass
from typing import Any

import yaml

from agentvar.tracelog.schema import ModelInfo, ServerInfo
from agentvar.tracelog.writer import config_hash

ROOT = pathlib.Path(__file__).resolve().parents[2]
CLEAN_TREE_DOMAINS = frozenset({"pilot", "main", "diag", "c2"})


def git_sha() -> str:
    def run(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()

    sha = run("rev-parse", "HEAD") or "unknown"
    dirty = run("status", "--porcelain", "--untracked-files=no")
    return sha + ("-dirty" if dirty else "")


def file_sha256(path: str | pathlib.Path, chunk: int = 1 << 24) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


@dataclass
class RunContext:
    config: dict[str, Any]
    config_hash: str
    git_sha: str
    model: ModelInfo
    server: ServerInfo
    server_url: str

    @classmethod
    def load(cls, config_path: str | pathlib.Path, *, verify_model_sha: bool = True) -> RunContext:
        """Domains pilot/main/diag/c2 refuse to run on a dirty git tree (provenance; Phase 2 review L9)."""
        path = pathlib.Path(config_path)
        cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
        sha = git_sha()
        if cfg.get("domain") in CLEAN_TREE_DOMAINS and sha.endswith("-dirty"):
            raise RuntimeError(f"domain {cfg['domain']!r} requires a clean git tree (git sha {sha})")
        m = cfg["model"]
        if verify_model_sha:
            actual = file_sha256(ROOT / m["file"])
            if actual != m["file_sha256"]:
                raise RuntimeError(f"model sha mismatch: {actual} != {m['file_sha256']}")
        flags_hash = (ROOT / cfg["server"]["flags_hash_file"]).read_text().strip()
        expected = cfg["server"].get("expected_flags_hash")
        if expected and flags_hash != expected:
            raise RuntimeError(f"server flags hash {flags_hash} != expected {expected} (restart: make server)")
        return cls(
            config=cfg,
            config_hash=config_hash(path),
            git_sha=sha,
            model=ModelInfo(name=m["name"], file_sha256=m["file_sha256"], quant=m["quant"]),
            server=ServerInfo(commit=cfg["server"]["commit"], flags_hash=flags_hash),
            server_url=cfg["server"]["url"],
        )
