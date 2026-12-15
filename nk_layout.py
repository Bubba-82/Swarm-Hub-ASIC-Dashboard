"""v1.18.1.8 customizable dashboard layout: the registry of every top-level dashboard panel and, per panel, the
fields (rows / columns / tiles) a person may hide. Display only: a hidden panel or field keeps running in the
background (alerts, the tuner, AI settings and the data it shows are not touched).

Stored under the settings key ``layout`` (userdata/miner_hearth.json, so it survives restarts and update zips and is part of
scheduled backups; it holds no secrets):

    panels        {panel_key: {"hidden": bool, "width": "full" | "half", "collapsed": bool}}
    hidden_fields {panel_key: [field_key, ...]}      (field keys are short lower-case slugs)

The panel order itself is the existing ``layout.sections`` list. Unknown / removed panel ids are dropped; a panel that
is new in an update is appended visible, in its default slot, full width and expanded.
A test walks the real dashboard HTML so a new top-level panel cannot be forgotten."""
from __future__ import annotations

import re
from typing import Any

SLUG_RX = re.compile(r"^[a-z0-9_]{1,40}$")
MAX_HIDDEN_PER_PANEL = 60
WIDTHS = ("full", "half")


def slug(text: str) -> str:
    """'Est. earned (expected)' -> 'est_earned'. The dashboard script uses the same rule (nklSlug) for fields it finds by itself."""
    s = re.sub(r"\([^)]*\)", " ", str(text or "")).lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40]


def _f(*labels: str) -> list[tuple[str, str]]:
    return [(slug(x), x) for x in labels]


# key, DOM id, label, group, fields, display field that also switches it off (Visible Data Fields), note.
# The order of this list is the default order of the page (it is how the page is laid out today).
PANELS: list[dict[str, Any]] = [
    {"key": "nodes", "dom": "nkNodes", "label": "Nodes", "group": "Monitoring",
     "fields": _f("Chain", "Height", "Headers", "Synced", "Peers", "Mempool", "On disk", "Version", "Alias", "Synced to chain", "Channels", "Behind",
                  "Server", "CPU", "Load", "Temperature", "Memory", "Disk free")},
    {"key": "ai", "dom": "mhAI", "label": "Daily report & AI helper", "group": "Monitoring",
     "fields": [("report", "Latest daily report"), ("quick", "Quick question buttons"), ("chat", "Ask the helper (chat)"), ("diagnostics", "Diagnostics results")]},
    {"key": "host_pc", "dom": "mhHostPC", "label": "This PC", "group": "Monitoring",
     "fields": [("gpu", "GPU"), ("cpu", "CPU temperature"), ("local_miner", "Local miner")]},
    {"key": "fleet_health", "dom": "mhFleetHealth", "label": "Fleet health", "group": "Monitoring",
     "fields": _f("Internet", "Nodes", "Disk space", "Machines", "Coin suggestions (Bitaxes)", "Solo odds per coin (your machines together)", "This week")},
    {"key": "user_stats", "dom": "nkUserStats", "label": "Pool user stats", "group": "Monitoring",
     "fields": _f("Hashrate", "Workers", "Best share", "Shares", "Unpaid", "Est. next block", "Paid in total", "Last payout", "Blocks found", "Last share")
     + [("worker_list", "Worker list")]},
    {"key": "net_bar", "dom": "nkNetBar", "label": "Network stats & coin prices bar", "group": "Bars", "display_field": "network_stats",
     "fields": [("height", "Block height"), ("difficulty", "Difficulty"), ("adjustment", "Next adjustment"), ("price", "Coin prices"), ("source", "Data source")]},
    {"key": "tou_bar", "dom": "nkTouBar", "label": "Time-of-use status bar", "group": "Bars", "fields": []},
    {"key": "summary", "dom": "fleetSummary", "label": "Fleet summary bar", "group": "Bars", "display_field": "fleet_summary",
     "fields": [("online", "Machines online"), ("hashrate", "Total hashrate"), ("power", "Total power"), ("efficiency", "Fleet efficiency"),
                ("hottest_chip", "Hottest chip"), ("hottest_vr", "Hottest VR"), ("best_share", "Best share ever")]},
    {"key": "econ", "dom": "nkEcon", "label": "Power cost & odds bar", "group": "Bars", "display_field": ["profit", "block_odds"],
     "fields": _f("Fleet power cost", "Est. earned (expected)", "Est. profit / day", "Break-even rate", "Fleet block odds", "Expected time to block")},
    {"key": "wallet", "dom": "shWallet", "label": "Wallet balances", "group": "Money", "fields": []},
    {"key": "coins", "dom": "nkCoins", "label": "Block odds per coin", "group": "Tables", "display_field": "coin_odds", "fields": []},
    {"key": "charts", "dom": "nkHistoryPanel", "label": "History charts", "group": "Charts", "display_field": "long_history", "fields": []},
    {"key": "compare", "dom": "nkCompare", "label": "Fleet comparison table", "group": "Tables", "display_field": "fleet_compare",
     "fields": _f("Coin", "Hashrate", "J/TH", "Power", "Error %", "Pool rej %", "Chip temp", "Ambient", "Uptime")},
    {"key": "pools", "dom": "nkPools", "label": "Pool comparison", "group": "Tables", "display_field": "pool_compare",
     "fields": _f("Machines", "Accepted 24h", "Rej+stale 24h", "Rej % 7d", "Latency 24h", "Miner ping", "Uptime 24h", "Uptime 7d")},
    {"key": "cards", "dom": "cards", "label": "Machine cards", "group": "Machines", "fields": [], "fields_from": "display_fields"},
    {"key": "tuning_log", "dom": "nkTuningPanel", "label": "Tuning log", "group": "Logs", "display_field": "tuning_log", "fields": []},
    {"key": "fault_history", "dom": "nkFaultPanel", "label": "Fault history", "group": "Logs", "display_field": "fault_history", "fields": []},
    {"key": "logs", "dom": "logsSection", "label": "Recent log", "group": "Logs", "display_field": "recent_logs", "fields": []},
]

