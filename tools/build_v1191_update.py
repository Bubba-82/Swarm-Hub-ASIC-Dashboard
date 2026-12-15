#!/usr/bin/env python3
"""Build the Swarm Hub v1.19.1 live update for every program from v1.18.0 on (Miner Hearth 1.18.0 ... 1.18.1.9).

    python tools/build_v1190_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

The package holds every program module (an applied update replaces the one before, and the v1.18.0 updater has no
merge), including the board test-point modules (nk_testpoints.py, nk_tp*.py) and the new v1.19.0 modules
(nk_wallet.py, nk_ui1190.py). The package format id stays "miner-hearth-update" so a Miner Hearth 1.18.x updater accepts
it. nk_update.py and miner_dashboard.py can't be live-updated (they run inside the exe); the exe keeps its old file name
(MinerHearth.exe) after a live update, and the window, page and notifications say Swarm Hub. The Bitmain overlay
(nk_tpdata_bitmain.py) is never included unless nk_tpconfig.BITMAIN_VALUES is on.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

NOT_LIVE = {"nk_update.py", "nk_tpdata_bitmain.py"}
CORE = ["autotune.py", "miner_hearth.py", "dashboard.py", "braiins_api.py", "scanner.py"]


def app_files() -> list[str]:
    mods = sorted(p.name for p in ROOT.glob("nk_*.py") if p.name not in NOT_LIVE)
    return CORE + mods


APP_FILES = app_files()
VERSION = "1.19.1"
MIN_APP = "1.18.0"
TITLE = "Swarm Hub v1.19.1: built-in Repair library (Zeus Mining + Revolve Labs), S19 temperature-sensor guide"
NOTES = """# Swarm Hub v1.19.1

- **Built-in Repair library:** search a model, symptom or fault code for repair and troubleshooting steps
  (Antminer, Whatsminer, IceRiver, ElphaPex, Avalon, Innosilicon and more; 130 fault codes), in Swarm Hub's own words
  with links to the Zeus Mining and Revolve Labs pages. Open it from Troubleshoot, Board test points or the AI helper.
- **S19-family temperature-sensor circuit:** what the sensors are, how they are read and what to check.

Also includes everything from v1.19.0:

Miner Hearth is now **Swarm Hub**. Your settings, layout and machines carry over (userdata/miner_hearth.json is
copied to userdata/swarm_hub.json on the first start; the old file is kept).

- **Wallet balances panel:** enter a coin and an amount (no addresses) and see the live fiat value and the total.
- **Minimal machine cards:** by default the cards show hashrate, best difficulty (session / all-time), temperatures,
  last share, session time, power, efficiency and shares. Turn any other field back on in Edit layout.
  (Your own saved card choices are kept.)
- **Help & support:** questions or problems? Message **bubba_82** on Discord (badge at the top and in the footer).
- Board test points show the open-source schematic details with an online link. The offline PDF viewer (the `schematics`
  folder) comes with the full installer / portable zip; a live-update package can't carry PDFs.
- Includes the v1.18.1.9 panel collapse / expand and the board test points & troubleshooting guides.

Press **Quick restart** after applying. **Roll back** returns to the version before.
"""


def assemble(folder: Path) -> Path:
    folder = Path(folder)
    (folder / "app").mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        shutil.copy2(ROOT / name, folder / "app" / name)
    if (ROOT / "nk_adapters").is_dir():
        shutil.copytree(ROOT / "nk_adapters", folder / "app" / "nk_adapters", ignore=shutil.ignore_patterns("__pycache__", "__init__.py", "*.pyc"))  # the updater refuses __init__.py
    (folder / "NOTES.md").write_text(NOTES, encoding="utf-8")
    return folder


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="build_v1191_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Swarm Hub v1.19.1: Repair library + v1.19.0 (new name, wallet balances, minimal cards). Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
