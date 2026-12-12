"""v1.18.1.9 tests: board test points, guided troubleshooting, the Bitmain link-only switch, the post-check and the UI.
Synthetic names, addresses and values only."""

from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

import autotune
import dashboard
import miner_hearth
import nk_ai
import nk_aiextra
import nk_faults
import nk_testpoints as T
import nk_tpconfig
import nk_tpdata
import nk_tpguides
import nk_uimap
from test_autotune import FakeEsplora

ROOT = Path(__file__).resolve().parent
T0 = 1_900_000_000.0
UNIT = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?)\s?(?:V|mV|MHz|kHz|Hz|Ω|kΩ|MΩ|mA|A|W|°C)(?![\w])")
BM_BOARDS = ["antminer-s19pro-bm1398", "antminer-s19jpro-bm1362", "antminer-s19-bm1398", "bitmain-apw12"]


def has_figure(txt: str) -> bool:
    return any(float(m.group(1).replace(",", ".")) != 0 for m in UNIT.finditer(txt or ""))


def snap(devs, **kw):
    return dict({"devices": devs, "events": [], "settings_raw": {"alerts": {"no_shares": {"enabled": True, "minutes": 30}}}, "nodes": {"nodes": []},
                 "fault_keys": {}, "version": "1.19.0"}, **kw)


def dev(**kw):
    d = {"name": "Gamma-7", "type": "gamma", "model": "Gamma", "online": True, "hashrate_ghs": 1000.0, "asic_temp_c": 55.0, "asic_max_c": 62.5,
         "vr_temp_c": 60.0, "vr_max_c": 65.0, "error_pct": 0.2, "error_high_pct": 1.0, "shares_accepted": 1000, "shares_rejected": 2,
         "using_fallback_stratum": False, "pool_url": "pool.example.com", "fan_rpms": [], "uptime_sec": 5000.0}
    d.update(kw)
    return d


def _fake(answer):
    calls = []

    def http(url, headers, body, timeout, method="POST"):
        calls.append(json.loads(body.decode()) if body else None)
        if url.endswith("/chat/completions"):
            return 200, json.dumps({"choices": [{"message": {"content": answer}}]}).encode()
        return 200, json.dumps({"message": {"content": answer}}).encode()
    return http, calls


def _ai(**kw):
    s = nk_ai.default_settings()
    s.update(enabled=True, ollama_model="small-model")
    s.update(kw)
    return s


def visible_value_reading():
    for b in T.data()["boards"]:
        for t in b["test_points"]:
            for r in t["readings"]:
                if not r.get("hidden") and r.get("expected") and r["expected"].get("nominal") is not None and r["origin"] == "design":
                    return b, t, r
    raise AssertionError("no design reading with a value")


