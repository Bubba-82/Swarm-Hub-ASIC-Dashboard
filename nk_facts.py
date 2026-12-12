"""v1.18.1.8: machine identity facts (what kind of machine, chip, firmware) and code answers for simple
single-fact questions, plus a post-check that catches an AI answer that gives a machine the wrong firmware or
device family.

Rules:
* The firmware NAME and VERSION are only what the miner itself reports (the ``firmware`` / ``version`` /
  ``firmware_note`` fields of its snapshot - the same source the Fleet health panel shows). Nothing is inferred from
  the device type: a Bitaxe can run HexOS, AxeOS / ESP-Miner or another fork.
* Device type / model and firmware are kept apart: "Bitaxe Gamma 601 (BM1370), firmware HexOS v2.13.1-hexos.1".
* Swarm Hub never updates firmware; it only shows the version and, when the release check is on, "update available".
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional

# Firmware names recognised inside the strings the device reports. (pattern, display name, family key)
_FW_NAMES: list[tuple[re.Pattern, str, str]] = [
    (re.compile(r"(?i)hex[\s_-]*os"), "HexOS", "hexos"),
    (re.compile(r"(?i)braiins(?:[\s_-]*os)?\+?|\bbosminer\b|\bboser\b"), "Braiins OS", "braiins"),
    (re.compile(r"(?i)\bvnish\b"), "VNish", "vnish"),
    (re.compile(r"(?i)lux[\s_-]*os|\bluxminer\b"), "LuxOS", "luxos"),
    (re.compile(r"(?i)\bbitmain\b"), "Stock Bitmain", "stock"),
    (re.compile(r"(?i)nerd[\s_-]*q?axe|octaxe"), "NerdQAxe firmware", "nerdqaxe"),
    (re.compile(r"(?i)esp[\s_-]*miner|axe[\s_-]*os"), "AxeOS / ESP-Miner", "axeos"),
]
_FW_DISPLAY = {k: n for _p, n, k in _FW_NAMES}

# Device families recognised inside an AI answer (claims about what a machine is).
_DEV_FAMILIES: list[tuple[re.Pattern, str, str]] = [
    (re.compile(r"(?i)\bbitaxe\b|\bgamma\b"), "Bitaxe", "axe"),
    (re.compile(r"(?i)nerd[\s_-]*(?:oct|q|h)?axe|\boctaxe\b"), "NerdAxe / NerdOCTAxe", "axe"),
    (re.compile(r"(?i)\bantminer\b|\bs19\b|\bs21\b|\bt19\b"), "Antminer", "antminer"),
]
TYPE_LABELS = {"gamma": "Bitaxe Gamma", "nerdoctaxe": "NerdOCTAxe", "nerdaxe": "NerdAxe", "axeos-generic": "AxeOS-compatible miner", "antminer": "Antminer"}
_TYPE_FAMILY = {"gamma": "axe", "nerdoctaxe": "axe", "axeos-generic": "axe", "antminer": "antminer"}
_CHIP_RX = re.compile(r"\bBM\d{4}[A-Z]?\b", re.I)

FW_WHERE = ("Swarm Hub never updates firmware. The version each machine reports (and \"update available\" when the "
            "release check is on) is in the Fleet health panel; the release check is set in Settings → Network Stats & "
            "Firmware Notices.")


def _s(v: Any) -> str:
    return str(v).strip() if v is not None else ""


def fw_name_in(text: str) -> Optional[tuple[str, str]]:
    """(display name, key) of the firmware named in a reported string, else None."""
    t = _s(text)
    for rx, name, key in _FW_NAMES:
        if rx.search(t):
            return name, key
    return None


def firmware_info(d: dict[str, Any]) -> dict[str, Any]:
    """The firmware of one machine from what it reports: {"name", "key", "version", "text", "known"}.
    d may carry fw_latest / fw_update (from the release check, same as the Fleet health panel)."""
    fw, ver, note = _s(d.get("firmware")), _s(d.get("version")), _s(d.get("firmware_note"))
    hit = fw_name_in(fw) or fw_name_in(ver) or fw_name_in(note)
    name, key = hit if hit else ("", "")
    if not name and fw and not re.search(r"\d", fw):
        name = fw  # a name the miner reported that we don't know: keep it as written
    version = ver
    if not version and fw and re.search(r"\d", fw) and fw != name:
        version = fw
    if name and version:
        # the reported version string is kept as it is (e.g. "v2.13.1-hexos.1"); the recognised name goes in front
        text = f"{name} {version if version.lower().startswith('v') else 'v' + version}"
    elif name:
        text = f"{name} (version not reported)"
    elif version:
        text = f"version {version} (the miner doesn't report the firmware name)"
    else:
        text = "unknown (not reported)"
    out = {"name": name, "key": key, "version": version, "text": text, "known": bool(name or version)}
    latest = d.get("fw_latest")
    if d.get("fw_check_note"):
        out["update"] = str(d["fw_check_note"])  # v1.18.1.8: e.g. "update check not available for HexOS"
    elif latest:
        if d.get("fw_update"):
            out["update"] = f"update available: {latest}"
        elif d.get("fw_installed_parsed", True):
            out["update"] = f"up to date (latest release {latest})"
    return out


def device_label(d: dict[str, Any]) -> str:
    """What kind of machine: its reported model, else the type label. Not a firmware name."""
    model = _s(d.get("model"))
    label = TYPE_LABELS.get(_s(d.get("type")).lower(), _s(d.get("type")))
    if model and label and label.lower() not in model.lower() and _s(d.get("type")).lower() == "antminer":
        return model if "antminer" in model.lower() else f"Antminer {model}"
    return model or label or "miner"


def chip_of(d: dict[str, Any]) -> str:
    for k in ("asic_model", "chip", "model", "firmware", "version"):
        m = _CHIP_RX.search(_s(d.get(k)))
        if m:
            return m.group(0).upper()
    return ""


def identity_line(d: dict[str, Any]) -> str:
    """'Gamma A: Bitaxe Gamma 601 (BM1370), firmware HexOS v2.13.1-hexos.1' - type/model, chip and firmware kept apart."""
    dev = device_label(d)
    chip = chip_of(d)
    if chip and chip.lower() not in dev.lower():
        dev += f" ({chip})"
    fw = firmware_info(d)
    s = f"{_s(d.get('name'))}: {dev}, firmware {fw['text']}"
    if fw.get("update"):
        s += f" ({fw['update']})"
    return s


def identity_lines(devs: list[dict[str, Any]]) -> list[str]:
    devs = [d for d in devs if isinstance(d, dict) and d.get("name")]
    if not devs:
        return []
    out = ["Machine type and firmware (as reported by the miner):"]
    out += ["- " + identity_line(d) for d in devs[:20]]
    return out


def firmware_answer(devs: list[dict[str, Any]], names: Optional[list[str]] = None) -> list[str]:
    pick = [d for d in devs if isinstance(d, dict) and d.get("name") and (not names or str(d["name"]) in names)]
    out = []
    for d in pick:
        n = _s(d.get("name"))
        fw = firmware_info(d)
        dev = device_label(d)
        chip = chip_of(d)
        if chip and chip.lower() not in dev.lower():
            dev += f" ({chip})"
        if fw["known"]:
            s = f"{n} ({dev}) reports firmware {fw['text']}"
        else:
            s = f"{n} ({dev}): the miner has not reported its firmware name or version"
        if fw.get("update"):
            s += f"; {fw['update']}"
        out.append(s + ".")
    if out:
        out.append(FW_WHERE)
    return out


# ---------------------------------------------------------------------------
# Questions answered by code
# ---------------------------------------------------------------------------
def _name_rx(name: str) -> re.Pattern:
    runs = re.findall(r"[A-Za-z]+|\d+", str(name))
    body = r"[\s_-]?".join(re.escape(r) for r in runs) if runs else re.escape(str(name))
    return re.compile(r"(?<![\w-])" + body + r"(?![\w-])", 0 if len(str(name)) <= 2 else re.I)


def named_devices(question: str, devs: list[dict[str, Any]]) -> list[str]:
    q = str(question or "")
    hits = [str(d["name"]) for d in devs if isinstance(d, dict) and d.get("name") and _name_rx(str(d["name"])).search(q)]
    # "Rig" inside "Rig 2": keep only the longest names that are not part of another matched name
    return [h for h in hits if not any(o != h and _name_rx(h).search(o) for o in hits)]


_FW_Q = re.compile(r"(?i)\bfirmware\b|\bfw\b|\b(?:software|os)\s+version\b|\bversion\s+(?:is|does|of)\b.*\brunning\b|"
                   r"\bwhat\s+version\b|\bwhich\s+version\b|\bup[\s-]*to[\s-]*date\b|\bhexos\b|\baxeos\b|\bbraiins\s*os\b")
_FW_OTHER = re.compile(r"(?i)\bhow\s+(?:do|can|to)\b|\bupdate\s+(?:it|the|my)\b|\bflash\b|\bminer\s+hearth\s+version\b|\bapp\s+version\b|"
                       r"\bwhat(?:'s| is)\s+(?:new|the latest)\s+(?:in|version of)\s+miner\s+hearth\b|\binstall\b|\bdowngrade\b")
_AGAIN_RX = re.compile(r"(?i)^\W*(?:please\s+)?(?:check|look|try|verify)\s+(?:that\s+|it\s+)?again\b|^\W*(?:are you sure|really|is that (?:right|correct)|"
                       r"that(?:'s| is) (?:wrong|not right|incorrect)|wrong|no,)\b")


def firmware_question(question: str, devs: list[dict[str, Any]], history: Optional[list[dict[str, Any]]] = None) -> Optional[list[str]]:
    """Names (possibly empty = all machines) when the question is a firmware lookup answered by code, else None.
    'Please check that again' after a firmware question counts as the same lookup."""
    q = str(question or "").strip()
    if _AGAIN_RX.search(q) and history:
        prev = [h for h in history if isinstance(h, dict) and h.get("role") == "user" and h.get("content")]
        if prev and not _AGAIN_RX.search(str(prev[-1]["content"])):
            r = firmware_question(str(prev[-1]["content"]), devs, None)
            return r
        return None
    if not _FW_Q.search(q) or _FW_OTHER.search(q):
        return None
    if re.search(r"(?i)\bminer\s+hearth\b", q) and not named_devices(q, devs):
        return None
    return named_devices(q, devs)


# ---------------------------------------------------------------------------
# Post-check of AI answers
# ---------------------------------------------------------------------------
def _segments(text: str) -> list[str]:
    parts: list[str] = []
    for ln in re.split(r"\n+", str(text or "")):
        for sent in re.split(r"(?<=[.!?])\s+|;\s*", ln):
            parts += [p for p in re.split(r"(?i)\s+\b(?:but|while|whereas|although|however|though)\b\s*,?\s*", sent) if p.strip()]
    return parts


_FW_WORD = re.compile(r"(?i)\bfirmware\b|\brunning\b|\bruns\b|\bsoftware\b|\bos\b|\bversion\b|\bflash(?:ed)?\b")
_OTHERS_RX = re.compile(r"(?i)\b(?:only|other|others|antminers only|not on|unlike)\b")


def firmware_claims(text: str, devs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Statements that give a machine a firmware (or a device family) different from what it reports / is."""
    devs = [d for d in devs if isinstance(d, dict) and d.get("name")]
    rxs = [(d, _name_rx(str(d["name"]))) for d in devs]
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for seg in _segments(text):
        if re.search(r"(?i)\bminer\s+hearth\s+(?:replaced|note)\b", seg):
            continue
        hits = sorted(((m.start(), d) for d, rx in rxs for m in [rx.search(seg)] if m), key=lambda x: x[0])
        if not hits:
            continue
        fw_hits = []
        for rx, name, key in _FW_NAMES:
            for m in rx.finditer(seg):
                fw_hits.append((m.start(), name, key))
        fw_hits.sort()
        dev_hits = []
        for rx, name, fam in _DEV_FAMILIES:
            for m in rx.finditer(seg):
                dev_hits.append((m.start(), name, fam))
        # spans of machine names: a family / firmware word inside a machine's own name is not a claim
        name_spans = [(m.start(), m.end()) for _d, rx in rxs for m in rx.finditer(seg)]

        def outside(p: int) -> bool:
            return not any(a <= p < b for a, b in name_spans)
        fw_hits = [f for f in fw_hits if outside(f[0])]
        dev_hits = [f for f in dev_hits if outside(f[0])]
        for pos, d in hits:
            n = _s(d["name"])
            info = firmware_info(d)
            end = pos + len(n)
            # claims about this machine: after its name and before the next machine name
            nxt = min([p for p, _dd in hits if p > pos] + [len(seg)])
            # firmware claim: the first firmware name after the machine name in this sentence, with a firmware word nearby
            after = [f for f in fw_hits if end <= f[0] < nxt]
            before = [f for f in fw_hits if f[0] < pos and not any(p < f[0] for p, _dd in hits if p < pos)]
            if not after and before and re.search(r"(?i)\b(?:on|of|for)\s+(?:the\s+)?$", seg[before[-1][0] + len(before[-1][1]):pos]):
                after = before  # "Braiins OS is on Gamma A"
            if after and info["key"] and _FW_WORD.search(seg):
                _p, cname, ckey = after[0]
                if ckey != info["key"] and not _OTHERS_RX.search(seg) and (n, "fw") not in seen:
                    seen.add((n, "fw"))
                    out.append({"device": n, "kind": "firmware", "said": cname, "real": info["text"], "sentence": seg.strip()[:200]})
            # device family claim
            fam = _TYPE_FAMILY.get(_s(d.get("type")).lower())
            dafter = [f for f in dev_hits if end <= f[0] < nxt]
            if fam and dafter and not _FW_WORD.search(seg[dafter[0][0]:dafter[0][0] + 40]):
                _p, dname, dfam = dafter[0]
                is_stmt = re.search(r"(?i)\bis\s+(?:an?\s+)?", seg[pos:dafter[0][0] + 1])
                if dfam != fam and is_stmt and (n, "dev") not in seen:
                    seen.add((n, "dev"))
                    out.append({"device": n, "kind": "device", "said": dname, "real": device_label(d), "sentence": seg.strip()[:200]})
    return out


