"""v1.18.1.1 (test build) tests: pool user stats (adapters, formats, dedupe, backoff, privacy, hub, UI) and four-number
versions in the updater. Only synthetic values and public test vectors (BIP173) are used; no network access."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import autotune
import dashboard
import miner_hearth
import nk_compat
import nk_faults
import nk_update
import nk_userstats as U
from test_autotune import FakeEsplora, antminer_cfg, gamma_cfg, reading

ROOT = Path(__file__).resolve().parent
T0 = 1_800_000_000.0
BTC = "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4"      # BIP173 test vector
BTC2 = "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"     # public example address
XEC = "ecash:qp" + "z" * 39 + "9"                       # synthetic cashaddr-shaped string
XEC_BARE = XEC.split(":", 1)[1]


class FakeHttp:
    """url -> (status, body) by exact URL or by regex; records calls."""

    def __init__(self, routes=None):
        self.routes = dict(routes or {})
        self.calls = []
        self.lock = threading.Lock()

    def __call__(self, url, headers, timeout):
        with self.lock:
            self.calls.append(url)
        for k, v in self.routes.items():
            if k == url or (k.startswith("re:") and re.fullmatch(k[3:], url)):
                if isinstance(v, Exception):
                    raise v
                st, body = v
                return st, body if isinstance(body, bytes) else json.dumps(body).encode()
        return 404, b'{"error": "not found"}'


def ck_user(h5="1.2T", h1="1.1T", workers=None, best=1000.0, bestever=5e9, last=T0 - 30):
    return {"hashrate1m": h5, "hashrate5m": h5, "hashrate1hr": h1, "hashrate1d": "1T", "hashrate7d": "900G", "lastshare": int(last),
            "workers": len(workers or []), "shares": 12345.0, "bestshare": best, "bestever": bestever, "authorised": int(T0 - 86400),
            "worker": workers or []}


def ck_worker(addr, name, h5="600G", h1="550G", last=T0 - 20):
    return {"workername": f"{addr}.{name}", "hashrate1m": h5, "hashrate5m": h5, "hashrate1hr": h1, "hashrate1d": "500G", "hashrate7d": "480G",
            "lastshare": int(last), "shares": 10.0, "bestshare": 10.0, "bestever": 2e9, "useragent": "bitaxe"}


def dev(name, url, user, hs=None, port=None):
    return {"name": name, "pool_url": url, "pool_port": port, "pool_user": user, "hashrate_hs": hs}


class VersionTests(unittest.TestCase):
    def test_four_number_versions_compare(self):
        for vt in (nk_update.version_tuple, autotune._version_tuple):
            self.assertGreater(vt("1.18.1.1"), vt("1.18.1"))
            self.assertLess(vt("1.18.1.1"), vt("1.19.1"))
            self.assertEqual(vt("1.18.1"), vt("1.18.1.0"))
            self.assertGreater(vt("1.18.1.2"), vt("1.18.1.1"))
        self.assertEqual(autotune.APP_VERSION, "1.19.1")

    def _pkg(self, version, min_app="", max_app=""):
        import io
        import zipfile
        buf = io.BytesIO()
        import hashlib
        body = b"X = 1\n"
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("manifest.json", json.dumps({"format": "miner-hearth-update", "format_version": 1, "version": version,
                                                    "min_app_version": min_app, "max_app_version": max_app, "title": "t",
                                                    "files": {"app/nk_testmod.py": {"sha256": hashlib.sha256(body).hexdigest(), "size": len(body)}}}))
            z.writestr("app/nk_testmod.py", body)
            pass
        return buf.getvalue()

    def test_update_min_and_max_with_test_builds(self):
        rep = nk_update.inspect_package(self._pkg("1.18.1.1", "1.18.1"), "1.18.1")
        self.assertEqual(rep["version"], "1.18.1.1")
        with self.assertRaises(nk_update.UpdateError):
            nk_update.inspect_package(self._pkg("1.18.1.1", "1.18.1"), "1.18.0")
        nk_update.inspect_package(self._pkg("1.19.1", "1.18.1.1"), "1.18.1.1")
        with self.assertRaises(nk_update.UpdateError):
            nk_update.inspect_package(self._pkg("1.19.1", "1.18.1.1"), "1.18.1")
        with self.assertRaises(nk_update.UpdateError):
            nk_update.inspect_package(self._pkg("1.18.2", "1.18.0", "1.18.1"), "1.18.1.1")

    def test_running_version_with_a_test_build_overlay(self):
        with tempfile.TemporaryDirectory() as d:
            um = nk_update.UpdateManager(Path(d), "1.18.1")
            um.running_version = "1.18.1.1"
            self.assertEqual(um._running(), "1.18.1.1")
            um.running_version = "1.18.0"
            self.assertEqual(um._running(), "1.18.1")

    def test_import_check_sees_modules_the_program_already_loaded(self):
        import types
        self.assertTrue(nk_update.program_has_module("struct"))
        fake = types.ModuleType("nk_fake_loaded")
        fake.__file__ = "C:/MH/userdata/updates/current/app/nk_fake_loaded.py"
        sys.modules["nk_fake_loaded"] = fake
        try:
            self.assertFalse(nk_update.program_has_module("nk_fake_loaded"))  # brought by a live update, not the program
            fake.__file__ = "C:/MH/_internal/nk_fake_loaded.pyc"
            self.assertTrue(nk_update.program_has_module("nk_fake_loaded"))
        finally:
            sys.modules.pop("nk_fake_loaded", None)

    def test_the_package_never_needs_struct_from_the_1181_check(self):
        files = {"app/autotune.py": (ROOT / "autotune.py").read_bytes(), "app/nk_userstats.py": (ROOT / "nk_userstats.py").read_bytes()}
        self.assertNotIn("struct", nk_update.package_imports(files))

    def test_version_is_not_masked_as_an_ip_address(self):
        out = nk_faults.redact({"app_version": autotune.APP_VERSION, "msg": "seen at 198.51.100.23 by v" + autotune.APP_VERSION})
        self.assertEqual(out["app_version"], "1.19.1")
        self.assertIn("198.51.100.x", out["msg"])
        self.assertIn("v1.19.1", out["msg"])
        self.assertFalse(nk_compat._is_public_ipv4("1.19.1"))

    def test_update_builder_targets_the_1181_exe(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1191_update as b  # v1.19.0 repo cleanup: the older per-release builders were removed
        self.assertEqual((b.VERSION, b.MIN_APP), ("1.19.1", "1.18.0"))
        for f in ("nk_userstats.py", "nk_ui11811.py", "miner_hearth.py", "dashboard.py", "autotune.py", "nk_faults.py", "nk_compat.py"):
            self.assertIn(f, b.APP_FILES)
        for f in ("nk_update.py", "miner_dashboard.py"):
            self.assertNotIn(f, b.APP_FILES)

class MatchTests(unittest.TestCase):
    def setUp(self):
        self.m = U.UserStatsManager(None, http=FakeHttp())

    def plan(self, *devs):
        self.m.plan(list(devs))
        return {g["adapter"].id: g for g in self.m.groups.values()}, self.m.unsupported

    def test_builtin_pools_are_found_from_the_stratum_host(self):
        g, uns = self.plan(dev("a", "stratum+tcp://xec.heliospool.com", f"{XEC}.w1", port=3335),
                           dev("b", "stratum+tcp://eusolo.ckpool.org:3333", f"{BTC}.rig"),
                           dev("c", "stratum+tcp://solo.cat:3333", BTC2),
                           dev("d", "mine.ocean.xyz:3334", f"{BTC}.x"),
                           dev("e", "stratum+tcp://eu2.solopool.org", f"{XEC}.1", port=8001),
                           dev("f", "stratum+tcp://public-pool.io:21496", f"{BTC}.n"),
                           dev("g", "stratum+tcp://192.168.50.9:2018", f"{BTC}.u"),
                           dev("h", "stratum+tcp://pool.example.net:3333", f"{BTC}.z"))
        self.assertEqual(g["heliospool"]["ctx"], {"coin": "xec"})
        self.assertEqual(g["ckpool-solo"]["ctx"], {"server": "eusolo"})
        self.assertIn("solo-cat", g)
        self.assertIn("ocean", g)
        self.assertEqual(g["solopool"]["ctx"]["coins"][0], "xec")
        pub = [x for x in self.m.groups.values() if x["adapter"].id == "public-pool" and not x["ctx"].get("local")][0]
        self.assertEqual(pub["ctx"]["bases"][0], "https://public-pool.io:40557")
        self.assertEqual(list(uns), ["pool.example.net:3333"])
        local = [x for x in self.m.groups.values() if x["adapter"].id == "public-pool" and x["ctx"].get("local")][0]
        self.assertEqual(local["ctx"]["bases"][:2], ["http://192.168.50.9:2019", "http://192.168.50.9:3334"])

    def test_same_address_shares_one_request(self):
        http = FakeHttp({f"re:https://api-xec-us-west\\.heliospool\\.com/users/.*": (200, ck_user(workers=[ck_worker(XEC, "w1"), ck_worker(XEC, "w2")]))})
        m = U.UserStatsManager(None, http=http, clock=lambda: T0)
        m.async_poll = False
        m.poll([dev("a", "xec.heliospool.com", f"{XEC}.w1", 6e11), dev("b", "xec.heliospool.com", f"{XEC}.w2", 6e11)], {"enabled": True}, T0)
        self.assertEqual(len(m.groups), 1)
        self.assertEqual(len([c for c in http.calls if "/users/" in c]), 4)  # one per HeliosPool region, not per machine
        m.poll([dev("a", "xec.heliospool.com", f"{XEC}.w1"), dev("b", "xec.heliospool.com", f"{XEC}.w2")], {"enabled": True}, T0 + 10)
        self.assertEqual(len(http.calls), 4)  # cached until the interval has passed

    def test_solopool_region_host_uses_the_address_coin(self):
        g, _ = self.plan(dev("e", "stratum+tcp://us1.solopool.org:9999", BTC))
        self.assertEqual(g["solopool"]["ctx"]["coins"][0], "btc")


class AdapterTests(unittest.TestCase):
    def run_one(self, d, routes, now=T0):
        http = FakeHttp(routes)
        m = U.UserStatsManager(None, http=http, clock=lambda: now)
        m.async_poll = False
        m.poll([d], {"enabled": True}, now, force=True)
        st = m.public_status({"enabled": True})
        return st, http

    def test_heliospool_adds_up_the_regions(self):
        w = ck_worker(XEC, "w1", "600G", "500G")
        routes = {f"https://api-xec-us-west.heliospool.com/users/{XEC}": (404, b'{"error": "not found"}'),
                  f"re:https://api-xec-(us-west|us-east|eu-west|au-south)\\.heliospool\\.com/users/{XEC}": (404, b"{}"),
                  f"https://api-xec-us-west.heliospool.com/users/{XEC_BARE}": (200, ck_user("1T", "1T", [w])),
                  f"https://api-xec-eu-west.heliospool.com/users/{XEC_BARE}": (200, ck_user("0.5T", "0.4T", [w], bestever=7e9)),
                  }
        st, http = self.run_one(dev("a", "xec.heliospool.com", f"{XEC}.w1", 1.0e12), routes)
        a = st["accounts"][0]
        self.assertTrue(a["ok"], a)
        s = a["stats"]
        self.assertAlmostEqual(dict(s["hashrates"])["1 h"], 1.4e12)
        self.assertEqual(s["best_ever"], 7e9)
        self.assertEqual(s["servers"], 2)
        self.assertEqual(s["workers"][0]["hashrate_cmp"], 1.0e12)  # the same worker on two servers is added up
        self.assertEqual(a["pool"], "HeliosPool · XEC")
        p = st["devices"]["a"]
        self.assertEqual((p["how"], p["window"], p["diff_pct"]), ("worker", "1 h", 0.0))

    def test_ckpool_solo(self):
        st, http = self.run_one(dev("b", "solo.ckpool.org:3333", f"{BTC}.rig", 2e12),
                                {f"https://solo.ckpool.org/users/{BTC}": (200, ck_user("1.9T", "1.8T", [ck_worker(BTC, "rig", "1.9T", "1.8T")]))})
        s = st["accounts"][0]["stats"]
        self.assertEqual(s["format"], "ckpool")
        self.assertEqual([x[0] for x in s["hashrates"]], ["5 min", "1 h", "1 day", "7 days"])
        self.assertEqual(st["devices"]["b"]["diff_pct"], -10.0)
        self.assertEqual(http.calls, [f"https://solo.ckpool.org/users/{BTC}"])  # bare address, no worker in the path

    def test_ocean(self):
        a = BTC
        routes = {f"https://api.ocean.xyz/v1/statsnap/{a}": (200, {"result": {"hashrate_60s": "2000000000000", "hashrate_300s": "1900000000000",
                                                                             "lastest_share_ts": str(int(T0 - 5)), "shares_in_tides": "123456",
                                                                             "unpaid": "0.00012345", "estimated_total_earn_next_block": "0.00000321"}}),
                  f"https://api.ocean.xyz/v1/user_hashrate_full/{a}": (200, {"result": {"workers": {"rig": [{"hashrate_300s": "1900000000000", "hashrate_3600s": "1800000000000"}]},
                                                                                    "user_hashrate": {"hashrate_300s": "1900000000000", "hashrate_3600s": "1800000000000",
                                                                                                      "hashrate_86400s": "1700000000000", "active_worker_count": 1}}}),
                  f"https://api.ocean.xyz/v1/earnpay/{a}": (200, {"result": {"payouts": [{"ts": "2026-11-28T10:00:00", "total_satoshis_net_paid": 54321}]}}),
                  "https://api.ocean.xyz/v1/blocks": (200, {"result": {"blocks": [{"username": a, "ts": "2026-11-27T01:00:00"}, {"username": BTC2, "ts": "2026-11-27T02:00:00"}]}})}
        st, _ = self.run_one(dev("d", "mine.ocean.xyz", f"{a}.rig", 2e12), routes)
        s = st["accounts"][0]["stats"]
        self.assertEqual(dict(s["hashrates"])["1 day"], 1.7e12)
        self.assertEqual(s["unpaid"], 0.00012345)
        self.assertEqual(s["last_payout"]["amount"], 0.00054321)
        self.assertEqual(s["blocks_found"], 1)
        self.assertEqual(st["devices"]["d"]["how"], "worker")

    def test_solopool(self):
        body = {"hashrate": 3.0e12, "averageHashrate": 2.9e12, "onlineWorkers": 1, "offlineWorkers": 0, "totalWorkers": 1, "lastShare": int(T0 - 9),
                "roundShares": 1000, "bestShare": 4.5e8, "totalBlocks": 2, "lastBlockTime": int(T0 - 3600),
                "workers": {"1": {"hr": 3.0e12, "avgHr": 2.9e12, "lastShare": int(T0 - 9), "offline": False}}}
        st, http = self.run_one(dev("e", "eu2.solopool.org", f"{XEC}.1", 2.9e12, port=7001), {f"https://xec.solopool.org/api/miners/{XEC}": (200, body)})
        s = st["accounts"][0]["stats"]
        self.assertEqual((s["blocks_found"], s["best_session"], s["hashrate_cmp_label"]), (2, 4.5e8, "average"))
        self.assertEqual(st["devices"]["e"]["diff_pct"], 0.0)

    def test_public_pool_and_self_hosted(self):
        body = {"bestDifficulty": "123456.7", "workersCount": 2, "workers": [
            {"sessionId": "a1", "name": "nerd", "bestDifficulty": "100.00", "hashRate": 4.0e11, "startTime": "2026-11-29T00:00:00.000Z", "lastSeen": "2026-11-29T15:00:00.000Z"},
            {"sessionId": "a2", "name": "nerd", "bestDifficulty": "50.00", "hashRate": 1.0e11, "startTime": "2026-11-29T00:00:00.000Z", "lastSeen": "2026-11-29T15:01:00.000Z"}]}
        st, _ = self.run_one(dev("f", "public-pool.io:21496", f"{BTC}.nerd", 5e11), {f"https://public-pool.io:40557/api/client/{BTC}": (200, body)})
        s = st["accounts"][0]["stats"]
        self.assertEqual((s["workers"][0]["hashrate"], s["best_ever"], s["workers_total"]), (5.0e11, 123456.7, 2))
        st2, http = self.run_one(dev("g", "192.168.50.9:2018", f"{BTC}.nerd", 5e11), {f"http://192.168.50.9:2019/api/client/{BTC}": (200, body)})
        self.assertTrue(st2["accounts"][0]["ok"])
        st3, http3 = self.run_one(dev("h", "192.168.50.10:3333", f"{BTC}.x"), {})
        self.assertEqual(st3["accounts"], [])
        self.assertEqual(st3["unsupported"][0]["host"], "192.168.50.10")


class BehaviourTests(unittest.TestCase):
    def setUp(self):
        self.now = [T0]
        self.http = FakeHttp({f"https://solo.ckpool.org/users/{BTC}": (200, ck_user())})
        self.m = U.UserStatsManager(None, http=self.http, clock=lambda: self.now[0])
        self.m.async_poll = False
        self.devs = [dev("b", "solo.ckpool.org:3333", BTC, 1.1e12)]

    def poll(self, dt=0, force=False):
        self.now[0] += dt
        return self.m.poll(self.devs, {"enabled": True, "interval_sec": 300}, self.now[0], force=force)

    def test_off_by_default_and_nothing_is_fetched(self):
        self.assertFalse(U.default_settings()["enabled"])
        self.assertFalse(self.m.poll(self.devs, {}, T0))
        self.assertEqual(self.http.calls, [])
        self.assertEqual(U.normalize_settings({"interval_sec": 5})["interval_sec"], 60)

    def test_interval_backoff_and_last_good_values(self):
        self.poll()
        self.assertEqual(len(self.http.calls), 1)
        self.poll(120)
        self.assertEqual(len(self.http.calls), 1)
        self.http.routes[f"https://solo.ckpool.org/users/{BTC}"] = (500, b"oops")
        self.poll(200)
        a = self.m.public_status({"enabled": True})["accounts"][0]
        self.assertFalse(a["ok"])
        self.assertIsNotNone(a["stats"])  # last good values stay, with their age
        self.assertAlmostEqual(a["age_sec"], 320)
        self.assertEqual(len(self.http.calls), 2)
        self.poll(100)
        self.assertEqual(len(self.http.calls), 2)  # backing off after the error
        self.http.routes[f"https://solo.ckpool.org/users/{BTC}"] = (200, ck_user())
        self.poll(300)
        self.assertEqual(len(self.http.calls), 3)
        self.assertTrue(self.m.public_status({"enabled": True})["accounts"][0]["ok"])
        self.http.routes[f"https://solo.ckpool.org/users/{BTC}"] = (429, b"slow down")
        self.poll(1200)
        rec = self.m.cache[next(iter(self.m.groups))]
        self.assertGreaterEqual(rec["next_try"] - self.now[0], U.RATE_LIMIT_WAIT)

    def test_not_found_waits_and_says_so(self):
        self.http.routes.clear()
        self.poll()
        a = self.m.public_status({"enabled": True})["accounts"][0]
        self.assertIn("no stats for this address", a["error"])
        self.assertGreaterEqual(a["next_try_sec"], U.NOT_FOUND_WAIT)

    def test_network_errors_never_show_the_address(self):
        self.http.routes[f"https://solo.ckpool.org/users/{BTC}"] = U.StatsError(f"boom {BTC}", "error")
        with self.assertLogs("autotune.minerhearth.userstats", "INFO") as logs:
            self.poll()
        a = self.m.public_status({"enabled": True})["accounts"][0]
        self.assertNotIn(BTC, a["error"])
        self.assertNotIn(BTC, "\n".join(logs.output))

    def test_status_and_diagnostics_hide_addresses(self):
        self.m.store.entries.append(U.validate_custom({"name": "Lit", "url": f"https://pool.example.net/api/{BTC}"}))
        self.poll()
        st = json.dumps(self.m.public_status({"enabled": True}), ensure_ascii=False)
        self.assertNotIn(BTC, st)
        self.assertIn("bc1q…f3t4", st)
        diag = json.dumps(self.m.diagnostics({"enabled": True}), ensure_ascii=False)
        self.assertNotIn(BTC, diag)
        self.assertNotIn("bc1q…f3t4", diag)
        self.assertNotIn('"worker"', diag)
        self.assertIn("address hidden", diag)
        self.assertNotIn(BTC, json.dumps(self.m.store.public(remote=True)))

    def test_pool_sees_matching(self):
        http = FakeHttp({f"https://solo.ckpool.org/users/{BTC}": (200, ck_user(workers=[ck_worker(BTC, "a", "1T", "1T"), ck_worker(BTC, "b", "1T", "0.5T")]))})
        m = U.UserStatsManager(None, http=http, clock=lambda: T0)
        m.async_poll = False
        m.poll([dev("A", "solo.ckpool.org", f"{BTC}.a", 1e12), dev("B", "solo.ckpool.org", f"{BTC}.b", 1e12), dev("C", "solo.ckpool.org", f"{BTC}.c", 1e12)],
               {"enabled": True}, T0)
        d = m.public_status({"enabled": True})["devices"]
        self.assertEqual(d["A"]["diff_pct"], 0.0)
        self.assertEqual(d["B"]["diff_pct"], -50.0)
        self.assertFalse(d["C"]["matched"])


class CustomPoolTests(unittest.TestCase):
    def test_validation(self):
        with self.assertRaises(U.StatsError):
            U.validate_custom({"url": "ftp://x"})
        with self.assertRaises(U.StatsError):
            U.validate_custom({"url": "https://pool.example.net/api/{address}"})  # which machines? needs the stratum host
        e = U.validate_custom({"url": "https://pool.example.net/api/{address}", "match_host": "stratum+tcp://*.example.net", "mapping": "hashrate_1h = a.b\nnope = c"})
        self.assertEqual((e["match_host"], e["mapping"]), ("*.example.net", {"hashrate_1h": "a.b"}))
        self.assertTrue(U.host_matches("*.example.net", "eu.example.net", 3333))
        self.assertFalse(U.host_matches("pool.example.net:4444", "pool.example.net", 3333))

    def test_format_sniffing(self):
        now = T0
        self.assertEqual(U.sniff(ck_user(), now)[0]["format"], "ckpool")
        self.assertEqual(U.sniff({"bestDifficulty": 1, "workersCount": 0, "workers": []}, now)[0]["format"], "public-pool")
        self.assertEqual(U.sniff({"currentHashrate": 5, "hashrate": 4, "workersOnline": 1, "workers": {"r": {"hr": 5}}, "stats": {"blocksFound": 3}}, now)[0]["blocks_found"], 3)
        mc = U.sniff({"pendingShares": 10, "pendingBalance": 0.5, "totalPaid": 2, "lastPayment": "2026-11-28T00:00:00Z",
                      "performance": {"workers": {"rig": {"hashrate": 7e11}}}}, now)[0]
        self.assertEqual((mc["format"], mc["unpaid"], mc["hashrate_cmp"]), ("miningcore", 0.5, 7e11))
        nomp = U.sniff({"miner": "x", "totalHash": 9e11, "balance": 0.1, "paid": 1.0, "workers": {"x.r1": {"hashrate": 9e11}}}, now)[0]
        self.assertEqual((nomp["format"], nomp["workers"][0]["name"]), ("nomp", "r1"))
        st, m = U.sniff({"data": {"hashrate5m": "2.5T", "hashrate_24h": 2e12, "workersOnline": 3, "balance": "0.01", "bestShare": 77, "blocksFound": 1}}, now)
        self.assertEqual(st["format"], "json")
        self.assertEqual(m["hashrate_5m"], "data.hashrate5m")
        self.assertEqual((st["workers_online"], st["unpaid"], st["best_session"], st["blocks_found"]), (3, 0.01, 77.0, 1))
        st2, _ = U.sniff({"r": {"h": 2.5}}, now, {"hashrate_1h": "r.h", "hashrate_unit": "TH/s"}, "json")
        self.assertEqual(st2["hashrate_cmp"], 2.5e12)

    def test_custom_pool_end_to_end_with_saved_mapping(self):
        with tempfile.TemporaryDirectory() as d:
            http = FakeHttp({f"https://pool.example.net/api/accounts/{BTC}?w=rig": (200, {"stats": {"hashrate1h": "1.5T", "workersActive": 1, "unpaidBalance": 0.2}})})
            m = U.UserStatsManager(Path(d), http=http, clock=lambda: T0)
            m.async_poll = False
            ent = m.store.upsert({"name": "Example", "url": "https://pool.example.net/api/accounts/{address}?w={worker}", "match_host": "pool.example.net"})
            devs = [dev("x", "stratum+tcp://pool.example.net:3333", f"{BTC}.rig", 1.5e12)]
            t = m.test_custom(dict(ent), devs)
            self.assertTrue(t["ok"], t)
            self.assertIn("hashrate_1h = stats.hashrate1h", t["mapping_text"])
            m.poll(devs, {"enabled": True}, T0)
            a = m.public_status({"enabled": True})["accounts"][0]
            self.assertEqual((a["pool"], a["stats"]["unpaid"]), ("Example", 0.2))
            saved = json.loads((Path(d) / U.FILE_NAME).read_text())["custom"][0]
            self.assertEqual(saved["detected_format"], "json")
            self.assertEqual(saved["mapping"]["hashrate_1h"], "stats.hashrate1h")
            self.assertNotIn(BTC, (Path(d) / U.FILE_NAME).read_text())  # the link has {address}, not the address


class HubTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = [T0]
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: self.now[0])
        self.hub.settings.update({"blocks": {"enabled": False}})
        self.http = FakeHttp({f"https://solo.ckpool.org/users/{BTC}": (200, ck_user(workers=[ck_worker(BTC, "rig", "1T", "1T")]))})
        self.hub.userstats.http = self.http
        self.hub.userstats.async_poll = False

        class Shared:
            lock = threading.RLock()
            def update_device(self, name, patch):
                pass

            snapshots = {"Ant-U": {"name": "Ant-U", "hashrate_hs": 1.25e12, "online": True}}
        self.hub.shared = Shared()

    def tearDown(self):
        self.tmp.cleanup()

    def test_off_by_default_then_on(self):
        cfg = antminer_cfg(name="Ant-U")
        self.hub.on_poll(cfg, reading(pool_url="stratum+tcp://solo.ckpool.org", pool_port=3333, pool_user=f"{BTC}.rig"), self.now[0])
        self.hub.tick(self.now[0])
        self.assertEqual(self.http.calls, [])
        self.assertFalse(self.hub.status_payload([])["userstats"]["enabled"])
        self.hub.update_settings({"userstats": {"enabled": True}})
        self.hub.tick(self.now[0])
        self.assertEqual(len(self.http.calls), 1)
        st = self.hub.status_payload([])["userstats"]
        self.assertEqual(st["devices"]["Ant-U"]["diff_pct"], -20.0)
        self.assertNotIn(BTC, json.dumps(self.hub.status_payload([], remote=True)["userstats"]))
        bundle = self.hub.diagnostics()
        self.assertIsInstance(bundle["pool_stats_accounts"], dict)  # not swallowed by the "user" key redaction
        self.assertTrue(bundle["pool_stats_accounts"].get("accounts"), bundle["pool_stats_accounts"])
        diag = json.dumps(bundle)
        self.assertNotIn(BTC, diag)
        self.assertNotIn("userstats_custom", json.dumps(miner_hearth.build_backup(None, self.hub.settings.get())))

    def test_backup_pool_is_used_while_the_miner_is_on_it(self):
        cfg = gamma_cfg(name="Ant-U")
        r = reading(pool_url="pool.example.net", pool_port=3333, pool_user="someone.rig", fallback_pool_url="solo.ckpool.org",
                    fallback_pool_port=3333, fallback_pool_user=f"{BTC}.rig", using_fallback_stratum=True)
        self.hub.on_poll(cfg, r, self.now[0])
        devs = self.hub._userstats_devices()
        self.assertEqual((devs[0]["pool_url"], devs[0]["pool_user"]), ("solo.ckpool.org", f"{BTC}.rig"))

    def test_routes(self):
        code, body, _ = self.hub.handle("GET", "/api/nk/userstats", "", b"", False)
        r = json.loads(body)
        self.assertEqual(code, 200)
        self.assertIn("heliospool", [a["id"] for a in r["adapters"]])
        # v1.18.1.7: Braiins Pool is built in now (read-only token kept on this computer)
        self.assertIn("braiins", [a["id"] for a in r["adapters"] if a.get("auth") == "token" and not a.get("planned")])
        self.assertFalse(r.get("braiins_token"))
        save = json.dumps({"name": "Ex", "url": "https://pool.example.net/u/{address}", "match_host": "pool.example.net"}).encode()
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/custom/save", "", save, True)
        self.assertEqual(code, 403)
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/custom/save", "", save, False)
        self.assertEqual(code, 200, body)
        eid = json.loads(body)["entry"]["id"]
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/custom/save", "", b'{"url": "nope"}', False)
        self.assertEqual(code, 400)
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/custom/delete", "", json.dumps({"id": eid}).encode(), False)
        self.assertEqual(code, 200)
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/refresh", "", b"{}", True)
        self.assertEqual(code, 200)


class UiTests(unittest.TestCase):
    def test_dashboard_has_the_section_settings_and_card_line(self):
        h = dashboard.DASHBOARD_HTML
        for needle in ('id="nkUserStats"', 'id="nkSetUserStats"', "function nk11811Tile", "nk11811Render(data)", "Other pool (paste a stats link)",
                       "Pool sees", 'id="nk_us_mapping"'):
            self.assertIn(needle, h)
        self.assertLess(h.index('id="nkUserStats"'), h.index('id="nkPools"'))

    def test_packaging(self):
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        for mod in ('"nk_userstats"', '"nk_ui11811"', '"test_v11811"'):
            self.assertIn(mod, spec)
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.1")
        self.assertIn("(1, 19, 1, 0)", (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"))
        self.assertIn("## v1.18.1.1", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
