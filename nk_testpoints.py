"""v1.18.1.9: board test points and guided troubleshooting, answered by code from shipped data.

* ``nk_tpdata`` (generated): boards, test points, readings, sources, conflicts. Every number has a source and a confidence;
  entries without a published value say "no verified value" - nothing is ever invented.
* ``nk_tpguides`` (generated): troubleshooting guides. A step names the live data it reads and the test-point *roles* it needs.
* Bitmain-guide-derived values are link-only in the shipped data (page reference + link, no figure). ``nk_tpconfig.BITMAIN_VALUES``
  plus the separate overlay module ``nk_tpdata_bitmain`` can put them back; see docs/BOARD_TEST_POINTS.md.
* The guide evaluator reads the live snapshot (fields below), skips steps that don't apply to the machine, and quotes the table.
  The AI (if on) only explains the finished result in plain words; ``postcheck`` removes any test-point value it states that
  is not in the table.
"""
from __future__ import annotations

import copy
import re
import threading
from typing import Any, Callable, Iterable, Optional

import nk_schematics
import nk_tpconfig

MODE_LABEL = {
    "dc_volts_powered": "powered: DC volts",
    "resistance_unpowered": "unpowered: resistance",
    "diode_mode_unpowered": "unpowered: diode mode",
    "frequency_powered": "powered: frequency / scope",
    "scope_powered": "powered: scope",
}
ORIGIN_LABEL = {"design": "design file", "community": "community", "bitmain": "Bitmain guide"}
CONF_RANK = {"design_file": 0, "official_guide": 1, "datasheet": 1, "derived": 2, "community": 3}
GENERAL_SAFETY = [
    "Unplug the machine before any resistance or diode-mode reading, and wait for the capacitors to drain.",
    "Never probe chip pins while the board is powered. Measure only at the listed test points and capacitor ends.",
    "These values come from published design files, repair guides and community reports. Treat them as a comparison with a known-good board, not as pass/fail limits.",
]
REV31_NOTE = ("There is no 'Rev 3.1' design file for the NerdOCTAxe. These test points come from the Rev 3.0 and Rev 3.4 design files, "
              "so compare the part numbers on your board with the ones shown before you trust a value.")
BOARD_NOTES = {"nerdoctaxe-gamma-rev3": REV31_NOTE}
BITMAIN_LINK_NOTE = ("Bitmain's repair guides are copyrighted. Swarm Hub lists which test points the guide covers, with the page, and links to it; "
                     "the figures themselves are in the guide (not copied here). Community values, where they exist, are shown in full.")

