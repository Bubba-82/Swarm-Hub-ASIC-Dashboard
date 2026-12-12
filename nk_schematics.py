"""v1.19.0: open-source board schematics bundled for offline viewing in the Board test points tab.

Only schematics whose upstream repository licence allows redistribution are bundled (CERN-OHL-S-2.0 for the Bitaxe
boards, GPL-3.0 for the Lucky Miner LV07). Every file is pinned by SHA-256 and checked before it is served. Bitmain
(Antminer S19) material is never bundled: those boards keep their link-only guide links.

The files live in ``schematics/`` next to the program. They are served read-only, and only by id from the table below
(never by a path from the request).
"""
from __future__ import annotations

import hashlib
import threading
from pathlib import Path
from typing import Any, Optional

CERN = {"spdx": "CERN-OHL-S-2.0", "name": "CERN Open Hardware Licence v2, Strongly Reciprocal",
        "url": "https://ohwr.org/cern_ohl_s_v2.txt", "file": "LICENSE-CERN-OHL-S-2.0.txt"}
GPL3 = {"spdx": "GPL-3.0", "name": "GNU General Public License v3.0", "url": "https://www.gnu.org/licenses/gpl-3.0.txt",
        "file": "LICENSE-GPL-3.0.txt"}

_GAMMA = ("bitaxeorg/bitaxeGamma", "https://github.com/bitaxeorg/bitaxeGamma", "f04c421e28d2c7b5b8db8a6ac4ae3801cae59384")
_HEX = ("bitaxeorg/ultraHex", "https://github.com/bitaxeorg/ultraHex", "e5909785f64ac11794c1a3ce7a91cc48778312b3")
_LV07 = ("Luckyminer888/LV07-Hardware", "https://github.com/Luckyminer888/LV07-Hardware", "417e23d3eea4d2b49913382bd0600dd41a6e21dd")


def _entry(sid: str, boards: list[str], title: str, repo: tuple, upstream_file: str, sha: str, pages: int, size: int,
           lic: dict, author: str, note: str = "") -> dict[str, Any]:
    return {"id": sid, "boards": boards, "title": title, "file": sid + ".pdf", "sha256": sha, "pages": pages, "size": size,
            "repo": repo[0], "repo_url": repo[1], "commit": repo[2], "upstream_file": upstream_file,
            "source_url": f"{repo[1]}/blob/{repo[2]}/{upstream_file}", "license": lic, "author": author, "note": note}


SCHEMATICS: list[dict[str, Any]] = [
    _entry("bitaxe-gamma-601", ["bitaxe-gamma-601"], "Bitaxe Gamma 601 schematic", _GAMMA, "bitaxeGamma601-schematic.pdf",
           "565a16be9dc0354764ada7356593e85fe02c4d6cbf89952efcce7367a8c1aaf6", 5, 521970, CERN, "Skot / the Bitaxe project (bitaxeorg)"),
    _entry("bitaxe-hex-302", ["bitaxe-hex-30x"], "Bitaxe Hex v302 schematic (the repo's working version)", _HEX, "bitaxeHex-302-schematic.pdf",
           "293f40873b180c42ee73148a6eeee6528ad917e373dc18e99e38d7e3c0dd45d4", 7, 900245, CERN, "Dennis Millard / the Bitaxe project (bitaxeorg)",
           "The ultraHex readme lists v302 as the working version."),
    _entry("bitaxe-hex-304", ["bitaxe-hex-30x"], "Bitaxe Hex v304 schematic (the repo's newest layout)", _HEX, "bitaxeHex-304-schematic.pdf",
           "8dffd714ba72405c46b93b3e66add1c34dc57e8773621cf67125696f4c95c880", 7, 370241, CERN, "Dennis Millard / the Bitaxe project (bitaxeorg)",
           "The ultraHex readme says v304 has a Vcore output-capacitance problem."),
    _entry("bitaxe-hex-300", ["bitaxe-hex-30x"], "Bitaxe Hex v300 schematic", _HEX, "bitaxeHex-300-schematic.pdf",
           "1f57c69e596f1a3142eb7394f81654beaa98aec6a8311528747eacc2124ee89c", 7, 881858, CERN, "Dennis Millard / the Bitaxe project (bitaxeorg)"),
    _entry("bitaxe-hex-301", ["bitaxe-hex-30x"], "Bitaxe Hex v301 schematic", _HEX, "bitaxeHex-301-schematic.pdf",
           "44fbce9ebf67d9427b0c9ebf099c417fdf3e6b1ef1c9f6bae40a3fa61fded28a", 7, 889298, CERN, "Dennis Millard / the Bitaxe project (bitaxeorg)"),
    _entry("bitaxe-hex-303", ["bitaxe-hex-30x"], "Bitaxe Hex v303 schematic", _HEX, "bitaxeHex-303-schematic.pdf",
           "0a0e689193bf2ad769fcfbf9c062e3a9c7ba434899f671513a372b311b16b7ea", 7, 360119, CERN, "Dennis Millard / the Bitaxe project (bitaxeorg)"),
    _entry("luckyminer-lv07", ["luckyminer-lv07"], "Lucky Miner LV07 schematic", _LV07, "Schematic/LV07.pdf",
           "ba95ee531e2fa0e8442c966376c17d162daf0b378c3f8e6527fb1f4f39b645db", 4, 149639, GPL3, "Luckyminer888 (Lucky Miner)"),
]
BY_ID = {s["id"]: s for s in SCHEMATICS}

