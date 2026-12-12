#!/usr/bin/env python3
"""Build the v1.18.1.5 test-build live update for every program from v1.18.0 on (portable zip / exe 1.18.0,
1.18.1, 1.18.1.1, 1.18.1.2 or 1.18.1.3).

    python tools/build_v11815_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

The package holds every program file changed since v1.18.0 (an applied update replaces the one before, and the
v1.18.0 updater has no "keep the files of the earlier update" merge). With --baseline the build checks that
against the v1.18.0 source and that every imported module exists. New modules (nk_tls.py, nk_cacerts.py,
nk_ai.py, nk_ai_kb.py, nk_ui11812.py, nk_verdicts.py, nk_hostpc.py, nk_ui11814.py, and nk_userstats.py / nk_ui11811.py from v1.18.1.1)
ship inside the package. The CPU-temperature library (hostpc/lhm/*.dll) can't be live-updated; it comes with the
portable zip only (the This PC card then says "library not found" for CPU temperature).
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
             "nk_tls.py", "nk_cacerts.py", "nk_ai.py", "nk_ui11812.py", "nk_ai_kb.py", "nk_verdicts.py", "nk_hostpc.py",
             "nk_ui11814.py", "nk_ui.py"]
VERSION = "1.18.1.5"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1.5 (test build): pasted stats links that open a web page, block alerts without a machine"
NOTES = """# Miner Hearth v1.18.1.5 (test build)

Also includes everything from v1.18.1.4, v1.18.1.3 and v1.18.1.2.

- **Other pool (pasted stats link):** answers made of several JSON objects (NDJSON, as ckpool / HeliosPool send), a
  byte-order mark, or JSON sent as text/plain are read. When the pasted link opens a web page, Miner Hearth maps known
  stats pages to their JSON data: HeliosPool `stats-<coin>.heliospool.com/users/<address>` and
  `heliospool.com/...?...address=` are read from the stats site's own JSON
  `https://stats-<coin>.heliospool.com/api/users/<address>` (or the regional APIs); ckpool solo, Public Pool, and JSON
  links written in the page. If nothing works, the
  error says which links were tried and which link to paste instead.
- **Block Found / Block Confirmed alerts** no longer show a "Machine:" line. The worker name is exactly the one the pool
  lists for the block (for example a hashrate rental's own worker name).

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
    ap = argparse.ArgumentParser(prog="build_v11815_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Test build: pasted stats links that open a web page, block alerts without a machine. Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