_lock = threading.Lock()
_cache: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# data loading (with the optional Bitmain overlay)
# ---------------------------------------------------------------------------
def merge_overlay(base: dict[str, Any], ov: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of the link-only data with the overlay's Bitmain-derived material put back."""
    d = copy.deepcopy(base)
    rd = ov.get("readings") or {}
    for b in d["boards"]:
        for f, v in (ov.get("board") or {}).get(b["board_id"], {}).items():
            b[f] = copy.deepcopy(v)
        for t in b["test_points"]:
            for i, r in enumerate(t["readings"]):
                if r["rid"] in rd:
                    full = copy.deepcopy(rd[r["rid"]])
                    full.update({"rid": r["rid"], "hidden": False})
                    t["readings"][i] = full
            for key, txt in (ov.get("text") or {}).items():
                tid, _, field = key.partition("|")
                if tid != t["id"]:
                    continue
                if ":" in field:
                    f, idx = field.split(":")
                    t[f][int(idx)] = txt
                else:
                    t[field] = txt
            if t["id"] in (ov.get("tp_sources") or {}):
                t["sources"] = copy.deepcopy(ov["tp_sources"][t["id"]])
    for c in d["conflicts"]:
        for idx, v in ((ov.get("conflicts") or {}).get(c["id"]) or {}).items():
            c["values"][int(idx)] = dict(copy.deepcopy(v), hidden=False)
    for sid, extra in (ov.get("sources") or {}).items():
        if sid in d["sources"] and extra.get("license"):
            d["sources"][sid]["license"] = extra["license"]
    d["policy"] = dict(d["policy"], rules=[r for r in d["policy"]["rules"] if "link-only" not in r] +
                       ["Bitmain guide values are shown (overlay installed and nk_tpconfig.BITMAIN_VALUES is True)."])
    d["bitmain_values"] = True
    return d


def _load_overlay() -> Optional[dict[str, Any]]:
    if not getattr(nk_tpconfig, "BITMAIN_VALUES", False):
        return None
    try:
        import nk_tpdata_bitmain as m
    except Exception:  # noqa: BLE001 - overlay not installed: stay link-only
        return None
    ov = getattr(m, "OVERLAY", None)
    return ov if isinstance(ov, dict) else None


def data() -> dict[str, Any]:
    with _lock:
        d = _cache.get("data")
        if d is None:
            import nk_tpdata
            base = nk_tpdata.DATA
            ov = _load_overlay()
            d = merge_overlay(base, ov) if ov else dict(copy.deepcopy(base), bitmain_values=False)
            _cache["data"] = d
        return d


def reset_cache() -> None:
    with _lock:
        _cache.clear()


def guides_doc() -> dict[str, Any]:
    import nk_tpguides
    return nk_tpguides.GUIDES


def bitmain_mode() -> str:
    return "values" if data().get("bitmain_values") else "link-only"


# ---------------------------------------------------------------------------
# views
# ---------------------------------------------------------------------------
def _fmt_num(x: Any) -> str:
    if x is None:
        return ""
    if isinstance(x, (int, float)):
        return f"{x:g}"
    return str(x)


def expected_str(r: dict[str, Any]) -> str:
    if r.get("expected_text"):
        return str(r["expected_text"])
    e = r.get("expected")
    if not e:
        return ""
    u = e.get("unit") or ""
    if e.get("min") is not None and e.get("max") is not None:
        return f"{_fmt_num(e['min'])}-{_fmt_num(e['max'])} {u}".strip()
    if e.get("nominal") is not None:
        return f"{_fmt_num(e['nominal'])} {u}".strip()
    return ""


def _source_view(d: dict[str, Any], c: dict[str, Any]) -> dict[str, Any]:
    s = d["sources"].get(c["source_id"]) or {}
    return {"id": c["source_id"], "title": s.get("title") or c["source_id"], "url": s.get("url") or "", "ref": c.get("ref") or "", "page": c.get("page"),
            "kind": s.get("kind") or ""}


def reading_view(d: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    hidden = bool(r.get("hidden"))
    return {"rid": r.get("rid"), "origin": r["origin"], "origin_label": ORIGIN_LABEL.get(r["origin"], r["origin"]), "label": r.get("label") or "",
            "expected": r.get("expected"), "expected_text": expected_str(r), "tolerance": r.get("tolerance") or "", "confidence": r.get("confidence") or "",
            "derivation": r.get("derivation") or "", "extra": r.get("extra") or "", "hidden": hidden, "has_value": bool(r.get("expected")) and not hidden,
            "sources": [_source_view(d, c) for c in r.get("sources") or []]}


def tp_view(d: dict[str, Any], t: dict[str, Any]) -> dict[str, Any]:
    rs = [reading_view(d, r) for r in t["readings"]]
    valued = [r for r in rs if r["has_value"]]
    if valued:
        state = "value"
        conf = min(valued, key=lambda r: CONF_RANK.get(r["confidence"], 9))["confidence"]
    elif any(r["hidden"] for r in rs):
        state, conf = "link_only", "official_guide"
    else:
        state, conf = "no_value", "no_verified_value"
    return {"id": t["id"], "short_id": t["id"].split(":", 1)[1], "name": t["test_point"], "location": t.get("location") or "", "net": t.get("net") or "",
            "mode": t["mode"], "mode_label": MODE_LABEL.get(t["mode"], t["mode"]), "powered": t["mode"].endswith("powered") and not t["mode"].endswith("unpowered"),
            "reference": t.get("reference") or "", "abnormal": list(t.get("abnormal") or []), "roles": list(t.get("roles") or []), "notes": t.get("notes") or "",
            "state": state, "confidence": conf, "readings": rs,
            "sources": [_source_view(d, c) for c in t.get("sources") or []]}


def board_view(d: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    tps = [tp_view(d, t) for t in b["test_points"]]
    bm = any(r["hidden"] for t in tps for r in t["readings"])
    safety = list(b.get("safety") or []) or list(GENERAL_SAFETY)
    conflicts = []
    for c in d["conflicts"]:
        if b["board_id"] in c["boards"]:
            conflicts.append({"id": c["id"], "topic": c["topic"], "values": [dict(v, origin_label=ORIGIN_LABEL.get(v["origin"], v["origin"]),
                                                                              source=_source_view(d, {"source_id": v["source_id"], "page": v.get("page"), "ref": v.get("page") or ""}) if v.get("source_id") else None)
                                                                         for v in c["values"]]})
    notes = [BOARD_NOTES[b["board_id"]]] if b["board_id"] in BOARD_NOTES else []
    if bm:
        notes.append(BITMAIN_LINK_NOTE)
    return {"board_id": b["board_id"], "name": b["name"], "revision": b.get("revision") or "", "chip": b.get("chip") or "", "chip_count": b.get("chip_count"),
            "input": b.get("input") or "", "topology": b.get("topology") or "", "firmware_note": b.get("firmware_note") or "",
            "safety": safety, "notes": notes, "schematics": nk_schematics.for_board(b["board_id"]), "test_points": tps, "conflicts": conflicts, "link_only": bm,
            "sources": [_source_view(d, {"source_id": s, "ref": ""}) for s in b.get("sources") or []],
            "counts": {"test_points": len(tps), "with_value": sum(1 for t in tps if t["state"] == "value"),
                       "link_only": sum(1 for t in tps if t["state"] == "link_only"), "no_value": sum(1 for t in tps if t["state"] == "no_value")}}


def catalog() -> dict[str, Any]:
    """Everything the 'Board test points' view needs, grouped by device type. Safety banners come first."""
    d = data()
    boards = [board_view(d, b) for b in d["boards"]]
    by_type: dict[str, list[str]] = {}
    for b in d["boards"]:
        for t in b["app_device_types"]:
            by_type.setdefault(t, []).append(b["board_id"])
    return {"ok": True, "bitmain_mode": bitmain_mode(), "banner": GENERAL_SAFETY, "modes": MODE_LABEL, "boards": boards, "by_type": by_type,
            "no_public_data": d["no_public_data"], "policy": d["policy"]["rules"], "no_value_text": d["policy"]["no_value"], "generated": d["generated"]}


# ---------------------------------------------------------------------------
# which board is this machine?
# ---------------------------------------------------------------------------
# (regex on the model / name text, board ids). First match wins; Antminer S19-class machines also get the APW12 PSU.
_BOARD_KEYS: list[tuple[str, list[str]]] = [
    (r"qaxe\s*(?:\+\+|plus\s*plus)|nerdqaxe\s*pp", ["nerdqaxe-plusplus"]),
    (r"qaxe\s*(?:\+|plus)", ["nerdqaxe-plus"]),
    (r"octaxe|octa\s*axe|nerdocta", ["nerdoctaxe-gamma-rev3"]),
    (r"lv\s*07", ["luckyminer-lv07"]),
    (r"\bs19\s*j\s*pro|s19jpro", ["antminer-s19jpro-bm1362", "bitmain-apw12"]),
    (r"\bs19\s*pro|s19pro", ["antminer-s19pro-bm1398", "bitmain-apw12"]),
    (r"\bs19\b", ["antminer-s19-bm1398", "bitmain-apw12"]),
    (r"supra", ["bitaxe-supra-403"]),
    (r"ultra", ["bitaxe-ultra-205"]),
    (r"\bhex\b|ultrahex", ["bitaxe-hex-30x"]),
    (r"gamma|\b601\b", ["bitaxe-gamma-601"]),
]
_TYPE_DEFAULT = {"gamma": ["bitaxe-gamma-601"], "nerdoctaxe": ["nerdoctaxe-gamma-rev3"]}
_TYPE_CANDIDATES = {
    "gamma": ["bitaxe-gamma-601", "bitaxe-supra-403", "bitaxe-ultra-205", "bitaxe-hex-30x"],
    "nerdaxe": ["nerdqaxe-plus", "nerdqaxe-plusplus"],
    "axeos-generic": ["bitaxe-supra-403", "bitaxe-ultra-205", "bitaxe-hex-30x", "luckyminer-lv07"],
    "antminer": ["antminer-s19pro-bm1398", "antminer-s19jpro-bm1362", "antminer-s19-bm1398", "bitmain-apw12"],
}


def boards_for_text(text: str) -> list[str]:
    t = str(text or "").lower()
    for rx, ids in _BOARD_KEYS:
        if re.search(rx, t):
            return list(ids)
    return []


def boards_for_device(dev: dict[str, Any]) -> dict[str, Any]:
    """{'ids': [...], 'exact': bool, 'why': str}. exact=False means several boards are possible for this machine type."""
    text = " ".join(str(dev.get(k) or "") for k in ("model", "board", "hostname", "name"))
    ids = boards_for_text(" ".join(str(dev.get(k) or "") for k in ("model", "board")))
    if not ids:
        ids = boards_for_text(text) if dev.get("type") in {"nerdaxe", "axeos-generic", "antminer", "nerdoctaxe"} else []
    typ = str(dev.get("type") or "")
    if ids:
        return {"ids": ids, "exact": True, "why": "matched from the model the machine reports"}
    if typ in _TYPE_DEFAULT and typ == "nerdoctaxe":
        return {"ids": _TYPE_DEFAULT[typ], "exact": True, "why": "NerdOCTAxe machine"}
    cand = _TYPE_CANDIDATES.get(typ) or []
    if typ == "gamma" and re.search(r"gamma", str(dev.get("model") or ""), re.I):
        return {"ids": ["bitaxe-gamma-601"], "exact": True, "why": "Bitaxe Gamma"}
    return {"ids": cand, "exact": False, "why": "the machine doesn't report which board revision it has; the possible boards are listed"}


def _board(d: dict[str, Any], bid: str) -> Optional[dict[str, Any]]:
    return next((b for b in d["boards"] if b["board_id"] == bid), None)


# ---------------------------------------------------------------------------
# live data fields (the logical names guides use) and the evaluator
# ---------------------------------------------------------------------------
def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _dev(c: dict[str, Any], k: str) -> Any:
    return (c.get("dev") or {}).get(k)


def _ratio(c: dict[str, Any]) -> Optional[float]:
    cur = _num(_dev(c, "hashrate_ghs"))
    ref = _num(_dev(c, "expected_hashrate_ghs")) or _num(_dev(c, "hashrate_1h_ghs"))
    if cur is None or not ref or ref <= 0:
        return None
    return cur / ref


def _over(c: dict[str, Any], v: str, lim: str) -> Optional[bool]:
    a, m = _num(_dev(c, v)), _num(_dev(c, lim))
    if a is None or not m or m <= 0:
        return None
    return a >= m


def _power_capped(c: dict[str, Any]) -> Optional[bool]:
    dev = c.get("dev") or {}
    if (dev.get("tou") or {}).get("limited") or dev.get("bos_tou_active"):
        return True
    return False


def _reject_pct(c: dict[str, Any]) -> Optional[float]:
    a, r = _num(_dev(c, "shares_accepted")), _num(_dev(c, "shares_rejected"))
    if a is None or r is None or a + r <= 0:
        return None
    return round(r / (a + r) * 100, 2)


def _fans(c: dict[str, Any]) -> list[float]:
    f = _dev(c, "fan_rpms")
    return [float(x) for x in f if isinstance(x, (int, float))] if isinstance(f, list) else []


def _nodes(c: dict[str, Any]) -> list[dict[str, Any]]:
    n = c.get("nodes") or {}
    return [x for x in (n.get("nodes") if isinstance(n, dict) else []) or [] if isinstance(x, dict)]


def _node_lag(c: dict[str, Any]) -> Optional[int]:
    best = None
    for n in _nodes(c):
        m = n.get("metrics") or {}
        if isinstance(m.get("blocks"), int) and isinstance(m.get("headers"), int):
            lag = m["headers"] - m["blocks"]
            best = lag if best is None else max(best, lag)
    return best


def _node_pick(c: dict[str, Any], key: str, fn: Callable[[list[Any]], Any]) -> Any:
    vals = [(n.get("metrics") or {}).get(key) for n in _nodes(c)]
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return fn(vals) if vals else None


def _no_share_min(c: dict[str, Any]) -> float:
    try:
        return float(((c.get("settings") or {}).get("alerts") or {}).get("no_shares", {}).get("minutes", 30))
    except (TypeError, ValueError):
        return 30.0


def _no_share_alert(c: dict[str, Any]) -> Optional[bool]:
    ls = _num(_dev(c, "last_share_seconds"))
    if ls is None:
        return None
    return ls > _no_share_min(c) * 60


def _ai(c: dict[str, Any], k: str) -> Any:
    return (c.get("ai") or {}).get(k)


FIELDS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "online": lambda c: _dev(c, "online"),
    "uptime_sec": lambda c: _num(_dev(c, "uptime_sec")),
    "wifi_rssi": lambda c: _num(_dev(c, "wifi_rssi")),
    "hashrate_ghs": lambda c: _num(_dev(c, "hashrate_ghs")),
    "hashrate_1h_ghs": lambda c: _num(_dev(c, "hashrate_1h_ghs")),
    "expected_hashrate_ghs": lambda c: _num(_dev(c, "expected_hashrate_ghs")),
    "hashrate_ratio": _ratio,
    "power_capped": _power_capped,
    "tou_limited": lambda c: bool((_dev(c, "tou") or {}).get("limited")),
    "bos_tou_active": lambda c: bool(_dev(c, "bos_tou_active")),
    "power_limit_w": lambda c: _num(_dev(c, "power_limit_w")),
    "power_w": lambda c: _num(_dev(c, "power_w")),
    "power_vs_limit_pct": lambda c: (round(_num(_dev(c, "power_w")) / _num(_dev(c, "power_limit_w")) * 100, 1)
                                     if _num(_dev(c, "power_w")) is not None and _num(_dev(c, "power_limit_w")) else None),
    "asic_temp_c": lambda c: _num(_dev(c, "asic_temp_c")),
    "asic_max_c": lambda c: _num(_dev(c, "asic_max_c")),
    "asic_over_limit": lambda c: _over(c, "asic_temp_c", "asic_max_c"),
    "vr_temp_c": lambda c: _num(_dev(c, "vr_temp_c")),
    "vr_max_c": lambda c: _num(_dev(c, "vr_max_c")),
    "vr_over_limit": lambda c: _over(c, "vr_temp_c", "vr_max_c"),
    "chip_temps": lambda c: (_dev(c, "chip_temps") or None),
    "sensor_suspect": lambda c: _dev(c, "sensor_suspect"),
    "error_pct": lambda c: _num(_dev(c, "error_pct")),
    "error_high_pct": lambda c: _num(_dev(c, "error_high_pct")),
    "error_high": lambda c: (None if _num(_dev(c, "error_pct")) is None or _num(_dev(c, "error_high_pct")) is None
                             else _num(_dev(c, "error_pct")) > _num(_dev(c, "error_high_pct"))),
    "fan_rpms": lambda c: (_fans(c) or None),
    "fan_zero": lambda c: (None if not _fans(c) else any(x <= 0 for x in _fans(c))),
    "fan_min_rpm": lambda c: (min(_fans(c)) if _fans(c) else None),
    "shares_accepted": lambda c: _num(_dev(c, "shares_accepted")),
    "shares_rejected": lambda c: _num(_dev(c, "shares_rejected")),
    "shares_stale": lambda c: _num(_dev(c, "shares_stale")),
    "reject_pct": _reject_pct,
    "ping_rtt_ms": lambda c: _num(_dev(c, "ping_rtt_ms")),
    "ping_loss": lambda c: _num(_dev(c, "ping_loss")),
    "stratum_disconnects": lambda c: _num(_dev(c, "stratum_disconnects")),
    "using_fallback_stratum": lambda c: _dev(c, "using_fallback_stratum"),
    "pool_configured": lambda c: (None if _dev(c, "pool_url") is None else bool(str(_dev(c, "pool_url")).strip())),
    "last_share_seconds": lambda c: _num(_dev(c, "last_share_seconds")),
    "no_share_minutes": _no_share_min,
    "no_share_alert": _no_share_alert,
    "input_voltage": lambda c: _num(_dev(c, "input_voltage")),
    "core_voltage_mv": lambda c: _num(_dev(c, "core_voltage_mv")),
    "core_voltage_actual_mv": lambda c: _num(_dev(c, "core_voltage_actual_mv")),
    "chain_count": lambda c: (len(_dev(c, "boards")) if isinstance(_dev(c, "boards"), list) and _dev(c, "boards") else None),
    "chain_asic_counts": lambda c: None,
    "chain_missing": lambda c: ("bitmain:chain_missing" in (c.get("fault_keys") or [])) or None,
    "node_count": lambda c: len(_nodes(c)) if c.get("nodes") is not None else None,
    "node_ok": lambda c: (None if not _nodes(c) or all(n.get("ok") is None for n in _nodes(c)) else all(bool(n.get("ok")) for n in _nodes(c) if n.get("ok") is not None)),
    "node_blocks": lambda c: _node_pick(c, "blocks", min),
    "node_headers": lambda c: _node_pick(c, "headers", max),
    "node_behind_blocks": _node_lag,
    "node_progress_pct": lambda c: _node_pick(c, "progress_pct", min),
    "node_ibd": lambda c: (None if not _nodes(c) else any(bool((n.get("metrics") or {}).get("ibd")) for n in _nodes(c))),
    "app_version": lambda c: c.get("version"),
    "ai_enabled": lambda c: _ai(c, "enabled"),
    "ai_provider": lambda c: _ai(c, "provider"),
    "ai_last_ok": lambda c: _ai(c, "last_ok"),
}
_OPS: dict[str, Callable[[Any, Any], bool]] = {"==": lambda a, b: a == b, "!=": lambda a, b: a != b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
                                              "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b}
FIELD_LABELS = {
    "online": "online", "uptime_sec": "uptime (s)", "wifi_rssi": "Wi-Fi signal (dBm)", "hashrate_ghs": "hashrate (GH/s)", "hashrate_1h_ghs": "1 h average (GH/s)",
    "expected_hashrate_ghs": "expected hashrate (GH/s)", "hashrate_ratio": "hashrate vs reference", "asic_temp_c": "chip temp (°C)", "asic_max_c": "chip limit (°C)",
    "vr_temp_c": "regulator temp (°C)", "vr_max_c": "regulator limit (°C)", "error_pct": "error rate (%)", "error_high_pct": "error limit (%)",
    "reject_pct": "rejected (%)", "shares_accepted": "accepted", "shares_rejected": "rejected", "last_share_seconds": "seconds since last share",
    "no_share_minutes": "'no shares' alert (min)", "power_w": "power (W)", "power_limit_w": "power limit (W)", "fan_rpms": "fans (rpm)",
    "node_behind_blocks": "node behind (blocks)", "node_blocks": "node blocks", "node_headers": "node headers", "node_progress_pct": "node sync (%)",
}


def field_value(name: str, ctx: dict[str, Any]) -> Any:
    fn = FIELDS.get(name)
    if fn is None:
        return None
    try:
        return fn(ctx)
    except Exception:  # noqa: BLE001 - bad snapshot value: treat as no data
        return None


def _cond(cd: dict[str, Any], ctx: dict[str, Any]) -> Optional[bool]:
    v = field_value(cd["field"], ctx)
    if v is None:
        return None
    try:
        return bool(_OPS[cd["op"]](v, cd.get("value")))
    except TypeError:
        return None


def make_ctx(snap: dict[str, Any], name: Optional[str], ai: Optional[dict[str, Any]] = None, version: str = "") -> dict[str, Any]:
    """Build the evaluator's input from an AI snapshot (``Hub.ai_snapshot``) and, optionally, one machine."""
    dev = None
    for d in snap.get("devices") or []:
        if isinstance(d, dict) and name and str(d.get("name")) == name:
            dev = d
    keys = list(((snap.get("fault_keys") or {}).get(name or "")) or [])
    return {"dev": dev or {}, "name": name, "fault_keys": keys, "settings": snap.get("settings_raw") or {}, "nodes": snap.get("nodes"),
            "ai": ai or {}, "version": version or snap.get("version") or ""}


def _fmt_val(v: Any) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.3g}" if abs(v) < 1000 else f"{v:.0f}"
    if isinstance(v, list):
        return ", ".join(_fmt_val(x) for x in v[:6])
    return str(v)


def type_ok(step_or_guide: dict[str, Any], typ: str) -> Optional[str]:
    only, skip = step_or_guide.get("only_types"), step_or_guide.get("skip_types")
    if only and typ not in only:
        return "this step is for " + ", ".join(sorted(only)) + " machines"
    if skip and typ in skip:
        return "this step doesn't apply to " + typ + " machines"
    return None


def roles_rows(d: dict[str, Any], board_ids: Iterable[str], roles: list[str]) -> list[dict[str, Any]]:
    out = []
    for bid in board_ids:
        b = _board(d, bid)
        if not b:
            continue
        rows = [tp_view(d, t) for t in b["test_points"] if set(t.get("roles") or []) & set(roles)]
        if rows:
            out.append({"board_id": bid, "board": b["name"], "rows": rows, "notes": [BOARD_NOTES[bid]] if bid in BOARD_NOTES else []})
    return out


def ui_links(ids: Iterable[str], device: Optional[str] = None) -> list[dict[str, Any]]:
    """Places in the dashboard a step points to (validated against the UI map)."""
    import nk_uimap
    by_id = {e["id"]: e for e in nk_uimap.ENTRIES}
    out = []
    for i in ids:
        e = by_id.get(i)
        if e:
            out.append({"id": i, "label": e["label"], "where": e.get("where") or "", "anchor": e.get("anchor") or "", "device": device if e.get("kind") == "card" else None})
    return out


def evaluate_guide(guide_id: str, ctx: dict[str, Any]) -> dict[str, Any]:
    g = next((x for x in guides_doc()["guides"] if x["id"] == guide_id), None)
    if g is None:
        return {"ok": False, "error": "unknown guide"}
    d = data()
    dev = ctx.get("dev") or {}
    typ = str(dev.get("type") or "")
    bsel = boards_for_device(dev) if dev else {"ids": [], "exact": False, "why": ""}
    steps = []
    counts = {"found": 0, "ok": 0, "nodata": 0, "manual": 0, "skipped": 0}
    for s in g["steps"]:
        row = {"id": s["id"], "title": s["title"], "status": "manual", "text": s.get("note") or "", "values": {}, "boards": [], "ui": ui_links(s.get("ui") or [], ctx.get("name")),
               "skip_reason": ""}
        why = type_ok(s, typ) if typ else None
        if not why:
            for w in s.get("skip_when") or []:
                if _cond(w, ctx) is True:
                    why = w["reason"]
                    break
        if why:
            row.update(status="skipped", skip_reason=why, text="")
        else:
            for f in s.get("live_data") or []:
                v = field_value(f, ctx)
                if v is not None and f in FIELD_LABELS:
                    row["values"][FIELD_LABELS[f]] = _fmt_val(v)
            if s.get("check"):
                res = _cond(s["check"], ctx)
                if res is None:
                    row.update(status="nodata", text=s.get("if_nodata") or "Swarm Hub has no reading for this on this machine.")
                elif res:
                    row.update(status="found", text=s.get("if_true") or "")
                else:
                    row.update(status="ok", text=s.get("if_false") or "")
                if s.get("note") and row["status"] in {"found", "nodata"}:
                    row["text"] = (row["text"] + " " + s["note"]).strip()
            if s.get("roles"):
                row["boards"] = roles_rows(d, bsel["ids"], s["roles"])
                if row["status"] == "manual" and not row["boards"]:
                    row.update(status="skipped", skip_reason="no test points are published for this machine's board")
        counts[row["status"]] += 1
        steps.append(row)
    trig = [(_cond(t, ctx)) for t in g.get("triggers") or []]
    hw = any(s.get("roles") for s in g["steps"])
    return {"ok": True, "guide": {"id": g["id"], "title": g["title"], "intro": g.get("intro") or "", "scope": g["scope"]},
            "device": ctx.get("name"), "type": typ, "board_ids": bsel["ids"], "board_exact": bsel["exact"], "board_why": bsel["why"],
            "safety": _guide_safety(g, bsel["ids"], hw),
            "triggered": any(x is True for x in trig), "steps": steps, "counts": counts, "bitmain_mode": bitmain_mode()}


def _guide_safety(g: dict[str, Any], board_ids: list[str], hw: bool) -> list[str]:
    if not hw:
        return []
    out = [g["safety_banner"]] if g.get("safety_banner") else list(GENERAL_SAFETY[:2])
    for bid in board_ids:
        b = _board(data(), bid)
        for x in (b or {}).get("safety") or []:
            if x not in out:
                out.append(x)
    return out[:6]


def applicable_guides(ctx: dict[str, Any]) -> list[dict[str, Any]]:
    """Guides for this machine, the ones its live data or faults point at first."""
    dev = ctx.get("dev") or {}
    typ = str(dev.get("type") or "")
    keys = set(ctx.get("fault_keys") or [])
    out = []
    for g in guides_doc()["guides"]:
        if typ and typ not in g["applies_to"]:
            continue
        hit_fault = sorted(keys & set(g.get("fault_ids") or []))
        trig = any(_cond(t, ctx) is True for t in g.get("triggers") or [])
        out.append({"id": g["id"], "title": g["title"], "scope": g["scope"], "suggested": bool(hit_fault or trig),
                    "why": ([f"the machine reports fault {k}" for k in hit_fault] + (["its live readings match"] if trig else []))})
    out.sort(key=lambda x: (not x["suggested"], 0))
    return out


# ---------------------------------------------------------------------------
# plain-text rendering (what the chat answer, the drawer's "copy" and the AI explanation are built from)
# ---------------------------------------------------------------------------
CONF_LABEL = {"design_file": "design file", "official_guide": "official guide", "datasheet": "datasheet", "derived": "derived from the design",
              "community": "community report", "no_verified_value": "no verified value"}
STATUS_LABEL = {"found": "FOUND", "ok": "OK", "nodata": "NO DATA", "manual": "CHECK", "skipped": "SKIPPED"}


def _cite(s: dict[str, Any]) -> str:
    t = s["title"].split(" (")[0].split(": ")[0][:70]
    return f"{t}, {s['ref']}" if s.get("ref") else t


def render_tp(t: dict[str, Any], indent: str = "  ") -> list[str]:
    out = []
    head = f"{indent}- {t['name']} [{t['mode_label']}]"
    if t.get("reference"):
        head += f" (reference: {t['reference']})"
    out.append(head)
    for r in t["readings"]:
        src = _cite(r["sources"][0]) if r["sources"] else ""
        url = next((s["url"] for s in r["sources"] if s["url"]), "")
        if r["hidden"]:
            pg = "; ".join(sorted({s["page"] for s in r["sources"] if s.get("page")}))
            out.append(f"{indent}    {r['origin_label']}: the value is in Bitmain's guide{(' (' + pg + ')') if pg else ''} - not copied here. {url}".rstrip())
        elif r["has_value"] or r["expected_text"]:
            tol = f"; tolerance: {r['tolerance']}" if r["tolerance"] and r["tolerance"].lower() not in {"no verified value", "no tolerance given"} else ""
            ex = f" ({r['extra']})" if r["extra"] else ""
            out.append(f"{indent}    {r['origin_label']}: {r['expected_text']}{ex}{tol}; confidence: {CONF_LABEL.get(r['confidence'], r['confidence'])}; source: {src}")
        else:
            out.append(f"{indent}    {r['origin_label']}: no verified value - compare with a known-good board; confidence: {CONF_LABEL.get(r['confidence'], r['confidence'])}")
    if len({r["expected_text"] for r in t["readings"] if r["has_value"]}) > 1:
        out.append(f"{indent}    Sources give different values; both are shown. Use the one for your revision, or compare with a known-good board.")
    if t["abnormal"]:
        out.append(f"{indent}    If abnormal: " + " ".join(t["abnormal"][:2]))
    return out


def render_result(res: dict[str, Any]) -> str:
    if not res.get("ok"):
        return res.get("error") or "No answer."
    g = res["guide"]
    L = [f"{g['title']}" + (f" - {res['device']}" if res.get("device") else "")]
    for s in res.get("safety") or []:
        L.append("SAFETY: " + s)
    if res.get("board_ids") and res["type"]:
        L.append("Board: " + ", ".join(res["board_ids"]) + ("" if res["board_exact"] else f" (not certain: {res['board_why']})"))
    if g.get("intro"):
        L.append(g["intro"])
    n = 0
    for st in res["steps"]:
        if st["status"] == "skipped":
            continue
        n += 1
        L.append(f"{n}. [{STATUS_LABEL[st['status']]}] {st['title']}" + (f" - {st['text']}" if st["text"] else ""))
        if st["values"]:
            L.append("   Live: " + "; ".join(f"{k} {v}" for k, v in st["values"].items()))
        for b in st["boards"]:
            L.append(f"   Test points on {b['board']}:")
            for note in b["notes"]:
                L.append("   Note: " + note)
            for t in b["rows"]:
                L += render_tp(t, "   ")
    sk = [st for st in res["steps"] if st["status"] == "skipped"]
    if sk:
        L.append("Skipped (don't apply to this machine right now): " + "; ".join(f"{s['title']} ({s['skip_reason']})" for s in sk))
    return "\n".join(L)


def render_board(b: dict[str, Any], rows: Optional[list[dict[str, Any]]] = None) -> list[str]:
    L = [f"{b['name']} - {b['revision']}".strip(" -")]
    for note in b["notes"]:
        L.append("Note: " + note)
    for s in b["safety"][:3]:
        L.append("SAFETY: " + s)
    for t in (rows if rows is not None else b["test_points"]):
        L += render_tp(t, "")
    if b["conflicts"]:
        L.append("Where sources disagree (both values are shown above): " + "; ".join(c["topic"] for c in b["conflicts"][:4]))
    return L


# ---------------------------------------------------------------------------
# questions in the chat, answered by code
# ---------------------------------------------------------------------------
_TPQ = re.compile(r"(?i)test ?points?|\btp\d{1,3}\b|multimeter|diode[- ]mode|resistance to (?:ground|gnd)|\bohms?\b|schematic|should (?:read|measure|be)\b.*\b(?:volts?|ohms?|rail|vdd)\b|"
                  r"where (?:do i|to|can i) (?:measure|probe)|measure (?:the )?(?:core|input|vdd|rail|clock|voltage|resistance)|probe the board|board (?:voltages?|rails?)")
_TS_WORDS = re.compile(r"(?i)troubleshoot|trouble-?shoot|diagnos|\bfix(?:ing)?\b|repair|what'?s wrong|not working|doesn'?t work|how (?:do|can|to|should) i|steps? to|guide me|walk me")
_GUIDE_KEYS: list[tuple[str, str]] = [
    ("chain_missing", r"chain.*missing|missing.*chain|hash ?board.*(?:missing|not detected|not found)|find 0 asic"),
    ("asic_count_low", r"asic count|chips? (?:missing|low)|fewer chips|missing chips|bad chips"),
    ("core_rail_short", r"core.*short|short.*core|shorted|vdd.*short|short on the (?:core|board)"),
    ("no_chips", r"no chips|zero hash|0 hash|dead board|(?:doesn'?t|not|isn'?t|won'?t) (?:hash|hashing|mine|mining)|asics? not found|chips? not found"),
    ("no_shares", r"no shares|(?:not|isn'?t|aren'?t) (?:finding|submitting|getting|accepting) shares|zero shares"),
    ("rejected_stale", r"reject|stale"),
    ("overheating", r"overheat|too hot|running hot|high temp|temperature (?:alarm|warning|too high)"),
    ("hashrate_drop", r"hash ?rate.*(?:drop|low|down|fell|poor)|low hash ?rate|slow(?:er)? than"),
    ("power_capped", r"power cap|capped|braiins.*(?:power|tou)"),
    ("node_sync", r"node.*(?:sync|behind|stuck|stalled)|out of sync"),
    ("pool_stats_empty", r"pool stats.*(?:empty|blank|missing|nothing)|stats (?:are |is )?(?:empty|blank)"),
    ("app_update_startup", r"(?:update|upgrade|startup|start ?up|won'?t start|crash).*(?:app|miner hearth)|miner hearth.*(?:won'?t start|crash|update|upgrade)"),
    ("ollama", r"ollama|ai helper.*(?:connect|not working|error)|(?:can'?t|cannot) (?:connect|reach) .*ai"),
    ("offline", r"offline|unreachable|can'?t reach|won'?t connect|not connecting|not responding"),
]
_ROLE_WORDS: list[tuple[str, list[str]]] = [
    (r"core|vdd|asic voltage|chip voltage|domain", ["core_v", "core_ohms", "stage_ohms"]),
    (r"input|12 ?v|5 ?v|power in|supply|psu|vin", ["input_v", "input_ohms", "psu_out"]),
    (r"clock|clk|xin|crystal|oscillator", ["clock"]),
    (r"reset|rst|signal|data line|\bci\b|\bco\b|\bri\b|\bro\b|\bbi\b|\bbo\b|uart|serial", ["signals"]),
    (r"temp|thermal|sensor", ["temp_sensor"]),
    (r"fan|tach|rpm", ["fan"]),
    (r"diode", ["diode_sweep"]),
    (r"1\.?8 ?v|1v8|0\.?8 ?v|0v8|1\.?2 ?v|1v2|3\.?3 ?v|3v3|rail|ldo", ["rails"]),
    (r"boost", ["boost"]),
    (r"vref|reference voltage", ["ref_v"]),
    (r"pic|eeprom", ["pic_eeprom"]),
    (r"short|ohms?|resistance|continuity", ["input_ohms", "core_ohms", "stage_ohms"]),
]


def _device_names_in(q: str, snap: dict[str, Any]) -> list[str]:
    out = []
    for d in snap.get("devices") or []:
        n = str((d or {}).get("name") or "")
        if n and re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", q, re.I):
            out.append(n)
    return out


def match_guide(q: str) -> Optional[str]:
    for gid, rx in _GUIDE_KEYS:
        if re.search(rx, q, re.I):
            return gid
    return None


def is_testpoint_question(q: str) -> bool:
    return bool(_TPQ.search(q or ""))


def is_troubleshoot_question(q: str) -> bool:
    return bool(_TS_WORDS.search(q or "")) and match_guide(q) is not None


def fleet_summary(snap: dict[str, Any], ai: Optional[dict[str, Any]] = None, version: str = "") -> list[str]:
    L = ["Troubleshooting guides run on your machines' live readings. Open one with the Troubleshoot button on a machine card (or Details → Board test points for the tables)."]
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict) and d.get("name")]
    if not devs:
        L.append("No machines yet. Add or scan for machines first; the board test-point tables are still under any card's Details once one is added.")
    for d in devs:
        ctx = make_ctx(snap, str(d["name"]), ai, version)
        sug = [g for g in applicable_guides(ctx) if g["suggested"] and g["scope"] == "machine"]
        b = boards_for_device(d)
        bn = ", ".join((_board(data(), i) or {}).get("name", i) for i in b["ids"][:2]) + ("" if b["exact"] else " (board revision unknown)")
        L.append(f"- {d['name']} ({bn}): " + ("suggested: " + "; ".join(f"{g['title']} ({g['why'][0]})" for g in sug[:3]) if sug else "nothing in the live readings points at a guide right now."))
    return L