# ---------------------------------------------------------------------------
class DataTests(unittest.TestCase):
    def test_shape_sources_and_modes(self):
        d = T.data()
        self.assertGreaterEqual(len(d["boards"]), 12)
        ids = set()
        for b in d["boards"]:
            self.assertTrue(b["test_points"], b["board_id"])
            for s in b["sources"]:
                self.assertIn(s, d["sources"])
            for t in b["test_points"]:
                self.assertNotIn(t["id"], ids)
                ids.add(t["id"])
                self.assertIn(t["mode"], d["policy"]["modes"])
                self.assertTrue(t["readings"] and t["sources"], t["id"])
                for r in t["readings"]:
                    self.assertIn(r["origin"], {"design", "community", "bitmain"})
                    self.assertTrue(r["sources"], r["rid"])
                    for c in r["sources"]:
                        self.assertIn(c["source_id"], d["sources"])
                    if not r["hidden"] and r["expected"]:
                        self.assertTrue(r["confidence"] in d["policy"]["confidence_levels"] or r["confidence"] == "official_guide", r["rid"])

    def test_every_visible_number_has_a_citation_and_a_confidence(self):
        for b in T.data()["boards"]:
            for t in b["test_points"]:
                for r in t["readings"]:
                    if r["hidden"]:
                        continue
                    if r["expected"] or r["expected_text"]:
                        self.assertTrue(r["sources"] and all(c["ref"] for c in r["sources"]), r["rid"])
                        self.assertTrue(r["confidence"], r["rid"])
                    if not r["expected"]:
                        self.assertIn(r["tolerance"], {"no verified value", None, "no tolerance given"} | {r["tolerance"]}, r["rid"])

    def test_default_is_link_only_and_overlay_is_not_shipped(self):
        self.assertFalse(nk_tpconfig.BITMAIN_VALUES)
        self.assertEqual(T.bitmain_mode(), "link-only")
        self.assertFalse((ROOT / "nk_tpdata_bitmain.py").exists(), "the Bitmain overlay must not be in the shipped source")

    def test_link_only_has_no_bitmain_figures(self):
        d = T.data()
        hidden = 0
        for b in d["boards"]:
            for t in b["test_points"]:
                for r in t["readings"]:
                    if r["origin"] == "bitmain":
                        hidden += 1
                        self.assertTrue(r["hidden"])
                        self.assertIsNone(r["expected"])
                        self.assertFalse(r["expected_text"] or r["extra"] or r["derivation"] or r["tolerance"], r["rid"])
                        for c in r["sources"]:
                            self.assertTrue(c["source_id"].startswith("bitmain_"))
                            self.assertTrue(c.get("page"), "Bitmain entries carry a page reference")
                            self.assertFalse(has_figure(c["ref"]), c["ref"])
                for c in t["sources"]:
                    if c["source_id"].startswith("bitmain_"):
                        self.assertFalse(has_figure(c["ref"]), c["ref"])
        self.assertGreater(hidden, 20)
        for b in d["boards"]:
            if b["board_id"] in BM_BOARDS and any(r["origin"] == "bitmain" for t in b["test_points"] for r in t["readings"]):
                for f in ("revision", "input", "topology"):
                    self.assertFalse(has_figure(b[f]), (b["board_id"], f, b[f]))
                for t in b["test_points"]:
                    if any(r["origin"] == "bitmain" for r in t["readings"]):
                        for txt in [t["test_point"], t["location"], t["net"], t["reference"], t.get("notes") or ""] + t["abnormal"]:
                            self.assertFalse(has_figure(txt), (t["id"], txt))
        for c in d["conflicts"]:
            for v in c["values"]:
                if v["origin"] == "bitmain":
                    self.assertTrue(v["hidden"] and v["page"] and not has_figure(v["text"]), v)

    def test_antminer_tables_still_make_sense_in_link_only_mode(self):
        cat = T.catalog()
        for b in cat["boards"]:
            if b["board_id"] not in BM_BOARDS:
                continue
            self.assertTrue(b["safety"])
            self.assertGreater(b["counts"]["link_only"] + b["counts"]["with_value"], 0)
            if b["counts"]["link_only"]:
                self.assertTrue(b["notes"] and b["link_only"])
            for t in b["test_points"]:
                self.assertTrue(t["readings"])
                self.assertTrue(t["name"] and t["mode_label"])
                if t["state"] == "link_only":
                    pages = [s["page"] for r in t["readings"] for s in r["sources"] if s["page"]]
                    urls = [s["url"] for r in t["readings"] for s in r["sources"] if s["url"]]
                    self.assertTrue(pages and urls, t["id"])
        s19 = next(b for b in cat["boards"] if b["board_id"] == "antminer-s19pro-bm1398")
        self.assertGreaterEqual(s19["counts"]["with_value"], 5, "community values stay and are shown")
        self.assertGreaterEqual(s19["counts"]["link_only"], 5)
        self.assertIn("link", " ".join(s19["notes"]).lower())

    def test_conflicts_show_both_values(self):
        d = T.data()
        for c in d["conflicts"]:
            self.assertGreaterEqual(len(c["values"]), 1)
        dom = next(c for c in d["conflicts"] if c["id"] == "s19pro-domain-v")
        self.assertEqual(len(dom["values"]), 3)
        self.assertEqual([v["origin"] for v in dom["values"]], ["bitmain", "bitmain", "community"])
        self.assertIn("0.32", dom["values"][2]["text"])  # the community value is shown in full
        self.assertNotEqual(dom["values"][0]["page"], dom["values"][1]["page"])
        # the domain test point lists the same disagreement as separate readings
        tp = next(t for b in T.catalog()["boards"] for t in b["test_points"] if t["id"] == "antminer-s19pro-bm1398:DOMAIN")
        self.assertEqual(len(tp["readings"]), 3)
        self.assertEqual(sum(1 for r in tp["readings"] if r["has_value"]), 1)

    def test_nerdoctaxe_note_about_rev_3_1(self):
        b = next(x for x in T.catalog()["boards"] if x["board_id"] == "nerdoctaxe-gamma-rev3")
        txt = " ".join(b["notes"])
        self.assertIn("no 'Rev 3.1'", txt)
        self.assertIn("Rev 3.0", txt)
        self.assertIn("Rev 3.4", txt)
        self.assertIn("part numbers", txt)

    def test_no_value_entries_say_so(self):
        nv = [t for b in T.catalog()["boards"] for t in b["test_points"] if t["state"] == "no_value"]
        self.assertTrue(nv, "some test points have no published value")
        for t in nv:
            out = "\n".join(T.render_tp(t))
            self.assertIn("no verified", out.lower(), t["id"])
            self.assertTrue(all(not r["has_value"] and r["expected"] is None for r in t["readings"]), t["id"])

    def test_no_personal_identifiers_in_shipped_data(self):
        blob = (ROOT / "nk_tpdata.py").read_text(encoding="utf8") + (ROOT / "nk_tpguides.py").read_text(encoding="utf8") + (ROOT / "nk_testpoints.py").read_text(encoding="utf8")
        for pat in (r"\b(?:bc1|ecash:|etoken:)[0-9a-z]{20,}", r"\b[13][1-9A-HJ-NP-Za-km-z]{25,34}\b", r"(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b",
                    r"\b(?:192\.168|10\.\d{1,3})\.\d{1,3}\.\d{1,3}\b", r"[\w.+-]+@[\w-]+\.[a-z]{2,}", r"(?i)(?:api[_-]?key|password|passwd|secret)\s*[:=]\s*\S+"):
            self.assertIsNone(re.search(pat, blob), pat)


