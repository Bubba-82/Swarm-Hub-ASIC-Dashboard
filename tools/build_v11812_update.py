#!/usr/bin/env python3
"""Build the v1.18.1.2 test-build live update for every program from v1.18.0 on (portable zip / exe 1.18.0,
1.18.1 or 1.18.1.1).

    python tools/build_v11812_update.py <out.zip> [--baseline <v1.18.0 source folder>] [--key my-update-key.txt]

The package holds every program file changed since v1.18.0 (an applied update replaces the one before, and the
v1.18.0 updater has no "keep the files of the earlier update" merge). With --baseline the build checks that
against the v1.18.0 source and that every imported module exists. New modules (nk_tls.py, nk_cacerts.py,
nk_ai.py, nk_ui11812.py, and nk_userstats.py / nk_ui11811.py from v1.18.1.1) ship inside the package.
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
             "nk_tls.py", "nk_cacerts.py", "nk_ai.py", "nk_ui11812.py"]
VERSION = "1.18.1.2"
MIN_APP = "1.18.0"
TITLE = "Miner Hearth v1.18.1.2 (test build): pool stats fix, Restart button, AI helper"
NOTES = """# Miner Hearth v1.18.1.2 (test build)

- **Pool user stats fixed on Windows:** Miner Hearth now brings its own list of trusted certificate authorities
  (Mozilla's), so HTTPS to HeliosPool and solo.ckpool.org works even when Windows hasn't downloaded the
  Let's Encrypt root yet. Each pool card shows the last error (e.g. "SSL certificate error", "HTTP 404") and
  Settings -> Pool user stats -> **Test pool connections** checks every pool server.
- **Restart** button on each machine (asks "Are you sure?" first): AxeOS and Braiins OS+.
- The machine's **IP address** opens its own web page in your browser.
- **Best share** values in a calm blue.
- **Braiins power target:** when the miner keeps a lower power limit than asked (Dynamic Power Scaling or
  cooling settings), Miner Hearth says so on the card and stops nudging the target up.
- **AI helper and daily report** (off by default, Settings -> AI helper & daily report): a read-only helper
  you can ask about your machines, with a local Ollama model or an OpenAI-compatible API.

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
    ap = argparse.ArgumentParser(prog="build_v11812_update")
    ap.add_argument("out")
    ap.add_argument("--baseline", default="", help="source folder of v1.18.0 (checks the package is complete)")
    ap.add_argument("--key", default="")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import make_update
    with tempfile.TemporaryDirectory() as td:
        src = assemble(Path(td) / "pkg")
        args = ["build", str(src), a.out, "--version", VERSION, "--min-app", MIN_APP, "--title", TITLE,
                "--notes", "Test build: pool stats certificates fix, Restart button, AI helper (opt-in). Needs Quick restart."]
        if a.baseline:
            args += ["--baseline", a.baseline]
        if a.key:
            args += ["--key", a.key]
        return make_update.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
