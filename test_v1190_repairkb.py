"""v1.19.1: built-in repair library (nk_repairkb): families, fault codes, search, chat answers, post-check, route, UI, links."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

import nk_ai
import nk_repairkb as kb
import nk_testpoints
import nk_tpconfig
import miner_hearth
from test_v11819b import T0, FakeEsplora, _ai, _fake, dev, snap

ROOT = Path(__file__).resolve().parent
UNIT = re.compile(r"\d(?:[.,]\d+)?\s?(?:mV|V\b|kΩ|MΩ|Ω|ohms?\b)")


class LibraryTests(unittest.TestCase):
    def test_families_cover_the_requested_brands_and_models(self):
        brands = {f["brand"] for f in kb.FAMILIES}
        for b in ("Antminer", "Whatsminer", "IceRiver", "ElphaPex", "Avalon", "Innosilicon", "Lucky Miner"):
            self.assertIn(b, brands)
        models = {m for f in kb.FAMILIES for m in f["models"]}
        for m in ("S19 Pro", "S19j Pro", "S19 XP", "S19k Pro", "S21", "T21", "S21 Pro", "S21 XP", "S21 Hydro", "L7", "L9", "D7", "KA3", "HS3",
                  "APW12", "APW17", "APW3", "APW7", "APW8", "APW9", "APW11", "M20S", "M30S", "M31S", "M32", "M34S+", "P221B", "P222B", "P221C",
                  "P222C", "P21D", "KS0", "KS1", "KS2", "KS3", "KS3L", "DG1", "FP102", "FP103", "A10", "A11", "A12", "Nano 3", "T1",
                  "LV05", "LV06", "LV07", "LV08"):
            self.assertIn(m, models)

    def test_every_family_is_complete(self):
        ids = [f["id"] for f in kb.FAMILIES]
        self.assertEqual(len(ids), len(set(ids)))
        for f in kb.FAMILIES:
            self.assertTrue(f["overview"] and f["workflow"] and f["links"], f["id"])
            for s in f["symptoms"]:
                self.assertTrue(s["causes"] and s["steps"], (f["id"], s["symptom"]))
            for x in f["facts"]:
                self.assertIn(x["confidence"], {"community"})
                self.assertIn(x["source"], kb.SOURCES)

    def test_antminer_families_carry_no_bitmain_values(self):
        self.assertFalse(nk_tpconfig.BITMAIN_VALUES)
        for f in kb.FAMILIES:
            if not f["bitmain"]:
                continue
            blob = " ".join([f["overview"]] + f["workflow"] + f["signal_flow"] + [x["value"] for x in f["facts"]] +
                            [t for s in f["symptoms"] for t in s["steps"] + s["causes"] + [s["symptom"]]])
            self.assertIsNone(UNIT.search(blob), (f["id"], UNIT.search(blob)))
            self.assertIn("link-only", kb.family_view(f["id"])["note"])

    def test_links(self):
        self.assertEqual(kb.link_problems(), [])
        self.assertGreaterEqual(len(kb.SOURCES), 80)
        import nk_s19sensor
        for sid, src in kb.SOURCES.items():
            if src.get("publisher") == "Revolve Labs":  # covered in test_v1190_revolvekb
                continue
            if sid in nk_s19sensor.SOURCES:  # the S19 sensor-circuit sources (datasheets etc.) are covered in test_v1190_s19sensor
                continue
            self.assertRegex(src["url"], r"^https://(www\.zeusbtc\.com|blog\.zeusmining\.co)/")
        self.assertIn("https://www.zeusbtc.com/manuals/user-manuals/Whatsminer-P221B-P222B-PSU-Schematic.pdf", kb.all_urls())
        self.assertIn("Fluke 15B+", kb.SOURCES["z_diode"]["title"])

    def test_no_identifiers_or_secrets(self):
        src = (ROOT / "nk_repairkb.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?i)password\s*[:=]|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|\b192\.168\.|\b10\.\d+\.\d+\.\d+|@[a-z0-9-]+\.[a-z]{2,}", src))


class CodeTests(unittest.TestCase):
    def codes(self, q, brand=""):
        return [c["code"] for c in kb.lookup_code(q, brand)]

    def test_whatsminer_codes(self):
        self.assertEqual(self.codes("530"), ["530-532"])
        self.assertEqual(self.codes("542"), ["540-542"])
        self.assertEqual(self.codes("245"), ["243-257"])
        self.assertEqual(self.codes("5031"), ["501X-511X", "5030-5032"])  # + the specific Revolve Labs (MicroBT guide) range
        self.assertEqual(self.codes("2010"), ["2000-2050"])
        self.assertEqual(self.codes("0x0040"), ["0x0040/0x0100-0x0400/0x1000/0x2000"])
        self.assertEqual(self.codes("0x0004"), ["0x0002-0x0008"])
        self.assertEqual(self.codes("9999"), [])

    def test_log_messages_and_other_brands(self):
        self.assertEqual(self.codes("ERROR_FAN_LOST"), ["ERROR_FAN_LOST"])
        self.assertIn("find 0 asic", self.codes("chain 1 find 0 asic"))
        self.assertEqual(self.codes("21", "Innosilicon"), ["21"])
        self.assertEqual(self.codes("ECHU 513"), ["ECHU 513"])
        for c in kb.FAULT_CODES:
            self.assertIn(c["family"], kb.BY_ID)

    def test_search(self):
        self.assertEqual(kb.search("lucky lv06 wifi")[0]["id"], "lucky-lv0x")
        self.assertEqual(kb.search("IceRiver KS3 chips missing")[0]["id"], "iceriver-ks")
        self.assertEqual(kb.search("P221B")[0]["id"], "whatsminer-psu")
        self.assertEqual(kb.search(""), [])

    def test_device_match(self):
        self.assertIn("antminer-s21", kb.families_for_device({"model": "Antminer S21 Pro", "type": "bitmain"}))
        self.assertIn("whatsminer-m2x-m3x", kb.families_for_device({"model": "WhatsMiner M30S++", "type": "whatsminer"}))
        self.assertEqual(kb.families_for_device({"model": "", "type": "iceriver"}), ["iceriver-ks"])


class AnswerTests(unittest.TestCase):
    def test_code_question(self):
        a = kb.answer_question("What does Whatsminer error code 531 mean?")
        self.assertIn("530-532", a["text"])
        self.assertIn("zeusbtc.com", a["text"])

    def test_family_question_and_machine_names(self):
        a = kb.answer_question("How do I repair an IceRiver KS3 board with missing chips?")
        self.assertIn("IceRiver", a["text"])
        self.assertIn("Fault-isolation workflow", a["text"])
        self.assertIsNone(kb.answer_question("troubleshoot S19-1 chain missing", [{"name": "S19-1"}]))
        self.assertIsNone(kb.answer_question("what's the weather"))

    def test_rendered_antminer_family_has_steps_but_no_values(self):
        t = kb.render_family("antminer-s21")
        self.assertIn("Signal chain", t)
        self.assertIn(kb.BITMAIN_NOTE, t)
        body = t.split("Full manuals")[0]
        self.assertIsNone(UNIT.search(body))

    def test_postcheck_allows_library_values_only(self):
        ok, probs = nk_testpoints.postcheck("Measure the KS3 domain at the test point: about 0.40 V.", None)
        self.assertEqual(probs, [])
        bad, probs = nk_testpoints.postcheck("Measure the KS3 domain at the test point: about 7.77 V.", None)
        self.assertTrue(probs)
        self.assertNotIn("about 7.77 V", bad)
        self.assertIn("removed", bad)


class AiFlowTests(unittest.TestCase):
    def test_chat_answers_fault_codes_by_code(self):
        http, calls = _fake("Code 531 means the second hash board slot was not found; reseat the adapter board.")
        m = nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0)
        r = m.chat("whatsminer error code 531, how do I fix it?", [], snap([dev()]), _ai())
        self.assertTrue(r["ok"], r)
        self.assertIn(r["source"], {"code", "code+ai"})
        self.assertEqual(r["model"], "repair library")
        self.assertIn("530-532", r["answer"])

    def test_machine_questions_still_use_the_board_guides(self):
        http, _ = _fake("ok")
        m = nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0)
        r = m.chat("troubleshoot Gamma-7 no chips", [], snap([dev(hashrate_ghs=0.0)]), _ai())
        self.assertEqual(r["model"], "board test points")


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: T0)
        self.hub.ai_snapshot = lambda: snap([dev(), dev(name="WM-1", type="whatsminer", model="WhatsMiner M30S+")])

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def get(self, query=""):
        code, raw, _ = self.hub.handle("GET", "/api/nk/repairkb", query, b"", False)
        return code, json.loads(raw)

    def test_catalog_family_code_search_device(self):
        code, r = self.get()
        self.assertEqual(code, 200)
        self.assertEqual(len(r["families"]), len(kb.FAMILIES))
        code, r = self.get("family=iceriver-ks")
        self.assertEqual(code, 200)
        self.assertTrue(r["family"]["facts"][0]["source_url"].startswith("https://"))
        self.assertEqual(self.get("family=nope")[0], 404)
        code, r = self.get("code=530&brand=Whatsminer")
        self.assertEqual(r["hits"][0]["code"], "530-532")
        code, r = self.get("q=lv07")
        self.assertEqual(r["results"][0]["id"], "lucky-lv0x")
        code, r = self.get("device=WM-1")
        self.assertEqual(r["device_families"][0], "whatsminer-m2x-m3x")
        self.assertEqual(self.get("device=nope")[0], 404)

    def test_read_only(self):
        self.assertIsNone(self.hub.handle("POST", "/api/nk/repairkb", "", b"{}", False))  # not handled: no write route


class UiTests(unittest.TestCase):
    def test_dashboard_has_the_library(self):
        import dashboard
        import nk_layout
        import nk_uimap
        h = dashboard.DASHBOARD_HTML
        self.assertIn('id="nkRkbModal"', h)
        self.assertIn("nkRkbOpen('')\">Repair library</button>", h)
        self.assertGreaterEqual(h.count(">Repair library</button>"), 3)
        self.assertIn("nkRkbModal", nk_layout.FIXED_DOM_IDS)
        self.assertIn("btn.repairkb", nk_uimap.BY_ID)
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        self.assertIn('"nk_repairkb"', spec)
        self.assertIn('"nk_ui_repairkb"', spec)

    def test_existing_features_intact(self):
        import dashboard
        h = dashboard.DASHBOARD_HTML
        for needle in ('id="nk11819Modal"', "Board test points", "Troubleshoot a machine", "/api/nk/wallet"):
            self.assertIn(needle, h)
        import nk_schematics
        self.assertTrue(any(s["id"] == "bitaxe-gamma-601" for s in nk_schematics.SCHEMATICS))


if __name__ == "__main__":
    unittest.main()