def answer_question(q: str, snap: dict[str, Any], ai: Optional[dict[str, Any]] = None, version: str = "") -> Optional[dict[str, Any]]:
    """None when the question isn't about test points / troubleshooting. Otherwise {'text', 'result'?} built by code."""
    q = str(q or "")
    names = _device_names_in(q, snap)
    tpq = is_testpoint_question(q)
    gid = match_guide(q) if (is_troubleshoot_question(q) or (tpq and _TS_WORDS.search(q))) else None
    if re.search(r"(?i)^\s*troubleshoot (?:my )?(?:machines?|miners?|fleet)\s*[.?!]*$", q):
        return {"text": "\n".join(fleet_summary(snap, ai, version))}
    if gid and not (tpq and not _TS_WORDS.search(q)):
        g = next(x for x in guides_doc()["guides"] if x["id"] == gid)
        if g["scope"] == "app":
            res = evaluate_guide(gid, make_ctx(snap, None, ai, version))
            return {"text": render_result(res), "result": res}
        devs = [d for d in snap.get("devices") or [] if isinstance(d, dict) and d.get("name")]
        targets = names or ([str(devs[0]["name"])] if len(devs) == 1 else [])
        if not targets:
            hits = [str(d["name"]) for d in devs if any(x["id"] == gid and x["suggested"] for x in applicable_guides(make_ctx(snap, str(d["name"]), ai, version)))]
            if len(hits) == 1:
                targets = hits
            else:
                return {"text": f"'{g['title']}' runs on one machine at a time. Which one? " + (", ".join(str(d["name"]) for d in devs[:12]) or "(no machines yet)")
                        + "\nOr use the Troubleshoot button on the machine's card."}
        parts, res = [], None
        for n in targets[:3]:
            dev = next((d for d in devs if d.get("name") == n), {})
            if dev.get("type") and dev["type"] not in g["applies_to"]:
                parts.append(f"{n}: '{g['title']}' isn't for {dev['type']} machines.")
                continue
            res = evaluate_guide(gid, make_ctx(snap, n, ai, version))
            parts.append(render_result(res))
        return {"text": "\n\n".join(parts), "result": res}
    if tpq:
        d = data()
        bids: list[str] = []
        for n in names:
            dev = next((x for x in snap.get("devices") or [] if x.get("name") == n), {})
            bids += [b for b in boards_for_device(dev)["ids"] if b not in bids]
        if not bids:
            bids = boards_for_text(q)
        if not bids:
            devs = [x for x in snap.get("devices") or [] if isinstance(x, dict)]
            if len(devs) == 1:
                bids = boards_for_device(devs[0])["ids"]
        if not bids:
            return {"text": "Which board? Name the machine (for example its name on the dashboard) or the model (Gamma, Supra, Ultra, Hex, NerdQAxe+, NerdQAxe++, NerdOCTAxe, LV07, S19, S19 Pro, S19j Pro). "
                            "The tables are also under Details → Board test points on every machine card."}
        want: set[str] = set()
        for rx, roles in _ROLE_WORDS:
            if re.search(rx, q, re.I):
                want.update(roles)
        ql = q.lower()
        unp = bool(re.search(r"unpowered|power(?:ed)? off|\bohms?\b|resistance|diode|short|continuity", ql))
        pwd = bool(re.search(r"\bpowered\b|running|\bvolts?\b|voltage|\bscope\b", ql)) and not unp
        L: list[str] = []
        for bid in bids[:3]:
            b = _board(d, bid)
            if not b:
                continue
            bv = board_view(d, b)
            rows = [t for t in bv["test_points"]
                    if (not want or set(t["roles"]) & want or t["short_id"].lower() in ql)
                    and (not unp or not t["powered"]) and (not pwd or t["powered"])]
            tok = re.findall(r"\btp\d{1,3}\b", ql)
            if tok:
                rows = [t for t in bv["test_points"] if any(x in t["short_id"].lower() or x in t["name"].lower() for x in tok)] or rows
            L.append(f"Board test points for {bv['name']} (from Swarm Hub's data; nothing is estimated):")
            if rows:
                L += render_board(bv, rows[:8])
                if len(rows) > 8:
                    L.append(f"...and {len(rows) - 8} more in Details → Board test points.")
            else:
                L.append("I don't have a published test point for that on this board. Test points I do have: " + "; ".join(t["name"] for t in bv["test_points"][:12]) + ".")
        return {"text": "\n".join(L)}
    return None


