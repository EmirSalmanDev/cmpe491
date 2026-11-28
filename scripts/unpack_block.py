"""Restore the raw JSONL logs of an archived block from their tracked .gz copies and verify them against
runs/MANIFEST.json (sha256 of both the archive and the restored file). Idempotent: an existing raw file whose
sha256 already matches is left alone. Exit code 1 on any mismatch.
Usage: uv run python scripts/unpack_block.py main
"""

from __future__ import annotations

import gzip
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from archive_block import sha  # noqa: E402


def main() -> int:
    block = sys.argv[1]
    man = json.loads((ROOT / "runs" / "MANIFEST.json").read_text())["files"]
    bad = 0
    gzs = sorted(k for k in man if k.startswith(f"runs/{block}/") and k.endswith(".jsonl.gz"))
    if not gzs:
        print(f"no archived JSONL for block {block!r} in runs/MANIFEST.json")
        return 1
    for rel in gzs:
        gz, raw = ROOT / rel, ROOT / rel[: -len(".gz")]
        raw_rel = str(raw.relative_to(ROOT))
        if sha(gz) != man[rel]["sha256"]:
            print(f"MISMATCH {rel}")
            bad += 1
            continue
        if not (raw.exists() and sha(raw) == man[raw_rel]["sha256"]):
            with gzip.open(gz, "rb") as src, open(raw, "wb") as dst:
                shutil.copyfileobj(src, dst)
        ok = sha(raw) == man[raw_rel]["sha256"]
        print(("OK " if ok else "MISMATCH ") + raw_rel)
        bad += not ok
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
