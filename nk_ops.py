#!/usr/bin/env python3
"""Swarm Hub v1.18.1.7: fleet health and running-cost helpers (stdlib only, no personal data).

Everything here is computed by Swarm Hub's own code from readings it already has; nothing changes a machine.

* Node health: disk space on the drives that hold node data and on the system drive; whether the solo pool (ckpool)
  is getting new work from its node (stale-template warning).
* Early hardware warnings from slow trends (hourly buckets over days): chips / boards warming up, fans spinning
  faster at the same clock, rising error / reject rate, one hashboard losing hashrate, VR temperature on Axes.
  Hours where a time-of-use or quiet window capped the machine are left out, and only hours at the same clock
  are compared.
* Power cost with flat or time-of-use (peak / off-peak) rates; solo block odds from HeliosPool's public pool-wide
  network difficulty (pool.status, never a per-wallet page); coin suggestions for Bitaxes (suggestion only).
* Internet vs pool outage: probe the router and a few public hosts; one "Internet down" event and machine / pool
  alerts held back (and listed once) while it lasts.
* Repair log per machine, weekly summary, scheduled settings backups with retention, the eCash Avalanche note.
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import socket
import ssl
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

LOG = logging.getLogger("autotune.minerhearth.ops")

TWO32 = 4294967296.0

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
DEFAULT_WAN_HOSTS = ["1.1.1.1:443", "8.8.8.8:443", "9.9.9.9:443"]


def default_settings() -> dict[str, Any]:
    return {
        # node health extras (node monitoring itself is Settings > Node Monitoring)
        "disk": {"enabled": False, "paths": [], "system_drive": True, "warn_pct": 10.0, "warn_gb": 20.0},
        "ckpool_stale_min": 15,
        # early hardware warnings (read-only; shown on the card / panel; notification optional)
        "early": {"enabled": True, "notify": False, "temp_rise_c": 4.0, "fan_rise_pct": 12.0, "vr_rise_c": 5.0,
                  "err_ratio": 2.0, "board_drop_pct": 15.0},
        # time-of-use electricity prices (empty = the flat rate in Power Cost & Profit is used)
        "tou_power": {"enabled": False, "peak_rate": None, "offpeak_rate": None, "peak_windows": "", "use_schedule_windows": True},
        # HeliosPool public network difficulty (pool-wide pool.status) for solo odds and coin suggestions
        "helios": {"netdiff": False, "suggest_coins": False},
        # internet vs pool outage
        "wan": {"enabled": False, "gateway": "", "hosts": list(DEFAULT_WAN_HOSTS), "interval_sec": 30, "fails": 3, "group_alerts": True},
        # weekly summary (always computed; notification optional; the AI may add one short line)
        "weekly": {"notify": False, "day": 0, "time": "09:00", "ai_line": False},
        # scheduled settings backups (no passwords / keys / tokens in them)
        "backup": {"auto": False, "every_days": 7, "keep": 8},
    }


def _b(v: Any, default: bool) -> bool:
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "yes", "on"}
    return bool(v)


def _f(v: Any, default: float, lo: float, hi: float) -> float:
    try:
        x = float(v)
        if x != x:
            raise ValueError
    except (TypeError, ValueError):
        x = float(default)
    return max(lo, min(hi, x))


def _opt_rate(v: Any) -> Optional[float]:
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x != x or x < 0:
        return None
    return min(x, 100.0)


_HHMM = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_HOSTPORT = re.compile(r"^[A-Za-z0-9.\-]{1,253}(?::\d{1,5})?$|^\[[0-9A-Fa-f:]+\](?::\d{1,5})?$")


def _paths(v: Any) -> list[str]:
    items = v if isinstance(v, list) else re.split(r"[\r\n;]+", str(v or ""))
    out: list[str] = []
    for p in items:
        p = str(p or "").strip().strip('"')[:260]
        if p and p not in out:
            out.append(p)
    return out[:8]


def _hosts(v: Any) -> list[str]:
    items = v if isinstance(v, list) else re.split(r"[\s,;]+", str(v or ""))
    out: list[str] = []
    for h in items:
        h = re.sub(r"^[a-z]+://", "", str(h or "").strip(), flags=re.I).split("/")[0]
        if h and _HOSTPORT.match(h) and h not in out:
            out.append(h)
    return out[:6]


def normalize_settings(raw: Any) -> dict[str, Any]:
    d = default_settings()
    r = raw if isinstance(raw, dict) else {}

    def sec(k: str) -> dict[str, Any]:
        v = r.get(k)
        return v if isinstance(v, dict) else {}

    dk = sec("disk")
    d["disk"]["enabled"] = _b(dk.get("enabled"), False)
    d["disk"]["paths"] = _paths(dk.get("paths"))
    d["disk"]["system_drive"] = _b(dk.get("system_drive"), True)
    d["disk"]["warn_pct"] = _f(dk.get("warn_pct"), 10.0, 1.0, 50.0)
    d["disk"]["warn_gb"] = _f(dk.get("warn_gb"), 20.0, 0.0, 10000.0)
    d["ckpool_stale_min"] = int(_f(r.get("ckpool_stale_min"), 15, 3, 240))
    e = sec("early")
    d["early"]["enabled"] = _b(e.get("enabled"), True)
    d["early"]["notify"] = _b(e.get("notify"), False)
    d["early"]["temp_rise_c"] = _f(e.get("temp_rise_c"), 4.0, 1.0, 30.0)
    d["early"]["fan_rise_pct"] = _f(e.get("fan_rise_pct"), 12.0, 3.0, 100.0)
    d["early"]["vr_rise_c"] = _f(e.get("vr_rise_c"), 5.0, 1.0, 30.0)
    d["early"]["err_ratio"] = _f(e.get("err_ratio"), 2.0, 1.2, 20.0)
    d["early"]["board_drop_pct"] = _f(e.get("board_drop_pct"), 15.0, 5.0, 80.0)
    t = sec("tou_power")
    d["tou_power"]["enabled"] = _b(t.get("enabled"), False)
    d["tou_power"]["peak_rate"] = _opt_rate(t.get("peak_rate"))
    d["tou_power"]["offpeak_rate"] = _opt_rate(t.get("offpeak_rate"))
    pw = t.get("peak_windows")
    d["tou_power"]["peak_windows"] = "\n".join(pw) if isinstance(pw, list) else str(pw or "")[:600]
    d["tou_power"]["use_schedule_windows"] = _b(t.get("use_schedule_windows"), True)
    h = sec("helios")
    d["helios"]["netdiff"] = _b(h.get("netdiff"), False)
    d["helios"]["suggest_coins"] = _b(h.get("suggest_coins"), False)
    w = sec("wan")
    d["wan"]["enabled"] = _b(w.get("enabled"), False)
    gw = re.sub(r"^[a-z]+://", "", str(w.get("gateway") or "").strip(), flags=re.I).split("/")[0]
    d["wan"]["gateway"] = gw if gw and _HOSTPORT.match(gw) else ""
    hs = _hosts(w.get("hosts")) if "hosts" in w else list(DEFAULT_WAN_HOSTS)
    d["wan"]["hosts"] = hs or list(DEFAULT_WAN_HOSTS)
    d["wan"]["interval_sec"] = int(_f(w.get("interval_sec"), 30, 10, 600))
    d["wan"]["fails"] = int(_f(w.get("fails"), 3, 1, 20))
    d["wan"]["group_alerts"] = _b(w.get("group_alerts"), True)
    wk = sec("weekly")
    d["weekly"]["notify"] = _b(wk.get("notify"), False)
    d["weekly"]["day"] = int(_f(wk.get("day"), 0, 0, 6))
    tm = str(wk.get("time") or "09:00").strip()
    m = _HHMM.match(tm)
    d["weekly"]["time"] = f"{int(m.group(1)):02d}:{m.group(2)}" if m else "09:00"
    d["weekly"]["ai_line"] = _b(wk.get("ai_line"), False)
    bk = sec("backup")
    d["backup"]["auto"] = _b(bk.get("auto"), False)
    d["backup"]["every_days"] = int(_f(bk.get("every_days"), 7, 1, 90))
    d["backup"]["keep"] = int(_f(bk.get("keep"), 8, 1, 100))
    return d


# ---------------------------------------------------------------------------
# 1. Node health: disks and ckpool work
# ---------------------------------------------------------------------------
def system_drive() -> str:
    if os.name == "nt":
        return (os.environ.get("SystemDrive") or "C:") + "\\"
    return "/"


def disk_usage(path: str) -> Optional[dict[str, Any]]:
    import shutil
    try:
        u = shutil.disk_usage(path)
    except (OSError, ValueError):
        return None
    if not u.total:
        return None
    return {"free_gb": round(u.free / 1e9, 1), "total_gb": round(u.total / 1e9, 1), "free_pct": round(100.0 * u.free / u.total, 1)}


def disk_report(s: dict[str, Any], usage: Callable[[str], Optional[dict[str, Any]]] = disk_usage) -> list[dict[str, Any]]:
    """Each watched drive: free GB / %, and low=True when below either threshold."""
    dk = s["disk"]
    if not dk.get("enabled"):
        return []
    items: list[tuple[str, str]] = [(p, "Node data") for p in dk.get("paths") or []]
    if dk.get("system_drive"):
        items.append((system_drive(), "System drive"))
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path, label in items:
        if path in seen:
            continue
        seen.add(path)
        u = usage(path)
        if u is None:
            out.append({"path": path, "label": label, "ok": False, "low": False, "error": "folder not found or not readable"})
            continue
        low = u["free_pct"] < float(dk["warn_pct"]) or (float(dk["warn_gb"]) > 0 and u["free_gb"] < float(dk["warn_gb"]))
        out.append(dict(u, path=path, label=label, ok=True, low=bool(low)))
    return out


class WorkWatch:
    """Is the solo pool switching to new work when its node sees a new block?

    ckpool writes "Block hash changed to ..." to its log on every new block template. Swarm Hub remembers the
    last such line it saw and when the node's height last changed; when the node has moved on and the pool's line
    stays the same for longer than the limit, the pool is mining a stale template. Timestamps inside the pool's log
    are not used (the pool's container may run in another time zone)."""

    def __init__(self) -> None:
        self._st: dict[str, dict[str, Any]] = {}

    def observe(self, key: str, blocks: Optional[int], marker: Optional[str], status_age: Optional[float], now: float,
                stale_min: float) -> dict[str, Any]:
        st = self._st.setdefault(key, {"blocks": None, "blocks_ts": None, "marker": None, "marker_ts": None})
        if isinstance(blocks, int) and blocks != st["blocks"]:
            if st["blocks"] is not None:
                st["blocks_ts"] = now
            st["blocks"] = blocks
        if marker and marker != st["marker"]:
            if st["marker"] is not None:
                st["marker_ts"] = now
            st["marker"] = marker
        out: dict[str, Any] = {"state": "ok", "message": "getting new work"}
        if status_age is not None and status_age > max(600.0, stale_min * 60.0):
            return {"state": "stale", "message": f"the pool's status file has not updated for {int(status_age // 60)} min (pool stuck or stopped?)"}
        if not st["marker"]:
            return {"state": "unknown", "message": "the pool log shows no new-block lines yet (can't tell if it gets new work)"}
        bts, mts = st["blocks_ts"], st["marker_ts"]
        if bts is not None and (mts is None or mts < bts) and now - bts > stale_min * 60.0:
            return {"state": "stale", "message": f"the node moved to block {st['blocks']} {int((now - bts) // 60)} min ago but the pool has not "
                                                 "switched to new work since (stale block template: check the pool's connection to its node)"}
        if mts is not None:
            out["message"] = f"new work {int(max(0, now - mts) // 60)} min ago"
        return out


# ---------------------------------------------------------------------------
# 2. Early hardware warnings (hourly trend buckets)
# ---------------------------------------------------------------------------
TREND_FIELDS = ("asic", "board", "vr", "fan", "freq", "err", "rej", "amb", "hr", "pw")
KEEP_HOURS = 8 * 24


def _mean(xs: Iterable[Any]) -> Optional[float]:
    v = [float(x) for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool) and x == x]
    return sum(v) / len(v) if v else None


