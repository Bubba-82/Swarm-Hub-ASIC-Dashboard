#!/usr/bin/env python3
"""Build the v1.18.1.8 test-build live update for every program from v1.18.0 on (portable zip / exe 1.18.0,
1.18.1, 1.18.1.1 ... 1.18.1.5).

    python tools/build_v11818_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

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
             "nk_poolstats.py", "nk_ops.py", "nk_ui11817.py",
             "nk_facts.py", "nk_prices.py", "nk_ui11818.py", "nk_layout.py", "nk_layout_ui.py"]  # v1.18.1.8
VERSION = "1.18.1.8"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1.8 (test build): AI firmware answers fixed, HexOS false update flag fixed, coin prices, Edit layout"
NOTES = """# Miner Hearth v1.18.1.8 (test build)

Also includes everything from v1.18.1.7 and earlier.

- **The AI helper names the firmware each miner reports** (for example HexOS on a Bitaxe Gamma). Firmware questions are
  answered by Miner Hearth's own code, and an answer that gives a machine the wrong firmware is replaced. Invented
  places such as "Settings > Global Caps & Targets > Firmware Update" are caught.
- **No false "update available" for HexOS.** A fork (HexOS ...) or an unknown fork is not compared with the stock
  ESP-Miner release; Fleet health says "update check not available for HexOS".
- **Coins to track (prices):** Settings > Network Stats & Firmware Notices. Mined coins plus the ten highest-priced
  coins; default BTC only. CoinGecko, no key, at most every 10 min.
- **Edit layout:** the top-toolbar button opens an editor for every panel: show / hide, move (arrows or drag), full or
  half width, start collapsed, and the fields inside a panel. Display only; saved with the settings and backups.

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
    ap = argparse.ArgumentParser(prog="build_v11818_update")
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
