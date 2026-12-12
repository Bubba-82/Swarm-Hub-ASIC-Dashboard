"""Swarm Hub launcher for Linux and macOS builds (PyInstaller one-folder / AppImage / .app).

Keeps the user's data out of the read-only program folder: config.json, userdata/ and logs/ live in
  Linux:  $XDG_DATA_HOME/swarm-hub  (default ~/.local/share/swarm-hub)
  macOS:  ~/Library/Application Support/Swarm Hub
On first start the shipped config.json (with "devices": []) is copied there; an existing Miner Hearth data folder
(~/.local/share/miner-hearth or ~/Library/Application Support/Miner Hearth) is used as the starting point if found.
Then it runs the normal program (autotune.py --dashboard --open-browser).
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def data_dir() -> tuple:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
        return base / "Swarm Hub", base / "Miner Hearth"
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "swarm-hub", base / "miner-hearth"


def bundle_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def main() -> int:
    new, old = data_dir()
    if not new.exists() and old.is_dir():
        shutil.copytree(old, new, ignore=shutil.ignore_patterns("updates", "app.lock", "instance.json"))
    new.mkdir(parents=True, exist_ok=True)
    cfg = new / "config.json"
    if not cfg.exists():
        shutil.copy2(bundle_dir() / "config.json", cfg)
    sys.path.insert(0, str(bundle_dir()))
    import autotune
    args = sys.argv[1:] or ["--dashboard", "--open-browser"]
    return autotune.main(["--config", str(cfg)] + args)


if __name__ == "__main__":
    raise SystemExit(main())
