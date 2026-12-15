"""v1.18.1.2 (test build): read-only AI helper and daily report (v1.18.1.3: coaching prompt, readable facts, beginner notes;
v1.18.1.4: readings are judged by code (nk_verdicts) - the model gets verdicts, may only explain flagged readings, and its
text is post-checked for wrong above/below claims, OK machines called problems and comparisons across machine kinds).

* Off by default. Provider: a local **Ollama** (default http://localhost:11434) or any **OpenAI-compatible**
  API with the user's own key. The key is kept in ``userdata/ai_secret.json`` (owner-only file), never sent
  to the browser, never logged, never put in backups or diagnostics.
* **Read-only:** the model only gets a compact text summary of the dashboard (machines, recent alerts,
  tuning log, active faults, node status) and plain chat. Nothing it answers is acted on: it has no tools and
  Swarm Hub never parses its replies for commands, so it can't change miners or settings.
* **Scrubbed context:** wallet / payout addresses, passwords, tokens, keys, MAC addresses and (by default) IP
  addresses are removed before anything is sent. Machine and worker names stay (they help the answers).
* **Daily report** at a set local time (default 07:00): a plain summary built by Swarm Hub itself, rewritten
  by the AI when it is on and answers in time; otherwise the plain summary is used. Shown on the dashboard and,
  if chosen, sent through the notification channels already set up (webhooks / desktop toast).
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

LOG = logging.getLogger("autotune.minerhearth.ai")

SECRET_FILE = "ai_secret.json"
REPORTS_FILE = "ai_reports.json"
MAX_REPORTS = 14
MAX_CONTEXT_CHARS = 14000
COMPACT_CONTEXT_CHARS = 7000   # v1.18.1.6: small local models (Ollama) get a trimmed summary
MAX_QUESTION_CHARS = 2000
MAX_HISTORY = 8
LIST_MODELS_TIMEOUT = 8.0  # v1.18.1.7: listing Ollama / API models is a short check, not a chat
USER_AGENT = "SwarmHub/1.18 (+ai helper)"

PROVIDERS = {"ollama": "Local Ollama", "openai": "OpenAI-compatible API (your key)"}

SYSTEM_PROMPT = (
    "You are the friendly, read-only helper inside Swarm Hub, a dashboard for home Bitcoin / crypto miners (Bitaxe, "
    "NerdAxe, Antminers, ...). Many users are beginners: coach them.\n"
    "How to answer:\n"
    "1. Plain words first. Short sentences; explain any mining term the first time you use it.\n"
    "2. When something is wrong: say the likely cause first, then the fix (what to click or check, step by step).\n"
    "3. Put numbers in context (e.g. '72 °C - comfortable for this machine', '3.89G - your best this session') and use "
    "the units exactly as written in the summary (TH/s, GH/s, K/M/G/T for difficulty). Never print raw scientific numbers like 3.89e+09.\n"
    "4. Say which machine and when, when the summary has it.\n"
    "5. Don't paste raw log lines or the summary itself unless the user asks for them.\n"
    "6. You can only read the summary below. You cannot change miners, pools, power targets or settings and must never "
    "claim you did; tell the user where to change it in Swarm Hub or on the miner instead.\n"
    "7. If the summary doesn't contain the answer, say so plainly. Keep answers brief unless asked for detail.\n"
    "8. Swarm Hub has already checked every reading and gives each one a verdict (OK, warm, hot, low, very low, high, "
    "offline). The verdicts are final. Never call a reading a problem, an issue, too hot, too low or a concern unless it "
    "is in the 'Flagged readings' list. Do not work out yourself whether a number is above or below a limit: repeat the verdict.\n"
    "9. Each machine is judged only against its own limits and normal level, or against machines of the same model. Never "
    "compare different kinds of machines (for example a Bitaxe Gamma with an Antminer): their temperatures, hashrates and "
    "power are not comparable.\n"
    "10. Name only places in the 'Places that exist in Swarm Hub' list, with exactly those names (there are no tabs). "
    "If something doesn't exist, say so and give the real alternative from the list. Link a place with its token, e.g. "
    "[[set.schedule]] or [[card:<machine name>]].\n"
    "11. If the facts don't have it, say 'I don't have that data' and how to get it. Never guess numbers, names or settings.\n"
    "12. Use the owner's notes (e.g. a machine unplugged for repair). During a time-of-use limit lower hashrate is expected; "
    "it is a problem only when flagged.\n"
    "13. Whether a machine is up NOW is only what the 'Live status right now' lines say (ONLINE or OFFLINE). Alerts and "
    "notes are about the past: never call a machine offline unless that line says OFFLINE, and say 'I don't know' rather than guess.\n"
    "14. Firmware = only what each machine's line says after 'firmware' (as the miner reports it). Never guess it from the "
    "machine type. Swarm Hub never updates firmware.\n"
    "15. Never state a test-point voltage or resistance: Swarm Hub's own table answers those (Details → Board test points)."
)
SUGGEST_RULE = (
    "15. You may propose at most two changes the owner can apply with one click. Put each on its own last line exactly as\n"
    "SUGGEST: {\"setting\": \"alerts.hashrate_drop.drop_pct\", \"value\": 40, \"why\": \"short reason\"}\n"
    "or SUGGEST: {\"machine\": \"<exact name>\", \"change\": {\"max_freq\": 550}, \"why\": \"short reason\"}.\n"
    "Settings you may suggest: {settings}. Machine keys: {machine}. Only suggest when it clearly helps; never claim it is done - "
    "the owner decides with Apply or Cancel."
)


class AIError(Exception):
    def __init__(self, message: str, kind: str = "error"):
        super().__init__(message)
        self.kind = kind  # error | timeout | refused | auth | not_found | bad_answer | off | no_key | no_model


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
_SMALL_MODEL = re.compile(r"(?:^|[:\-_ ])(?:0\.\d|[123](?:\.\d)?)b\b", re.I)


def model_hint(provider: str, model: str) -> str:
    """v1.18.1.7: a gentle hint (never a change) when a local model is 3B or smaller."""
    m = str(model or "").strip()
    if provider == "ollama" and (_SMALL_MODEL.search(m) or re.fullmatch(r"(?i)llama3\.2(?::latest)?", m)):  # a bare llama3.2 is the 3B
        return ("Small models (about 3 billion parameters or less) often mix up facts. Swarm Hub checks and corrects what it can and builds "
                "the important answers itself, but a larger model such as llama3.1:8b or qwen2.5:7b is more reliable if this computer has the memory "
                "(7-8B models run on the CPU, slowly, without a big graphics card).")
    return ""


def default_settings() -> dict[str, Any]:
    return {"enabled": False, "provider": "ollama", "ollama_url": "http://localhost:11434", "ollama_model": "",
            "openai_base": "https://api.openai.com/v1", "openai_model": "gpt-4o-mini", "timeout_sec": 60,
            "mask_ips": True, "allow_remote_chat": False, "report": {"enabled": False, "time": "07:00", "use_ai": True, "notify": False},
            "suggestions": False, "use_notes": True}


def _bool(v: Any, default: bool) -> bool:
    if v is None:
        return default
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "true", "yes", "on"}


def _clean_url(v: Any, default: str) -> str:
    u = str(v or "").strip().rstrip("/")[:300]
    return u if re.match(r"^https?://[^\s/]+", u) else default


def normalize_settings(raw: Any) -> dict[str, Any]:
    r = raw if isinstance(raw, dict) else {}
    d = default_settings()
    d["enabled"] = _bool(r.get("enabled"), False)
    d["provider"] = r.get("provider") if r.get("provider") in PROVIDERS else "ollama"
    d["ollama_url"] = _clean_url(r.get("ollama_url"), d["ollama_url"])
    d["ollama_model"] = re.sub(r"[^\w.:/@+-]", "", str(r.get("ollama_model") or ""))[:120]
    d["openai_base"] = _clean_url(r.get("openai_base"), d["openai_base"])
    d["openai_model"] = re.sub(r"[^\w.:/@+-]", "", str(r.get("openai_model") or d["openai_model"]))[:120] or d["openai_model"]
    try:
        d["timeout_sec"] = max(10, min(300, int(float(r.get("timeout_sec", 60)))))
    except (TypeError, ValueError):
        pass
    d["mask_ips"] = _bool(r.get("mask_ips"), True)
    d["allow_remote_chat"] = _bool(r.get("allow_remote_chat"), False)
    d["suggestions"] = _bool(r.get("suggestions"), False)  # v1.18.1.6: Apply/Cancel cards, off by default
    d["use_notes"] = _bool(r.get("use_notes"), True)
    rep = r.get("report") if isinstance(r.get("report"), dict) else {}
    t = str(rep.get("time") or "07:00").strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", t)
    d["report"] = {"enabled": _bool(rep.get("enabled"), False),
                   "time": f"{int(m.group(1)):02d}:{m.group(2)}" if m and int(m.group(1)) < 24 and int(m.group(2)) < 60 else "07:00",
                   "use_ai": _bool(rep.get("use_ai"), True), "notify": _bool(rep.get("notify"), False)}
    return d


# ---------------------------------------------------------------------------
# Scrubbing
# ---------------------------------------------------------------------------
_ADDR_RES = [
    re.compile(r"\b(?:bitcoincash|ecash|bchtest|ectest|simpleledger|etoken):[02-9ac-hj-np-z]{20,}\b", re.I),
    re.compile(r"\b(?:bc|tb|ltc|tltc|bcrt)1[02-9ac-hj-np-z]{20,90}\b", re.I),
    re.compile(r"\b[qp][02-9ac-hj-np-z]{40,}\b"),                       # CashAddr without prefix
    re.compile(r"\b[13mnLMD2][a-km-zA-HJ-NP-Z1-9]{25,34}\b"),         # base58 (BTC / LTC / DOGE ...)
    re.compile(r"\b0x[0-9a-fA-F]{40}\b"),                               # EVM style
    re.compile(r"\bt1[a-km-zA-HJ-NP-Z1-9]{33}\b"),                      # ZEC transparent
]
_SECRET_KV = re.compile(r"(?i)\b(pass(?:word)?|passwd|pwd|token|secret|api[_-]?key|authorization|cookie|session[_-]?(?:id|token|key)?|pin|totp)\b(\s*[=:]\s*)([^\s,;\"']{3,})")
_BEARER = re.compile(r"(?i)\b(bearer)(\s+)([A-Za-z0-9._~+/=-]{8,})")
_API_TOKEN = re.compile(r"\b(?:sk-|xai-|gsk_|ghp_|gho_|github_pat_|hf_|AIza|key-)[A-Za-z0-9_-]{12,}")  # v1.18.1.6: bare API keys
_MAC = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
_IPV4 = re.compile(r"\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_SECRET_KEYS = re.compile(r"(?i)pass|token|secret|key|auth|cookie|session|pin|totp|otp|ssid|mac|wifi|email|user")


def _versions() -> set[str]:
    try:
        import nk_faults
        return set(nk_faults.app_versions())
    except Exception:  # noqa: BLE001
        return set()


def scrub_text(text: Any, mask_ips: bool = True) -> str:
    t = str(text if text is not None else "")
    for rx in _ADDR_RES:
        t = rx.sub("[address]", t)
    t = _BEARER.sub(lambda m: m.group(1) + m.group(2) + "[hidden]", t)
    t = _SECRET_KV.sub(lambda m: m.group(1) + m.group(2) + ("[hidden]" if m.group(3) != "Bearer" else m.group(3)), t)
    t = _API_TOKEN.sub("[key]", t)
    t = _MAC.sub("[mac]", t)
    t = _EMAIL.sub("[email]", t)
    if mask_ips:
        vers = _versions()
        t = _IPV4.sub(lambda m: m.group(0) if m.group(0) in vers else f"{m.group(1)}.{m.group(2)}.x.x", t)
    return t


def _host_only(url: Any) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    if "://" not in u:
        u = "x://" + u
    try:
        return (urllib.parse.urlsplit(u).hostname or "")[:80]
    except ValueError:
        return ""


def _worker(user: Any) -> str:
    u = str(user or "")
    return u.split(".", 1)[1][:40] if "." in u else ""


# ---------------------------------------------------------------------------
# Context (what the model sees)
# ---------------------------------------------------------------------------
# (key, label, kind) kind: ghs | diff | temp | list_temp | w | sec | txt
# v1.18.1.4: temperatures, hashrate, power and error rate are NOT listed raw any more; they go in as verdicts
# (nk_verdicts.verdict_context), so the model can't misjudge them.
_DEV_KEYS = [("type", "type", "txt"), ("model", "model", "txt"), ("firmware", "fw", "txt"), ("version", "version", "txt"),
             ("online", "status", "state"),
             ("fan_rpms", "fan rpm", "txt"), ("j_per_th", "J/TH", "txt"),
             ("frequency_mhz", "MHz", "txt"), ("core_voltage_mv", "mV", "txt"), ("uptime_sec", "up", "sec"),
             ("best_session_diff", "session best share", "diff"), ("best_diff", "best share ever", "diff"),
             ("last_action", "last action", "txt"), ("last_reason", "why", "txt"), ("bos_last_reason", "power target", "txt"),
             ("bos_cap_note", "power note", "txt"), ("error", "error", "txt")]


def fmt_diff(v: Any) -> str:
    """Share difficulty the dashboard way: 3.89e+09 -> 3.89G (K / M / G / T / P)."""
    try:
        n = float(v)
    except (TypeError, ValueError):
        return "–"
    for lim, div, suf, dec in ((1e15, 1e15, "P", 2), (1e12, 1e12, "T", 2), (1e9, 1e9, "G", 2), (1e6, 1e6, "M", 2), (1e4, 1e3, "K", 1)):
        if abs(n) >= lim:
            return f"{n / div:.{dec}f}{suf}"
    return f"{n:.0f}" if n == int(n) else f"{n:.2f}"


def fmt_ghs(v: Any) -> str:
    """Hashrate given in GH/s, shown the dashboard way (GH/s, TH/s, PH/s)."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "–"
    if abs(x) >= 1e6:
        return f"{x / 1e6:.2f} PH/s"
    if abs(x) >= 1000:
        return f"{x / 1000:.2f} TH/s"
    return f"{x:.1f} GH/s"