# ---------------------------------------------------------------------------
# post-check: the AI may not state a test-point value that isn't in the table
# ---------------------------------------------------------------------------
_VAL = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)\s?(mV|V\b|volts?\b|kΩ|MΩ|mΩ|Ω|k\s?ohms?\b|M\s?ohms?\b|ohms?\b)")
_CTX = re.compile(r"(?i)test ?points?|\btp\d{1,3}\b|multimeter|\bprobe|probing|\bmeasur|diode[- ]mode|to (?:ground|gnd)|continuity|schematic|repair guide|"
                  r"should (?:read|show|be around)|reads? (?:about|around)|expected (?:value|voltage|reading)|hash ?board")


def _base(num: float, unit: str) -> float:
    u = unit.strip()
    if u == "mV":
        return num / 1000.0
    if u == "mΩ":
        return num / 1000.0
    if u.startswith("k"):
        return num * 1e3
    if u.startswith("M") and u != "mΩ":
        return num * 1e6
    return num


_UNIT_RX = r"(mV|V\b|volts?\b|kΩ|MΩ|mΩ|Ω|k\s?ohms?\b|M\s?ohms?\b|ohms?\b)"
_RANGE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:-|–|—|to|and|/|\.\.)\s*(\d+(?:[.,]\d+)?)\s?" + _UNIT_RX)
_PM = re.compile(r"(?:±|\+/-)\s*(\d+(?:[.,]\d+)?)\s?" + _UNIT_RX)


