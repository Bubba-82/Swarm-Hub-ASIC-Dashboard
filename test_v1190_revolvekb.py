"""v1.19.1: the Revolve Labs section of the Repair library (nk_repairkb_revolve + the generated rv_/rvm_ index entries)."""
import re
from pathlib import Path
import unittest

import nk_repairkb as kb
import nk_repairkb_index as idx
import nk_repairkb_revolve as rv
import nk_tpconfig

RV = [a for a in idx.ARTICLES if a.get("publisher") == "Revolve Labs"]


class IndexTests(unittest.TestCase):
    def test_counts_and_ids(self):
        self.assertEqual(len(RV), 343)
        ids = [a["id"] for a in idx.ARTICLES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sum(1 for a in RV if a["id"].startswith("rvm_")), rv.INVENTORY["model_sections"])
        self.assertEqual(sum(1 for a in RV if a["id"].startswith("rv_")), 141)
        self.assertEqual({a["id"][:2] for a in RV}, {"rv"})

    def test_urls_and_labels(self):
        for a in RV:
            self.assertRegex(a["url"], r"^https://(www\.revolvelabs\.ai/repairs/resources\?page=\d{1,2}|drive\.google\.com/uc\?export=download&id=[\w-]{20,60})$", a["id"])
            self.assertTrue(a["title"].startswith("Revolve Labs: "), a["id"])
            self.assertTrue(a["families"])
            for fid in a["families"]:
                self.assertIn(fid, kb.BY_ID, a["id"])
        pages = {int(re.search(r"page=(\d+)", a["url"]).group(1)) for a in RV if "page=" in a["url"]}
        self.assertEqual(pages, set(range(1, 22)))

    def test_sources_registered_with_publisher(self):
        for a in RV:
            self.assertEqual(kb.SOURCES[a["id"]]["publisher"], "Revolve Labs")
        self.assertEqual(kb.SOURCES["rv_resources"]["url"], "https://www.revolvelabs.ai/repairs/resources")
        self.assertEqual(kb.link_problems(), [])
        self.assertEqual(kb.publisher_counts()["Revolve Labs"], 343)

    def test_zeus_entries_untouched(self):
        z = [a for a in idx.ARTICLES if a.get("publisher") != "Revolve Labs"]
        self.assertEqual(len(z), 1027)
        self.assertTrue(all(a["url"].startswith("https://www.zeusbtc.com/") for a in z))