def fmt_dur(sec: Any) -> str:
    try:
        s = max(0.0, float(sec))
    except (TypeError, ValueError):
        return "–"
    if s < 90:
        return f"{s:.0f} s"
    if s < 5400:
        return f"{s / 60:.0f} min"
    if s < 172800:
        return f"{s / 3600:.1f} h"
    return f"{s / 86400:.1f} days"


def _when(ts: Any, now: float) -> str:
    try:
        t = float(ts)
    except (TypeError, ValueError):
        return ""
    if t <= 0:
        return ""
    return f"{datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M')} ({fmt_dur(now - t)} ago)"


def _fmt_kind(v: Any, kind: str) -> str:
    if kind == "ghs":
        return fmt_ghs(v)
    if kind == "diff":
        return fmt_diff(v)
    if kind == "temp":
        return f"{float(v):.0f} °C" if isinstance(v, (int, float)) else str(v)
    if kind == "list_temp":
        return "/".join(f"{float(x):.0f}" for x in list(v)[:12] if isinstance(x, (int, float))) + " °C"
    if kind == "w":
        return f"{float(v):.0f} W" if isinstance(v, (int, float)) else str(v)
    if kind == "sec":
        return fmt_dur(v)
    if kind == "state":
        return "ONLINE" if v else "OFFLINE"
    return _fmt_val(v)


def _fmt_val(v: Any) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.4g}" if abs(v) < 1e6 else fmt_diff(v)
    if isinstance(v, (list, tuple)):
        return "/".join(_fmt_val(x) for x in list(v)[:12])
    return str(v)


def key_facts(snap: dict[str, Any], now: float) -> list[str]:
    """Pre-digested facts so the model doesn't have to dig numbers out of raw fields."""
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    bests = snap.get("bests") or {}
    out: list[str] = []
    on = [d for d in devs if d.get("online")]
    tot_h = sum(float(d.get("hashrate_ghs") or 0) for d in on)
    tot_w = sum(float(d.get("power_w") or 0) for d in on)
    if devs:
        line = f"{len(on)} of {len(devs)} machines online, together {fmt_ghs(tot_h)}"
        if tot_w > 0:
            line += f" using {tot_w:.0f} W" + (f" (about {tot_w / (tot_h / 1000):.1f} W/TH)" if tot_h > 0 else "")
        out.append(line)
    off = [str(d.get("name")) for d in devs if not d.get("online")]
    if devs:
        out.append("Offline machines right now: " + (", ".join(off) if off else "none"))
    # highest share difficulty (all-time record if Swarm Hub has one, else the miner's own "best ever")
    rec = []
    for d in devs:
        n = str(d.get("name"))
        b = bests.get(n) or {}
        at = b.get("all_time_best") or d.get("best_diff")
        if at:
            rec.append((float(at), n, b.get("all_time_ts")))
    if rec:
        v, n, ts = max(rec)
        out.append(f"Highest share difficulty by any connected miner: {fmt_diff(v)} by {n}" + (f", reached {_when(ts, now)}" if _when(ts, now) else ""))
    ses = []
    for d in devs:
        n = str(d.get("name"))
        b = bests.get(n) or {}
        sv = b.get("session_best") or d.get("best_session_diff")
        if sv:
            ses.append((float(sv), n, b.get("session_start_ts")))
    if ses:
        v, n, ts = max(ses)
        out.append(f"Current session's best share: {fmt_diff(v)} by {n}" + (f" (session since {_when(ts, now)})" if _when(ts, now) else ""))
    # v1.18.1.4: no "hottest machine" across the fleet any more - a Bitaxe and an Antminer have different limits.
    # Each machine's temperatures come with their own verdict instead (nk_verdicts).
    for d in devs:
        if d.get("bos_cap_note"):
            out.append(f"{d.get('name')}: Braiins holds {d.get('bos_holding_w') or d.get('power_limit_w')} W of the {d.get('bos_requested_w')} W asked"
                       + (f" - {d.get('bos_reason_text')}" if d.get("bos_reason_text") else ""))
    return out


# v1.18.1.6: section budgets (characters) - full and compact (small local models)
_BUDGET = {"head": (3000, 1600), "verdicts": (4500, 2400), "tou": (1200, 700), "notes": (1200, 700), "settings": (1800, 1000),
           "details": (4000, 1200), "missing": (900, 600), "history": (2200, 900), "tuner": (1800, 800), "pool": (1500, 800),
           "faults": (1200, 600), "alerts": (1800, 700), "nodes": (700, 300), "uimap": (5200, 2600),
           "early": (900, 450), "repairs": (900, 400), "prices": (700, 400)}
_FOCUS_FIRST = {"tou": ["tou", "settings"], "history": ["history"], "tuner": ["tuner"], "pool": ["pool"], "alerts": ["alerts"], "settings": ["settings"]}