def correct_firmware_claims(text: str, devs: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    claims = firmware_claims(text, devs)
    if not claims:
        return text, []
    names = []
    for c in claims:
        if c["device"] not in names:
            names.append(c["device"])
    said = "; ".join((f"{c['device']} runs {c['said']}" if c["kind"] == "firmware" else f"{c['device']} is a {c['said']}") for c in claims[:4])
    fixed = firmware_answer(devs, names)
    return ("Swarm Hub replaced the AI's answer: it said " + said + ", but the miners report otherwise.\n" + "\n".join(fixed)), claims


# ---------------------------------------------------------------------------
# v1.18.1.8: simple single-fact lookups about one machine, answered by code
# ---------------------------------------------------------------------------
_FACT_KINDS: list[tuple[str, re.Pattern]] = [
    ("model", re.compile(r"(?i)\bwhat\s+(?:kind|type|model)\s+(?:of\s+)?(?:machine|miner|device)?\s*(?:is|does)\b|\bwhich\s+(?:model|type)\b|\bwhat\s+model\b")),
    ("chip", re.compile(r"(?i)\b(?:which|what)\s+(?:asic\s+)?chip\b")),
    ("pool", re.compile(r"(?i)\b(?:which|what)\s+pool\b|\bpool\s+(?:is|does)\s+\S+\s+(?:on|using|use|connected)\b")),
    ("coin", re.compile(r"(?i)\b(?:which|what)\s+coin\b|\bmining\s+what\b")),
    ("hashrate", re.compile(r"(?i)\b(?:what|how much)(?:'s| is)?\s+(?:the\s+)?(?:current\s+)?hash\s*rate\b|\bhash\s*rate\s+(?:of|for)\b|\bhow\s+fast\s+is\b")),
    ("temp", re.compile(r"(?i)\b(?:what|how)(?:'s| is)?\s+(?:the\s+)?(?:asic\s+|chip\s+)?temp(?:erature)?\b|\bhow\s+(?:hot|warm)\s+is\b")),
    ("power", re.compile(r"(?i)\b(?:what|how much)(?:'s| is)?\s+(?:the\s+)?power\b|\bhow\s+many\s+watts\b|\bpower\s+(?:draw|usage|consumption)\s+(?:of|for)\b")),
]
_FACT_BLOCK = re.compile(r"(?i)\bwhy\b|\bshould\b|\bhow\s+(?:do|can|to)\b|\bchange\b|\bset\b|\bsetting|\bcompare|\bversus\b|\bvs\b|\bdifference\b|"
                         r"\bdrop(?:ped)?\b|\blow\b|\bhigh\b|\bproblem|\bwrong\b|\bhistory\b|\byesterday\b|\bweek\b|\baverage\b|\bnormal\b|\bexplain\b|"
                         r"\bmean\b|\bif\b|\bwhen\b|\brecommend|\bbest\b|\boptimi[sz]e")


def fact_question(question: str, devs: list[dict[str, Any]]) -> Optional[tuple[str, str]]:
    """(kind, machine) when the question is a simple lookup of ONE fact about ONE named machine, else None.
    Firmware lookups are handled by firmware_question."""
    q = str(question or "").strip()
    if not q or _FACT_BLOCK.search(q) or _FW_Q.search(q):
        return None
    kinds = [k for k, rx in _FACT_KINDS if rx.search(q)]
    if len(kinds) != 1:
        return None
    names = named_devices(q, devs)
    if len(names) != 1:
        return None
    return kinds[0], names[0]


def _host(url: Any) -> str:
    u = _s(url)
    if not u:
        return ""
    if "://" not in u:
        u = "x://" + u
    try:
        import urllib.parse
        return urllib.parse.urlsplit(u).hostname or ""
    except ValueError:
        return ""


def fact_answer(kind: str, name: str, devs: list[dict[str, Any]], verdicts: Optional[list[dict[str, Any]]] = None) -> list[str]:
    d = next((x for x in devs if isinstance(x, dict) and str(x.get("name")) == name), None)
    if d is None:
        return []
    v = next((x for x in verdicts or [] if x.get("name") == name), None)
    mets = {m.get("key"): m for m in (v or {}).get("metrics") or []}
    online = bool(d.get("online"))
    dev = device_label(d)
    chip = chip_of(d)
    if kind == "model":
        s = f"{name} is a {dev}" + (f" ({chip} chip)" if chip and chip.lower() not in dev.lower() else "")
        fw = firmware_info(d)
        s += f". Its firmware: {fw['text']}."
        return [s]
    if kind == "chip":
        return [f"{name} ({dev}) uses the {chip} chip." if chip else f"{name} ({dev}): the miner doesn't report its chip model."]
    if kind == "pool":
        host = _host(d.get("pool_url"))
        if not host:
            return [f"{name}: no pool address is known right now."]
        s = f"{name} is on the pool {host}"
        fb = _host(d.get("fallback_pool_url"))
        if d.get("using_fallback_stratum"):
            s += " (its backup pool is in use)"
        elif fb:
            s += f" (backup pool {fb})"
        return [s + "."]
    if kind == "coin":
        coin = _s(d.get("coin"))
        if not coin or coin.lower() == "unknown":
            return [f"{name}: Swarm Hub hasn't identified the coin it mines yet."]
        return [f"{name} is mining {coin}."]
    if not online:
        return [f"{name} is OFFLINE right now, so there is no current {kind} reading."]
    key = {"hashrate": "hashrate", "temp": "asic_temp", "power": "power"}[kind]
    m = mets.get(key)
    if not m or not m.get("text"):
        return [f"{name}: no {kind} reading right now."]
    label = {"hashrate": "hashrate", "temp": m.get("label") or "temperature", "power": "power"}[kind]
    s = f"{name}: {label} {m['text']}"
    try:
        import nk_verdicts
        lab = nk_verdicts.LABEL.get(m.get("verdict"), "")
    except Exception:  # noqa: BLE001
        lab = ""
    if lab and lab.lower() not in {"info", "unknown", "–", "-"}:
        s += f" ({lab}" + (f"; {m['limits']}" if m.get("limits") else "") + ")"
    return [s + "."]


def identity_suffix(d: dict[str, Any]) -> str:
    line = identity_line(d)
    n = _s(d.get("name"))
    return line[len(n) + 2:] if line.startswith(n + ": ") else line


def merge_identity(lines: list[str], devs: list[dict[str, Any]]) -> list[str]:
    """Compact context: add 'Bitaxe Gamma 601, firmware HexOS v…' to each '- Name: ONLINE …' live-status line, so the
    per-machine type / firmware line costs no extra lines. Adds a heading note once."""
    by = {_s(d.get("name")): d for d in devs if isinstance(d, dict) and d.get("name")}
    out = []
    for ln in lines:
        m = re.match(r"^- (.+?): (ONLINE|OFFLINE)", ln)
        if m and m.group(1) in by:
            ln = ln + "; " + identity_suffix(by[m.group(1)])
        out.append(ln)
    return out
