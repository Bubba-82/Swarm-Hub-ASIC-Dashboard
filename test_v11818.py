"""v1.18.1.9 tests: firmware facts for the AI helper (firmware = what the miner reports, e.g. HexOS on a Bitaxe Gamma),
code answers for firmware / single-fact lookups, the firmware post-check, invented sub-items in UI paths, the HexOS
"update available" false flag, and tracked coin prices. Synthetic machine names, addresses and numbers only."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

import nk_ai
import nk_facts as F
import nk_net
import nk_prices as P
import nk_uimap

T0 = 1_800_000_000.0
ROOT = Path(__file__).resolve().parent

GAMMA = {"name": "Gamma-1", "type": "gamma", "model": "Bitaxe Gamma 601", "firmware": "", "version": "v2.13.1-hexos.1", "online": True,
         "hashrate_ghs": 1180.0, "pool_url": "stratum+tcp://pool.example:3333", "coin": "XEC",
         "fw_check_note": "update check not available for HexOS"}
ANT = {"name": "Miner-B", "type": "antminer", "model": "Antminer S19 Pro", "firmware": "Braiins OS", "version": "", "online": True,
       "hashrate_ghs": 95000.0, "fw_latest": "26.09", "fw_update": False}
STOCK_GAMMA = {"name": "Gamma-2", "type": "gamma", "model": "Bitaxe Gamma", "firmware": "", "version": "v2.6.0", "online": True}

MARK_ANSWER = ('The firmware on Gamma-1 is Braiins OS. You can check the exact version by going to the **Machine Card** for Gamma-1 and '
               'looking at the "Type" and "Model" fields, which should indicate "BM1370" and "Braiins OS" respectively. If you need to '
               'update the firmware, you can do so through **Settings sections** > **Global Caps & Targets** > **Firmware Update**.')


def snap(devs):
    return {"devices": [dict(d) for d in devs], "events": [], "tuning": [], "faults": {}, "nodes": {}}


def settings():
    s = nk_ai.default_settings()
    s.update(enabled=True, ollama_model="small-model")
    return s


class FirmwareFactsTests(unittest.TestCase):
    def test_hexos_version_gives_hexos_name(self):
        fw = F.firmware_info(GAMMA)
        self.assertEqual(fw["key"], "hexos")
        self.assertEqual(fw["text"], "HexOS v2.13.1-hexos.1")

    def test_braiins_from_reported_firmware_field(self):
        self.assertEqual(F.firmware_info(ANT)["text"], "Braiins OS (version not reported)")

    def test_unknown_name_is_said_plainly(self):
        self.assertIn("doesn't report the firmware name", F.firmware_info(STOCK_GAMMA)["text"])
        self.assertEqual(F.firmware_info({"name": "X"})["text"], "unknown (not reported)")

    def test_no_family_to_firmware_mapping(self):
        # same device type "gamma": HexOS on one, plain version on the other -> different firmware text
        self.assertNotEqual(F.firmware_info(GAMMA)["text"], F.firmware_info(STOCK_GAMMA)["text"])
        self.assertNotIn("AxeOS", F.firmware_info(STOCK_GAMMA)["text"])

    def test_identity_lines_keep_type_and_firmware_apart(self):
        lines = F.identity_lines([GAMMA, ANT])
        self.assertIn("- Gamma-1: Bitaxe Gamma 601, firmware HexOS v2.13.1-hexos.1 (update check not available for HexOS)", lines)
        self.assertIn("- Miner-B: Antminer S19 Pro, firmware Braiins OS (version not reported) (up to date (latest release 26.09))", lines)

    def test_context_has_identity_lines_and_version(self):
        ctx = nk_ai.build_context(snap([GAMMA, ANT]), True, T0, question="What firmware is on Gamma-1?", compact=True)
        self.assertIn("firmware HexOS v2.13.1-hexos.1", ctx)
        full = nk_ai.build_context(snap([GAMMA, ANT]), True, T0, question="What firmware is on Gamma-1?", compact=False)
        self.assertIn("Machine type and firmware", full)
        self.assertIn("- Gamma-1: ONLINE, hashing 1.18 TH/s, checks: ok; Bitaxe Gamma 601, firmware HexOS v2.13.1-hexos.1", ctx)
        self.assertIn("- Gamma-1: Bitaxe Gamma 601, firmware HexOS v2.13.1-hexos.1", full)
        self.assertIn("Never guess it from the machine type", nk_ai.SYSTEM_PROMPT)


class FirmwareQuestionTests(unittest.TestCase):
    devs = [GAMMA, ANT]

    def test_detection(self):
        self.assertEqual(F.firmware_question("What firmware is on Gamma-1?", self.devs), ["Gamma-1"])
        self.assertEqual(F.firmware_question("what version is Miner-B running?", self.devs), ["Miner-B"])
        self.assertEqual(F.firmware_question("Is Gamma-1 up to date?", self.devs), ["Gamma-1"])
        self.assertEqual(F.firmware_question("What firmware do my machines run?", self.devs), [])
        self.assertIsNone(F.firmware_question("How do I update the firmware on Gamma-1?", self.devs))
        self.assertIsNone(F.firmware_question("What is the hashrate of Gamma-1?", self.devs))

    def test_check_again_repeats_previous_firmware_lookup(self):
        hist = [{"role": "user", "content": "What firmware is on Gamma-1?"}, {"role": "assistant", "content": "..."}]
        self.assertEqual(F.firmware_question("Please check that again", self.devs, hist), ["Gamma-1"])
        self.assertIsNone(F.firmware_question("Please check that again", self.devs, [{"role": "user", "content": "How's the weather?"}]))

    def test_chat_answers_firmware_by_code_without_model(self):
        ai = nk_ai.AIManager(Path(tempfile.mkdtemp()), clock=lambda: T0)
        calls = []
        ai._chat_raw = lambda s, msgs: calls.append(1) or "The firmware on Gamma-1 is Braiins OS."
        r = ai.chat("What firmware is on Gamma-1?", [], snap([GAMMA, ANT]), settings())
        self.assertEqual(r["source"], "code")
        self.assertEqual(calls, [])
        self.assertIn("Gamma-1 (Bitaxe Gamma 601) reports firmware HexOS v2.13.1-hexos.1", r["answer"])
        self.assertIn("update check not available for HexOS", r["answer"])
        self.assertIn("never updates firmware", r["answer"])
        self.assertNotIn("Braiins", r["answer"])
        hist = [{"role": "user", "content": "What firmware is on Gamma-1?"}, {"role": "assistant", "content": r["answer"]}]
        r2 = ai.chat("Please check that again", hist, snap([GAMMA, ANT]), settings())
        self.assertEqual(r2["source"], "code")
        self.assertIn("HexOS", r2["answer"])


class FirmwarePostCheckTests(unittest.TestCase):
    def test_wrong_braiins_claim_corrected_to_hexos(self):
        fixed, claims = F.correct_firmware_claims(MARK_ANSWER, [GAMMA, ANT])
        self.assertEqual([(c["device"], c["said"]) for c in claims], [("Gamma-1", "Braiins OS")])
        self.assertIn("Gamma-1 (Bitaxe Gamma 601) reports firmware HexOS v2.13.1-hexos.1", fixed)
        self.assertNotIn("Global Caps", fixed)

    def test_correct_claims_untouched(self):
        for t in ["Gamma-1 runs HexOS.", "Miner-B runs Braiins OS+.", "Miner-B is an Antminer S19 Pro with Braiins OS.",
                  "Gamma-1 is a Bitaxe Gamma.", "Miner-B runs Braiins OS and Gamma-1 runs HexOS."]:
            self.assertEqual(F.firmware_claims(t, [GAMMA, ANT]), [], t)

    def test_wrong_device_family(self):
        c = F.firmware_claims("Gamma-1 is an Antminer.", [GAMMA, ANT])
        self.assertEqual([(x["device"], x["kind"]) for x in c], [("Gamma-1", "device")])

    def test_postprocess_replaces_and_flags_places(self):
        ai = nk_ai.AIManager(Path(tempfile.mkdtemp()), clock=lambda: T0)
        pp = ai.postprocess(MARK_ANSWER, snap([GAMMA, ANT]), settings())
        self.assertTrue(pp.get("firmware_fix"))
        self.assertIn("HexOS", pp["text"])
        self.assertIn("Firmware Update", " ".join(pp["ui_problems"]))


class UiPathTests(unittest.TestCase):
    def test_mark_answer_places_flagged(self):
        names = [p["name"] for p in nk_uimap.find_bad_paths(MARK_ANSWER)]
        self.assertTrue(any("Firmware Update" in n for n in names), names)
        self.assertTrue(any(n.startswith("card:") for n in names), names)
        text, _ = nk_uimap.correct_ui_names(MARK_ANSWER, ["Gamma-1"])
        self.assertIn("There is no 'Firmware Update' under Settings sections → Global Caps & Targets", text)
        self.assertIn("The machine card has no 'Type' or 'Model' field", text)
        self.assertEqual(text.count("Swarm Hub never updates firmware"), 1)

    def test_real_paths_not_flagged(self):
        for t in ["Go to Settings → Time-of-Use Schedule.", "Settings → Global Caps & Targets → Max Freq Cap",
                  "Settings → Pool user stats → Braiins Pool read-only token", "Settings → Network Stats & Firmware Notices → Check firmware now",
                  "machine card → Details → Repair log", "Settings → Alerts, Sounds & Notifications → Time-of-use settle / ramp grace"]:
            self.assertEqual(nk_uimap.find_bad_paths(t), [], t)

    def test_invented_subitem(self):
        bad = nk_uimap.find_bad_paths("Open Settings → Time-of-Use Schedule → Firmware Flasher.")
        self.assertEqual(len(bad), 1)
        self.assertIn("never updates firmware", bad[0]["honest"])


class FactLookupTests(unittest.TestCase):
    devs = [GAMMA, ANT]

    def test_detection(self):
        self.assertEqual(F.fact_question("What model is Gamma-1?", self.devs), ("model", "Gamma-1"))
        self.assertEqual(F.fact_question("Which pool is Gamma-1 on?", self.devs), ("pool", "Gamma-1"))
        self.assertEqual(F.fact_question("What coin is Gamma-1 mining?", self.devs), ("coin", "Gamma-1"))
        self.assertEqual(F.fact_question("What's the hashrate of Miner-B?", self.devs), ("hashrate", "Miner-B"))
        self.assertIsNone(F.fact_question("Why is Gamma-1's hashrate low?", self.devs))
        self.assertIsNone(F.fact_question("What model is Gamma-1 and which pool is it on?", self.devs))
        self.assertIsNone(F.fact_question("What firmware is on Gamma-1?", self.devs))

    def test_answers(self):
        import nk_verdicts
        vs = nk_verdicts.fleet_verdicts(self.devs)
        self.assertEqual(F.fact_answer("model", "Gamma-1", self.devs, vs), ["Gamma-1 is a Bitaxe Gamma 601. Its firmware: HexOS v2.13.1-hexos.1."])
        self.assertEqual(F.fact_answer("pool", "Gamma-1", self.devs, vs), ["Gamma-1 is on the pool pool.example."])
        self.assertEqual(F.fact_answer("coin", "Gamma-1", self.devs, vs), ["Gamma-1 is mining XEC."])
        self.assertIn("hashrate 95.00 TH/s", F.fact_answer("hashrate", "Miner-B", self.devs, vs)[0])

    def test_chat_fact_by_code(self):
        ai = nk_ai.AIManager(Path(tempfile.mkdtemp()), clock=lambda: T0)
        ai._chat_raw = lambda s, msgs: "should not be used"
        r = ai.chat("What model is Gamma-1?", [], snap([GAMMA, ANT]), settings())
        self.assertEqual(r["source"], "code")
        self.assertIn("Bitaxe Gamma 601", r["answer"])
        self.assertIn("HexOS", r["answer"])


class FirmwareSourceTests(unittest.TestCase):
    def test_hexos_gamma_has_no_source(self):
        self.assertIsNone(nk_net.firmware_source_for("gamma", "", "Bitaxe Gamma 601", "v2.13.1-hexos.1"))
        self.assertIsNone(nk_net.firmware_source_for("axeos-generic", "", "", "v2.13.1-HexOS.2"))
        self.assertEqual(nk_net.firmware_fork("", "", "v2.13.1-hexos.1"), "HexOS")

    def test_stock_and_nerd_unchanged(self):
        self.assertEqual(nk_net.firmware_source_for("gamma", "", "Bitaxe Gamma", "v2.6.0"), "esp-miner")
        self.assertEqual(nk_net.firmware_source_for("nerdoctaxe", "", "NerdQAxe++", "v1.0.37"), "nerdqaxe")
        self.assertEqual(nk_net.firmware_source_for("antminer", "Braiins OS", "", ""), "braiins")
        self.assertIsNone(nk_net.firmware_source_for("antminer", "Stock Bitmain", "", ""))


    def test_unknown_fork_gets_no_update_claim(self):
        self.assertIsNone(nk_net.firmware_source_for("gamma", "", "Bitaxe Gamma", "v2.14.0-myfork.1"))
        # stock pre-release / build labels are still stock
        for v in ("v2.14.0b4", "v2.13.0-rc.1", "v2.4.2-dirty", "v2.10.0-3-gabc1234"):
            self.assertEqual(nk_net.firmware_source_for("gamma", "", "Bitaxe Gamma", v), "esp-miner", v)
        self.assertEqual(nk_net.firmware_source_for("nerdoctaxe", "", "NerdQAxe++", "v1.0.37.6-LTS"), "nerdqaxe")
        self.assertEqual(nk_net.firmware_source_for("antminer", "Braiins OS", "", "bosminer 2026-10-19-0-46be68fe-26.10-plus"), "braiins")


class HubFirmwareTests(unittest.TestCase):
    def setUp(self):
        import autotune
        import miner_hearth
        from dashboard import SharedState
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ud = d / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True)
        ud.write_text(json.dumps({"schema": 3, "devices": [
            {"name": "Gamma-1", "ip": "192.0.2.21", "type": "gamma"},
            {"name": "Gamma-2", "ip": "192.0.2.22", "type": "gamma"},
            {"name": "Nerd-3", "ip": "192.0.2.23", "type": "nerdoctaxe"}]}))
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(d / "run"), "state_file": str(d / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        g = autotune.parse_config(autotune.load_raw_config(cfg), d, config_path=cfg, use_userdata=True)
        self.shared = SharedState([x.name for x in g.devices], g.state_file)
        self.tuner = autotune.Tuner(g, shared=self.shared, clock=lambda: T0, sleeper=lambda _s: None)
        self.shared.attach_tuner(self.tuner)
        self.hub = miner_hearth.attach_feature_hub(self.tuner, self.shared, start=False)
        self.hub.clock = lambda: T0
        self.hub.firmware = {"checked_ts": T0, "latest": {
            "esp-miner": {"tag": "v2.15.0", "version": [2, 15, 0], "url": "https://example.invalid/esp"},
            "nerdqaxe": {"tag": "v1.0.40", "version": [1, 0, 40], "url": "https://example.invalid/nerd"}}}
        with self.shared.lock:
            self.shared.snapshots["Gamma-1"] = {"name": "Gamma-1", "type": "gamma", "model": "Bitaxe Gamma 601", "version": "v2.13.1-hexos.1",
                                                "firmware": "", "online": True}
            self.shared.snapshots["Gamma-2"] = {"name": "Gamma-2", "type": "gamma", "model": "Bitaxe Gamma", "version": "v2.6.0",
                                                "firmware": "", "online": True}
            self.shared.snapshots["Nerd-3"] = {"name": "Nerd-3", "type": "nerdoctaxe", "model": "NerdQAxe++", "version": "v1.0.37",
                                               "firmware": "", "online": True}

    def tearDown(self):
        self.tmp.cleanup()

    def test_hexos_not_flagged_stock_flagged_nerd_own_source(self):
        s = self.hub.settings.get()
        with self.shared.lock:
            snaps = {k: dict(v) for k, v in self.shared.snapshots.items()}
        hx = self.hub.device_extras(snaps["Gamma-1"], s)["firmware"]
        st = self.hub.device_extras(snaps["Gamma-2"], s)["firmware"]
        nd = self.hub.device_extras(snaps["Nerd-3"], s)["firmware"]
        self.assertFalse(hx.get("update_available"))
        self.assertIsNone(hx.get("latest"))
        self.assertEqual(hx.get("check_note"), "update check not available for HexOS")
        self.assertTrue(st.get("update_available"))
        self.assertEqual(st.get("source"), "esp-miner")
        self.assertEqual(nd.get("source"), "nerdqaxe")
        self.assertTrue(nd.get("update_available"))

    def test_fleet_health_and_ai_agree(self):
        with self.shared.lock:
            devs = [dict(v) for v in self.shared.snapshots.values()]
        ops = self.hub.status_payload(devs)["ops"]
        m = {x["name"]: x for x in ops["machines"]}
        self.assertFalse(m["Gamma-1"]["fw_update"])
        self.assertEqual(m["Gamma-1"]["fw_check_note"], "update check not available for HexOS")
        ai = {d["name"]: d for d in self.hub.ai_snapshot()["devices"]}
        self.assertEqual(ai["Gamma-1"].get("fw_check_note"), "update check not available for HexOS")
        self.assertFalse(ai["Gamma-1"].get("fw_update"))
        self.assertTrue(ai["Gamma-2"].get("fw_update"))
        ans = "\n".join(F.firmware_answer(list(ai.values()), ["Gamma-1"]))
        self.assertIn("update check not available for HexOS", ans)
        self.assertNotIn("update available:", ans)


def cg_rows():
    def r(i, sym, name, price, vol, mc, ch=1.0):
        return {"id": i, "symbol": sym, "name": name, "current_price": price, "total_volume": vol, "market_cap": mc,
                "price_change_percentage_24h": ch}
    return [
        r("ebtc-2", "ebtc", "eBTC", 80000, 0, 44_000_000),
        r("bitget-wrapped-btc", "bgbtc", "Bitget Wrapped BTC", 47700, 12_000, 66_000_000),
        r("bitcoin", "btc", "Bitcoin", 47500, 36e9, 950e9, 1.7),
        r("tether-gold", "xaut", "Tether Gold", 3750, 276e6, 3e9),
        r("ethereum", "eth", "Ethereum", 1450, 11e9, 177e9, -0.5),
        r("staked-ether", "steth", "Lido Staked Ether", 1449, 20e6, 30e9),
        r("tether", "usdt", "Tether", 1.0, 50e9, 170e9),
        r("zcash", "zec", "Zcash", 756, 790e6, 12e9, -4.5),
        r("nvidia-xstock", "nvdax", "NVIDIA xStock", 133, 9e6, 120e6),
        r("binancecoin", "bnb", "BNB", 446, 690e6, 58e9),
        r("monero", "xmr", "Monero", 335, 41e6, 6e9),
        r("bitcoin-cash", "bch", "Bitcoin Cash", 187, 120e6, 3.7e9),
        r("bittensor", "tao", "Bittensor", 155, 94e6, 1.8e9),
        r("quant-network", "qnt", "Quant", 121, 44e6, 1.7e9),
        r("aave", "aave", "Aave", 94, 168e6, 1.4e9),
        r("okb", "okb", "OKB", 77, 16e6, 1.6e9),
        r("solana", "sol", "Solana", 60, 3e9, 35e9),
        r("ecash", "xec", "eCash", 4.7e-6, 4e6, 94e6),
        r("digibyte", "dgb", "DigiByte", 0.0025, 2e6, 46e6),
        r("garlicoin", "grlc", "Garlicoin", 0.004, 0, 280_000),
        r("fixedcoin", "fix", "FixedCoin", 0.97, 24, 9000),
    ]


class FakeCG:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, url, timeout=10.0):
        self.calls.append(url)
        if self.fail:
            raise OSError("offline")
        rows = cg_rows()
        if "ids=" in url:
            import urllib.parse
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
            ids = set(q["ids"][0].split(","))
            rows = [x for x in rows if x["id"] in ids]
            if q.get("vs_currency", ["usd"])[0] == "eur":
                rows = [dict(x, current_price=x["current_price"] * 0.9) for x in rows]
        elif re.search(r"[?&]page=2\b", url):
            rows = []
        return json.dumps(rows).encode()


class CoinPriceTests(unittest.TestCase):
    def test_defaults_btc_only(self):
        self.assertEqual(P.normalize_settings(None), {"tracked": ["BTC"], "show_market_cap": False})
        self.assertEqual(P.normalize_settings({"tracked": []})["tracked"], ["BTC"])
        self.assertEqual(P.normalize_settings({"tracked": ["eth", "ETH", "xec", "<bad>"]})["tracked"], ["ETH", "XEC"])

    def test_rank_by_price_filters_junk(self):
        top = P.rank_top_by_price(cg_rows())
        syms = [t["symbol"] for t in top]
        self.assertEqual(syms[:5], ["BTC", "ETH", "ZEC", "BNB", "XMR"])
        for junk in ("EBTC", "BGBTC", "XAUT", "STETH", "USDT", "NVDAX"):
            self.assertNotIn(junk, syms)
        self.assertEqual(len(top), 10)

    def test_selectable_mined_plus_top(self):
        ch = P.selectable(P.rank_top_by_price(cg_rows()))
        mined = [c["symbol"] for c in ch if c["group"] == "mined"]
        self.assertEqual(mined, ["BTC", "BCH", "XEC", "ZEC", "DGB", "CHTA", "GRLC", "FIX", "WJK"])
        unav = {c["symbol"] for c in ch if not c["available"]}
        self.assertEqual(unav, {"CHTA", "WJK"})
        top = [c["symbol"] for c in ch if c["group"] == "top"]
        self.assertIn("ETH", top)
        self.assertNotIn("BTC", top)

    def test_tracker_refresh_and_payload(self):
        fake = FakeCG()
        t = P.PriceTracker(fake, None, clock=lambda: T0)
        self.assertFalse(t.due(T0, ["BTC"]))  # BTC only: no extra request
        t.refresh("USD", ["BTC", "XEC", "ETH", "CHTA"])
        p = t.payload({"tracked": ["BTC", "XEC", "ETH", "CHTA"]}, "USD")
        rows = {r["symbol"]: r for r in p["tracked"]}
        self.assertEqual(rows["ETH"]["price"], 1450)
        self.assertEqual(rows["ETH"]["change_24h"], -0.5)
        self.assertAlmostEqual(rows["XEC"]["price"], 4.7e-6)
        self.assertIsNone(rows["CHTA"]["price"])
        self.assertEqual(rows["CHTA"]["note"], "no price source")
        self.assertLessEqual(len(fake.calls), 3)

    def test_offline_uses_builtin_and_btc_fallback(self):
        t = P.PriceTracker(FakeCG(fail=True), None, clock=lambda: T0)
        t.refresh("USD", ["BTC", "ETH"])
        p = t.payload({"tracked": ["BTC", "ETH"]}, "USD", {"price": 47000, "currency": "USD", "source": "mempool.space"})
        self.assertEqual(p["top_source"], "built-in")
        rows = {r["symbol"]: r for r in p["tracked"]}
        self.assertEqual(rows["BTC"]["price"], 47000)
        self.assertIsNone(rows["ETH"]["price"])

    def test_cache_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            cp = Path(d) / "coin_prices_cache.json"
            P.PriceTracker(FakeCG(), cp, clock=lambda: T0).refresh("USD", ["ETH"])
            t2 = P.PriceTracker(FakeCG(fail=True), cp, clock=lambda: T0 + 10)
            p = t2.payload({"tracked": ["ETH"]}, "USD")
            self.assertEqual(p["tracked"][0]["price"], 1450)
            self.assertEqual(p["top_source"], "cached")

    def test_currency_change(self):
        t = P.PriceTracker(FakeCG(), None, clock=lambda: T0)
        t.refresh("EUR", ["ETH"])
        p = t.payload({"tracked": ["ETH"]}, "EUR")
        self.assertAlmostEqual(p["tracked"][0]["price"], 1305)
        self.assertEqual(p["currency"], "EUR")

    def test_ai_lines(self):
        t = P.PriceTracker(FakeCG(), None, clock=lambda: T0)
        t.refresh("USD", ["BTC", "ETH"])
        self.assertEqual(t.ai_lines({"tracked": ["BTC"]}, "USD"), [])
        lines = t.ai_lines({"tracked": ["BTC", "ETH"]}, "USD")
        self.assertIn("- ETH (Ethereum): 1,450 USD, 24 h -0.50%", lines)


class UiAndSettingsTests(unittest.TestCase):
    def test_dashboard_has_coin_picker(self):
        import dashboard
        h = dashboard.DASHBOARD_HTML
        self.assertIn('id="nkCoinPick"', h)
        self.assertIn("nk11818SaveCoins", h)

    def test_settings_default_and_docs(self):
        import miner_hearth
        s = miner_hearth.default_app_settings()
        self.assertEqual(s["prices"], {"tracked": ["BTC"], "show_market_cap": False})
        self.assertEqual([p for p in nk_uimap.missing_docs(s) if p.startswith("prices")], [])
        self.assertIn("opt.coins_tracked", {e["id"] for e in nk_uimap.ENTRIES})

    def test_version(self):
        import autotune
        self.assertEqual(autotune.PROGRAM_VERSION, "1.19.0")
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")


if __name__ == "__main__":
    unittest.main()