def _trim(lines: list[str], budget: int) -> list[str]:
    out, n = [], 0
    for ln in lines:
        if n + len(ln) + 1 > budget:
            out.append("[…shortened]")
            break
        out.append(ln)
        n += len(ln) + 1
    return out


def context_sections(snap: dict[str, Any], mask_ips: bool = True, now: Optional[float] = None, question: str = "",
                     compact: bool = False) -> list[tuple[str, list[str]]]:
    now = time.time() if now is None else now
    import nk_aiextra
    lines = [f"Swarm Hub status at {datetime.fromtimestamp(now).astimezone().strftime('%Y-%m-%d %H:%M %Z')}"]
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    fleet = snap.get("fleet") or {}
    if fleet:
        lines.append("Fleet: " + ", ".join(f"{k}={_fmt_val(v)}" for k, v in fleet.items() if v is not None))
    import nk_verdicts
    verdicts = nk_verdicts.fleet_verdicts(devs)
    lines += nk_aiextra.status_lines(devs, verdicts, compact)
    import nk_facts  # v1.18.1.8: machine type / chip / firmware per machine (firmware = what the miner reports)
    if compact and len(devs) <= 12:
        lines = nk_facts.merge_identity(lines, devs)  # one line per machine: live status + type + firmware
    else:
        lines += nk_facts.identity_lines(devs)
    facts = key_facts(snap, now)
    if facts:
        lines.append("Key facts:")
        lines += [f"- {f}" for f in facts]
    secs: list[tuple[str, list[str]]] = [("head", lines)]
    secs.append(("verdicts", nk_verdicts.verdict_context(verdicts)))
    secs.append(("tou", nk_aiextra.tou_lines(devs)))
    notes = [n for n in snap.get("notes") or [] if isinstance(n, dict) and n.get("text")]
    if notes:
        secs.append(("notes", ["Notes the owner asked you to remember (written in the past; the live status above wins if they disagree):"]
                             + nk_aiextra.annotate_notes(notes[-15:], devs)))
    if snap.get("settings_lines"):
        secs.append(("settings", list(snap["settings_lines"])))
    det = [f"Machine details ({len(devs)}):"]
    for d in devs:
        cap = d.get("bos_cap_note")
        parts = [f"{k2}={_fmt_kind(d.get(k), kind)}" for k, k2, kind in _DEV_KEYS if d.get(k) not in (None, "", [], {})
                 and not (cap and k in {"last_reason", "bos_last_reason"} and d.get(k) == cap)
                 # v1.18.1.8: type / firmware / version / status are already on the machine's live-status line (compact)
                 # or in the "Machine type and firmware" block; don't repeat them here
                 and k not in ({"type", "firmware", "version", "model"} if compact and len(devs) <= 12
                               else {"firmware", "version"})]
        if d.get("ip"):
            parts.insert(0, f"ip={str(d.get('ip'))[:60]}")  # masked to a.b.x.x unless "Hide IP addresses" is off
        host = _host_only(d.get("pool_url"))
        if host:
            parts.append(f"pool={host}" + (f" worker={_worker(d.get('pool_user'))}" if _worker(d.get("pool_user")) else ""))
        if d.get("using_fallback_stratum"):
            parts.append("on backup pool")
        if parts or not (compact and len(devs) <= 12):
            det.append(f"- {d.get('name')}: " + "; ".join(parts))
    secs.append(("details", det if len(det) > 1 else []))
    if "settings_lines" in snap or "history" in snap:  # the hub's snapshot (not the bare test snapshots)
        secs.append(("missing", nk_aiextra.missing_data_lines(snap, snap.get("settings_raw") or {})))
    if snap.get("history"):
        secs.append(("history", nk_aiextra.history_lines(snap["history"], snap.get("alert_tally") or {}, compact)))
    for key in ("early", "repairs", "prices"):  # v1.18.1.7 / v1.18.1.8 coin prices: slow-trend early warnings; the owner's repair log (history only)
        if snap.get(key):
            secs.append((key, [str(x)[:300] for x in snap[key]][:25]))
    tl = nk_aiextra.tuner_lines(snap.get("tuning") or [], now)
    if tl:
        secs.append(("tuner", tl))
    pl = nk_aiextra.pool_lines(snap.get("userstats") or {}, snap.get("events") or [], snap.get("econ") or {}, now, compact)
    if pl:
        secs.append(("pool", pl))
    faults = snap.get("faults") or {}
    act = [(n, f) for n, fl in faults.items() for f in (fl or [])]
    if act:
        secs.append(("faults", ["Active faults:"] + [f"- {n}: [{f.get('severity')}] {f.get('title')} — {str(f.get('text') or '')[:200]}" for n, f in act[:20]]))
    evs = [e for e in snap.get("events") or [] if isinstance(e, dict) and now - float(e.get("ts") or 0) < 86400]
    if evs:
        # grouped by what happened (count + last time) instead of raw log lines
        groups: dict[str, list] = {}
        for e in evs:
            key = f"[{e.get('level')}] {e.get('title')}"
            g = groups.setdefault(key, [0, 0.0, ""])
            g[0] += 1
            if float(e.get("ts") or 0) >= g[1]:
                g[1], g[2] = float(e.get("ts") or 0), str(e.get("message") or "")[:120]
        al = [f"Alerts in the last 24 h ({len(evs)}) - PAST events, not the current state (see Live status above):"]
        live = {str(d.get("name")): bool(d.get("online")) for d in devs}
        for key, (n, ts, msg) in sorted(groups.items(), key=lambda kv: kv[1][1])[-15:]:
            tag = ""
            low = key.lower()
            if "offline" in low or "not answering" in low:
                hit = [nm for nm in live if nm.lower() in low or nm.lower() in msg.lower()]
                if hit and all(live[nm] for nm in hit):
                    tag = f" [PAST - {', '.join(hit)} ONLINE now]"
            al.append(f"- {key}" + (f" ×{n}" if n > 1 else "") + f", last at {datetime.fromtimestamp(ts).strftime('%H:%M')}" + tag + (f": {msg}" if msg else ""))
        secs.append(("alerts", al))
    nodes = snap.get("nodes") or {}
    if nodes.get("enabled") and nodes.get("nodes"):
        secs.append(("nodes", ["Nodes:"] + [f"- {n.get('name') or n.get('coin')}: {'OK' if n.get('ok') else 'problem'} {str(n.get('summary') or n.get('error') or '')[:200]}"
                                         for n in nodes["nodes"][:6]]))
    if snap.get("with_uimap", True):
        import nk_uimap
        secs.append(("uimap", nk_uimap.map_text(question, compact).splitlines()))
    return secs


def build_context(snap: dict[str, Any], mask_ips: bool = True, now: Optional[float] = None, question: str = "",
                  compact: bool = False, focus: Optional[list[str]] = None) -> str:
    """Compact plain-text status for the model. snap: {devices: [...], events: [...], tuning: [...], faults: {...},
    nodes: {...}, fleet: {...}} plus (v1.18.1.6, from the hub) settings_lines, history, alert_tally, userstats, econ,
    notes. Only whitelisted fields, then scrubbed. Each section has a budget; small models get the compact budgets and
    the sections the question is about first."""
    secs = context_sections(snap, mask_ips, now, question, compact)
    idx = 1 if compact else 0
    limit = COMPACT_CONTEXT_CHARS if compact else MAX_CONTEXT_CHARS
    want = []
    for f in focus or []:
        want += _FOCUS_FIRST.get(f, [])
    order = ["head", "verdicts"] + want + ["tou", "notes", "settings", "details", "missing", "history", "early", "repairs", "prices", "tuner", "pool", "faults", "alerts", "nodes", "uimap"]
    rank = {k: i for i, k in reversed(list(enumerate(order)))}
    secs.sort(key=lambda kv: rank.get(kv[0], 99))
    out: list[str] = []
    used = 0
    keep_last = [kv for kv in secs if kv[0] == "uimap"]
    body = [kv for kv in secs if kv[0] != "uimap"]
    map_lines = _trim(keep_last[0][1], _BUDGET["uimap"][idx]) if keep_last else []
    room = limit - sum(len(x) + 1 for x in map_lines)
    for name, lines in body:
        if not lines:
            continue
        bud = _BUDGET.get(name, (1500, 700))[idx]
        if name == "verdicts" and len(lines) > 1:  # the "Flagged readings" line always stays
            part = _trim(lines[:-1], max(200, bud - len(lines[-1]) - 1)) + [lines[-1]]
        else:
            part = _trim(lines, bud)
        size = sum(len(x) + 1 for x in part)
        if used + size > room:
            if name == "verdicts" and len(part) > 1:
                part = _trim(part[:-1], max(200, room - used - len(part[-1]) - 1)) + [part[-1]]
                size = sum(len(x) + 1 for x in part)
            elif name == "head":
                part = _trim(part, max(200, room - used))
                size = sum(len(x) + 1 for x in part)
            else:
                continue
        out += part
        used += size
    text = scrub_text("\n".join(out + map_lines), mask_ips)
    if len(text) > limit + 200:
        text = text[:limit] + "\n[summary shortened]"
    return text


def _ghs(v: Any) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "–"
    return f"{x / 1000:.2f} TH/s" if x >= 1000 else f"{x:.0f} GH/s"


