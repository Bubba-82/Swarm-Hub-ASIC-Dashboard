"""v1.18.1.6 tests (DIG-30): the AI helper knows the dashboard (UI map, settings snapshot, post-check for made-up
UI names, deep links), time-of-use aware hashrate alerts with the "TOU limited" tag and the pause setting, and the
AI upgrades (history, tuner explanations, pool knowledge, notes, feedback, quick questions, Apply/Cancel suggestions,
smarter daily report, small-model context). Synthetic names, addresses and values only."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path

import autotune
import dashboard
import miner_hearth
import nk_ai
import nk_aiextra as X
import nk_uimap as U
import nk_verdicts as V
from test_autotune import FakeEsplora, antminer_cfg, gamma_cfg, reading

ROOT = Path(__file__).resolve().parent
T0 = 1_900_000_000.0
SETTINGS = {"alerts": {"cooldown_min": 30, "hashrate_drop": {"enabled": True, "drop_pct": 30, "baseline_min": 30,
                                                              "sustain_min": 5, "tou_grace_min": 15}}}
SYN_ADDR = "ecash:qq0000000000000000000000000000000000000000"  # synthetic, not a real wallet

# The bad answer that started this part of DIG-30, with synthetic machine names.
BAD_TOU_ANSWER = ("Open the Time Of Use tab on the Gamma-7 card and turn off Alerts during Time Of Use, "
                  "then the hashrate alerts stop during peak hours.")


def feed(am, name, t0, minutes, step_s, make, caps=None, settings=None, tou=None):
    events, t, end = [], t0, t0 + minutes * 60
    while t < end:
        events += am.evaluate(name, make(t), settings or SETTINGS, t, caps=caps, tou=tou)
        t += step_s
    return [e for e in events if e.get("kind") == "hashrate_drop"], t


def _fake(answer):
    calls = []

    def http(url, headers, body, timeout, method="POST"):
        calls.append({"url": url, "headers": headers, "body": json.loads(body.decode()) if body else None})
        if url.endswith("/chat/completions"):
            return 200, json.dumps({"choices": [{"message": {"content": answer}}]}).encode()
        return 200, json.dumps({"message": {"content": answer}}).encode()
    return http, calls


def _ai(**kw):
    s = nk_ai.default_settings()
    s.update(enabled=True, ollama_model="small-model")
    s.update(kw)
    return s


def fleet():
    return [
        {"name": "Gamma-7", "type": "gamma", "model": "BM1370", "online": True, "asic_temp_c": 60.0, "asic_target_c": 65.0,
         "asic_max_c": 70.0, "hashrate_ghs": 1100.0, "expected_hashrate_ghs": 1150.0, "power_w": 18.0, "tunable": True,
         "max_freq": 600, "asic_target_c_": 65.0},
        {"name": "Octa-2", "type": "nerdoctaxe", "model": "BM1370", "online": True, "asic_temp_c": 58.0, "asic_target_c": 62.0,
         "asic_max_c": 68.0, "hashrate_ghs": 4800.0, "expected_hashrate_ghs": 5000.0, "power_w": 80.0, "tunable": True, "max_freq": 750},
    ]


# ---------------------------------------------------------------------------
# A. The helper knows the dashboard
# ---------------------------------------------------------------------------
class UiMapTests(unittest.TestCase):
    def test_every_setting_has_a_map_entry(self):
        s = miner_hearth.default_app_settings()
        self.assertEqual(U.missing_docs(s), [], "add the new setting to nk_uimap.SETTING_DOCS")
        # a new, undocumented setting fails the check
        s["alerts"]["brand_new_thing"] = {"enabled": True}
        self.assertEqual(U.missing_docs(s), ["alerts.brand_new_thing.enabled"])

    def test_global_tuner_keys_are_documented(self):
        for k in autotune.default_global_tuner():
            self.assertIsNotNone(U.doc_for(f"global_tuner.{k}"), k)

    def test_every_doc_points_to_a_real_entry(self):
        for path, (eid, _label) in U.SETTING_DOCS.items():
            self.assertIn(eid, U.BY_ID, path)

    def test_generated_map_is_in_sync_with_the_dashboard(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import gen_uimap
        fresh = gen_uimap.render(gen_uimap.build(dashboard.DASHBOARD_HTML))
        self.assertEqual(fresh, (ROOT / "nk_uimap_gen.py").read_text(encoding="utf-8"),
                         "run: python tools/gen_uimap.py")

    def test_curated_anchors_exist(self):
        h = dashboard.DASHBOARD_HTML
        for e in U.ENTRIES:
            self.assertIn(f'id="{e["anchor"]}"', h, e["id"])
        import nk_uimap_gen as G
        titles = {s["title"] for s in G.SECTIONS}
        for e in U.ENTRIES:
            if e["kind"] == "section" and e["id"] != "set.cardorder":
                self.assertIn(e["label"], titles, e["id"])

    def test_tou_pause_setting_is_real(self):
        h = dashboard.DASHBOARD_HTML
        self.assertIn('id="nk_s_pause_hr"> Pause hashrate-drop alerts during TOU', h)
        self.assertIn("pause_hashrate_alerts", h)
        self.assertFalse(miner_hearth.default_app_settings()["schedule"]["pause_hashrate_alerts"])
        n = miner_hearth.normalize_app_settings({"schedule": {"pause_hashrate_alerts": True}})
        self.assertTrue(n["schedule"]["pause_hashrate_alerts"])

    def test_regression_made_up_tou_tab_and_setting(self):
        text, probs = U.correct_ui_names(BAD_TOU_ANSWER, ["Gamma-7"])
        names = [p["name"] for p in probs]
        self.assertEqual(len(probs), 2, probs)
        self.assertTrue(any("Time Of Use tab" in n for n in names))
        self.assertTrue(any("Alerts during Time Of Use" in n for n in names))
        self.assertIn("Swarm Hub has no Time-of-Use tab", text)
        self.assertIn("Settings → Time-of-Use Schedule", text)
        self.assertIn("Pause hashrate-drop alerts during TOU", text)
        self.assertNotIn("There is no 'Gamma-7'", text)  # the machine's own name is fine

    def test_real_names_pass_the_check(self):
        for t in ("Go to Settings → Time-of-Use Schedule and tick Pause hashrate-drop alerts during TOU.",
                  "Open Settings → Alerts, Sounds & Notifications and use the Save alerts & sounds button.",
                  "Check the Tuning timeline panel and the Overrides button on the Gamma-7 card.",
                  "Use the Run diagnostics button. There are no tabs in Swarm Hub.",
                  "See Settings → Global Caps & Targets (Tunable Machines) and the History panel."):
            self.assertEqual(U.find_unknown_ui(t, ["Gamma-7"]), [], t)

    def test_made_up_names_get_the_closest_real_place(self):
        probs = U.find_unknown_ui("Click the Power Saver toggle in the Fleet Manager tab.")
        names = {p["name"]: p for p in probs}
        self.assertIn("Power Saver", names)
        self.assertIn("Fleet Manager", names)
        # v1.18.1.7: "Fleet health" (panel and settings) is as close as "Fleet comparison"
        self.assertTrue(any(x in names["Fleet Manager"]["honest"] for x in ("Fleet comparison", "Fleet health")))

    def test_deep_links_are_validated(self):
        text, links, bad = U.links("Open [[set.schedule]], check [[card:gamma-7]] and [[set.timeofuse_tab]].", ["Gamma-7"])
        self.assertEqual([l["token"] for l in links], ["set.schedule", "card:Gamma-7"])
        self.assertEqual(links[0]["anchor"], "nkSetSchedule")
        self.assertEqual(bad, ["set.timeofuse_tab"])
        self.assertIn("Settings → Time-of-Use Schedule", text)
        self.assertNotIn("[[", text)
        # unknown machine
        _t, links, bad = U.links("[[card:Nope-1]]", ["Gamma-7"])
        self.assertEqual(links, [])
        self.assertEqual(bad, ["card:Nope-1"])

    def test_settings_snapshot_has_no_secrets(self):
        s = miner_hearth.default_app_settings()
        s["webhooks"].update(enabled=True, discord_url="https://discord.example/api/webhooks/123/SECRETHOOK",
                             telegram_token="999:SECRETTOKEN", ntfy_token="tk_SECRET")
        s["lan"]["pin"] = "4711"
        s["block"]["payout_addresses"] = [SYN_ADDR]
        s["schedule"] = {"enabled": True, "pause_hashrate_alerts": False, "windows": [
            {"id": "w1", "name": "Peak", "enabled": True, "days": [0, 1, 2, 3, 4], "start": "17:00", "end": "21:00",
             "devices": ["Gamma-7"], "axe_max_freq_mhz": 450, "bos_power_target_w": 1800}]}
        lines = "\n".join(U.settings_snapshot(s, autotune.default_global_tuner()))
        for secret in ("SECRETHOOK", "SECRETTOKEN", "tk_SECRET", "4711", SYN_ADDR, "discord.example"):
            self.assertNotIn(secret, lines)
        self.assertIn("'Peak' on Mon,Tue,Wed,Thu,Fri 17:00-21:00 (Axe freq cap 450 MHz; S19 power target 1800 W; machines: Gamma-7)", lines)
        self.assertIn("Pause hashrate-drop alerts during TOU: off", lines)
        self.assertIn("TOU settle/ramp grace 15 min", lines)
        self.assertIn("Max Freq Cap", lines)
        self.assertIn("60 s", lines)

    def test_prompt_forbids_unknown_ui_and_guessing(self):
        p = nk_ai.SYSTEM_PROMPT
        self.assertIn("Name only places in the 'Places that exist in Swarm Hub' list", p)
        self.assertIn("I don't have that data", p)
        self.assertIn("there are no tabs", p)

    def test_chat_corrects_the_bad_answer(self):
        http, calls = _fake(BAD_TOU_ANSWER)
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        r = m.chat("How do I stop hashrate alerts during peak hours?", [], {"devices": fleet()}, _ai())
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(r["ui_problems"]), 2)
        self.assertIn("Note from Swarm Hub", r["answer"])
        self.assertIn("Pause hashrate-drop alerts during TOU", r["answer"])
        sysmsg = calls[0]["body"]["messages"][0]["content"]
        self.assertIn("Places that exist", sysmsg)
        self.assertIn("[[set.schedule]]", sysmsg)  # a UI question gets the link tokens


# ---------------------------------------------------------------------------
# B. Time-of-use aware hashrate alerts
# ---------------------------------------------------------------------------
class TouAlertTests(unittest.TestCase):
    CAP = {"max_freq": 400.0, "power_w": None}

    def normal(self, am, name="axe", t=T0):
        return feed(am, name, t, 60, 30, lambda t: reading(hashrate=1000.0, frequency=600))

    def test_capped_level_is_the_expectation(self):
        am = miner_hearth.AlertManager()
        _, t = self.normal(am)
        ev, t = feed(am, "axe", t, 40, 30, lambda t: reading(hashrate=650.0, frequency=400), caps=self.CAP, tou=True)
        self.assertEqual(ev, [])
        st = am.tou_status("axe")
        self.assertEqual(st["phase"], "tou")
        self.assertAlmostEqual(st["expected_ghs"], 650.0, delta=25)  # learned its own TOU level (scaled start: 667)

    def test_well_below_the_capped_level_still_alerts(self):
        am = miner_hearth.AlertManager()
        _, t = self.normal(am)
        ev, t = feed(am, "axe", t, 14, 30, lambda t: reading(hashrate=250.0, frequency=400), caps=self.CAP, tou=True)
        self.assertEqual(ev, [], "settling grace after the window starts")
        ev, t = feed(am, "axe", t, 8, 30, lambda t: reading(hashrate=250.0, frequency=400), caps=self.CAP, tou=True)
        self.assertEqual(len(ev), 1)
        self.assertIn("time-of-use level", ev[0]["title"])
        self.assertIn("scaled to the time-of-use limit", ev[0]["message"])

    def test_own_level_from_earlier_windows(self):
        am = miner_hearth.AlertManager()
        _, t = self.normal(am)
        ev, t = feed(am, "axe", t, 40, 30, lambda t: reading(hashrate=600.0, frequency=400), caps=self.CAP, tou=True)
        self.assertEqual(ev, [])
        self.assertEqual(am.tou_status("axe")["basis"], "own")
        ev, t = feed(am, "axe", t, 8, 30, lambda t: reading(hashrate=380.0, frequency=400), caps=self.CAP, tou=True)
        self.assertEqual(len(ev), 1)
        self.assertIn("own level during earlier time-of-use periods", ev[0]["message"])

    def test_ramp_grace_after_the_window(self):
        am = miner_hearth.AlertManager()
        _, t = self.normal(am)
        _, t = feed(am, "axe", t, 40, 30, lambda t: reading(hashrate=660.0, frequency=400), caps=self.CAP, tou=True)
        # window ends: ramping back up is fine for the grace period ...
        ev, t2 = feed(am, "axe", t, 10, 30, lambda t: reading(hashrate=700.0, frequency=500))
        self.assertEqual(ev, [])
        self.assertEqual(am.tou_status("axe")["phase"], "ramp")
        # ... but far below even the capped level during the ramp still alerts
        am2 = miner_hearth.AlertManager()
        _, t = self.normal(am2)
        _, t = feed(am2, "axe", t, 40, 30, lambda t: reading(hashrate=660.0, frequency=400), caps=self.CAP, tou=True)
        ev, _ = feed(am2, "axe", t, 12, 30, lambda t: reading(hashrate=150.0, frequency=400))
        self.assertEqual(len(ev), 1)
        self.assertIn("ramps back up", ev[0]["message"])

    def test_pause_setting_skips_hashrate_alerts_only(self):
        s = json.loads(json.dumps(SETTINGS))
        s["schedule"] = {"pause_hashrate_alerts": True}
        s["alerts"]["offline"] = {"enabled": True, "minutes": 3}
        am = miner_hearth.AlertManager()
        _, t = feed(am, "axe", T0, 60, 30, lambda t: reading(hashrate=1000.0, frequency=600), settings=s)
        ev, t = feed(am, "axe", t, 40, 30, lambda t: reading(hashrate=100.0, frequency=400), caps=self.CAP, settings=s, tou=True)
        self.assertEqual(ev, [])
        self.assertTrue(am.tou_status("axe")["paused"])
        # offline still alerts during the window
        evs = []
        for i in range(12):
            evs += am.evaluate("axe", reading(ok=False, hashrate=None), s, t + i * 30, caps=self.CAP, tou=True)
        self.assertTrue(any(e["kind"] == "offline" for e in evs))

    def test_pause_does_not_apply_to_quiet_mode_caps(self):
        s = json.loads(json.dumps(SETTINGS))
        s["schedule"] = {"pause_hashrate_alerts": True}
        am = miner_hearth.AlertManager()
        _, t = feed(am, "axe", T0, 60, 30, lambda t: reading(hashrate=1000.0, frequency=600), settings=s)
        ev, t = feed(am, "axe", t, 25, 30, lambda t: reading(hashrate=200.0, frequency=400), caps=self.CAP, settings=s, tou=False)
        self.assertEqual(len(ev), 1)
        self.assertIn("quiet-mode", ev[0]["title"])

    def test_hub_tou_tag_and_ai_facts(self):
        tmp = tempfile.TemporaryDirectory()
        try:
            hub = miner_hearth.FeatureHub(userdata_dir=Path(tmp.name), fetch=FakeEsplora(), clock=lambda: T0)
            s = hub.settings.get()
            s["schedule"] = {"enabled": True, "pause_hashrate_alerts": False, "windows": [
                {"id": "w1", "name": "Peak", "enabled": True, "days": list(range(7)), "start": "00:00", "end": "23:59",
                 "devices": [], "axe_max_freq_mhz": 450, "bos_power_target_w": None}]}
            info = hub._tou_now(gamma_cfg(name="Gamma-7"), reading(), s, T0)
            self.assertTrue(info["limited"])
            self.assertEqual(info["cap_text"], "cap 450 MHz")
            # an Antminer without Braiins power control isn't limited by a frequency-only window
            self.assertFalse(hub._tou_now(antminer_cfg(name="S19-A"), reading(), s, T0)["limited"])
            tag = hub._card_tou("Gamma-7", {"name": "Gamma-7"})
            self.assertEqual(tag["label"], "TOU limited")
            lines = X.tou_lines([{"name": "Gamma-7", "tou": dict(tag, expected_ghs=700.0, expected_basis="scaled")}])
            self.assertIn("Gamma-7: TOU limited (cap 450 MHz", "\n".join(lines))
            self.assertIn("700.0 GH/s expected at the limit", "\n".join(lines))
            hub.stop()
        finally:
            tmp.cleanup()
        self.assertIn("nk11816TouTag", dashboard.DASHBOARD_HTML)

    def test_verdict_uses_the_capped_level(self):
        d = {"name": "Gamma-7", "type": "gamma", "online": True, "hashrate_ghs": 640.0, "expected_hashrate_ghs": 1150.0,
             "tou_limited": True, "tou_expected_ghs": 660.0}
        hr = next(m for m in V.device_verdicts(d)["metrics"] if m["key"] == "hashrate")
        self.assertEqual(hr["verdict"], V.OK)
        self.assertIn("time-of-use limit", hr["basis"])
        d["hashrate_ghs"] = 300.0
        hr = next(m for m in V.device_verdicts(d)["metrics"] if m["key"] == "hashrate")
        self.assertEqual(hr["verdict"], V.VERY_LOW, "well below the capped level is still flagged")


# ---------------------------------------------------------------------------
# C. AI upgrades
# ---------------------------------------------------------------------------
class HistoryTests(unittest.TestCase):
    def test_summary_24h_7d(self):
        rows = [[T0 - i * 300, 1000.0 + (i % 3), 60.0, 55.0, 18.0] for i in range(0, 2016)]
        h = X.history_summary("Gamma-7", rows, T0 + 1)
        self.assertAlmostEqual(h["24h"]["hr"][0], 1001.0, delta=1)
        self.assertIn("7d", h)
        text = "\n".join(X.history_lines([h], {"Gamma-7": {"hashrate_drop": 2}}))
        self.assertIn("Gamma-7: 24h: hashrate 1.00 TH/s", text)
        self.assertIn("hashrate drop ×2", text)

    def test_storage_stays_bounded(self):
        lh = miner_hearth.LongHistory(None)
        for i in range(10 * 24 * 12 * 2):  # 10 days every 150 s
            lh.record("Gamma-7", T0 + i * 150, 1000.0, 60.0, 55.0, 18.0, save=False)
        self.assertLessEqual(len(lh.series("Gamma-7", "7d")), 7 * 288 + 2)
        clk = [T0]
        tal = X.AlertTally(None, clock=lambda: clk[0])
        for i in range(400):
            clk[0] = T0 + i * 1800
            tal.add(f"m{i % 80}", "offline")
        self.assertLessEqual(len(tal.data), X.TALLY_MAX_DEVICES)
        for hours in tal.data.values():
            self.assertLessEqual(len(hours), X.TALLY_HOURS + 1)

    def test_tally_file_and_hub_emit(self):
        with tempfile.TemporaryDirectory() as d:
            hub = miner_hearth.FeatureHub(userdata_dir=Path(d), fetch=FakeEsplora(), clock=lambda: T0)
            hub.emit(miner_hearth._event("hashrate_drop", "problem", "Gamma-7", "t", "m"))
            hub.emit(miner_hearth._event("daily_report", "info", "", "r", "m"))
            self.assertEqual(hub.ai_tally.summary(), {"Gamma-7": {"hashrate_drop": 1}})
            hub.ai_tally.save()
            self.assertTrue((Path(d) / X.TALLY_FILE).exists())
            hub.stop()


class TunerExplainTests(unittest.TestCase):
    def test_plain_words(self):
        rows = [{"ts": T0 - 600, "device": "Gamma-7", "kind": "frequency", "old": 575, "new": 550, "action": "step_down",
                 "reason": "ASIC 66.1C > target 65C", "source": "autotune"},
                {"ts": T0 - 300, "device": "Gamma-7", "kind": "frequency", "old": 600, "new": 450, "action": "step_down",
                 "reason": "TOU cap active: Peak", "source": "schedule"},
                {"ts": T0 - 100, "device": "Gamma-7", "kind": "frequency", "old": 450, "new": 475, "action": "step_up",
                 "reason": "cool streak 5 polls", "source": "autotune"}]
        text = "\n".join(X.tuner_lines(rows, T0))
        self.assertIn("the autotuner lowered the frequency 575 MHz → 550 MHz because the chip was hotter than its target", text)
        self.assertIn("the time-of-use schedule lowered the frequency 600 MHz → 450 MHz because a time-of-use window", text)
        self.assertIn("at most one step every 60 s", text)
        self.assertIn("1 up / 2 down", text)


class PoolKnowledgeTests(unittest.TestCase):
    def test_pool_stats_blocks_and_odds(self):
        us = {"accounts": [{"pool": "HeliosPool (XEC)", "ok": True, "stats": {
            "hashrates": [["5 min", 2.0e12], ["1 h", 1.5e12]], "workers_online": 2, "workers_total": 3, "best_session": 3.2e9,
            "best_ever": 8.1e10, "blocks_found": 1, "last_block_ts": T0 - 86400 * 2,
            "workers": [{"name": "rig-a", "online": True}, {"name": "rental-77", "online": False}]}}]}
        events = [{"kind": "block_possible", "ts": T0 - 3600, "device": "", "title": "Block Found #900001 (worker rental-77)"}]
        econ = {"Gamma-7": {"coin": "XEC", "expected_days_to_block": 10.0}, "Octa-2": {"coin": "XEC", "expected_days_to_block": 10.0}}
        text = "\n".join(X.pool_lines(us, events, econ, T0))
        self.assertIn("pool sees 1.50 TH/s (1 h average)", text)
        self.assertIn("workers online 2/3", text)
        self.assertIn("rental-77 offline", text)
        self.assertIn("Block Found #900001 (worker rental-77)", text)
        self.assertIn("never guesses which machine", text)
        self.assertNotIn("Gamma-7", text)  # no machine is attached to a block
        self.assertIn("one block every 5 days", text)
        self.assertIn("luck has no memory", text)
        self.assertIn("round effort since the last block: about 1%", text)


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: T0)

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def call(self, method, route, body=None, remote=False):
        code, raw, _ = self.hub.handle(method, route, "", json.dumps(body or {}).encode(), remote)
        return code, json.loads(raw)

    def test_crud_and_scrub(self):
        code, r = self.call("POST", "/api/nk/ai/notes", {"text": f"Gamma-7 is unplugged for repair; pays to {SYN_ADDR}"})
        self.assertEqual(code, 200, r)
        n = r["notes"][0]
        self.assertNotIn(SYN_ADDR, n["text"])
        self.assertIn("Gamma-7 is unplugged for repair", n["text"])
        code, r = self.call("POST", "/api/nk/ai/notes", {"id": n["id"], "text": "Gamma-7 is back from repair"})
        self.assertEqual(r["notes"][0]["text"], "Gamma-7 is back from repair")
        code, r = self.call("GET", "/api/nk/ai/notes")
        self.assertEqual(len(r["notes"]), 1)
        self.assertTrue((Path(self.tmp.name) / X.NOTES_FILE).exists())
        code, r = self.call("POST", "/api/nk/ai/notes", {"id": n["id"], "delete": True})
        self.assertEqual(r["notes"], [])
        code, _ = self.call("POST", "/api/nk/ai/notes", {"text": "x"}, remote=True)
        self.assertEqual(code, 403)

    def test_detect_note_from_chat(self):
        devs = ["Gamma-7", "Octa-2"]
        self.assertEqual(X.detect_note("Gamma-7 is unplugged for repair", devs), "Gamma-7 is unplugged for repair.")
        self.assertEqual(X.detect_note("remember that Octa-2 runs in the garage", devs), "Octa-2 runs in the garage.")
        self.assertEqual(X.detect_note("Is Gamma-7 offline?", devs), "")
        self.assertEqual(X.detect_note("Why is my hashrate low", devs), "")

    def test_chat_saves_and_uses_notes_and_report_mentions_them(self):
        http, calls = _fake("Got it.")
        self.hub.ai.http = http
        snap = {"devices": [dict(fleet()[0], online=False)], "events": [], "tuning": [], "faults": {}, "nodes": {}}
        r = self.hub.ai.chat("Gamma-7 is unplugged for repair", [], snap, _ai())
        self.assertTrue(r["note_saved"])
        self.assertIn("Saved as a note", r["answer"])
        r = self.hub.ai.chat("Anything wrong?", [], snap, _ai())
        self.assertIn("Gamma-7 is unplugged for repair", calls[-1]["body"]["messages"][0]["content"])
        rep = self.hub.ai.make_report(snap, nk_ai.default_settings(), T0, manual=True)
        self.assertIn("Your notes:", rep["text"])
        self.assertIn("offline, as your note says", rep["text"])


class FeedbackTests(unittest.TestCase):
    def test_vote_scrub_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            hub = miner_hearth.FeatureHub(userdata_dir=Path(d), fetch=FakeEsplora(), clock=lambda: T0)
            http, _ = _fake(f"Your payout goes to {SYN_ADDR}; token=abc12345SECRET")
            hub.ai.http = http
            r = hub.ai.chat("where do my coins go? password=hunter22", [], {"devices": fleet()}, _ai())
            code, raw, _ = hub.handle("POST", "/api/nk/ai/feedback", "", json.dumps({"id": r["id"], "vote": "down"}).encode(), False)
            self.assertEqual(code, 200, raw)
            self.assertEqual(json.loads(raw)["counts"], {"up": 0, "down": 1})
            code, raw, _ = hub.handle("POST", "/api/nk/ai/feedback", "", json.dumps({"id": "nope", "vote": "up"}).encode(), False)
            self.assertEqual(code, 400)
            file_text = (Path(d) / X.FEEDBACK_FILE).read_text()
            for secret in (SYN_ADDR, "abc12345SECRET", "hunter22"):
                self.assertNotIn(secret, file_text)
            code, raw, _ = hub.handle("GET", "/api/nk/ai/feedback/export", "", b"", False)
            ex = json.loads(raw)
            self.assertEqual(len(ex["feedback"]), 1)
            self.assertEqual(ex["feedback"][0]["vote"], "down")
            code, _raw, _ = hub.handle("GET", "/api/nk/ai/feedback/export", "", b"", True)
            self.assertEqual(code, 403)
            hub.stop()
        h = dashboard.DASHBOARD_HTML
        self.assertIn('id="mh_ai_fb_export"', h)
        self.assertIn("nk11816Vote", h)


class QuickQuestionTests(unittest.TestCase):
    def test_buttons_exist(self):
        h = dashboard.DASHBOARD_HTML
        for label in ("Run diagnostics", "Why did my hashrate drop?", "Explain TOU", "How&#x27;s my pool luck?"):
            self.assertIn(label.replace("&#x27;", "'"), h)

    def test_ai_off_answers_from_code(self):
        m = nk_ai.AIManager(None, clock=lambda: T0)
        snap = {"devices": fleet(), "tuning": [{"ts": T0 - 60, "device": "Gamma-7", "kind": "frequency", "old": 600, "new": 575,
                                                "action": "step_down", "reason": "ASIC 66C > target 65C", "source": "autotune"}],
                "events": [], "settings_lines": ["- Time-of-Use Schedule: on; Pause hashrate-drop alerts during TOU: off; windows: none"]}
        r = m.quick("tuner", snap, nk_ai.default_settings())
        self.assertTrue(r["ok"])
        self.assertEqual(r["source"], "code")
        self.assertIn("lowered the frequency", r["answer"])
        r = m.quick("tou", snap, nk_ai.default_settings())
        self.assertIn("Settings → Time-of-Use Schedule", r["answer"])
        r = m.quick("luck", {"devices": fleet()}, nk_ai.default_settings())
        self.assertIn("I don't have that data", r["answer"])
        self.assertIn("Settings → Pool user stats", r["answer"])

    def test_openai_provider_with_own_key(self):
        http, calls = _fake("Gamma-7 is time-of-use limited; see [[set.schedule]].")
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        m.secret.set("sk-test-0000000000")
        r = m.quick("tou", {"devices": fleet()}, _ai(provider="openai"))
        self.assertTrue(r["ok"], r)
        self.assertTrue(calls[0]["url"].endswith("/chat/completions"))
        self.assertEqual(calls[0]["headers"]["Authorization"], "Bearer sk-test-0000000000")
        self.assertEqual(r["links"][0]["anchor"], "nkSetSchedule")
        self.assertFalse(r["compact"])
        self.assertNotIn("sk-test", json.dumps(m.public_status(_ai(provider="openai"))))


class SuggestionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ud = d / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True)
        ud.write_text(json.dumps({"schema": 3, "devices": [
            {"name": "Gamma-7", "ip": "192.0.2.7", "type": "gamma"}, {"name": "Octa-2", "ip": "192.0.2.8", "type": "nerdoctaxe"}]}))
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(d / "run"), "state_file": str(d / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        from dashboard import SharedState
        g = autotune.parse_config(autotune.load_raw_config(cfg), d, config_path=cfg, use_userdata=True)
        self.shared = SharedState([x.name for x in g.devices], g.state_file)
        self.tuner = autotune.Tuner(g, shared=self.shared, clock=lambda: T0, sleeper=lambda _s: None)
        self.shared.attach_tuner(self.tuner)
        self.hub = miner_hearth.attach_feature_hub(self.tuner, self.shared, start=False)
        self.hub.clock = lambda: T0
        self.events = []
        orig = self.hub.eventlog.write

        def spy(*a, **kw):
            self.events.append((a[0] if a else kw.get("kind"), kw))
            return orig(*a, **kw)
        self.hub.eventlog.write = spy

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def ask(self, answer, suggestions=True):
        http, _ = _fake(answer)
        self.hub.ai.http = http
        self.hub.update_settings({"ai": dict(_ai(), suggestions=suggestions)})
        return self.hub.ai.chat("Can you tune my alerts?", [], self.hub.ai_snapshot(), self.hub.settings.get()["ai"])

    def apply(self, sid, remote=False):
        code, raw, _ = self.hub.handle("POST", "/api/nk/ai/suggestion/apply", "", json.dumps({"id": sid}).encode(), remote)
        return code, json.loads(raw)

    def test_off_by_default(self):
        self.assertFalse(miner_hearth.default_app_settings()["ai"]["suggestions"])
        r = self.ask('Raise it.\nSUGGEST: {"setting": "alerts.hashrate_drop.drop_pct", "value": 40, "why": "fewer alerts"}', suggestions=False)
        self.assertEqual(r["suggestions"], [])
        self.assertNotIn("SUGGEST", r["answer"])
        self.assertTrue(r["rejected_suggestions"])

    def test_setting_needs_a_click_and_is_logged(self):
        r = self.ask('Raise it.\nSUGGEST: {"setting": "alerts.hashrate_drop.drop_pct", "value": 40, "why": "fewer alerts"}')
        self.assertEqual(len(r["suggestions"]), 1, r)
        sug = r["suggestions"][0]
        self.assertNotIn("patch", sug)
        self.assertEqual(self.hub.settings.get()["alerts"]["hashrate_drop"]["drop_pct"], 30, "nothing changes without Apply")
        code, res = self.apply(sug["id"], remote=True)
        self.assertEqual(code, 403)
        code, res = self.apply(sug["id"])
        self.assertEqual(code, 200, res)
        self.assertEqual(self.hub.settings.get()["alerts"]["hashrate_drop"]["drop_pct"], 40)
        self.assertIn("ai_suggestion_applied", [k for k, _ in self.events])
        code, res = self.apply(sug["id"])
        self.assertEqual(code, 400, "a card applies once")

    def test_cancel(self):
        r = self.ask('SUGGEST: {"setting": "schedule.pause_hashrate_alerts", "value": true, "why": "x"}')
        sid = r["suggestions"][0]["id"]
        code, raw, _ = self.hub.handle("POST", "/api/nk/ai/suggestion/cancel", "", json.dumps({"id": sid}).encode(), False)
        self.assertTrue(json.loads(raw)["ok"])
        self.assertFalse(self.hub.settings.get()["schedule"]["pause_hashrate_alerts"])
        self.assertEqual(self.apply(sid)[0], 400)
        self.assertIn("ai_suggestion_dismissed", [k for k, _ in self.events])

    def test_machine_change_goes_through_the_tuner_checks(self):
        r = self.ask('SUGGEST: {"machine": "gamma-7", "change": {"max_freq": 550}, "why": "cooler"}')
        sid = r["suggestions"][0]["id"]
        self.assertNotEqual(self.tuner.states["Gamma-7"].cfg.overrides.get("max_freq"), 550)
        code, res = self.apply(sid)
        self.assertEqual(code, 200, res)
        self.assertEqual(self.tuner.states["Gamma-7"].cfg.overrides.get("max_freq"), 550)
        self.assertTrue(any(t.get("source") == "ai_suggestion" for t in self.hub.tuning_log.list("Gamma-7")))

    def test_unsafe_suggestions_are_refused(self):
        r = self.ask('SUGGEST: {"machine": "Octa-2", "change": {"max_freq": 825}, "why": "more hash"}\n'
                     'SUGGEST: {"machine": "Gamma-7", "change": {"overclock_opt_in": true}, "why": "x"}\n'
                     'SUGGEST: {"machine": "Gamma-7", "change": {"asic_target_c": 75, "asic_max_c": 70}, "why": "x"}\n'
                     'SUGGEST: {"setting": "lan.pin", "value": "1234", "why": "x"}\n'
                     'SUGGEST: {"setting": "alerts.hashrate_drop.drop_pct", "value": 99, "why": "x"}')
        self.assertEqual(r["suggestions"], [])
        why = " | ".join(r["rejected_suggestions"])
        self.assertIn("NerdOCTAxe above 800 MHz needs the overclock opt-in", why)
        self.assertIn("only changed by hand", why)
        self.assertIn("must stay below", why)
        self.assertIn("can't be changed from a suggestion", why)
        # and the tuner itself refuses the NerdOCTAxe cap even if a stale card got through
        ok, err, _ = self.tuner.update_device_overrides("Octa-2", {"overrides": {"max_freq": 825}})
        self.assertFalse(ok)
        self.assertIn("opt-in", err)

    def test_apply_refused_when_turned_off(self):
        r = self.ask('SUGGEST: {"setting": "alerts.offline.minutes", "value": 10, "why": "x"}')
        sid = r["suggestions"][0]["id"]
        self.hub.update_settings({"ai": {"suggestions": False}})
        code, res = self.apply(sid)
        self.assertEqual(code, 400)
        self.assertIn("off", res["error"])
        self.assertEqual(self.hub.settings.get()["alerts"]["offline"]["minutes"], 3)

    def test_snapshot_has_tou_history_and_no_secrets(self):
        self.hub.update_settings({"webhooks": {"telegram_token": "999:SECRETTOKEN"}, "lan": {"pin": "4711"}})
        snap = self.hub.ai_snapshot()
        ctx = nk_ai.build_context(snap, True, T0, question="where are my TOU settings", compact=True)
        self.assertNotIn("SECRETTOKEN", ctx)
        self.assertNotIn("4711", ctx)
        self.assertIn("Current settings (no secrets)", ctx)
        self.assertIn("Data Swarm Hub does NOT have", ctx)
        self.assertIn("[[set.schedule]]", ctx)


class ReportAndContextTests(unittest.TestCase):
    def test_report_sections(self):
        snap = {"devices": fleet() + [{"name": "Axe-9", "type": "gamma", "online": False}], "events": [], "tuning": [], "faults": {},
                "history": [{"name": "Gamma-7", "24h": {"hr": (800.0, 700.0, 900.0), "asic": (60.0, 58.0, 62.0)},
                             "prev24h": {"hr": (1100.0, 1000.0, 1200.0), "asic": (59.0, 57.0, 61.0)}}]}
        prev = {"devices": {"Gamma-7": {"online": True}, "Octa-2": {"online": True}, "Axe-9": {"online": True}, "Old-1": {"online": True}}}
        text = nk_ai.plain_report(snap, T0, prev)
        self.assertIn("What changed:", text)
        self.assertIn("Gamma-7: average hashrate 800.0 GH/s vs 1.10 TH/s the day before (-27%)", text)
        self.assertIn("Axe-9: went offline since the last report", text)
        self.assertIn("Old-1: removed since the last report", text)
        self.assertIn("Flagged by Swarm Hub's checks:", text)
        self.assertIn("What to check:", text)
        self.assertIn("Axe-9: Not answering", text)

    def test_report_keeps_metrics_for_tomorrow(self):
        m = nk_ai.AIManager(None, clock=lambda: T0)
        rep = m.make_report({"devices": fleet()}, nk_ai.default_settings(), T0)
        self.assertEqual(rep["metrics"]["online"], 2)
        self.assertNotIn("metrics", m.public_status(nk_ai.default_settings())["last_report"])

    def test_ai_report_with_made_up_ui_falls_back(self):
        http, _ = _fake(BAD_TOU_ANSWER)
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        rep = m.make_report({"devices": fleet()}, _ai(), T0)
        self.assertEqual(rep["source"], "plain")
        self.assertIn("don't exist", rep["note"])

    def test_small_models_get_a_trimmed_context(self):
        big = {"devices": [dict(fleet()[0], name=f"Gamma-{i}") for i in range(40)],
               "events": [{"ts": T0 - i * 60, "level": "warn", "title": f"Alert {i}", "message": "x" * 100} for i in range(60)],
               "tuning": [], "settings_lines": ["- x" * 50]}
        full = nk_ai.build_context(big, True, T0)
        small = nk_ai.build_context(big, True, T0, compact=True)
        self.assertLessEqual(len(small), nk_ai.COMPACT_CONTEXT_CHARS + 250)
        self.assertLess(len(small), len(full))
        self.assertIn("Flagged readings", small)  # the verdicts always stay
        http, calls = _fake("ok")
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        r = m.chat("hi", [{"role": "user", "content": "q" * 3000}] * 10, big, _ai())
        self.assertTrue(r["compact"])
        body = calls[0]["body"]
        self.assertEqual(body["options"]["num_ctx"], 8192)
        self.assertLessEqual(len(body["messages"]), 1 + 4 + 1)


class ReleaseTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.1")
        self.assertEqual(autotune.APP_VERSION, "1.19.1")
        self.assertIn("(1, 19, 1, 0)", (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"))
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["devices"], [])
        self.assertIn("v1.19.1", cfg["_comment"])

    def test_step_interval_unchanged(self):
        self.assertIn("min_interval_sec: float = 60.0", (ROOT / "autotune.py").read_text())

    def test_risky_features_off_by_default(self):
        s = miner_hearth.default_app_settings()
        self.assertFalse(s["ai"]["enabled"])
        self.assertFalse(s["ai"]["suggestions"])
        self.assertFalse(s["ai"]["allow_remote_chat"])
        self.assertFalse(s["schedule"]["pause_hashrate_alerts"])

    def test_new_modules_in_the_exe_and_the_update(self):
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        for mod in ("nk_uimap", "nk_uimap_gen", "nk_aiextra", "nk_ui11816"):
            self.assertIn(f'"{mod}"', spec)
        self.assertIn('"test_v11816"', spec)
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1191_update as b  # v1.19.0 repo cleanup: the older per-release builders were removed
        self.assertEqual((b.VERSION, b.MIN_APP), ("1.19.1", "1.18.0"))
        for f in ("nk_uimap.py", "nk_uimap_gen.py", "nk_aiextra.py", "nk_ui11816.py", "nk_ai.py", "nk_verdicts.py", "nk_ui.py", "miner_hearth.py", "dashboard.py", "autotune.py"):
            self.assertIn(f, b.APP_FILES)
        for f in ("nk_update.py", "miner_dashboard.py"):
            self.assertNotIn(f, b.APP_FILES)

class ScrubTests11816(unittest.TestCase):
    def test_bare_api_keys_are_scrubbed(self):
        import nk_ai
        for k in ("sk-abcdef1234567890abcdef", "sk-proj-AbC123dEf456GhI789", "xai-0123456789abcdefXYZ", "gsk_abcdefghijklmnop12"):
            out = nk_ai.scrub_text("my key " + k + " ok")
            self.assertNotIn(k, out)
            self.assertIn("[key]", out)
        self.assertEqual(nk_ai.scrub_text("task-manager skills"), "task-manager skills")



class ReportHeadingTests11816(unittest.TestCase):
    def test_ai_report_without_the_three_sections_gets_them_added(self):
        import tempfile, nk_ai
        d = tempfile.mkdtemp()
        ai = nk_ai.AIManager(Path(d), clock=lambda: 1_900_000_000.0)
        ai._chat_raw = lambda s, msgs: "All good, nothing to say."
        st = nk_ai.default_settings(); st.update({"enabled": True, "ollama_model": "tiny"})
        rep = ai.make_report({"devices": []}, st, manual=True)
        self.assertEqual(rep["source"], "ai")
        self.assertIn("All good", rep["text"])
        for h in ("What changed:", "Flagged by", "What to check:"):
            self.assertIn(h, rep["text"])
        self.assertEqual(rep["note"], "")


if __name__ == "__main__":
    unittest.main()