PANEL_KEYS = [p["key"] for p in PANELS]
PANEL_BY_KEY = {p["key"]: p for p in PANELS}
PANEL_DOM_IDS = [p["dom"] for p in PANELS]
PANEL_LABELS = {p["key"]: p["label"] for p in PANELS}
# Top-level elements that are deliberately not customizable: alerts must stay visible, the rest are the page frame or
# panels that open on demand (settings, scan) and dialogs.
FIXED_DOM_IDS = ["nkBanners", "settingsPanel", "scanPanel", "error", "nkLayEditor", "nk110Modal", "nkCompatModal", "nk11819Modal", "nkRkbModal", "nkCtxMenu", "mhFooter", "shSupportFoot"]


def default_panel() -> dict[str, Any]:
    return {"hidden": False, "width": "full", "collapsed": False}


def default_panels() -> dict[str, dict[str, Any]]:
    return {k: default_panel() for k in PANEL_KEYS}


def default_hidden_fields() -> dict[str, list[str]]:
    return {p["key"]: [] for p in PANELS if p["fields"] or p.get("fields_from")}


def normalize_panels(raw: Any) -> dict[str, dict[str, Any]]:
    r = raw if isinstance(raw, dict) else {}
    out = default_panels()
    for k in PANEL_KEYS:  # ids that no longer exist are ignored
        e = r.get(k)
        if not isinstance(e, dict):
            continue
        out[k] = {"hidden": e.get("hidden") is True,
                  "width": e.get("width") if e.get("width") in WIDTHS else "full",
                  "collapsed": e.get("collapsed") is True}
    return out


def normalize_hidden_fields(raw: Any) -> dict[str, list[str]]:
    r = raw if isinstance(raw, dict) else {}
    out = default_hidden_fields()
    for k in out:
        lst = r.get(k)
        if not isinstance(lst, list):
            continue
        seen: list[str] = []
        for x in lst:
            x = str(x)
            if SLUG_RX.match(x) and x not in seen:
                seen.append(x)
            if len(seen) >= MAX_HIDDEN_PER_PANEL:
                break
        out[k] = seen
    return out


def public_panels() -> list[dict[str, Any]]:
    """What the dashboard script gets: the panels in default order with their known fields."""
    out = []
    for p in PANELS:
        out.append({"key": p["key"], "dom": p["dom"], "label": p["label"], "group": p["group"],
                    "display_field": p.get("display_field"), "fields_from": p.get("fields_from"),
                    "fields": [{"key": k, "label": lb} for k, lb in p["fields"]]})
    return out