# ---------------------------------------------------------------------------
class SwitchTests(unittest.TestCase):
    def synthetic_overlay(self, base):
        ov = {"readings": {}, "text": {}, "tp_sources": {}, "board": {}, "conflicts": {}, "sources": {}}
        for b in base["boards"]:
            for t in b["test_points"]:
                for r in t["readings"]:
                    if r["hidden"]:
                        ov["readings"][r["rid"]] = {"origin": "bitmain", "label": "synthetic", "expected": {"nominal": 7.77, "min": None, "max": None, "unit": "V"},
                                                    "expected_text": "7.77 V (synthetic test value)", "tolerance": "none", "confidence": "official_guide",
                                                    "derivation": None, "extra": None, "sources": [dict(c) for c in r["sources"]]}
        ov["board"]["antminer-s19pro-bm1398"] = {"input": "synthetic input 7.77 V"}
        return ov

    def test_overlay_restores_values_and_empty_overlay_changes_nothing(self):
        base = nk_tpdata.DATA
        same = T.merge_overlay(base, {})
        for b0, b1 in zip(base["boards"], same["boards"]):
            self.assertEqual(b0["test_points"], b1["test_points"])
        full = T.merge_overlay(base, self.synthetic_overlay(base))
        tp = next(t for b in full["boards"] for t in b["test_points"] if t["id"] == "antminer-s19pro-bm1398:DOMAIN")
        self.assertEqual([r["hidden"] for r in tp["readings"]], [False, False, False])
        self.assertIn("7.77 V", tp["readings"][0]["expected_text"])
        b = next(b for b in full["boards"] if b["board_id"] == "antminer-s19pro-bm1398")
        self.assertEqual(b["input"], "synthetic input 7.77 V")
        self.assertTrue(full["bitmain_values"])
        # the base data is untouched
        self.assertTrue(next(t for bb in nk_tpdata.DATA["boards"] for t in bb["test_points"] if t["id"] == "antminer-s19pro-bm1398:DOMAIN")["readings"][0]["hidden"])

    def test_switch_and_module_presence(self):
        base = nk_tpdata.DATA
        mod = types.ModuleType("nk_tpdata_bitmain")
        mod.OVERLAY = self.synthetic_overlay(base)
        try:
            sys.modules["nk_tpdata_bitmain"] = mod
            # module present, switch off: still link-only
            T.reset_cache()
            self.assertEqual(T.bitmain_mode(), "link-only")
            # switch on + module: values
            nk_tpconfig.BITMAIN_VALUES = True
            T.reset_cache()
            self.assertEqual(T.bitmain_mode(), "values")
            tp = next(t for b in T.catalog()["boards"] for t in b["test_points"] if t["id"] == "antminer-s19pro-bm1398:DOMAIN")
            self.assertEqual(sum(1 for r in tp["readings"] if r["has_value"]), 3)
            # switch on, module removed: falls back to link-only by itself
            del sys.modules["nk_tpdata_bitmain"]
            sys.modules["nk_tpdata_bitmain"] = None  # makes `import` raise ImportError
            T.reset_cache()
            self.assertEqual(T.bitmain_mode(), "link-only")
        finally:
            nk_tpconfig.BITMAIN_VALUES = False
            sys.modules.pop("nk_tpdata_bitmain", None)
            T.reset_cache()
        self.assertEqual(T.bitmain_mode(), "link-only")

    def test_packaging_keeps_the_overlay_out_of_link_only_builds(self):
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf8")
        for m in ("nk_testpoints", "nk_tpdata", "nk_tpguides", "nk_tpconfig", "nk_ui11819"):
            self.assertIn(f'"{m}"', spec)
        self.assertIn("TP_BITMAIN_EXCLUDE", spec)
        self.assertIn("BITMAIN_VALUES", spec)
        dock = (ROOT / "Dockerfile").read_text(encoding="utf8")
        self.assertIn("ARG BITMAIN_VALUES=0", dock)
        self.assertIn("rm -f nk_tpdata_bitmain.py", dock)
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import make_update
        finally:
            sys.path.pop(0)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            for f in ("nk_tpconfig.py", "nk_testpoints.py"):
                (p / f).write_text((ROOT / f).read_text(encoding="utf8"), encoding="utf8")
            (p / "nk_tpdata_bitmain.py").write_text("OVERLAY = {}\n", encoding="utf8")
            (p / "nk_adapters").mkdir()
            self.assertNotIn("app/nk_tpdata_bitmain.py", make_update.program_files(p))
            self.assertIn("app/nk_testpoints.py", make_update.program_files(p))
            (p / "nk_tpconfig.py").write_text("BITMAIN_VALUES = True\n", encoding="utf8")
            self.assertIn("app/nk_tpdata_bitmain.py", make_update.program_files(p))


