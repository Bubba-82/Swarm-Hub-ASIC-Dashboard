#!/usr/bin/env python3
"""Build the v1.18.0 live update for v1.17.1 (mining pool on each node card).

    python tools/build_v118_update.py <out.zip> [--key my-update-key.txt]

The package holds the changed program files (app/*.py: need Quick restart) and NOTES.md."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APP_FILES = ["autotune.py", "dashboard.py", "nk_nodes.py", "nk_poolstats.py", "nk_ui118.py"]
VERSION = "1.18.0"
MIN_APP = "1.17.1"
TITLE = "Miner Hearth v1.18.0: mining pool on each node"
NOTES = """# Miner Hearth v1.18.0

- Node cards now show the mining on that node: connected workers, total hashrate, shares, best share,
  round progress, blocks found and a list of workers.
- The ckpool that uses the node is found automatically (Docker containers, read-only, or usual ckpool folders).
  If it isn't found, set **Pool log folder** on the node (Settings > Node Monitoring).
- For a node on this computer, its debug.log size and cache are shown too.

Press **Quick restart** after applying. **Roll back** returns to v1.17.1.
"""


def assemble(folder: Path) -> Path:
    folder = Path(folder)
    (folder / "app").mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        shutil.copy2(ROOT / name, folder / "app" / name)
    (folder / "NOTES.md").write_text(NOTES, encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="build_v118_update")
    ap.add_argument("out")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Mining pool (ckpool) workers and hashrate on each node card. Needs Quick restart."]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