def _f(x: str) -> float:
    return float(x.replace(",", "."))


def _pairs(text: str) -> set[float]:
    """Voltage / resistance values (in V / Ω) a piece of table text states, including both ends of ranges."""
    out: set[float] = set()
    t = str(text or "")
    for m in _VAL.finditer(t):
        out.add(_base(_f(m.group(1)), m.group(2)))
    for m in _RANGE.finditer(t):
        out.add(_base(_f(m.group(1)), m.group(3)))
        out.add(_base(_f(m.group(2)), m.group(3)))
    for m in _PM.finditer(t):
        out.add(_base(_f(m.group(1)), m.group(2)))
    return out


_UNIT_SCALE = {"V": 1.0, "mV": 1e-3, "Ω": 1.0, "kΩ": 1e3, "MΩ": 1e6, "mΩ": 1e-3, "A": None}


def allowed_numbers(board_ids: Optional[Iterable[str]] = None, extra_text: str = "", dev: Optional[dict[str, Any]] = None) -> set[float]:
    d = data()
    ids = set(board_ids or [b["board_id"] for b in d["boards"]])
    vals: set[float] = set()
    parts: list[str] = [extra_text, " ".join(GENERAL_SAFETY)]
    try:  # v1.19.1: the built-in repair library's community reference values are also published values
        import nk_repairkb
        parts.append(nk_repairkb.fact_text())
    except Exception:  # pragma: no cover - the library is optional for the post-check
        pass
    for b in d["boards"]:
        if b["board_id"] not in ids:
            continue
        parts += [b.get("input") or "", b.get("topology") or "", b.get("revision") or ""] + list(b.get("safety") or [])
        for t in b["test_points"]:
            parts += list(t.get("abnormal") or []) + [t.get("notes") or ""]
            for r in t["readings"]:
                if r.get("hidden"):
                    continue
                parts += [expected_str(r), r.get("tolerance") or "", r.get("extra") or "", r.get("derivation") or ""]
                e = r.get("expected") or {}
                sc = _UNIT_SCALE.get(e.get("unit") or "")
                if sc:
                    for k in ("nominal", "min", "max"):
                        if isinstance(e.get(k), (int, float)):
                            vals.add(float(e[k]) * sc)
    for c in d["conflicts"]:
        if ids & set(c["boards"]):
            parts += [v["text"] for v in c["values"] if not v.get("hidden")]
    for p in parts:
        vals |= _pairs(p)
    for k, sc in (("input_voltage", 1.0), ("core_voltage_mv", 1e-3), ("core_voltage_actual_mv", 1e-3)):
        v = _num((dev or {}).get(k))
        if v is not None:
            vals.add(v * sc)
    return vals