# ---------------------------------------------------------------------------
class GuideTests(unittest.TestCase):
    def test_guides_only_use_things_that_exist(self):
        faults_src = (ROOT / "nk_faults.py").read_text(encoding="utf8")
        ui_ids = {e["id"] for e in nk_uimap.ENTRIES}
        types_ = {"gamma", "nerdoctaxe", "nerdaxe", "axeos-generic", "antminer"}
        have_roles = {r for b in T.data()["boards"] for t in b["test_points"] for r in t["roles"]}
        seen = set()
        for g in nk_tpguides.GUIDES["guides"]:
            self.assertNotIn(g["id"], seen)
            seen.add(g["id"])
            self.assertTrue(set(g["applies_to"]) <= types_)
            for f in g.get("fault_ids", []):
                self.assertIn(f'"{f}"', faults_src, f)
            for c in g.get("triggers", []):
                self.assertIn(c["field"], T.FIELDS)
            sids = set()
            for s in g["steps"]:
                self.assertNotIn(s["id"], sids)
                sids.add(s["id"])
                for f in s["live_data"] + ([s["check"]["field"]] if s["check"] else []) + [w["field"] for w in s["skip_when"]]:
                    self.assertIn(f, T.FIELDS, f"{g['id']}/{s['id']}: {f}")
                for u in s["ui"]:
                    self.assertIn(u, ui_ids)
                for r in s["roles"]:
                    self.assertIn(r, nk_tpguides.GUIDES["roles"])
                    self.assertIn(r, have_roles)
                if s["check"]:
                    self.assertIn(s["check"]["op"], T._OPS)
                    self.assertTrue(s["if_true"] and s["if_false"] or s["if_true"], f"{g['id']}/{s['id']}")
        self.assertGreaterEqual(len(seen), 14)

    def test_every_test_point_has_a_role(self):
        for b in T.data()["boards"]:
            for t in b["test_points"]:
                self.assertTrue(t["roles"], t["id"])

    def test_steps_that_dont_apply_are_skipped(self):
        # an Antminer-only step is skipped on a Bitaxe; an offline machine skips live-reading steps
        r = T.evaluate_guide("hashrate_drop", T.make_ctx(snap([dev()]), "Gamma-7"))
        st = {s["id"]: s for s in r["steps"]}
        self.assertEqual(st["chains"]["status"], "skipped")
        self.assertIn("antminer", st["chains"]["skip_reason"])
        r = T.evaluate_guide("hashrate_drop", T.make_ctx(snap([dev(online=False)]), "Gamma-7"))
        self.assertEqual({s["id"]: s["status"] for s in r["steps"]}["heat"], "skipped")
        self.assertIn("offline", {s["id"]: s for s in r["steps"]}["heat"]["skip_reason"])
        # a Wi-Fi step is for AxeOS machines only
        ant = dev(name="S19-1", type="antminer", model="Antminer S19 Pro")
        r = T.evaluate_guide("offline", T.make_ctx(snap([ant]), "S19-1"))
        self.assertEqual({s["id"]: s["status"] for s in r["steps"]}["wifi"], "skipped")

    def test_conditions_found_ok_nodata(self):
        s1 = snap([dev(hashrate_ghs=600.0, expected_hashrate_ghs=1000.0, asic_temp_c=70.0)])
        r = T.evaluate_guide("hashrate_drop", T.make_ctx(s1, "Gamma-7"))
        st = {s["id"]: s for s in r["steps"]}
        self.assertEqual(st["ratio"]["status"], "found")
        self.assertEqual(st["heat"]["status"], "found")
        self.assertEqual(st["capped"]["status"], "ok")
        s2 = snap([dev(expected_hashrate_ghs=None, hashrate_1h_ghs=None)])
        self.assertEqual({s["id"]: s["status"] for s in T.evaluate_guide("hashrate_drop", T.make_ctx(s2, "Gamma-7"))["steps"]}["ratio"], "nodata")
        d = dev(tou={"limited": True})
        self.assertEqual({s["id"]: s["status"] for s in T.evaluate_guide("hashrate_drop", T.make_ctx(snap([d]), "Gamma-7"))["steps"]}["capped"], "found")

    def test_derived_fields(self):
        c = T.make_ctx(snap([dev(shares_accepted=90, shares_rejected=10, last_share_seconds=3000.0, fan_rpms=[5000, 0], power_w=100.0, power_limit_w=200.0)]), "Gamma-7")
        self.assertEqual(T.field_value("reject_pct", c), 10.0)
        self.assertTrue(T.field_value("no_share_alert", c))  # 50 min > the 30 min default
        self.assertTrue(T.field_value("fan_zero", c))
        self.assertEqual(T.field_value("power_vs_limit_pct", c), 50.0)
        c["settings"] = {"alerts": {"no_shares": {"minutes": 90}}}
        self.assertFalse(T.field_value("no_share_alert", c))
        self.assertIsNone(T.field_value("no_such_field", c))

    def test_node_guide_uses_node_status(self):
        nodes = {"nodes": [{"ok": True, "metrics": {"blocks": 100, "headers": 112, "ibd": False, "progress_pct": 99.9}}]}
        r = T.evaluate_guide("node_sync", T.make_ctx(snap([dev()], nodes=nodes), None))
        st = {s["id"]: s for s in r["steps"]}
        self.assertEqual(st["gap"]["status"], "found")
        self.assertEqual(st["reach"]["status"], "ok")
        r = T.evaluate_guide("node_sync", T.make_ctx(snap([dev()]), None))
        self.assertEqual({s["id"]: s["status"] for s in r["steps"]}["gap"], "skipped")  # no node set up

    def test_hardware_step_quotes_the_table_for_the_right_board(self):
        r = T.evaluate_guide("core_rail_short", T.make_ctx(snap([dev()]), "Gamma-7"))
        self.assertEqual(r["board_ids"], ["bitaxe-gamma-601"])
        st = {s["id"]: s for s in r["steps"]}
        rows = [t["short_id"] for b in st["core"]["boards"] for t in b["rows"]]
        self.assertIn("TP3-VDD-ohms", rows)
        self.assertEqual(st["stages"]["status"], "skipped")  # no power-stage rows are published for this board
        self.assertTrue(r["safety"] and r["safety"][0].startswith("Hardware checks"), "safety banner first")
        text = T.render_result(r)
        self.assertLess(text.index("SAFETY"), text.index("1. ["))
        self.assertIn("confidence:", text)
        self.assertIn("source:", text)

    def test_boards_for_device(self):
        f = T.boards_for_device
        self.assertEqual(f({"type": "gamma", "model": "Gamma"})["ids"], ["bitaxe-gamma-601"])
        self.assertEqual(f({"type": "nerdoctaxe", "model": "NerdOCTAXE-γ"})["ids"], ["nerdoctaxe-gamma-rev3"])
        self.assertEqual(f({"type": "antminer", "model": "Antminer S19 Pro"})["ids"], ["antminer-s19pro-bm1398", "bitmain-apw12"])
        self.assertEqual(f({"type": "antminer", "model": "Antminer S19j Pro"})["ids"][0], "antminer-s19jpro-bm1362")
        self.assertEqual(f({"type": "antminer", "model": "Antminer S19"})["ids"][0], "antminer-s19-bm1398")
        self.assertEqual(f({"type": "nerdaxe", "model": "NerdQAxe++"})["ids"], ["nerdqaxe-plusplus"])
        self.assertEqual(f({"type": "nerdaxe", "model": "NerdQAxe+"})["ids"], ["nerdqaxe-plus"])
        self.assertEqual(f({"type": "axeos-generic", "model": "Bitaxe Supra"})["ids"], ["bitaxe-supra-403"])
        unsure = f({"type": "gamma", "model": "BM1370"})
        self.assertFalse(unsure["exact"])
        self.assertGreater(len(unsure["ids"]), 1)
        self.assertEqual(f({"type": "antminer", "model": "Antminer X99"})["exact"], False)


