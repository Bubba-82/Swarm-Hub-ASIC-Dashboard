#!/usr/bin/env python3
"""Build (and optionally sign) a Swarm Hub live-update package.

    python tools/make_update.py genkey  my-update-key.txt          # once; keep the secret key file private
    python tools/make_update.py build   <folder> <out.zip> --version 1.17.1 --min-app 1.17.0 \
                                        [--title "..."] [--notes "..."] [--key my-update-key.txt]

<folder> holds only updatable files, laid out like the package:
    coins.json, plugins/<name>.py, ui/<file>.css|js|..., app/<module>.py, app/nk_adapters/<name>.py, NOTES.md

v1.18.1: --baseline <source folder of the program the update is for> (e.g. the 1.18.0 release source) makes the
build check that (1) every program file that differs from that baseline is in the package (an applied update
replaces the one before, so a package must hold everything changed since the installed program) and (2) every
module the package imports is in the package, the baseline or Python's standard library.
Share the .zip and its SHA-256 (printed); people who trust you add your public key in Settings > Live Updates.
"""

from __future__ import annotations

import argparse
import os
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))
import nk_update  # noqa: E402

# third-party modules bundled in the Windows program (imported inside try blocks anyway)
BUNDLED_EXTRA = {"webview", "clr", "winsound", "winreg", "msvcrt", "_winapi", "ctypes"}


def _bitmain_values(tree: Path) -> bool:
    try:
        return re.search(r"^BITMAIN_VALUES\s*=\s*True\b", (Path(tree) / "nk_tpconfig.py").read_text(encoding="utf8"), re.M) is not None
    except OSError:
        return False


def program_files(tree: Path) -> dict[str, Path]:
    """Updatable program files of a source tree, as package paths (app/<module>.py, app/nk_adapters/<x>.py)."""
    tree = Path(tree)
    out: dict[str, Path] = {}
    for f in sorted(tree.glob("*.py")):
        rel = f"app/{f.name}"
        if f.name == "nk_tpdata_bitmain.py" and not _bitmain_values(tree):  # link-only builds never carry the overlay
            continue
        if nk_update.classify(rel) == "app":
            out[rel] = f
    for f in sorted((tree / "nk_adapters").glob("*.py")):
        rel = f"app/nk_adapters/{f.name}"
        if nk_update.classify(rel) == "app":
            out[rel] = f
    return out


def changed_since(baseline: Path, tree: Path = ROOT) -> list[str]:
    """Program files of `tree` that are new or different compared with `baseline`."""
    base = program_files(baseline)
    return [rel for rel, f in program_files(tree).items() if rel not in base or base[rel].read_bytes() != f.read_bytes()]


def check_against_baseline(folder: Path, baseline: Path, tree: Path = ROOT) -> list[str]:
    """Problems that would make the package fail on the program built from `baseline` (empty list = fine)."""
    folder = Path(folder)
    have = {f.relative_to(folder).as_posix() for f in folder.rglob("*.py") if "__pycache__" not in f.parts}
    problems = [f"{rel} changed since the baseline but is not in the package" for rel in changed_since(baseline, tree) if rel not in have]
    bodies = {rel: (folder / rel).read_bytes() for rel in have}
    base_mods = {f.stem for f in Path(baseline).glob("*.py")} | ({"nk_adapters"} if (Path(baseline) / "nk_adapters").is_dir() else set())
    std = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    miss = nk_update.missing_imports(bodies, base_mods | std | BUNDLED_EXTRA, has_module=lambda n: False)
    problems += [f"the package imports {m}, which is neither in the package nor in the baseline program" for m in miss]
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="make_update")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("genkey", help="create an Ed25519 signing key")
    g.add_argument("keyfile")
    b = sub.add_parser("build", help="build a package from a folder")
    b.add_argument("folder")
    b.add_argument("out")
    b.add_argument("--version", required=True)
    b.add_argument("--min-app", default="")
    b.add_argument("--max-app", default="")
    b.add_argument("--title", default="")
    b.add_argument("--notes", default="")
    b.add_argument("--key", default="", help="secret key file from 'genkey' (signs the package)")
    b.add_argument("--baseline", default="", help="source folder of the program version this update is for")
    a = ap.parse_args(argv)
    if a.cmd == "genkey":
        sk = secrets.token_bytes(32)
        p = Path(a.keyfile)
        if p.exists():
            print(f"{p} already exists; not overwritten", file=sys.stderr)
            return 1
        p.write_text(sk.hex() + "\n", encoding="utf-8")
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
        print("secret key written to", p)
        print("public key (share this):", nk_update.ed25519_public_key(sk).hex())
        return 0
    if a.baseline:
        probs = check_against_baseline(Path(a.folder), Path(a.baseline))
        if probs:
            for p in probs:
                print("ERROR:", p, file=sys.stderr)
            return 2
    sk = Path(a.key).read_text(encoding="utf-8").strip() if a.key else ""
    res = nk_update.build_package(Path(a.folder), Path(a.out), a.version, a.min_app, a.max_app, a.title, a.notes, sk)
    print(f"{a.out}: {res['files']} file(s), sha256 {res['sha256']}" + (" (signed)" if sk else " (unsigned)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
