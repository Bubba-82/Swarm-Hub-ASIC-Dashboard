"""Swarm Hub v1.18.1.1 (test build): pool user stats (opt-in, stdlib only).

For each machine Swarm Hub reads the pool it is mining on (stratum host, port and user "address.worker") and,
when the pool publishes per-address statistics, fetches them on the Swarm Hub computer (never from a browser):
hashrate (5 min / 1 h / 1 day where the pool has them), workers, shares, best share, unpaid balance, last payout
and blocks found. Machines that mine to the same address share one request per interval.

Built in (no setup, no login): HeliosPool (all coins; its four regional servers are added up), solo.ckpool.org
(and eusolo / ausolo), solo.cat, OCEAN, solopool.org (incl. eCash) and Public Pool (public-pool.io and your own
Public Pool, e.g. on Umbrel). Any other pool: "Other pool (paste a stats link)": Swarm Hub recognises the usual
formats (ckpool, Public Pool, solopool / open-ethereum-pool, Miningcore, NOMP) or matches the fields of a plain
JSON page, and remembers the field mapping.

Privacy: the address is only sent to the pool it already mines on. The dashboard and logs show it shortened
("ecash:qr12…ab34"); diagnostics hide it. The "Other pool" list lives in userdata/pool_user_stats.json on this
computer and is not part of backups. Off until Settings > Pool user stats is turned on.

Adapters with ``auth`` other than "none" (Braiins Pool token, ...) are planned; the registry is ready for them.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import secrets
import ssl
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

LOG = logging.getLogger("autotune.minerhearth.userstats")

FILE_NAME = "pool_user_stats.json"
FORMAT = "miner-hearth-pool-user-stats"
USER_AGENT = "SwarmHub/1.18 (+pool user stats)"
MAX_BODY = 2 * 1024 * 1024
MAX_CUSTOM = 50
MAX_WORKERS = 200
DEFAULT_INTERVAL = 300
MIN_INTERVAL = 60
MAX_INTERVAL = 3600
MAX_BACKOFF = 1800
NOT_FOUND_WAIT = 900
RATE_LIMIT_WAIT = 900
UNSUPPORTED_WAIT = 6 * 3600
ACTIVE_WORKER_SEC = 600
TIMEOUT = 10.0

SUFFIX = {"": 1.0, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15, "E": 1e18, "Z": 1e21}
UNIT_MUL = {"h/s": 1.0, "kh/s": 1e3, "mh/s": 1e6, "gh/s": 1e9, "th/s": 1e12, "ph/s": 1e15, "eh/s": 1e18}

HttpFn = Callable[[str, dict, float], "tuple[int, bytes]"]


class StatsError(Exception):
    def __init__(self, message: str, kind: str = "error"):
        super().__init__(message)
        self.kind = kind  # error | network | ssl | timeout | dns | refused | not_found | rate_limited | bad_format | unsupported


def default_settings() -> dict[str, Any]:
    return {"enabled": False, "interval_sec": DEFAULT_INTERVAL, "show_on_cards": True}


def normalize_settings(raw: Any) -> dict[str, Any]:
    r = raw if isinstance(raw, dict) else {}
    d = default_settings()
    d["enabled"] = r.get("enabled") is True or str(r.get("enabled")).lower() in {"1", "true", "yes", "on"}
    try:
        iv = int(float(r.get("interval_sec", DEFAULT_INTERVAL)))
    except (TypeError, ValueError):
        iv = DEFAULT_INTERVAL
    d["interval_sec"] = max(MIN_INTERVAL, min(MAX_INTERVAL, iv))
    d["show_on_cards"] = r.get("show_on_cards", True) not in (False, 0, "0", "false", "no", "off")
    return d


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def default_http(url: str, headers: dict, timeout: float = TIMEOUT) -> tuple[int, bytes]:
    """GET url -> (status, body). Network errors raise StatsError without the URL (it can hold the address).
    v1.18.1.2: HTTPS trusts the system store plus Mozilla's roots (nk_tls), and errors say what failed
    ("SSL certificate error: ...", "timed out after 10 s", "DNS lookup failed", ...)."""
    req = urllib.request.Request(url, headers=dict({"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"}, **(headers or {})))
    ctx = _tls_context() if url.lower().startswith("https://") else None
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:  # noqa: S310 - http(s) only, checked by callers
            return int(resp.status or 200), resp.read(MAX_BODY)
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(65536)
        except Exception:  # noqa: BLE001
            body = b""
        return int(exc.code), body
    except (urllib.error.URLError, OSError, ValueError) as exc:
        try:
            import nk_tls
            kind, msg = nk_tls.describe_error(exc, timeout)
        except Exception:  # noqa: BLE001
            kind, msg = "network", f"pool not reachable ({str(getattr(exc, 'reason', exc))[:120]})"
        raise StatsError(msg, kind) from None


def _tls_context() -> ssl.SSLContext:
    try:
        import nk_tls
        return nk_tls.client_context()
    except Exception:  # noqa: BLE001 - never worse than before
        return ssl.create_default_context()


def parse_hashrate(v: Any, mul: float = 1.0) -> Optional[float]:
    """"1.23T" / "456G" / 1.2e12 / "12.5 TH/s" -> H/s."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) * mul if v == v else None
    s = str(v).strip()
    m = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?(?:e[+-]?\d+)?)\s*([KMGTPEZ]?)(?:H(?:/?s)?)?", s, re.I)
    if not m:
        return None
    suf = m.group(2).upper()
    return float(m.group(1)) * (SUFFIX[suf] if suf else mul)


def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _int(v: Any) -> Optional[int]:
    f = _num(v)
    return int(f) if f is not None else None


def _ts(v: Any) -> Optional[float]:
    """Unix seconds / milliseconds or an ISO date (no zone = UTC) -> unix seconds."""
    f = _num(v)
    if f is not None:
        if f > 1e12:
            f /= 1000.0
        return f if f > 0 else None
    s = str(v or "").strip()
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def split_hostport(url: str, port: Any = None) -> tuple[str, Optional[int]]:
    u = re.sub(r"^[a-z0-9+.-]+://", "", str(url or "").strip(), flags=re.I).split("/")[0]
    if "@" in u:
        u = u.rsplit("@", 1)[1]
    host, p = u, None
    m = re.fullmatch(r"\[([0-9A-Fa-f:]+)\](?::(\d+))?", u) or re.fullmatch(r"([^:]+)(?::(\d+))?", u)
    if m:
        host = m.group(1)
        p = int(m.group(2)) if m.group(2) else None
    if p is None:
        p = _int(port)
    return host.strip().lower().rstrip("."), p


def split_user(user: str) -> tuple[str, str]:
    """'ecash:qr….Worker' -> ('ecash:qr…', 'Worker'). CashAddr and bech32 addresses are case-insensitive but
    pools store them in lower case, so an all-capitals address (some miner UIs) is lowered (v1.18.1.2)."""
    u = str(user or "").strip()
    a, w = (u.split(".", 1) + [""])[:2] if "." in u else (u, "")
    a, w = a.strip(), w.strip()
    if a.isupper() and re.fullmatch(r"(?:[A-Z]+:)?[02-9AC-HJ-NP-Z]{20,}|(?:BC|TB|LTC)1[02-9AC-HJ-NP-Z]{20,}", a):
        a = a.lower()
    return a, w


def short_address(a: str) -> str:
    """Shorten a payout address for screens and logs: "ecash:qr12…ab34"; short user names stay."""
    a = str(a or "")
    pre, _, rest = a.rpartition(":")
    body = rest if pre else a
    if len(body) > 16 and re.fullmatch(r"[A-Za-z0-9]+", body):
        return (pre + ":" if pre else "") + body[:4] + "…" + body[-4:]
    return a[:40]


def alt_forms(addr: str, prefixes: tuple[str, ...] = ()) -> list[str]:
    """The address as sent, then with / without a cashaddr prefix (pools differ in which one they keep)."""
    out = [addr]
    low = addr.lower()
    if ":" in addr:
        out.append(addr.split(":", 1)[1])
    elif re.fullmatch(r"[qp][02-9ac-hj-np-z]{41}", low):
        out += [f"{p}:{low}" for p in prefixes]
    return list(dict.fromkeys(x for x in out if x))


def is_private_host(host: str) -> bool:
    h = host.lower()
    if h in {"localhost", "umbrel", "umbrel.local"} or h.endswith(".local") or h.endswith(".lan") or h.endswith(".home.arpa"):
        return True
    import ipaddress
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return ip.is_private or ip.is_loopback or ip.is_link_local


def _json(status: int, body: bytes) -> Any:
    if status == 404:
        raise StatsError("HTTP 404: the pool has no stats for this address yet", "not_found")
    if status == 429:
        raise StatsError("HTTP 429: the pool asked Swarm Hub to slow down (rate limit)", "rate_limited")
    if status >= 400:
        raise StatsError(f"HTTP {status}: the pool answered with an error")
    vals = json_values(body)
    if not vals:
        if looks_like_html(body):
            raise StatsError("the pool answered with a web page (HTML), not JSON data", "html")
        raise StatsError("the pool's answer is not JSON", "bad_format")
    return vals[0] if len(vals) == 1 else {"lines": vals}


def _lines_json(body: bytes) -> list[Any]:
    """ckpool pool.status style: one JSON object per line (or one JSON value). v1.18.1.5: BOM and concatenated
    JSON objects are handled too."""
    return json_values(body)


def empty_stats() -> dict[str, Any]:
    return {"hashrates": [], "hashrate_cmp": None, "hashrate_cmp_label": "", "workers_online": None, "workers_total": None,
            "shares": None, "shares_label": "Shares", "best_session": None, "best_ever": None, "unpaid": None,
            "est_next_block": None, "paid_total": None, "unit": "", "last_payout": None, "blocks_found": None,
            "last_block_ts": None, "last_share_ts": None, "workers": [], "format": ""}


def _worker(name: str, hr: Optional[float], cmp: Optional[float], last: Optional[float], best: Optional[float] = None,
            online: Optional[bool] = None, now: Optional[float] = None) -> dict[str, Any]:
    if online is None:
        online = bool(last and now and now - last <= ACTIVE_WORKER_SEC) or bool(hr and hr > 0 and not last)
    return {"name": str(name or "(default)")[:60], "hashrate": hr, "hashrate_cmp": cmp if cmp is not None else hr,
            "last_share_ts": last, "best": best, "online": bool(online)}


def worker_key(name: str) -> str:
    n = str(name or "").strip().lower()
    if "." in n and len(n.split(".", 1)[0]) > 20:  # "address.worker" -> "worker"
        n = n.split(".", 1)[1]
    return n