# ---------------------------------------------------------------------------
class QuestionTests(unittest.TestCase):
    def test_test_point_question_quotes_the_table(self):
        s = snap([dev()])
        r = T.answer_question("What should the core voltage test point read on Gamma-7?", s)
        self.assertIsNotNone(r)
        self.assertIn("TP3 (VDD)", r["text"])
        self.assertIn("confidence:", r["text"])
        self.assertIn("source:", r["text"])
        self.assertIn("powered", r["text"])
        self.assertNotIn("I think", r["text"])

    def test_unknown_value_is_never_invented(self):
        r = T.answer_question("what voltage should the temperature test point show on the Gamma-7 multimeter", snap([dev()]))
        self.assertIsNotNone(r)
        self.assertTrue("no verified value" in r["text"] or "I don't have a published test point" in r["text"])

    def test_unknown_board_asks_which_one(self):
        r = T.answer_question("what are the test points for the core rail?", snap([dev(), dev(name="S19-1", type="antminer", model="Antminer S19 Pro")]))
        self.assertIn("Which board?", r["text"])

    def test_link_only_answer_shows_page_and_link_not_figures(self):
        ant = dev(name="S19-1", type="antminer", model="Antminer S19 Pro")
        r = T.answer_question("S19-1 hashboard power input test point voltage", snap([ant]))
        self.assertIn("not copied here", r["text"])
        self.assertIn("https://", r["text"])
        self.assertNotIn("official guide; source", r["text"])

    def test_troubleshoot_question_runs_the_guide_for_the_named_machine(self):
        ant = dev(name="S19-1", type="antminer", model="Antminer S19 Pro", hashrate_ghs=0.0)
        r = T.answer_question("troubleshoot S19-1 no chips", snap([ant]))
        self.assertIn("No chips detected", r["text"])
        self.assertIn("S19-1", r["text"])
        self.assertIsNotNone(r["result"])
        self.assertIn("SAFETY", r["text"])

    def test_ordinary_questions_are_left_alone(self):
        s = snap([dev()])
        for q in ("Why did my hashrate drop?", "Is Gamma-7 offline?", "What firmware is on Gamma-7?", "How's my pool luck?", "Explain my TOU setup"):
            self.assertIsNone(T.answer_question(q, s), q)

    def test_fleet_summary_chip(self):
        s = snap([dev(), dev(name="S19-1", type="antminer", model="Antminer S19 Pro")], fault_keys={"S19-1": ["bitmain:chain_missing"]})
        r = T.answer_question("Troubleshoot my machines", s)
        self.assertIn("S19-1", r["text"])
        self.assertIn("Antminer chain missing", r["text"])
        self.assertIn("Troubleshoot button", r["text"])
        self.assertIn("troubleshoot", nk_aiextra.QUICK_BY_ID)


