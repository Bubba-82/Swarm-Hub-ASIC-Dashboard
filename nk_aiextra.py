"""v1.18.1.6: what the AI helper knows beyond the live status, and the safe ways it can help.

* history summary (24 h / 7 d per machine from Swarm Hub's own bounded history) and an alert tally (bounded file)
* the tuner's decisions explained in plain words from its own log
* pool & block knowledge: the pool's stats as it reports them, recent blocks (workers as the pool lists them, never a
  machine guessed for a block), time-based round effort and the odds explained simply
* user notes ("X is unplugged for repair"), stored locally, editable in Settings
* thumbs up / down feedback (local JSONL, secrets scrubbed, exportable)
* suggested changes as Apply / Cancel cards: parsed from the answer, validated against a whitelist; nothing changes until
  the user clicks Apply, and Apply uses the same code path as a manual change (FeatureHub.apply_ai_suggestion)
* quick questions, "data I don't have" hints and the smarter daily report sections
Everything here is plain text for any model (Ollama or an OpenAI-compatible API) and is trimmed for small models.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import statistics
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

NOTES_FILE = "ai_notes.json"
FEEDBACK_FILE = "ai_feedback.jsonl"
TALLY_FILE = "ai_alert_tally.json"
MAX_NOTES = 40
MAX_NOTE_CHARS = 280
FEEDBACK_MAX_BYTES = 1_000_000
TALLY_HOURS = 7 * 24
TALLY_MAX_DEVICES = 64
SUGGESTION_TTL_SEC = 1800
MAX_PENDING = 20


def _num(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


def _ghs(v: Any) -> str:
    x = _num(v)
    if x is None:
        return "–"
    return f"{x / 1000:.2f} TH/s" if x >= 1000 else f"{x:.1f} GH/s"


def _hs(v: Any) -> str:
    x = _num(v)
    if x is None:
        return "–"
    for div, u in ((1e18, "EH/s"), (1e15, "PH/s"), (1e12, "TH/s"), (1e9, "GH/s"), (1e6, "MH/s"), (1e3, "kH/s")):
        if x >= div:
            return f"{x / div:.2f} {u}"
    return f"{x:.0f} H/s"


def _hm(ts: Any) -> str:
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%a %H:%M")
    except (TypeError, ValueError, OSError):
        return "?"


def _ago(ts: Any, now: float) -> str:
    t = _num(ts)
    if t is None:
        return ""
    d = max(0.0, now - t)
    if d < 3600:
        return f"{d / 60:.0f} min ago"
    if d < 172800:
        return f"{d / 3600:.1f} h ago"
    return f"{d / 86400:.1f} days ago"


def _scrub(text: str) -> str:
    import nk_ai
    return nk_ai.scrub_text(str(text or ""), True)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# 1. History summary + alert tally
# ---------------------------------------------------------------------------
def _stats(vals: list[float]) -> Optional[tuple[float, float, float]]:
    v = [x for x in vals if x is not None]
    if not v:
        return None
    return sum(v) / len(v), min(v), max(v)


def history_rows(series: list[list[Any]], now: float, start_ago: float, end_ago: float = 0.0) -> list[list[Any]]:
    return [r for r in series or [] if isinstance(r, list) and len(r) >= 5 and now - start_ago <= float(r[0]) < now - end_ago]


def history_summary(name: str, series: list[list[Any]], now: float) -> dict[str, Any]:
    """series rows: [bucket_ts, hashrate_ghs, asic_c, vr_c, power_w] (5-min buckets, 7 days)."""
    out: dict[str, Any] = {"name": name}
    for label, start, end in (("24h", 86400.0, 0.0), ("prev24h", 172800.0, 86400.0), ("7d", 7 * 86400.0, 0.0)):
        rows = history_rows(series, now, start, end)
        if not rows:
            continue
        out[label] = {"hours": round(len(rows) * 300 / 3600.0, 1),
                      "hr": _stats([_num(r[1]) for r in rows]), "asic": _stats([_num(r[2]) for r in rows]),
                      "vr": _stats([_num(r[3]) for r in rows]), "power": _stats([_num(r[4]) for r in rows])}
    return out


def history_lines(summaries: list[dict[str, Any]], tally: dict[str, dict[str, int]], compact: bool = False) -> list[str]:
    if not summaries:
        return []
    lines = ["History (Swarm Hub's own records; avg / min-max):"]
    for h in summaries:
        parts = []
        for per in (("24h", "7d") if not compact else ("24h",)):
            st = h.get(per)
            if not st:
                continue
            bits = []
            if st["hr"]:
                bits.append(f"hashrate {_ghs(st['hr'][0])} ({_ghs(st['hr'][1])}-{_ghs(st['hr'][2])})")
            if st["asic"]:
                bits.append(f"chip {st['asic'][0]:.0f} °C (max {st['asic'][2]:.0f})")
            if st["power"]:
                bits.append(f"power {st['power'][0]:.0f} W")
            if bits:
                parts.append(f"{per}: " + ", ".join(bits) + (f" [{st['hours']} h of data]" if st["hours"] < (20 if per == "24h" else 120) else ""))
        al = tally.get(h["name"]) or {}
        if al:
            parts.append("alerts 7d: " + ", ".join(f"{k.replace('_', ' ')} ×{n}" for k, n in sorted(al.items(), key=lambda kv: -kv[1])[:4]))
        if parts:
            lines.append(f"- {h['name']}: " + "; ".join(parts))
        else:
            lines.append(f"- {h['name']}: no history recorded yet")
    return lines


class AlertTally:
    """Hourly alert counts per machine and kind for 7 days (bounded: 64 machines x 168 h)."""

    def __init__(self, ud: Optional[Path], clock: Callable[[], float] = time.time):
        self.path = (Path(ud) / TALLY_FILE) if ud else None
        self.clock = clock
        self._lock = threading.Lock()
        self.data: dict[str, dict[str, dict[str, int]]] = {}
        self._dirty_ts = 0.0
        if self.path and self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw.get("devices"), dict):
                    self.data = {str(k): {str(h): {str(kk): int(vv) for kk, vv in (c or {}).items()} for h, c in (v or {}).items()}
                                 for k, v in raw["devices"].items()}
            except (OSError, ValueError, AttributeError, TypeError):
                self.data = {}

    def add(self, device: str, kind: str, ts: Optional[float] = None) -> None:
        if not device or not kind:
            return
        ts = self.clock() if ts is None else ts
        hour = str(int(ts // 3600))
        with self._lock:
            if device not in self.data and len(self.data) >= TALLY_MAX_DEVICES:
                oldest = min(self.data, key=lambda d: max((int(h) for h in self.data[d]), default=0))
                self.data.pop(oldest, None)
            dev = self.data.setdefault(device, {})
            c = dev.setdefault(hour, {})
            c[kind] = c.get(kind, 0) + 1
            self._prune(ts)
            if ts - self._dirty_ts > 300:
                self._dirty_ts = ts
                self._save()

    def _prune(self, now: float) -> None:
        cut = int(now // 3600) - TALLY_HOURS
        for d in list(self.data):
            for h in [h for h in self.data[d] if int(h) <= cut]:
                self.data[d].pop(h, None)
            if not self.data[d]:
                self.data.pop(d, None)

    def _save(self) -> None:
        if not self.path:
            return
        try:
            _write_json(self.path, {"schema_version": 1, "devices": self.data})
        except OSError:
            pass

    def save(self) -> None:
        with self._lock:
            self._save()

    def summary(self, since_sec: float = 7 * 86400.0) -> dict[str, dict[str, int]]:
        now = self.clock()
        cut = int((now - since_sec) // 3600)
        out: dict[str, dict[str, int]] = {}
        with self._lock:
            for d, hours in self.data.items():
                for h, c in hours.items():
                    if int(h) > cut:
                        for k, n in c.items():
                            out.setdefault(d, {})[k] = out.setdefault(d, {}).get(k, 0) + n
        return out

    def rename(self, old: str, new: str) -> None:
        with self._lock:
            if old in self.data:
                self.data[new] = self.data.pop(old)

    def remove(self, name: str) -> None:
        with self._lock:
            self.data.pop(name, None)


# ---------------------------------------------------------------------------
# 2. Tuner decisions in plain words
# ---------------------------------------------------------------------------
_SOURCE = {"autotune": "the autotuner", "schedule": "the time-of-use schedule", "braiins": "Braiins power control",
           "manual": "you (manual apply)", "user": "you", "restart": "a maintenance restart", "ai_suggestion": "you (an applied AI suggestion)",
           "quiet": "quiet mode"}
_ACTION = {"step_up": "raised", "step_down": "lowered", "emergency_down": "made an emergency drop of", "emergency": "made an emergency drop of",
           "rollback_freq": "rolled back", "hold": "held", "hold_up": "held", "manual": "set", "capped": "was capped at", "probe": "probed"}
_WHY = [
    (re.compile(r"(?i)emergenc"), "emergency protection kicked in (a temperature or electrical limit was crossed)"),
    (re.compile(r"(?i)\bvr\b.*(?:>|above|hot|max|rate)"), "the voltage regulator (VR) was hotter than its limit"),
    (re.compile(r"(?i)\basic\b.*(?:>|above|hot|max)|chip.*hot|thermal"), "the chip was hotter than its target"),
    (re.compile(r"(?i)\btou\b|time-of-use|peak"), "a time-of-use window started or ended"),
    (re.compile(r"(?i)quiet"), "a quiet-mode window"),
    (re.compile(r"(?i)error"), "the hardware error rate"),
    (re.compile(r"(?i)cool|headroom|below target"), "it stayed cool long enough to try one step up (at most one step every 60 s)"),
    (re.compile(r"(?i)cap|clamp|max freq|limit"), "a cap (Max Freq / voltage / power limit) set the ceiling"),
    (re.compile(r"(?i)manual"), "you changed it on the dashboard"),
    (re.compile(r"(?i)dps|braiins"), "Braiins OS adjusted its own power target"),
]


def _unit(kind: str) -> str:
    return {"frequency": " MHz", "voltage": " mV", "power_target": " W", "power_cap": " W", "fan": "%"}.get(kind, "")


def explain_entry(t: dict[str, Any]) -> str:
    kind = str(t.get("kind") or "change")
    src = _SOURCE.get(str(t.get("source") or ""), str(t.get("source") or "Swarm Hub"))
    act = str(t.get("action") or "")
    old, new = t.get("old"), t.get("new")
    reason = str(t.get("reason") or "")
    why = next((w for rx, w in _WHY if rx.search(reason)), "")
    u = _unit(kind)
    what = kind.replace("_", " ")
    if kind in {"restart", "fault_reset"}:
        s = f"{src} ran a {what}"
    elif old is not None and new is not None and old != new:
        verb = _ACTION.get(act) or ("raised" if (_num(new) or 0) > (_num(old) or 0) else "lowered")
        s = f"{src} {verb} the {what} {old}{u} → {new}{u}"
    elif new is not None:
        s = f"{src} {_ACTION.get(act, 'set')} the {what} at {new}{u}"
    else:
        s = f"{src}: {what}"
    if why:
        s += f" because {why}"
    if reason:
        s += f" (log: '{reason[:90]}')"
    if t.get("dry_run"):
        s += " [dry run: nothing was sent]"
    return s


def tuner_lines(tuning: list[dict[str, Any]], now: float, device: str = "", limit: int = 12) -> list[str]:
    rows = [t for t in tuning or [] if isinstance(t, dict) and now - float(t.get("ts") or 0) < 86400 and (not device or t.get("device") == device)]
    if not rows:
        return []
    rows.sort(key=lambda t: float(t.get("ts") or 0))
    per: dict[str, list] = {}
    for t in rows:
        per.setdefault(str(t.get("device")), []).append(t)
    lines = ["Tuner decisions in the last 24 h, explained (from the tuning log):"]
    for dev, ts_ in list(per.items())[:10]:
        ups = sum(1 for t in ts_ if t.get("action") == "step_up")
        downs = sum(1 for t in ts_ if t.get("action") in {"step_down", "emergency_down", "emergency"})
        lines.append(f"- {dev}: {len(ts_)} change(s)" + (f", {ups} up / {downs} down" if ups or downs else ""))
        for t in ts_[-max(1, limit // max(1, len(per))):][-3:]:
            lines.append(f"    · {_hm(t.get('ts'))}: {explain_entry(t)}")
    return lines


# ---------------------------------------------------------------------------
# 3. Pool and block knowledge
# ---------------------------------------------------------------------------
_BLOCK_KINDS = {"block_confirmed", "block_possible", "block_unconfirmed", "block_batched"}


def pool_lines(userstats: dict[str, Any], events: list[dict[str, Any]], econ: dict[str, dict[str, Any]], now: float, compact: bool = False) -> list[str]:
    lines: list[str] = []
    accts = [a for a in (userstats or {}).get("accounts") or [] if isinstance(a, dict)]
    if accts:
        lines.append("Your pool, as the pool reports it (workers are listed exactly as the pool names them):")
        for a in accts[:4]:
            st = a.get("stats") or {}
            if not a.get("ok") or not st:
                lines.append(f"- {a.get('pool')}: no stats right now ({str(a.get('error') or 'waiting')[:80]})")
                continue
            bits = []
            hrs = [h for h in st.get("hashrates") or [] if isinstance(h, (list, tuple)) and len(h) >= 2]
            if hrs:
                pick = next((h for h in hrs if str(h[0]) == "1 h"), hrs[0])
                bits.append(f"pool sees {_hs(pick[1])} ({pick[0]} average)")
            if st.get("workers_online") is not None:
                bits.append(f"workers online {st.get('workers_online')}/{st.get('workers_total') or '?'}")
            if st.get("best_session") is not None or st.get("best_ever") is not None:
                import nk_ai
                bits.append(f"best share {nk_ai.fmt_diff(st.get('best_session'))} (ever {nk_ai.fmt_diff(st.get('best_ever'))})")
            if st.get("blocks_found") is not None:
                bits.append(f"blocks found {st.get('blocks_found')}")
            if st.get("last_block_ts"):
                bits.append(f"last block {_ago(st.get('last_block_ts'), now)}")
            if st.get("unpaid") is not None:
                bits.append(f"unpaid {st.get('unpaid')} {st.get('unit') or ''}".strip())
            lines.append(f"- {a.get('pool')}: " + ", ".join(bits))
            wk = [w for w in st.get("workers") or [] if isinstance(w, dict)][: (4 if compact else 10)]
            if wk:
                lines.append("    workers: " + "; ".join(f"{w.get('name')} {'online' if w.get('online') else 'offline'}" for w in wk))
    blocks = [e for e in events or [] if isinstance(e, dict) and e.get("kind") in _BLOCK_KINDS and now - float(e.get("ts") or 0) < 30 * 86400]
    if blocks:
        lines.append("Recent blocks (as reported; Swarm Hub never guesses which machine found a pool's block):")
        for e in blocks[-5:]:
            lines.append(f"- {_hm(e.get('ts'))}: {str(e.get('title') or '')[:120]}")
    # odds and time-based effort, per coin
    per: dict[str, list[dict[str, Any]]] = {}
    for _n, e in (econ or {}).items():
        if isinstance(e, dict) and _num(e.get("expected_days_to_block")):
            per.setdefault(str(e.get("coin") or "BTC"), []).append(e)
    last_block = max([float(e.get("ts") or 0) for e in blocks] + [float((a.get("stats") or {}).get("last_block_ts") or 0) for a in accts] + [0.0])
    for coin, es in list(per.items())[:4]:
        rate = sum(1.0 / float(e["expected_days_to_block"]) for e in es)
        if rate <= 0:
            continue
        exp_days = 1.0 / rate
        import math
        p_day = 1.0 - math.exp(-rate)
        one_in = (1.0 / p_day) if p_day > 0 else None
        s = (f"Odds ({coin}, {len(es)} machine(s) at today's network difficulty): about {p_day * 100:.3g}% per day"
             + (f" (1 in {one_in:,.0f})" if one_in and one_in >= 2 else "") + f"; on average one block every {_dur(exp_days)}. "
             "Each day has the same odds: no 'due' block, luck has no memory.")
        if last_block > 0:
            eff = (now - last_block) / 86400.0 / exp_days * 100.0
            s += f" Time-based round effort since the last block: about {eff:.0f}% (100% = the average wait)."
        lines.append(s)
    return lines


def _dur(days: float) -> str:
    if days < 2:
        return f"{days * 24:.0f} hours"
    if days < 60:
        return f"{days:.0f} days"
    if days < 730:
        return f"{days / 30.4:.0f} months"
    return f"{days / 365:,.0f} years"


# ---------------------------------------------------------------------------
# 4. Data Swarm Hub doesn't have (so the model says so instead of guessing)
# ---------------------------------------------------------------------------
def missing_data_lines(snap: dict[str, Any], settings: dict[str, Any]) -> list[str]:
    s = settings or {}
    out = ["Data Swarm Hub does NOT have (answer 'I don't have that data' and say how to get it):"]
    us = snap.get("userstats") or {}
    if not (s.get("userstats") or {}).get("enabled") or not us.get("accounts"):
        out.append("- pool-side stats (workers, pool hashrate, unpaid balance): turn on Settings → Pool user stats")
    if not (s.get("nodes") or {}).get("enabled"):
        out.append("- your own node's status: add it in Settings → Node Monitoring")
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    nopow = [str(d.get("name")) for d in devs if d.get("online") and d.get("power_w") in (None, 0)]
    if nopow:
        out.append(f"- power draw for {', '.join(nopow[:5])}: the miner doesn't report it")
    hist = {h.get("name") for h in snap.get("history") or [] if h.get("24h")}
    nohist = [str(d.get("name")) for d in devs if d.get("name") not in hist]
    if nohist:
        out.append(f"- history for {', '.join(nohist[:5])}: none recorded yet (Swarm Hub keeps 7 days in 5-min steps, 30 days in 30-min steps)")
    out.append("- anything older than 30 days, your electricity bill, room temperature (unless a miner reports intake), the whole pool's "
               "round, other people's machines, which machine found a block reported by the pool")
    return out


# ---------------------------------------------------------------------------
# 5. User notes
# ---------------------------------------------------------------------------
_NOTE_PATTERNS = [
    re.compile(r"(?i)^\s*(?:please\s+)?(?:remember|note|keep in mind)(?:\s+that)?[:,]?\s+(.{4,})$"),
]
_STATE_WORDS = r"(?:unplugged|offline|off|down|turned off|switched off|powered off|away|sold|broken|dead|moved|in repair|being repaired|for repair|under repair|on loan|disconnected|retired)"


def detect_note(question: str, devices: Iterable[str]) -> str:
    """A fact the user is telling the helper ('remember that X …', 'X is unplugged for repair')."""
    q = str(question or "").strip()
    if not q or q.endswith("?") or len(q) > MAX_NOTE_CHARS:
        return ""
    for rx in _NOTE_PATTERNS:
        m = rx.match(q)
        if m:
            return m.group(1).strip().rstrip(".") + "."
    for d in sorted((str(x) for x in devices if x), key=len, reverse=True):
        if re.match(rf"(?i)^\s*(?:my\s+|the\s+)?{re.escape(d)}\s+(?:is|was|has been|will be)\s+(?:now\s+|currently\s+|temporarily\s+)?{_STATE_WORDS}\b", q):
            return q.rstrip(".") + "."
    return ""


class NotesStore:
    def __init__(self, ud: Optional[Path], clock: Callable[[], float] = time.time):
        self.path = (Path(ud) / NOTES_FILE) if ud else None
        self.clock = clock
        self._lock = threading.Lock()
        self.notes: list[dict[str, Any]] = []
        if self.path and self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                self.notes = [n for n in raw.get("notes", []) if isinstance(n, dict) and n.get("id") and n.get("text")][:MAX_NOTES]
            except (OSError, ValueError, AttributeError):
                self.notes = []

    def _save(self) -> None:
        if self.path:
            try:
                _write_json(self.path, {"schema_version": 1, "notes": self.notes})
            except OSError:
                pass

    @staticmethod
    def clean(text: Any) -> str:
        t = " ".join(str(text or "").split())[:MAX_NOTE_CHARS]
        return _scrub(t).strip()

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(n) for n in self.notes]

    def add(self, text: Any, device: str = "", source: str = "settings") -> dict[str, Any]:
        t = self.clean(text)
        if not t:
            raise ValueError("Write the note first.")
        with self._lock:
            for n in self.notes:
                if n["text"].lower() == t.lower():
                    return dict(n)
            if len(self.notes) >= MAX_NOTES:
                raise ValueError(f"At most {MAX_NOTES} notes: delete an old one first.")
            now = self.clock()
            n = {"id": secrets.token_hex(4), "text": t, "device": str(device or "")[:60], "ts": now, "updated": now, "source": source}
            self.notes.append(n)
            self._save()
            return dict(n)

    def update(self, nid: str, text: Any) -> dict[str, Any]:
        t = self.clean(text)
        if not t:
            raise ValueError("A note can't be empty (use Delete).")
        with self._lock:
            for n in self.notes:
                if n["id"] == nid:
                    n["text"], n["updated"] = t, self.clock()
                    self._save()
                    return dict(n)
        raise KeyError(nid)

    def delete(self, nid: str) -> bool:
        with self._lock:
            before = len(self.notes)
            self.notes = [n for n in self.notes if n["id"] != nid]
            if len(self.notes) != before:
                self._save()
                return True
        return False

    def lines(self) -> list[str]:
        ns = self.list()
        if not ns:
            return []
        return ["Notes the owner asked you to remember (true until they delete them; use them in answers):"] + [
            f"- {n['text']} (noted {datetime.fromtimestamp(float(n['ts'])).strftime('%d %b')})" for n in ns[-15:]]


# ---------------------------------------------------------------------------
# 6. Feedback
# ---------------------------------------------------------------------------
class FeedbackStore:
    def __init__(self, ud: Optional[Path], clock: Callable[[], float] = time.time):
        self.path = (Path(ud) / FEEDBACK_FILE) if ud else None
        self.clock = clock
        self._lock = threading.Lock()
        self._mem: list[dict[str, Any]] = []
        self._counts: Optional[dict[str, int]] = None

    def add(self, vote: str, question: str, answer: str, comment: str = "", provider: str = "", model: str = "") -> dict[str, Any]:
        if vote not in {"up", "down"}:
            raise ValueError("vote must be up or down")
        row = {"ts": self.clock(), "vote": vote, "question": _scrub(str(question or "")[:2000]), "answer": _scrub(str(answer or "")[:6000]),
               "comment": _scrub(str(comment or "")[:500]), "provider": str(provider or "")[:60], "model": str(model or "")[:120]}
        if self._counts is not None:
            self._counts[vote] = self._counts.get(vote, 0) + 1
        with self._lock:
            if not self.path:
                self._mem.append(row)
                self._mem = self._mem[-500:]
                return row
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists() and self.path.stat().st_size > FEEDBACK_MAX_BYTES:
                    os.replace(self.path, self.path.with_name(self.path.name + ".1"))
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(row) + "\n")
            except OSError:
                pass
        return row

    def export(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self.path:
                return list(self._mem)
            rows: list[dict[str, Any]] = []
            for p in (self.path.with_name(self.path.name + ".1"), self.path):
                try:
                    for line in p.read_text(encoding="utf-8").splitlines():
                        try:
                            r = json.loads(line)
                        except ValueError:
                            continue
                        if isinstance(r, dict):
                            rows.append({k: (_scrub(v) if isinstance(v, str) else v) for k, v in r.items()})
                except OSError:
                    continue
            return rows

    def counts(self) -> dict[str, int]:
        if self._counts is None:
            rows = self.export()
            self._counts = {"up": sum(1 for r in rows if r.get("vote") == "up"), "down": sum(1 for r in rows if r.get("vote") == "down")}
        return dict(self._counts)


# ---------------------------------------------------------------------------
# 7. Suggested changes (Apply / Cancel)
# ---------------------------------------------------------------------------
# setting path → (type, min, max). Only these can be suggested; the normalizer clamps again on save.
SUGGESTABLE_SETTINGS: dict[str, tuple[str, float, float]] = {
    "alerts.cooldown_min": ("num", 1, 1440),
    "alerts.offline.enabled": ("bool", 0, 1), "alerts.offline.minutes": ("num", 0.5, 240),
    "alerts.hashrate_drop.enabled": ("bool", 0, 1), "alerts.hashrate_drop.drop_pct": ("num", 5, 95),
    "alerts.hashrate_drop.baseline_min": ("num", 5, 720), "alerts.hashrate_drop.sustain_min": ("num", 1, 240),
    "alerts.hashrate_drop.tou_grace_min": ("num", 0, 240),
    "alerts.no_shares.enabled": ("bool", 0, 1), "alerts.no_shares.minutes": ("num", 1, 1440),
    "alerts.fallback_pool.enabled": ("bool", 0, 1),
    "alerts.pool_rejects.enabled": ("bool", 0, 1), "alerts.pool_rejects.pct": ("num", 0.5, 50),
    "schedule.pause_hashrate_alerts": ("bool", 0, 1),
    "power.rate_per_kwh": ("num", 0, 100),
    "userstats.enabled": ("bool", 0, 1),
    "chip_health.enabled": ("bool", 0, 1),
}
# per-machine overrides (the card's Per-Machine Caps & Targets). Never: overclock opt-in, voltage control, reset.
MACHINE_KEYS: dict[str, tuple[float, float, str]] = {
    "max_freq": (400, 850, "Max Freq (MHz)"), "min_voltage_mv": (1000, 1250, "Min Volt (mV)"), "max_voltage_mv": (1000, 1250, "Max Volt (mV)"),
    "asic_target_c": (35, 85, "ASIC Target (°C)"), "asic_max_c": (45, 90, "ASIC Emerg (°C)"),
    "vr_target_c": (35, 90, "VR Target (°C)"), "vr_max_c": (45, 95, "VR Emerg (°C)"),
    "error_low_pct": (0, 10, "Error Low (%)"), "error_high_pct": (0.1, 20, "Error Max (%)"),
}
FORBIDDEN_KEYS = {"overclock_opt_in", "voltage_control", "reset", "vr_voltage_relief"}

_SUGGEST = re.compile(r"(?im)^[ \t>*-]*SUGGEST\s*:\s*(\{.*\})\s*$")
_FENCE = re.compile(r"```suggest\s*\n(.*?)```", re.S | re.I)


def _get(d: dict[str, Any], path: str) -> Any:
    cur: Any = d
    for k in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def _patch(path: str, value: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    cur = out
    ks = path.split(".")
    for k in ks[:-1]:
        cur[k] = {}
        cur = cur[k]
    cur[ks[-1]] = value
    return out


def validate_suggestion(raw: Any, settings: dict[str, Any], devices: dict[str, dict[str, Any]]) -> tuple[Optional[dict[str, Any]], str]:
    """(suggestion, "") or (None, why it was rejected). Nothing is applied here."""
    import nk_uimap
    if not isinstance(raw, dict):
        return None, "not an object"
    why = " ".join(str(raw.get("why") or raw.get("reason") or "").split())[:240]
    if raw.get("setting"):
        path = str(raw.get("setting")).strip()
        spec = SUGGESTABLE_SETTINGS.get(path)
        if not spec:
            return None, f"'{path}' can't be changed from a suggestion"
        typ, lo, hi = spec
        v = raw.get("value")
        if typ == "bool":
            if isinstance(v, bool):
                val: Any = v
            elif str(v).strip().lower() in {"true", "on", "yes", "1", "false", "off", "no", "0"}:
                val = str(v).strip().lower() in {"true", "on", "yes", "1"}
            else:
                return None, "needs on/off"
        else:
            x = _num(v)
            if x is None:
                return None, "needs a number"
            if not lo <= x <= hi:
                return None, f"{x:g} is outside {lo:g}-{hi:g}"
            val = int(x) if float(x).is_integer() else round(x, 3)
        cur = _get(settings, path)
        if cur == val:
            return None, "already set to that"
        doc = nk_uimap.doc_for(path) or ("", path)
        return {"type": "setting", "path": path, "value": val, "old": cur, "why": why,
                "label": doc[1], "where": nk_uimap.place_text(doc[0]) if doc[0] else "Settings",
                "patch": _patch(path, val)}, ""
    if raw.get("machine"):
        name = str(raw.get("machine")).strip()
        real = next((n for n in devices if n.lower() == name.lower()), None)
        if not real:
            return None, f"no machine called '{name}'"
        d = devices[real]
        if not d.get("tunable", True):
            return None, f"{real} is monitor-only (Swarm Hub doesn't tune it)"
        ch = raw.get("change") if isinstance(raw.get("change"), dict) else {}
        if not ch:
            return None, "nothing to change"
        if FORBIDDEN_KEYS & set(ch):
            return None, "overclock opt-in, voltage control and reset are only changed by hand on the card"
        clean: dict[str, Any] = {}
        for k, v in ch.items():
            if k not in MACHINE_KEYS:
                return None, f"'{k}' can't be changed from a suggestion"
            lo, hi, _lab = MACHINE_KEYS[k]
            x = _num(v)
            if x is None or not lo <= x <= hi:
                return None, f"{k} must be {lo:g}-{hi:g}"
            clean[k] = int(round(x)) if k in {"max_freq", "min_voltage_mv", "max_voltage_mv"} else round(x, 1)
        lim = d.get("limits") or {}
        for tgt, mx in (("asic_target_c", "asic_max_c"), ("vr_target_c", "vr_max_c")):
            t = clean.get(tgt, _num(lim.get(tgt)))
            m = clean.get(mx, _num(lim.get(mx)))
            if t is not None and m is not None and t >= m:
                return None, f"{tgt} must stay below {mx}"
        if str(d.get("type") or "") == "nerdoctaxe" and clean.get("max_freq", 0) > 800 and not d.get("overclock_opt_in"):
            return None, "NerdOCTAxe above 800 MHz needs the overclock opt-in on the card (by hand)"
        return {"type": "machine", "machine": real, "change": clean, "old": {k: lim.get(k) for k in clean}, "why": why,
                "label": ", ".join(f"{MACHINE_KEYS[k][2]} {lim.get(k, '–')} → {v}" for k, v in clean.items()),
                "where": f"the {real} card → Overrides (Per-Machine Caps & Targets)"}, ""
    return None, "needs 'setting' or 'machine'"


def extract_suggestions(text: str) -> tuple[str, list[Any]]:
    raws: list[Any] = []

    def grab(js: str) -> None:
        try:
            v = json.loads(js)
        except ValueError:
            return
        raws.extend(v if isinstance(v, list) else [v])
    for m in _FENCE.finditer(text or ""):
        grab(m.group(1).strip())
    t = _FENCE.sub("", text or "")
    for m in _SUGGEST.finditer(t):
        grab(m.group(1))
    t = _SUGGEST.sub("", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip(), raws[:5]


class SuggestionBox:
    """Pending suggestions (memory only, 30 min). Apply needs the id from a card the user clicked."""

    def __init__(self, clock: Callable[[], float] = time.time):
        self.clock = clock
        self._lock = threading.Lock()
        self.items: dict[str, dict[str, Any]] = {}

    def add(self, sug: dict[str, Any]) -> dict[str, Any]:
        now = self.clock()
        with self._lock:
            for k in [k for k, v in self.items.items() if now - v["ts"] > SUGGESTION_TTL_SEC or v["status"] != "pending"]:
                self.items.pop(k, None)
            while len(self.items) >= MAX_PENDING:
                self.items.pop(next(iter(self.items)))
            sid = secrets.token_hex(6)
            item = dict(sug, id=sid, ts=now, status="pending")
            self.items[sid] = item
            return {k: v for k, v in item.items() if k != "patch"}

    def take(self, sid: str) -> Optional[dict[str, Any]]:
        now = self.clock()
        with self._lock:
            it = self.items.get(str(sid or ""))
            if not it or it["status"] != "pending" or now - it["ts"] > SUGGESTION_TTL_SEC:
                return None
            it["status"] = "applying"
            return dict(it)

    def finish(self, sid: str, status: str) -> None:
        with self._lock:
            if sid in self.items:
                self.items[sid]["status"] = status

    def cancel(self, sid: str) -> Optional[dict[str, Any]]:
        with self._lock:
            it = self.items.get(str(sid or ""))
            if not it or it["status"] != "pending":
                return None
            it["status"] = "cancelled"
            return dict(it)


# ---------------------------------------------------------------------------
# 8. Quick questions
# ---------------------------------------------------------------------------
QUICK = [
    {"id": "diag", "label": "Run diagnostics", "question": ""},
    {"id": "hr_drop", "label": "Why did my hashrate drop?", "focus": ["tou", "history", "tuner", "alerts"],
     "question": "Why did my hashrate drop? Use the history, the alerts, the tuner decisions and any time-of-use limit. Name the machine and when."},
    {"id": "tou", "label": "Explain TOU", "focus": ["settings", "tou"],
     "question": "Explain my time-of-use (TOU) setup in plain words: which windows, which machines, what is capped, what happens to alerts during a window, and where to change it."},
    {"id": "luck", "label": "How's my pool luck?", "focus": ["pool"],
     "question": "How's my pool luck? Explain my pool's stats, recent blocks, the round effort and my odds simply."},
    {"id": "tuner", "label": "What did the tuner do?", "focus": ["tuner"],
     "question": "What did the tuner change in the last 24 hours and why? Plain words, per machine."},
    {"id": "check", "label": "What should I check today?", "focus": ["history", "alerts"],
     "question": "What should I check today? Only flagged readings, offline machines, faults and my notes; say if nothing needs doing."},
    {"id": "troubleshoot", "label": "Troubleshoot a machine", "focus": ["alerts"],
     "question": "Troubleshoot my machines"},
]
QUICK_BY_ID = {q["id"]: q for q in QUICK}


# ---------------------------------------------------------------------------
# 9. Smarter daily report sections (built by code from the verdicts)
# ---------------------------------------------------------------------------
def report_metrics(snap: dict[str, Any]) -> dict[str, Any]:
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    hist = {h.get("name"): h for h in snap.get("history") or [] if isinstance(h, dict)}
    out: dict[str, Any] = {"online": sum(1 for d in devs if d.get("online")), "total": len(devs), "devices": {}}
    for d in devs:
        n = str(d.get("name"))
        h24 = (hist.get(n) or {}).get("24h") or {}
        out["devices"][n] = {"online": bool(d.get("online")), "hr24": (h24.get("hr") or [None])[0], "asic24": (h24.get("asic") or [None])[0]}
    return out


def report_sections(snap: dict[str, Any], prev: Optional[dict[str, Any]], now: float) -> list[str]:
    import nk_verdicts
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    vs = nk_verdicts.fleet_verdicts(devs)
    notes = [n.get("text", "") for n in snap.get("notes") or [] if isinstance(n, dict)]
    hist = {h.get("name"): h for h in snap.get("history") or [] if isinstance(h, dict)}
    changed: list[str] = []
    pdev = (prev or {}).get("devices") or {}
    for d in devs:
        n = str(d.get("name"))
        h = hist.get(n) or {}
        a, b = ((h.get("24h") or {}).get("hr") or [None])[0], ((h.get("prev24h") or {}).get("hr") or [None])[0]
        if a and b and b > 0 and abs(a / b - 1) >= 0.10:
            changed.append(f"{n}: average hashrate {_ghs(a)} vs {_ghs(b)} the day before ({(a / b - 1) * 100:+.0f}%)")
        ta, tb = ((h.get("24h") or {}).get("asic") or [None])[0], ((h.get("prev24h") or {}).get("asic") or [None])[0]
        if ta and tb and abs(ta - tb) >= 4:
            changed.append(f"{n}: chip temperature {ta:.0f} °C on average vs {tb:.0f} °C the day before")
        p = pdev.get(n)
        if p is not None and bool(p.get("online")) != bool(d.get("online")):
            changed.append(f"{n}: {'came back online' if d.get('online') else 'went offline'} since the last report")
        if p is None and prev:
            changed.append(f"{n}: new since the last report")
    for n in pdev:
        if n not in {str(d.get('name')) for d in devs}:
            changed.append(f"{n}: removed since the last report")
    tun = [t for t in snap.get("tuning") or [] if isinstance(t, dict) and now - float(t.get("ts") or 0) < 86400]
    if tun:
        per: dict[str, int] = {}
        for t in tun:
            per[str(t.get("device"))] = per.get(str(t.get("device")), 0) + 1
        changed.append("tuning changes: " + ", ".join(f"{k} ×{v}" for k, v in list(per.items())[:6]))
    flagged = [f"{v['name']}: {nk_verdicts.metric_line(mt)}" for v in vs for mt in v["issues"]]
    check: list[str] = []
    for v in vs:
        for mt in v["issues"]:
            noted = next((t for t in notes if v["name"].lower() in t.lower()), "")
            if mt["key"] == "online" and noted:
                check.append(f"{v['name']}: offline, as your note says ('{noted[:80]}') - nothing to do")
                continue
            fix = nk_verdicts._FIX.get((mt["key"], mt["verdict"])) or "Keep an eye on it."
            check.append(f"{v['name']}: {fix}")
    for n, fl in (snap.get("faults") or {}).items():
        for f in (fl or [])[:1]:
            check.append(f"{n}: fault '{f.get('title')}' - open Details on the card")
    paused = [str(d.get("name")) for d in devs if (d.get("tou") or {}).get("alerts_paused")]
    if paused:
        check.append("hashrate-drop alerts are paused during TOU for " + ", ".join(paused[:5]) + " (Settings → Time-of-Use Schedule)")
    out = ["", "What changed:"] + ([f"  • {x}" for x in changed[:10]] or ["  • nothing notable"])
    out += ["Flagged by Swarm Hub's checks:"] + ([f"  • {x}" for x in flagged[:10]] or ["  • nothing - every reading is within its machine's normal range"])
    out += ["What to check:"] + ([f"  • {x}" for x in check[:10]] or ["  • Nothing needs doing."])
    if notes:
        out += ["Your notes:"] + [f"  • {t[:140]}" for t in annotate_notes([{"text": t} for t in notes[:6]], devs)] if False else \
               ["Your notes:"] + ["  " + x[:200] for x in annotate_notes([{"text": t} for t in notes[:6]], devs)]
    return out


# ---------------------------------------------------------------------------
# 10. TOU facts for the AI
# ---------------------------------------------------------------------------
def tou_lines(devs: list[dict[str, Any]]) -> list[str]:
    out = []
    for d in devs:
        t = d.get("tou") or {}
        if not (t.get("limited") or t.get("alert_phase") == "ramp"):
            continue
        s = f"- {d.get('name')}: {t.get('label') or 'TOU limited'}"
        if t.get("cap_text"):
            s += f" ({t['cap_text']}" + (f" until {t['until']}" if t.get("until") else "") + ")"
        if t.get("alerts_paused"):
            s += "; hashrate-drop alerts paused (Pause hashrate-drop alerts during TOU is on)"
        elif t.get("expected_ghs"):
            s += (f"; lower hashrate is expected: compared with {_ghs(t['expected_ghs'])} expected at the limit "
                  f"({'its own level in earlier windows' if t.get('expected_basis') == 'own' else 'normal hashrate scaled by the cap'})")
        else:
            s += "; lower hashrate is expected"
        out.append(s)
    return (["Time-of-use limits right now (hashrate below normal is expected; judged against the capped level):"] + out) if out else []


# ---------------------------------------------------------------------------
# 11. v1.18.1.7: live online / offline status - built by code, never left to the model
# ---------------------------------------------------------------------------
def is_online(d: dict[str, Any]) -> bool:
    return bool(d.get("online"))


def _name_rx(name: str) -> re.Pattern:
    """A machine name as the helper may write it: 'Rig 2', 'rig-2' and 'Rig2' are the same machine."""
    runs = re.findall(r"[A-Za-z]+|\d+", str(name))
    body = r"[\s_-]?".join(re.escape(r) for r in runs) if runs else re.escape(str(name))
    return re.compile(r"(?<![\w-])" + body + r"(?![\w-])", 0 if len(str(name)) <= 2 else re.I)


def status_lines(devs: list[dict[str, Any]], verdicts: Optional[list[dict[str, Any]]] = None, compact: bool = False) -> list[str]:
    """The one authoritative answer to 'is it up right now?': a line per machine and explicit offline / online lists."""
    devs = [d for d in devs if isinstance(d, dict) and d.get("name")]
    if not devs:
        return []
    vmap = {v["name"]: v for v in verdicts or []}
    on = [d for d in devs if is_online(d)]
    off = [d for d in devs if not is_online(d)]
    out = ["Live status right now (the ONLY truth about whether a machine is up; past alerts and old notes do not change it):"]
    if len(devs) <= 12:
        for d in devs:
            n = str(d.get("name"))
            if is_online(d):
                hr = _num(d.get("hashrate_ghs"))
                s = f"- {n}: ONLINE" + (f", hashing {_ghs(hr)}" if hr and hr > 0 else ", answering but no hashrate reported")
                v = vmap.get(n)
                if v:
                    s += f", checks: {v['status']}" if v.get("status") else ""
                if (d.get("tou") or {}).get("limited") or d.get("tou_limited"):
                    s += ", TOU limited"
            else:
                s = f"- {n}: OFFLINE (not answering)"
            out.append(s)
    else:  # many machines: names only, so it still fits a small model
        if on:
            out.append(f"- ONLINE ({len(on)}): " + ", ".join(str(d.get("name")) for d in on))
        if off:
            out.append(f"- OFFLINE ({len(off)}): " + ", ".join(str(d.get("name")) for d in off))
    out.append("Offline machines right now: " + (", ".join(str(d.get("name")) for d in off) if off else "none"))
    if len(devs) <= 12:
        out.append("Online machines right now: " + (", ".join(str(d.get("name")) for d in on) if on else "none"))
    return out


_OFF_RX = re.compile(r"(?i)\boff[\s-]?line\b|\bunreachable\b|\bdisconnected\b|\b(?:is|are|'s|be|looks?|seems?|appears?)(?:\s+to\s+be)?\s+(?:currently\s+|now\s+|still\s+)?down\b|\bnot\s+(?:answering|responding|reachable|connected|online)\b|\bstopped\s+(?:answering|responding)\b")
_ON_RX = re.compile(r"(?i)\bon[\s-]?line\b|\bup\s+and\s+running\b|\bis\s+running\b|\bare\s+running\b|\bhashing\b|\banswering\b|\bresponding\b|\breachable\b")
_NEG_RX = re.compile(r"(?i)\b(?:no|none|nothing|not|never|neither|nor|without|isn't|aren't|wasn't|weren't|doesn't|don't|didn't|cannot|can't)\b|n't\b|\bno longer\b")
_PAST_RX = re.compile(r"(?i)\b(?:was|were|went|had|been|earlier|previously|before|ago|yesterday|recovered|came|come|back|again|restarted|rebooted|resolved|fixed|since|until|used to|last\s+(?:night|week|time|hour)|flagged earlier)\b|\bat\s+\d{1,2}[:.]\d{2}\b|\bto\s+go\s+offline\b")
_HYPO_RX = re.compile(r"(?i)\b(?:if|whether|when|unless|would|could|might|may|should|in case|check\s+(?:that|if|whether)|make\s+sure|ensure|verify|confirm|will|can|alert(?:s)?\s+(?:you|me)|notify|notifies|means)\b|\?")
_FLAG_VERB = re.compile(r"(?i)\b(?:flag(?:ged)?|mark(?:ed)?|report(?:ed)?|alert(?:ed)?|detect(?:ed)?|saw|see|seen|considered|treated|listed|identified|say|says|said|show(?:s|ed|n)?)\b")


def _segments(text: str) -> list[str]:
    parts: list[str] = []
    for ln in re.split(r"\n+", str(text or "")):
        for sent in re.split(r"(?<=[.!?])\s+|;\s*", ln):
            parts += [p for p in re.split(r"(?i)\s+\b(?:but|while|whereas|although|however|though)\b\s*,?\s*", sent) if p.strip()]
    return parts


def state_claims(text: str, devs: list[dict[str, Any]], events: Optional[list[dict[str, Any]]] = None, now: Optional[float] = None) -> list[dict[str, Any]]:
    """Statements in an AI text that a machine is offline (or online) when the live state says the opposite."""
    now = time.time() if now is None else now
    devs = [d for d in devs if isinstance(d, dict) and d.get("name")]
    rxs = [(d, _name_rx(str(d["name"]))) for d in devs]
    recent_off = {str(e.get("device")) for e in events or [] if isinstance(e, dict) and e.get("kind") == "offline"
                  and now - float(e.get("ts") or 0) < 86400}
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for seg in _segments(text):
        if _PAST_RX.search(seg) or _HYPO_RX.search(seg):
            continue
        hits = sorted(((m.start(), d) for d, rx in rxs for m in [rx.search(seg)] if m), key=lambda x: x[0])
        if not hits:
            continue
        claims: list[tuple[int, str]] = []
        for m in _OFF_RX.finditer(seg):
            before = seg[max(0, m.start() - 28):m.start()]
            if _NEG_RX.search(before) and not m.group(0).lower().startswith("not"):
                continue
            claims.append((m.start(), "offline"))
        for m in _ON_RX.finditer(seg):
            before = seg[max(0, m.start() - 28):m.start()]
            if _NEG_RX.search(before) or re.search(r"(?i)\boff[\s-]?line\b", seg[max(0, m.start() - 4):m.end()]):
                continue
            if m.group(0).lower().startswith(("online", "on-line", "on line")) and re.search(r"(?i)\b(?:its|their|the)\s+[\"“']?on[\s-]?line[\"”']?\s+(?:status|state)", seg):
                continue  # "its online status" is a field name, not a claim
            claims.append((m.start(), "online"))
        if not claims:
            continue
        claims.sort()
        header = re.match(r"\W*(?:the\s+)?(?:(offline|online)\s+(?:machines?|miners?|devices?|ones)?\s*[:\-–])", seg, re.I)
        for pos, d in hits:
            if header:
                kind = header.group(1).lower()
            else:
                after = [c for c in claims if c[0] >= pos]
                if not after:
                    continue
                kind = after[0][1]
            live = is_online(d)
            n = str(d["name"])
            if (kind == "offline" and live) or (kind == "online" and not live):
                if kind == "offline" and _FLAG_VERB.search(seg) and n in recent_off:
                    continue  # it really was flagged offline in the last 24 h
                if (n, kind) in seen:
                    continue
                seen.add((n, kind))
                out.append({"device": n, "claim": kind, "live": "ONLINE" if live else "OFFLINE", "sentence": seg.strip()[:160]})
    return out


def _events_for(dev: str, events: list[dict[str, Any]], now: float) -> list[str]:
    lines = []
    for e in sorted((e for e in events or [] if isinstance(e, dict) and str(e.get("device")) == dev and e.get("kind") in {"offline", "recovered"}
                     and now - float(e.get("ts") or 0) < 86400), key=lambda e: float(e.get("ts") or 0))[-4:]:
        when = datetime.fromtimestamp(float(e["ts"])).strftime("%H:%M")
        lines.append(("went offline" if e.get("kind") == "offline" else "came back online") + f" at {when}")
    return lines


def status_answer(devs: list[dict[str, Any]], events: Optional[list[dict[str, Any]]] = None, now: Optional[float] = None,
                  names: Optional[list[str]] = None) -> list[str]:
    """Plain, code-built statement of the live state of some (or all) machines, with what the alerts said earlier."""
    now = time.time() if now is None else now
    pick = [d for d in devs if isinstance(d, dict) and d.get("name") and (not names or str(d["name"]) in names)]
    out = []
    for d in pick:
        n = str(d["name"])
        hist = _events_for(n, events or [], now)
        if is_online(d):
            hr = _num(d.get("hashrate_ghs"))
            s = f"{n} is ONLINE right now" + (f" and hashing {_ghs(hr)}" if hr and hr > 0 else "")
            s += (". Swarm Hub's alerts in the last 24 h: it " + ", then ".join(hist) + ".") if hist else ". Swarm Hub has not flagged it offline in the alerts it keeps for the last 24 h."
        else:
            s = f"{n} is OFFLINE right now (it does not answer Swarm Hub's polls)"
            s += (". Alerts in the last 24 h: it " + ", then ".join(hist) + ".") if hist else "."
            s += " Check it has power and network and that its IP address has not changed."
        out.append(s)
    return out


_STATE_Q = re.compile(r"(?i)\b(?:off[\s-]?line|on[\s-]?line|down|not answering|unreachable|flag(?:ged)?|alert(?:ed)?|is\s+\S+\s+up|up\s+or\s+down|status)\b")
_OTHER_Q = re.compile(r"(?i)\b(?:hash\s*rate|temp|temperature|hot|power|watt|fan|share|tou|time[\s-]*of[\s-]*use|tuner|tun(?:e|ing)|pool|block|luck|setting|settings|how do i|where|which tab|change|set)\b")


def state_question(question: str, devs: list[dict[str, Any]]) -> list[str]:
    """Machine names when the question is purely 'is X offline / why was X flagged offline' (answered by code), else []."""
    q = str(question or "")
    if not _STATE_Q.search(q) or _OTHER_Q.search(q) or not re.search(r"(?i)\boff[\s-]?line\b|\bon[\s-]?line\b|\bdown\b|\bnot answering\b|\bunreachable\b|\bflag", q):
        return []
    return [str(d["name"]) for d in devs if isinstance(d, dict) and d.get("name") and _name_rx(str(d["name"])).search(q)]


def annotate_notes(notes: list[dict[str, Any]], devs: list[dict[str, Any]]) -> list[str]:
    """Note lines; a note that says a machine is off / unplugged while Swarm Hub sees it online is marked as possibly old."""
    out = []
    state = re.compile(_STATE_WORDS, re.I)
    for n in notes:
        t = str(n.get("text") or "")
        tag = ""
        if state.search(t):
            for d in devs:
                if d.get("name") and is_online(d) and _name_rx(str(d["name"])).search(t):
                    tag = f" [Swarm Hub sees {d['name']} ONLINE right now, so this note may be out of date]"
                    break
        out.append(f"- {t}{tag}")
    return out


def check_today(snap: dict[str, Any], now: float, prev: Optional[dict[str, Any]] = None) -> list[str]:
    """'What should I check today?' - built entirely by code from the verdicts, faults and the owner's notes."""
    import nk_verdicts
    devs = [d for d in snap.get("devices") or [] if isinstance(d, dict)]
    vs = nk_verdicts.fleet_verdicts(devs)
    off = [str(d.get("name")) for d in devs if not is_online(d)]
    flagged = [f"{v['name']}: {nk_verdicts.metric_line(mt)}" for v in vs for mt in v["issues"] if mt["key"] != "online"]
    sec = [x for x in report_sections(snap, prev, now) if x is not None]
    # report_sections: "What changed:" ... "Flagged ..." ... "What to check:" ... "Your notes:"
    todo: list[str] = []
    i = next((k for k, x in enumerate(sec) if x.startswith("What to check:")), None)
    if i is not None:
        for x in sec[i + 1:]:
            if x.startswith("Your notes:"):
                break
            todo.append(x.strip().lstrip("• ").strip())
    todo = [x for x in todo if x and x.lower().rstrip(".") != "nothing needs doing"]
    notes = annotate_notes([n for n in snap.get("notes") or [] if isinstance(n, dict)], devs)
    faults = [f"{n}: {f.get('title')}" for n, fl in (snap.get("faults") or {}).items() for f in (fl or [])[:2]]
    out = ["Offline machines right now: " + (", ".join(off) if off else "none"),
           "Flagged readings: " + ("; ".join(flagged[:10]) if flagged else "none"),
           "Faults: " + ("; ".join(faults[:6]) if faults else "none"),
           "What to check:"]
    out += [f"  • {x}" for x in todo[:10]] or ["  • Nothing needs doing."]
    if notes:
        out += ["Your notes:"] + [f"  {x}" for x in notes[:6]]
    return out
