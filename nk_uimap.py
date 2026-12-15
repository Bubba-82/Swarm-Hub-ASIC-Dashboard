"""v1.18.1.6: what really exists in the Swarm Hub dashboard - for the AI helper.

* ``ENTRIES``: curated map of the places a user can go (toolbar buttons, the Settings sections, the panels, the machine
  card and its buttons, the important settings), each with where it lives and what it does. Generated facts about every
  field / button come from ``nk_uimap_gen`` (tools/gen_uimap.py reads the dashboard HTML; a test keeps it in sync).
* ``SETTING_DOCS``: every app setting (``default_app_settings``) mapped to the place where it is changed. A test fails
  when a new setting has no entry, so the AI never has to guess.
* ``settings_snapshot``: the current settings for the AI with no secrets (no URLs, tokens, PINs, addresses).
* ``find_unknown_ui`` / ``correct_ui_names``: post-check of an AI answer - UI names that don't exist are flagged and the
  real alternative is given.
* ``links``: deep links ``[[set.schedule]]`` / ``[[panel.history]]`` / ``[[card:<machine>]]`` validated against the map.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Optional

try:
    import nk_uimap_gen as GEN
except Exception:  # noqa: BLE001 - the generated file is optional at runtime
    GEN = None  # type: ignore

# kind: button (toolbar) | section (Settings drawer) | panel (main page) | card (machine card) | setting
ENTRIES: list[dict[str, Any]] = [
    # toolbar
    {"id": "btn.settings", "kind": "button", "label": "Settings", "anchor": "settingsOpenBtn", "where": "top toolbar",
     "what": "Opens the Settings drawer with every app-wide section listed here as 'Settings → …'.", "aliases": ["settings page", "options", "preferences"]},
    {"id": "btn.scan", "kind": "button", "label": "Scan network", "anchor": "scanOpenBtn", "where": "top toolbar",
     "what": "Find miners on the network, add one by IP, add a watch-only miner.", "aliases": ["add miner", "add machine", "discover"]},
    {"id": "btn.editlayout", "kind": "button", "label": "Edit layout", "anchor": "nklEditBtn", "where": "top toolbar",
     "what": "v1.18.1.8: customize the dashboard. For every panel (nodes, AI helper, This PC, Fleet health, Pool user stats, network / price bar, "
             "time-of-use bar, summary bar, cost bar, history, tables, machine cards, logs): show or hide it, move it up / down (or drag), full or half width, "
             "collapsed; and show / hide fields inside it (machine card metrics, Fleet health rows, user-stats rows, table columns). Display only: "
             "hidden panels keep working. Saved on this computer. 'Reset to default layout' undoes it.",
     "aliases": ["customize", "customise", "rearrange", "hide panel", "move panel", "reorder panels", "layout editor", "hide a field", "collapse panel"]},
    {"id": "btn.collapseall", "kind": "button", "label": "Collapse all", "anchor": "nklCollapseAllBtn", "where": "top toolbar (also in the Edit layout editor)",
     "what": "v1.18.1.9: collapse every dashboard panel to its header bar. Collapsed panels keep updating. Saved on this computer, so it stays collapsed after a reload or restart.",
     "aliases": ["collapse all panels", "fold all panels", "minimise all panels"]},
    {"id": "btn.expandall", "kind": "button", "label": "Expand all", "anchor": "nklExpandAllBtn", "where": "top toolbar (also in the Edit layout editor)",
     "what": "v1.18.1.9: expand every collapsed dashboard panel again. Saved on this computer.",
     "aliases": ["expand all panels", "unfold all panels", "show all panels"]},
    {"id": "btn.panelcollapse", "kind": "button", "label": "Panel collapse / expand chevron", "anchor": "nklEditBtn", "where": "left end of every dashboard panel's header (always visible, not only in edit mode)",
     "what": "v1.18.1.9: the small chevron (and clicking the panel title) collapses a panel to its header bar or expands it again. "
             "It is the same saved 'collapsed' setting as the 'Collapsed' tick box in Edit layout. 'Reset to default layout' expands every panel.",
     "aliases": ["collapse panel", "expand panel", "collapse a panel", "expand a panel", "chevron", "fold panel", "unfold panel"]},
    {"id": "btn.autotune", "kind": "button", "label": "Turn autotune ON / OFF", "anchor": "autoToggle", "where": "top toolbar",
     "what": "Global autotune switch (each tunable card also has its own).", "aliases": ["autotune", "auto tune"]},
    {"id": "btn.dryrun", "kind": "button", "label": "Toggle dry-run", "anchor": "dryToggle", "where": "top toolbar",
     "what": "Dry-run: the tuner only logs what it would do and sends nothing to the miners.", "aliases": ["dry run", "simulation"]},
    # machine card
    {"id": "card", "kind": "card", "label": "Machine card", "anchor": "cards", "where": "main page, one card per machine",
     "what": "Live readings, badges (TOU, TOU limited, faults, firmware), Rename / Restart / Remove, Details, the per-machine "
             "autotune switch and Per-Machine Caps & Targets (Overrides).", "aliases": ["miner card", "device card", "machine page"]},
    {"id": "card.overrides", "kind": "card", "label": "Per-Machine Caps & Targets (Overrides button)", "anchor": "cards",
     "where": "on each tunable machine card → Overrides",
     "what": "Per-machine Max Freq, voltages, ASIC/VR targets and emergency limits, error limits; NerdOCTAxe >800 MHz opt-in; "
             "Save Overrides / Reset to Global. Blank = use Settings → Global Caps & Targets.", "aliases": ["overrides", "per-machine settings", "machine settings", "per-machine caps"]},
    {"id": "card.details", "kind": "card", "label": "Details (button on the card)", "anchor": "cards", "where": "on each machine card",
     "what": "All component readings the machine reports, and its faults.", "aliases": ["details"]},
    {"id": "card.restart", "kind": "card", "label": "Restart (button on the card)", "anchor": "cards", "where": "on each machine card that supports it",
     "what": "Reboots that miner after a confirmation.", "aliases": ["reboot"]},
    {"id": "card.tou", "kind": "card", "label": "TOU limited (tag on the card)", "anchor": "cards", "where": "machine card badges",
     "what": "Shown while a time-of-use window is limiting that machine; its hashrate is then compared with the expected capped level.",
     "aliases": ["tou limited", "tou tag", "tou badge"]},
    # panels
    {"id": "panel.ai", "kind": "panel", "label": "Daily report & AI helper", "anchor": "mhAI", "where": "main page panel",
     "what": "Daily report, Run diagnostics, quick questions, the AI chat (with thumbs up/down and Apply/Cancel cards for suggestions).",
     "aliases": ["ai panel", "chat", "assistant", "helper"]},
    {"id": "panel.history", "kind": "panel", "label": "History", "anchor": "nkHistoryPanel", "where": "main page panel",
     "what": "Charts per machine over 24h / 7 days / 30 days (hashrate, power, ASIC and VR temperature), Export CSV.", "aliases": ["charts", "graphs"]},
    {"id": "panel.tuning", "kind": "panel", "label": "Tuning timeline", "anchor": "nkTuningPanel", "where": "main page panel",
     "what": "Every change the tuner, the time-of-use schedule, Braiins control or you made, with the reason.", "aliases": ["tuning log", "tuner log"]},
    {"id": "panel.faults", "kind": "panel", "label": "Fault history", "anchor": "nkFaultPanel", "where": "main page panel",
     "what": "Past miner faults and Clear/Reset actions.", "aliases": ["faults"]},
    {"id": "panel.coins", "kind": "panel", "label": "Block odds per coin", "anchor": "nkCoins", "where": "main page panel",
     "what": "Chance of a block per day / month / year and expected time to a block, per coin.", "aliases": ["odds", "block odds", "luck"]},
    {"id": "panel.compare", "kind": "panel", "label": "Fleet comparison", "anchor": "nkCompare", "where": "main page panel",
     "what": "Machines side by side (efficiency, hashrate, power).", "aliases": ["comparison"]},
    {"id": "panel.pools", "kind": "panel", "label": "Pool comparison", "anchor": "nkPools", "where": "main page panel",
     "what": "Pool latency, uptime and rejects measured from this PC.", "aliases": []},
    {"id": "panel.userstats", "kind": "panel", "label": "Pool user stats", "anchor": "nkUserStats", "where": "main page panel",
     "what": "What your pool reports for your address: workers as the pool lists them, hashrate, shares, best share, blocks.",
     "aliases": ["pool stats", "workers"]},
    {"id": "panel.nodes", "kind": "panel", "label": "Nodes", "anchor": "nkNodes", "where": "main page panel", "what": "Your own nodes (sync, peers, disk).", "aliases": ["node"]},
    {"id": "panel.hostpc", "kind": "panel", "label": "This PC", "anchor": "mhHostPC", "where": "main page panel", "what": "This computer's GPU/CPU and a local miner.", "aliases": []},
    {"id": "panel.fleethealth", "kind": "panel", "label": "Fleet health", "anchor": "mhFleetHealth", "where": "main page panel",
     "what": "v1.18.1.7: internet status, nodes (sync %, height vs headers, peers in/out, behind), whether the solo pool gets new work, "
             "disk space, per machine early warnings, power cost per day (flat or peak / off-peak), solo odds, firmware version and "
             "update flag, coin suggestions for Bitaxes, this week's summary. Re-check button.",
     "aliases": ["fleet health", "health panel", "early warnings", "power cost per day", "weekly summary", "internet status", "disk space", "coin suggestions", "firmware updates"]},
    {"id": "card.early", "kind": "card", "label": "Early warning (tag on the card)", "anchor": "cards", "where": "machine card badges",
     "what": "A slow trend over days (chips / boards warmer, fans faster at the same clock, error or reject rate rising, one hashboard "
             "losing hashrate, VR warmer on Axes). Hover it for the numbers. Not a fault yet.", "aliases": ["early warning", "early warning badge"]},
    {"id": "card.repairs", "kind": "card", "label": "Repair log (tab in Details)", "anchor": "cards", "where": "machine card → Details → Repair log",
     "what": "Dated repair, part swap, firmware change and note entries for that machine, stored on this PC; Add / Delete.",
     "aliases": ["repair log", "repair history", "maintenance log", "part swap"]},
    {"id": "card.troubleshoot", "kind": "card", "label": "Troubleshoot (button on the card)", "anchor": "cards", "where": "machine card, next to Details",
     "what": "v1.18.1.9: guided troubleshooting for that machine. Pick a guide (offline, hashrate dropped, overheating, rejected shares, no shares, no chips, "
             "chain missing, ASIC count low, core rail short, ...). Steps that don't apply to the machine are skipped using its live readings, and each hardware "
             "step quotes the board's test-point table (mode, expected value, tolerance, confidence, source). Bitmain guide values are link-only. The AI only explains the result.",
     "aliases": ["troubleshoot", "troubleshoot button", "troubleshooting", "troubleshooting guide", "repair steps"]},
    {"id": "card.testpoints", "kind": "card", "label": "Board test points (tab in Details)", "anchor": "cards", "where": "machine card → Details → Board test points",
     "what": "v1.18.1.9: the multimeter / scope test points of the machine's board with mode (powered / unpowered), expected value, tolerance, what an abnormal reading "
             "means, confidence and source link. Safety banners first. A selector shows any board by device type. Bitmain guide entries are page references and links only; "
             "community values are labelled. Where sources disagree, both values are shown.",
     "aliases": ["board test points", "test points", "testpoints", "schematic", "multimeter values", "expected voltages"]},
    {"id": "btn.repairkb", "kind": "button", "label": "Repair library", "anchor": "nkRkbModal", "where": "Troubleshoot drawer → Repair library, or Details → Board test points → Repair library, or AI helper → quick questions → Repair library",
     "what": "v1.19.1: built-in repair & troubleshooting library for Antminer (S19 to S21, L7/L9, D7, KA3/KS), Whatsminer (M20S-M60), IceRiver KS, ElphaPex DG1, Avalon A10-A12 / Nano 3, "
             "Innosilicon and Lucky Miner LV05-LV08 boards and their PSUs (APW, Gospower P21/P22x, FP102/FP103, Avalon PSU): architecture, fault-isolation workflows, symptoms, "
             "fault codes (search by code) and links to Zeus Mining's full manuals. Antminer values stay link-only.",
     "aliases": ["repair library", "repair guide", "fault codes", "error codes", "whatsminer error code", "zeus mining", "repair manual"]},
    {"id": "chip.repairkb", "kind": "button", "label": "Repair library (quick question)", "anchor": "mhQuick", "where": "AI helper panel → quick questions",
     "what": "v1.19.1: opens the built-in repair library (search a model, symptom or fault code).",
     "aliases": ["repair library chip"]},
    {"id": "chip.troubleshoot", "kind": "button", "label": "Troubleshoot a machine (quick question)", "anchor": "mhQuick", "where": "AI helper panel → quick questions",
     "what": "v1.18.1.9: lists each machine's suggested troubleshooting guides from its live readings. Built by Swarm Hub; works with the AI off.",
     "aliases": ["troubleshoot a machine", "troubleshoot chip"]},
    {"id": "panel.log", "kind": "panel", "label": "Recent log", "anchor": "logsSection", "where": "main page panel", "what": "Recent alerts and messages.", "aliases": ["alerts list", "log"]},
    # settings sections
    {"id": "set.fields", "kind": "section", "label": "Visible Data Fields", "anchor": "settingsFieldChecks", "where": "Settings",
     "what": "Which readings / tiles each machine card shows.", "aliases": ["card fields"]},
    {"id": "set.global", "kind": "section", "label": "Global Caps & Targets (Tunable Machines)", "anchor": "gt_max_freq", "where": "Settings",
     "what": "Default tuner limits for every tunable machine: Max Freq Cap, voltages, ASIC/VR target and emergency temperatures, error targets.",
     "aliases": ["global caps", "global targets", "tuner settings", "global tuner"]},
    {"id": "set.appearance", "kind": "section", "label": "Appearance", "anchor": "nkSetAppearance", "where": "Settings", "what": "Theme, °C/°F, background.", "aliases": ["theme"]},
    {"id": "set.layout", "kind": "section", "label": "Layout", "anchor": "nkSetLayout", "where": "Settings", "what": "Order of the dashboard panels, summary stats and card fields; the top-toolbar Edit layout button does the rest (show / hide, width, collapse, fields).", "aliases": ["edit layout"]},
    {"id": "panel.wallet", "kind": "panel", "label": "Wallet balances", "anchor": "shWallet", "where": "Dashboard", "what": "Type a coin and an amount (no addresses) to see its live fiat value and the total. Edit balances adds, changes or removes rows. Personal tracking only, not trading.", "aliases": ["wallet", "balances", "wallet tracker", "portfolio", "holdings"]},
    {"id": "support.discord", "kind": "button", "label": "Help & support: Discord bubba_82", "anchor": "shSupport", "where": "Dashboard header", "what": "Questions or problems? Message bubba_82 on Discord. The Copy button copies the Discord ID.", "aliases": ["discord", "support", "help", "contact", "bubba_82"]},
    {"id": "set.coins", "kind": "section", "label": "Coins & Per-Coin Payout Addresses", "anchor": "nkSetCoins", "where": "Settings", "what": "Which coin a machine mines, payout addresses per coin.", "aliases": ["coins"]},
    {"id": "set.health", "kind": "section", "label": "Pool & Chip Health", "anchor": "nkSetHealth", "where": "Settings", "what": "Pool reject alerts, pool latency probe, chip-wear tracking.", "aliases": ["chip health", "pool rejects"]},
    {"id": "set.quiet", "kind": "section", "label": "Quiet Mode (fan cap)", "anchor": "nkSetQuiet", "where": "Settings", "what": "Quiet windows: fan and frequency caps at set times.", "aliases": ["quiet mode", "quiet hours"]},
    {"id": "set.restarts", "kind": "section", "label": "Maintenance Restarts", "anchor": "nkSetRestarts", "where": "Settings", "what": "Weekly restart and hung-miner restart (off by default).", "aliases": []},
    {"id": "set.webhooks", "kind": "section", "label": "Webhook Alerts", "anchor": "nkSetHooks", "where": "Settings", "what": "Send alerts to Discord, Telegram or ntfy, and which alert types.", "aliases": ["discord", "telegram", "ntfy", "webhooks"]},
    {"id": "set.faults", "kind": "section", "label": "Faults & Clear/Reset", "anchor": "nkSetFaults", "where": "Settings", "what": "Fault flags, fault alerts, Clear/Reset limits, post-emergency lockout.", "aliases": []},
    {"id": "set.eventlog", "kind": "section", "label": "Full Event Log (for troubleshooting)", "anchor": "nkSetEventLog", "where": "Settings", "what": "Local event & telemetry log and its export.", "aliases": ["event log"]},
    {"id": "set.pools", "kind": "section", "label": "Saved Pools", "anchor": "nkSetPools", "where": "Settings", "what": "Pool list to switch machines between.", "aliases": []},
    {"id": "set.nodes", "kind": "section", "label": "Node Monitoring", "anchor": "nkSetNodes", "where": "Settings", "what": "Add nodes and node alerts.", "aliases": []},
    {"id": "set.userstats", "kind": "section", "label": "Pool user stats", "anchor": "nkSetUserStats", "where": "Settings", "what": "Turn on reading your pool's stats for your address; custom stats links; Test pool connections.", "aliases": ["pool user stats settings"]},
    {"id": "set.ai", "kind": "section", "label": "AI helper & daily report", "anchor": "nkSetAI", "where": "Settings", "what": "AI provider/model/key, daily report, notes the helper remembers, suggestion cards, feedback export.", "aliases": ["ai settings", "ai helper settings"]},
    {"id": "set.hostpc", "kind": "section", "label": "This PC", "anchor": "nkSetHostPC", "where": "Settings", "what": "This PC card, GPU/CPU readings, local miner and its alerts.", "aliases": []},
    {"id": "set.ops", "kind": "section", "label": "Fleet health & extras", "anchor": "nkSetOps", "where": "Settings",
     "what": "Early hardware warnings and their thresholds, node disk-space warnings and solo-pool stale-work time, time-of-use (peak / off-peak) "
             "electricity prices, HeliosPool solo odds and coin suggestions, internet check, weekly summary, scheduled backups.",
     "aliases": ["fleet health settings", "extras", "tou prices", "peak price", "internet check", "weekly summary settings", "scheduled backups", "auto backup", "disk warnings"]},
    {"id": "opt.braiins_token", "kind": "setting", "label": "Braiins Pool read-only token", "anchor": "mh_braiins_token", "where": "Settings → Pool user stats",
     "what": "Token from Braiins Pool → Settings → Access profiles (read-only). Stays on this PC; Save token / Remove token.", "aliases": ["braiins token", "braiins pool"]},
    {"id": "set.updates", "kind": "section", "label": "Live Updates", "anchor": "nkSetUpdates", "where": "Settings", "what": "Apply an update package (off by default).", "aliases": ["updates"]},
    {"id": "set.maintenance", "kind": "section", "label": "Pool Switches & Restarts (no false alarms)", "anchor": "nkSetMaintenance", "where": "Settings", "what": "Pause alerts during pool switches / restarts, ignore start-up readings.", "aliases": ["grace"]},
    {"id": "set.alerts", "kind": "section", "label": "Alerts, Sounds & Notifications", "anchor": "nkSetAlerts", "where": "Settings",
     "what": "Sounds, Windows notification, offline / hashrate-drop / fallback-pool / no-shares alerts, the time-of-use ramp grace, repeat interval.",
     "aliases": ["alerts", "alert settings", "notifications", "sounds"]},
    {"id": "set.block", "kind": "section", "label": "Block-Found Confirmation", "anchor": "nkSetBlock", "where": "Settings", "what": "Block watching, payout addresses, explorer, pool feed.", "aliases": ["block settings"]},
    {"id": "set.power", "kind": "section", "label": "Power Cost & Profit", "anchor": "nkSetPower", "where": "Settings", "what": "Electricity rate, currency, fees in profit.", "aliases": ["electricity", "power cost"]},
    {"id": "set.schedule", "kind": "section", "label": "Time-of-Use Schedule", "anchor": "nkSetSchedule", "where": "Settings",
     "what": "Peak-hour (TOU) windows: days, From/to, Axe freq cap, S19 Braiins power target, Machines (blank = all; type names to limit a "
             "window to some machines); 'Pause hashrate-drop alerts during TOU'. There is no per-machine TOU page: use a window's Machines field.",
     "aliases": ["tou", "time of use", "time-of-use", "peak hours", "tou schedule", "tou settings"]},
    {"id": "set.lan", "kind": "section", "label": "Phone / LAN / Tailscale Access", "anchor": "nkSetLan", "where": "Settings", "what": "Remote access listener, PIN, read-only.", "aliases": ["remote access", "phone"]},
    {"id": "set.backup", "kind": "section", "label": "Backup & Restore", "anchor": "nkSetBackup", "where": "Settings", "what": "Export / restore settings.", "aliases": ["backup"]},
    {"id": "set.misc", "kind": "section", "label": "Network Stats & Firmware Notices", "anchor": "nkSetMisc", "where": "Settings", "what": "Network stats / BTC price, firmware checks; v1.18.1.8: 'Coins to track (prices)' - which coin prices (price, 24 h change, "
             "optional market cap) the network-stats bar shows; default BTC only.", "aliases": ["firmware", "coins to track", "coin prices"]},
    {"id": "opt.coins_tracked", "kind": "setting", "label": "Coins to track (prices)", "anchor": "nkCoinPick", "where": "Settings → Network Stats & Firmware Notices",
     "what": "Tick the coins whose price, 24 h change (and market cap, optional) are shown in the network-stats bar: mined coins (BTC, BCH, "
             "XEC, ZEC, DGB, CHTA, GRLC, FIX, WJK) and the ten highest-priced coins. Default BTC only. Save coins to track.",
     "aliases": ["coins to track", "tracked coins", "coin prices"]},
    {"id": "set.cardorder", "kind": "section", "label": "Machine Card Order", "anchor": "settingsPanel", "where": "Settings", "what": "Order of the machine cards.", "aliases": []},
    # important single settings (exact labels as shown)
    {"id": "opt.tou_pause", "kind": "setting", "label": "Pause hashrate-drop alerts during TOU", "anchor": "nk_s_pause_hr", "where": "Settings → Time-of-Use Schedule",
     "what": "Off by default. Off = during a window the hashrate-drop alert compares with the expected capped hashrate (still alerts when well below it or "
             "offline). On = no hashrate-drop alerts while a window limits a machine.", "aliases": ["alerts during tou", "tou alerts", "pause alerts during tou"]},
    {"id": "opt.tou_grace", "kind": "setting", "label": "Time-of-use settle / ramp grace", "anchor": "nk_a_hr_grace", "where": "Settings → Alerts, Sounds & Notifications",
     "what": "Minutes after a time-of-use limit starts or ends during which the machine settles / ramps back (default 15).", "aliases": ["ramp grace", "tou grace"]},
    {"id": "opt.hashrate_drop", "kind": "setting", "label": "Hashrate drop of … % vs … min baseline, sustained … min", "anchor": "nk_a_hr", "where": "Settings → Alerts, Sounds & Notifications",
     "what": "The hashrate-drop alert.", "aliases": ["hashrate alert", "hashrate drop alert"]},
    {"id": "opt.offline", "kind": "setting", "label": "Machine offline for … min", "anchor": "nk_a_offline", "where": "Settings → Alerts, Sounds & Notifications", "what": "The offline alert.", "aliases": ["offline alert"]},
    {"id": "opt.ai_suggest", "kind": "setting", "label": "Let the helper suggest changes (Apply/Cancel cards)", "anchor": "mh_ai_suggest", "where": "Settings → AI helper & daily report",
     "what": "Off by default. When on, the helper may propose a setting change as a card; nothing changes until you click Apply.", "aliases": ["suggestions", "apply suggestions"]},
    {"id": "opt.ai_notes", "kind": "setting", "label": "Notes the helper remembers", "anchor": "mh_ai_notes", "where": "Settings → AI helper & daily report",
     "what": "Facts you told the helper (e.g. a machine is unplugged for repair); edit or delete them here.", "aliases": ["notes", "memory"]},
    {"id": "opt.ai_feedback", "kind": "setting", "label": "Export feedback", "anchor": "mh_ai_fb_export", "where": "Settings → AI helper & daily report",
     "what": "Download the thumbs up/down you gave answers (stored on this PC, secrets removed).", "aliases": ["feedback"]},
]

BY_ID = {e["id"]: e for e in ENTRIES}

# Every app setting → (map entry id, label / what it does). Keys are exact paths or path prefixes (a prefix covers
# everything below it). INTERNAL settings are not user-facing.
INTERNAL = {"schema_version"}
SETTING_DOCS: dict[str, tuple[str, str]] = {
    "sounds": ("set.alerts", "Master mute, volume, block-found and problem-alert sounds"),
    "notifications.desktop_toast": ("set.alerts", "Windows desktop notification (toast)"),
    "alerts.cooldown_min": ("set.alerts", "Repeat the same alert at most every … min"),
    "alerts.offline": ("opt.offline", "Machine offline for … min"),
    "alerts.hashrate_drop.enabled": ("opt.hashrate_drop", "Hashrate drop alert on/off"),
    "alerts.hashrate_drop.drop_pct": ("opt.hashrate_drop", "Hashrate drop of … %"),
    "alerts.hashrate_drop.baseline_min": ("opt.hashrate_drop", "… min baseline"),
    "alerts.hashrate_drop.sustain_min": ("opt.hashrate_drop", "sustained … min"),
    "alerts.hashrate_drop.tou_grace_min": ("opt.tou_grace", "Time-of-use settle / ramp grace (min)"),
    "alerts.fallback_pool": ("set.alerts", "Switched to fallback pool"),
    "alerts.no_shares": ("set.alerts", "No shares for … min"),
    "alerts.pool_rejects": ("set.health", "Alert when a pool rejects shares"),
    "alerts.chip_wear": ("set.health", "Notify on chip wear"),
    "alerts.hardware_fault": ("set.faults", "In-app alert when a fault appears"),
    "alerts.maintenance": ("set.maintenance", "Pause alerts during pool switches / restarts; ignore start-up readings"),
    "block": ("set.block", "Block watching, payout addresses, explorer, pool feed, messages per hour"),
    "power": ("set.power", "Electricity rate, currency, include fees"),
    "schedule.enabled": ("set.schedule", "Enable peak-hour windows"),
    "schedule.pause_hashrate_alerts": ("opt.tou_pause", "Pause hashrate-drop alerts during TOU"),
    "schedule.windows": ("set.schedule", "TOU windows: name, on, days, From/to, Axe freq cap, S19 Braiins power target, Machines"),
    "lan": ("set.lan", "Remote access listener, bind, port, PIN, read-only"),
    "firmware.check_enabled": ("set.misc", "Check GitHub / Braiins for new firmware"),
    "network.enabled": ("set.misc", "Fetch network stats & BTC price"),
    "wallet_balances": ("panel.wallet", "Coin + amount rows for the Wallet balances panel (no addresses)"),
    "coins": ("set.coins", "Coin per machine, per-coin payout addresses, look up other chains"),
    "pools.probe_enabled": ("set.health", "Measure pool latency & uptime from this PC"),
    "updates": ("set.updates", "Allow live updates, trusted keys, require signature"),
    "chip_health": ("set.health", "Track chip health and wear warning"),
    "quiet": ("set.quiet", "Quiet windows (fan / frequency caps)"),
    "restarts": ("set.restarts", "Weekly and hung-miner restarts"),
    "webhooks": ("set.webhooks", "Discord / Telegram / ntfy and which alert types"),
    "ui": ("set.appearance", "Theme, temperature unit, background"),
    "layout.card_fields": ("set.fields", "Visible Data Fields on the cards"),
    "layout.summary_fields": ("set.fields", "Fields in the summary row"),
    "layout.sections": ("set.layout", "Order of the panels (top toolbar → Edit layout)"),
    "layout.panels": ("btn.editlayout", "Per panel: shown / hidden, full or half width, collapsed"),
    "layout.hidden_fields": ("btn.editlayout", "Fields hidden inside a panel (rows, columns, tiles)"),
    "faults": ("set.faults", "Fault flags, probe, Clear/Reset limits, capture window"),
    "tuner.emergency_lockout_min": ("set.faults", "Post-emergency autotune lockout"),
    "eventlog": ("set.eventlog", "Full event & telemetry log"),
    "nodes": ("set.nodes", "Node monitoring"),
    "userstats": ("set.userstats", "Pool user stats: on/off, card line, interval"),
    "ai.enabled": ("set.ai", "Turn on the AI helper"),
    "ai.provider": ("set.ai", "Provider (Ollama / OpenAI-compatible)"),
    "ai.ollama_url": ("set.ai", "Ollama address"),
    "ai.ollama_model": ("set.ai", "Model (Ollama)"),
    "ai.openai_base": ("set.ai", "API base URL"),
    "ai.openai_model": ("set.ai", "Model (API)"),
    "ai.timeout_sec": ("set.ai", "Answer timeout (seconds)"),
    "ai.mask_ips": ("set.ai", "Hide IP addresses from the AI"),
    "ai.allow_remote_chat": ("set.ai", "Allow the chat from other devices"),
    "ai.report": ("set.ai", "Daily report: on, time, AI writes it, send through notifications"),
    "ai.suggestions": ("opt.ai_suggest", "Let the helper suggest changes (Apply/Cancel cards)"),
    "ai.use_notes": ("opt.ai_notes", "Use my notes in answers and reports"),
    "hostpc": ("set.hostpc", "This PC card, GPU / CPU, local miner, alerts"),
    "ops.early": ("set.ops", "Early hardware warnings: on/off, notify, thresholds"),
    "ops.disk": ("set.ops", "Low disk-space warnings: node data folders, system drive, thresholds"),
    "ops.ckpool_stale_min": ("set.ops", "Solo pool stale after … min without new work"),
    "ops.tou_power": ("set.ops", "Peak / off-peak electricity prices and peak hours"),
    "ops.helios": ("set.ops", "HeliosPool network difficulty for solo odds; coin suggestions"),
    "ops.wan": ("set.ops", "Internet check: router, test hosts, interval, hold back alerts"),
    "ops.weekly": ("set.ops", "Weekly summary: notify, day, time, AI line"),
    "ops.backup": ("set.ops", "Scheduled backups: on/off, every … days, keep"),
    "prices.tracked": ("opt.coins_tracked", "Coins to track (prices): mined coins + top ten by price; default BTC"),
    "prices.show_market_cap": ("opt.coins_tracked", "Also show market cap"),
    # tuner (Settings → Global Caps & Targets; per machine on the card → Overrides)
    "global_tuner": ("set.global", "Max Freq Cap, voltages, ASIC/VR targets and emergency temperatures, error targets"),
}


def doc_for(path: str) -> Optional[tuple[str, str]]:
    p = str(path or "")
    while p:
        if p in SETTING_DOCS:
            return SETTING_DOCS[p]
        if "." not in p:
            return None
        p = p.rsplit(".", 1)[0]
    return None


def setting_leaves(d: Any, prefix: str = "") -> list[str]:
    out: list[str] = []
    if isinstance(d, dict) and d:
        for k, v in d.items():
            out += setting_leaves(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        out.append(prefix)
    return out


def missing_docs(settings: dict[str, Any]) -> list[str]:
    return [p for p in setting_leaves(settings) if p not in INTERNAL and doc_for(p) is None]


def where(entry_id: str) -> str:
    e = BY_ID.get(entry_id)
    if not e:
        return ""
    return (e["where"] + " → " + e["label"]) if e["kind"] in {"section"} else (
        e["where"] + (" → " + e["label"] if e["kind"] == "setting" else ""))


def place_text(entry_id: str) -> str:
    """'Settings → Time-of-Use Schedule' style text for an entry."""
    e = BY_ID.get(entry_id)
    if not e:
        return ""
    if e["kind"] == "section":
        return "Settings → " + e["label"]
    if e["kind"] == "setting":
        return e["where"] + " → " + e["label"]
    if e["kind"] == "panel":
        return f"the {e['label']} panel"
    if e["kind"] == "card":
        return e["label"] + " (" + e["where"] + ")"
    return f"the {e['label']} button ({e['where']})"


# ---------------------------------------------------------------------------
# Names that exist
# ---------------------------------------------------------------------------
def _norm(s: str) -> str:
    s = str(s or "").lower().replace("&amp;", "&")
    s = re.sub(r"\btime[\s-]*of[\s-]*use\b", "tou", s)
    s = re.sub(r"[^a-z0-9%&/]+", " ", s)
    return " ".join(s.split())


def known_names() -> set[str]:
    names: set[str] = set()
    for e in ENTRIES:
        names.add(_norm(e["label"]))
        for a in e.get("aliases") or []:
            names.add(_norm(a))
        for part in re.split(r"\s*\(|\)|/", e["label"]):
            if len(part.strip()) > 3:
                names.add(_norm(part))
    if GEN is not None:
        for grp in (GEN.SECTIONS, GEN.PANELS):
            for s in grp:
                names.add(_norm(s["title"]))
        for f in GEN.FIELDS:
            if f.get("label"):
                names.add(_norm(f["label"]))
        for b in GEN.BUTTONS:
            names.add(_norm(b["label"]))
    names.discard("")
    return names


_KNOWN_CACHE: dict[str, set[str]] = {}


def is_known(name: str) -> bool:
    if "k" not in _KNOWN_CACHE:
        _KNOWN_CACHE["k"] = known_names()
    n = _norm(name)
    if not n:
        return True
    known = _KNOWN_CACHE["k"]
    if n in known:
        return True
    # a known name with a small extra word ("the Settings drawer", "Overrides form") is fine
    return any(len(k) >= 4 and (n.startswith(k + " ") or n.endswith(" " + k) or n == k + "s") for k in known)


# Honest answers for things people (and models) expect but Swarm Hub doesn't have.
NOT_THERE: list[tuple[re.Pattern, str]] = [
    (re.compile(r"(?i)\b(?:tou|time[\s-]*of[\s-]*use)\b[^.\n]{0,40}\b(?:tab|page|screen|menu)\b|\b(?:tab|page|screen)\b[^.\n]{0,20}\b(?:tou|time[\s-]*of[\s-]*use)\b"),
     "Swarm Hub has no Time-of-Use tab or page (and none per machine). Time-of-use windows are set in Settings → Time-of-Use Schedule; "
     "a window's Machines field limits it to some machines (blank = all)."),
    (re.compile(r"(?i)\balerts?\s+(?:during|in|for)\s+(?:the\s+)?(?:tou|time[\s-]*of[\s-]*use)\b"),
     "There is no 'Alerts during Time Of Use' setting. The real one is Settings → Time-of-Use Schedule → 'Pause hashrate-drop alerts during TOU' "
     "(off by default: during a window the hashrate-drop alert compares with the expected capped hashrate)."),
    (re.compile(r"(?i)\b(?:click|tap|press|select|open|toggle)\s+(?:on\s+)?(?:the\s+)?[\"'“‘]?(?:on[\s-]?line|off[\s-]?line|connection|connectivity|status)[\"'”’]?\s+(?:status|state|indicator|badge|dot|label|field|button|link|toggle)\b"),
     "A machine's online / offline state is shown on its card but it is not a button. Details on the card lists every reading it reports; "
     "past offline alerts are in the Recent log panel and Settings → Full Event Log; the offline alert itself is set in Settings → Alerts, Sounds & Notifications."),
    (re.compile(r"(?i)\b(?:tabs?)\b"),
     "Swarm Hub has no tabs: it is one page with panels, the Settings drawer (Settings button) and the buttons on each machine card."),
]

_UI_WORDS = r"(?:tab|page|setting|settings|section|menu|panel|button|card|option|toggle|checkbox|switch|screen|field)"
_QUOTED = re.compile(r"[\"'“‘]([A-Z][^\"'”’\n]{2,60})[\"'”’]\s+" + _UI_WORDS + r"\b")
_CAPS = re.compile(r"\b((?:[A-Z][\w&/-]*|of|the|during|for|and|per|to)(?:\s+(?:[A-Z][\w&/-]*|of|the|during|for|and|per|to|[A-Z]{2,})){0,6})\s+" + _UI_WORDS + r"\b")
_ARROW = re.compile(r"(?i)\bsettings\s*(?:→|->|>|›)\s*([^\n.;,()]{3,60}?)(?=\s*(?:→|->|>|›|\.|,|;|\(|\n|$| section| tab| page| and | to | then ))")
_STOP = {"the", "a", "an", "this", "that", "your", "each", "every", "its", "one", "same", "any", "machine", "new", "main", "my", "of", "per", "for"}


_VERBS = {"open", "click", "tick", "untick", "turn", "go", "use", "enable", "disable", "check", "press", "select", "find", "see",
          "visit", "set", "change", "switch", "toggle", "under", "in", "on", "into", "at", "from", "via", "then", "next", "now", "also"}


def _candidates(text: str, skip_spans: list[tuple[int, int]]) -> list[str]:
    out: list[tuple[str, tuple[int, int]]] = []
    for m in _QUOTED.finditer(text):
        out.append((m.group(1).strip(), m.span()))
    for m in _CAPS.finditer(text):
        words = m.group(1).strip().split()
        while words and (words[0].lower() in _STOP or words[0].lower() in _VERBS):
            words = words[1:]
        if words and any(w[:1].isupper() for w in words):
            out.append((" ".join(words), m.span()))
    for m in _ARROW.finditer(text):
        out.append((m.group(1).strip().strip("'\"“”‘’"), m.span(1)))
    seen, res = set(), []
    for n, (a, b) in out:
        if any(a < y and x < b for x, y in skip_spans):
            continue
        k = _norm(n)
        if k and k not in seen and len(k) > 2:
            seen.add(k)
            res.append(n)
    return res


def nearest(name: str) -> Optional[dict[str, Any]]:
    """The real map entry closest to a made-up name (word overlap, with TOU = time of use)."""
    words = set(_norm(name).split()) - {"settings", "setting", "tab", "page", "menu", "section", "panel", "button", "option", "the", "and", "&"}
    if not words:
        return None
    best, score = None, 0.0
    for e in ENTRIES:
        cand = set(_norm(" ".join([e["label"]] + list(e.get("aliases") or []))).split())
        ov = len(words & cand)
        if not ov:
            continue
        sc = ov / len(words) + (0.25 if e["kind"] in {"section", "setting"} else 0) + (0.5 if "pause" in words and e["id"] == "opt.tou_pause" else 0)
        if sc > score:
            best, score = e, sc
    return best


def find_unknown_ui(text: str, devices: Iterable[str] = ()) -> list[dict[str, Any]]:
    """UI names in an answer that don't exist in Swarm Hub, each with the real alternative. `devices` are the
    machine names (a machine's own name before 'card' is fine)."""
    text = str(text or "")
    devs = {_norm(d) for d in devices if d}
    found: list[dict[str, Any]] = []
    spans: list[tuple[int, int]] = []
    for i, (rx, honest) in enumerate(NOT_THERE):
        for m in rx.finditer(text):
            before = text[max(0, m.start() - 30):m.start()].lower()
            if "pause hashrate-drop" in before or "pause hashrate drop" in before:
                continue  # the real setting "Pause hashrate-drop alerts during TOU"
            if i == len(NOT_THERE) - 1 and (found or re.search(r"(?i)\bno tabs?\b", text[max(0, m.start() - 12):m.end()])):
                break  # the generic "no tabs" note only when nothing more specific matched (and not "there are no tabs")
            found.append({"name": m.group(0).strip(), "honest": honest, "real": None})
            if i != len(NOT_THERE) - 1:
                spans.append(m.span())
            break
    for n in _candidates(text, spans):
        k = _norm(n)
        if is_known(n) or k in devs or any(k == d or k.startswith(d + " ") or k.endswith(" " + d) for d in devs):
            continue
        e = nearest(n)
        found.append({"name": n, "real": e["id"] if e else None,
                      "honest": f"There is no '{n}' in Swarm Hub." + (f" The closest real place: {place_text(e['id'])}." if e else "")})
    return found


# ---------------------------------------------------------------------------
# v1.18.1.8: paths ("Settings → A → B") and quoted fields on the machine card / in Details
# ---------------------------------------------------------------------------
DETAILS_TABS = ["Faults", "Diagnostics", "Components", "All fields", "Repair log", "Board test points"]
CARD_BUTTONS = ["Details", "Troubleshoot", "Overrides", "Restart", "Rename", "Remove"]
FW_NOTE = ("Swarm Hub never updates firmware. The firmware version each machine reports, and \"update available\" when the "
           "release check is on, are in the Fleet health panel (Settings → Network Stats & Firmware Notices turns the release check on).")
_ARROW_SPLIT = re.compile(r"\s*(?:→|->|=>|>|›|»)\s*")
_PATH_RX = re.compile(r"(?:\*\*)?\b(?:settings(?:\s+(?:sections?|drawer|menu|page))?|machine\s+cards?|miner\s+cards?|details)\b(?:\*\*)?"
                      r"(?:\s*(?:→|->|=>|>|›|»)\s*(?:\*\*)?[^>\n.;,*→›»]{2,60}?(?:\*\*)?(?=\s*(?:→|->|=>|>|›|»)|[\s]*(?:[.,;:!?)]|\n|$)))+", re.I)
_CARD_FIELD_RX = re.compile(r"(?i)\b(?:machine|miner|device)\s+card\b|\bdetails\b")
_QUOTED_LIST_FIELDS = re.compile(r"[\"'“‘]([^\"'”’\n]{2,40})[\"'”’](?:\s*(?:,|and|or|&)\s*[\"'“‘]([^\"'”’\n]{2,40})[\"'”’])*\s+(?:fields?|values?|columns?)\b", re.I)
_QUOTED_ANY = re.compile(r"[\"'“‘]([^\"'”’\n]{2,40})[\"'”’]")


def _clean_seg(x: str) -> str:
    x = re.sub(r"[*`_]+", "", str(x or "")).strip().strip("'\"“”‘’").strip()
    x = re.sub(r"(?i)^(?:the|a|an)\s+", "", x)
    return x.strip()


def _section_children(title: str) -> list[str]:
    if GEN is None:
        return []
    t = _norm(title)
    out = []
    by_id: dict[str, str] = {}
    for f in GEN.FIELDS:
        if f.get("section") and f.get("section_title"):
            by_id.setdefault(f["section"], f["section_title"])
    for f in list(GEN.FIELDS) + list(GEN.BUTTONS):
        st = _norm(f.get("section_title") or by_id.get(f.get("section") or "", ""))
        if st and (st == t or st.startswith(t) or t.startswith(st)) and f.get("label"):
            out.append(str(f["label"]))
    return out


def _matches_any(name: str, names: Iterable[str]) -> bool:
    n = _norm(name)
    if not n:
        return True
    for k in names:
        kk = _norm(k)
        if kk and (n == kk or kk.startswith(n + " ") or n.startswith(kk + " ") or kk.startswith(n + " (") ):
            return True
    return False


def _children_of(parent_title: str) -> list[str]:
    """Things that exist inside a Settings section: its fields / buttons (generated map) and map entries whose
    'where' is that section (e.g. 'Settings → Pool user stats' → Braiins Pool read-only token)."""
    out = _section_children(parent_title)
    t = _norm(parent_title)
    for e in ENTRIES:
        w = _norm(e.get("where") or "")
        if w.startswith("settings ") and t and (w[9:] == t or w[9:].startswith(t) or t.startswith(w[9:])):
            out += [e["label"]] + list(e.get("aliases") or [])
    if _norm(parent_title).startswith("details"):
        out += DETAILS_TABS
    return out


def _entry_for(name: str) -> Optional[dict[str, Any]]:
    n = _norm(name)
    for e in ENTRIES:
        if _matches_any(name, [e["label"]] + list(e.get("aliases") or [])):
            return e
    return None


def find_bad_paths(text: str) -> list[dict[str, Any]]:
    """Paths in an answer whose later parts don't exist under the earlier part: 'Settings → Global Caps & Targets →
    Firmware Update', or quoted fields attributed to the machine card / Details that aren't there."""
    raw = str(text or "")
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for m in _PATH_RX.finditer(raw):
        path = m.group(0)
        segs = [_clean_seg(x) for x in _ARROW_SPLIT.split(path)]
        segs = [x for x in segs if x]
        if len(segs) < 2:
            continue
        head = segs[0].lower()
        parent_title = None
        parent_kind = ""
        if head.startswith("settings"):
            parent_kind = "settings"
        elif "card" in head:
            parent_kind = "card"
        elif head.startswith("details"):
            parent_kind = "details"
        for i in range(1, len(segs)):
            seg = segs[i]
            ok = True
            where = " → ".join(segs[:i])
            if parent_kind == "settings" and i == 1:
                ok = _entry_for(seg) is not None or is_known(seg)
                parent_title = seg
            elif parent_kind == "settings":
                ok = _matches_any(seg, _children_of(parent_title or ""))
            elif parent_kind == "card":
                ok = _matches_any(seg, CARD_BUTTONS + DETAILS_TABS + ["TOU limited", "Early warning", "Per-Machine Caps & Targets"])
            elif parent_kind == "details":
                ok = _matches_any(seg, DETAILS_TABS)
            if not ok:
                key = _norm(" → ".join(segs[:i + 1]))
                if key in seen:
                    continue
                seen.add(key)
                honest = f"There is no '{seg}' under {where}."
                if re.search(r"(?i)firmware|update|upgrade|flash", seg):
                    honest += " " + FW_NOTE
                elif parent_kind == "settings" and parent_title:
                    kids = _section_children(parent_title)
                    if kids:
                        honest += f" {parent_title} has: " + ", ".join(dict.fromkeys(kids))[:300] + "."
                elif parent_kind in {"card", "details"}:
                    honest += " Details on the card has these parts: " + ", ".join(DETAILS_TABS) + "."
                found.append({"name": " → ".join(segs[:i + 1]), "honest": honest, "real": None})
                break
    # quoted "X" and "Y" fields on the machine card / in Details
    for seg in re.split(r"(?<=[.!?])\s+|\n+", raw):
        if not _CARD_FIELD_RX.search(seg):
            continue
        for m in _QUOTED_LIST_FIELDS.finditer(seg):
            names = [x for x in _QUOTED_ANY.findall(m.group(0))]
            bad = [n for n in names if not _matches_any(n, DETAILS_TABS + CARD_BUTTONS) ]
            # fields that exist elsewhere (a Settings field called Type / Model) are still not on the machine card
            if bad and re.search(r"(?i)\b(?:machine|miner|device)\s+card\b", seg):
                key = _norm("card fields " + " ".join(bad))
                if key in seen:
                    continue
                seen.add(key)
                honest = ("The machine card has no " + " or ".join(f"'{b}'" for b in bad) + " field. Its subtitle shows the address, "
                          "type, model and firmware version as the miner reports them; Details lists every reading.")
                if any(re.search(r"(?i)firmware|version|type|model", b) for b in bad):
                    honest += " " + FW_NOTE
                found.append({"name": "card: " + ", ".join(bad), "honest": honest, "real": None})
    return found


def correct_ui_names(text: str, devices: Iterable[str] = ()) -> tuple[str, list[dict[str, Any]]]:
    """Append an honest correction to an answer that names UI elements that don't exist."""
    probs = find_unknown_ui(text, devices) + find_bad_paths(text)
    if not probs:
        return text, []
    parts: list[str] = []
    for p in probs[:4]:  # v1.18.1.8: the firmware note only once
        h = p["honest"]
        if FW_NOTE in h and any(FW_NOTE in x for x in parts):
            h = h.replace(FW_NOTE, "").strip()
        parts.append(h)
    note = "\n\nNote from Swarm Hub: " + " ".join(parts)
    return text.rstrip() + note, probs


# ---------------------------------------------------------------------------
# Deep links
# ---------------------------------------------------------------------------
_LINK = re.compile(r"\[\[\s*([a-z]+[.:][^\]\n]{1,80}?)\s*\]\]")


def link_target(token: str, devices: Iterable[str] = ()) -> Optional[dict[str, Any]]:
    t = str(token or "").strip()
    if t.startswith("card:"):
        name = t[5:].strip()
        devs = {str(d): str(d) for d in devices}
        low = {k.lower(): v for k, v in devs.items()}
        real = devs.get(name) or low.get(name.lower())
        return {"token": f"card:{real}", "kind": "card", "label": real, "device": real} if real else None
    e = BY_ID.get(t)
    if not e:
        return None
    return {"token": t, "kind": e["kind"], "label": place_text(t), "anchor": e["anchor"]}


def links(text: str, devices: Iterable[str] = ()) -> tuple[str, list[dict[str, Any]], list[str]]:
    """Replace [[token]] by readable text; returns (text, valid links, invalid tokens). Also links real
    'Settings → <section>' mentions so a small model that forgets the token still gets a button."""
    devices = list(devices)
    valid: list[dict[str, Any]] = []
    bad: list[str] = []

    def sub(m: re.Match) -> str:
        tok = m.group(1)
        tgt = link_target(tok, devices)
        if not tgt:
            bad.append(tok)
            return ""
        if tgt["token"] not in {v["token"] for v in valid}:
            valid.append(tgt)
        return tgt["label"] if tgt["kind"] != "card" else f"the {tgt['label']} card"
    out = _LINK.sub(sub, str(text or ""))
    out = re.sub(r"[ \t]{2,}", " ", out)
    for e in ENTRIES:
        if e["kind"] == "section" and ("Settings → " + e["label"]).lower() in out.lower() and e["id"] not in {v["token"] for v in valid}:
            valid.append({"token": e["id"], "kind": "section", "label": place_text(e["id"]), "anchor": e["anchor"]})
    return out, valid[:8], bad


# ---------------------------------------------------------------------------
# Text for the model
# ---------------------------------------------------------------------------
def _short(e: dict[str, Any]) -> str:
    return re.sub(r"\s*\((?:button on the card|tag on the card|Tunable Machines|fan cap|for troubleshooting|no false alarms)\)", "", e["label"])


def map_text(question: str = "", compact: bool = False) -> str:
    """The places that exist, for the system prompt. Compact (small models): one short line per kind, plus the full
    description only for the entries the question is about."""
    q = set(_norm(question).split()) - {"the", "and", "&", "settings", "setting", "my", "a", "to", "in", "of", "is", "what", "how", "why"}
    scored = [(len(q & set(_norm(" ".join([e["label"]] + list(e.get("aliases") or []))).split())), i, e) for i, e in enumerate(ENTRIES)]
    rel = [e for n, _i, e in sorted(scored, key=lambda x: (-x[0], x[1])) if n]
    ui_intent = bool(re.search(r"(?i)\b(where|how (?:do|can|to)|setting|settings|change|turn (?:on|off)|enable|disable|button|tab|page|"
                               r"menu|open|find|configure|set up|setup|toggle|option|alert|alerts|tou|time[- ]of[- ]use|schedule|panel|card)\b", question or ""))
    if compact and not ui_intent:
        secs = "; ".join(_short(e) for e in ENTRIES if e["kind"] == "section")
        pans = "; ".join(_short(e) for e in ENTRIES if e["kind"] == "panel")
        return (f"Places that exist (ONLY these; no tabs). Settings: {secs}. Panels: {pans}. Toolbar: Settings, Scan network, "
                f"Edit layout (show / hide / move panels and fields). Each machine card: Overrides, "
                f"Details, Restart, TOU limited tag. Link a machine card with [[card:<machine name>]].")
    if not compact:
        lines = ["Places that exist in Swarm Hub (use ONLY these names; link with the [[id]] token):"]
        lines += [f"[[{e['id']}]] {place_text(e['id'])}: {e['what']}" for e in ENTRIES]
    else:
        lines = ["Places that exist in Swarm Hub (ONLY these; [[id]] = link):"]
        heads = {"button": "Toolbar buttons", "card": "On each machine card", "panel": "Panels", "section": "Settings sections", "setting": "Settings"}
        for kind, head in heads.items():
            lines.append(head + ": " + "; ".join(f"[[{e['id']}]] {_short(e)}" for e in ENTRIES if e["kind"] == kind))
        for e in rel[:4]:
            lines.append(f"About [[{e['id']}]]: {e['what']}")
    lines.append("Machine cards: [[card:<exact machine name>]]. There are no tabs; nothing else exists.")
    return "\n".join(lines)


def _fmt(v: Any) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if v is None or v == "":
        return "–"
    return str(v)


def settings_snapshot(s: dict[str, Any], global_tuner: Optional[dict[str, Any]] = None) -> list[str]:
    """Current settings for the AI, no secrets: no URLs, tokens, chat ids, PINs, addresses or keys."""
    s = s or {}
    a = s.get("alerts") or {}
    hd = a.get("hashrate_drop") or {}
    sc = s.get("schedule") or {}
    out = ["Current settings (no secrets):"]
    wins = []
    for w in sc.get("windows") or []:
        if not isinstance(w, dict):
            continue
        dn = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        days = ",".join(dn[int(d)] for d in (w.get("days") or []) if str(d).isdigit() and 0 <= int(d) < 7)
        cap = []
        if w.get("axe_max_freq_mhz") not in (None, ""):
            cap.append(f"Axe freq cap {w['axe_max_freq_mhz']} MHz")
        if w.get("bos_power_target_w") not in (None, ""):
            cap.append(f"S19 power target {w['bos_power_target_w']} W")
        devs = ", ".join(str(x) for x in (w.get("devices") or [])) or "all machines"
        wins.append(f"'{w.get('name')}' {'on' if w.get('enabled', True) else 'off'} {days} {w.get('start')}-{w.get('end')} "
                    f"({'; '.join(cap) or 'no cap'}; machines: {devs})")
    out.append(f"- Time-of-Use Schedule: {_fmt(sc.get('enabled'))}; Pause hashrate-drop alerts during TOU: {_fmt(sc.get('pause_hashrate_alerts', False))}; "
               f"windows: {'; '.join(wins) if wins else 'none'}")
    out.append(f"- Alerts: offline {_fmt((a.get('offline') or {}).get('enabled'))} after {_fmt((a.get('offline') or {}).get('minutes'))} min; "
               f"hashrate drop {_fmt(hd.get('enabled'))} at {_fmt(hd.get('drop_pct'))}% vs {_fmt(hd.get('baseline_min'))} min baseline, "
               f"sustained {_fmt(hd.get('sustain_min'))} min, TOU settle/ramp grace {_fmt(hd.get('tou_grace_min'))} min; "
               f"fallback pool {_fmt((a.get('fallback_pool') or {}).get('enabled'))}; no shares {_fmt((a.get('no_shares') or {}).get('enabled'))} "
               f"after {_fmt((a.get('no_shares') or {}).get('minutes'))} min; pool rejects {_fmt((a.get('pool_rejects') or {}).get('enabled'))} at "
               f"{_fmt((a.get('pool_rejects') or {}).get('pct'))}%; repeat every {_fmt(a.get('cooldown_min'))} min")
    q = s.get("quiet") or {}
    out.append(f"- Quiet Mode: {_fmt(q.get('enabled'))} ({len(q.get('windows') or [])} window(s))")
    if global_tuner:
        g = global_tuner
        out.append(f"- Global Caps & Targets: Max Freq Cap {_fmt(g.get('max_freq'))} MHz, voltage {_fmt(g.get('min_voltage_mv'))}-{_fmt(g.get('max_voltage_mv'))} mV, "
                   f"ASIC target {_fmt(g.get('asic_target_c'))} °C / emergency {_fmt(g.get('asic_max_c'))} °C, VR target {_fmt(g.get('vr_target_c'))} °C / "
                   f"emergency {_fmt(g.get('vr_max_c'))} °C, error max {_fmt(g.get('error_high_pct'))}%; the tuner steps up at most once every 60 s")
    feats = []
    for label, val in (("webhooks", (s.get("webhooks") or {}).get("enabled")), ("desktop notification", (s.get("notifications") or {}).get("desktop_toast")),
                       ("block watch", (s.get("block") or {}).get("enabled")), ("pool feed", (s.get("block") or {}).get("pool_feed")),
                       ("pool user stats", (s.get("userstats") or {}).get("enabled")), ("node monitoring", (s.get("nodes") or {}).get("enabled")),
                       ("maintenance restarts", ((s.get("restarts") or {}).get("weekly") or {}).get("enabled") or ((s.get("restarts") or {}).get("hung") or {}).get("enabled")),
                       ("chip health", (s.get("chip_health") or {}).get("enabled")), ("faults", (s.get("faults") or {}).get("enabled")),
                       ("remote access", (s.get("lan") or {}).get("enabled")), ("live updates", (s.get("updates") or {}).get("enabled")),
                       ("This PC", (s.get("hostpc") or {}).get("enabled")), ("daily report", ((s.get("ai") or {}).get("report") or {}).get("enabled")),
                       ("AI suggestion cards", (s.get("ai") or {}).get("suggestions"))):
        feats.append(f"{label} {_fmt(bool(val))}")
    out.append("- Features: " + ", ".join(feats))
    p = s.get("power") or {}
    out.append(f"- Power cost: {_fmt(p.get('rate_per_kwh'))} {p.get('currency') or ''}/kWh")
    return out