# ---------------------------------------------------------------------------
# v1.18.1.5: tolerant JSON reading (NDJSON, BOM, JSON sent as text/html) and stats-page -> JSON API mapping
# ---------------------------------------------------------------------------

_ADDR_RE = re.compile(r"^(?:(?:ecash|bitcoincash|bchtest|ectest):)?[a-z0-9]{25,120}$", re.I)


def _clean_text(body: bytes) -> str:
    b = bytes(body or b"")
    if b.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return b.decode("utf-16").strip()
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8-sig", "replace").lstrip("\ufeff").strip()


def json_values(body: bytes) -> list[Any]:
    """Every JSON value in the answer: one JSON document, NDJSON (one object per line) or several JSON objects one
    after the other (ckpool / HeliosPool pool.status and /users). Lines that are not JSON are skipped."""
    text = _clean_text(body)
    if not text:
        return []
    dec = json.JSONDecoder()
    try:
        return [json.loads(text)]
    except ValueError:
        pass
    out: list[Any] = []
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        try:
            obj, end = dec.raw_decode(text, i)
        except ValueError:
            nl = text.find("\n", i)
            if nl < 0:
                break
            i = nl + 1
            continue
        out.append(obj)
        i = end
    return out


def looks_like_html(body: bytes) -> bool:
    head = _clean_text(body)[:600].lower()
    return head.startswith("<") and any(t in head for t in ("<!doctype html", "<html", "<head", "<body", "<meta", "<title"))


_JSON_LINK_RE = re.compile(r"""(?:href|src|data-url|data-src)\s*=\s*["']([^"'\s<>]+)["']|["']((?:https?://[^"'\s<>]+|/[A-Za-z0-9_./?=&%:{}$-]*?)\.(?:json|status))["']""", re.I)


def embedded_json_links(body: bytes, base_url: str) -> list[str]:
    """JSON / pool.status links written in an HTML page (same site only), best guesses first."""
    text = _clean_text(body)[:MAX_BODY]
    try:
        base = urllib.parse.urlsplit(base_url)
    except ValueError:
        return []
    found: list[str] = []
    for m in _JSON_LINK_RE.finditer(text):
        link = m.group(1) or m.group(2) or ""
        if not link or link.startswith(("#", "javascript:", "mailto:")):
            continue
        full = urllib.parse.urljoin(base_url, link.replace("\\/", "/"))
        p = urllib.parse.urlsplit(full)
        if p.scheme not in {"http", "https"} or (p.hostname or "").lower() != (base.hostname or "").lower():
            continue
        if not re.search(r"\.(json|status)$|/api/|/users/", p.path or ""):
            continue
        if "/_next/" in (p.path or "") or re.search(r"\.(js|mjs|css|map|png|jpe?g|svg|ico|woff2?|webp)$", p.path or "", re.I):
            continue  # v1.18.1.5: page scripts / styles are not stats data
        if full not in found and full.rstrip("/") != base_url.rstrip("/"):
            found.append(full)
    return found[:4]


HELIOS_COINS_ = ("btc", "bch", "dgb", "dgb-scrypt", "chta", "wjk", "fix", "xec", "zec", "grlc")
HELIOS_REGIONS_ = ("us-west", "us-east", "eu-west", "au-south")


def _helios_coin(sub: str) -> str:
    sub = sub.lower()
    for r in HELIOS_REGIONS_:
        if sub.endswith("-" + r):
            sub = sub[: -len(r) - 1]
    if sub.startswith("api-"):
        sub = sub[4:]
    elif sub.startswith("stats-"):
        sub = sub[6:]
    return sub if sub in HELIOS_COINS_ else ""


def _coin_from_address(addr: str) -> str:
    a = addr.lower()
    if a.startswith("ecash:"):
        return "xec"
    if a.startswith("bitcoincash:"):
        return "bch"
    return ""


def _addr_in_query(q: str) -> str:
    try:
        qs = urllib.parse.parse_qs(q, keep_blank_values=False)
    except ValueError:
        return ""
    for k in ("address", "addr", "user", "wallet", "account"):
        for v in qs.get(k, []):
            v = v.strip()
            if _ADDR_RE.match(v):
                return v
    return ""


def stats_page_alternatives(url: str) -> list[dict[str, str]]:
    """JSON links that show the same stats as a known human stats page. Each item: url, pool, kind
    (kind "helios" = try every HeliosPool region for the coin; "direct" = one link)."""
    try:
        p = urllib.parse.urlsplit(url.strip())
    except ValueError:
        return []
    host = (p.hostname or "").lower()
    path = urllib.parse.unquote(p.path or "")
    segs = [s for s in path.split("/") if s]
    out: list[dict[str, str]] = []
    q = urllib.parse.quote

    def helios(coin: str, addr: str) -> None:
        # v1.18.1.5: the HeliosPool stats site (stats-<coin>.heliospool.com) reads its own JSON from
        # https://stats-<coin>.heliospool.com/api/users/<address>; the regional ckpool APIs can answer 404 for it
        out.append({"url": f"https://stats-{coin}.heliospool.com/api/users/{q(addr, safe=':')}", "pool": "HeliosPool", "kind": "direct"})
        for r in HELIOS_REGIONS_:
            out.append({"url": f"https://api-{coin}-{r}.heliospool.com/users/{q(addr, safe=':')}", "pool": "HeliosPool", "kind": "helios"})

    # HeliosPool stats site: https://stats-<coin>.heliospool.com/users/<address>
    m = re.fullmatch(r"(stats|api)-([a-z0-9-]+)\.heliospool\.com", host)
    if host.endswith(".heliospool.com") and m:
        coin = _helios_coin(host.split(".")[0])
        addr = ""
        if len(segs) >= 2 and segs[0] in {"users", "user"}:
            addr = segs[1]
        elif len(segs) >= 3 and segs[0] == "api" and segs[1] in {"users", "user"}:
            addr = segs[2]
        addr = addr or _addr_in_query(p.query)
        if coin and addr and _ADDR_RE.match(addr):
            helios(coin, addr)
        return out
    # HeliosPool website: dashboard / coin pages with ?address=<address>
    if host in {"heliospool.com", "www.heliospool.com"}:
        addr = _addr_in_query(p.query)
        if not addr:
            for s_ in reversed(segs):
                if _ADDR_RE.match(s_) and len(s_) >= 26:
                    addr = s_
                    break
        if addr:
            try:
                coin = (urllib.parse.parse_qs(p.query).get("coin") or [""])[0].lower()
            except ValueError:
                coin = ""
            coin = coin if coin in HELIOS_COINS_ else _coin_from_address(addr)
            for c in ([coin] if coin else ["btc"]):
                helios(c, addr)
        return out
    # ckpool solo: the web page and the JSON are the same /users/<address>; accept a worker suffix and ?address=
    m = re.fullmatch(r"(solo|eusolo|ausolo)[46]?\.ckpool\.org", host)
    if m or host == "solo.cat":
        addr = ""
        if len(segs) >= 2 and segs[0] in {"users", "user"}:
            addr = segs[1]
        addr = addr or _addr_in_query(p.query)
        if addr:
            base = f"https://{host}"
            cand = f"{base}/users/{q(addr, safe='')}"
            if cand.rstrip("/") != url.rstrip("/"):
                out.append({"url": cand, "pool": host, "kind": "direct"})
        return out
    # Public Pool: https://web.public-pool.io/app/<address> (API on port 40557)
    if host in {"web.public-pool.io", "public-pool.io"}:
        addr = ""
        if len(segs) >= 2 and segs[0] in {"app", "client"}:
            addr = segs[-1] if segs[1] != "client" or len(segs) < 3 else segs[2]
        addr = addr or _addr_in_query(p.query)
        if addr and not (len(segs) >= 2 and segs[0] == "api"):
            out.append({"url": f"https://public-pool.io:40557/api/client/{q(addr, safe='')}", "pool": "Public Pool", "kind": "direct"})
        return out
    return out


def _masked(url: str) -> str:
    return mask_url(url)


# ---------------------------------------------------------------------------
# Formats (parsers)
# ---------------------------------------------------------------------------

def parse_ckpool_user(d: Any, now: float) -> dict[str, Any]:
    if not isinstance(d, dict) or not any(k in d for k in ("hashrate1m", "hashrate5m", "hashrate1hr")):
        raise StatsError("not a ckpool user page", "bad_format")
    st = empty_stats()
    st["format"] = "ckpool"
    for key, label in (("hashrate5m", "5 min"), ("hashrate1hr", "1 h"), ("hashrate1d", "1 day"), ("hashrate7d", "7 days")):
        v = parse_hashrate(d.get(key))
        if v is not None:
            st["hashrates"].append([label, v])
    st["hashrate_cmp"], st["hashrate_cmp_label"] = parse_hashrate(d.get("hashrate1hr")), "1 h"
    st["workers_online"] = _int(d.get("workers"))
    st["shares"] = _num(d.get("shares"))
    st["shares_label"] = "Accepted share difficulty"
    st["best_session"], st["best_ever"] = _num(d.get("bestshare")), _num(d.get("bestever"))
    st["last_share_ts"] = _ts(d.get("lastshare"))
    for w in (d.get("worker") or [])[:MAX_WORKERS]:
        if isinstance(w, dict):
            name = str(w.get("workername") or "")
            wn = name.split(".", 1)[1] if "." in name else "(default)"
            st["workers"].append(_worker(wn, parse_hashrate(w.get("hashrate5m")), parse_hashrate(w.get("hashrate1hr")),
                                         _ts(w.get("lastshare")), _num(w.get("bestever") or w.get("bestshare")), now=now))
    st["workers_total"] = len(st["workers"]) or None
    return st