# Boards with open-source designs but no schematic PDF in their repository (KiCad source files only), so nothing is
# bundled for them. The board test points still cite the design files.
NO_PDF = {
    "bitaxe-supra-403": ("bitaxeorg/bitaxeSupra", "https://github.com/bitaxeorg/bitaxeSupra"),
    "bitaxe-ultra-205": ("bitaxeorg/bitaxeUltra", "https://github.com/bitaxeorg/bitaxeUltra"),
    "nerdqaxe-plus": ("shufps/qaxe", "https://github.com/shufps/qaxe"),
    "nerdqaxe-plusplus": ("shufps/qaxe", "https://github.com/shufps/qaxe"),
    "nerdoctaxe-gamma-rev3": ("Patsch91/NerdOCTAXE-Gamma", "https://github.com/Patsch91/NerdOCTAXE-Gamma"),
}
NO_PDF_NOTE = ("The designer publishes this board as KiCad source files only; there is no schematic PDF to bundle. "
               "Open the files in KiCad from the repository.")

_lock = threading.Lock()
_ok_cache: dict[tuple, bool] = {}


def schematics_dirs() -> list[Path]:
    dirs: list[Path] = []
    try:
        import autotune as _at
        dirs += [Path(_at.BUNDLE_DIR) / "schematics", Path(_at.SCRIPT_DIR) / "schematics"]
    except Exception:  # noqa: BLE001
        pass
    dirs.append(Path(__file__).resolve().parent / "schematics")
    return dirs


def _find(entry: dict[str, Any], dirs: Optional[list[Path]] = None) -> Optional[Path]:
    for d in dirs or schematics_dirs():
        f = d / entry["file"]
        try:
            if f.is_file():
                return f
        except OSError:
            continue
    return None


def _verified(entry: dict[str, Any], f: Path) -> bool:
    try:
        st = f.stat()
        key = (entry["id"], str(f), st.st_size, int(st.st_mtime))
    except OSError:
        return False
    with _lock:
        if key in _ok_cache:
            return _ok_cache[key]
    try:
        data = f.read_bytes()
        ok = data[:5] == b"%PDF-" and hashlib.sha256(data).hexdigest() == entry["sha256"]
    except OSError:
        ok = False
    with _lock:
        _ok_cache[key] = ok
    return ok


def is_available(entry: dict[str, Any]) -> bool:
    f = _find(entry)
    return bool(f and _verified(entry, f))


def read_pdf(sid: str) -> Optional[bytes]:
    """The PDF for an allow-listed id, or None (unknown id, file missing or changed). The id is only a dictionary key."""
    entry = BY_ID.get(sid) if isinstance(sid, str) else None
    if entry is None:
        return None
    f = _find(entry)
    if f is None or not _verified(entry, f):
        return None
    try:
        return f.read_bytes()
    except OSError:
        return None


def public_view(entry: dict[str, Any]) -> dict[str, Any]:
    lic = entry["license"]
    return {"id": entry["id"], "title": entry["title"], "pages": entry["pages"], "size": entry["size"], "available": is_available(entry),
            "url": "/api/nk/schematics/" + entry["id"], "repo": entry["repo"], "repo_url": entry["repo_url"], "source_url": entry["source_url"],
            "commit": entry["commit"][:7], "license": lic["spdx"], "license_name": lic["name"], "license_url": lic["url"],
            "author": entry["author"], "note": entry["note"]}


def for_board(board_id: str) -> dict[str, Any]:
    """{'items': [...], 'note': str, 'attribution': str} for one board; items is empty when nothing is bundled."""
    items = [public_view(s) for s in SCHEMATICS if board_id in s["boards"]]
    note = ""
    if not items and board_id in NO_PDF:
        repo, url = NO_PDF[board_id]
        note = NO_PDF_NOTE + f" ({repo}: {url})"
    return {"items": items, "note": note}


def catalog() -> dict[str, Any]:
    return {"ok": True, "schematics": [public_view(s) for s in SCHEMATICS]}


def response(route: str, method: str = "GET") -> Optional[tuple[int, bytes, str]]:
    """Handle GET /api/nk/schematics[/<id>]. Returns None for other routes."""
    import json
    if route == "/api/nk/schematics":
        return 200, json.dumps(catalog()).encode("utf-8"), "application/json"
    prefix = "/api/nk/schematics/"
    if not route.startswith(prefix):
        return None
    sid = route[len(prefix):]
    pdf = read_pdf(sid) if sid in BY_ID else None
    if pdf is None:
        return 404, json.dumps({"ok": False, "error": "no such bundled schematic"}).encode("utf-8"), "application/json"
    return 200, pdf, HeaderedType("application/pdf", {"Content-Disposition": f'inline; filename="{BY_ID[sid]["file"]}"',
                                                        "X-Content-Type-Options": "nosniff"})


class HeaderedType(str):
    """A content type that carries extra response headers (the dashboard server sends them; plain strings send none)."""

    def __new__(cls, ctype: str, headers: dict[str, str]):
        o = super().__new__(cls, ctype)
        o.headers = dict(headers)
        return o