def sample_from_reading(r: Any) -> dict[str, Any]:
    """The few numbers the trends need, from one poll (None where the machine doesn't report it)."""
    g = lambda k: getattr(r, k, None)  # noqa: E731
    temps = [t for t in (g("asic_temps") or []) if isinstance(t, (int, float))]
    boards = g("boards") or []
    ch = []
    for b in boards if isinstance(boards, list) else []:
        if isinstance(b, dict):
            v = b.get("hashrate_15m_ghs") if b.get("hashrate_15m_ghs") is not None else b.get("hashrate_av_ghs")
            ch.append(float(v) if isinstance(v, (int, float)) else None)
    fans = [f for f in (g("fan_rpms") or []) if isinstance(f, (int, float)) and f > 0]
    return {"asic": max(temps) if temps else g("asic_temp"), "board": max([t for t in (g("board_temps") or []) if isinstance(t, (int, float))] or [None], key=lambda x: x if x is not None else -1e9),
            "vr": g("vr_temp"), "fan": _mean(fans), "freq": g("actual_frequency") or g("frequency"),
            "err": g("error_percentage"), "rej": g("pool_rejected_pct"), "amb": g("ambient_temp"), "hr": g("hashrate"), "pw": g("power"),
            "ch": ch if len(ch) >= 2 and all(x is not None for x in ch) else None}