def parse_helios_stats(d: Any, now: float) -> dict[str, Any]:
    """v1.18.1.5: the HeliosPool stats site's own JSON, https://stats-<coin>.heliospool.com/api/users/<address>:
    {"user": {"address", "workers": [{"name", "hashrate5m", "hashrate1hr", "hashrate1d", "bestShare", "bestEver",
    "lastUpdate"}], "stats": [<newest first: hashrate5m ... shares, bestShare, bestEver>]}, "blocks": [...], ...}.
    Hashrates are plain numbers in H/s."""
    user = d.get("user") if isinstance(d, dict) else None
    if not isinstance(user, dict) or not isinstance(user.get("workers"), list) or not isinstance(user.get("stats"), list):
        raise StatsError("not a HeliosPool stats-site user page", "bad_format")
    st = empty_stats()
    st["format"] = "helios-stats"
    snaps = [x for x in user["stats"] if isinstance(x, dict)]
    latest = max(snaps, key=lambda x: _ts(x.get("timestamp")) or 0.0) if snaps else {}
    for key, label in (("hashrate5m", "5 min"), ("hashrate1hr", "1 h"), ("hashrate1d", "1 day"), ("hashrate7d", "7 days")):
        v = parse_hashrate(latest.get(key))
        if v is not None:
            st["hashrates"].append([label, v])
    st["hashrate_cmp"], st["hashrate_cmp_label"] = parse_hashrate(latest.get("hashrate1hr")), "1 h"
    st["shares"] = _num(latest.get("shares"))
    st["shares_label"] = "Accepted share difficulty"
    st["best_session"], st["best_ever"] = _num(latest.get("bestShare")), _num(latest.get("bestEver"))
    workers = [w for w in user["workers"] if isinstance(w, dict)]
    online = 0
    lasts = []
    for w in workers[:MAX_WORKERS]:
        name = str(w.get("name") or "")
        wn = name.split(".", 1)[1] if "." in name and len(name.split(".", 1)[0]) > 20 else (name or "(default)")
        last = _ts(w.get("lastUpdate"))
        if last:
            lasts.append(last)
        # the stats site counts a worker as active when its last update is within 24 h
        act = bool(last and now - last <= 86400)
        online += 1 if act else 0
        st["workers"].append(_worker(wn, parse_hashrate(w.get("hashrate5m")), parse_hashrate(w.get("hashrate1hr")), last,
                                     _num(w.get("bestEver") or w.get("bestShare")), online=act, now=now))
    st["workers_online"] = online if workers else 0
    st["workers_total"] = len(workers)
    if lasts:
        st["last_share_ts"] = max(lasts)
    blocks = d.get("blocks") if isinstance(d.get("blocks"), list) else None
    if blocks is not None:
        st["blocks_found"] = len(blocks)
    return st


def parse_public_pool(d: Any, now: float) -> dict[str, Any]:
    if not isinstance(d, dict) or not ("workersCount" in d or (isinstance(d.get("workers"), list) and "bestDifficulty" in d)):
        raise StatsError("not a Public Pool client page", "bad_format")
    st = empty_stats()
    st["format"] = "public-pool"
    by: dict[str, dict[str, Any]] = {}
    for w in (d.get("workers") or [])[:MAX_WORKERS * 4]:
        if not isinstance(w, dict):
            continue
        nm = str(w.get("name") or "(default)")
        e = by.setdefault(nm, {"hr": 0.0, "last": None, "best": None})
        e["hr"] += parse_hashrate(w.get("hashRate")) or 0.0
        last = _ts(w.get("lastSeen"))
        if last and (e["last"] is None or last > e["last"]):
            e["last"] = last
        b = _num(w.get("bestDifficulty"))
        if b is not None and (e["best"] is None or b > e["best"]):
            e["best"] = b
    total = sum(e["hr"] for e in by.values()) if by else 0.0
    st["hashrates"] = [["now", total]]
    st["hashrate_cmp"], st["hashrate_cmp_label"] = total, "now"
    st["workers"] = [_worker(n, e["hr"], e["hr"], e["last"], e["best"], online=e["hr"] > 0) for n, e in list(by.items())[:MAX_WORKERS]]
    st["workers_total"] = _int(d.get("workersCount")) if d.get("workersCount") is not None else len(by)
    st["workers_online"] = sum(1 for e in by.values() if e["hr"] > 0)
    st["best_ever"] = _num(d.get("bestDifficulty"))
    lasts = [e["last"] for e in by.values() if e["last"]]
    st["last_share_ts"] = max(lasts) if lasts else None
    return st


def parse_solopool(d: Any, now: float) -> dict[str, Any]:
    """solopool.org /api/miners/<address> (open-ethereum-pool family)."""
    if not isinstance(d, dict) or not isinstance(d.get("workers"), dict) or not any(k in d for k in ("onlineWorkers", "averageHashrate", "roundShares", "currentHashrate", "workersOnline")):
        raise StatsError("not a solopool / open-ethereum-pool miner page", "bad_format")
    st = empty_stats()
    st["format"] = "solopool"
    cur = parse_hashrate(d.get("hashrate") if "averageHashrate" in d else d.get("currentHashrate"))
    avg = parse_hashrate(d.get("averageHashrate") if "averageHashrate" in d else d.get("hashrate"))
    if cur is not None:
        st["hashrates"].append(["now", cur])
    if avg is not None:
        st["hashrates"].append(["average", avg])
    st["hashrate_cmp"], st["hashrate_cmp_label"] = (avg, "average") if avg is not None else (cur, "now")
    st["workers_online"] = _int(d.get("onlineWorkers", d.get("workersOnline")))
    st["workers_total"] = _int(d.get("totalWorkers", d.get("workersTotal")))
    stats = d.get("stats") if isinstance(d.get("stats"), dict) else {}
    st["shares"] = _num(d.get("roundShares"))
    st["shares_label"] = "Round shares"
    st["best_session"] = _num(d.get("bestShare"))
    st["blocks_found"] = _int(d.get("totalBlocks", stats.get("blocksFound")))
    st["last_block_ts"] = _ts(d.get("lastBlockTime"))
    st["last_share_ts"] = _ts(d.get("lastShare", stats.get("lastShare")))
    for nm, w in list(d["workers"].items())[:MAX_WORKERS]:
        if isinstance(w, dict):
            hr = parse_hashrate(w.get("hr"))
            st["workers"].append(_worker(nm, hr, parse_hashrate(w.get("avgHr", w.get("hr2"))), _ts(w.get("lastShare", w.get("lastBeat"))),
                                         online=not w.get("offline") and not w.get("dead")))
    return st


def parse_miningcore(d: Any, now: float) -> dict[str, Any]:
    """Miningcore /api/pools/<pool>/miners/<address>."""
    if not isinstance(d, dict) or not ("pendingBalance" in d or "performance" in d):
        raise StatsError("not a Miningcore miner page", "bad_format")
    st = empty_stats()
    st["format"] = "miningcore"
    perf = d.get("performance") if isinstance(d.get("performance"), dict) else {}
    ws = perf.get("workers") if isinstance(perf.get("workers"), dict) else {}
    tot = 0.0
    for nm, w in list(ws.items())[:MAX_WORKERS]:
        if isinstance(w, dict):
            hr = parse_hashrate(w.get("hashrate")) or 0.0
            tot += hr
            st["workers"].append(_worker(nm or "(default)", hr, hr, None, online=hr > 0))
    st["hashrates"] = [["now", tot]] if ws else []
    st["hashrate_cmp"], st["hashrate_cmp_label"] = (tot if ws else None), "now"
    st["workers_online"] = sum(1 for w in st["workers"] if w["online"]) if ws else None
    st["unpaid"] = _num(d.get("pendingBalance"))
    st["paid_total"] = _num(d.get("totalPaid"))
    st["shares"] = _num(d.get("pendingShares"))
    st["shares_label"] = "Pending shares"
    lp = _ts(d.get("lastPayment"))
    if lp:
        st["last_payout"] = {"amount": None, "ts": lp}
    return st


def parse_nomp(d: Any, now: float) -> dict[str, Any]:
    """NOMP /api/worker_stats?<address>."""
    if not isinstance(d, dict) or not ("totalHash" in d or ("miner" in d and "balance" in d)):
        raise StatsError("not a NOMP worker_stats page", "bad_format")
    st = empty_stats()
    st["format"] = "nomp"
    tot = parse_hashrate(d.get("totalHash"))
    if tot is not None:
        st["hashrates"] = [["now", tot]]
    st["hashrate_cmp"], st["hashrate_cmp_label"] = tot, "now"
    st["shares"] = _num(d.get("totalShares"))
    st["unpaid"] = _num(d.get("balance"))
    st["paid_total"] = _num(d.get("paid"))
    ws = d.get("workers") if isinstance(d.get("workers"), dict) else {}
    for nm, w in list(ws.items())[:MAX_WORKERS]:
        if isinstance(w, dict):
            hr = parse_hashrate(w.get("hashrate"))
            st["workers"].append(_worker(nm.split(".", 1)[1] if "." in nm else nm, hr, hr, None, online=bool(hr)))
    st["workers_online"] = sum(1 for w in st["workers"] if w["online"]) if ws else None
    return st


# --- plain JSON: field mapping ------------------------------------------------

MAP_FIELDS = ("hashrate_5m", "hashrate_1h", "hashrate_1d", "hashrate", "hashrate_unit", "workers", "workers_total", "shares",
              "best_share", "best_ever", "unpaid", "paid", "last_payout_amount", "last_payout_ts", "blocks", "last_share_ts")


def flatten(d: Any, prefix: str = "", out: Optional[dict[str, Any]] = None, depth: int = 0) -> dict[str, Any]:
    out = {} if out is None else out
    if len(out) > 600 or depth > 5:
        return out
    if isinstance(d, dict):
        for k, v in list(d.items())[:200]:
            flatten(v, f"{prefix}.{k}" if prefix else str(k), out, depth + 1)
    elif isinstance(d, list):
        for i, v in enumerate(d[:5]):
            flatten(v, f"{prefix}[{i}]", out, depth + 1)
    else:
        out[prefix] = d
    return out


def get_path(d: Any, path: str) -> Any:
    cur = d
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", str(path or "")):
        if part.startswith("["):
            i = int(part[1:-1])
            cur = cur[i] if isinstance(cur, list) and i < len(cur) else None
        else:
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur is None:
            return None
    return cur


def _kn(path: str) -> str:
    last = re.split(r"[.\[]", path)[-1]
    return re.sub(r"[^a-z0-9]", "", last.lower())


def auto_mapping(d: Any) -> dict[str, str]:
    """Guess which JSON fields hold the stats (top-level-ish values; worker lists are skipped)."""
    flat = flatten(d)
    m: dict[str, str] = {}

    def put(field: str, path: str) -> None:
        m.setdefault(field, path)

    for path, v in flat.items():
        low = path.lower()
        if re.search(r"(^|[.\[])workers?[.\[]", low) or "[1]" in low or "chart" in low or "history" in low:
            continue
        k = _kn(path)
        is_num = _num(v) is not None or parse_hashrate(v) is not None
        if not is_num:
            continue
        if "hashrate" in k or k in {"hr", "totalhash", "currenthashrate", "hashratenow"}:
            if re.search(r"(5m|5min|300s?)$", k) or "300" in k:
                put("hashrate_5m", path)
            elif re.search(r"(1h|1hr|60m|3600s?|hour)$", k) or "3600" in k:
                put("hashrate_1h", path)
            elif re.search(r"(1d|24h|86400s?|day)$", k) or "86400" in k:
                put("hashrate_1d", path)
            elif not re.search(r"\d", k):
                put("hashrate", path)
        elif k in {"workers", "workersonline", "activeworkers", "onlineworkers", "workercount", "workerscount", "activeworkercount"}:
            put("workers", path)
        elif k in {"totalworkers", "workerstotal"}:
            put("workers_total", path)
        elif "best" in k:
            put("best_ever" if ("ever" in k or "alltime" in k) else "best_share", path)
        elif k in {"shares", "validshares", "acceptedshares", "totalshares", "roundshares", "sharesaccepted"}:
            put("shares", path)
        elif k in {"unpaid", "balance", "pendingbalance", "pending", "immature", "unpaidbalance"}:
            put("unpaid", path)
        elif k in {"paid", "totalpaid", "paidtotal"}:
            put("paid", path)
        elif k in {"blocks", "blocksfound", "totalblocks", "blockcount", "blocksmined"}:
            put("blocks", path)
        elif k in {"lastshare", "lastsharetime", "lastbeat", "lastsharets", "lastestsharets", "lastsubmit"}:
            put("last_share_ts", path)
    return m