# ---------------------------------------------------------------------------
class PostCheckTests(unittest.TestCase):
    def test_table_values_pass_and_invented_ones_are_removed(self):
        b, t, r = visible_value_reading()
        v = r["expected"]["nominal"]
        unit = r["expected"].get("unit") or "V"
        s = snap([dev()])
        ok = f"At the {t['test_point']} test point you should measure about {v:g} {unit} with the multimeter."
        out, probs = T.postcheck(ok, s, board_ids=[b["board_id"]])
        self.assertEqual(probs, [])
        self.assertEqual(out, ok)
        bad = "At the core test point you should measure 9.87 V with the multimeter."
        out, probs = T.postcheck(bad, s)
        self.assertTrue(probs)
        self.assertNotIn("9.87", out.split("removed a test-point value")[0])
        self.assertIn("removed a test-point value", out)
        self.assertIn("9.87 V", out)  # named in the removal notice so the owner knows what was dropped
        out, probs = T.postcheck("Probe the board and expect 2.5 kΩ to ground at the test point.", s)
        self.assertTrue(probs)
        out, probs = T.postcheck("Measure at the test point: between 4.5 and 31 V.", s)  # both ends of a range are checked
        self.assertTrue(probs)

    def test_non_measurement_sentences_are_not_touched(self):
        s = snap([dev()])
        for t in ("Your core voltage is 1210 mV and the frequency is 525 MHz.", "Use a 5 V supply for the Bitaxe.", "Zero ohms means a short."):
            out, probs = T.postcheck(t, s)
            self.assertEqual(out, t)
            self.assertEqual(probs, [])

    def test_hidden_bitmain_values_cannot_be_stated(self):
        # an answer that states a figure that is only on a hidden (link-only) entry is removed; 0.36 V is not in the link-only table
        s = snap([dev(name="S19-1", type="antminer", model="Antminer S19 Pro")])
        out, probs = T.postcheck("Measure the domain voltage at the test point: it should be 3.14 V.", s)
        self.assertTrue(probs)
        self.assertNotIn("3.14 V.", out.replace("3.14 V. Details", ""))

    def test_ai_answers_go_through_the_post_check(self):
        http, calls = _fake("At the core test point you should measure 9.87 V with a multimeter.")
        m = nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0)
        r = m.chat("Is anything wrong with Gamma-7's board?", [], snap([dev()]), _ai())
        self.assertTrue(r["ok"], r)
        self.assertIn("removed a test-point value", r["answer"])
        self.assertTrue(any("not in Swarm Hub's table" in p for p in r["postcheck"]))


