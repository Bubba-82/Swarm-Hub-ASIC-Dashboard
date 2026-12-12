"""Swarm Hub v1.18.1.4 (test build): readings checked by code, not by the AI.

Every temperature, hashrate, power and error reading of a machine gets a plain verdict (OK / warm / hot, OK / low /
very low, ...) from limits for that machine *class*:

* ``axe``      Bitaxe / NerdAxe / NerdOCTAxe and other AxeOS machines: the machine's own ASIC / VR targets and
               emergency limits from Swarm Hub's settings (defaults 59 / 62.5 °C ASIC, 62 / 65 °C VR).
* ``antminer`` Antminers (stock or Braiins OS+): chip target / hot limits (defaults 75 / 85 °C, or Braiins' own
               chip target / hot temperatures when power-target control is on) and board limits.
* ``other``    anything else: hashrate against its own normal level only.

Hashrate is compared only with the machine's own expected (nominal) hashrate or its own 1-hour average, and, as an
extra, with machines of the *same model*. Machines of different classes or models are never compared.

``diagnostics_report`` builds the deterministic "Run diagnostics" report from these verdicts. ``postcheck`` reads a
text written by the AI and lists claims that contradict the verdicts (a number said to be above a smaller number,
an OK machine called a problem, machines of different kinds compared)."""

from __future__ import annotations

import re
import statistics
import time
from datetime import datetime
from typing import Any, Optional

OK, WARM, HOT = "ok", "warm", "hot"
LOW, VERY_LOW, HIGH, OFFLINE, INFO = "low", "very low", "high", "offline", "info"
ISSUES = {WARM, HOT, LOW, VERY_LOW, HIGH, OFFLINE}
_RANK = {OK: 0, INFO: 0, WARM: 2, LOW: 2, HIGH: 2, HOT: 3, VERY_LOW: 3, OFFLINE: 4}
LABEL = {OK: "OK", INFO: "info", WARM: "warm", HOT: "HOT", LOW: "low", VERY_LOW: "very low", HIGH: "high", OFFLINE: "offline"}

AXE_TYPES = {"gamma", "nerdoctaxe", "axeos-generic", "bitaxe", "nerdaxe", "nerdqaxe"}

# Class defaults (used when a machine has no limit of its own in the snapshot).
CLASS_LIMITS: dict[str, dict[str, float]] = {
    "axe": {"asic_target": 59.0, "asic_max": 62.5, "vr_target": 62.0, "vr_max": 65.0, "margin": 1.5},
    "antminer": {"asic_target": 75.0, "asic_max": 85.0, "board_warm": 75.0, "board_hot": 85.0, "margin": 3.0},
}
HASH_OK_RATIO = 0.85     # at least 85 % of its own normal level
HASH_LOW_RATIO = 0.60    # below 60 % = very low
PEER_LOW_RATIO = 0.75    # below 75 % of the median of the same model
POWER_HIGH_RATIO = 1.08  # more than 8 % over the power limit


def device_class(d: dict[str, Any]) -> str:
    t = str(d.get("type") or "").lower()
    fam = str(d.get("family") or "").lower()
    if t == "antminer" or fam in {"braiins", "bitmain", "antminer", "luxos", "vnish"}:
        return "antminer"
    if t in AXE_TYPES or fam in {"axeos", "bitaxe", "nerdaxe"}:
        return "axe"
    return "other"


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None  # NaN -> None


def _fmt_t(x: float) -> str:
    return f"{x:.1f} °C" if abs(x - round(x)) >= 0.05 else f"{x:.0f} °C"


def fmt_ghs(v: Any) -> str:
    x = _num(v)
    if x is None:
        return "–"
    if abs(x) >= 1e6:
        return f"{x / 1e6:.2f} PH/s"
    if abs(x) >= 1000:
        return f"{x / 1000:.2f} TH/s"
    return f"{x:.1f} GH/s"


def temp_verdict(t: float, warm_at: float, hot_at: float) -> str:
    if t >= hot_at:
        return HOT
    if t >= warm_at:
        return WARM
    return OK


def _metric(key: str, label: str, value: Optional[float], text: str, verdict: str, limits: str = "", basis: str = "") -> dict[str, Any]:
    return {"key": key, "label": label, "value": value, "text": text, "verdict": verdict, "limits": limits, "basis": basis}