def parse_mapping_text(text: str) -> dict[str, str]:
    """"hashrate_5m = data.hashrate5m" lines -> {field: path}; unknown fields are dropped."""
    out: dict[str, str] = {}
    for ln in str(text or "").splitlines():
        if "=" not in ln:
            continue
        k, v = (x.strip() for x in ln.split("=", 1))
        if k in MAP_FIELDS and v:
            out[k] = v[:200]
    return out


def mapping_text(m: dict[str, str]) -> str:
    return "\n".join(f"{k} = {m[k]}" for k in MAP_FIELDS if m.get(k))


def parse_mapped(d: Any, mapping: dict[str, str], now: float) -> dict[str, Any]:
    if not mapping:
        raise StatsError("no stats fields found in this page; enter the field mapping by hand", "bad_format")
    st = empty_stats()
    st["format"] = "json"
    unit = str(mapping.get("hashrate_unit") or "").strip().lower()
    mul = UNIT_MUL.get(unit, 1.0) if unit else 1.0

    def val(f: str) -> Any:
        return get_path(d, mapping[f]) if mapping.get(f) else None

    for f, label in (("hashrate_5m", "5 min"), ("hashrate_1h", "1 h"), ("hashrate_1d", "1 day"), ("hashrate", "now")):
        v = parse_hashrate(val(f), mul)
        if v is not None:
            st["hashrates"].append([label, v])
    for label in ("1 h", "now", "5 min", "1 day"):
        hit = [v for lb, v in st["hashrates"] if lb == label]
        if hit:
            st["hashrate_cmp"], st["hashrate_cmp_label"] = hit[0], label
            break
    st["workers_online"], st["workers_total"] = _int(val("workers")), _int(val("workers_total"))
    st["shares"], st["best_session"], st["best_ever"] = _num(val("shares")), _num(val("best_share")), _num(val("best_ever"))
    st["unpaid"], st["paid_total"] = _num(val("unpaid")), _num(val("paid"))
    st["blocks_found"], st["last_share_ts"] = _int(val("blocks")), _ts(val("last_share_ts"))
    if val("last_payout_ts") is not None or val("last_payout_amount") is not None:
        st["last_payout"] = {"amount": _num(val("last_payout_amount")), "ts": _ts(val("last_payout_ts"))}
    if not st["hashrates"] and all(st[k] is None for k in ("workers_online", "shares", "best_session", "best_ever", "unpaid", "blocks_found")):
        raise StatsError("none of the mapped fields were found in the page", "bad_format")
    return st


FORMATS = {"ckpool": ("ckpool (users page)", parse_ckpool_user), "helios-stats": ("HeliosPool stats site", parse_helios_stats),
           "public-pool": ("Public Pool", parse_public_pool),
           "solopool": ("solopool / open-ethereum-pool", parse_solopool), "miningcore": ("Miningcore", parse_miningcore),
           "nomp": ("NOMP", parse_nomp)}
FORMAT_LABELS = dict({"auto": "Automatic"}, **{k: v[0] for k, v in FORMATS.items()}, json="Plain JSON (field mapping)")


def sniff(d: Any, now: float, mapping: Optional[dict[str, str]] = None, fmt: str = "auto") -> tuple[dict[str, Any], dict[str, str]]:
    """Parse with the chosen format, or try every known format, then plain JSON with the saved / guessed mapping."""
    if fmt in FORMATS:
        return FORMATS[fmt][1](d, now), {}
    if fmt == "auto":
        for _k, (_label, fn) in FORMATS.items():
            try:
                return fn(d, now), {}
            except StatsError:
                continue
    m = dict(mapping or {}) or auto_mapping(d)
    return parse_mapped(d, m, now), m