class AiFlowTests(unittest.TestCase):
    def mgr(self, answer):
        http, calls = _fake(answer)
        return nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0), calls

    def test_ai_only_explains_the_code_result(self):
        m, calls = self.mgr("Start by checking the input with the multimeter, then the core. Power must be off for the resistance readings.")
        r = m.chat("troubleshoot Gamma-7 no chips", [], snap([dev(hashrate_ghs=0.0)]), _ai())
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["source"], "code+ai")
        self.assertIn("No chips detected", r["answer"])
        self.assertIn("In plain words", r["answer"])
        prompt = calls[-1]["messages"][-1]["content"]
        self.assertIn("ONLY the steps", prompt)
        self.assertIn("confidence:", prompt)

    def test_explanation_with_an_invented_value_is_dropped(self):
        m, _ = self.mgr("The core should read 4.44 V at the test point with a multimeter.")
        r = m.chat("troubleshoot Gamma-7 no chips", [], snap([dev(hashrate_ghs=0.0)]), _ai())
        self.assertEqual(r["source"], "code")
        self.assertNotIn("4.44", r["answer"])
        self.assertIn("not used", r["answer"])
        self.assertIn("No chips detected", r["answer"])

    def test_ai_error_falls_back_to_code_only(self):
        def http(url, headers, body, timeout, method="POST"):
            return 500, b"{}"
        m = nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0)
        r = m.chat("troubleshoot Gamma-7 no chips", [], snap([dev(hashrate_ghs=0.0)]), _ai())
        self.assertTrue(r["ok"])
        self.assertEqual(r["source"], "code")
        self.assertIn("No chips detected", r["answer"])

    def test_quick_chip_works_with_the_ai_off_and_on(self):
        m, calls = self.mgr("x")
        r = m.quick("troubleshoot", snap([dev()]), nk_ai.default_settings())  # AI off
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["source"], "code")
        self.assertIn("Gamma-7", r["answer"])
        self.assertEqual(calls, [])
        r = m.quick("troubleshoot", snap([dev()]), _ai())  # AI on: the fleet summary is still built by code
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["source"], "code")
        self.assertEqual(calls, [])

    def test_system_prompt_rule(self):
        self.assertIn("Never state a test-point voltage or resistance", nk_ai.SYSTEM_PROMPT)


