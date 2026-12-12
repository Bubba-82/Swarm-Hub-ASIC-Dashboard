#!/usr/bin/env python3
"""Build the v1.18.1.7 test-build live update for every program from v1.18.0 on (portable zip / exe 1.18.0,
1.18.1, 1.18.1.1 ... 1.18.1.5).

    python tools/build_v11817_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

The package holds every program file changed since v1.18.0 (an applied update replaces the one before, and the
v1.18.0 updater has no "keep the files of the earlier update" merge). With --baseline the build checks that
against the v1.18.0 source and that every imported module exists. New modules (nk_uimap.py, nk_uimap_gen.py,
nk_aiextra.py, nk_ui11817.py; nk_tls.py, nk_cacerts.py, nk_ai.py, nk_ai_kb.py, nk_ui11812.py, nk_verdicts.py,
nk_hostpc.py, nk_ui11814.py, and nk_userstats.py / nk_ui11811.py from v1.18.1.1) ship inside the package. The
CPU-temperature library (hostpc/lhm/*.dll) can't be live-updated; it comes with the portable zip only.
nk_update.py and miner_dashboard.py can't be live-updated; their v1.18.1 changes come with the portable zip only."""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

APP_FILES = ["autotune.py", "miner_hearth.py", "dashboard.py", "braiins_api.py", "nk_compat.py", "nk_extras.py", "nk_faults.py",
             "nk_net.py", "nk_poolfeed.py", "nk_ui117.py", "nk_ui118.py", "nk_ui19.py", "nk_userstats.py", "nk_ui11811.py",
             "nk_tls.py", "nk_cacerts.py", "nk_ai.py", "nk_ui11812.py", "nk_ai_kb.py", "nk_verdicts.py", "nk_hostpc.py",
             "nk_ui11814.py", "nk_ui.py", "nk_uimap.py", "nk_uimap_gen.py", "nk_aiextra.py", "nk_ui11816.py",
             "nk_poolstats.py", "nk_ops.py", "nk_ui11817.py"]
VERSION = "1.18.1.7"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1.7 (test build): fleet health, early warnings, power cost, internet check, repair log, weekly summary"
NOTES = """# Miner Hearth v1.18.1.7 (test build)

Also includes everything from v1.18.1.6, v1.18.1.5, v1.18.1.4, v1.18.1.3 and v1.18.1.2.

- **The AI helper no longer says an online machine is offline.** One explicit ONLINE / OFFLINE line per machine, old
  alerts and notes are marked as past, state questions are answered from the live status, contradicting answers replaced.
- The daily report's Flagged and What to check parts are always Miner Hearth's own; the AI only writes What changed.
- The Ollama model field is a dropdown of installed models (name and size); a hint for very small models.
- **Fleet health panel**: nodes (sync %, height vs headers, peers in/out, behind), whether the solo pool gets new work,
  disk space, early hardware warnings, power cost per day, solo odds, firmware, coin suggestions, this week's summary.
- **Early warnings** from slow trends (temperatures, fans, error / reject rate, one hashboard, VR on Axes), TOU-aware.
- **Peak / off-peak electricity prices** (empty by default), HeliosPool network difficulty for solo odds (off by default).
- **Internet check** (off by default): one "Internet down" event, pool alerts held back and listed once when it is back.
- **Repair log** per machine (Details → Repair log), **weekly summary**, **scheduled settings backups** (off by default).
- **Braiins Pool** account stats with a read-only token kept on this computer; eCash Avalanche note on block alerts.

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
    ap = argparse.ArgumentParser(prog="build_v11817_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Test build: fleet health, early warnings, TOU prices, internet check, repair log, weekly summary, backups. Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