class ContentTests(unittest.TestCase):
    def test_new_families(self):
        for fid in ("auradine-teraflux", "whatsminer-immersion", "general-firmware-recovery"):
            f = kb.BY_ID[fid]
            self.assertTrue(f["workflow"] and f["symptoms"] and f["gaps"], fid)
        self.assertIn("auradine-teraflux", kb.families_for_text("Teraflux AT1500"))
        self.assertIn("whatsminer-immersion", kb.families_for_text("Whatsminer M36S++ immersion"))
        self.assertIn("general-firmware-recovery", kb.families_for_text("SD recovery image for the control board"))
        self.assertEqual(kb.BY_ID["auradine-teraflux"]["brand"], "Auradine")
        self.assertIn("Auradine", kb.brand_order())

    def test_merged_into_existing(self):
        self.assertTrue(any("level-shifter" in " ".join(s["steps"]) for s in kb.BY_ID["antminer-s19"]["symptoms"]))
        self.assertTrue(any("J:4" in s["symptom"] for s in kb.BY_ID["antminer-s9"]["symptoms"]))
        self.assertTrue(any("bricked" in s["symptom"] for s in kb.BY_ID["antminer-control-board"]["symptoms"]))
        self.assertTrue(any("air in the loop" in " ".join(s["causes"]) for s in kb.BY_ID["whatsminer-hydro"]["symptoms"]))
        self.assertTrue(any("restart" in s["symptom"] for s in kb.BY_ID["avalon-a10-a12"]["symptoms"]))
        self.assertGreaterEqual(len(kb.BY_ID["avalon-psu"]["symptoms"]), 5)
        for fid, add in rv.MERGE.items():
            for sid in add.get("links", []):
                self.assertIn(sid, kb.BY_ID[fid]["links"])
                self.assertIn(sid, kb.SOURCES)
        f = kb.BY_ID["antminer-s19"]
        self.assertEqual(len(f["symptoms"]), len({s["symptom"] for s in f["symptoms"]}))

    def test_codes(self):
        have = {(c["brand"], c["code"]) for c in kb.FAULT_CODES}
        for code in ("326", "329", "8000", "8010", "8020", "8400", "100001-100003", "5030-5032", "5070-5073", "5110-5112"):
            self.assertIn(("Whatsminer", code), have)
        self.assertIn(("Avalon", "BOOTBY 0x01-0x05"), have)
        for c in rv.FAULT_CODES:
            self.assertIn(c["family"], kb.BY_ID)
            self.assertEqual(kb.SOURCES[c["source"]]["publisher"], "Revolve Labs")
        self.assertTrue(kb.lookup_code("8400"))

    def test_bitmain_values_stay_off(self):
        self.assertFalse(nk_tpconfig.BITMAIN_VALUES)
        for fid, add in rv.MERGE.items():
            if add.get("facts"):
                self.assertFalse(kb.BY_ID[fid]["bitmain"], fid)
        for f in rv.FAMILIES:
            self.assertEqual([x for x in f["facts"] if x["source"].startswith("am_")], [])
        # community values come from non-Bitmain documents and say so
        for fid in ("whatsminer-hydro", "elphapex-dg1", "avalon-a13-a15", "avalon-psu", "avalon-a10-a12"):
            for x in rv.MERGE[fid]["facts"]:
                self.assertEqual(x["confidence"], "community")
                self.assertEqual(kb.SOURCES[x["source"]]["publisher"], "Revolve Labs")
        text = " ".join(str(v) for v in (rv.MERGE, rv.FAMILIES, rv.FAULT_CODES))
        self.assertNotRegex(text, r"(?i)\b\d+(\.\d+)?\s?(ohm|kohm|mV)\b")
        self.assertNotRegex(text, r"\b[RCQDU]\d{1,3}\b")  # no board designators

    def test_inventory_totals(self):
        i = rv.INVENTORY
        self.assertEqual(i["file_rows"], sum(i["file_types"].values()))
        self.assertEqual(i["downloadable"] + i["premium_locked"] + i["coming_soon"], i["file_rows"] + 0)
        self.assertIn("rights", i["terms"])
        cat = kb.catalog()
        self.assertEqual(cat["revolve"]["pages"], 21)
        self.assertTrue(any("revolvelabs.ai" in (l or {}).get("url", "") for l in cat["index_links"]))


class SearchTests(unittest.TestCase):
    def test_publisher_filter(self):
        r = kb.search_articles("Teraflux AT1500", publisher="Revolve Labs")
        self.assertTrue(r and all(a["publisher"] == "Revolve Labs" for a in r))
        z = kb.search_articles("S19j Pro", publisher=kb.PUBLISHER)
        self.assertTrue(z and all("zeusbtc.com" in a["url"] for a in z))
        r = kb.search_articles("S19 XP repair guide", publisher="Revolve Labs")
        self.assertTrue(any(a["kind"] == "repair guide (PDF)" for a in r))

    def test_answers_and_view(self):
        a = kb.answer_question("Teraflux AT1500 troubleshooting and repair")
        self.assertTrue(a["result"])
        self.assertIn("Auradine Teraflux", a["text"])
        self.assertLessEqual(len(a["text"]), kb.CHAT_LIMIT)
        self.assertIn("Revolve Labs", kb.render_family("avalon-psu"))
        v = kb.family_view("general-firmware-recovery")
        self.assertTrue(v["articles"] and all(x["publisher"] == "Revolve Labs" for x in v["articles"]))

    def test_every_family_text_fits_chat(self):
        for f in kb.FAMILIES:
            self.assertLessEqual(len(kb.render_family(f["id"])), kb.CHAT_LIMIT, f["id"])

    def test_ui_has_revolve_section(self):
        import nk_ui_repairkb as ui
        src = Path(ui.__file__).read_text()
        for s in ("Revolve Labs resources", "revolve_articles"):
            self.assertIn(s, src)
        import miner_hearth
        self.assertIn("revolve_articles", Path(miner_hearth.__file__).read_text())


class PrivacyTests(unittest.TestCase):
    def test_no_personal_strings(self):
        text = Path(rv.__file__).read_text() + " ".join(a["title"] for a in RV)
        self.assertNotRegex(text, r"@[\w-]+\.\w+")
        self.assertNotRegex(text, r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
        self.assertNotRegex(text, r"bc1[0-9a-z]{20,}")


if __name__ == "__main__":
    unittest.main()