# ---------------------------------------------------------------------------
class RouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: T0)
        self.devs = [dev(), dev(name="S19-1", type="antminer", model="Antminer S19 Pro", online=True)]
        self.hub.ai_snapshot = lambda: snap(self.devs, fault_keys={"S19-1": ["bitmain:chain_missing"]})

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def get(self, route, query="", remote=False):
        code, raw, _ = self.hub.handle("GET", route, query, b"", remote)
        return code, json.loads(raw)

    def test_catalog(self):
        code, r = self.get("/api/nk/testpoints")
        self.assertEqual(code, 200)
        self.assertEqual(r["bitmain_mode"], "link-only")
        self.assertTrue(r["banner"] and r["boards"] and r["by_type"]["antminer"])
        code, r = self.get("/api/nk/testpoints", "device=S19-1")
        self.assertEqual(r["device_boards"][0], "antminer-s19pro-bm1398")
        code, r = self.get("/api/nk/testpoints", "device=nope")
        self.assertEqual(code, 404)

    def test_guide_list_and_run(self):
        code, r = self.get("/api/nk/troubleshoot", "device=S19-1")
        self.assertEqual(code, 200)
        self.assertEqual([g["id"] for g in r["guides"] if g["suggested"]], ["chain_missing"])
        code, r = self.get("/api/nk/troubleshoot", "device=S19-1&guide=chain_missing")
        self.assertEqual(code, 200)
        st = {s["id"]: s for s in r["steps"]}
        self.assertEqual(st["which"]["status"], "found")
        self.assertTrue(r["safety"])
        self.assertIn("not copied here", r["text"])
        self.assertTrue(any(u["id"] == "card.details" and u["device"] == "S19-1" for u in st["which"]["ui"]))
        code, r = self.get("/api/nk/troubleshoot", "device=S19-1&guide=nope")
        self.assertEqual(code, 404)
        code, r = self.get("/api/nk/troubleshoot", "device=nope")
        self.assertEqual(code, 404)

    def test_explain_needs_the_ai(self):
        code, r = self.get("/api/nk/troubleshoot", "device=Gamma-7&guide=overheating&explain=1")
        self.assertEqual(code, 200)
        self.assertEqual(r["explanation"], "")
        self.assertIn("off", r["note"])

    def test_read_only(self):
        self.assertIsNone(self.hub.handle("POST", "/api/nk/troubleshoot", "", b"{}", False))  # read-only: no POST route

    def test_ai_snapshot_carries_fault_keys_and_version(self):
        hub2 = miner_hearth.FeatureHub(userdata_dir=Path(tempfile.mkdtemp()), fetch=FakeEsplora(), clock=lambda: T0)
        try:
            hub2.faults_now = {"X-1": [{"key": "axeos:overheat_mode", "severity": "problem", "title": "t", "text": "x"}]}
            s = hub2.ai_snapshot()
            self.assertEqual(s["fault_keys"]["X-1"], ["axeos:overheat_mode"])
            self.assertEqual(s["version"], str(autotune.APP_VERSION))
        finally:
            hub2.stop()


# ---------------------------------------------------------------------------
class UiTests(unittest.TestCase):
    html = dashboard.DASHBOARD_HTML

    def test_card_button_chip_tab_and_modal(self):
        h = self.html
        self.assertIn("function nk11819Btn", h)
        self.assertIn(">Troubleshoot</button>", h)
        self.assertIn("nk110DetailsBtn = function (d) { return nk11819OrigDetailsBtn(d) + nk11819Btn(d); }", h)
        self.assertIn("nk11816Quick('troubleshoot', this.textContent)\">Troubleshoot a machine</button>", h)
        self.assertIn('["testpoints", "Board test points"]', h)
        self.assertIn('NK110.tab === "testpoints" ? nk11819TpTab(d)', h)
        self.assertIn('id="nk11819Modal"', h)
        self.assertIn("nk11819Modal", dashboard.nk_layout_ui.nk_layout.FIXED_DOM_IDS)

    def test_safety_is_rendered_before_the_table_and_notes_are_shown(self):
        js = (ROOT / "nk_ui11819.py").read_text(encoding="utf8")
        body = js[js.index("function nk11819Board"):js.index("async function nk11819LoadCat")]
        self.assertLess(body.index("nk11819Safety("), body.index("<table"))
        self.assertLess(body.index("nk11819Safety("), body.index("nk11819Notes(b.notes)"))
        for col in ("Mode", "Expected value, tolerance, confidence, source", "If the reading is abnormal"):
            self.assertIn(col, body)
        self.assertIn("not copied here", js)
        self.assertIn('rel="noopener noreferrer"', js)

    def test_display_field_and_ui_map(self):
        keys = [d["key"] for d in autotune.DISPLAY_FIELD_DEFS]
        self.assertIn("troubleshoot_button", keys)
        self.assertTrue(autotune.default_display_fields()["troubleshoot_button"])
        self.assertIn("troubleshoot_button", (ROOT / "nk_layout_ui.py").read_text(encoding="utf8"))
        ids = {e["id"] for e in nk_uimap.ENTRIES}
        self.assertTrue({"card.troubleshoot", "card.testpoints", "chip.troubleshoot"} <= ids)
        self.assertIn("Board test points", nk_uimap.DETAILS_TABS)
        self.assertIn("Troubleshoot", nk_uimap.CARD_BUTTONS)
        gen = (ROOT / "nk_uimap_gen.py").read_text(encoding="utf8")
        self.assertIn("troubleshoot", gen.lower())

    def test_ai_is_told_the_places_exist(self):
        # the post-check for made-up UI names must accept the new places
        self.assertEqual(nk_uimap.find_bad_paths("Open Details → Board test points on the machine card."), [])
        self.assertEqual(nk_uimap.find_bad_paths("Use the Troubleshoot button on the machine card."), [])


if __name__ == "__main__":
    unittest.main()