def _is_allowed(x: float, vals: set[float]) -> bool:
    if x == 0:
        return True
    return any(abs(v - x) <= max(1e-9, abs(x) * 1e-3) for v in vals)


def postcheck(text: str, snap: Optional[dict[str, Any]] = None, extra_allowed_text: str = "", board_ids: Optional[Iterable[str]] = None) -> tuple[str, list[str]]:
    """Replace sentences that state a test-point voltage / resistance that is not in the shipped table. Returns (text, problems)."""
    snap = snap or {}
    ids = list(board_ids) if board_ids else None
    if ids is None:
        ids = []
        for dv in snap.get("devices") or []:
            if isinstance(dv, dict):
                ids += [b for b in boards_for_device(dv)["ids"] if b not in ids]
        ids = ids or None
    dev = next((x for x in snap.get("devices") or [] if isinstance(x, dict)), None)
    # the allowed set always includes the boards the sentence itself names
    probs: list[str] = []
    out_lines = []
    toks_cache: dict[tuple, set[float]] = {}
    for line in str(text or "").split("\n"):
        sents = re.split(r"(?<=[.!?;])\s+", line) if len(line) > 3 else [line]
        fixed = []
        for s in sents:
            bad: list[str] = []
            if _CTX.search(s):
                named = boards_for_text(s)
                key = tuple(sorted(set(named) | set(ids or [])))
                if key not in toks_cache:
                    toks_cache[key] = allowed_numbers(key or None, extra_allowed_text, dev)
                claims: list[tuple[float, str]] = []
                for m in _VAL.finditer(s):
                    claims.append((_base(_f(m.group(1)), m.group(2)), m.group(0).strip()))
                for m in _RANGE.finditer(s):  # "4.5-5.5 V": both ends count
                    claims.append((_base(_f(m.group(1)), m.group(3)), f"{m.group(1)} {m.group(3)}"))
                for x, label in claims:
                    if not _is_allowed(x, toks_cache[key]) and label not in bad:
                        bad.append(label)
            if bad:
                probs.append("said " + ", ".join(bad[:3]) + " at a test point; that value is not in Swarm Hub's table")
                fixed.append("(Swarm Hub removed a test-point value that is not in its table: " + ", ".join(bad[:3]) +
                             ". Details → Board test points lists the published values, or says there is none.)")
            else:
                fixed.append(s)
        out_lines.append(" ".join(fixed))
    return "\n".join(out_lines), probs
