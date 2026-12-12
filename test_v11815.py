#!/usr/bin/env python3
"""Tests for Swarm Hub v1.18.1.5 (test build): pasted user-stats links that answer with a web page / NDJSON / BOM,
and block-found notifications without a machine.

All data is synthetic: addresses are made-up (valid-looking formats only), worker and machine names are invented,
and the pool APIs are local fakes.
"""

from __future__ import annotations

import json
import re
import time
import unittest
from pathlib import Path

import nk_userstats as U
from test_v1155_chta import Base, CHTA_ADDR, CHTA_SCRIPT, gamma_raw

ROOT = Path(__file__).resolve().parent
XEC = "ecash:qqqsyqcyq5rqwzqfpg9scrgwpugpzysnzsj7d7w4se"   # synthetic (hash of 1..20 bytes)
BTC = "1ExampleSyntheticNotReal0000000000"
HTML = b'<!DOCTYPE html><html lang="en"><head><meta charSet="utf-8"/><title>XEC Stats</title></head><body><div>stats</div></body></html>'
CK_USER = {"hashrate1m": "2T", "hashrate5m": "2T", "hashrate1hr": "2.1T", "hashrate1d": "2T", "workers": 3,
           "bestshare": 1234.5, "bestever": 99999, "worker": [{"workername": "addr.rig-a", "hashrate1hr": "1T"},
                                                              {"workername": "addr.rental-x", "hashrate1hr": "1T"}]}
USER = json.dumps(CK_USER).encode()


def fake_http(table: dict, calls: list):
    def http(url, headers, timeout):
        calls.append(url)
        v = table.get(url)
        if v is None:
            return 404, b'{"error": "not found"}'
        return v
    return http


class JsonReadingTests(unittest.TestCase):
    def test_ndjson_and_concatenated_objects(self):
        nd = b'{"runtime": 1, "Users": 2}\n{"hashrate1m": "1T", "hashrate5m": "1T", "hashrate1hr": "1T"}\n'
        self.assertEqual(len(U.json_values(nd)), 2)
        cat = b'{"runtime": 1}{"hashrate5m": "1T", "hashrate1hr": "1T"}'
        self.assertEqual(len(U.json_values(cat)), 2)
        st, _u, _n = U.read_custom_stats("https://pool.example/users/x", fake_http({"https://pool.example/users/x": (200, nd)}, []), time.time())
        self.assertEqual(st["format"], "ckpool")
        self.assertEqual(st["hashrates"][0][0], "5 min")

    def test_bom_and_text_plain_json(self):
        bom = b"\xef\xbb\xbf" + USER
        st, _u, _n = U.read_custom_stats("https://pool.example/u", fake_http({"https://pool.example/u": (200, bom)}, []), time.time())
        self.assertEqual(st["format"], "ckpool")
        self.assertEqual(len(st["workers"]), 2)

    def test_html_detection(self):
        self.assertTrue(U.looks_like_html(HTML))
        self.assertFalse(U.looks_like_html(USER))


class UrlMappingTests(unittest.TestCase):
    def alts(self, url):
        return [a["url"] for a in U.stats_page_alternatives(url)]

    def test_heliospool_stats_site(self):
        want = [f"https://stats-xec.heliospool.com/api/users/{XEC}"] + \
            [f"https://api-xec-{r}.heliospool.com/users/{XEC}" for r in ("us-west", "us-east", "eu-west", "au-south")]
        self.assertEqual(self.alts(f"https://stats-xec.heliospool.com/users/{XEC}"), want)
        self.assertEqual(self.alts(f"https://stats-xec.heliospool.com/users/{XEC.replace(':', '%3A')}"), want)

    def test_heliospool_website_with_address(self):
        want = [f"https://stats-xec.heliospool.com/api/users/{XEC}"] + \
            [f"https://api-xec-{r}.heliospool.com/users/{XEC}" for r in ("us-west", "us-east", "eu-west", "au-south")]
        self.assertEqual(self.alts(f"https://heliospool.com/dashboard/?address={XEC}"), want)
        self.assertEqual(self.alts("https://heliospool.com/dashboard/"), [])
        btc = self.alts(f"https://heliospool.com/dashboard/?coin=btc&address={BTC}")
        self.assertEqual(len(btc), 5)  # the stats site's own JSON + 4 regional APIs
        self.assertTrue(all("btc" in u.split(".heliospool")[0] for u in btc))

    def test_ckpool_and_public_pool(self):
        self.assertEqual(self.alts(f"https://solo.ckpool.org/?address={BTC}"), [f"https://solo.ckpool.org/users/{BTC}"])
        self.assertEqual(self.alts(f"https://solo.ckpool.org/users/{BTC}"), [])  # already the JSON link
        self.assertEqual(self.alts(f"https://web.public-pool.io/app/{BTC}"), [f"https://public-pool.io:40557/api/client/{BTC}"])

    def test_embedded_json_link(self):
        page = HTML.replace(b"</body>", b'<a href="/data/user.json">json</a><a href="https://other.example/x.json">x</a></body>')
        self.assertEqual(U.embedded_json_links(page, "https://pool.example/stats/me"), ["https://pool.example/data/user.json"])


