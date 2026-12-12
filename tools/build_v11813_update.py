#!/usr/bin/env python3
"""Build the v1.18.1.3 test-build live update for every program from v1.18.0 on (portable zip / exe 1.18.0,
1.18.1 or 1.18.1.1).

    python tools/build_v11813_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

The package holds every program file changed since v1.18.0 (an applied update replaces the one before, and the
v1.18.0 updater has no "keep the files of the earlier update" merge). With --baseline the build checks that
against the v1.18.0 source and that every imported module exists. New modules (nk_tls.py, nk_cacerts.py,
nk_ai.py, nk_ai_kb.py, nk_ui11812.py, and nk_userstats.py / nk_ui11811.py from v1.18.1.1) ship inside the package.
nk_update.py and miner_dashboard.py can't be live-updated; their v1.18.1 changes (updater merge/import check,
start-up crash log) come with the portable zip only."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APP_FILES = ["autotune.py", "miner_hearth.py", "dashboard.py", "braiins_api.py", "nk_compat.py", "nk_extras.py", "nk_faults.py",
             "nk_net.py", "nk_poolfeed.py", "nk_ui117.py", "nk_ui118.py", "nk_ui19.py", "nk_userstats.py", "nk_ui11811.py",
             "nk_tls.py", "nk_cacerts.py", "nk_ai.py", "nk_ui11812.py", "nk_ai_kb.py"]
VERSION = "1.18.1.3"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1.3 (test build): Braiins power fixes, best-share session, smarter AI helper"
NOTES = """# Miner Hearth v1.18.1.3 (test build)

Also includes everything from v1.18.1.2 (pool stats certificate fix, Restart button, AI helper).

- **Best share (Antminers):** the card shows **Session** and **All-time**. Session counts from the later of the
  miner's last boot and its last pool switch (remembered across Miner Hearth restarts); Bitaxe / NerdAxe too.
- **Braiins power target:** when Braiins holds less power than asked, the card says why in plain words
  (Dynamic Power Scaling, tuner still profiling, cooling limit, above the miner's maximum, ...).
- **After a time-of-use window ends:** the power target goes straight back in one step, Braiins gets a few
  minutes to ramp, and a ramp is no longer mistaken for "Braiins is capping".
- **Pool user stats:** the workers list stays open; inactive workers hide behind "show N inactive".
- **AI helper:** explains in plain words, formats numbers like the dashboard (3.89G), and has a built-in
  beginner guide to mining terms.
- Rename / Restart / Remove stay on one line.

Press **Quick restart** after applying. **Roll back** returns to the version before.
"""


def assemble(folder: Path) -> Path:
    folder = Path(folder)
    (folder / "app").mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        shutil.copy2(ROOT / name, folder / "app" / name)
    (folder / "NOTES.md").write_text(NOTES, encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="build_v11813_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Test build: Braiins power reasons and time-of-use exit fix, best-share session, workers list, AI helper coaching. Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
