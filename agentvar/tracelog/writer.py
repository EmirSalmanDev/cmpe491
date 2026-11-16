"""Append-only JSONL writer with fsync, plus config hashing."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
from typing import Any

import yaml
from pydantic import BaseModel

from agentvar.serving.params import canonical_json


def config_hash(path: str | os.PathLike[str]) -> str:
    """sha256 of the canonical form (sorted-key JSON) of a YAML config."""
    data = yaml.safe_load(pathlib.Path(path).read_text(encoding="utf-8"))
    return hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()


class JsonlWriter:
    """Append-only; every row is flushed and fsync'ed so a crash never loses a written row."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.path = pathlib.Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._f = open(self.path, "a", encoding="utf-8")  # noqa: SIM115 - long-lived handle

    def write(self, row: BaseModel | dict[str, Any]) -> None:
        obj = row.model_dump(mode="json") if isinstance(row, BaseModel) else row
        self._f.write(canonical_json(obj) + "\n")
        self._f.flush()
        os.fsync(self._f.fileno())

    def close(self) -> None:
        self._f.close()

    def __enter__(self) -> JsonlWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def read_jsonl(path: str | os.PathLike[str]) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
