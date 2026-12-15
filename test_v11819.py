"""v1.18.1.9 tests: collapse / expand for every dashboard panel.
One saved flag per panel (layout.panels[key].collapsed) for the header chevron, the title click, the editor's
"Collapsed" tick box and Collapse all / Expand all; stored in the settings with the browser copy as a fallback;
collapsed panels stay in the page (keep updating); reset expands everything; the AI UI map knows the controls.
Synthetic machine names and values only."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parent

import nk_extras
import nk_layout as L
import nk_layout_ui
import nk_uimap

T0 = 1_800_000_000.0


def page() -> str:
    from dashboard import DASHBOARD_HTML
    return DASHBOARD_HTML


class CollapseUiTests(unittest.TestCase):
    def test_version_is_1_18_1_9(self):
        import autotune
        self.assertEqual(autotune.PROGRAM_VERSION, "1.19.1")
        self.assertEqual((_ROOT / "VERSION").read_text().strip(), "1.19.1")

    def test_chevron_button_is_accessible(self):
        js = nk_layout_ui.NKL_JS
        self.assertIn('aria-expanded="${collapsed ? "false" : "true"}"', js)
        self.assertIn('aria-controls="${p.dom}"', js)
        self.assertIn('aria-label="${collapsed ? "Expand" : "Collapse"} ${esc(p.label)}"', js)
        self.assertIn('class="nkl-col-btn" type="button"', js)  # a real button: Enter / Space work
        self.assertIn('btn.setAttribute("aria-expanded", collapsed ? "false" : "true")', js)

    def test_every_registered_panel_gets_the_toggle(self):
        js = nk_layout_ui.NKL_JS
        apply_fn = js[js.index("function nklApply()"):]
        self.assertIn("nklEnsureCollapse(p, el);", apply_fn)
        self.assertEqual(len(L.PANEL_KEYS), 18)
        # panels without a header of their own get a generated one
        self.assertIn('head.className = "nkl-chead"', js)

    def test_title_click_toggles_but_not_other_controls(self):
        js = nk_layout_ui.NKL_JS
        self.assertIn('if (ev.target.closest("button, a, input, select, textarea, label")) return; nklToggleCollapsed(p.key);', js)

    def test_one_saved_flag_and_no_session_only_override(self):
        js = nk_layout_ui.NKL_JS
        self.assertNotIn("NKL.expanded", js)
        self.assertNotIn("nk-lay-stub", nk_layout_ui.NKL_CSS)
        self.assertNotIn("nk-lay-stub", page())
        self.assertIn("L.panels[k].collapsed = v;", js)
        self.assertIn("nklCommit(", js[js.index("function nklToggleCollapsed"):js.index("function nklCollapseAll")])
        self.assertIn("<span>Collapsed</span>", js)
        self.assertNotIn("Start collapsed", js)

    def test_collapse_all_and_expand_all_in_toolbar_and_editor(self):
        h = page()
        self.assertRegex(h, r'<button class="toggle" id="nklCollapseAllBtn" type="button" onclick="nklCollapseAll\(true\)"')
        self.assertRegex(h, r'<button class="toggle" id="nklExpandAllBtn" type="button" onclick="nklCollapseAll\(false\)"')
        self.assertLess(h.index('id="nklCollapseAllBtn"'), h.index('id="nklEditBtn"'))
        js = nk_layout_ui.NKL_JS
        self.assertIn('id="nklCollapseAll"', js)
        self.assertIn('id="nklExpandAll"', js)
        fn = js[js.index("function nklCollapseAll"):js.index("function nklApply()")]
        self.assertIn("for (const p of nklReg()) L.panels[p.key].collapsed = !!v;", fn)
        self.assertIn("nklCommit(", fn)

    def test_collapsed_keeps_the_panel_in_the_page(self):
        js = nk_layout_ui.NKL_JS
        ens = js[js.index("function nklEnsureCollapse"):js.index("function nklToggleCollapsed")]
        self.assertNotIn(".hidden =", ens)
        self.assertNotIn("removeChild", ens)
        self.assertNotIn("remove()", ens)
        css = nk_layout_ui.NKL_CSS
        # only the body children are hidden, by a class on the panel
        self.assertIn(".nk-lay-pnl.nkl-collapsed > *:not(.nkl-chead):not(.nk-panel-head):not(.bar):not(h2){display:none!important}", css)
        apply_fn = js[js.index("function nklApply()"):]
        self.assertIn('el.classList.toggle("nk-lay-off", !edit && off);', apply_fn)  # collapsed is not "hidden"

    def test_switched_off_bars_stay_hidden(self):
        css = nk_layout_ui.NKL_CSS
        self.assertIn("#nkNetBar[hidden],#nkTouBar[hidden]{display:none!important}", css)
        self.assertNotRegex(css, r"#nkTouBar\.nkl-genhead\.nkl-collapsed\{")

    def test_one_style_block(self):
        h = page()
        self.assertEqual(h.count("<style>"), 1)
        self.assertEqual(h.count("</style>"), 1)


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make_hub(self):
        import autotune
        import miner_hearth
        from dashboard import SharedState
        ud = self.dir / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True, exist_ok=True)
        if not ud.exists():
            ud.write_text(json.dumps({"schema": 3, "devices": [{"name": "Gamma-1", "ip": "192.0.2.21", "type": "gamma"}]}))
        cfg = self.dir / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(self.dir / "run"), "state_file": str(self.dir / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        g = autotune.parse_config(autotune.load_raw_config(cfg), self.dir, config_path=cfg, use_userdata=True)
        shared = SharedState([x.name for x in g.devices], g.state_file)
        tuner = autotune.Tuner(g, shared=shared, clock=lambda: T0, sleeper=lambda _s: None)
        shared.attach_tuner(tuner)
        hub = miner_hearth.attach_feature_hub(tuner, shared, start=False)
        hub.clock = lambda: T0
        return hub

    def test_collapsed_state_survives_a_restart(self):
        hub = self.make_hub()
        panels = {k: {"hidden": False, "width": "full", "collapsed": k in ("fleet_health", "cards", "logs")} for k in L.PANEL_KEYS}
        hub.update_settings({"layout": {"panels": panels}})
        hub2 = self.make_hub()
        lay = hub2.settings.get()["layout"]
        self.assertEqual(sorted(k for k, v in lay["panels"].items() if v["collapsed"]), ["cards", "fleet_health", "logs"])

    def test_collapse_all_then_reset_expands_everything(self):
        hub = self.make_hub()
        hub.update_settings({"layout": {"panels": {k: {"collapsed": True} for k in L.PANEL_KEYS}}})
        self.assertTrue(all(v["collapsed"] for v in hub.settings.get()["layout"]["panels"].values()))
        st, _b, _ct = hub.handle("POST", "/api/nk/reset-layout", "", b"{}", False)
        self.assertEqual(st, 200)
        self.assertFalse(any(v["collapsed"] for v in hub.settings.get()["layout"]["panels"].values()))

    def test_browser_fallback_still_present(self):
        js = nk_layout_ui.NKL_JS
        self.assertIn('const NKL_LS = "nk_layout_v1";', js)
        self.assertIn("if (ls && ls.dirty && ls.layout)", js)


class UiMapTests(unittest.TestCase):
    def test_ai_map_lists_the_collapse_controls(self):
        h = page()
        for eid, anchor in (("btn.collapseall", "nklCollapseAllBtn"), ("btn.expandall", "nklExpandAllBtn")):
            e = nk_uimap.BY_ID[eid]
            self.assertEqual(e["anchor"], anchor)
            self.assertIn(f'id="{anchor}"', h)
        self.assertIn("btn.panelcollapse", nk_uimap.BY_ID)
        self.assertIn("collapsed", nk_uimap.SETTING_DOCS["layout.panels"][1])
        self.assertNotIn("start collapsed", json.dumps(nk_uimap.ENTRIES).lower())

    def test_generated_map_is_current(self):
        import sys
        sys.path.insert(0, str((_ROOT / "tools").resolve()))
        import gen_uimap
        import nk_uimap_gen
        fresh = gen_uimap.render(gen_uimap.build(page()))
        self.assertEqual(fresh, Path(nk_uimap_gen.__file__).read_text(encoding="utf-8"))


class DocsTests(unittest.TestCase):
    def test_changelog_and_guide(self):
        cl = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("## v1.18.1.9 (2026-12-08, test build)", cl)
        self.assertLess(cl.index("## v1.19.0"), cl.index("## v1.18.1.8"))
        ug = (_ROOT / "docs/USER_GUIDE.md").read_text(encoding="utf-8")
        self.assertIn("### Collapse and expand panels (v1.18.1.9)", ug)
        self.assertNotIn("Start collapsed", ug)


if __name__ == "__main__":
    unittest.main()
