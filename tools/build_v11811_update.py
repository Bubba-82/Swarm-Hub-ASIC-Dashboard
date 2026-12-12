#!/usr/bin/env python3
"""Build the v1.18.1.1 test-build live update for the v1.18.1 program (portable zip / exe 1.18.1).

    python tools/build_v11811_update.py <out.zip> [--baseline <v1.18.1 source folder>] [--key my-update-key.txt]

The package holds every program file changed since v1.18.1 (an applied update replaces the one before). With
--baseline the build checks that against the v1.18.1 source and that every imported module exists. New modules
(nk_userstats.py, nk_ui11811.py) ship inside the package. nk_update.py and miner_dashboard.py are unchanged."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APP_FILES = ["autotune.py", "miner_hearth.py", "dashboard.py", "nk_userstats.py", "nk_ui11811.py", "nk_faults.py", "nk_compat.py"]
VERSION = "1.18.1.1"
MIN_APP = "1.18.1"
TITLE = "Miner Hearth v1.18.1.1 (test build): pool user stats"
NOTES = """# Miner Hearth v1.18.1.1 (test build)

- **Pool user stats** (off until you turn it on in Settings -> Pool user stats): Miner Hearth reads your stats
  from the pool each of your machines is mining on and shows them in a new "Pool user stats" section, plus a
  "Pool sees ... vs miner" line on each machine's card.
- Works with no setup for HeliosPool (all regions added up), solo.ckpool.org (also eusolo / ausolo), solo.cat,
  OCEAN, solopool.org (also XEC) and public-pool.io (and self-hosted Public Pool on your network).
- Any other pool: Settings -> Pool user stats -> "Other pool (paste a stats link)".
- Addresses are shortened on screen and in logs and left out of diagnostics and backups.

Press **Quick restart** after applying. **Roll back** returns to v1.18.1.
"""


def assemble(folder: Path) -> Path:
    folder = Path(folder)
    (folder / "app").mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        shutil.copy2(ROOT / name, folder / "app" / name)
    (folder / "NOTES.md").write_text(NOTES, encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="build_v11811_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.1 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Test build: pool user stats (opt-in). Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