class CustomReadTests(unittest.TestCase):
    def test_heliospool_stats_page_is_read_from_the_api(self):
        calls: list = []
        table = {f"https://stats-xec.heliospool.com/users/{XEC}": (200, HTML),
                 f"https://api-xec-eu-west.heliospool.com/users/{XEC}": (200, USER)}
        st, _u, note = U.read_custom_stats(f"https://stats-xec.heliospool.com/users/{XEC}", fake_http(table, calls), time.time())
        self.assertEqual(st["format"], "ckpool")
        self.assertIn("web page", note)
        self.assertIn("api-xec-eu-west", note)

    def test_public_pool_page_is_read_from_the_api(self):
        body = json.dumps({"workersCount": 1, "bestDifficulty": 5, "workers": [{"name": "w", "hashRate": 1e12}]}).encode()
        table = {f"https://web.public-pool.io/app/{BTC}": (200, HTML), f"https://public-pool.io:40557/api/client/{BTC}": (200, body)}
        st, _u, note = U.read_custom_stats(f"https://web.public-pool.io/app/{BTC}", fake_http(table, []), time.time())
        self.assertEqual(st["format"], "public-pool")

    def test_clear_error_for_unknown_web_page(self):
        with self.assertRaises(U.StatsError) as cm:
            U.read_custom_stats("https://pool.example/page", fake_http({"https://pool.example/page": (200, HTML)}, []), time.time())
        msg = str(cm.exception)
        self.assertEqual(cm.exception.kind, "html")
        self.assertIn("web page", msg)
        self.assertIn("Tried: https://pool.example/page", msg)
        self.assertIn("api-<coin>-<region>.heliospool.com/users/<address>", msg)

    def test_not_found_everywhere_says_404(self):
        with self.assertRaises(U.StatsError) as cm:
            U.read_custom_stats(f"https://stats-xec.heliospool.com/users/{XEC}", fake_http({f"https://stats-xec.heliospool.com/users/{XEC}": (200, HTML)}, []), time.time())
        self.assertEqual(cm.exception.kind, "not_found")
        self.assertIn("404", str(cm.exception))

    def test_test_button_returns_note(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            m = U.UserStatsManager(Path(td))
            table = {f"https://stats-xec.heliospool.com/users/{XEC}": (200, HTML),
                     f"https://api-xec-us-west.heliospool.com/users/{XEC}": (200, USER)}
            m.http = fake_http(table, [])
            r = m.test_custom({"url": f"https://stats-xec.heliospool.com/users/{XEC}", "name": "H"}, [])
            self.assertTrue(r["ok"], r)
            self.assertIn("web page", r["note"])



HELIOS_SITE = {"user": {"address": XEC, "authorised": "1796000000", "workers": [
    {"name": XEC + ".rig-a", "hashrate5m": "2100000000000", "hashrate1hr": "2000000000000", "hashrate1d": "1900000000000",
     "bestShare": "1234.5", "bestEver": "99999", "lastUpdate": "2026-12-07T23:40:00.000Z"},
    {"name": XEC + ".NiceHash-Rental.07", "hashrate5m": "500000000000", "hashrate1hr": "480000000000", "hashrate1d": "450000000000",
     "bestShare": "77", "bestEver": "88", "lastUpdate": "2026-12-01T00:00:00.000Z"}],
    "stats": [{"timestamp": "2026-12-07T23:45:00.000Z", "hashrate5m": "2600000000000", "hashrate1hr": "2480000000000",
               "hashrate1d": "2350000000000", "shares": "44493220000", "bestShare": "1234.5", "bestEver": "99999"},
              {"timestamp": "2026-12-07T22:45:00.000Z", "hashrate5m": "1", "hashrate1hr": "1", "hashrate1d": "1"}]},
    "blocks": [{"status": "confirmed", "height": 900001, "worker": "NiceHash-Rental.07", "device": "something"}],
    "poolStats": {"netdiff": 7767490000, "diff": 263.01, "accepted": 44493220000}, "historicalStats": []}


class HeliosStatsSiteTests(unittest.TestCase):
    """The HeliosPool stats site (Next.js page) reads its data from stats-<coin>.heliospool.com/api/users/<address>."""
    NOW = 1796687400.0  # 2026-12-07 23:50 UTC

    def test_parser(self):
        st = U.parse_helios_stats(HELIOS_SITE, self.NOW)
        self.assertEqual(st["format"], "helios-stats")
        self.assertEqual(dict((a, b) for a, b in st["hashrates"])["5 min"], 2.6e12)  # newest snapshot
        names = [w["name"] for w in st["workers"]]
        self.assertEqual(names, ["rig-a", "NiceHash-Rental.07"])  # worker names as the pool lists them
        self.assertTrue(st["workers"][0]["online"])
        self.assertFalse(st["workers"][1]["online"])  # last update a week ago
        self.assertEqual(st["workers_total"], 2)
        self.assertEqual(st["best_ever"], 99999)
        with self.assertRaises(U.StatsError):
            U.parse_helios_stats({"user": {"address": XEC}}, self.NOW)

    def test_stats_page_is_read_from_the_stats_site_api(self):
        calls: list = []
        table = {f"https://stats-xec.heliospool.com/users/{XEC}": (200, HTML),
                 f"https://stats-xec.heliospool.com/api/users/{XEC}": (200, json.dumps(HELIOS_SITE).encode())}
        st, _u, note = U.read_custom_stats(f"https://stats-xec.heliospool.com/users/{XEC}", fake_http(table, calls), self.NOW)
        self.assertEqual(st["format"], "helios-stats")
        self.assertIn("stats-xec.heliospool.com/api/users", note)
        self.assertFalse(any("api-xec-" in c for c in calls), calls)  # regional APIs not needed

    def test_pasted_stats_site_api_link_is_read_directly(self):
        url = f"https://stats-xec.heliospool.com/api/users/{XEC.replace(':', '%3A')}"
        st, _u, note = U.read_custom_stats(url, fake_http({url: (200, json.dumps(HELIOS_SITE).encode())}, []), self.NOW)
        self.assertEqual(st["format"], "helios-stats")
        self.assertEqual(note, "")

    def test_falls_back_to_regional_api(self):
        table = {f"https://stats-xec.heliospool.com/users/{XEC}": (200, HTML),
                 f"https://stats-xec.heliospool.com/api/users/{XEC}": (404, b'{"error":"User not found"}'),
                 f"https://api-xec-us-east.heliospool.com/users/{XEC}": (200, USER)}
        st, _u, note = U.read_custom_stats(f"https://stats-xec.heliospool.com/users/{XEC}", fake_http(table, []), self.NOW)
        self.assertEqual(st["format"], "ckpool")

    def test_page_scripts_are_not_tried_as_json(self):
        page = HTML.replace(b"</body>", b'<script src="/_next/static/chunks/app/users/%5Baddress%5D/page-abc.js"></script></body>')
        self.assertEqual(U.embedded_json_links(page, f"https://stats-xec.heliospool.com/users/{XEC}"), [])

class BlockNotificationTests(Base):
    def _register(self, name="Axe One", worker="gamma1"):
        cfg = self.cfg(name)
        self.poll(cfg, gamma_raw(user=CHTA_ADDR + "." + worker))
        return cfg

    def block_events(self):
        return [e for e in self.hub.events if str(e.get("kind", "")).startswith("block_")]

    def test_rental_worker_is_kept_and_no_machine_is_named(self):
        self._register("Axe One", "gamma1")
        h = self.chta.mine(1, pays=CHTA_SCRIPT, ts=self.clk.t - 20)
        self.pool.add("blocks.pending.json", self.clk.t - 20, h, worker="NiceHash-Rental.07")
        self.ticks(1)
        p = self.msgs("Block Found")
        self.assertEqual(len(p), 1, self.sent)
        self.assertIn("Worker: NiceHash-Rental.07", p[0])
        self.assertNotIn("Machine:", p[0])
        self.assertNotIn("Axe One", p[0])
        for e in self.block_events():
            self.assertNotIn("Machine:", e["message"])
            self.assertNotIn("Axe One", e["title"])

    def test_pool_block_without_worker_does_not_borrow_the_machine_worker(self):
        self._register("Axe One", "gamma1")
        h = self.chta.mine(1, pays=CHTA_SCRIPT, ts=self.clk.t - 20)
        self.pool.add("blocks.pending.json", self.clk.t - 20, h, worker="")
        self.ticks(1)
        p = self.msgs("Block Found")
        self.assertEqual(len(p), 1, self.sent)
        self.assertIn("Worker: not reported by the pool", p[0])
        self.assertNotIn("gamma1", p[0])

    def test_miner_block_also_has_no_machine_line_but_keeps_worker(self):
        cfg = self.cfg("Axe One")
        self.poll(cfg, gamma_raw())
        self.poll(cfg, gamma_raw())
        self.chta.mine(1, pays=CHTA_SCRIPT)
        self.poll(cfg, gamma_raw(blockFound=1, showNewBlock=True))
        self.ticks(2)
        p = self.msgs("Block Found")
        self.assertTrue(p, self.sent)
        for m in p:
            self.assertNotIn("Machine:", m)
            self.assertIn("Worker: gamma1", m)

    def test_test_notification_has_no_machine(self):
        code, body, _ = self.hub.handle("POST", "/api/nk/test-webhook", "", b'{"kind":"block"}', False)
        self.assertEqual(code, 200, body)
        sent = [p["content"] for u, p in self.sent]
        self.assertTrue(any("TEST: Block Found" in m for m in sent), sent)
        for m in sent:
            self.assertNotIn("Machine:", m)


class BlockEverywhereTests(Base):
    """The same block seen through every channel: banner / toast, webhook, daily report, AI facts."""

    def test_no_machine_in_banner_toast_webhook_report_or_ai(self):
        import nk_ai
        cfg = self.cfg("Axe One")
        self.poll(cfg, gamma_raw(user=CHTA_ADDR + ".gamma1"))
        h = self.chta.mine(1, pays=CHTA_SCRIPT, ts=self.clk.t - 20)
        self.pool.add("blocks.pending.json", self.clk.t - 20, h, worker="rental-77")
        self.ticks(4)
        evs = [e for e in self.hub.events if e["kind"].startswith("block_")]
        self.assertTrue(evs)
        for e in evs:
            self.assertEqual(e["device"], "", e)
            self.assertNotIn("Axe One", e["title"] + e["message"])
            self.assertIn("Worker: rental-77", e["message"])
        for _u, p in self.sent:
            self.assertNotIn("Axe One", p["content"])
            self.assertNotIn("Machine", p["content"])
        snap = {"devices": [{"name": "Axe One", "online": True, "type": "gamma"}], "events": [dict(e, ts=self.clk.t) for e in evs],
                "tuning": [], "faults": {}, "nodes": {}, "bests": {}}
        ctx = nk_ai.build_context(snap, now=self.clk.t)
        rep = nk_ai.plain_report(snap, now=self.clk.t)
        for text in (ctx, rep):
            for line in text.splitlines():
                if "lock" in line:
                    self.assertNotIn("Axe One", line, line)
                    self.assertNotIn("Machine:", line)
        self.assertIn("rental-77", ctx)

    def test_internal_candidate_is_not_attached_to_the_only_machine(self):
        self.poll(self.cfg("Axe One"), gamma_raw(user=CHTA_ADDR + ".gamma1"))
        h = self.chta.mine(1, pays=CHTA_SCRIPT, ts=self.clk.t - 20)
        self.pool.add("blocks.pending.json", self.clk.t - 20, h, worker="rental-77")
        self.ticks(1)
        cand = [c for c in self.hub.blocks.candidates if c.get("block_height") == h][0]
        self.assertNotEqual(cand["device"], "Axe One")
        self.assertEqual(cand["pool_worker"], "rental-77")

    def test_matching_worker_still_merges_with_the_miner_report_but_names_no_machine(self):
        cfg = self.cfg("Axe One")
        self.poll(cfg, gamma_raw(user=CHTA_ADDR + ".gamma1"))
        h = self.chta.mine(1, pays=CHTA_SCRIPT, ts=self.clk.t - 20)
        self.pool.add("blocks.pending.json", self.clk.t - 20, h, worker="gamma1")
        self.ticks(1)
        p = self.msgs("Block Found")
        self.assertEqual(len(p), 1, self.sent)
        self.assertIn("Worker: gamma1", p[0])
        self.assertNotIn("Axe One", p[0])


class ReleaseTests(unittest.TestCase):
    def test_version_matches_the_program(self):  # v1.18.1.6: version-agnostic
        v = (ROOT / "VERSION").read_text().strip()
        self.assertIn(f'PROGRAM_VERSION = "{v}"', (ROOT / "autotune.py").read_text())

    def test_config_ships_without_devices(self):
        cfg = json.loads((ROOT / "config.json").read_text())
        self.assertEqual(cfg["devices"], [])

    def test_step_interval_unchanged(self):
        self.assertIn("min_interval_sec: float = 60.0", (ROOT / "autotune.py").read_text())

    def test_update_builder_exists(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1190_update as b  # v1.19.0 repo cleanup: the older per-release builders were removed
        self.assertEqual((b.VERSION, b.MIN_APP), ("1.19.0", "1.18.0"))
        for f in ("nk_userstats.py", "miner_hearth.py", "nk_ui.py", "nk_ui11811.py"):
            self.assertIn(f, b.APP_FILES)
        for f in ("nk_update.py", "miner_dashboard.py"):
            self.assertNotIn(f, b.APP_FILES)

if __name__ == "__main__":
    unittest.main()