def plain_report(snap: dict[str, Any], now: Optional[float] = None, prev: Optional[dict[str, Any]] = None) -> str:
    """The non-AI daily summary (also the fallback). v1.18.1.6: plus What changed / Flagged / What to check, built by
    code from the verdicts, the history and the owner's notes."""
    now = time.time() if now is None else now
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    on = [d for d in devs if d.get("online")]
    tot_h = sum(float(d.get("hashrate_ghs") or 0) for d in on)
    tot_w = sum(float(d.get("power_w") or 0) for d in on)
    out = [f"Swarm Hub daily report — {datetime.fromtimestamp(now).strftime('%a %d %b %Y %H:%M')}",
           f"Machines online: {len(on)} of {len(devs)} · total {_ghs(tot_h)} · {tot_w:.0f} W"]
    off = [d.get("name") for d in devs if not d.get("online")]
    if off:
        out.append("Offline: " + ", ".join(str(x) for x in off))
    import nk_verdicts
    vmap = {v["name"]: v for v in nk_verdicts.fleet_verdicts(devs)}
    for d in devs:
        if not d.get("online"):
            continue
        t = d.get("hottest_asic_temp_c") or d.get("asic_temp_c")
        bits = [_ghs(d.get("hashrate_ghs"))]
        if t:
            bits.append(f"{float(t):.0f} °C")
        if d.get("power_w"):
            bits.append(f"{float(d['power_w']):.0f} W")
        if d.get("bos_cap_note"):
            bits.append("power capped by the miner")
        v = vmap.get(str(d.get("name")))
        verdict = ""
        if v is not None:  # v1.18.1.4: the code's verdict, judged against this machine's own limits
            verdict = " — OK" if not v["issues"] else " — needs attention: " + ", ".join(
                f"{mt['label']} {nk_verdicts.LABEL.get(mt['verdict'])}" for mt in v["issues"])
        out.append(f"- {d.get('name')}: " + ", ".join(bits) + verdict)
    evs = [e for e in snap.get("events") or [] if isinstance(e, dict) and now - float(e.get("ts") or 0) < 86400]
    probs = [e for e in evs if e.get("level") in {"problem", "block"}]
    blocks = [e for e in evs if e.get("level") == "block" or e.get("kind") == "block"]
    out.append(f"Last 24 h: {len(evs)} alert(s), {len(probs)} problem(s)" + (f", {len(blocks)} block(s) found!" if blocks else ""))
    live = {str(d.get("name")): bool(d.get("online")) for d in devs}
    for e in probs[-5:]:  # v1.18.1.7: past alerts say when they were and whether the machine is back
        tag = ""
        if e.get("kind") == "offline" and live.get(str(e.get("device"))):
            tag = " (earlier - it is online now)"
        try:
            when = datetime.fromtimestamp(float(e["ts"])).strftime("%H:%M") + " "
        except (KeyError, TypeError, ValueError):
            when = ""
        out.append(f"  • {when}{e.get('title')}{tag}")
    tun = [t for t in snap.get("tuning") or [] if isinstance(t, dict) and now - float(t.get("ts") or 0) < 86400]
    if tun:
        out.append(f"Tuning changes: {len(tun)}")
    faults = snap.get("faults") or {}
    nf = sum(len(v or []) for v in faults.values())
    if nf:
        out.append(f"Active faults: {nf} (" + ", ".join(f"{n}: {(fl or [{}])[0].get('title', '')}" for n, fl in faults.items() if fl)[:300] + ")")
    nodes = snap.get("nodes") or {}
    if nodes.get("enabled"):
        bad = [n.get("name") for n in nodes.get("nodes") or [] if n.get("ok") is False]
        out.append("Nodes: " + ("all OK" if not bad else "problem: " + ", ".join(str(b) for b in bad)))
    try:
        import nk_aiextra
        out += nk_aiextra.report_sections(snap, prev, now)
    except Exception:  # noqa: BLE001
        LOG.exception("daily report sections failed")
    return scrub_text("\n".join(out), True)


# ---------------------------------------------------------------------------
# HTTP to the model
# ---------------------------------------------------------------------------
HttpPost = Callable[[str, dict, Optional[bytes], float, str], "tuple[int, bytes]"]


def default_http(url: str, headers: dict, body: Optional[bytes], timeout: float, method: str = "POST") -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, method=method, headers=dict({"User-Agent": USER_AGENT, "Accept": "application/json"}, **headers))
    ctx = None
    if url.lower().startswith("https://"):
        try:
            import nk_tls
            ctx = nk_tls.client_context()
        except Exception:  # noqa: BLE001
            ctx = None
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:  # noqa: S310 - user-configured AI endpoint
            return int(resp.status or 200), resp.read(4 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        try:
            return int(exc.code), exc.read(65536)
        except Exception:  # noqa: BLE001
            return int(exc.code), b""
    except (urllib.error.URLError, OSError, ValueError) as exc:
        try:
            import nk_tls
            kind, msg = nk_tls.describe_error(exc, timeout)
        except Exception:  # noqa: BLE001
            kind, msg = "error", str(exc)[:120]
        if kind == "timeout":
            raise AIError(f"The AI didn't answer within {timeout:g} s (a local model can be slow the first time; try again or raise the timeout).", "timeout") from None
        if kind == "refused":
            raise AIError("Connection refused: is Ollama (or the API) running at that address?", "refused") from None
        raise AIError(msg, kind) from None


def _err_from_status(st: int, body: bytes, provider: str) -> AIError:
    detail = ""
    try:
        j = json.loads(body.decode("utf-8", "replace"))
        e = j.get("error") if isinstance(j, dict) else None
        detail = str(e.get("message") if isinstance(e, dict) else e or "")[:200]
    except Exception:  # noqa: BLE001
        pass
    detail = re.sub(r"(sk-|key-)[A-Za-z0-9_-]{6,}", "[key]", detail)
    if st in (401, 403):
        return AIError(f"HTTP {st}: the API key was rejected." + (f" ({detail})" if detail else ""), "auth")
    if st == 404:
        return AIError(f"HTTP 404: model or address not found." + (f" ({detail})" if detail else ""), "not_found")
    if st == 429:
        return AIError("HTTP 429: the API is rate limiting or out of credit." + (f" ({detail})" if detail else ""), "rate_limited")
    return AIError(f"HTTP {st} from the {PROVIDERS.get(provider, provider)}." + (f" ({detail})" if detail else ""))



def fmt_model_size(n: Any) -> str:
    """Human size for an Ollama model (bytes → '4.7 GB')."""
    try:
        v = int(n)
    except (TypeError, ValueError):
        return ""
    if v <= 0:
        return ""
    for div, suf in ((1e12, "TB"), (1e9, "GB"), (1e6, "MB"), (1e3, "KB")):
        if v >= div:
            x = v / div
            return f"{x:.0f} {suf}" if x >= 10 else f"{x:.1f} {suf}"
    return f"{v} B"


def _model_bare(name: str) -> str:
    n = str(name or "").strip()
    return n[:-7] if n.endswith(":latest") else n


def model_installed(name: str, names: list[str]) -> bool:
    """True if `name` is in the installed list, treating 'llama3.2' and 'llama3.2:latest' as the same."""
    n = str(name or "").strip()
    if not n:
        return False
    listed = [str(x) for x in names]
    bare = {_model_bare(x) for x in listed}
    return n in listed or n + ":latest" in listed or _model_bare(n) in bare


def parse_ollama_models(raw: bytes) -> list[dict[str, Any]]:
    """Installed models from Ollama's /api/tags body (name + size; no digests or other identifiers)."""
    try:
        data = json.loads((raw or b"").decode("utf-8", "replace"))
    except (ValueError, AttributeError, UnicodeDecodeError):
        return []
    rows, seen = [], set()
    for m in (data.get("models") if isinstance(data, dict) else None) or []:
        if not isinstance(m, dict):
            continue
        name = str(m.get("name") or m.get("model") or "").strip()[:120]
        if not name or name in seen:
            continue
        seen.add(name)
        size = m.get("size")
        size_i = int(size) if isinstance(size, (int, float)) and size >= 0 else None
        det = m.get("details") if isinstance(m.get("details"), dict) else {}
        rows.append({"name": name, "size": size_i, "size_text": fmt_model_size(size_i) if size_i is not None else "",
                     "parameter_size": str(det.get("parameter_size") or "")[:24]})
    rows.sort(key=lambda r: r["name"].lower())
    return rows[:80]


def parse_openai_models(raw: bytes) -> list[dict[str, Any]]:
    try:
        data = json.loads((raw or b"").decode("utf-8", "replace"))
    except (ValueError, AttributeError, UnicodeDecodeError):
        return []
    rows, seen = [], set()
    for m in (data.get("data") if isinstance(data, dict) else None) or []:
        if not isinstance(m, dict):
            continue
        name = str(m.get("id") or "").strip()[:120]
        if not name or name in seen:
            continue
        seen.add(name)
        rows.append({"name": name, "size": None, "size_text": "", "parameter_size": ""})
    rows.sort(key=lambda r: r["name"].lower())
    return rows[:80]


class SecretStore:
    """The OpenAI-compatible API key. File: userdata/ai_secret.json (chmod 600). Never returned to the browser."""

    def __init__(self, ud: Optional[Path]):
        self.path = (Path(ud) / SECRET_FILE) if ud else None
        self._mem = ""
        self._lock = threading.Lock()

    def get(self) -> str:
        with self._lock:
            if self.path is None:
                return self._mem
            try:
                return str(json.loads(self.path.read_text(encoding="utf-8")).get("openai_key") or "")
            except (OSError, ValueError, AttributeError):
                return ""

    def has(self) -> bool:
        return bool(self.get())

    def set(self, key: str) -> None:
        key = str(key or "").strip()
        if len(key) > 400 or re.search(r"\s", key):
            raise AIError("That doesn't look like an API key.")
        with self._lock:
            if self.path is None:
                self._mem = key
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if not key:
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
                return
            fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), prefix=".ai_secret.", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump({"openai_key": key}, fh)
                try:
                    os.chmod(tmp, 0o600)
                except OSError:
                    pass
                os.replace(tmp, self.path)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------
