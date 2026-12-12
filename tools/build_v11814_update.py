#!/usr/bin/env python3
"""Build the v1.18.1.4 test-build live update for every program from v1.18.0 on (portable zip / exe 1.18.0,
1.18.1, 1.18.1.1, 1.18.1.2 or 1.18.1.3).

    python tools/build_v11814_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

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
             "nk_ui11814.py"]
VERSION = "1.18.1.4"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1.4 (test build): This PC card, targets up to 1000 MHz / 1300 mV, code-checked AI diagnostics"
NOTES = """# Miner Hearth v1.18.1.4 (test build)

Also includes everything from v1.18.1.3 and v1.18.1.2.

- **This PC card** (off until you turn it on in Settings → This PC): NVIDIA GPU temperature, fan, power and load
  (nvidia-smi), optional CPU temperature (needs administrator; the library comes with the portable zip only), and a
  miner on this PC (nheqminer started with `-a <port>`): Sol/s and shares. Alerts for a hot GPU and the miner going offline.
- **Global targets** can be set by hand up to 1000 MHz and 1300 mV (defaults stay 850 MHz / 1250 mV). A clear warning
  shows above the machine's stock settings (Bitaxe Gamma 525 MHz / 1150 mV) and above the safe range.
- **AI diagnostics fixed:** Miner Hearth checks every reading itself (OK / warm / hot ...) against each machine's own
  limits, never compares a Gamma with an Antminer, and the AI only explains what is flagged. "Run diagnostics" builds the
  report from these checks. Answers that say things like "64 °C is above 72 °C" are caught.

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
    ap = argparse.ArgumentParser(prog="build_v11814_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Test build: This PC card, higher manual targets with warnings, code-checked AI diagnostics. Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
