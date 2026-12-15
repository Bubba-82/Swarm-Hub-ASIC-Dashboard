"""v1.19.1: S19-family hashboard temperature-sensor circuit (nk_s19sensor, nk_s19temp_tp, repair library + test-point integration)."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

import nk_ai
import nk_repairkb as kb
import nk_s19sensor as S
import nk_testpoints as T
import nk_tpconfig
import nk_tpdata
import miner_hearth
from test_v11819b import T0, FakeEsplora, _ai, _fake, dev, snap

ROOT = Path(__file__).resolve().parent
UNIT = re.compile(r"\d(?:[.,]\d+)?\s?(?:mV|V\b|kΩ|MΩ|Ω|ohms?\b)")
S19_FAMS = ("antminer-s19", "antminer-s19j", "antminer-s19xp")


def tp(tid):
    return next(t for b in T.catalog()["boards"] for t in b["test_points"] if t["id"] == tid)


class SensorLibraryTests(unittest.TestCase):
    def test_policy_unchanged(self):
        self.assertFalse(nk_tpconfig.BITMAIN_VALUES)
        self.assertFalse((ROOT / "nk_tpdata_bitmain.py").exists())

    def test_sensor_ics_match_the_public_datasheets(self):
        ics = {i["part"].split(" ")[0]: i for i in S.SENSOR_ICS}
        lm = ics["LM75A"]
        self.assertIn("0x48 to 0x4F", lm["address"])
        self.assertIn("1 SDA, 2 SCL, 3 OS", lm["pins"])
        self.assertIn("4 GND, 5 A2, 6 A1, 7 A0, 8 supply", lm["pins"])
        self.assertIn("2.8 V to 5.5 V", lm["supply"])
        self.assertIn("local", lm["measures"])
        tmp = ics["TMP75"]
        self.assertIn("1 SDA, 2 SCL, 3 ALERT", tmp["pins"])
        self.assertIn("0x48 to 0x4F", tmp["address"])
        self.assertIn("2.7 V to 5.5 V", tmp["supply"])
        nct = ics["NCT218"]
        self.assertIn("remote-diode", nct["measures"])
        self.assertIn("0x4C", nct["address"])
        self.assertIn("1.4 V to 2.75 V", nct["supply"])
        self.assertIn("cannot run from a 3.3 V rail", nct["supply"])
        for i in S.SENSOR_ICS:
            self.assertIn(i["confidence"], S.CONFIDENCE)
            self.assertTrue(any(s.startswith("ds_") for s in i["sources"]), i["part"])

    def test_every_block_has_a_confidence_and_resolvable_sources(self):
        known = set(kb.SOURCES)
        for grp in (S.SENSOR_ICS, S.SENSOR_PATHS, S.SENSOR_SUPPLY, S.SENSOR_FIRMWARE, S.SENSOR_VARIANTS):
            for x in grp:
                self.assertIn(x["confidence"], S.CONFIDENCE)
                self.assertTrue(x["sources"])
        self.assertTrue(S.source_ids() <= known, S.source_ids() - known)
        for c in S.SENSOR_CONFLICTS:
            self.assertTrue(c["sources"] and c["text"])
        self.assertTrue(S.SENSOR_UNVERIFIED)

    def test_uncertain_things_are_labelled_as_such(self):
        by = {p["name"].split(" (")[0]: p for p in S.SENSOR_PATHS}
        self.assertEqual(by["Level shifting"]["confidence"], "unverified")
        self.assertEqual(by["Older S9 / S17 path"]["confidence"], "unverified")
        nop = next(p for p in S.SENSOR_PATHS if p["name"].startswith("Boards without a PIC"))
        self.assertEqual(nop["confidence"], "inferred")
        kpro = next(v for v in S.SENSOR_VARIANTS if v["model"].startswith("S19k Pro"))
        self.assertEqual(kpro["confidence"], "conflicting")
        topics = {c["topic"] for c in S.SENSOR_CONFLICTS}
        self.assertTrue({"Sensor I2C addresses", "Sensor part on the S19 family", "Does the S19k Pro have a PIC?"} <= topics)
        self.assertTrue(any("level shifter" in u.lower() for u in S.SENSOR_UNVERIFIED))
        self.assertTrue(any("machine-written" in u for u in S.SENSOR_UNVERIFIED))

    def test_variants_per_family_and_xp_vs_kpro(self):
        self.assertTrue(all(S.circuit_for(f) for f in S_FAMS()))
        self.assertIsNone(S.circuit_for("antminer-s21"))
        models = {v["model"] for f in S19_FAMS for v in S.variants_for(f)}
        for needle in ("S19 (BM1398", "S19+", "S19 Pro", "S19a", "S19j Pro, four-sensor", "S19j Pro BHB42611", "S19j Pro no-PIC", "S19 XP", "S19k Pro"):
            self.assertTrue(any(needle in m for m in models), needle)
        pro = next(v for v in S.SENSOR_VARIANTS if v["model"].startswith("S19 Pro"))
        self.assertIn("U5, U7, U8, U9", pro["designators"])
        xp = next(v for v in S.SENSOR_VARIANTS if v["model"].startswith("S19 XP"))
        kp = next(v for v in S.SENSOR_VARIANTS if v["model"].startswith("S19k Pro"))
        self.assertEqual((xp["count"], kp["count"]), ("2", "2"))
        self.assertIn("not stated", xp["designators"])
        self.assertIn("not stated", kp["designators"])
        self.assertIn("cannot be shown from public data", S.circuit_for("antminer-s19xp")["xp_vs_kpro"])
        self.assertEqual(S.circuit_for("antminer-s19")["xp_vs_kpro"], "")

    def test_no_figures_outside_datasheet_and_labelled_community_text(self):
        allowed = {"1.4 V", "2.75 V", "3.3 V"}
        blobs = S.SENSOR_WORKFLOW + [t for s in S.SENSOR_SYMPTOMS for t in s["steps"] + s["causes"] + [s["symptom"]]] + \
            [x["meaning"] for x in S.SENSOR_LOG] + [v["note"] + v["bus"] + v["ic"] for v in S.SENSOR_VARIANTS] + [c["text"] for c in S.SENSOR_CONFLICTS]
        for b in blobs:
            for m in UNIT.finditer(b):
                self.assertIn(m.group(0).replace("  ", " "), allowed, b)
        # the symptoms that join the Antminer families stay figure-free (BITMAIN_VALUES policy)
        for fid in S19_FAMS:
            for s in kb.BY_ID[fid]["symptoms"]:
                self.assertIsNone(UNIT.search(" ".join(s["steps"] + s["causes"] + [s["symptom"]])), (fid, s["symptom"]))

    def test_nothing_copied_from_a_bitmain_guide(self):
        # the sensor text never quotes a Bitmain-only threshold or resistor value
        txt = S.all_text()
        self.assertNotRegex(txt, r"(?i)\b\d+(?:\.\d+)?\s?(?:kΩ|MΩ|Ω|ohm)")
        self.assertNotRegex(txt, r"(?i)bitmain guide,? page")
        for sid in S.source_ids():
            self.assertFalse(sid.startswith("bitmain_"))

    def test_links_allowed_and_checked(self):
        self.assertEqual(kb.link_problems(), [])
        for sid, s in S.SOURCES.items():
            self.assertTrue(s["url"].startswith("https://"), sid)
            host = re.match(r"https://([^/]+)/", s["url"]).group(1)
            self.assertIn(host, kb.SENSOR_HOSTS, sid)
        self.assertIn("https://www.ti.com/lit/ds/symlink/tmp75.pdf", kb.all_urls())
        self.assertIn("https://www.onsemi.com/pdf/datasheet/nct218-d.pdf", kb.all_urls())
        # a source with a host that is not on the list is rejected
        kb.SOURCES["_x"] = {"title": "x", "url": "https://evil.example/x", "kind": "community", "publisher": "x"}
        S.SOURCES["_x"] = kb.SOURCES["_x"]
        try:
            self.assertTrue(any("_x" in p for p in kb.link_problems()))
        finally:
            del kb.SOURCES["_x"], S.SOURCES["_x"]


def S_FAMS():
    return S19_FAMS


class SensorFamilyTests(unittest.TestCase):
    def test_s19_families_carry_the_section_and_sensor_symptoms(self):
        for fid in S19_FAMS:
            v = kb.family_view(fid)
            sc = v["sensor_circuit"]
            self.assertTrue(sc["ics"][0]["links"][0]["url"].startswith("https://"))
            self.assertTrue(sc["variants"], fid)
            self.assertTrue(all(x["links"] for x in sc["variants"]))
            syms = [s["symptom"] for s in v["symptoms"]]
            self.assertTrue(any("PIC sensor NG" in s for s in syms), fid)
            self.assertTrue(any("Every board reports bad temperatures" in s for s in syms), fid)
            self.assertIn("z_lm75a_swap", [l["id"] for l in v["links"]])
        self.assertNotIn("sensor_circuit", kb.family_view("antminer-s21"))

    def test_s19a_matches_the_s19_family(self):
        self.assertIn("antminer-s19", kb.families_for_text("Antminer S19a Pro"))
        self.assertNotIn("antminer-s19", kb.families_for_text("Antminer S19j Pro"))

    def test_sensor_codes(self):
        self.assertEqual(kb.lookup_code("PIC sensor NG")[0]["family"], "antminer-s19")
        self.assertEqual(kb.lookup_code("read temp sensor failed")[0]["brand"], "Antminer")
        self.assertEqual(kb.lookup_code("T5", "Braiins")[0]["code"], "T5")
        self.assertEqual({c["code"] for c in kb.lookup_code("BOARD_CRITICAL_SENSOR_FAILURE", "LuxOS")}, {"BOARD_CRITICAL_SENSOR_FAILURE"})
        c = kb.lookup_code("pic_read_temp error")[0]
        self.assertIn("Unverified", c["meaning"])
        for c in kb.FAULT_CODES:
            self.assertIn(c["source"], kb.SOURCES)

    def test_render_and_search(self):
        t = kb.render_family("antminer-s19", "S19 Pro temperature sensor I2C address")
        for needle in ("LM75A", "0x48 to 0x4F", "NCT218", "Per-model layout", "Where sources disagree", "Not verified / gaps", "Level shifting", "[conflicting]"):
            self.assertIn(needle, t)
        plain = kb.render_family("antminer-s19", "chips missing")
        self.assertNotIn("Per-model layout", plain)
        self.assertIn("Temperature-sensor circuit:", plain)
        self.assertIn("antminer-s19", [r["id"] for r in kb.search("lm75a tmp75 address")])
        self.assertIn("antminer-s19xp", [r["id"] for r in kb.search("S19k Pro temperature sensor")][:2])

    def test_answer_question(self):
        r = kb.answer_question("What temperature sensor and I2C address does an Antminer S19 Pro hashboard use?")
        self.assertEqual(r["families"][0], "antminer-s19")
        self.assertIn("LM75A", r["text"])
        self.assertIn("0x48 to 0x4F", r["text"])
        r = kb.answer_question("antminer hashboard temperature sensor failing, any I2C tips?")
        self.assertEqual(r["families"], ["antminer-s19"])
        r = kb.answer_question("my pic sensor ng error on the fixture")
        self.assertIn("PIC sensor NG", r["text"])
        r = kb.answer_question("S19 Pro temperature sensor", [{"name": "Bench"}])
        self.assertIsNotNone(r)
        self.assertIsNone(kb.answer_question("S19 Pro temperature sensor on Bench", [{"name": "Bench"}]))


class TestPointTests(unittest.TestCase):
    def test_s19pro_temp_point_expanded_and_still_link_only_for_bitmain(self):
        t = tp("antminer-s19pro-bm1398:TEMP")
        origins = [r["origin"] for r in t["readings"]]
        self.assertEqual(origins.count("bitmain"), 1)
        self.assertTrue(next(r for r in t["readings"] if r["origin"] == "bitmain")["hidden"])
        self.assertGreaterEqual(len(t["readings"]), 6)
        texts = " ".join(r["expected_text"] for r in t["readings"])
        for needle in ("LM75A", "0x48-0x4F", "2.8-5.5 V", "SDA and SCL rest high"):
            self.assertIn(needle, texts)
        sup = next(r for r in t["readings"] if r["label"].startswith("Sensor supply"))
        self.assertEqual((sup["expected"]["min"], sup["expected"]["max"], sup["confidence"]), (2.8, 5.5, "community"))
        self.assertIn("datasheet", sup["tolerance"])
        self.assertIn("U5, U7, U8, U9", t["name"])
        i2c = tp("antminer-s19pro-bm1398:TEMP-I2C")
        self.assertTrue(i2c["readings"] and all(r["origin"] == "community" for r in i2c["readings"]))
        ids = [x["id"] for b in nk_tpdata.DATA["boards"] if b["board_id"] == "antminer-s19pro-bm1398" for x in b["test_points"]]
        self.assertEqual(ids.index("antminer-s19pro-bm1398:TEMP-I2C"), ids.index("antminer-s19pro-bm1398:TEMP") + 1)

    def test_no_bitmain_figures_in_the_visible_text_of_bitmain_points(self):
        for b in T.catalog()["boards"]:
            for t in b["test_points"]:
                if any(r["hidden"] for r in t["readings"]) and t["id"].endswith("TEMP"):
                    for txt in [t["name"], t["location"], t["net"], t["reference"], t["notes"]] + t["abnormal"]:
                        self.assertIsNone(UNIT.search(txt or ""), (t["id"], txt))

    def test_other_s19_boards_gain_temp_points(self):
        j = tp("antminer-s19jpro-bm1362:TEMP")
        self.assertIn("U5, U7, U8, U9", j["name"])
        self.assertIn("0x4D and 0x49", " ".join(r["expected_text"] for r in j["readings"]))
        s = tp("antminer-s19-bm1398:TEMP")
        self.assertIn("U4, U6, U7, U8", s["name"])
        for t in (j, s):
            self.assertNotIn("bitmain", {r["origin"] for r in t["readings"]})
            self.assertTrue(all(r["sources"] and all(c["ref"] for c in r["sources"]) for r in t["readings"]))
            self.assertIn("temp_sensor", t["roles"])

    def test_sources_exist_and_have_urls(self):
        d = T.data()
        for b in d["boards"]:
            for t in b["test_points"]:
                for r in t["readings"]:
                    for c in r["sources"]:
                        self.assertIn(c["source_id"], d["sources"])
        for sid in ("ds_lm75a", "ds_tmp75", "zeus_s19pro_temp", "peakasic_fix_v3", "skot_amlogic_tools"):
            self.assertTrue(d["sources"][sid]["url"].startswith("https://"))
        for b in d["boards"]:
            for sid in b["sources"]:
                self.assertIn(sid, d["sources"])

    def test_conflict_and_gap_entries(self):
        d = T.data()
        c = next(x for x in d["conflicts"] if x["id"] == "s19-sensor-address")
        self.assertEqual(len(c["values"]), 3)
        self.assertTrue(all(v["origin"] == "community" and v["source_id"] in d["sources"] for v in c["values"]))
        view = next(b for b in T.catalog()["boards"] if b["board_id"] == "antminer-s19pro-bm1398")
        self.assertTrue(any(x["id"] == "s19-sensor-address" for x in view["conflicts"]))
        self.assertTrue(any("S19 XP / S19k Pro" in x["board"] for x in d["no_public_data"]))

    def test_apply_is_idempotent(self):
        import nk_s19temp_tp
        n = sum(len(b["test_points"]) for b in nk_tpdata.DATA["boards"])
        nk_s19temp_tp.apply(nk_tpdata.DATA)
        self.assertEqual(n, sum(len(b["test_points"]) for b in nk_tpdata.DATA["boards"]))

    def test_postcheck_allows_the_datasheet_values_only(self):
        ok, probs = T.postcheck("The LM75A sensor supply range is 2.8-5.5 V.", None)
        self.assertEqual(probs, [])
        bad, probs = T.postcheck("The sensor rail should read 7.77 V.", None)
        self.assertTrue(probs)
        self.assertNotIn("should read 7.77 V", bad)
        self.assertIn("removed", bad)


class AiAndApiTests(unittest.TestCase):
    def test_chat_uses_the_library_for_generic_sensor_questions(self):
        http, calls = _fake("The S19 Pro uses LM75A-type local sensors, each with an address between 0x48 and 0x4F.")
        m = nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0)
        r = m.chat("Which temperature sensor and I2C address does the Antminer S19 Pro hashboard use?", [], snap([dev()]), _ai())
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["model"], "repair library")
        self.assertIn("LM75A", r["answer"])
        self.assertIn("0x48 to 0x4F", r["answer"])

    def test_chat_uses_the_board_guide_for_a_named_machine(self):
        http, _ = _fake("ok")
        m = nk_ai.AIManager(Path(tempfile.mkdtemp()), http=http, clock=lambda: T0)
        s19 = dev(name="S19P-1", type="antminer", model="Antminer S19 Pro", hashrate_ghs=0.0, asic_temp_c=None)
        r = m.chat("where are the temperature sensor test points on S19P-1", [], snap([s19]), _ai())
        self.assertEqual(r["model"], "board test points")
        a = T.answer_question("where are the temperature sensor test points on S19P-1", snap([s19]), None, "1.19.1")["text"]
        self.assertIn("Temperature sensors U5, U7, U8, U9", a)
        self.assertIn("LM75A", a)
        self.assertIn("link", a.lower())

    def test_route_returns_the_sensor_section(self):
        tmp = tempfile.TemporaryDirectory()
        hub = miner_hearth.FeatureHub(userdata_dir=Path(tmp.name), fetch=FakeEsplora(), clock=lambda: T0)
        hub.ai_snapshot = lambda: snap([dev()])
        try:
            def get(q):
                code, raw, _ = hub.handle("GET", "/api/nk/repairkb", q, b"", False)
                return code, json.loads(raw)
            code, r = get("family=antminer-s19xp")
            self.assertEqual(code, 200)
            sc = r["family"]["sensor_circuit"]
            self.assertEqual([x["model"][:3] for x in sc["variants"]], ["S19", "S19"])
            self.assertTrue(sc["xp_vs_kpro"])
            self.assertTrue(sc["ics"][0]["links"][0]["url"].startswith("https://"))
            code, r = get("q=tmp75")
            self.assertIn("antminer-s19", [x["id"] for x in r["results"]])
            code, r = get("code=PIC sensor NG")
            self.assertEqual(r["hits"][0]["family"], "antminer-s19")
            code, r = get("")
            self.assertEqual(code, 200)
        finally:
            hub.stop()
            tmp.cleanup()

    def test_ui_and_packaging(self):
        import dashboard
        import nk_ui_repairkb
        self.assertIn("function nkRkbSensor", dashboard.DASHBOARD_HTML)
        self.assertIn("Temperature-sensor circuit", nk_ui_repairkb.RKB_JS)
        self.assertIn("Where sources disagree", nk_ui_repairkb.RKB_JS)
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        self.assertIn('"nk_s19sensor"', spec)
        self.assertIn('"nk_s19temp_tp"', spec)

    def test_no_identifiers_or_secrets(self):
        for f in ("nk_s19sensor.py", "nk_s19temp_tp.py", "test_v1190_s19sensor.py"):
            src = (ROOT / f).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"(?i)password\s*[:=]|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b|\b192\.168\.|\b10\.\d+\.\d+\.\d+|@[a-z0-9-]+\.[a-z]{2,}", src), f)


if __name__ == "__main__":
    unittest.main()
