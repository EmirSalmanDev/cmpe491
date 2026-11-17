"""Archive a finished block (experiment-ops skill): gzip -k every JSONL under runs/<block>/ and write/update
runs/MANIFEST.json with path, sha256, bytes and line count of each raw and gzipped file. Files > 90 MB must be
attached to a GitHub release (gh release create data-<block>-v1 ...); the manifest marks them.
Usage: uv run python scripts/archive_block.py main
"""

from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIMIT = 90 * 1024 * 1024


def sha(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 24):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    block = sys.argv[1]
    d = ROOT / "runs" / block
    man_path = ROOT / "runs" / "MANIFEST.json"
    man = json.loads(man_path.read_text()) if man_path.exists() else {"files": {}}
    for p in sorted(d.rglob("*.jsonl")):
        gz = p.with_suffix(p.suffix + ".gz")
        with open(p, "rb") as src, gzip.open(gz, "wb", compresslevel=9) as dst:
            shutil.copyfileobj(src, dst)
        with open(p, "rb") as fh:
            lines = sum(1 for _ in fh)
        for f in (p, gz):
            rel = str(f.relative_to(ROOT))
            man["files"][rel] = {
                "sha256": sha(f),
                "bytes": f.stat().st_size,
                "lines": lines if f == p else None,
                "release_asset_required": f.stat().st_size > LIMIT,
            }
            print(rel, man["files"][rel])
    man_path.write_text(json.dumps(man, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
