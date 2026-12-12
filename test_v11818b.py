"""v1.18.1.8 tests: the customizable dashboard layout (Edit layout): panel registry found from the real dashboard HTML,
defaults identical to the old page, normalization, persistence, backups, the AI map and the script's pure functions.
Synthetic machine names and values only."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

import nk_extras
import nk_layout as L
import nk_layout_ui
import nk_uimap

T0 = 1_800_000_000.0
ROOT = Path(__file__).resolve().parent

# The page order before v1.18.1.8's Edit layout: the 10 old sections, with the newer panels (which had no CSS order and so
# sat at the top) first, then the bars. The default layout must reproduce it exactly.
OLD_TEN = ["summary", "econ", "coins", "charts", "compare", "pools", "cards", "tuning_log", "fault_history", "logs"]


class _TopLevel(HTMLParser):
    """Direct children of <body> that have an id (tag, id, class)."""
    VOID = {"br", "img", "input", "hr", "meta", "link"}

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.top: list[tuple[str, str, str]] = []

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        if tag in self.VOID:
            return
        a = dict(attrs)
        if self.stack and self.stack[-1] == "body" and a.get("id"):
            self.top.append((tag, a["id"], a.get("class") or ""))
        self.stack.append(tag)

    def handle_endtag(self, tag):  # noqa: ANN001
        if tag in self.VOID:
            return
        while self.stack and self.stack[-1] != tag:
            self.stack.pop()
        if self.stack:
            self.stack.pop()


def top_level() -> list[tuple[str, str, str]]:
    from dashboard import DASHBOARD_HTML
    p = _TopLevel()
    p.feed(DASHBOARD_HTML[DASHBOARD_HTML.index("<body"):])
    return p.top


class RegistryTests(unittest.TestCase):
    def test_every_top_level_panel_in_the_page_is_registered_or_deliberately_fixed(self):
        ids = {i for _t, i, _c in top_level()}
        for tag, i, cls in top_level():
            self.assertTrue(i in L.PANEL_DOM_IDS or i in L.FIXED_DOM_IDS,
                            f"<{tag} id={i}> is a top-level element that is neither in nk_layout.PANELS nor in FIXED_DOM_IDS")
        for dom in L.PANEL_DOM_IDS:
            self.assertIn(dom, ids, f"registered panel {dom} is not in the dashboard")
        # panels the discovery found include the ones Mark named
        for key in ("ai", "fleet_health", "user_stats", "host_pc", "cards", "net_bar", "tou_bar"):
            self.assertIn(key, L.PANEL_KEYS)

    def test_keys_unique_and_fields_valid(self):
        self.assertEqual(len(set(L.PANEL_KEYS)), len(L.PANEL_KEYS))
        self.assertEqual(len(set(L.PANEL_DOM_IDS)), len(L.PANEL_DOM_IDS))
        for p in L.PANELS:
            keys = [k for k, _l in p["fields"]]
            self.assertEqual(len(set(keys)), len(keys), p["key"])
            for k, label in p["fields"]:
                self.assertRegex(k, L.SLUG_RX.pattern)
                self.assertTrue(label)

    def test_old_section_order_is_kept_inside_the_new_default(self):
        self.assertEqual([k for k in L.PANEL_KEYS if k in OLD_TEN], OLD_TEN)
        self.assertEqual(nk_extras.SECTION_KEYS, L.PANEL_KEYS)
        # the newer panels were above the network bar (order 0 vs 1) in the old page
        self.assertEqual(L.PANEL_KEYS[:7], ["nodes", "ai", "host_pc", "fleet_health", "user_stats", "net_bar", "tou_bar"])

    def test_script_finds_every_field_list_by_itself(self):
        js = nk_layout_ui.js()
        for p in L.PANELS:
            if p["fields"]:
                self.assertRegex(js, rf"\b{p['key']}: \(\) =>", f"no NKL_FIND entry for {p['key']}")
        self.assertIn('fields_from === "display_fields"', js)
        # every net bar field the registry lists is tagged by the renderer
        from dashboard import DASHBOARD_HTML
        for k, _l in L.PANEL_BY_KEY["net_bar"]["fields"]:
            self.assertIn(f'data-nkf="{k}"', DASHBOARD_HTML)

    def test_slug(self):
        self.assertEqual(L.slug("Est. earned (expected)"), "est_earned")
        self.assertEqual(L.slug("Solo odds per coin (your machines together)"), "solo_odds_per_coin")
        self.assertEqual(L.slug("J/TH"), "j_th")
        self.assertEqual(L.slug("Rej % 7d"), "rej_7d")


class NormalizeTests(unittest.TestCase):
    def test_default_is_the_plain_page(self):
        d = nk_extras.default_layout()
        self.assertEqual(nk_extras.normalize_layout(None), d)
        self.assertEqual(nk_extras.normalize_layout({}), d)
        for k, p in d["panels"].items():
            self.assertEqual(p, {"hidden": False, "width": "full", "collapsed": False}, k)
        self.assertTrue(all(v == [] for v in d["hidden_fields"].values()))
        self.assertEqual(d["sections"], L.PANEL_KEYS)

    def test_saved_layout_from_before_gets_new_panels_in_their_default_slot_visible(self):
        old = nk_extras.normalize_layout({"sections": ["cards", "summary", "econ", "coins", "charts", "compare", "pools", "tuning_log", "fault_history", "logs"]})
        sec = old["sections"]
        self.assertEqual(sorted(sec), sorted(L.PANEL_KEYS))
        self.assertEqual([k for k in sec if k in OLD_TEN], ["cards", "summary", "econ", "coins", "charts", "compare", "pools", "tuning_log", "fault_history", "logs"])
        self.assertEqual(sec[:5], ["nodes", "ai", "host_pc", "fleet_health", "user_stats"])
        self.assertFalse(any(p["hidden"] for p in old["panels"].values()))  # appended visible

    def test_unknown_and_bad_values_are_ignored(self):
        n = nk_extras.normalize_layout({
            "sections": ["ghost", "ai", "ai"],
            "panels": {"ghost": {"hidden": True}, "ai": {"hidden": True, "width": "huge", "collapsed": "yes"}, "cards": {"width": "half"}, "logs": "x"},
            "hidden_fields": {"ghost": ["a"], "compare": ["chip_temp", "chip_temp", "Bad Id!", 5, "x" * 80, "ok_1"], "cards": ["fans"], "fleet_health": "nope"}})
        self.assertNotIn("ghost", n["sections"])
        self.assertEqual(n["sections"].count("ai"), 1)
        self.assertEqual(n["panels"]["ai"], {"hidden": True, "width": "full", "collapsed": False})
        self.assertEqual(n["panels"]["cards"]["width"], "half")
        self.assertEqual(n["panels"]["logs"], {"hidden": False, "width": "full", "collapsed": False})
        self.assertNotIn("ghost", n["panels"])
        self.assertNotIn("ghost", n["hidden_fields"])
        self.assertEqual(n["hidden_fields"]["compare"], ["chip_temp", "5", "ok_1"])
        self.assertEqual(n["hidden_fields"]["fleet_health"], [])

    def test_hidden_field_list_is_capped(self):
        n = L.normalize_hidden_fields({"compare": [f"f{i}" for i in range(500)]})
        self.assertEqual(len(n["compare"]), L.MAX_HIDDEN_PER_PANEL)

    def test_no_secrets_in_a_layout(self):
        s = json.dumps(nk_extras.default_layout())
        for bad in ("token", "password", "pin", "key", "address"):
            self.assertNotIn(bad, s.lower().replace("keys", ""), bad)


class HubTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.hub, self.shared = self.make_hub(self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def make_hub(d: Path):
        import autotune
        import miner_hearth
        from dashboard import SharedState
        ud = d / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True, exist_ok=True)
        if not ud.exists():
            ud.write_text(json.dumps({"schema": 3, "devices": [{"name": "Gamma-1", "ip": "192.0.2.21", "type": "gamma"}]}))
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(d / "run"), "state_file": str(d / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        g = autotune.parse_config(autotune.load_raw_config(cfg), d, config_path=cfg, use_userdata=True)
        shared = SharedState([x.name for x in g.devices], g.state_file)
        tuner = autotune.Tuner(g, shared=shared, clock=lambda: T0, sleeper=lambda _s: None)
        shared.attach_tuner(tuner)
        hub = miner_hearth.attach_feature_hub(tuner, shared, start=False)
        hub.clock = lambda: T0
        return hub, shared

    def test_layout_survives_a_restart_and_only_changes_the_display(self):
        before = self.hub.settings.get()
        new = self.hub.update_settings({"layout": {
            "panels": {"ai": {"hidden": True, "width": "half", "collapsed": True}, "fleet_health": {"hidden": False, "width": "half", "collapsed": False}},
            "hidden_fields": {"compare": ["chip_temp"], "user_stats": ["unpaid"]}}})
        self.assertTrue(new["layout"]["panels"]["ai"]["hidden"])
        # nothing but the layout changed: the AI settings, alerts, schedule and tuner settings are as they were
        for sec in ("ai", "alerts", "schedule", "quiet", "restarts", "userstats", "ops", "webhooks"):
            self.assertEqual(new[sec], before[sec], sec)
        disk = json.loads((self.dir / "userdata" / "swarm_hub.json").read_text(encoding="utf-8"))
        self.assertEqual(disk["layout"]["panels"]["ai"], {"hidden": True, "width": "half", "collapsed": True})
        self.assertEqual(disk["layout"]["hidden_fields"]["compare"], ["chip_temp"])
        hub2, _sh2 = self.make_hub(self.dir)  # a restart (or an update that keeps userdata/)
        lay = hub2.settings.get()["layout"]
        self.assertEqual(lay["panels"]["fleet_health"]["width"], "half")
        self.assertEqual(lay["hidden_fields"]["user_stats"], ["unpaid"])
        self.assertEqual(lay["sections"], L.PANEL_KEYS)

    def test_a_patch_replaces_whole_keys_so_cleared_lists_stay_cleared(self):
        self.hub.update_settings({"layout": {"hidden_fields": {"compare": ["chip_temp", "uptime"]}}})
        n = self.hub.update_settings({"layout": {"hidden_fields": {"compare": []}}})
        self.assertEqual(n["layout"]["hidden_fields"]["compare"], [])
        n = self.hub.update_settings({"layout": {"sections": ["cards"] + [k for k in L.PANEL_KEYS if k != "cards"]}})
        self.assertEqual(n["layout"]["sections"][0], "cards")
        self.assertEqual(n["layout"]["panels"]["ai"], {"hidden": False, "width": "full", "collapsed": False})

    def test_payload_lists_the_panels_for_the_page(self):
        with self.shared.lock:
            devs = [dict(v) for v in self.shared.snapshots.values()]
        lk = self.hub.status_payload(devs)["layout_keys"]
        self.assertEqual([p["key"] for p in lk["panels"]], L.PANEL_KEYS)
        self.assertEqual(lk["sections"], L.PANEL_KEYS)
        self.assertIn("Fleet health", [p["label"] for p in lk["panels"]])

    def test_backup_carries_the_layout_and_restore_brings_it_back(self):
        self.hub.update_settings({"layout": {"panels": {"user_stats": {"hidden": True, "width": "half", "collapsed": True}},
                                             "hidden_fields": {"summary": ["hottest_vr"]}}})
        b = self.hub.make_backup(include_passwords=False)
        lay = b["app_settings"]["layout"]
        self.assertEqual(lay["panels"]["user_stats"], {"hidden": True, "width": "half", "collapsed": True})
        self.assertEqual(lay["hidden_fields"]["summary"], ["hottest_vr"])
        self.assertNotIn("password", json.dumps(lay).lower())
        # scheduled backups use the same call (include_passwords=False)
        import inspect
        import miner_hearth
        self.assertIn("make_backup(include_passwords=False)", inspect.getsource(miner_hearth))
        self.hub.update_settings({"layout": nk_extras.default_layout()})
        self.assertFalse(self.hub.settings.get()["layout"]["panels"]["user_stats"]["hidden"])
        ok, err, _s = self.hub.restore_backup(json.loads(json.dumps(b)))
        self.assertTrue(ok, err)
        self.assertTrue(self.hub.settings.get()["layout"]["panels"]["user_stats"]["hidden"])
        self.assertEqual(self.hub.settings.get()["layout"]["hidden_fields"]["summary"], ["hottest_vr"])

    def test_backup_restored_from_an_older_version_gets_the_default_layout(self):
        b = self.hub.make_backup()
        for k in ("panels", "hidden_fields"):
            b["app_settings"]["layout"].pop(k, None)
        ok, _e, _s = self.hub.restore_backup(b)
        self.assertTrue(ok)
        self.assertEqual(self.hub.settings.get()["layout"], nk_extras.default_layout())

    def test_reset_route_gives_the_default(self):
        self.hub.update_settings({"layout": {"panels": {"ai": {"hidden": True}}, "hidden_fields": {"pools": ["miner_ping"]}}})
        st, body, _ct = self.hub.handle("POST", "/api/nk/reset-layout", "", b"{}", False)
        self.assertEqual(st, 200)
        self.assertEqual(self.hub.settings.get()["layout"], nk_extras.default_layout())


class PageTests(unittest.TestCase):
    def test_one_style_block_and_the_edit_layout_controls(self):
        from dashboard import DASHBOARD_HTML as H
        self.assertEqual(H.count("<style>"), 1)  # a stray <style> wrapper once broke the coin bar CSS
        self.assertEqual(H.count("</style>"), 1)
        self.assertRegex(H, r'<button class="toggle" id="nklEditBtn" type="button" aria-pressed="false" aria-controls="nkLayEditor"')
        self.assertRegex(H, r'<section class="nk-panel nk-lay-editor" id="nkLayEditor" role="region" aria-label="Edit layout" hidden')
        self.assertIn("nklToggleEdit", H)
        self.assertIn("Reset to default layout", H)
        self.assertIn('aria-live="polite"', H)
        self.assertIn('aria-label="Move ${esc(p.label)} up"', H)  # buttons, so it works without drag and drop
        self.assertIn('key === "Escape"', H)

    def test_hiding_never_uses_the_hidden_attribute_or_touches_data(self):
        js = nk_layout_ui.NKL_JS
        apply_fn = js[js.index("function nklApply()"):js.index("/* ---- saving")]
        self.assertNotIn(".hidden =", apply_fn)
        self.assertNotIn("fetch(", apply_fn)
        self.assertNotIn("post(", apply_fn)
        self.assertIn("nk-lay-off", apply_fn)
        # the display switch is a class with display:none, applied to the panel element only
        self.assertIn(".nk-lay-off{display:none!important}", nk_layout_ui.NKL_CSS)

    def test_script_hook_runs_after_every_other_renderer(self):
        from dashboard import DASHBOARD_HTML as H
        self.assertLess(H.index("nk11818Render(data);"), H.index("nklRender(data);"))

    def test_stored_in_settings_with_a_browser_fallback(self):
        js = nk_layout_ui.NKL_JS
        self.assertIn('"/api/nk/settings"', js)
        self.assertIn("localStorage.setItem(NKL_LS", js)
        self.assertIn("nk_layout_v1", js)
        self.assertNotRegex(js, r"(?i)token|password|api[_-]?key")

    def test_settings_layout_box_points_to_the_editor(self):
        from dashboard import DASHBOARD_HTML as H
        self.assertIn("nklToggleEdit(true)", H)
        self.assertIn('id="nkSetLayout"', H)


class UiMapTests(unittest.TestCase):
    def test_ai_knows_where_edit_layout_is(self):
        e = nk_uimap.BY_ID["btn.editlayout"]
        self.assertEqual(e["anchor"], "nklEditBtn")
        self.assertEqual(e["where"], "top toolbar")
        from dashboard import DASHBOARD_HTML as H
        self.assertIn('id="nklEditBtn"', H)
        self.assertTrue(nk_uimap.is_known("Edit layout"))
        self.assertEqual(nk_uimap.find_unknown_ui("Click **Edit layout** in the top toolbar, then untick Fleet health."), [])
        self.assertIn("Edit layout", nk_uimap.map_text("", compact=True))
        self.assertIn("btn.editlayout", nk_uimap.map_text("how do I hide the AI helper panel?", compact=True))
        self.assertIn("layout.panels", nk_uimap.SETTING_DOCS)
        self.assertIn("layout.hidden_fields", nk_uimap.SETTING_DOCS)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class ScriptFunctionTests(unittest.TestCase):
    """The pure functions of the layout script (no DOM), run in node."""

    def run_js(self, expr: str):
        src = nk_layout_ui.NKL_PURE_JS + f"\nconsole.log(JSON.stringify({expr}));"
        r = subprocess.run(["node", "-e", src], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_slug_matches_python(self):
        for s in ["Est. earned (expected)", "Solo odds per coin (your machines together)", "J/TH", "Rej % 7d", "Break-even rate", "Hashrate", "CPU temperature", "Coin suggestions (Bitaxes)"]:
            self.assertEqual(self.run_js(f"nklSlug({json.dumps(s)})"), L.slug(s), s)

    def test_sequence_appends_new_panels_and_drops_unknown(self):
        self.assertEqual(self.run_js('nklSequence(["b","zzz","a","a"], ["a","b","c"])'), ["b", "a", "c"])
        self.assertEqual(self.run_js('nklOrders(["a","b"])'), {"a": 20, "b": 30})

    def test_move_skips_panels_that_are_not_on_screen(self):
        self.assertEqual(self.run_js('nklMoveBy(["a","b","c","d"], "d", -1, k => k !== "c")'), ["a", "d", "b", "c"])
        self.assertEqual(self.run_js('nklMoveBy(["a","b","c"], "c", -1, k => false)'), ["a", "c", "b"])
        self.assertEqual(self.run_js('nklMoveBy(["a","b"], "a", -1, k => true)'), ["a", "b"])
        self.assertEqual(self.run_js('nklMoveTo(["a","b","c"], "a", "c")'), ["b", "c", "a"])

    def test_clean_functions_match_the_server_rules(self):
        self.assertEqual(self.run_js('nklCleanPanels({a: {hidden: true, width: "huge", collapsed: 1}, x: {hidden: true}}, ["a","b"])'),
                         {"a": {"hidden": True, "width": "full", "collapsed": False}, "b": {"hidden": False, "width": "full", "collapsed": False}})
        self.assertEqual(self.run_js('nklCleanHidden({a: ["ok", "Bad!", "ok", 5], z: ["q"]}, ["a","b"])'), {"a": ["ok", "5"], "b": []})
        self.assertEqual(self.run_js('nklToggleIn(["a","b"], "a", false)'), ["b"])
        self.assertEqual(self.run_js('nklToggleIn(["a"], "b", true)'), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
