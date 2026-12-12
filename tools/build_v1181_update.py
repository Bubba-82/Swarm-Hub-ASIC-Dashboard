#!/usr/bin/env python3
"""Build the v1.18.1 live update for the v1.18.0 program (portable zip / exe 1.18.0).

    python tools/build_v1181_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

An applied update replaces the one before, so the package holds every program file changed since v1.18.0.
With --baseline the build checks that against the v1.18.0 source and that every imported module exists.
Not in the package (they can't be live-updated; they come with the v1.18.1 portable zip): nk_update.py (the
updater: version check against the running version, merging, import check) and miner_dashboard.py (start-up
crash log)."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APP_FILES = ["autotune.py", "miner_hearth.py", "nk_extras.py", "nk_ui19.py"]
VERSION = "1.18.1"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1: fixes"
NOTES = """# Miner Hearth v1.18.1

- Hashrate-drop alerts no longer fire when a time-of-use (or quiet-hours) window lowers a machine's clock or
  power target on purpose: the expected hashrate follows the window's limit, with a 15-minute settling time
  after a change. Real drops below the lowered expectation are still reported.
- Antminers on Braiins OS / CGMiner: the session best share is the active pool's Best Share, the same value the
  miner shows, also after switching back to a pool used earlier. The best share since the miner started
  (all pools) is shown next to it, and the diagnostics export includes the session-best details.

Press **Quick restart** after applying. **Roll back** returns to v1.18.0.
The live-update fixes themselves come with the v1.18.1 portable zip.
"""


def assemble(folder: Path) -> Path:
    folder = Path(folder)
    (folder / "app").mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        shutil.copy2(ROOT / name, folder / "app" / name)
    (folder / "NOTES.md").write_text(NOTES, encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="build_v1181_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Fixes: hashrate alerts during time-of-use windows; Antminer session best share. Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