def _temp_limits(d: dict[str, Any], cls: str) -> dict[str, float]:
    base = dict(CLASS_LIMITS.get(cls) or CLASS_LIMITS["axe"])
    if cls == "antminer" and d.get("bos_power_mgmt"):
        tgt, hot = _num(d.get("bos_chip_target_c")), _num(d.get("bos_chip_hot_c"))
        if tgt and tgt > 0:
            base["asic_target"] = tgt
        if hot and hot > base["asic_target"]:
            base["asic_max"] = hot
    else:
        tgt, mx = _num(d.get("asic_target_c")), _num(d.get("asic_max_c"))
        if tgt and tgt > 0:
            base["asic_target"] = tgt
        if mx and mx > 0:
            base["asic_max"] = max(mx, base["asic_target"] + 0.5)
    if cls == "axe":
        tgt, mx = _num(d.get("vr_target_c")), _num(d.get("vr_max_c"))
        if tgt and tgt > 0:
            base["vr_target"] = tgt
        if mx and mx > 0:
            base["vr_max"] = max(mx, base["vr_target"] + 0.5)
    return base


def device_verdicts(d: dict[str, Any], peers: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """Verdicts for one machine snapshot. ``peers``: other machines of the *same class and model* (optional)."""
    cls = device_class(d)
    name = str(d.get("name") or "?")
    model = str(d.get("model") or "").strip()
    out: dict[str, Any] = {"name": name, "class": cls, "model": model, "type": str(d.get("type") or ""),
                           "online": bool(d.get("online")), "metrics": []}
    m = out["metrics"]
    if not d.get("online"):
        m.append(_metric("online", "connection", None, "not answering", OFFLINE, basis="last poll"))
        return _finish(out)
    lim = _temp_limits(d, cls)
    if cls in {"axe", "antminer"}:
        asic = _num(d.get("hottest_asic_temp_c")) or _num(d.get("asic_temp_c"))
        if asic is None and d.get("chip_temps"):
            vals = [x for x in (_num(v) for v in d.get("chip_temps") or []) if x is not None and x > 0]
            asic = max(vals) if vals else None
        if asic is not None and asic > 0:
            warm_at = lim["asic_target"] + lim["margin"]
            hot_at = lim["asic_max"]
            warm_at = min(warm_at, hot_at)
            label = "hottest chip" if cls == "antminer" else "ASIC temperature"
            m.append(_metric("asic_temp", label, asic, _fmt_t(asic), temp_verdict(asic, warm_at, hot_at),
                             f"warm from {_fmt_t(warm_at)}, hot from {_fmt_t(hot_at)}", "this machine's limits"))
    if cls == "axe":
        vr = _num(d.get("vr_temp_c"))
        if vr is not None and vr > 0:
            warm_at = min(lim["vr_target"] + lim["margin"], lim["vr_max"])
            m.append(_metric("vr_temp", "VR temperature", vr, _fmt_t(vr), temp_verdict(vr, warm_at, lim["vr_max"]),
                             f"warm from {_fmt_t(warm_at)}, hot from {_fmt_t(lim['vr_max'])}", "this machine's limits"))
    if cls == "antminer":
        boards = [x for x in (_num(v) for v in d.get("board_temps") or []) if x is not None and x > 0]
        if boards:
            b = max(boards)
            m.append(_metric("board_temp", "hottest board", b, _fmt_t(b), temp_verdict(b, lim["board_warm"], lim["board_hot"]),
                             f"warm from {_fmt_t(lim['board_warm'])}, hot from {_fmt_t(lim['board_hot'])}", "Antminer board limits"))
    # hashrate: own normal level first
    hr = _num(d.get("hashrate_ghs"))
    if hr is not None:
        exp = _num(d.get("expected_hashrate_ghs"))
        avg = _num(d.get("hashrate_1h_ghs"))
        base, basis = (exp, "its expected hashrate") if exp and exp > 0 else ((avg, "its own 1-hour average") if avg and avg > 0 else (None, ""))
        capped = bool(d.get("bos_tou_active") or d.get("schedule_capped") or d.get("quiet_active") or d.get("tou_limited"))
        tou_exp = _num(d.get("tou_expected_ghs"))
        if capped and tou_exp and tou_exp > 0:
            # v1.18.1.6: a time-of-use limit is active and Swarm Hub knows the capped level: judge against that
            base, basis, capped = tou_exp, "the hashrate expected at the time-of-use limit", False
        if base:
            r = hr / base
            v = OK if r >= HASH_OK_RATIO else (LOW if r >= HASH_LOW_RATIO else VERY_LOW)
            if capped and v != OK:
                v, basis = INFO, basis + "; a time-of-use / quiet limit is active, so lower is expected"
            m.append(_metric("hashrate", "hashrate", hr, fmt_ghs(hr), v, f"{r * 100:.0f}% of {fmt_ghs(base)}", basis))
        else:
            m.append(_metric("hashrate", "hashrate", hr, fmt_ghs(hr), INFO, "", "no normal level known yet"))
        same = [p for p in (peers or []) if p is not d and p.get("online") and _num(p.get("hashrate_ghs"))]
        if model and len(same) >= 2:
            med = statistics.median(float(p["hashrate_ghs"]) for p in same)
            if med > 0:
                r = hr / med
                m.append(_metric("hashrate_peers", f"hashrate vs other {model}", hr, fmt_ghs(hr), OK if r >= PEER_LOW_RATIO else LOW,
                                 f"{r * 100:.0f}% of the median {fmt_ghs(med)} of {len(same)} other {model}", "same model only"))
    pw, pl = _num(d.get("power_w")), _num(d.get("power_limit_w"))
    if pw is not None and pw > 0:
        if pl and pl > 0:
            v = HIGH if pw > pl * POWER_HIGH_RATIO else OK
            m.append(_metric("power", "power", pw, f"{pw:.0f} W", v, f"limit {pl:.0f} W", "this machine's power limit"))
        else:
            m.append(_metric("power", "power", pw, f"{pw:.0f} W", INFO, "", "no power limit to compare with"))
    err, err_hi = _num(d.get("rolling_error_pct")) if d.get("rolling_error_pct") is not None else _num(d.get("error_pct")), _num(d.get("error_high_pct"))
    if err is not None and cls == "axe":
        hi = err_hi if err_hi and err_hi > 0 else 1.0
        m.append(_metric("errors", "hardware error rate", err, f"{err:.2f}%", HIGH if err > hi else OK, f"acceptable up to {hi:.2f}%", "this machine's error limit"))
    return _finish(out)


def _finish(out: dict[str, Any]) -> dict[str, Any]:
    worst = OK
    for mt in out["metrics"]:
        if _RANK.get(mt["verdict"], 0) > _RANK.get(worst, 0):
            worst = mt["verdict"]
    out["status"] = worst
    out["issues"] = [mt for mt in out["metrics"] if mt["verdict"] in ISSUES]
    return out


def fleet_verdicts(devices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    devs = [d for d in devices or [] if isinstance(d, dict)]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for d in devs:
        mdl = str(d.get("model") or "").strip().lower()
        if mdl:
            groups.setdefault((device_class(d), mdl), []).append(d)
    out = []
    for d in devs:
        mdl = str(d.get("model") or "").strip().lower()
        peers = [p for p in groups.get((device_class(d), mdl), []) if p is not d] if mdl else []
        out.append(device_verdicts(d, peers))
    return out


def metric_line(mt: dict[str, Any]) -> str:
    s = f"{mt['label']} {mt['text']}: {LABEL.get(mt['verdict'], mt['verdict'])}"
    extra = "; ".join(x for x in (mt.get("limits"), mt.get("basis")) if x)
    return s + (f" ({extra})" if extra else "")


CLASS_NAME = {"axe": "Bitaxe-class", "antminer": "Antminer", "other": "other miner"}


def verdict_context(verdicts: list[dict[str, Any]]) -> list[str]:
    """Lines for the AI: verdicts, not raw numbers to judge."""
    lines = ["Checks done by Swarm Hub (final - do not re-judge them):"]
    for v in verdicts:
        kind = CLASS_NAME.get(v["class"], v["class"]) + (f", {v['model']}" if v.get("model") else "")
        lines.append(f"- {v['name']} ({kind}): {'ONLINE' if v.get('online') else 'OFFLINE'}, overall {LABEL.get(v['status'], v['status'])}")
        for mt in v["metrics"]:
            lines.append(f"    · {metric_line(mt)}")
    flagged = [(v["name"], mt) for v in verdicts for mt in v["issues"]]
    lines.append("Flagged readings (the ONLY things that may be called a problem): " +
                 ("; ".join(f"{n} {mt['label']} {LABEL.get(mt['verdict'])}" for n, mt in flagged) if flagged else "none"))
    return lines


# ---------------------------------------------------------------------------
# Deterministic report
# ---------------------------------------------------------------------------
_FIX = {
    ("asic_temp", HOT): "Lower the frequency (Max Freq) or improve cooling: check the fan runs, clean the heatsink, give it more air.",
    ("asic_temp", WARM): "Above its target: Swarm Hub steps the frequency down by itself; check airflow if it stays there.",
    ("vr_temp", HOT): "The voltage regulator is too hot: lower the core voltage / frequency and add airflow over the VR area.",
    ("vr_temp", WARM): "The voltage regulator is above its target; a small fan over the VR area helps.",
    ("board_temp", HOT): "A hashboard is too hot: check the fans and the room temperature, and lower the power target.",
    ("board_temp", WARM): "A hashboard is above its normal range; check the fans and airflow.",
    ("hashrate", LOW): "Below its normal level: check the pool connection and the error rate; it can also be a recent restart.",
    ("hashrate", VERY_LOW): "Far below its normal level: check the pool, the power supply and the hashboards / chips.",
    ("hashrate_peers", LOW): "Slower than other machines of the same model: compare their frequency, voltage and temperatures.",
    ("power", HIGH): "Drawing more than its power limit: check the power target on the miner.",
    ("errors", HIGH): "Too many hardware errors: raise the core voltage a little or lower the frequency.",
    ("online", OFFLINE): "Not answering: check it has power and network (Wi-Fi / cable) and that its IP address has not changed.",
}


def explain_issues(verdicts: list[dict[str, Any]]) -> str:
    """Plain explanation built by code (used when the AI is off or its explanation failed the post-check)."""
    lines = []
    for v in verdicts:
        for mt in v["issues"]:
            fix = _FIX.get((mt["key"], mt["verdict"])) or _FIX.get((mt["key"], HOT)) or "Keep an eye on it."
            lines.append(f"- {v['name']}: {mt['label']} {mt['text']} is {LABEL.get(mt['verdict'])}. {fix}")
    return "\n".join(lines) if lines else "Everything Swarm Hub checks is within this machine's normal range on every machine. Nothing to do."


def diagnostics_report(devices: list[dict[str, Any]], now: Optional[float] = None, hostpc: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    now = time.time() if now is None else now
    vs = fleet_verdicts(devices)
    bad = [v for v in vs if v["issues"]]
    hp = hostpc or {}
    pc_lines: list[str] = []
    pc_flags: list[str] = []  # This PC readings that need attention (judged by nk_hostpc's own alert limits)
    if hp.get("enabled"):
        lim = _num(hp.get("gpu_hot_c"))
        for g in hp.get("gpus") or []:
            t = _num(g.get("temp_c"))
            gname = f"GPU {g.get('name') or g.get('index')}"
            if t is None:
                pc_lines.append(f"    · {gname}: temperature unavailable")
                continue
            lim_txt = f" (alert at {_fmt_t(lim)})" if lim is not None else ""
            pc_lines.append(f"    · {gname}: {_fmt_t(t)} " + ("HOT" if g.get("hot") else "OK") + lim_txt)
            if g.get("hot"):
                pc_flags.append(f"{gname} temperature {_fmt_t(t)}: hot{lim_txt}")
        mn = hp.get("miner") or {}
        if mn.get("configured"):
            pc_lines.append("    · local miner: " + ("online" if mn.get("online") else "OFFLINE"))
            if not mn.get("online"):
                pc_flags.append("local miner: offline (its API does not answer)")
    lines = [f"Swarm Hub diagnostics — {datetime.fromtimestamp(now).strftime('%Y-%m-%d %H:%M')}"]
    if not vs:
        lines.append("No machines yet.")
    else:
        lines.append(f"Result: {len(bad)} of {len(vs)} machine(s) need attention." if bad else f"Result: all {len(vs)} machine(s) OK.")
    if pc_flags:
        lines.append("This PC needs attention.")
    if bad or pc_flags:
        lines.append("Needs attention:")
        for v in bad:
            for mt in v["issues"]:
                lines.append(f"- {v['name']}: {metric_line(mt)}")
        for f in pc_flags:
            lines.append(f"- This PC: {f}")
    lines.append("All readings:")
    for v in vs:
        kind = CLASS_NAME.get(v["class"], v["class"]) + (f", {v['model']}" if v.get("model") else "")
        lines.append(f"- {v['name']} ({kind}): {LABEL.get(v['status'], v['status'])}")
        for mt in v["metrics"]:
            lines.append(f"    · {metric_line(mt)}")
    if pc_lines:
        lines.append("This PC:")
        lines.extend(pc_lines)
    lines.append("How the checks work: every machine is judged only against its own limits and normal level, or against "
                 "machines of the same model. Different kinds of machines (for example a Bitaxe and an Antminer) are never compared.")
    expl = explain_issues(vs)
    if pc_flags:
        pc_txt = []
        if any(f.startswith("GPU") for f in pc_flags):
            pc_txt.append("This PC's graphics card is above the alert temperature you set: check its fans and airflow, "
                          "or lower the GPU miner's load.")
        if any(f.startswith("local miner") for f in pc_flags):
            pc_txt.append("The miner on this PC does not answer: check that it is running and was started with the API port "
                          "set in Settings → This PC (-a <port>).")
        expl = "\n".join(([expl] if bad else []) + ["- " + x for x in pc_txt])
    return {"ts": now, "text": "\n".join(lines), "verdicts": vs, "issues": sum(len(v["issues"]) for v in vs) + len(pc_flags),
            "pc_flags": pc_flags, "plain_explanation": expl}


# ---------------------------------------------------------------------------
# Post-check of AI text
# ---------------------------------------------------------------------------
_UNIT = r"(?:\s*(?:°\s*C|ºC|°|degrees?\s*C?|C\b|TH/s|GH/s|PH/s|MH/s|W\b|%|MHz|mV))?"
_UP = r"above|over|higher than|hotter than|greater than|more than|exceeds|exceeding|exceeded|past|beyond"
_DOWN = r"below|under|lower than|cooler than|less than|beneath"
_NUM = r"(?<![\w.:-])(\d+(?:\.\d+)?)"  # not part of a name like "Gamma-1" or a time like 10:30
_CMP = re.compile(_NUM + _UNIT + r"[^.\d\n]{0,40}?\b(" + _UP + "|" + _DOWN + r")\b[^.\d\n]{0,30}?" + _NUM + _UNIT, re.I)
_PROBLEM = re.compile(r"\b(overheat\w*|too hot|running hot|very hot|dangerous(?:ly)?|problem\w*|issue\w*|concern\w*|worr\w+|warning|"
                      r"fail\w*|faulty|underperform\w*|too low|too high|high temperature|critical|alarm\w*|needs? attention)\b", re.I)
_NEG = re.compile(r"\b(no|not|isn'?t|aren'?t|nothing|without|fine|ok|okay|normal|healthy|within|good|comfortable|safe|no need)\b", re.I)
_COMPARE = re.compile(r"\b(than|compared|comparison|versus|vs\.?|relative to|slower|faster|behind|outperform\w*)\b", re.I)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", str(text or "")) if s.strip()]


def postcheck(text: str, verdicts: list[dict[str, Any]]) -> list[str]:
    """Claims in an AI text that contradict the code's checks. Empty list = passed."""
    probs: list[str] = []
    for m in _CMP.finditer(str(text or "")):
        a, word, b = float(m.group(1)), m.group(2).lower(), float(m.group(3))
        up = re.fullmatch(_UP, word, re.I) is not None
        if (up and not a > b) or (not up and not a < b):
            probs.append(f"wrong comparison: \"{m.group(0).strip()}\" ({a:g} is {'not above' if up else 'not below'} {b:g})")
    byname = {v["name"].lower(): v for v in verdicts}
    names = sorted(byname, key=len, reverse=True)
    for sent in _sentences(text):
        low = sent.lower()
        hit = [n for n in names if re.search(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])", low)]
        if not hit:
            continue
        if _PROBLEM.search(sent) and not _NEG.search(sent):
            for n in hit:
                if not byname[n]["issues"]:
                    probs.append(f"calls {byname[n]['name']} a problem, but every check on it is OK: \"{sent[:160]}\"")
        classes = {byname[n]["class"] for n in hit}
        if len(classes) > 1 and _COMPARE.search(sent):
            probs.append(f"compares different kinds of machines ({', '.join(byname[n]['name'] for n in hit)}): \"{sent[:160]}\"")
    seen: set[str] = set()
    return [p for p in probs if not (p in seen or seen.add(p))]