class AIManager:
    def __init__(self, ud: Optional[Path], http: Optional[HttpPost] = None, clock: Callable[[], float] = time.time):
        self.ud = Path(ud) if ud else None
        self.http = http or default_http
        self.clock = clock
        self.secret = SecretStore(self.ud)
        self.reports: list[dict[str, Any]] = self._load_reports()
        self.report_busy = False
        self.last_report_day = self.reports[-1].get("day", "") if self.reports else ""
        self.last_chat: dict[str, Any] = {}
        self.last_diag: dict[str, Any] = {}
        self._lock = threading.Lock()
        import nk_aiextra  # v1.18.1.6
        self.notes = nk_aiextra.NotesStore(self.ud, clock=clock)
        self.feedback = nk_aiextra.FeedbackStore(self.ud, clock=clock)
        self.suggestions = nk_aiextra.SuggestionBox(clock=clock)
        self.answers: dict[str, dict[str, Any]] = {}  # recent answers by id (for thumbs up / down), memory only

    # --- reports file ---
    def _load_reports(self) -> list[dict[str, Any]]:
        if not self.ud:
            return []
        try:
            data = json.loads((self.ud / REPORTS_FILE).read_text(encoding="utf-8"))
            return [r for r in data.get("reports", []) if isinstance(r, dict)][-MAX_REPORTS:]
        except (OSError, ValueError, AttributeError):
            return []

    def _save_reports(self) -> None:
        if not self.ud:
            return
        try:
            self.ud.mkdir(parents=True, exist_ok=True)
            p = self.ud / REPORTS_FILE
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps({"reports": self.reports[-MAX_REPORTS:]}, indent=1), encoding="utf-8")
            os.replace(tmp, p)
        except OSError:
            LOG.warning("Could not save the daily report file")

    # --- model calls ---
    def _chat_raw(self, s: dict[str, Any], messages: list[dict[str, str]]) -> str:
        tmo = float(s["timeout_sec"])
        if s["provider"] == "ollama":
            if not s["ollama_model"]:
                raise AIError("Choose an Ollama model first (Settings → AI helper → Model; Test connection lists the installed ones).", "no_model")
            body = json.dumps({"model": s["ollama_model"], "messages": messages, "stream": False, "options": {"temperature": 0.2, "num_ctx": 8192}}).encode()
            st, raw = self.http(s["ollama_url"] + "/api/chat", {"Content-Type": "application/json"}, body, tmo, "POST")
            if st != 200:
                raise _err_from_status(st, raw, "ollama")
            try:
                return str(json.loads(raw.decode("utf-8", "replace"))["message"]["content"]).strip()
            except (ValueError, KeyError, TypeError):
                raise AIError("Ollama's answer could not be read.", "bad_answer") from None
        key = self.secret.get()
        if not key:
            raise AIError("Enter your API key first (Settings → AI helper).", "no_key")
        body = json.dumps({"model": s["openai_model"], "messages": messages, "temperature": 0.2}).encode()
        st, raw = self.http(s["openai_base"] + "/chat/completions", {"Content-Type": "application/json", "Authorization": "Bearer " + key}, body, tmo, "POST")
        if st != 200:
            raise _err_from_status(st, raw, "openai")
        try:
            return str(json.loads(raw.decode("utf-8", "replace"))["choices"][0]["message"]["content"]).strip()
        except (ValueError, KeyError, TypeError, IndexError):
            raise AIError("The API's answer could not be read.", "bad_answer") from None


    def list_models(self, settings: dict[str, Any]) -> dict[str, Any]:
        """v1.18.1.7: installed models at the configured provider. Short timeout; never returns the API key."""
        s = normalize_settings(settings)
        t0 = time.monotonic()
        timeout = LIST_MODELS_TIMEOUT
        current = s["ollama_model"] if s["provider"] == "ollama" else s["openai_model"]
        base = {"provider": s["provider"], "current": current, "current_installed": False, "models": [],
                "reachable": False, "ok": False, "ms": 0, "message": "", "hint": "", "kind": ""}
        try:
            if s["provider"] == "ollama":
                st, raw = self.http(s["ollama_url"] + "/api/tags", {}, None, timeout, "GET")
                if st != 200:
                    raise _err_from_status(st, raw, "ollama")
                rows = parse_ollama_models(raw)
                names = [m["name"] for m in rows]
                installed = model_installed(current, names)
                if not rows:
                    msg, hint = ("Ollama is running but has no models installed.",
                                 "Run e.g. `ollama pull llama3.2` (or `ollama pull qwen2.5:7b`) on that computer, then press Refresh.")
                else:
                    msg, hint = (f"Ollama is running ({len(rows)} model(s) installed).", "")
                    if current and not installed:
                        hint = f"The saved model '{current}' is not installed. Choose one from the list, or run `ollama pull {current}`."
                return {**base, "ok": True, "reachable": True, "models": rows, "current_installed": installed,
                        "message": msg, "hint": hint, "ms": int((time.monotonic() - t0) * 1000)}
            key = self.secret.get()
            if not key:
                return {**base, "reachable": None, "message": "Enter your API key first to list models.", "kind": "no_key",
                        "ms": int((time.monotonic() - t0) * 1000)}
            st, raw = self.http(s["openai_base"] + "/models", {"Authorization": "Bearer " + key}, None, timeout, "GET")
            if st != 200:
                raise _err_from_status(st, raw, "openai")
            rows = parse_openai_models(raw)
            names = [m["name"] for m in rows]
            installed = model_installed(current, names) if names else True  # an empty catalogue is not a failure
            return {**base, "ok": True, "reachable": True, "models": rows, "current_installed": installed,
                    "message": f"The API accepted the key ({len(rows)} model(s) listed)." if rows else "The API accepted the key.",
                    "hint": (f"The saved model '{current}' isn't in the list." if current and names and not installed else ""),
                    "ms": int((time.monotonic() - t0) * 1000)}
        except AIError as exc:
            LOG.info("AI helper: listing models failed: %s", exc)
            if exc.kind == "refused" and s["provider"] == "ollama":
                msg = "Ollama not running at that address."
                hint = "Start Ollama and run e.g. `ollama pull llama3.2` (or `ollama pull qwen2.5:7b`) on that computer, then press Refresh."
            elif exc.kind == "timeout":
                msg, hint = str(exc), "Try again, or check the address."
            else:
                msg, hint = str(exc), ("Start Ollama and press Refresh." if s["provider"] == "ollama" else "")
            return {**base, "ok": False, "reachable": False, "message": msg, "hint": hint, "kind": exc.kind,
                    "ms": int((time.monotonic() - t0) * 1000)}

    def test(self, settings: dict[str, Any]) -> dict[str, Any]:
        s = normalize_settings(settings)
        listed = self.list_models(s)
        names = [m["name"] for m in listed.get("models") or []]
        if s["provider"] == "ollama":
            ok_model = (not s["ollama_model"]) or model_installed(s["ollama_model"], names)
            msg = listed.get("message") or ""
            if listed.get("reachable"):
                if not names:
                    # keep the wording the Test connection button already had
                    msg = "Ollama is running (0 model(s) installed). No models yet: run e.g. `ollama pull llama3.2` on that computer."
                elif not s["ollama_model"]:
                    msg += " Pick one of them as the model."
                elif not ok_model:
                    msg += f" Model '{s['ollama_model']}' isn't installed: run `ollama pull {s['ollama_model']}`."
            else:
                msg = listed.get("message") or msg
                if listed.get("kind") == "refused":
                    msg = "Connection refused: is Ollama (or the API) running at that address?"
            return {"ok": bool(names) and ok_model and bool(s["ollama_model"]) and bool(listed.get("reachable")),
                    "reachable": listed.get("reachable"), "message": msg, "models": names[:50],
                    "model_rows": listed.get("models") or [], "ms": listed.get("ms"), "kind": listed.get("kind") or ""}
        if listed.get("kind") == "no_key":
            return {"ok": False, "reachable": None, "message": "Enter your API key first.", "models": []}
        if not listed.get("reachable"):
            return {"ok": False, "reachable": False, "message": listed.get("message") or "The API could not be reached.",
                    "kind": listed.get("kind") or "error", "models": [], "ms": listed.get("ms")}
        have = (not names) or model_installed(s["openai_model"], names)
        return {"ok": bool(listed.get("ok")) and have, "reachable": True, "models": names[:80],
                "model_rows": listed.get("models") or [], "ms": listed.get("ms"),
                "message": "The API accepted the key." + ("" if have else f" Model '{s['openai_model']}' isn't in the list.")}

    def system_prompt(self, s: dict[str, Any]) -> str:
        if not s.get("suggestions"):
            return SYSTEM_PROMPT
        import nk_aiextra
        return SYSTEM_PROMPT + "\n" + SUGGEST_RULE.replace("{settings}", ", ".join(nk_aiextra.SUGGESTABLE_SETTINGS)).replace(
            "{machine}", ", ".join(nk_aiextra.MACHINE_KEYS))

    @staticmethod
    def _devices(snap: dict[str, Any]) -> list[str]:
        return [str(d.get("name")) for d in snap.get("devices") or [] if isinstance(d, dict) and d.get("name")]

    def _tp_ai(self, s: dict[str, Any]) -> dict[str, Any]:
        return {"enabled": bool(s.get("enabled")), "provider": s.get("provider"), "last_ok": (self.last_chat or {}).get("ok") if getattr(self, "last_chat", None) else None}

    def explain_code_answer(self, code_text: str, snap: dict[str, Any], settings: dict[str, Any]) -> tuple[str, str]:
        """v1.18.1.9: the AI (when on) only puts a finished troubleshooting result into plain words. Returns (explanation, note).
        The explanation is dropped when it states a test-point value that isn't in the result / table."""
        import nk_testpoints
        s = normalize_settings(settings)
        if not s["enabled"]:
            return "", ""
        prompt = ("Swarm Hub has worked out the troubleshooting result below from its own table and the machine's live readings. "
                  "Explain it to the owner in plain words, in at most 8 short lines.\n"
                  "Rules: use ONLY the steps, test points and values written below. Do not add, change or estimate any voltage, resistance, "
                  "part number or step. If a step says a value is not copied or has no verified value, say so and point to the guide link. "
                  "Say which steps need a multimeter and that power must be off for resistance and diode readings.\n\n" + code_text[:6000])
        try:
            ans = self._chat_raw(s, [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": scrub_text(prompt, s["mask_ips"])}])[:2500].strip()
        except AIError as exc:
            return "", f"AI not used ({exc}); Swarm Hub's own steps are shown."
        if not ans:
            return "", "The AI gave an empty answer; Swarm Hub's own steps are shown."
        fixed, probs = nk_testpoints.postcheck(ans, snap, extra_allowed_text=code_text)
        if probs:
            return "", "The AI's explanation was not used because it stated a test-point value that is not in Swarm Hub's table."
        return scrub_text(ans, True), ""

    def _remember(self, q: str, a: str, s: dict[str, Any]) -> str:
        aid = os.urandom(6).hex()
        with self._lock:
            self.answers[aid] = {"q": q, "a": a, "ts": self.clock(), "provider": s["provider"],
                                 "model": s["ollama_model"] if s["provider"] == "ollama" else s["openai_model"]}
            while len(self.answers) > 50:
                self.answers.pop(next(iter(self.answers)))
        return aid

    def postprocess(self, ans: str, snap: dict[str, Any], s: dict[str, Any]) -> dict[str, Any]:
        """v1.18.1.6: verdict post-check, made-up UI names, deep links, suggestion cards."""
        import nk_aiextra
        import nk_uimap
        devices = self._devices(snap)
        text, raws = nk_aiextra.extract_suggestions(ans)
        state = nk_aiextra.state_claims(text, snap.get("devices") or [], snap.get("events") or [], self.clock())
        if state:  # v1.18.1.7: the answer says a machine is up / down against the live state: replace it with the live state
            LOG.info("AI helper: answer contradicted the live online/offline state (%d)", len(state))
            names = sorted({c["device"] for c in state})
            fixed = nk_aiextra.status_answer(snap.get("devices") or [], snap.get("events") or [], self.clock(), names)
            said = "; ".join(f"{c['device']} is {c['claim'].upper()}" for c in state[:4])
            text = ("Swarm Hub replaced the AI's answer: it said " + said + ", but Swarm Hub's live status says otherwise.\n"
                    + "\n".join(fixed) + "\nAsk again, or use the live status above; a small local model can mix up past alerts and the current state.")
            return {"text": text, "postcheck": [f"{c['device']}: said {c['claim']}, live state is {c['live']}" for c in state], "ui_problems": [],
                    "links": [], "bad_links": [], "suggestions": [], "rejected_suggestions": [], "state_fix": True}
        import nk_facts
        fw_claims = nk_facts.firmware_claims(text, snap.get("devices") or [])
        if fw_claims:  # v1.18.1.8: wrong firmware / device family for a machine: replace with what the miner reports
            LOG.info("AI helper: answer gave a machine the wrong firmware / device family (%d)", len(fw_claims))
            fixed, _c = nk_facts.correct_firmware_claims(text, snap.get("devices") or [])
            fixed, links, bad_links = nk_uimap.links(fixed, devices)
            _t, ui_probs = nk_uimap.correct_ui_names(text, devices)  # places named in the AI's own (replaced) answer
            ui_extra = [p for p in ui_probs if "never updates firmware" not in p["honest"]]
            if ui_extra:
                fixed = fixed.rstrip() + "\n\nNote from Swarm Hub: " + " ".join(p["honest"] for p in ui_extra[:3])
            return {"text": fixed, "postcheck": [f"{c['device']}: said {c['said']}, reported {c['real']}" for c in fw_claims],
                    "ui_problems": [p["name"] for p in ui_probs], "links": links, "bad_links": bad_links, "suggestions": [],
                    "rejected_suggestions": [], "firmware_fix": True}
        import nk_testpoints
        text, tp_probs = nk_testpoints.postcheck(text, snap)  # v1.18.1.9: no test-point value that isn't in the shipped table
        if tp_probs:
            LOG.info("AI helper: answer stated a test-point value that is not in the table (%d)", len(tp_probs))
        probs = self.check_answer(text, snap)
        if probs:  # v1.18.1.4: never pass on a reply that contradicts Swarm Hub's own checks without saying so
            LOG.info("AI helper: answer failed the post-check (%d)", len(probs))
            text = text.rstrip() + "\n\nNote from Swarm Hub: part of this answer does not match Swarm Hub's own checks and should be ignored:\n" + \
                "\n".join(f"- {x}" for x in probs[:5]) + "\nSwarm Hub's checks: " + self._flag_summary(snap)
        text, links, bad_links = nk_uimap.links(text, devices)
        text, ui_probs = nk_uimap.correct_ui_names(text, devices)
        if bad_links:
            text = text.rstrip() + "\n\n(Swarm Hub removed a link to a place that doesn't exist.)"
        cards: list[dict[str, Any]] = []
        rejected: list[str] = []
        if raws and s.get("suggestions"):
            devmap = {str(d.get("name")): d for d in snap.get("devices") or [] if isinstance(d, dict) and d.get("name")}
            for r in raws:
                sug, why = nk_aiextra.validate_suggestion(r, snap.get("settings_raw") or {}, devmap)
                if sug:
                    cards.append(self.suggestions.add(sug))
                else:
                    rejected.append(why)
        elif raws:
            rejected.append("suggestion cards are off (Settings → AI helper & daily report)")
        return {"text": text, "postcheck": probs + tp_probs, "ui_problems": [p["name"] for p in ui_probs], "links": links,
                "bad_links": bad_links, "suggestions": cards, "rejected_suggestions": rejected}

    def chat(self, question: str, history: list[dict[str, Any]], snap: dict[str, Any], settings: dict[str, Any],
             focus: Optional[list[str]] = None) -> dict[str, Any]:
        s = normalize_settings(settings)
        if not s["enabled"]:
            return {"ok": False, "error": "The AI helper is off (Settings → AI helper).", "kind": "off"}
        q = str(question or "").strip()[:MAX_QUESTION_CHARS]
        if not q:
            return {"ok": False, "error": "Type a question first.", "kind": "error"}
        import nk_aiextra
        saved_note = None
        note = nk_aiextra.detect_note(q, self._devices(snap)) if s["use_notes"] else ""
        if note:
            try:
                saved_note = self.notes.add(note, source="chat")
            except ValueError:
                saved_note = None
        snap = dict(snap)
        if s["use_notes"]:
            snap["notes"] = self.notes.list()
        import nk_testpoints
        import nk_repairkb
        tpa = nk_repairkb.answer_question(q, [d for d in snap.get("devices") or [] if isinstance(d, dict)])  # v1.19.1: built-in repair library (fault codes, other brands' boards / PSUs)
        if not tpa:
            tpa = nk_testpoints.answer_question(q, snap, self._tp_ai(s), str(snap.get("version") or ""))
        if tpa:  # v1.18.1.9: test points / troubleshooting: the steps and values come from the shipped table; the AI only explains
            text = tpa["text"]
            if len(text) > 6500:  # keep room for the AI's plain-words explanation; the full list is in the Troubleshoot drawer
                text = text[:6500].rsplit("\n", 1)[0] + "\n(Shortened here. The Repair library, the Troubleshoot button on the machine card and Details → Board test points have the full list.)"
            expl, note = ("", "")
            if tpa.get("result"):
                expl, note = self.explain_code_answer(tpa["text"], snap, s)
            if expl:
                text = text + "\n\nIn plain words (the AI's explanation; the values above are the only ones):\n" + expl
            elif note:
                text = text + "\n\n(" + note + ")"
            text = scrub_text(text, s["mask_ips"])[:9000]
            aid = self._remember(q, text, dict(s, provider="code"))
            return {"ok": True, "answer": text, "id": aid, "ms": 0, "source": "code+ai" if expl else "code", "postcheck": [], "ui_problems": [], "links": [],
                    "suggestions": [], "rejected_suggestions": [], "note_saved": saved_note, "provider": "Swarm Hub", "model": "repair library" if "families" in tpa else "board test points",
                    "context_chars": 0, "compact": False}
        import nk_facts
        fwq = nk_facts.firmware_question(q, [d for d in snap.get("devices") or [] if isinstance(d, dict)], history)
        if fwq is not None:  # v1.18.1.8: "what firmware is on X" / "is X up to date" - answered by code from what the miner reports
            text = "\n".join(nk_facts.firmware_answer(snap.get("devices") or [], fwq))
            text = scrub_text(text, s["mask_ips"])
            aid = self._remember(q, text, dict(s, provider="code"))
            return {"ok": True, "answer": text, "id": aid, "ms": 0, "source": "code", "postcheck": [], "ui_problems": [], "links": [],
                    "suggestions": [], "rejected_suggestions": [], "note_saved": saved_note, "provider": "Swarm Hub", "model": "firmware facts",
                    "context_chars": 0, "compact": False}
        fq = nk_facts.fact_question(q, [d for d in snap.get("devices") or [] if isinstance(d, dict)])
        if fq:  # v1.18.1.8: simple one-fact lookup about one machine (model, chip, pool, coin, hashrate, temp, power)
            import nk_verdicts
            devs_ = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
            lines = nk_facts.fact_answer(fq[0], fq[1], devs_, nk_verdicts.fleet_verdicts(devs_))
            if lines:
                text = scrub_text("\n".join(lines), s["mask_ips"])
                aid = self._remember(q, text, dict(s, provider="code"))
                return {"ok": True, "answer": text, "id": aid, "ms": 0, "source": "code", "postcheck": [], "ui_problems": [], "links": [],
                        "suggestions": [], "rejected_suggestions": [], "note_saved": saved_note, "provider": "Swarm Hub", "model": "machine facts",
                        "context_chars": 0, "compact": False}
        names = nk_aiextra.state_question(q, [d for d in snap.get("devices") or [] if isinstance(d, dict)])
        if names:  # v1.18.1.7: "is X offline?" / "why did you flag X offline?" - answered from the live state, not by the model
            text = "\n".join(nk_aiextra.status_answer(snap.get("devices") or [], snap.get("events") or [], self.clock(), names))
            text = scrub_text(text, s["mask_ips"])
            if saved_note:
                text += f"\n\n(Saved as a note: \"{saved_note['text']}\" - edit or delete it in Settings → AI helper & daily report.)"
            aid = self._remember(q, text, dict(s, provider="code"))
            return {"ok": True, "answer": text, "id": aid, "ms": 0, "source": "code", "postcheck": [], "ui_problems": [], "links": [],
                    "suggestions": [], "rejected_suggestions": [], "note_saved": saved_note, "provider": "Swarm Hub", "model": "live status",
                    "context_chars": 0, "compact": False}
        compact = s["provider"] == "ollama"
        ctx = build_context(snap, s["mask_ips"], self.clock(), question=q, compact=compact, focus=focus)
        import nk_ai_kb
        kb = nk_ai_kb.notes_for(q)
        msgs = [{"role": "system", "content": self.system_prompt(s) + ("\n\n" + kb if kb else "") + "\n\n" + ctx}]
        for h in (history or [])[-(4 if compact else MAX_HISTORY):]:
            if isinstance(h, dict) and h.get("role") in {"user", "assistant"} and h.get("content"):
                msgs.append({"role": h["role"], "content": scrub_text(str(h["content"])[:(800 if compact else MAX_QUESTION_CHARS)], s["mask_ips"])})
        msgs.append({"role": "user", "content": scrub_text(q, s["mask_ips"])})
        t0 = time.monotonic()
        try:
            ans = self._chat_raw(s, msgs)
        except AIError as exc:
            LOG.info("AI helper: %s", exc)
            self.last_chat = {"ts": self.clock(), "ok": False}
            out = {"ok": False, "error": str(exc), "kind": exc.kind}
            if saved_note:
                out["note_saved"] = saved_note
            return out
        pp = self.postprocess(ans, snap, s)
        text = pp["text"]
        if saved_note:
            text = text.rstrip() + f"\n\n(Saved as a note: \"{saved_note['text']}\" - edit or delete it in Settings → AI helper & daily report.)"
        text = text[:8000]
        aid = self._remember(q, text, s)
        res = {"ok": True, "answer": text, "id": aid, "ms": int((time.monotonic() - t0) * 1000), "postcheck": pp["postcheck"],
               "ui_problems": pp["ui_problems"], "links": pp["links"], "suggestions": pp["suggestions"],
               "rejected_suggestions": pp["rejected_suggestions"], "note_saved": saved_note, "state_fix": bool(pp.get("state_fix")),
               "provider": PROVIDERS[s["provider"]], "model": s["ollama_model"] if s["provider"] == "ollama" else s["openai_model"],
               "context_chars": len(ctx), "compact": compact}
        self.last_chat = {"ts": self.clock(), "ok": True}
        return res

    def quick(self, qid: str, snap: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
        """v1.18.1.6: quick-question buttons. With the AI off, Swarm Hub answers from its own facts."""
        import nk_aiextra
        qq = nk_aiextra.QUICK_BY_ID.get(str(qid or ""))
        if not qq or qq["id"] == "diag":
            return {"ok": False, "error": "unknown quick question", "kind": "error"}
        s = normalize_settings(settings)
        if s["enabled"] and qq["id"] != "check":  # v1.18.1.7: "What should I check today?" is always built by code
            r = self.chat(qq["question"], [], snap, settings, focus=qq.get("focus"))
            r["question"] = qq["label"]
            if r.get("ok") or r.get("kind") not in {"timeout", "refused", "error", "not_found", "auth", "rate_limited", "no_key", "no_model"}:
                return r
            fb = self.facts_answer(qq["id"], snap)
            fb.update(note=f"AI not used ({r.get('error')}); Swarm Hub's own facts are shown.")
            return fb
        return self.facts_answer(qq["id"], snap)

    def facts_answer(self, qid: str, snap: dict[str, Any]) -> dict[str, Any]:
        import nk_aiextra
        now = self.clock()
        snap = dict(snap, notes=self.notes.list())
        devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
        lines: list[str] = []
        if qid == "hr_drop":
            lines += nk_aiextra.tou_lines(devs)
            lines += nk_aiextra.history_lines(snap.get("history") or [], snap.get("alert_tally") or {}, True)
            lines += nk_aiextra.tuner_lines(snap.get("tuning") or [], now)
            evs = [e for e in snap.get("events") or [] if isinstance(e, dict) and e.get("kind") in {"hashrate_drop", "offline", "fallback_pool", "no_shares"}
                   and now - float(e.get("ts") or 0) < 86400]
            if evs:
                lines.append("Related alerts in the last 24 h:")
                lines += [f"- {datetime.fromtimestamp(float(e['ts'])).strftime('%H:%M')} {e.get('title')}" for e in evs[-8:]]
        elif qid == "tou":
            lines += [x for x in (snap.get("settings_lines") or []) if "Time-of-Use" in x or "Alerts:" in x]
            lines += nk_aiextra.tou_lines(devs)
            lines.append("Change it in Settings → Time-of-Use Schedule (a window's Machines field limits it to some machines).")
        elif qid == "luck":
            lines += nk_aiextra.pool_lines(snap.get("userstats") or {}, snap.get("events") or [], snap.get("econ") or {}, now)
        elif qid == "tuner":
            lines += nk_aiextra.tuner_lines(snap.get("tuning") or [], now)
        elif qid == "check":
            lines += nk_aiextra.check_today(snap, now)
        elif qid == "troubleshoot":
            import nk_testpoints
            lines += nk_testpoints.fleet_summary(snap, self._tp_ai(normalize_settings({})), str(snap.get("version") or ""))
        if not lines:
            lines = ["I don't have that data yet."] + nk_aiextra.missing_data_lines(snap, snap.get("settings_raw") or {})[1:]
        qq = nk_aiextra.QUICK_BY_ID.get(qid) or {}
        text = scrub_text("\n".join(lines), True)
        aid = self._remember(qq.get("label", qid), text, dict(normalize_settings({}), provider="code"))
        return {"ok": True, "answer": text, "id": aid, "source": "code", "question": qq.get("label", qid),
                "links": [], "suggestions": [], "postcheck": []}

    def add_feedback(self, aid: str, vote: str, comment: str = "") -> dict[str, Any]:
        with self._lock:
            a = dict(self.answers.get(str(aid or "")) or {})
        if not a:
            raise KeyError("That answer is no longer in memory (feedback works for this session's answers).")
        return self.feedback.add(vote, a.get("q", ""), a.get("a", ""), comment, a.get("provider", ""), a.get("model", ""))

    # --- daily report ---
    def report_due(self, settings: dict[str, Any], now: Optional[float] = None) -> bool:
        s = normalize_settings(settings)
        if not s["report"]["enabled"] or self.report_busy:
            return False
        now = self.clock() if now is None else now
        lt = datetime.fromtimestamp(now)
        day = lt.strftime("%Y-%m-%d")
        hh, mm = (int(x) for x in s["report"]["time"].split(":"))
        return day != self.last_report_day and (lt.hour, lt.minute) >= (hh, mm)

    def make_report(self, snap: dict[str, Any], settings: dict[str, Any], now: Optional[float] = None, manual: bool = False) -> dict[str, Any]:
        s = normalize_settings(settings)
        now = self.clock() if now is None else now
        import nk_aiextra
        snap = dict(snap)
        if s["use_notes"]:
            snap["notes"] = self.notes.list()
        prev = next((r.get("metrics") for r in reversed(self.reports) if isinstance(r.get("metrics"), dict)), None)
        plain = plain_report(snap, now, prev)
        text, source, note = plain, "plain", ""
        if s["enabled"] and s["report"]["use_ai"] and "\nWhat changed:" in plain:
            # v1.18.1.7: Flagged and What to check are always Swarm Hub's own (code). The AI only writes the short
            # "What changed" part, and it is dropped when it contradicts the checks or the live online / offline state.
            try:
                ctx = build_context(snap, s["mask_ips"], now, question="daily report", compact=s["provider"] == "ollama",
                                    focus=["history", "alerts"])
                head, rest = plain.split("\nWhat changed:", 1)
                k = rest.index("\nFlagged by") if "\nFlagged by" in rest else len(rest)
                changed_plain, tail = rest[:k], rest[k:]
                ai_txt = self._chat_raw(s, [
                    {"role": "system", "content": SYSTEM_PROMPT + "\n\n" + ctx},
                    {"role": "user", "content": "Write ONLY the 'What changed' part of today's morning report for the owner: at most 6 short "
                                                "lines of plain text about what changed since yesterday, using ONLY the facts below. Do not "
                                                "list problems, offline machines or things to check (Swarm Hub adds those itself).\n\n"
                                                "Facts already computed:\nWhat changed:" + changed_plain}])[:3000].strip()
                ai_txt = re.split(r"(?im)^\W*(?:flagged|what to check|your notes)\b.*$", ai_txt)[0].strip()
                ai_txt = re.sub(r"(?im)^\W*what changed\W*$", "", ai_txt).strip()
                import nk_aiextra as _x
                devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
                probs = self.check_answer(ai_txt, snap)
                ui_bad = __import__("nk_uimap").find_unknown_ui(ai_txt, self._devices(snap))
                state_bad = _x.state_claims(ai_txt, devs, snap.get("events") or [], now)
                if not ai_txt:
                    note = "The AI wrote nothing; Swarm Hub's own summary is shown."
                elif probs or state_bad:
                    bits = list(probs[:3]) + [f"{c['device']} said {c['claim']}, live state {c['live']}" for c in state_bad[:3]]
                    note = "AI part not used: it contradicted Swarm Hub's checks (" + "; ".join(bits)[:300] + ")."
                    LOG.info("Daily report: %s", note)
                elif ui_bad:
                    note = "AI part not used: it named places that don't exist in Swarm Hub (" + ", ".join(p["name"] for p in ui_bad[:3])[:200] + ")."
                    LOG.info("Daily report: %s", note)
                else:
                    ai_txt = __import__("nk_uimap").links(ai_txt, self._devices(snap))[0]
                    text = head + "\nWhat changed:\n" + "\n".join("  " + ln.strip() if not ln.strip().startswith(("•", "-", "*")) else "  " + ln.strip()
                                                               for ln in ai_txt.splitlines() if ln.strip()) + "\n" + tail.lstrip("\n")
                    source = "ai"
            except AIError as exc:
                note = f"AI not used ({exc}); plain summary instead."
                LOG.info("Daily report: %s", note)
        rep = {"ts": now, "day": datetime.fromtimestamp(now).strftime("%Y-%m-%d"), "text": scrub_text(text, True), "source": source,
               "note": note, "manual": manual, "metrics": nk_aiextra.report_metrics(snap)}
        with self._lock:
            self.reports.append(rep)
            self.reports = self.reports[-MAX_REPORTS:]
            if not manual:
                self.last_report_day = rep["day"]
        self._save_reports()
        return rep

    def run_report_async(self, snap_fn: Callable[[], dict[str, Any]], settings: dict[str, Any], on_done: Optional[Callable[[dict[str, Any]], Any]] = None,
                         manual: bool = False, now: Optional[float] = None) -> bool:
        if self.report_busy:
            return False
        self.report_busy = True
        if not manual:  # don't start twice in the same day while it runs
            self.last_report_day = datetime.fromtimestamp(self.clock() if now is None else now).strftime("%Y-%m-%d")

        def run() -> None:
            try:
                rep = self.make_report(snap_fn(), settings, now, manual=manual)
                if on_done is not None:
                    on_done(rep)
            except Exception:  # noqa: BLE001
                LOG.exception("daily report failed")
            finally:
                self.report_busy = False
        threading.Thread(target=run, name="mh-ai-report", daemon=True).start()
        return True

    # --- v1.18.1.4: code-checked answers and "Run diagnostics" ---
    @staticmethod
    def check_answer(text: str, snap: dict[str, Any]) -> list[str]:
        import nk_verdicts
        try:
            return nk_verdicts.postcheck(text, nk_verdicts.fleet_verdicts(snap.get("devices") or []))
        except Exception:  # noqa: BLE001
            LOG.exception("AI post-check failed")
            return []

    @staticmethod
    def _flag_summary(snap: dict[str, Any]) -> str:
        import nk_verdicts
        vs = nk_verdicts.fleet_verdicts(snap.get("devices") or [])
        flagged = [f"{v['name']} {mt['label']} {nk_verdicts.LABEL.get(mt['verdict'])}" for v in vs for mt in v["issues"]]
        return ("flagged: " + "; ".join(flagged)) if flagged else "every reading is OK."

    def run_diagnostics(self, snap: dict[str, Any], settings: dict[str, Any], hostpc: Optional[dict[str, Any]] = None,
                        now: Optional[float] = None) -> dict[str, Any]:
        """Deterministic report built by code; the AI (when on) only adds an explanation, which is post-checked."""
        import nk_verdicts
        s = normalize_settings(settings)
        now = self.clock() if now is None else now
        rep = nk_verdicts.diagnostics_report(snap.get("devices") or [], now, hostpc)
        out = {"ts": now, "report": scrub_text(rep["text"], True), "issues": rep["issues"],
               "explanation": rep["plain_explanation"], "explanation_source": "code", "note": "", "postcheck": []}
        if s["enabled"]:
            flagged = [f"- {v['name']} ({nk_verdicts.CLASS_NAME.get(v['class'], v['class'])}): {nk_verdicts.metric_line(mt)}"
                       for v in rep["verdicts"] for mt in v["issues"]] + [f"- This PC: {f}" for f in rep.get("pc_flags") or []]
            prompt = ("Swarm Hub ran its checks. Explain the result to the owner in plain words.\n"
                      "Rules: explain ONLY the flagged readings below - likely cause first, then what to check or click. "
                      "Do not mention or judge any other reading. Do not compare machines with each other. Do not do your own "
                      "above/below comparisons; the verdicts are final. If nothing is flagged, say in one or two sentences that "
                      "everything is OK and nothing needs doing. At most 10 lines.\n\n"
                      "Flagged readings:\n" + ("\n".join(flagged) if flagged else "(none)"))
            try:
                ans = self._chat_raw(s, [{"role": "system", "content": SYSTEM_PROMPT},
                                         {"role": "user", "content": scrub_text(prompt, s["mask_ips"])}])[:4000].strip()
                probs = nk_verdicts.postcheck(ans, rep["verdicts"])
                if not ans:
                    out["note"] = "The AI gave an empty answer; Swarm Hub's own explanation is shown."
                elif probs:
                    out["postcheck"] = probs
                    out["note"] = ("The AI's explanation was not used because it contradicted Swarm Hub's checks: "
                                   + "; ".join(probs[:3]))[:600]
                else:
                    out["explanation"], out["explanation_source"] = scrub_text(ans, True), "ai"
            except AIError as exc:
                out["note"] = f"AI not used ({exc}); Swarm Hub's own explanation is shown."
        with self._lock:
            self.last_diag = out
        return out

    def run_diagnostics_async(self, snap: dict[str, Any], settings: dict[str, Any], hostpc: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        """Builds the deterministic part now (returned at once), the AI explanation in the background."""
        import nk_verdicts
        now = self.clock()
        rep = nk_verdicts.diagnostics_report(snap.get("devices") or [], now, hostpc)
        s = normalize_settings(settings)
        first = {"ts": now, "report": scrub_text(rep["text"], True), "issues": rep["issues"], "explanation": rep["plain_explanation"],
                 "explanation_source": "code", "note": "The AI is writing an explanation…" if s["enabled"] else "", "postcheck": [],
                 "busy": bool(s["enabled"])}
        with self._lock:
            self.last_diag = first
        if s["enabled"]:
            def run() -> None:
                try:
                    self.run_diagnostics(snap, settings, hostpc, now)
                except Exception:  # noqa: BLE001
                    LOG.exception("diagnostics explanation failed")
                    with self._lock:
                        self.last_diag = dict(first, busy=False, note="The AI explanation failed; Swarm Hub's own explanation is shown.")
            threading.Thread(target=run, name="mh-ai-diag", daemon=True).start()
        return first

    def public_status(self, settings: dict[str, Any]) -> dict[str, Any]:
        s = normalize_settings(settings)
        last = self.reports[-1] if self.reports else None
        return {"enabled": s["enabled"], "provider": s["provider"], "provider_label": PROVIDERS[s["provider"]],
                "model": s["ollama_model"] if s["provider"] == "ollama" else s["openai_model"], "has_key": self.secret.has(),
                "report_enabled": s["report"]["enabled"], "report_time": s["report"]["time"], "report_busy": self.report_busy,
                "last_report": ({k: v for k, v in last.items() if k != "metrics"} if last else None), "last_diag_ts": (self.last_diag or {}).get("ts"),
                "suggestions": s["suggestions"], "use_notes": s["use_notes"], "notes": self.notes.list(),
                "model_hint": model_hint(s["provider"], s["ollama_model"]),
                "quick": [{"id": q["id"], "label": q["label"]} for q in __import__("nk_aiextra").QUICK],
                "feedback": self.feedback.counts()}