def merge_stats(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """Add up the same address on several servers (HeliosPool regions)."""
    if len(parts) == 1:
        return parts[0]
    st = empty_stats()
    st["format"] = parts[0].get("format", "")
    st["shares_label"] = parts[0].get("shares_label", "Shares")
    labels: list[str] = []
    for p in parts:
        for lb, _v in p["hashrates"]:
            if lb not in labels:
                labels.append(lb)
    st["hashrates"] = [[lb, sum(v for p in parts for l2, v in p["hashrates"] if l2 == lb and v is not None)] for lb in labels]
    cmp = [p["hashrate_cmp"] for p in parts if p.get("hashrate_cmp") is not None]
    st["hashrate_cmp"], st["hashrate_cmp_label"] = (sum(cmp) if cmp else None), parts[0].get("hashrate_cmp_label", "")
    for k in ("workers_online", "workers_total", "shares", "unpaid", "blocks_found"):
        vals = [p[k] for p in parts if p.get(k) is not None]
        st[k] = sum(vals) if vals else None
    for k in ("best_session", "best_ever", "last_share_ts", "last_block_ts"):
        vals = [p[k] for p in parts if p.get(k) is not None]
        st[k] = max(vals) if vals else None
    by: dict[str, dict[str, Any]] = {}
    for p in parts:
        for w in p["workers"]:
            e = by.get(w["name"])
            if e is None:
                by[w["name"]] = dict(w)
                continue
            for k in ("hashrate", "hashrate_cmp"):
                if w.get(k) is not None:
                    e[k] = (e.get(k) or 0.0) + w[k]
            for k in ("last_share_ts", "best"):
                if w.get(k) is not None and (e.get(k) is None or w[k] > e[k]):
                    e[k] = w[k]
            e["online"] = e["online"] or w["online"]
    st["workers"] = list(by.values())[:MAX_WORKERS]
    return st


# ---------------------------------------------------------------------------
# Adapters (one per pool family). match() -> ctx or None; fetch() -> stats
# ---------------------------------------------------------------------------

class Adapter:
    id = ""
    label = ""
    auth = "none"          # none | token (planned: Braiins Pool) | key
    site = ""
    min_interval = MIN_INTERVAL

    def match(self, host: str, port: Optional[int], address: str) -> Optional[dict[str, Any]]:
        raise NotImplementedError

    def fetch(self, ctx: dict[str, Any], address: str, http: HttpFn, now: float) -> dict[str, Any]:
        raise NotImplementedError

    def ctx_key(self, ctx: dict[str, Any]) -> str:
        return json.dumps(ctx, sort_keys=True)

    def describe(self, ctx: dict[str, Any]) -> str:
        return self.label


def _get_json(http: HttpFn, url: str, retries: int = 1) -> Any:
    for attempt in range(retries + 1):
        try:
            st, body = http(url, {}, TIMEOUT)
            break
        except StatsError as exc:  # one retry: some pool servers drop the odd TLS connection
            if exc.kind not in {"network", "timeout"} or attempt >= retries:
                raise
            time.sleep(1.0)
    return _json(st, body)


class HeliosAdapter(Adapter):
    id, label, site = "heliospool", "HeliosPool", "https://heliospool.com/"
    COINS = {"btc": "BTC", "bch": "BCH", "dgb": "DGB", "dgb-scrypt": "DGB", "chta": "CHTA", "wjk": "WJK", "fix": "FIX",
             "xec": "XEC", "zec": "ZEC", "grlc": "GRLC"}
    REGIONS = ("us-west", "us-east", "eu-west", "au-south")

    def match(self, host, port, address):
        m = re.fullmatch(r"([a-z0-9-]+)\.heliospool\.com", host)
        if not m:
            return None
        sub = m.group(1)
        for r in self.REGIONS:  # "xec-us-west" style names
            if sub.endswith("-" + r):
                sub = sub[: -len(r) - 1]
        sub = sub[4:] if sub.startswith("api-") else sub
        return {"coin": sub} if sub in self.COINS else None

    def describe(self, ctx):
        return f"HeliosPool · {self.COINS.get(ctx.get('coin'), str(ctx.get('coin')).upper())}"

    def fetch(self, ctx, address, http, now):
        coin = ctx["coin"]
        parts, errors = [], []
        for form in alt_forms(address, ("ecash",) if coin == "xec" else (("bitcoincash",) if coin == "bch" else ())):
            for r in self.REGIONS:
                try:
                    parts.append(parse_ckpool_user(_get_json(http, f"https://api-{coin}-{r}.heliospool.com/users/{urllib.parse.quote(form, safe=':')}"), now))
                except StatsError as exc:
                    if exc.kind != "not_found":
                        errors.append(exc)
            if parts:
                break
        if parts:
            st = merge_stats(parts)
            st["servers"] = len(parts)
            st["unit"] = self.COINS.get(coin, "")
            st["note"] = f"{len(parts)} of {len(self.REGIONS)} HeliosPool servers have this address; blocks found are in the Blocks panel"
            return st
        if errors:
            raise errors[0]
        raise StatsError(f"HTTP 404 from all {len(self.REGIONS)} HeliosPool servers: no stats for this address yet", "not_found")


class CkpoolSoloAdapter(Adapter):
    id, label, site = "ckpool-solo", "solo.ckpool.org", "https://solo.ckpool.org/"

    def match(self, host, port, address):
        m = re.fullmatch(r"(solo|eusolo|ausolo)[46]?\.ckpool\.org", host)
        return {"server": m.group(1)} if m else None

    def describe(self, ctx):
        return f"{ctx['server']}.ckpool.org"

    def fetch(self, ctx, address, http, now):
        st = parse_ckpool_user(_get_json(http, f"https://{ctx['server']}.ckpool.org/users/{urllib.parse.quote(address, safe='')}"), now)
        st["unit"] = "BTC"
        return st


class SoloCatAdapter(Adapter):
    id, label, site = "solo-cat", "solo.cat", "https://solo.cat/"

    def match(self, host, port, address):
        return {} if host == "solo.cat" or host.endswith(".solo.cat") else None

    def fetch(self, ctx, address, http, now):
        st = parse_ckpool_user(_get_json(http, f"https://solo.cat/users/{urllib.parse.quote(address, safe='')}"), now)
        st["unit"] = "BTC"
        return st


class OceanAdapter(Adapter):
    id, label, site = "ocean", "OCEAN", "https://ocean.xyz/"
    API = "https://api.ocean.xyz/v1"

    def __init__(self) -> None:
        self._blocks: tuple[float, list[dict[str, Any]]] = (0.0, [])

    def match(self, host, port, address):
        return {} if host == "ocean.xyz" or host.endswith(".ocean.xyz") else None

    def _pool_blocks(self, http: HttpFn, now: float) -> list[dict[str, Any]]:
        ts, rows = self._blocks
        if now - ts < 240:
            return rows
        try:
            d = _get_json(http, f"{self.API}/blocks")
            rows = [b for b in ((d.get("result") or {}).get("blocks") or []) if isinstance(b, dict)]
        except StatsError:
            rows = rows or []
        self._blocks = (now, rows)
        return rows

    def fetch(self, ctx, address, http, now):
        a = urllib.parse.quote(address, safe="")
        snap = _get_json(http, f"{self.API}/statsnap/{a}")
        if not isinstance(snap, dict) or not isinstance(snap.get("result"), dict):
            raise StatsError(str((snap or {}).get("error") or "OCEAN has no stats for this address"), "not_found")
        s = snap["result"]
        st = empty_stats()
        st["format"], st["unit"] = "ocean", "BTC"
        full: dict[str, Any] = {}
        try:
            f = _get_json(http, f"{self.API}/user_hashrate_full/{a}")
            full = f.get("result") if isinstance(f, dict) and isinstance(f.get("result"), dict) else {}
        except StatsError:
            full = {}
        uh = full.get("user_hashrate") if isinstance(full.get("user_hashrate"), dict) else {}
        for key, label in (("hashrate_300s", "5 min"), ("hashrate_3600s", "1 h"), ("hashrate_86400s", "1 day")):
            v = parse_hashrate(uh.get(key) if key in uh else s.get(key))
            if v is not None:
                st["hashrates"].append([label, v])
        cmp_ = parse_hashrate(uh.get("hashrate_3600s"))
        st["hashrate_cmp"], st["hashrate_cmp_label"] = (cmp_, "1 h") if cmp_ is not None else (parse_hashrate(s.get("hashrate_300s")), "5 min")
        for nm, rows in list((full.get("workers") or {}).items())[:MAX_WORKERS] if isinstance(full.get("workers"), dict) else []:
            r = rows[0] if isinstance(rows, list) and rows and isinstance(rows[0], dict) else (rows if isinstance(rows, dict) else {})
            hr = parse_hashrate(r.get("hashrate_300s"))
            st["workers"].append(_worker(nm, hr, parse_hashrate(r.get("hashrate_3600s")), None, online=bool(hr)))
        st["workers_online"] = _int(uh.get("active_worker_count")) if uh.get("active_worker_count") is not None else (
            sum(1 for w in st["workers"] if w["online"]) if st["workers"] else None)
        st["shares"], st["shares_label"] = _num(s.get("shares_in_tides")), "Shares in TIDES window"
        st["unpaid"] = _num(s.get("unpaid"))
        st["est_next_block"] = _num(s.get("estimated_total_earn_next_block"))
        st["last_share_ts"] = _ts(s.get("lastest_share_ts"))
        try:
            ep = _get_json(http, f"{self.API}/earnpay/{a}")
            pays = ((ep.get("result") or {}).get("payouts") or []) if isinstance(ep, dict) else []
            if pays and isinstance(pays[0], dict):
                p = max(pays, key=lambda x: _ts(x.get("ts")) or 0)
                st["last_payout"] = {"amount": (_num(p.get("total_satoshis_net_paid")) or 0) / 1e8, "ts": _ts(p.get("ts"))}
        except StatsError:
            pass
        mine = [b for b in self._pool_blocks(http, now) if str(b.get("username") or "") == address]
        st["blocks_found"] = len(mine)
        st["last_block_ts"] = max((_ts(b.get("ts")) or 0 for b in mine), default=None) or None
        st["note"] = "Blocks found: among the pool's most recent blocks"
        return st


class SolopoolAdapter(Adapter):
    id, label, site = "solopool", "solopool.org", "https://solopool.org/"
    COIN_BY_ADDRESS = {"XEC": "xec", "BCH": "bch", "BTC": "btc", "DGB": "dgb", "LTC": "ltc", "DOGE": "doge", "KAS": "kas",
                       "ETC": "etc", "ZEC": "zec", "CKB": "ckb"}
    PORTS = {8001: "xec", 7001: "xec", 9001: "xec"}  # eu2.solopool.org (eCash); other region hosts: from the address

    def match(self, host, port, address):
        m = re.fullmatch(r"([a-z0-9-]+)\.solopool\.org", host)
        if not m:
            return None
        sub = m.group(1)
        if not re.fullmatch(r"(eu|us|asia|ap|sa|ca|ru)\d*|stats|www", sub):
            return {"coins": [sub]}
        coins: list[str] = []
        if port in self.PORTS:
            coins.append(self.PORTS[port])
        try:
            import nk_coins
            for c in sorted(nk_coins.address_coins(address)):
                if c in self.COIN_BY_ADDRESS and self.COIN_BY_ADDRESS[c] not in coins:
                    coins.append(self.COIN_BY_ADDRESS[c])
        except Exception:  # noqa: BLE001
            pass
        return {"coins": coins[:4]} if coins else None

    def describe(self, ctx):
        c = (ctx.get("coins") or ["?"])[0]
        return f"solopool.org · {c.upper()}"

    def fetch(self, ctx, address, http, now):
        last: Optional[StatsError] = None
        for coin in ctx.get("coins") or []:
            for form in alt_forms(address, ("ecash",) if coin == "xec" else (("bitcoincash",) if coin == "bch" else ())):
                try:
                    st = parse_solopool(_get_json(http, f"https://{coin}.solopool.org/api/miners/{urllib.parse.quote(form, safe=':')}"), now)
                except StatsError as exc:
                    last = exc
                    continue
                st["unit"] = coin.upper()
                ctx["coins"] = [coin] + [c for c in ctx["coins"] if c != coin]
                return st
        raise last or StatsError("solopool.org has no stats for this address yet", "not_found")


class PublicPoolAdapter(Adapter):
    id, label, site = "public-pool", "Public Pool", "https://web.public-pool.io/"

    def __init__(self) -> None:
        self._base_ok: dict[str, str] = {}

    def match(self, host, port, address):
        if host == "public-pool.io" or host.endswith(".public-pool.io"):
            return {"bases": ["https://public-pool.io:40557"]}
        if is_private_host(host):  # your own Public Pool (Umbrel: stratum 2018 / API 2019; default 3333 / 3334)
            bases = []
            if port:
                bases.append(f"http://{host}:{port + 1}")
            bases += [f"http://{host}:2019", f"http://{host}:3334"]
            return {"bases": list(dict.fromkeys(bases)), "local": True}
        return None

    def describe(self, ctx):
        return "Public Pool (this network)" if ctx.get("local") else "public-pool.io"

    def fetch(self, ctx, address, http, now):
        bases = ctx.get("bases") or []
        ok = self._base_ok.get(bases[0]) if bases else None
        order = ([ok] if ok else []) + [b for b in bases if b != ok]
        last: Optional[StatsError] = None
        for b in order:
            try:
                st = parse_public_pool(_get_json(http, f"{b}/api/client/{urllib.parse.quote(address, safe='')}"), now)
            except StatsError as exc:
                last = exc
                continue
            self._base_ok[bases[0]] = b
            st["unit"] = "BTC"
            return st
        if ctx.get("local") and (last is None or last.kind in {"error", "bad_format", "not_found"}):
            raise StatsError("no Public Pool statistics found on this pool server (if it is a different pool, add it under Other pool)", "unsupported")
        raise last or StatsError("Public Pool has no stats for this address yet", "not_found")


# ---------------------------------------------------------------------------
# v1.18.1.7: Braiins Pool (needs a read-only "access profile" token; it stays in userdata/pool_accounts.json)
# ---------------------------------------------------------------------------
ACCOUNTS_FILE = "pool_accounts.json"


class PoolAccounts:
    """Pool API tokens, on this computer only (file mode 0600 where the OS supports it). The browser and every
    export see only whether a token is set; the token itself is never logged."""

    def __init__(self, userdata_dir: Optional[Path]):
        self.path = (Path(userdata_dir) / ACCOUNTS_FILE) if userdata_dir else None
        self._lock = threading.RLock()
        self.data: dict[str, Any] = {}
        if self.path and self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self.data = {k: v for k, v in raw.items() if isinstance(v, dict)}
            except (OSError, ValueError):
                self.data = {}

    def token(self, pool: str) -> str:
        with self._lock:
            return str((self.data.get(pool) or {}).get("token") or "")

    def set_token(self, pool: str, token: str) -> None:
        tok = str(token or "").strip()
        if tok and not re.fullmatch(r"[A-Za-z0-9_\-.=:+/]{8,200}", tok):
            raise StatsError("That doesn't look like a pool token (letters and digits, no spaces)", "bad_format")
        with self._lock:
            if tok:
                self.data[pool] = {"token": tok, "set_ts": time.time()}
            else:
                self.data.pop(pool, None)
        self.save()

    def has(self, pool: str) -> bool:
        return bool(self.token(pool))

    def secrets(self) -> list[str]:
        with self._lock:
            return [str(v.get("token")) for v in self.data.values() if v.get("token")]

    def save(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        with self._lock:
            tmp.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(self.path)


BRAIINS_UNITS = {"h/s": 1.0, "kh/s": 1e3, "mh/s": 1e6, "gh/s": 1e9, "th/s": 1e12, "ph/s": 1e15, "eh/s": 1e18}


def parse_braiins(profile: Any, workers: Any, now: float) -> dict[str, Any]:
    """Braiins Pool /accounts/profile/json/btc/ and /accounts/workers/json/btc/ (documented public API)."""
    p = profile.get("btc") if isinstance(profile, dict) and isinstance(profile.get("btc"), dict) else None
    if p is None:
        raise StatsError("not a Braiins Pool profile answer", "bad_format")
    mul = BRAIINS_UNITS.get(str(p.get("hash_rate_unit") or "Gh/s").strip().lower(), 1e9)
    st = empty_stats()
    st["format"] = "braiins"
    st["unit"] = "BTC"
    for key, label in (("hash_rate_5m", "5 min"), ("hash_rate_60m", "1 h"), ("hash_rate_24h", "1 day")):
        v = _num(p.get(key))
        if v is not None:
            st["hashrates"].append([label, v * mul])
    st["hashrate_cmp"], st["hashrate_cmp_label"] = ((_num(p.get("hash_rate_60m")) or 0) * mul or None), "1 h"
    ok_w, low_w, off_w = _int(p.get("ok_workers")), _int(p.get("low_workers")), _int(p.get("off_workers"))
    st["workers_online"] = (ok_w or 0) + (low_w or 0) if ok_w is not None or low_w is not None else None
    st["workers_total"] = sum(x or 0 for x in (ok_w, low_w, off_w)) if any(x is not None for x in (ok_w, low_w, off_w)) else None
    st["unpaid"] = _num(p.get("current_balance"))
    st["est_next_block"] = _num(p.get("estimated_reward"))
    st["paid_total"] = _num(p.get("all_time_reward"))
    st["today_reward"] = _num(p.get("today_reward"))
    st["shares"] = _num(p.get("shares_5m") if p.get("shares_5m") is not None else p.get("shares_60m"))
    st["shares_label"] = "Shares (5 min)" if p.get("shares_5m") is not None else "Shares (1 h)"
    wl = ((workers or {}).get("btc") or {}).get("workers") if isinstance(workers, dict) else None
    for wname, w in list((wl or {}).items())[:MAX_WORKERS]:
        if not isinstance(w, dict):
            continue
        wm = BRAIINS_UNITS.get(str(w.get("hash_rate_unit") or "Gh/s").strip().lower(), 1e9)
        short = str(wname).split(".", 1)[1] if "." in str(wname) else str(wname)
        hr5, hr60 = _num(w.get("hash_rate_5m")), _num(w.get("hash_rate_60m"))
        st["workers"].append(_worker(short, hr5 * wm if hr5 is not None else None, hr60 * wm if hr60 is not None else None,
                                     _ts(w.get("last_share")), None, online=str(w.get("state") or "").lower() in {"ok", "low"}, now=now))
    return st


class BraiinsAdapter(Adapter):
    """Braiins Pool: the stratum user is the account name; stats need the account's read-only token (Braiins Pool >
    Settings > Access profiles). The token goes only to pool.braiins.com in the Pool-Auth-Token header."""
    id, label, site, auth = "braiins", "Braiins Pool", "https://pool.braiins.com/", "token"
    min_interval = 60  # Braiins asks for at most one request per 5 s and bans faster clients; two requests per check
    BASE = "https://pool.braiins.com/accounts"

    def __init__(self, accounts: Optional[PoolAccounts] = None):
        self.accounts = accounts

    def match(self, host, port, address):
        if host == "braiins.com" or host.endswith(".braiins.com") or host.endswith(".slushpool.com") or host == "slushpool.com":
            return {"pool": "braiins"}
        return None

    def describe(self, ctx):
        return "Braiins Pool"

    def fetch(self, ctx, address, http, now):
        tok = self.accounts.token("braiins") if self.accounts else ""
        if not tok:
            raise StatsError("Braiins Pool needs a read-only access token: add it in Settings > Pool user stats (it stays on this computer)", "no_token")
        hdr = {"Pool-Auth-Token": tok, "Accept": "application/json"}
        try:
            st, body = http(f"{self.BASE}/profile/json/btc/", hdr, TIMEOUT)
            if st in (401, 403):
                raise StatsError(f"HTTP {st}: Braiins Pool did not accept the token (check it is the read-only access profile token)", "auth")
            prof = _json(st, body)
            time.sleep(0.0 if http is not default_http else 5.5)  # Braiins: at most one request per 5 s
            st2, body2 = http(f"{self.BASE}/workers/json/btc/", hdr, TIMEOUT)
            workers = _json(st2, body2) if st2 < 400 else {}
        except StatsError as exc:
            raise StatsError(str(exc).replace(tok, "[token]"), exc.kind) from None
        out = parse_braiins(prof, workers, now)
        out["note"] = "Braiins Pool account (read-only token on this computer)"
        return out


BUILTIN: list[Adapter] = [HeliosAdapter(), CkpoolSoloAdapter(), SoloCatAdapter(), OceanAdapter(), SolopoolAdapter(), PublicPoolAdapter()]
PLANNED: list[dict[str, Any]] = []  # v1.18.1.7: Braiins Pool is built in now (token in userdata/pool_accounts.json)


def adapter_list() -> list[dict[str, Any]]:
    return [{"id": a.id, "label": a.label, "auth": a.auth, "site": a.site} for a in BUILTIN + [BraiinsAdapter()]] + [dict(p, planned=True) for p in PLANNED]


# ---------------------------------------------------------------------------
# "Other pool" entries (userdata/pool_user_stats.json)
# ---------------------------------------------------------------------------

def host_matches(pattern: str, host: str, port: Optional[int]) -> bool:
    p = str(pattern or "").strip().lower()
    if not p:
        return False
    p = re.sub(r"^[a-z0-9+.-]+://", "", p).split("/")[0]
    ph, _, pp = p.partition(":")
    if pp and (not port or str(port) != pp):
        return False
    if ph.startswith("*."):
        return host == ph[2:] or host.endswith(ph[1:])
    return host == ph


def validate_custom(raw: Any, existing: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise StatsError("expected a JSON object")
    e = dict(existing or {})
    name = str(raw.get("name", e.get("name", "")) or "").strip()[:60]
    url = str(raw.get("url", e.get("url", "")) or "").strip()[:500]
    host = str(raw.get("match_host", e.get("match_host", "")) or "").strip().lower()[:200]
    fmt = str(raw.get("format", e.get("format", "auto")) or "auto").strip().lower()
    if not re.match(r"^https?://[^\s/]+", url, re.I):
        raise StatsError("Paste the pool's stats link (it starts with https://)")
    placeholders = bool(re.search(r"\{(address|user|worker)\}", url))
    if placeholders and not host:
        raise StatsError("Enter the pool's stratum host (as set on the miners) so Swarm Hub knows which machines use this link")
    if host and not re.fullmatch(r"(\*\.)?[a-z0-9.-]+(:\d{1,5})?", re.sub(r"^[a-z0-9+.-]+://", "", host)):
        raise StatsError("Stratum host: a name like pool.example.com (optionally *.example.com or pool.example.com:3333)")
    if fmt not in FORMAT_LABELS:
        fmt = "auto"
    mapping = raw.get("mapping", e.get("mapping", {}))
    if isinstance(mapping, str):
        mapping = parse_mapping_text(mapping)
    mapping = {k: str(v)[:200] for k, v in (mapping or {}).items() if k in MAP_FIELDS and v} if isinstance(mapping, dict) else {}
    return {"id": str(e.get("id") or raw.get("id") or secrets.token_hex(4)), "name": name or (host or urllib.parse.urlsplit(url).hostname or "Other pool"),
            "url": url, "match_host": re.sub(r"^[a-z0-9+.-]+://", "", host), "format": fmt, "mapping": mapping,
            "detected_format": str(raw.get("detected_format", e.get("detected_format", "")) or "")[:20],
            "enabled": raw.get("enabled", e.get("enabled", True)) is not False}


def mask_url(url: str) -> str:
    """Host and path shape only (literal addresses inside the link are hidden)."""
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return "(link hidden)"
    path = re.sub(r"[A-Za-z0-9]{20,}", "…", p.path or "")
    return f"{p.scheme}://{p.hostname or ''}{(':' + str(p.port)) if p.port else ''}{path}{'?…' if p.query else ''}"


def _sniff_values(vals: list[Any], now: float, mapping: Optional[dict[str, str]], fmt: str) -> tuple[dict[str, Any], dict[str, str]]:
    """Sniff one JSON value, or each object of an NDJSON answer, then the objects merged into one."""
    cands: list[Any] = []
    if len(vals) == 1:
        cands.append(vals[0])
    else:
        dicts = [v for v in vals if isinstance(v, dict)]
        cands += dicts
        if len(dicts) > 1:
            merged: dict[str, Any] = {}
            for d in dicts:
                for k, v in d.items():
                    merged.setdefault(k, v)
            cands.append(merged)
        cands.append({"lines": vals})
    last: Optional[StatsError] = None
    # known formats first (so an NDJSON answer is read as ckpool, not guessed as plain JSON)
    for strict in (True, False):
        for c in cands:
            try:
                st, used = sniff(c, now, mapping, fmt)
            except StatsError as exc:
                last = exc
                continue
            if strict and st.get("format") == "json" and fmt == "auto" and not mapping:
                continue
            return st, used
    raise last or StatsError("the pool's answer is not JSON", "bad_format")


def _http_error(status: int) -> Optional[StatsError]:
    if status == 404:
        return StatsError("HTTP 404: the pool has no stats for this address yet", "not_found")
    if status == 429:
        return StatsError("HTTP 429: the pool asked Swarm Hub to slow down (rate limit)", "rate_limited")
    if status >= 400:
        return StatsError(f"HTTP {status}: the pool answered with an error")
    return None


def read_custom_stats(url: str, http: HttpFn, now: float, mapping: Optional[dict[str, str]] = None,
                      fmt: str = "auto") -> tuple[dict[str, Any], dict[str, str], str]:
    """v1.18.1.5: read a pasted stats link. Returns (stats, mapping, note).
    Accepts JSON, NDJSON and JSON with a BOM or a text/html content type. When the answer is a web page, known stats
    pages (HeliosPool stats site / website, ckpool solo, Public Pool) are mapped to their JSON API, and JSON links
    written in the page are tried. Otherwise a clear error says what was tried and which link to paste."""
    tried: list[str] = [url]
    status, body = http(url, {}, TIMEOUT)
    first_err = _http_error(status)
    vals = json_values(body) if first_err is None or first_err.kind == "not_found" else []
    html = looks_like_html(body)
    if vals and not html:
        try:
            st, used = _sniff_values(vals, now, mapping, fmt)
            return st, used, ""
        except StatsError as exc:
            first_err = first_err or exc
    if first_err is not None and first_err.kind not in {"not_found"} and not html:
        raise first_err
    # the pasted link is a web page (or has no stats): try the JSON links for known stats pages
    alts = [a for a in stats_page_alternatives(url) if a["url"].rstrip("/") != url.rstrip("/")]
    if html:
        for link in embedded_json_links(body, url):
            if all(link.rstrip("/") != a["url"].rstrip("/") for a in alts):
                alts.append({"url": link, "pool": "a JSON link in the page", "kind": "direct"})
    parts: list[dict[str, Any]] = []
    used_urls: list[str] = []
    not_found = 0
    last: Optional[StatsError] = first_err
    used_map: dict[str, str] = {}
    for a in alts[:8]:
        tried.append(a["url"])
        try:
            st_code, b2 = http(a["url"], {}, TIMEOUT)
        except StatsError as exc:
            last = exc
            continue
        err = _http_error(st_code)
        v2 = json_values(b2)
        if err is not None:
            if err.kind == "not_found":
                not_found += 1
            last = err
            continue
        if not v2 or looks_like_html(b2):
            continue
        try:
            st, used = _sniff_values(v2, now, mapping, fmt)
        except StatsError as exc:
            last = exc
            continue
        parts.append(st)
        used_urls.append(a["url"])
        used_map = used or used_map
        if a.get("kind") != "helios":
            break
    if parts:
        st = merge_stats(parts) if len(parts) > 1 else parts[0]
        pool = alts[0].get("pool", "") if alts else ""
        if len(parts) > 1:
            note = f"The pasted link is a web page; Swarm Hub read the {pool} JSON data from {len(parts)} servers instead."
        else:
            note = f"The pasted link is a web page; Swarm Hub read {mask_url(used_urls[0])} instead."
        st["source_note"] = note
        return st, used_map, note
    shown = ", ".join(mask_url(u) for u in tried[:5])
    if alts and not_found >= len(alts) and (html or first_err is None or first_err.kind == "not_found"):
        raise StatsError(f"HTTP 404: the pool has no stats for this address yet (tried: {shown})", "not_found")
    if html:
        msg = (f"This link opens a web page, not stats data, and Swarm Hub could not find a JSON stats link for it. "
               f"Tried: {shown}. Paste the pool's JSON stats link (for HeliosPool: https://stats-<coin>.heliospool.com/api/users/<address> or https://api-<coin>-<region>.heliospool.com/users/<address>; "
               f"for ckpool solo: https://solo.ckpool.org/users/<address>; for Public Pool: https://public-pool.io:40557/api/client/<address>), "
               f"or use {{address}} in the link.")
        raise StatsError(msg, "html")
    if first_err is not None:
        raise StatsError(f"{first_err} (tried: {shown})", first_err.kind)
    raise StatsError(f"the pool's answer is not JSON (tried: {shown})", "bad_format")


class CustomAdapter(Adapter):
    id, label = "custom", "Other pool"

    def __init__(self, entry: dict[str, Any], on_mapping: Optional[Callable[[str, str, dict[str, str]], None]] = None):
        self.entry = entry
        self.id = "custom:" + entry["id"]
        self.label = entry.get("name") or "Other pool"
        self.on_mapping = on_mapping

    def match(self, host, port, address):
        return {} if self.entry.get("enabled", True) and host_matches(self.entry.get("match_host", ""), host, port) else None

    def build_url(self, address: str, worker: str = "") -> str:
        u = self.entry["url"]
        q = urllib.parse.quote
        return u.replace("{address}", q(address, safe=":")).replace("{user}", q(address + (("." + worker) if worker else ""), safe=":.")).replace("{worker}", q(worker, safe=""))

    def fetch(self, ctx, address, http, now, worker: str = ""):
        st, used, _note = read_custom_stats(self.build_url(address, worker), http, now, self.entry.get("mapping"),
                                            self.entry.get("format", "auto"))
        if self.on_mapping and (st.get("format") != self.entry.get("detected_format") or (used and used != self.entry.get("mapping"))):
            self.on_mapping(self.entry["id"], st.get("format", ""), used)
        return st


class CustomStore:
    def __init__(self, userdata_dir: Optional[Path]):
        self.path = (Path(userdata_dir) / FILE_NAME) if userdata_dir else None
        self.entries: list[dict[str, Any]] = []
        self.load_error = ""
        self._lock = threading.RLock()
        self.load()

    def load(self) -> None:
        if not self.path or not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            out = []
            for it in (data.get("custom") or [])[:MAX_CUSTOM] if isinstance(data, dict) else []:
                try:
                    out.append(validate_custom(it, {"id": it.get("id")} if isinstance(it, dict) else None))
                except StatsError:
                    continue
            self.entries = out
        except (OSError, ValueError, AttributeError) as exc:
            self.load_error = f"could not read {FILE_NAME}: {exc.__class__.__name__}"

    def save(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps({"format": FORMAT, "version": 1, "custom": self.entries}, indent=1, ensure_ascii=False)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), prefix=".pool_user_stats.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(data)
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def upsert(self, raw: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            idx = next((i for i, e in enumerate(self.entries) if raw.get("id") and e["id"] == raw.get("id")), None)
            if idx is None and len(self.entries) >= MAX_CUSTOM:
                raise StatsError(f"at most {MAX_CUSTOM} other pools")
            ent = validate_custom(raw, self.entries[idx] if idx is not None else None)
            if idx is None:
                self.entries.append(ent)
            else:
                self.entries[idx] = ent
            self.save()
            return ent

    def delete(self, eid: str) -> bool:
        with self._lock:
            n = len(self.entries)
            self.entries = [e for e in self.entries if e["id"] != eid]
            if len(self.entries) != n:
                self.save()
                return True
            return False

    def set_detected(self, eid: str, fmt: str, mapping: dict[str, str]) -> None:
        with self._lock:
            for e in self.entries:
                if e["id"] == eid:
                    e["detected_format"] = fmt
                    if fmt == "json" and mapping:
                        e["mapping"] = dict(mapping)
                    try:
                        self.save()
                    except OSError:
                        pass

    def public(self, remote: bool = False) -> list[dict[str, Any]]:
        out = []
        for e in self.entries:
            p = dict(e)
            p["mapping_text"] = mapping_text(e.get("mapping") or {})
            if remote:
                p["url"] = mask_url(e["url"])
            out.append(p)
        return out


# ---------------------------------------------------------------------------
# Manager: plan (who mines where), poll (background), status for the dashboard
# ---------------------------------------------------------------------------

def _gid(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


class UserStatsManager:
    def __init__(self, userdata_dir: Optional[Path], http: Optional[HttpFn] = None, clock: Callable[[], float] = time.time,
                 adapters: Optional[list[Adapter]] = None):
        self.http = http or default_http
        self.clock = clock
        self.store = CustomStore(userdata_dir)
        self.accounts = PoolAccounts(userdata_dir)  # v1.18.1.7: pool API tokens (Braiins Pool), never sent to the browser
        self.builtin = list(adapters) if adapters is not None else BUILTIN + [BraiinsAdapter(self.accounts)]
        self.groups: dict[str, dict[str, Any]] = {}
        self.cache: dict[str, dict[str, Any]] = {}
        self.unsupported: dict[str, dict[str, Any]] = {}
        self.device_map: dict[str, dict[str, Any]] = {}
        self.busy = False
        self.async_poll = True
        self._lock = threading.RLock()

    # --- plan ----------------------------------------------------------------
    def adapters(self) -> list[Adapter]:
        return [CustomAdapter(e, self.store.set_detected) for e in self.store.entries if e.get("enabled", True)] + self.builtin

    def plan(self, devices: list[dict[str, Any]]) -> None:
        groups: dict[str, dict[str, Any]] = {}
        unsupported: dict[str, dict[str, Any]] = {}
        dmap: dict[str, dict[str, Any]] = {}
        ads = self.adapters()
        for d in devices:
            host, port = split_hostport(d.get("pool_url") or "", d.get("pool_port"))
            address, worker = split_user(d.get("pool_user") or "")
            if not host or not address:
                continue
            hit = None
            for a in ads:
                try:
                    ctx = a.match(host, port, address)
                except Exception:  # noqa: BLE001 - a broken adapter never stops the others
                    ctx = None
                if ctx is not None:
                    hit = (a, ctx)
                    break
            if hit is None:
                key = f"{host}:{port or ''}"
                u = unsupported.setdefault(key, {"host": host, "port": port, "devices": []})
                u["devices"].append(d["name"])
                continue
            a, ctx = hit
            key = f"{a.id}|{a.ctx_key(ctx)}|{address}"
            gid = _gid(key)
            g = groups.setdefault(gid, {"id": gid, "adapter": a, "ctx": ctx, "address": address, "devices": [], "worker": worker,
                                        "host": host, "port": port})
            g["devices"].append({"name": d["name"], "worker": worker, "hashrate_hs": d.get("hashrate_hs")})
            dmap[d["name"]] = {"group": gid, "worker": worker, "hashrate_hs": d.get("hashrate_hs")}
        with self._lock:
            # a pool on this network that answered "no Public Pool here" is listed with the pools without stats
            for gid, g in groups.items():
                if (self.cache.get(gid) or {}).get("kind") == "unsupported":
                    key = f"{g['host']}:{g['port'] or ''}"
                    unsupported.setdefault(key, {"host": g["host"], "port": g["port"], "devices": []})["devices"] += [x["name"] for x in g["devices"]]
            self.groups, self.unsupported, self.device_map = groups, unsupported, dmap

    # --- poll ----------------------------------------------------------------
    def due(self, interval: int, now: float, force: bool = False) -> list[str]:
        out = []
        with self._lock:
            for gid, g in self.groups.items():
                rec = self.cache.get(gid) or {}
                iv = max(interval, g["adapter"].min_interval)
                if force or (now >= rec.get("next_try", 0.0) and now - rec.get("tried_ts", 0.0) >= iv):
                    out.append(gid)
        return out

    def fetch_group(self, gid: str, interval: int, now: Optional[float] = None) -> dict[str, Any]:
        g = self.groups[gid]
        now = self.clock() if now is None else now
        a = g["adapter"]
        rec = dict(self.cache.get(gid) or {})
        rec["tried_ts"] = now
        try:
            if isinstance(a, CustomAdapter):
                st = a.fetch(g["ctx"], g["address"], self.http, now, worker=g.get("worker", ""))
            else:
                st = a.fetch(g["ctx"], g["address"], self.http, now)
            if rec.get("ok") is False:
                LOG.info("Pool user stats: %s (%s) working again", a.label, short_address(g["address"]))
            rec.update({"ok": True, "stats": st, "fetched_ts": now, "error": "", "kind": "", "fails": 0,
                        "next_try": now + max(interval, a.min_interval)})
        except Exception as exc:  # noqa: BLE001
            kind = getattr(exc, "kind", "error")
            msg = self.scrub(str(exc) if isinstance(exc, StatsError) else f"{exc.__class__.__name__}: {str(exc)[:120]}", g["address"])
            for tok in self.accounts.secrets():
                msg = msg.replace(tok, "[token]")
            fails = int(rec.get("fails", 0)) + 1
            wait = min(max(interval, MIN_INTERVAL) * (2 ** min(fails - 1, 5)), MAX_BACKOFF)
            if kind == "rate_limited":
                wait = max(wait, RATE_LIMIT_WAIT)
            elif kind == "not_found":
                wait = max(wait, NOT_FOUND_WAIT)
            elif kind == "unsupported":
                wait = UNSUPPORTED_WAIT
            elif kind in {"no_token", "auth"}:
                wait = max(wait, NOT_FOUND_WAIT)
            changed = msg != rec.get("last_error")
            rec.update({"ok": False, "error": msg, "kind": kind, "fails": fails, "next_try": now + wait, "error_ts": now,
                        "last_error": msg, "last_error_ts": now})
            # v1.18.1.2: a new or changed error is a WARNING (with what failed); repeats of the same error stay at INFO
            LOG.log(logging.WARNING if changed else logging.INFO, "Pool user stats: %s (%s) failed [%s]: %s (next try in %d s)",
                    a.label, short_address(g["address"]), kind, msg, int(wait))
        with self._lock:
            self.cache[gid] = rec
        return rec

    def poll(self, devices: list[dict[str, Any]], settings: dict[str, Any], now: Optional[float] = None, force: bool = False) -> bool:
        """Plan, then fetch what is due in a background thread. Returns True when a fetch round started."""
        now = self.clock() if now is None else now
        s = normalize_settings(settings)
        if not s["enabled"]:
            return False
        self.plan(devices)
        if self.busy:
            return False
        todo = self.due(s["interval_sec"], now, force)
        if not todo:
            return False

        def run() -> None:
            try:
                for gid in todo:
                    if gid in self.groups:
                        self.fetch_group(gid, s["interval_sec"])
            except Exception:  # noqa: BLE001
                LOG.exception("pool user stats round failed")
            finally:
                self.busy = False
        self.busy = True
        if self.async_poll:
            threading.Thread(target=run, name="mh-pool-user-stats", daemon=True).start()
        else:
            run()
        return True

    @staticmethod
    def scrub(text: str, address: str) -> str:
        t = str(text or "")
        for form in alt_forms(address, ("ecash", "bitcoincash")):
            if len(form) >= 8:
                t = t.replace(form, short_address(form)).replace(urllib.parse.quote(form, safe=""), short_address(form))
        return t[:700]  # v1.18.1.5: room for the "which link to paste" hint

    # --- status ----------------------------------------------------------------
    def pool_sees(self, name: str) -> Optional[dict[str, Any]]:
        dm = self.device_map.get(name)
        if not dm:
            return None
        g = self.groups.get(dm["group"])
        rec = self.cache.get(dm["group"]) or {}
        st = rec.get("stats") or {}
        if not g or not st:
            return {"group": dm["group"], "pool": g["adapter"].describe(g["ctx"]) if g else "", "pending": True}
        wk = worker_key(dm["worker"])
        hit = None
        if wk:
            hit = next((w for w in st.get("workers") or [] if worker_key(w.get("name")) == wk), None)
        how = "worker" if hit else ""
        hs, label = (hit.get("hashrate_cmp"), st.get("hashrate_cmp_label")) if hit else (None, "")
        if hit is None and len(g["devices"]) == 1 and len(st.get("workers") or []) <= 1:
            hs, label, how = st.get("hashrate_cmp"), st.get("hashrate_cmp_label"), "address"
        if hit is None and how == "":
            return {"group": dm["group"], "pool": g["adapter"].describe(g["ctx"]), "matched": False, "worker": dm["worker"][:60]}
        miner = dm.get("hashrate_hs")
        diff = ((hs - miner) / miner * 100.0) if (hs is not None and miner) else None
        return {"group": dm["group"], "pool": g["adapter"].describe(g["ctx"]), "matched": True, "how": how, "hashrate_hs": hs,
                "window": label, "miner_hs": miner, "diff_pct": round(diff, 1) if diff is not None else None,
                "age_sec": (self.clock() - rec["fetched_ts"]) if rec.get("fetched_ts") else None, "ok": bool(rec.get("ok")),
                "worker": dm["worker"][:60]}

    def public_status(self, settings: dict[str, Any], remote: bool = False) -> dict[str, Any]:
        s = normalize_settings(settings)
        now = self.clock()
        accounts = []
        with self._lock:
            for gid, g in self.groups.items():
                rec = self.cache.get(gid) or {}
                if rec.get("kind") == "unsupported":
                    continue
                a = g["adapter"]
                accounts.append({"id": gid, "adapter": a.id, "pool": a.describe(g["ctx"]), "site": getattr(a, "site", ""),
                                 "address": short_address(g["address"]), "devices": [d["name"] for d in g["devices"]],
                                 "stats": rec.get("stats"), "ok": rec.get("ok"), "error": rec.get("error", ""), "kind": rec.get("kind", ""),
                                 "fetched_ts": rec.get("fetched_ts"), "age_sec": (now - rec["fetched_ts"]) if rec.get("fetched_ts") else None,
                                 "next_try_sec": max(0.0, rec["next_try"] - now) if rec.get("next_try") else None,
                                 "pending": not rec, "fails": int(rec.get("fails") or 0),
                                 "tried_ago_sec": (now - rec["tried_ts"]) if rec.get("tried_ts") else None,
                                 "last_error": rec.get("last_error", ""),
                                 "last_error_ago_sec": (now - rec["last_error_ts"]) if rec.get("last_error_ts") else None})
            devices = {n: self.pool_sees(n) for n in self.device_map}
            uns = {k: {"host": u["host"], "port": u["port"], "devices": list(u["devices"])} for k, u in self.unsupported.items()}
            for gid, g in self.groups.items():  # found unsupported on this poll (moved to the list on the next plan)
                if (self.cache.get(gid) or {}).get("kind") == "unsupported":
                    u = uns.setdefault(f"{g.get('host')}:{g.get('port')}", {"host": g.get("host"), "port": g.get("port"), "devices": []})
                    u["devices"] += [d["name"] for d in g["devices"]]
            unsupported = [{"host": u["host"], "port": u["port"], "devices": sorted(set(u["devices"]))} for u in uns.values()]
        accounts.sort(key=lambda x: (x["pool"], x["address"]))
        return {"enabled": s["enabled"], "interval_sec": s["interval_sec"], "show_on_cards": s["show_on_cards"],
                "accounts": accounts, "devices": devices, "unsupported": unsupported, "busy": self.busy}

    def diagnostics(self, settings: dict[str, Any]) -> dict[str, Any]:
        """For the private diagnostics export: no addresses, no stats links."""
        st = self.public_status(settings)
        for a in st["accounts"]:
            a["address"] = "address hidden"
            if isinstance(a.get("stats"), dict):  # worker names can be personal: keep only how many there are
                a["stats"] = dict(a["stats"], workers=len(a["stats"].get("workers") or []))
        for d in st["devices"].values():
            d.pop("worker", None)
        st["custom"] = [{"name": e["name"], "match_host": e["match_host"], "url": mask_url(e["url"]), "format": e["format"],
                         "detected_format": e.get("detected_format", ""), "mapped_fields": sorted((e.get("mapping") or {}).keys()),
                         "enabled": e.get("enabled", True)} for e in self.store.entries]
        return st

    def check_connections(self, timeout: float = 8.0) -> dict[str, Any]:
        """v1.18.1.2: "Test pool connections": open each pool's stats server over HTTPS without any address and
        report what happens (any HTTP answer means the network and the certificate are fine)."""
        coins = sorted({g["ctx"].get("coin") for g in self.groups.values() if g["adapter"].id == "heliospool"} - {None}) or ["btc"]
        targets = [(f"HeliosPool ({c.upper()}, {r})", f"https://api-{c}-{r}.heliospool.com/") for c in coins[:3] for r in HeliosAdapter.REGIONS]
        targets += [("solo.ckpool.org", "https://solo.ckpool.org/"), ("solo.cat", "https://solo.cat/"), ("OCEAN", "https://api.ocean.xyz/v1/"),
                    ("solopool.org", "https://xec.solopool.org/api/stats"), ("public-pool.io", "https://public-pool.io:40557/api/info")]
        for e in self.store.entries:
            pu = urllib.parse.urlsplit(e["url"].replace("{address}", "x").replace("{user}", "x").replace("{worker}", "x"))
            if pu.scheme in {"http", "https"} and pu.hostname:
                targets.append((e["name"], f"{pu.scheme}://{pu.netloc}/"))
        out: list[dict[str, Any]] = [{} for _ in targets]

        def one(i: int, label: str, url: str) -> None:
            t0 = time.monotonic()
            try:
                st, _ = self.http(url, {}, timeout)
                out[i] = {"pool": label, "host": urllib.parse.urlsplit(url).netloc, "ok": True, "result": f"reachable (HTTP {st})",
                          "ms": int((time.monotonic() - t0) * 1000)}
            except StatsError as exc:
                out[i] = {"pool": label, "host": urllib.parse.urlsplit(url).netloc, "ok": False, "kind": exc.kind, "result": str(exc)[:200]}
            except Exception as exc:  # noqa: BLE001
                out[i] = {"pool": label, "host": urllib.parse.urlsplit(url).netloc, "ok": False, "kind": "error", "result": f"{exc.__class__.__name__}: {str(exc)[:120]}"}
        threads = [threading.Thread(target=one, args=(i, lb, u), daemon=True) for i, (lb, u) in enumerate(targets)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout + 5)
        try:
            import nk_tls
            tls = nk_tls.info()
        except Exception:  # noqa: BLE001
            tls = {}
        bad = [r for r in out if r and not r.get("ok")]
        for r in bad:
            LOG.warning("Pool connection test: %s (%s): %s", r.get("pool"), r.get("host"), r.get("result"))
        return {"ok": True, "results": [r for r in out if r], "tls": tls, "all_ok": not bad}

    def test_custom(self, raw: dict[str, Any], devices: list[dict[str, Any]], address: str = "") -> dict[str, Any]:
        """Try a pasted link now (with the address of a matching machine, or one typed for the test)."""
        ent = validate_custom(dict(raw, id=raw.get("id") or "test"))
        ad = CustomAdapter(ent)
        addr, worker = address.strip(), ""
        if not addr and ent["match_host"]:
            for d in devices:
                host, port = split_hostport(d.get("pool_url") or "", d.get("pool_port"))
                if host_matches(ent["match_host"], host, port):
                    addr, worker = split_user(d.get("pool_user") or "")
                    break
        if re.search(r"\{(address|user)\}", ent["url"]) and not addr:
            return {"ok": False, "error": "No machine mines on that stratum host yet; type an address to test with"}
        now = self.clock()
        try:
            st, used, note = read_custom_stats(ad.build_url(addr, worker), self.http, now, ent.get("mapping"), ent.get("format", "auto"))
        except StatsError as exc:
            return {"ok": False, "error": self.scrub(str(exc), addr) if addr else str(exc)[:600]}
        return {"ok": True, "note": note, "format": st.get("format"), "format_label": FORMAT_LABELS.get(st.get("format", ""), "Plain JSON"),
                "mapping": used, "mapping_text": mapping_text(used), "stats": st, "address": short_address(addr) if addr else ""}
