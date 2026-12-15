"""v1.19.1: the wider Zeus Mining coverage of the Repair library (nk_repairkb_more, nk_repairkb_index): brands, families,
codes, article index, search, chat length, values policy, UI grouping, route."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

import nk_repairkb as kb
import nk_repairkb_index as idx
import nk_repairkb_more as more
import nk_tpconfig

ROOT = Path(__file__).resolve().parent
UNIT = re.compile(r"\d(?:[.,]\d+)?\s?(?:mV|V\b|kΩ|MΩ|Ω|ohms?\b)")


class CoverageTests(unittest.TestCase):
    def test_brands(self):
        brands = set(kb.BRANDS)
        for b in ("Antminer", "Whatsminer", "Avalon", "IceRiver", "ElphaPex", "Innosilicon", "Ebang", "Goldshell", "Jasminer",
                  "iPollo", "Lucky Miner", "Bitaxe", "General"):
            self.assertIn(b, brands)
        self.assertEqual(kb.brand_order()[-1], "General")

    def test_series_and_models(self):
        models = {m for f in kb.FAMILIES for m in f["models"]}
        for m in ("S9", "T9+", "S11", "S15", "T15", "S17", "T17", "S17+", "S17e", "T17e", "L3+", "D3", "DR5", "D9", "E3", "E9", "Z9",
                  "Z11", "Z15", "K7", "AL1", "S19 Hydro", "S21 Hydro", "HK3", "M10", "M53", "M63", "721", "841", "A1346", "A1466",
                  "PSU3400", "KS5L", "T2T", "T3+", "A4", "D9", "E10", "E12", "CK5", "Gamma 601", "NerdOctaxe", "MM3", "C89", "A113D"):
            self.assertIn(m, models)

    def test_counts(self):
        self.assertGreaterEqual(len(kb.FAMILIES), 50)
        self.assertGreaterEqual(len(kb.FAULT_CODES), 105)
        self.assertGreaterEqual(len(idx.ARTICLES), 900)
        self.assertGreaterEqual(len(kb.SOURCES), 1000)

    def test_every_new_family_is_complete_and_linked(self):
        for f in more.FAMILIES:
            self.assertTrue(f["overview"] and f["workflow"] and f["links"], f["id"])
            for sid in f["links"] + [x["source"] for x in f["facts"]]:
                self.assertIn(sid, kb.SOURCES, (f["id"], sid))
            for s in f["symptoms"]:
                self.assertTrue(s["causes"] and s["steps"], (f["id"], s["symptom"]))
        self.assertEqual(kb.link_problems(), [])

    def test_thin_brands_say_so(self):
        for fid in ("jasminer", "ipollo", "goldshell", "ibelink", "dragonball"):
            self.assertTrue(kb.BY_ID[fid]["gaps"], fid)

    def test_article_index(self):
        ids = [a["id"] for a in idx.ARTICLES]
        self.assertEqual(len(ids), len(set(ids)))
        for a in idx.ARTICLES:
            if a.get("publisher") == "Revolve Labs":  # covered in test_v1190_revolvekb
                continue
            self.assertRegex(a["url"], r"^https://www\.zeusbtc\.com/")
            self.assertTrue(a["families"])
            for fid in a["families"]:
                self.assertIn(fid, kb.BY_ID, a["id"])
        kinds = {a["kind"] for a in idx.ARTICLES}
        for k in ("article", "maintenance", "repair manual", "user manual (PDF)", "repair guide (PDF)", "tool", "firmware", "blog"):
            self.assertIn(k, kinds)
        self.assertGreater(len(kb.family_view("antminer-s19")["articles"]), 20)


class PolicyTests(unittest.TestCase):
    def test_no_bitmain_values(self):
        self.assertFalse(nk_tpconfig.BITMAIN_VALUES)
        for f in more.FAMILIES:
            if not f["bitmain"]:
                continue
            blob = " ".join([f["overview"]] + f["workflow"] + [x["value"] for x in f["facts"]] +
                            [t for s in f["symptoms"] for t in s["steps"] + s["causes"] + [s["symptom"]]])
            self.assertIsNone(UNIT.search(blob), f["id"])
        for c in more.FAULT_CODES:
            if c["brand"] == "Antminer":
                self.assertIsNone(UNIT.search(c["meaning"] + c["action"]), c["code"])

    def test_no_identifiers(self):
        for name in ("nk_repairkb_more.py", "nk_repairkb_index.py"):
            src = (ROOT / name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"(?i)password\s*[:=]|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|\b192\.168\.|\b10\.\d+\.\d+\.\d+|[\w.+-]+@[a-z0-9-]+\.[a-z]{2,}", src), name)


class LookupTests(unittest.TestCase):
    def test_new_codes(self):
        codes = lambda q, b="": [c["code"] for c in kb.lookup_code(q, b)]
        self.assertIn("wrong temp sensor type", codes("wrong temp sensor type"))
        self.assertIn("E0:2", codes("E0:2"))
        self.assertIn("get power id failed", codes("get power id failed"))
        self.assertEqual(codes("2010", "Whatsminer"), ["2000-2050"])
        self.assertEqual(codes("530"), ["530-532"])  # existing codes unchanged

    def test_device_and_text_match(self):
        self.assertIn("antminer-s9", kb.families_for_text("Antminer S9j"))
        self.assertIn("antminer-hydro", kb.families_for_text("S19 Pro Hydro"))
        self.assertEqual(kb.families_for_text("whatsminer firmware")[0], "whatsminer-control-board")
        self.assertIn("bitaxe", kb.families_for_device({"model": "Bitaxe Gamma 601", "type": "axeos"}))
        self.assertIn("ebang-ebit", kb.families_for_text("Ebit E10"))

    def test_search(self):
        self.assertEqual(kb.search("Ebang E10")[0]["id"], "ebang-ebit")
        self.assertEqual(kb.search("AntSpace HK3 coolant")[0]["id"], "antspace-hk3")
        arts = kb.search_articles("S19j Pro card flashing", publisher=kb.PUBLISHER)
        self.assertTrue(arts and all("zeusbtc.com" in a["url"] for a in arts))
        self.assertEqual(kb.search_articles(""), [])


class ChatTests(unittest.TestCase):
    def test_all_family_answers_fit(self):
        for f in kb.FAMILIES:
            t = kb.render_family(f["id"])
            self.assertLessEqual(len(t), 6500, f["id"])
            self.assertIn(f["name"].split(" (")[0][:20], t)

    def test_quoted_log_message_answers_by_code(self):
        a = kb.answer_question("How do I fix Antminer S17 wrong temp sensor type?")
        self.assertIn("wrong temp sensor type", a["text"])
        a = kb.answer_question("my antminer z15 keeps restarting, what to do")
        self.assertIn("Z15", a["text"])

    def test_brand_answers(self):
        a = kb.answer_question("How do I repair an Ebit E12 hash board?")
        self.assertIn("Ebang", a["text"])
        a = kb.answer_question("How do I reset a Bitaxe after a failed firmware update?")
        self.assertIn("Bitaxe", a["text"])
        self.assertIsNone(kb.answer_question("what's the weather"))


class UiRouteTests(unittest.TestCase):
    def test_ui_and_route(self):
        ui = (ROOT / "nk_ui_repairkb.py").read_text(encoding="utf-8")
        for s in ("rkb-brand", "cat.brands", "NKRKB.arts", "More Zeus Mining pages", "v.gaps"):
            self.assertIn(s, ui)
        mh = (ROOT / "miner_hearth.py").read_text(encoding="utf-8")
        self.assertIn('"articles": nk_repairkb.search_articles(q[:120], publisher=nk_repairkb.PUBLISHER)', mh)
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        self.assertIn('"nk_repairkb_more"', spec)
        self.assertIn('"nk_repairkb_index"', spec)
        cat = kb.catalog()
        self.assertEqual(cat["articles"], len(idx.ARTICLES))
        self.assertIn("General", cat["brands"])


if __name__ == "__main__":
    unittest.main()