class TrendStore:
    """Per machine hourly buckets: sums and counts of each field (kept 8 days, saved every 15 min)."""

    def __init__(self, path: Optional[Path], save_every: float = 900.0):
        self.path = Path(path) if path else None
        self.save_every = save_every
        self._lock = threading.RLock()
        self.data: dict[str, dict[str, dict[str, Any]]] = {}
        self._last_save = 0.0
        raw = None
        if self.path and self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raw = None
        if isinstance(raw, dict) and isinstance(raw.get("devices"), dict):
            for n, b in raw["devices"].items():
                if isinstance(b, dict):
                    self.data[str(n)] = {str(k): v for k, v in b.items() if isinstance(v, dict)}

    def add(self, name: str, sample: dict[str, Any], ts: float) -> None:
        hk = str(int(ts // 3600) * 3600)
        with self._lock:
            dev = self.data.setdefault(name, {})
            b = dev.setdefault(hk, {"n": 0})
            b["n"] = int(b.get("n") or 0) + 1
            for f in TREND_FIELDS:
                v = sample.get(f)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
                    b[f] = float(b.get(f) or 0.0) + float(v)
                    b[f + "#"] = int(b.get(f + "#") or 0) + 1
            ch = sample.get("ch")
            if isinstance(ch, list) and ch:
                cur = b.get("ch")
                if not isinstance(cur, list) or len(cur) != len(ch):
                    if b.get("ch#"):
                        b["ch_mixed"] = True
                    b["ch"], b["ch#"] = [0.0] * len(ch), 0
                b["ch"] = [a + float(x) for a, x in zip(b["ch"], ch)]
                b["ch#"] = int(b.get("ch#") or 0) + 1
            cut = (int(ts // 3600) - KEEP_HOURS) * 3600
            for k in [k for k in dev if int(k) < cut]:
                dev.pop(k, None)
        if self.path and ts - self._last_save >= self.save_every:
            self.save(ts)

    def hours(self, name: str) -> list[dict[str, Any]]:
        """[{ts, n, asic, board, ... (means), ch: [..]}] oldest first."""
        with self._lock:
            dev = dict(self.data.get(name) or {})
        out = []
        for k in sorted(dev, key=int):
            b = dev[k]
            row: dict[str, Any] = {"ts": int(k), "n": int(b.get("n") or 0)}
            for f in TREND_FIELDS:
                c = int(b.get(f + "#") or 0)
                row[f] = (float(b[f]) / c) if c else None
            c = int(b.get("ch#") or 0)
            row["ch"] = [x / c for x in b["ch"]] if c and isinstance(b.get("ch"), list) and not b.get("ch_mixed") else None
            out.append(row)
        return out

    def rename(self, old: str, new: str) -> None:
        with self._lock:
            if old in self.data:
                self.data[new] = self.data.pop(old)

    def remove(self, name: str) -> None:
        with self._lock:
            self.data.pop(name, None)

    def save(self, now: Optional[float] = None) -> None:
        if not self.path:
            return
        self._last_save = time.time() if now is None else now
        with self._lock:
            blob = json.dumps({"format": "miner-hearth-trends", "v": 1, "devices": self.data}, separators=(",", ":"))
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(blob, encoding="utf-8")
            tmp.replace(self.path)
        except OSError as exc:
            LOG.debug("trends not saved: %s", exc)


def _wmean(rows: list[dict[str, Any]], f: str) -> Optional[float]:
    num = den = 0.0
    for r in rows:
        v = r.get(f)
        if isinstance(v, (int, float)):
            w = max(1, int(r.get("n") or 1))
            num += float(v) * w
            den += w
    return num / den if den else None


MIN_RECENT_H = 12
MIN_BASE_H = 24


def early_warnings(hours: list[dict[str, Any]], now: float, s: dict[str, Any], is_axe: bool) -> list[dict[str, Any]]:
    """Compare the last 24 h with the 7 days before (same clock only). Returns warnings, newest data permitting."""
    e = s["early"]
    if not e.get("enabled"):
        return []
    recent = [h for h in hours if now - h["ts"] <= 24 * 3600 and h["n"] >= 3]
    base_all = [h for h in hours if 30 * 3600 <= now - h["ts"] <= 8 * 24 * 3600 and h["n"] >= 3]
    if len(recent) < MIN_RECENT_H or len(base_all) < MIN_BASE_H:
        return []
    rf = sorted(h["freq"] for h in recent if h.get("freq"))
    f0 = rf[len(rf) // 2] if rf else None
    base = [h for h in base_all if f0 is None or not h.get("freq") or abs(h["freq"] - f0) <= 0.02 * f0]
    if len(base) < MIN_BASE_H:
        return []
    if f0 is not None:
        recent = [h for h in recent if not h.get("freq") or abs(h["freq"] - f0) <= 0.02 * f0]
        if len(recent) < MIN_RECENT_H:
            return []
    R = {f: _wmean(recent, f) for f in TREND_FIELDS}
    B = {f: _wmean(base, f) for f in TREND_FIELDS}
    clock = f" at the same clock ({f0:.0f} MHz)" if f0 else ""
    tail = " Compared with the week before" + clock + "; hours capped by a time-of-use or quiet window are left out. Not a fault yet."
    out: list[dict[str, Any]] = []

    def add(kind: str, title: str, msg: str, delta: float) -> None:
        out.append({"kind": kind, "title": "Early warning: " + title, "message": msg + tail, "delta": round(delta, 2)})

    amb_ok = R["amb"] is not None and B["amb"] is not None
    for f, label in (("asic", "chip"), ("board", "board")):
        if R[f] is None or B[f] is None:
            continue
        d = (R[f] - R["amb"]) - (B[f] - B["amb"]) if amb_ok else R[f] - B[f]
        if d >= float(e["temp_rise_c"]):
            add("temp_creep", f"{label} temperature creeping up",
                f"{label.capitalize()} temperature is {d:.1f} °C higher than usual ({R[f]:.1f} °C vs {B[f]:.1f} °C"
                + (", after allowing for the room temperature" if amb_ok else "") + "). Check dust, airflow and the room.", d)
            break
    if R["fan"] and B["fan"] and B["fan"] > 0:
        pct = (R["fan"] / B["fan"] - 1.0) * 100.0
        hot_same = R["asic"] is None or B["asic"] is None or R["asic"] >= B["asic"] - 1.0
        if pct >= float(e["fan_rise_pct"]) and hot_same:
            add("fan_creep", "fans working harder", f"Fans run {pct:.0f} % faster than usual ({R['fan']:.0f} vs {B['fan']:.0f} RPM) for the same work"
                ". Dust, a clogged filter or tired thermal paste are common causes.", pct)
    for f, label in (("err", "error rate"), ("rej", "pool reject rate")):
        r, b = R[f], B[f]
        if r is not None and b is not None and r >= 1.0 and r >= max(0.2, b) * float(e["err_ratio"]):
            add("error_rise" if f == "err" else "reject_rise", f"{label} rising", f"The {label} is {r:.2f} % (usually {b:.2f} %).", r - b)
    rc = [h["ch"] for h in recent if h.get("ch")]
    bc = [h["ch"] for h in base if h.get("ch")]
    if len(rc) >= MIN_RECENT_H // 2 and len(bc) >= MIN_BASE_H // 2 and len({len(x) for x in rc + bc}) == 1:
        n = len(rc[0])
        ratios = []
        for i in range(n):
            rv, bv = _mean(x[i] for x in rc), _mean(x[i] for x in bc)
            ratios.append((rv / bv) if rv is not None and bv else None)
        if all(x is not None for x in ratios) and n >= 2:
            worst = min(range(n), key=lambda i: ratios[i])
            others = sorted(ratios[i] for i in range(n) if i != worst)
            med = others[len(others) // 2]
            if ratios[worst] < 1.0 - float(e["board_drop_pct"]) / 100.0 and med >= 0.95:
                add("board_drop", f"hashboard {worst + 1} losing hashrate",
                    f"Hashboard {worst + 1} makes {(1 - ratios[worst]) * 100:.0f} % less hashrate than usual while the other boards are normal.",
                    (1 - ratios[worst]) * 100)
    if is_axe and R["vr"] is not None and B["vr"] is not None:
        dv = (R["vr"] - R["amb"]) - (B["vr"] - B["amb"]) if amb_ok else R["vr"] - B["vr"]
        if dv >= float(e["vr_rise_c"]):
            add("vr_creep", "VR temperature creeping up", f"The voltage regulator runs {dv:.1f} °C warmer than usual "
                f"({R['vr']:.1f} °C vs {B['vr']:.1f} °C" + (", after allowing for the room temperature" if amb_ok else "")
                + "). Check the heatsink / fan over the VR.", dv)
    return out


# ---------------------------------------------------------------------------
# 3. Power cost (flat or time-of-use) and solo odds
# ---------------------------------------------------------------------------
_DAYS = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def _hm(t: str) -> int:
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def parse_peak_windows(text: Any) -> list[dict[str, Any]]:
    """Lines like "Mon-Fri 16:00-21:00", "Sat,Sun 17:00-20:00" or "16:00-21:00" (every day)."""
    out: list[dict[str, Any]] = []
    for ln in re.split(r"[\r\n;]+", str(text or "")):
        ln = ln.strip()
        m = re.match(r"^(?:([A-Za-z ,\-]+?)\s+)?([01]?\d|2[0-3]):([0-5]\d)\s*-\s*([01]?\d|2[0-3]):([0-5]\d)$", ln)
        if not m:
            continue
        days: set[int] = set()
        spec = (m.group(1) or "").strip().lower()
        if not spec or spec in {"daily", "every day", "all"}:
            days = set(range(7))
        else:
            for part in re.split(r"\s*,\s*", spec):
                rg = re.match(r"^([a-z]{3})[a-z]*(?:\s*-\s*([a-z]{3})[a-z]*)?$", part)
                if not rg or rg.group(1) not in _DAYS or (rg.group(2) and rg.group(2) not in _DAYS):
                    days = set()
                    break
                a = _DAYS[rg.group(1)]
                b = _DAYS[rg.group(2)] if rg.group(2) else a
                i = a
                while True:
                    days.add(i)
                    if i == b:
                        break
                    i = (i + 1) % 7
        if days:
            out.append({"days": sorted(days), "start": f"{int(m.group(2)):02d}:{m.group(3)}", "end": f"{int(m.group(4)):02d}:{m.group(5)}", "enabled": True})
    return out[:12]


def window_active(w: dict[str, Any], dt: datetime) -> bool:
    """Same rules as the Time-of-Use Schedule (overnight windows end the next morning)."""
    if not w.get("enabled", True):
        return False
    days = set(w.get("days") or [])
    s, e = _hm(w["start"]), _hm(w["end"])
    m = dt.hour * 60 + dt.minute
    wd = dt.weekday()
    if s == e:
        return wd in days
    if s < e:
        return wd in days and s <= m < e
    return (wd in days and m >= s) or (((wd - 1) % 7) in days and m < e)


class Rates:
    """Price of a kWh at a moment: TOU peak / off-peak when both rates are set, else the flat rate."""

    def __init__(self, ops: dict[str, Any], flat: float, schedule_windows: Optional[list[dict[str, Any]]] = None):
        t = ops["tou_power"]
        self.flat = float(flat or 0.0)
        self.tou = bool(t.get("enabled") and t.get("peak_rate") is not None and t.get("offpeak_rate") is not None)
        self.peak, self.off = (float(t["peak_rate"]), float(t["offpeak_rate"])) if self.tou else (self.flat, self.flat)
        wins = parse_peak_windows(t.get("peak_windows"))
        if not wins and t.get("use_schedule_windows", True):
            wins = [w for w in (schedule_windows or []) if w.get("enabled", True) and w.get("start") and w.get("end")]
        self.windows = wins
        if self.tou and not self.windows:
            self.tou_note = "no peak hours set (add them here or in the Time-of-Use Schedule), so every hour is off-peak"
        else:
            self.tou_note = ""

    def is_peak(self, ts: float) -> bool:
        if not self.tou:
            return False
        dt = datetime.fromtimestamp(ts)
        return any(window_active(w, dt) for w in self.windows)

    def at(self, ts: float) -> float:
        return (self.peak if self.is_peak(ts) else self.off) if self.tou else self.flat

    def describe(self) -> str:
        return f"peak {self.peak:g} / off-peak {self.off:g} per kWh" if self.tou else f"{self.flat:g} per kWh (flat)"


def day_cost(rows: list[list[Any]], now: float, rates: Rates, watts_now: Optional[float]) -> Optional[dict[str, Any]]:
    """Cost of the last 24 h from 5-min history rows [ts, hr, asic, vr, power_w]; falls back to the current power for
    the hours without history. Returns kWh, cost, peak share and how it was worked out."""
    start = now - 86400.0
    have: dict[int, float] = {}
    for r in rows or []:
        if isinstance(r, list) and len(r) >= 5 and isinstance(r[4], (int, float)) and start <= float(r[0]) < now:
            have[int(float(r[0]) // 300)] = float(r[4])
    kwh = cost = peak_kwh = 0.0
    used = 0
    for i in range(288):
        ts = start + i * 300.0
        w = have.get(int(ts // 300))
        if w is None:
            w = watts_now
        else:
            used += 1
        if not isinstance(w, (int, float)) or w <= 0:
            continue
        k = w * (300.0 / 3600.0) / 1000.0
        kwh += k
        cost += k * rates.at(ts + 150.0)
        if rates.is_peak(ts + 150.0):
            peak_kwh += k
    if kwh <= 0:
        return None
    return {"kwh_day": round(kwh, 3), "cost_day": round(cost, 4), "peak_kwh": round(peak_kwh, 3),
            "basis": "measured" if used >= 200 else ("mixed" if used else "current power × 24 h"), "tou": rates.tou}


SHA256_HELIOS = {"btc": "BTC", "bch": "BCH", "dgb": "DGB", "chta": "CHTA", "wjk": "WJK", "fix": "FIX", "xec": "XEC"}
HELIOS_REGIONS = ("us-west", "us-east", "eu-west", "au-south")


def parse_netdiff(body: bytes) -> Optional[float]:
    """ckpool pool.status (one JSON object per line); the pool-wide 'netdiff' field."""
    for ln in (body or b"").decode("utf-8", "replace").splitlines():
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        v = d.get("netdiff") if isinstance(d, dict) else None
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    return None


def _tls() -> ssl.SSLContext:
    try:
        import nk_tls
        return nk_tls.client_context()
    except Exception:  # noqa: BLE001
        return ssl.create_default_context()


def default_get(url: str, timeout: float = 8.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "SwarmHub/1.18 (+pool-wide network difficulty)", "Accept": "application/json, text/plain"})
    with urllib.request.urlopen(req, timeout=timeout, context=_tls()) as resp:  # noqa: S310 - fixed https host
        return resp.read(256 * 1024)


class HeliosNet:
    """Network difficulty per SHA-256 coin from HeliosPool's pool-wide pool.status (GET only, cached 15 min,
    one server per coin; never a per-wallet or per-user page)."""
    TTL = 900.0

    def __init__(self, get: Callable[[str, float], bytes] = default_get, clock: Callable[[], float] = time.time):
        self.get, self.clock = get, clock
        self.cache: dict[str, dict[str, Any]] = {}
        self.busy = False
        self._lock = threading.Lock()

    def refresh(self, coins: Optional[Iterable[str]] = None, force: bool = False) -> None:
        now = self.clock()
        for hc in (coins or SHA256_HELIOS):
            hc = str(hc).lower()
            if hc not in SHA256_HELIOS:
                continue
            c = self.cache.get(hc) or {}
            if not force and now - float(c.get("tried", 0)) < self.TTL:
                continue
            c = dict(c, tried=now)
            for region in HELIOS_REGIONS:
                try:
                    v = parse_netdiff(self.get(f"https://api-{hc}-{region}.heliospool.com/pool/pool.status", 8.0))
                except Exception as exc:  # noqa: BLE001
                    c["error"] = exc.__class__.__name__
                    continue
                if v:
                    c.update(netdiff=v, ts=now, error="")
                    break
            with self._lock:
                self.cache[hc] = c

    def refresh_async(self, coins: Optional[Iterable[str]] = None) -> None:
        if self.busy:
            return
        self.busy = True

        def run() -> None:
            try:
                self.refresh(coins)
            finally:
                self.busy = False
        threading.Thread(target=run, name="mh-helios-netdiff", daemon=True).start()

    def values(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {SHA256_HELIOS[k]: {"netdiff": v["netdiff"], "ts": v.get("ts")} for k, v in self.cache.items() if v.get("netdiff")}


def solo_odds(hashrate_hs: Optional[float], difficulty: Optional[float]) -> Optional[dict[str, Any]]:
    if not hashrate_hs or not difficulty or hashrate_hs <= 0 or difficulty <= 0:
        return None
    sec = float(difficulty) * TWO32 / float(hashrate_hs)
    return {"expected_sec": sec, "expected_days": sec / 86400.0, "chance_day": 1.0 - math.exp(-86400.0 / sec),
            "chance_year": 1.0 - math.exp(-365.0 * 86400.0 / sec)}


def fmt_days(days: float) -> str:
    if days < 1 / 24:
        return f"{days * 1440:.0f} min"
    if days < 2:
        return f"{days * 24:.1f} h"
    if days < 730:
        return f"{days:.0f} days"
    return f"{days / 365:.0f} years"


def fmt_pct(p: float) -> str:
    p *= 100.0
    if p >= 10:
        return f"{p:.0f} %"
    if p >= 0.1:
        return f"{p:.2f} %"
    return f"{p:.4f} %" if p >= 0.0001 else "<0.0001 %"


def coin_suggestions(devices: list[dict[str, Any]], netdiffs: dict[str, dict[str, Any]], coin_of: Callable[[str], str]) -> list[dict[str, Any]]:
    """Per Bitaxe-class machine (AxeOS family, SHA-256, online): the HeliosPool SHA-256 coin with the best solo odds
    by network difficulty. Odds only: coin value and reward differ, and nothing is switched."""
    out = []
    ranked = sorted(((c, v["netdiff"]) for c, v in netdiffs.items() if v.get("netdiff")), key=lambda kv: kv[1])
    if not ranked:
        return out
    for d in devices:
        if not d.get("online") or str(d.get("type") or "") == "antminer" or str(d.get("algorithm") or "sha256d").lower() != "sha256d":
            continue
        hs = d.get("hashrate_hs") or ((d.get("hashrate_ghs") or 0) * 1e9)
        if not hs:
            continue
        name = str(d.get("name") or "")
        cur = coin_of(name)
        best_c, best_d = ranked[0]
        o = solo_odds(hs, best_d)
        cur_o = solo_odds(hs, netdiffs[cur]["netdiff"]) if cur in netdiffs else None
        item = {"device": name, "current": cur, "best": best_c, "best_days": o["expected_days"], "best_chance_day": o["chance_day"],
                "current_days": cur_o["expected_days"] if cur_o else None, "current_chance_day": cur_o["chance_day"] if cur_o else None,
                "table": [{"coin": c, "expected_days": solo_odds(hs, dv)["expected_days"], "chance_day": solo_odds(hs, dv)["chance_day"]} for c, dv in ranked]}
        if cur == best_c:
            item["text"] = f"{name} already mines the coin with the best solo odds on HeliosPool ({best_c}: about 1 block every {fmt_days(o['expected_days'])})."
        else:
            item["text"] = (f"{name}: best solo odds on HeliosPool would be {best_c} (about 1 block every {fmt_days(o['expected_days'])}, "
                            f"{fmt_pct(o['chance_day'])} a day)" + (f"; now {cur}: every {fmt_days(cur_o['expected_days'])}" if cur_o else "")
                            + ". Odds only: coin value and block reward differ. Nothing is switched.")
        out.append(item)
    return out


# ---------------------------------------------------------------------------
# 4. Internet vs pool outage
# ---------------------------------------------------------------------------
def tcp_alive(hostport: str, timeout: float = 3.0, default_port: int = 443) -> bool:
    """True when something answered: the connection opened, or was refused (a refusal comes from a live host)."""
    host, port = hostport, default_port
    m = re.match(r"^\[?([^\]]+?)\]?(?::(\d+))?$", hostport)
    if m:
        host, port = m.group(1), int(m.group(2) or default_port)
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except ConnectionRefusedError:
        return True
    except OSError:
        return False


def default_gateway(run: Optional[Callable[[list[str]], str]] = None, route_file: str = "/proc/net/route") -> str:
    """The router's address (Linux: /proc/net/route; Windows: 'route print'). '' when it can't be found."""
    try:
        if os.path.exists(route_file):
            with open(route_file, encoding="ascii", errors="replace") as fh:
                for ln in fh.read().splitlines()[1:]:
                    p = ln.split()
                    if len(p) > 2 and p[1] == "00000000" and p[2] != "00000000":
                        g = int(p[2], 16)
                        return socket.inet_ntoa(g.to_bytes(4, "little"))
        if os.name == "nt" or run is not None:
            if run is None:
                import subprocess
                import nk_proc

                def run(cmd: list[str]) -> str:  # type: ignore[no-redef]
                    return nk_proc.run(cmd, timeout=8, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode("utf-8", "replace")
            text = run(["route", "print", "-4", "0.0.0.0"])
            for ln in text.splitlines():
                p = ln.split()
                if len(p) >= 4 and p[0] == "0.0.0.0" and p[1] == "0.0.0.0" and re.match(r"^\d+\.\d+\.\d+\.\d+$", p[2]):
                    return p[2]
    except Exception:  # noqa: BLE001
        return ""
    return ""


# alert kinds that an internet outage explains (held back and listed once when it is back)
WAN_HOLD = {"no_shares", "fallback_pool", "pool_rejects", "hashrate_drop", "node", "userstats"}
LAN_HOLD = WAN_HOLD | {"offline"}


class WanMonitor:
    def __init__(self, settings: Callable[[], dict[str, Any]], emit: Callable[[str, str, str, str, bool], Any],
                 probe: Callable[[str, float], bool] = tcp_alive, gateway: Callable[[], str] = default_gateway,
                 clock: Callable[[], float] = time.time):
        self.settings, self.emit, self.probe, self.find_gw, self.clock = settings, emit, probe, gateway, clock
        self.state = "unknown"   # up | wan_down | lan_down | unknown
        self.down_since: Optional[float] = None
        self.fails = 0
        self.last_check = 0.0
        self.gw_seen = False
        self.gw_addr = ""
        self._gw_ts = 0.0
        self.last: dict[str, Any] = {}
        self.held: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []
        self._lock = threading.RLock()

    def gateway(self, s: dict[str, Any], now: float) -> str:
        if s["wan"].get("gateway"):
            return s["wan"]["gateway"]
        if not self.gw_addr or now - self._gw_ts > 600:
            self._gw_ts = now
            self.gw_addr = self.find_gw() or ""
        return self.gw_addr

    def tick(self, now: Optional[float] = None, force: bool = False) -> None:
        now = self.clock() if now is None else now
        s = self.settings()
        w = s["wan"]
        if not w.get("enabled"):
            if self.state != "unknown":
                self.state, self.down_since, self.fails = "unknown", None, 0
            return
        if not force and now - self.last_check < float(w["interval_sec"]):
            return
        self.last_check = now
        gw = self.gateway(s, now)
        gw_ok: Optional[bool] = None
        if gw:
            gw_ok = any(self.probe(f"{gw}:{p}" if ":" not in gw else gw, 2.0) for p in ((53, 80, 443) if ":" not in gw else (0,)))
            if gw_ok:
                self.gw_seen = True
            elif not self.gw_seen:
                gw_ok = None  # never answered: this router doesn't answer probes, so it isn't used
        pub = {h: self.probe(h, 3.0) for h in w["hosts"]}
        up = any(pub.values())
        self.last = {"ts": now, "gateway": gw, "gateway_ok": gw_ok, "hosts": pub}
        if up:
            if self.state in {"wan_down", "lan_down"} and self.down_since is not None:
                self._recovered(now)
            self.state, self.fails, self.down_since = "up", 0, None
            return
        self.fails += 1
        if self.fails < int(w["fails"]) or self.state in {"wan_down", "lan_down"}:
            if self.state == "wan_down" and gw_ok is False:
                self.state = "lan_down"
            return
        self.state = "lan_down" if gw_ok is False else "wan_down"
        self.down_since = now - float(w["interval_sec"]) * (self.fails - 1)
        with self._lock:
            self.held = []
        if self.state == "lan_down":
            self.emit("internet_down", "problem", "Local network down",
                      "The router is not answering, so machines, pools and the internet look unreachable from this computer. "
                      "Machine and pool alerts are held back until it is back.", True)
        else:
            self.emit("internet_down", "problem", "Internet down",
                      "The router answers but none of the internet test hosts do, so the pools are unreachable for every machine. "
                      "This is one internet outage, not many pool problems: pool alerts are held back until it is back.", True)

    def _recovered(self, now: float) -> None:
        mins = max(0, int((now - float(self.down_since or now)) // 60))
        with self._lock:
            held, self.held = list(self.held), []
        counts: dict[str, int] = {}
        for ev in held:
            counts[str(ev.get("title") or ev.get("kind"))] = counts.get(str(ev.get("title") or ev.get("kind")), 0) + 1
        what = "Local network" if self.state == "lan_down" else "Internet"
        msg = f"{what} was down for about {mins} min (from {datetime.fromtimestamp(float(self.down_since or now)).strftime('%H:%M')})."
        if counts:
            msg += f" Held back {len(held)} alert(s) during the outage: " + "; ".join(f"{n}× {t}" for t, n in sorted(counts.items(), key=lambda kv: -kv[1])[:8]) \
                   + ". Check them only if they come back now."
        self.events.append({"ts": now, "minutes": mins, "held": len(held), "what": what})
        self.events = self.events[-20:]
        self.emit("internet_back", "info", f"{what} back", msg, False)

    def hold(self, ev: dict[str, Any]) -> bool:
        """True when this alert is explained by the outage (kept for the summary instead of being sent)."""
        s = self.settings()
        if not s["wan"].get("enabled") or not s["wan"].get("group_alerts", True) or ev.get("test"):
            return False
        kinds = LAN_HOLD if self.state == "lan_down" else (WAN_HOLD if self.state == "wan_down" else set())
        if str(ev.get("kind") or "") in kinds and ev.get("level") in {"problem", "warn", "info"}:
            with self._lock:
                self.held.append({"kind": ev.get("kind"), "title": ev.get("title"), "device": ev.get("device"), "ts": ev.get("ts")})
                self.held = self.held[-200:]
            return True
        return False

    def status(self) -> dict[str, Any]:
        s = self.settings()
        return {"enabled": bool(s["wan"].get("enabled")), "state": self.state, "down_since": self.down_since, "held": len(self.held),
                "gateway_ok": self.last.get("gateway_ok"), "hosts_ok": sum(1 for v in (self.last.get("hosts") or {}).values() if v),
                "hosts": len(self.last.get("hosts") or {}), "checked_ts": self.last.get("ts"), "recent": self.events[-5:]}


# ---------------------------------------------------------------------------
# 5. Repair log
# ---------------------------------------------------------------------------
REPAIR_KINDS = {"repair": "Repair", "part": "Part swap", "firmware": "Firmware change", "note": "Note"}
MAX_REPAIRS = 1000


class RepairLog:
    """userdata/repair_log.json: dated entries per machine. Ships empty; stays on this computer."""

    def __init__(self, path: Optional[Path]):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self.entries: list[dict[str, Any]] = []
        if self.path and self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
                    self.entries = [e for e in (self._clean(x) for x in raw["entries"]) if e]
            except (OSError, ValueError):
                self.entries = []

    @staticmethod
    def _clean(raw: Any, keep_id: bool = True) -> Optional[dict[str, Any]]:
        if not isinstance(raw, dict):
            return None
        dev = str(raw.get("device") or "").strip()[:80]
        text = re.sub(r"\s+", " ", str(raw.get("text") or "")).strip()[:400]
        kind = str(raw.get("kind") or "note").strip().lower()
        date = str(raw.get("date") or "").strip()[:10]
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            date = datetime.now().strftime("%Y-%m-%d")
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            return None
        if not dev or not text or kind not in REPAIR_KINDS:
            return None
        eid = re.sub(r"[^a-f0-9]", "", str(raw.get("id") or ""))[:16] if keep_id else ""
        return {"id": eid or uuid.uuid4().hex[:12], "device": dev, "date": date, "kind": kind, "text": text,
                "added_ts": float(raw.get("added_ts") or time.time())}

    def save(self) -> None:
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            with self._lock:
                tmp.write_text(json.dumps({"format": "miner-hearth-repair-log", "v": 1, "entries": self.entries}, indent=1), encoding="utf-8")
            tmp.replace(self.path)
        except OSError as exc:
            LOG.warning("repair log not saved: %s", exc)

    def add(self, raw: dict[str, Any]) -> dict[str, Any]:
        e = self._clean(dict(raw, id="", added_ts=time.time()), keep_id=False)
        if e is None:
            raise ValueError("Pick a machine, a type and write what was done")
        with self._lock:
            self.entries.append(e)
            self.entries = self.entries[-MAX_REPAIRS:]
        self.save()
        return e

    def delete(self, eid: str) -> bool:
        with self._lock:
            n = len(self.entries)
            self.entries = [e for e in self.entries if e["id"] != eid]
            ok = len(self.entries) != n
        if ok:
            self.save()
        return ok

    def list(self, device: str = "") -> list[dict[str, Any]]:
        with self._lock:
            rows = [dict(e) for e in self.entries if not device or e["device"] == device]
        rows.sort(key=lambda e: (e["date"], e["added_ts"]), reverse=True)
        return rows

    def rename(self, old: str, new: str) -> None:
        with self._lock:
            for e in self.entries:
                if e["device"] == old:
                    e["device"] = new
        self.save()

    def replace_all(self, entries: Any) -> int:
        rows = [e for e in (self._clean(x) for x in (entries if isinstance(entries, list) else [])) if e]
        with self._lock:
            self.entries = rows[-MAX_REPAIRS:]
        self.save()
        return len(rows)

    def ai_lines(self, scrub: Callable[[str], str], per_device: int = 4, total: int = 20) -> list[str]:
        """Past work as history for the AI (never the current state)."""
        rows = self.list()
        if not rows:
            return []
        out = ["Repair log (PAST work the owner wrote down; history only, NOT the current state - the live status wins):"]
        per: dict[str, int] = {}
        for e in rows:
            if per.get(e["device"], 0) >= per_device or len(out) > total:
                continue
            per[e["device"]] = per.get(e["device"], 0) + 1
            out.append(f"- {e['device']} {e['date']} [{REPAIR_KINDS[e['kind']].lower()}]: {scrub(e['text'])[:200]}")
        return out


# ---------------------------------------------------------------------------
# 7. Weekly summary (all numbers computed here)
# ---------------------------------------------------------------------------
def weekly_summary(series: dict[str, list[list[Any]]], blocks: list[dict[str, Any]], alert_counts: dict[str, int],
                   rates: Rates, now: float, currency: str = "", days: int = 7) -> dict[str, Any]:
    """series: machine -> 5-min rows [ts, hr_ghs, asic, vr, power_w]. Uptime = share of 5-min slots with hashrate > 0
    (since the machine's first slot in the window)."""
    start = now - days * 86400.0
    machines = []
    tot_kwh = tot_cost = 0.0
    for name, rows in sorted(series.items()):
        rr = [r for r in rows or [] if isinstance(r, list) and len(r) >= 5 and start <= float(r[0]) < now]
        if not rr:
            continue
        first = min(float(r[0]) for r in rr)
        slots = max(1, int((now - first) // 300))
        up = sum(1 for r in rr if isinstance(r[1], (int, float)) and r[1] > 0)
        hrs = [float(r[1]) for r in rr if isinstance(r[1], (int, float)) and r[1] > 0]
        kwh = cost = 0.0
        for r in rr:
            if isinstance(r[4], (int, float)) and r[4] > 0:
                k = float(r[4]) * (300.0 / 3600.0) / 1000.0
                kwh += k
                cost += k * rates.at(float(r[0]) + 150.0)
        tot_kwh += kwh
        tot_cost += cost
        machines.append({"name": name, "uptime_pct": round(min(100.0, 100.0 * up / slots), 1), "avg_ghs": round(sum(hrs) / len(hrs), 2) if hrs else 0.0,
                         "kwh": round(kwh, 2), "cost": round(cost, 2)})
    bl = [b for b in blocks or [] if float(b.get("ts") or 0) >= start]
    found = [b for b in bl if b.get("announced") and b.get("status") != "rejected"]
    orph = [b for b in bl if b.get("orphaned")]
    alerts_total = int(sum(int(v) for v in alert_counts.values()))
    cur = f" {currency}" if currency else ""
    lines = [f"Week to {datetime.fromtimestamp(now).strftime('%a %d %b')}:"]
    for m in machines:
        lines.append(f"- {m['name']}: up {m['uptime_pct']:.0f} %, average {m['avg_ghs']:.1f} GH/s, {m['kwh']:.1f} kWh, {m['cost']:.2f}{cur}")
    lines.append(f"Total: {tot_kwh:.1f} kWh, {tot_cost:.2f}{cur} ({rates.describe()}).")
    lines.append(f"Blocks found: {len(found)}" + (f" ({len(orph)} orphaned)" if orph else "") + f". Alerts: {alerts_total}"
                 + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(alert_counts.items(), key=lambda kv: -kv[1])[:5]) + ")" if alerts_total else "") + ".")
    return {"from_ts": start, "to_ts": now, "machines": machines, "kwh": round(tot_kwh, 2), "cost": round(tot_cost, 2), "currency": currency,
            "blocks_found": len(found), "orphaned": len(orph), "alerts": alerts_total, "alert_counts": dict(alert_counts), "text": "\n".join(lines)}


def ai_line_ok(line: str, summary_text: str) -> bool:
    """The AI's one extra line may not bring numbers that the computed summary doesn't have."""
    nums = set(re.findall(r"\d+(?:[.,]\d+)?", summary_text))
    for n in re.findall(r"\d+(?:[.,]\d+)?", line):
        if n not in nums:
            return False
    return 0 < len(line) <= 220


def weekly_due(s: dict[str, Any], now: float, last_ts: float) -> bool:
    wk = s["weekly"]
    dt = datetime.fromtimestamp(now)
    h, m = (int(x) for x in wk["time"].split(":"))
    target = dt.replace(hour=h, minute=m, second=0, microsecond=0) - timedelta(days=(dt.weekday() - int(wk["day"])) % 7)
    if target > dt:
        target -= timedelta(days=7)
    return last_ts < target.timestamp() <= now


# ---------------------------------------------------------------------------
# 8. Scheduled backups
# ---------------------------------------------------------------------------
BACKUP_RE = re.compile(r"^(?:swarm-hub|miner-hearth)-backup-(\d{8}-\d{6})\.json$")


class AutoBackup:
    def __init__(self, folder: Optional[Path]):
        self.folder = Path(folder) if folder else None

    def list(self) -> list[dict[str, Any]]:
        if not self.folder or not self.folder.is_dir():
            return []
        out = []
        for p in self.folder.iterdir():
            m = BACKUP_RE.match(p.name)
            if p.is_file() and m:
                try:
                    ts = datetime.strptime(m.group(1), "%Y%m%d-%H%M%S").timestamp()
                except ValueError:
                    ts = p.stat().st_mtime
                out.append({"name": p.name, "size": p.stat().st_size, "ts": ts})
        out.sort(key=lambda x: x["name"], reverse=True)
        return out

    def due(self, s: dict[str, Any], now: float) -> bool:
        b = s["backup"]
        if not b.get("auto") or not self.folder:
            return False
        items = self.list()
        return not items or now - float(items[0]["ts"]) >= float(b["every_days"]) * 86400.0 - 60.0

    def write(self, data: dict[str, Any], keep: int, now: Optional[float] = None) -> str:
        if not self.folder:
            raise OSError("no userdata folder")
        self.folder.mkdir(parents=True, exist_ok=True)
        name = f"swarm-hub-backup-{datetime.fromtimestamp(now or time.time()).strftime('%Y%m%d-%H%M%S')}.json"
        p = self.folder / name
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
        tmp.replace(p)
        for old in self.list()[max(1, int(keep)):]:
            try:
                (self.folder / old["name"]).unlink()
            except OSError:
                pass
        return name

    def read(self, name: str) -> Optional[bytes]:
        if not self.folder or not BACKUP_RE.match(str(name or "")):
            return None
        p = self.folder / name
        try:
            return p.read_bytes() if p.is_file() else None
        except OSError:
            return None


# ---------------------------------------------------------------------------
# 10. eCash Avalanche note
# ---------------------------------------------------------------------------
def avalanche_note(coin: str, what: str) -> str:
    if str(coin or "").upper() not in {"XEC", "ECASH"}:
        return ""
    if what == "unconfirmed":
        return ("eCash note: on eCash, Avalanche finalization can pick a competing block at the same height; if it did, this block "
                "was orphaned. That is normal on eCash now and then and not a fault of the machine or Swarm Hub.")
    if what == "orphaned":
        return ("eCash note: eCash's Avalanche finalization chose another block at this height. That happens on eCash now and then and is "
                "not a fault of the machine, the pool or Swarm Hub; an orphaned block pays no reward.")
    return ("eCash note: an eCash block is final once Avalanche finalizes it (usually within a few minutes). Until then it can still "
            "be orphaned; Swarm Hub tells you if that happens.")
