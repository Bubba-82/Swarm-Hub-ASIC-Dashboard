"""v1.18.1.3 tests: best-share session (later of boot / pool switch), Braiins power-target reasons and the
time-of-use exit sequence, the workers dropdown, the AI helper's coaching/formatting/knowledge base and the card
header buttons. Only synthetic values and public test vectors are used; no network access."""

from __future__ import annotations

import json
import re
import tempfile
import types
import unittest
from pathlib import Path

import autotune
import braiins_api
import dashboard
from mock_server import BraiinsMockState, CGMinerState, MockBraiinsGrpc, MockBraiinsRest, MockCGMiner
import test_autotune as TA

ROOT = Path(__file__).resolve().parent
T0 = 1_900_000_000.0
WINDOW = {"max_freq": None, "asic_target_c": None, "bos_power_target_w": 1500, "windows": ["Peak"]}


class _Machine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.mocks, self.hubs, self.loggers = [], [], []

    def tearDown(self):
        for h in self.hubs:
            h.stop()
        for m in self.mocks:
            m.stop()
        for lg in self.loggers:
            try:
                lg.close()
            except Exception:
                pass
        self.tmp.cleanup()

    def _stack(self, devs, clock=None):
        return TA.V18MinerHearthTests._stack(self, devs, clock=clock)

    def _req(self, shared, method, path, body=None, ip="127.0.0.1"):
        return TA.V18MinerHearthTests._req(self, shared, method, path, body=body, ip=ip)


# ---------------------------------------------------------------------------
# Items 3 / 4: Braiins power target, reasons, time-of-use exit
# ---------------------------------------------------------------------------
class BraiinsTouExitTests(_Machine):
    def _bos(self, limit=3000.0, target=3000, chips=72.0):
        self.now = [2_000_000.0]
        cg = MockCGMiner(CGMinerState(firmware_kind="braiins-plus", ghs_5s=95000.0, board_temps=[55.0, 56.0, 55.0],
                                      chip_temps=[chips, chips - 1, chips], power_limit_w=limit,
                                      tuner_chain_statuses=["Stable"] * 3), port=0).start()
        bos = BraiinsMockState(username="root", password="pw-test", power_target_w=target, min_w=1200, max_w=3400)
        grpc = MockBraiinsGrpc(bos, port=0).start()
        rest = MockBraiinsRest(bos, port=0).start()
        self.mocks.extend([cg, grpc, rest])
        stack = self._stack([{"name": "S19", "ip": "127.0.0.1", "type": "antminer", "cgminer_port": cg.port, "port": rest.port,
                              "bos_grpc_port": grpc.port, "bos_username": "root", "bos_password": "pw-test", "bos_power_mgmt": True,
                              "bos_min_watts": 1200, "bos_max_watts": 3400, "bos_cooldown_sec": 60}], clock=lambda: self.now[0])
        tuner = stack[3]
        st = tuner.states["S19"]
        st.bos_last_target_w = target
        st.bos_last_change_ts = self.now[0] - 10_000
        self.window = [None]
        tuner._schedule_limits = lambda cfg, reading=None: self.window[0]
        return cg, bos, stack, st

    def _poll(self, tuner, n=1, dt=60):
        for _ in range(n):
            self.now[0] += dt
            tuner.run(once=True)

    def _sets(self, bos):
        return [c for c in bos.calls if "SetPowerTarget" in str(c.get("path"))]

    def test_window_enter_then_exit_restores_target_in_one_step_with_grace(self):
        cg, bos, (_ud, _gc, shared, tuner, hub), st = self._bos()
        self.window[0] = dict(WINDOW)
        self._poll(tuner)
        self.assertEqual(bos.power_target_w, 1500)
        self.assertTrue(st.bos_tou_active)
        self.assertEqual(st.bos_pre_tou_w, 3000)
        cg.state.power_limit_w = 1500.0
        self._poll(tuner, 3)
        self.assertEqual(len(self._sets(bos)), 1)
        # window ends: one direct SetPowerTarget back to 3000, counters reset, grace started
        st.bos_short_polls, st.bos_cap_w, st.bos_cap_note = 2, 1500, "stale"
        self.window[0] = None
        self._poll(tuner)
        self.assertEqual(bos.power_target_w, 3000)
        self.assertEqual(len(self._sets(bos)), 2)
        self.assertFalse(st.bos_tou_active)
        self.assertIsNone(st.bos_cap_w)
        self.assertEqual(st.bos_cap_note, "")
        self.assertIn("Time-of-use window ended", st.bos_last_reason)
        self.assertGreater(st.bos_grace_until, self.now[0] + 500)
        self.assertEqual(st.cfg.bos_cooldown_sec, 60)  # step interval untouched
        # Braiins ramps slowly: still 1500 W for several polls inside the grace -> no cap, no "capping" note
        for _ in range(6):
            self._poll(tuner)
            self.assertIsNone(st.bos_cap_w)
        self.assertEqual([e for e in hub.tuning_log.list("S19") if e["kind"] == "power_cap"], [])
        _s, data, _ = self._req(shared, "GET", "/api/status")
        d = next(x for x in data["devices"] if x["name"] == "S19")
        self.assertGreater(d["bos_ramping_sec"], 0)
        self.assertEqual(d["bos_cap_note"], "")
        # ramp done -> nothing else happens
        cg.state.power_limit_w = 3000.0
        self._poll(tuner, 3)
        self.assertIsNone(st.bos_cap_w)
        self.assertEqual(len(self._sets(bos)), 2)

    def test_real_cap_after_grace_is_flagged_with_braiins_reason(self):
        cg, bos, (_ud, _gc, shared, tuner, hub), st = self._bos()
        self.window[0] = dict(WINDOW)
        self._poll(tuner)
        cg.state.power_limit_w = 1500.0
        self.window[0] = None
        self._poll(tuner)
        # Braiins DPS really holds it at 2400 W after the ramp; hottest sensor at its Hot limit
        bos.dps_enabled, bos.current_target_w, bos.cool_target_c, bos.cool_hot_c, bos.highest_c = True, 2400, 70.0, 80.0, 79.0
        cg.state.power_limit_w = 2400.0
        self._poll(tuner, 9)  # 540 s: still inside the 600 s grace
        self.assertIsNone(st.bos_cap_w)
        self._poll(tuner, 4)
        self.assertEqual(st.bos_cap_w, 2400)
        self.assertEqual(st.bos_reason_kind, "dps")
        self.assertIn("Dynamic Power Scaling has lowered the power to 2,400 W", st.bos_cap_note)
        self.assertIn("80 °C", st.bos_cap_note)
        caps = [e for e in hub.tuning_log.list("S19") if e["kind"] == "power_cap"]
        self.assertEqual(len(caps), 1)
        _s, data, _ = self._req(shared, "GET", "/api/status")
        d = next(x for x in data["devices"] if x["name"] == "S19")
        self.assertEqual(d["bos_reason_kind"], "dps")
        self.assertEqual(d["bos_braiins"]["cooling"]["hot_c"], 80.0)
        self.assertEqual(d["bos_braiins"]["highest_c"], 79.0)

    def test_tuning_chain_is_not_a_cap(self):
        cg, bos, (_ud, _gc, shared, tuner, hub), st = self._bos()
        st.bos_last_target_w, bos.power_target_w = 3000, 3000
        st.bos_last_change_ts = self.now[0] - 900  # our change 15 min ago, grace over
        cg.state.power_limit_w = 2200.0
        cg.state.tuner_chain_statuses = ["Tuning individual chips", "Stable", "Testing performance profile"]
        self._poll(tuner, 5)
        self.assertIsNone(st.bos_cap_w)
        cg.state.tuner_chain_statuses = ["Stable"] * 3
        self._poll(tuner, 3)
        self.assertEqual(st.bos_cap_w, 2200)

    def test_restart_inside_window_returns_to_configured_max(self):
        cg, bos, (_ud, _gc, shared, tuner, hub), st = self._bos(limit=1500.0, target=1500)
        st.bos_last_target_w = None  # fresh Swarm Hub start inside the window
        self.window[0] = dict(WINDOW)
        self._poll(tuner)
        self.assertTrue(st.bos_tou_active)
        self.assertIsNone(st.bos_pre_tou_w)
        self.window[0] = None
        self._poll(tuner)
        self.assertEqual(bos.power_target_w, 3400)

    def test_hot_chips_at_window_end_still_step_down(self):
        cg, bos, (_ud, _gc, shared, tuner, hub), st = self._bos()
        self.window[0] = dict(WINDOW)
        self._poll(tuner)
        cg.state.chip_temps = [85.0, 84.0, 85.0]
        self.window[0] = None
        self._poll(tuner)
        self.assertEqual(st.bos_last_action, "power_down")
        self.assertLess(bos.power_target_w, 1500)

    def test_target_changed_on_the_miner_is_adopted_not_reported_as_cap(self):
        cg, bos, (_ud, _gc, shared, tuner, hub), st = self._bos(limit=2500.0, target=2500)
        st.bos_last_target_w = 3000  # stale request; Braiins' saved target is 2500
        self._poll(tuner, 4)
        self.assertIsNone(st.bos_cap_w)
        self.assertEqual(st.bos_last_target_w, 2500)
        self.assertEqual(st.bos_reason_kind, "adopted")
        self.assertEqual([e for e in hub.tuning_log.list("S19") if e["kind"] == "power_cap"], [])


class BraiinsReasonUnitTests(unittest.TestCase):
    def test_reasons_in_plain_words(self):
        e = braiins_api.explain_power_limit
        self.assertEqual(e(3600, 3400, {"max_w": 3400})["kind"], "max_limit")
        self.assertIn("at most 3,400 W", e(3600, 3400, {"max_w": 3400})["text"])
        self.assertEqual(e(3000, 2000, {"tuner_state": "TUNING"})["kind"], "tuning")
        self.assertEqual(e(3000, 2000, {}, chain_statuses=[{"status": "Testing performance profile"}])["kind"], "tuning")
        self.assertEqual(e(3000, 2500, {"config_target_w": 2500})["kind"], "saved_lower")
        d = e(3000, 2400, {"dps": {"enabled": True, "mode": "BOOST"}, "current_target_w": 2400})
        self.assertEqual(d["kind"], "dps")
        self.assertIn("BOOST", d["text"])
        self.assertEqual(e(3000, 2400, {}, dps_text="Enabled")["kind"], "dps")
        lower = e(3000, 2400, {"dps": {"enabled": True, "mode": "NORMAL"}, "cooling": {"target_c": 70.0, "hot_c": 80.0}, "highest_c": 73.0}, our_target_c=75.0)
        self.assertIn("target temperature (70 °C) is below Swarm Hub's chip target (75 °C)", lower["text"])
        self.assertEqual(e(3000, 2400, {}, dps_text="Disabled")["kind"], "unknown")
        self.assertEqual(e(3000, 2400, {"cooling": {"hot_c": 80.0}, "highest_c": 80.0})["kind"], "cooling")
        self.assertEqual(e(3000, 3000, {})["kind"], "none")
        for v in ("RAW", "{", "PowerLimit"):
            self.assertNotIn(v, e(3000, 2400, {})["text"])

    def test_tunerstatus_dps_string_and_dict_powerlimit_are_not_caps(self):
        for dps in ("Disabled", None):
            st = CGMinerState(firmware_kind="braiins-plus", power_limit_w=3000.0, dps_text=dps or "Enabled")
            cg = MockCGMiner(st, port=0).start()
            try:
                cfg = TA.antminer_cfg(cgminer_port=cg.port) if hasattr(TA, "antminer_cfg") else None
                rd = autotune.fetch_reading(cfg)
            finally:
                cg.stop()
            self.assertEqual(rd.dps_state, dps or "Enabled")
            self.assertIsNone(rd.scaled_power_limit_w)
            self.assertEqual(autotune.effective_power_limit_w(rd), 3000.0)

    def test_chains_tuning(self):
        self.assertTrue(braiins_api.chains_tuning([{"status": "Tuning individual chips"}]))
        self.assertFalse(braiins_api.chains_tuning([{"status": "Stable"}, {"status": ""}]))
        self.assertFalse(braiins_api.chains_tuning(None))

    def test_power_status_reads_dps_cooling_and_hottest_sensor(self):
        bos = BraiinsMockState(password="pw-test", power_target_w=3000, current_target_w=2600, dps_enabled=True, dps_mode=2,
                               dps_min_w=1500, cool_target_c=70.0, cool_hot_c=80.0, cool_dangerous_c=90.0, highest_c=77.5)
        g = MockBraiinsGrpc(bos, port=0).start()
        try:
            s = braiins_api.get_power_status("127.0.0.1", password="pw-test", grpc_port=g.port, timeout=3)
        finally:
            g.stop()
        self.assertTrue(s["ok"])
        self.assertEqual((s["current_target_w"], s["config_target_w"], s["profile_target_w"]), (2600, 3000, 3000))
        self.assertEqual(s["dps"]["enabled"], True)
        self.assertEqual(s["dps"]["mode"], "BOOST")
        self.assertEqual(s["dps"]["min_power_w"], 1500)
        self.assertEqual(s["cooling"], {"mode": "auto", "target_c": 70.0, "hot_c": 80.0, "dangerous_c": 90.0})
        self.assertEqual((s["highest_c"], s["highest_location"]), (77.5, "chip"))
        self.assertEqual((s["min_w"], s["max_w"]), (1800, 3400))
        # read-only: no SetPowerTarget / SetDPS
        self.assertFalse([c for c in bos.calls if "Set" in c["path"]])

    def test_set_power_target_is_persisted_save_and_apply(self):
        bos = BraiinsMockState(password="pw-test", power_target_w=3000)
        g = MockBraiinsGrpc(bos, port=0).start()
        try:
            r = braiins_api.set_power_target("127.0.0.1", 2800, password="pw-test", grpc_port=g.port, http_port=1, timeout=3)
        finally:
            g.stop()
        self.assertEqual(r["transport"], "grpc")
        sets = [c for c in bos.calls if c["path"].endswith("/SetPowerTarget")]
        self.assertEqual(sets[-1]["save_action"], 2)  # SAVE_ACTION_SAVE_AND_APPLY: saved to the config and applied
        self.assertEqual(bos.power_target_w, 2800)


# ---------------------------------------------------------------------------
# Items 1 / 2: best share session (later of boot / pool switch), all-time >= session
# ---------------------------------------------------------------------------
import nk_extras  # noqa: E402

POOL_A = "stratum+tcp://pool-a.example.com:3333|user.rig"
POOL_B = "stratum+tcp://pool-b.example.com:3333|user.rig"


class SessionSinceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "session_best.json"

    def tearDown(self):
        self.tmp.cleanup()

    def _bos(self, tr, now, up, pk, pool_best, boot_best):
        return tr.update("S", boot_best, up, [], now, active_pool_key=pk, active_pool_best=pool_best, post_switch_diffs=[],
                         all_time_hint=boot_best, prefer_active_pool_best=True, has_active_pool_best=True)

    def test_braiins_new_pool_switch_moves_session_start_and_survives_restart_of_miner_hearth(self):
        t0 = T = 1_900_000_000.0
        tr = nk_extras.SessionBestTracker(self.path)
        r = self._bos(tr, T, 3600, POOL_A, 5e8, 5e8)
        self.assertAlmostEqual(r["session_start_ts"], t0 - 3600, delta=1)
        T += 600
        r = self._bos(tr, T, 4200, POOL_B, 2e7, 5e8)  # failover to a pool never used since boot
        self.assertAlmostEqual(r["session_start_ts"], T, delta=1)
        self.assertEqual(r["session_best"], 2e7)
        self.assertGreaterEqual(r["all_time_best"], r["session_best"])
        sw = r["switch_ts"]
        # Swarm Hub restarts: the switch time is read back from the file
        tr2 = nk_extras.SessionBestTracker(self.path)
        r2 = self._bos(tr2, T + 300, 4500, POOL_B, 3e7, 5e8)
        self.assertEqual(r2["switch_ts"], sw)
        self.assertAlmostEqual(r2["session_start_ts"], sw, delta=1)
        self.assertEqual(r2["session_best"], 3e7)

    def test_braiins_failback_to_pool_used_since_boot_counts_from_boot(self):
        T = 1_900_000_000.0
        tr = nk_extras.SessionBestTracker(self.path)
        self._bos(tr, T, 3600, POOL_A, 5e8, 5e8)
        self._bos(tr, T + 60, 3660, POOL_B, 1e6, 5e8)
        r = self._bos(tr, T + 120, 3720, POOL_A, 5e8, 5e8)  # back to the first pool: its Best Share counts since boot
        self.assertEqual(r["session_best"], 5e8)
        self.assertAlmostEqual(r["session_start_ts"], T - 3600, delta=1)

    def test_miner_reboot_resets_switch_and_reboot_while_away_is_detected(self):
        T = 1_900_000_000.0
        tr = nk_extras.SessionBestTracker(self.path)
        self._bos(tr, T, 3600, POOL_A, 5e8, 5e8)
        self._bos(tr, T + 60, 3660, POOL_B, 1e6, 5e8)
        # Swarm Hub was closed; the miner rebooted and has been up longer than before (uptime didn't go down)
        tr2 = nk_extras.SessionBestTracker(self.path)
        r = self._bos(tr2, T + 20_000, 9000, POOL_A, 1e5, 1e5)
        self.assertTrue(r["restarted"])
        self.assertIsNone(r.get("switch_ts"))
        self.assertAlmostEqual(r["session_start_ts"], T + 20_000 - 9000, delta=1)
        self.assertEqual(r["all_time_best"], 5e8)  # the record stays

    def test_axe_pool_switch_session_since_switch(self):
        T = 1_900_000_000.0
        tr = nk_extras.SessionBestTracker(self.path)
        r = tr.update("Axe", 1e6, 7200, [], T, active_pool_key=POOL_A, all_time_hint=4e9)
        self.assertAlmostEqual(r["session_start_ts"], T - 7200, delta=1)
        r = tr.update("Axe", 1e6, 7260, [], T + 60, active_pool_key=POOL_B, post_switch_diffs=[], all_time_hint=4e9)
        self.assertAlmostEqual(r["session_start_ts"], T + 60, delta=1)
        r = tr.update("Axe", 3e6, 7320, [], T + 120, active_pool_key=POOL_B, post_switch_diffs=[3e6], all_time_hint=4e9)
        self.assertAlmostEqual(r["session_start_ts"], T + 60, delta=1)
        self.assertEqual(r["session_best"], 3e6)
        self.assertGreaterEqual(r["all_time_best"], r["session_best"])

    def test_all_time_is_raised_from_since_boot_best(self):
        T = 1_900_000_000.0
        tr = nk_extras.SessionBestTracker(self.path)
        r = tr.update("S", 9e9, 100, [], T, active_pool_key=POOL_A, active_pool_best=1e9, prefer_active_pool_best=True, has_active_pool_best=True)
        self.assertEqual(r["all_time_best"], 9e9)

    def test_card_shows_only_session_and_all_time(self):
        h = dashboard.DASHBOARD_HTML
        self.assertNotIn("Since boot (all pools)", h)
        self.assertIn("since the pool switch", h)
        self.assertIn('sb.session_from === "pool_switch"', h)
        self.assertIn('isFieldVisible("shares_best_diff") && !isFieldVisible("session_best")', h)


# ---------------------------------------------------------------------------
# Item 5: workers dropdown, item 7: card header buttons
# ---------------------------------------------------------------------------
class UiTests(unittest.TestCase):
    def test_workers_dropdown_keeps_open_state_and_hides_inactive(self):
        h = dashboard.DASHBOARD_HTML
        for needle in ("open: {}, showOff: {}", "function nk11813WsToggle(ev, el)", "ev.preventDefault();", "NK11811.open[k] = !NK11811.open[k]",
                       '${NK11811.open[wkey] ? " open" : ""}', "w.online !== false", '"show " + off.length + " inactive"', "hide inactive"):
            self.assertIn(needle, h)

    def test_restart_and_remove_stay_on_one_line(self):
        h = dashboard.DASHBOARD_HTML
        self.assertIn(".card-btns { display: inline-flex; align-items: center; gap: 4px; flex-wrap: nowrap; white-space: nowrap; }", h)
        i = h.index('<span class="card-btns">')
        seg = h[i:h.index("</span>", i)]
        self.assertIn("Rename</button>", seg)
        self.assertIn("nk11812RestartBtn(d, online)", seg)
        self.assertIn("Remove</button>", seg)

    def test_cap_tile_names_the_braiins_reason(self):
        h = dashboard.DASHBOARD_HTML
        for needle in ("NK11813_CAP_WHY", 'dps: "Braiins DPS lowered it"', 'tuning: "Braiins tuner still profiling"', "ramping · ",
                       "bos_ramping_sec", "Braiins' hottest"):
            self.assertIn(needle, h)

    def test_dashboard_scripts_parse(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        h = dashboard.DASHBOARD_HTML
        blocks = re.findall(r"<script>(.*?)</script>", h, re.S)
        self.assertTrue(blocks)
        with tempfile.TemporaryDirectory() as d:
            for n, b in enumerate(blocks):
                f = Path(d) / f"b{n}.js"
                f.write_text(b, encoding="utf-8")
                r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr[:500])


# ---------------------------------------------------------------------------
# Item 6: AI helper
# ---------------------------------------------------------------------------
import nk_ai  # noqa: E402
import nk_ai_kb  # noqa: E402


def _snap():
    now = 1_900_000_000.0
    devs = [
        {"name": "Axe-1", "type": "gamma", "online": True, "hashrate_ghs": 1150.0, "best_diff": 3.89e9, "best_session_diff": 2.5e7,
         "asic_temp_c": 61.0, "power_w": 18.0},
        {"name": "S19-1", "type": "antminer", "online": True, "hashrate_ghs": 98000.0, "best_diff": 1.2e9, "best_session_diff": 4.4e8,
         "chip_temps": [66.0, 68.0, 67.0], "hottest_asic_temp_c": 68.0, "power_w": 3100.0},
        {"name": "Axe-2", "type": "nerdaxe", "online": False},
    ]
    bests = {"Axe-1": {"session_best": 2.5e7, "all_time_best": 3.89e9, "all_time_ts": now - 2 * 86400, "session_start_ts": now - 3600}}
    events = [{"ts": now - 600 - i, "level": "warn", "title": "Hashrate drop", "message": "S19-1 below baseline"} for i in range(5)]
    return {"devices": devs, "events": events, "tuning": [], "faults": {}, "nodes": {}, "bests": bests}, now


class AiHelperTests(unittest.TestCase):
    def test_numbers_are_formatted_the_dashboard_way(self):
        self.assertEqual(nk_ai.fmt_diff(3.89e9), "3.89G")
        self.assertEqual(nk_ai.fmt_diff(1.5e12), "1.50T")
        self.assertEqual(nk_ai.fmt_diff(2.2e15), "2.20P")
        self.assertEqual(nk_ai.fmt_diff(4.4e8), "440.00M")
        self.assertEqual(nk_ai.fmt_diff(25000), "25.0K")
        self.assertEqual(nk_ai.fmt_ghs(1150.0), "1.15 TH/s")
        self.assertEqual(nk_ai.fmt_ghs(98000.0), "98.00 TH/s")
        self.assertEqual(nk_ai.fmt_ghs(550.0), "550.0 GH/s")

    def test_highest_share_difficulty_fact_names_miner_and_when(self):
        snap, now = _snap()
        ctx = nk_ai.build_context(snap, True, now)
        self.assertIn("Highest share difficulty by any connected miner: 3.89G by Axe-1, reached ", ctx)
        self.assertIn("(2.0 days ago)", ctx)
        self.assertIn("Current session's best share: 440.00M by S19-1", ctx)
        self.assertNotRegex(ctx, r"\d\.\d+e[+-]\d")  # no 3.89e+09 anywhere
        self.assertIn("hashrate 98.00 TH/s", ctx)  # v1.18.1.5: as a verdict line (nk_verdicts), not a raw field
        self.assertIn("2 of 3 machines online", ctx)
        self.assertIn("Offline machines right now: Axe-2", ctx)
        # v1.18.1.4 (DIG-30): no fleet-wide "hottest machine" any more - it compared an Antminer with a Bitaxe
        self.assertNotIn("Hottest machine", ctx)
        self.assertIn("hottest chip 68 °C: OK", ctx)
        # alerts are grouped instead of five raw lines
        self.assertIn("[warn] Hashrate drop ×5", ctx)
        self.assertEqual(ctx.count("Hashrate drop"), 1)

    def test_coaching_prompt(self):
        p = nk_ai.SYSTEM_PROMPT
        for needle in ("Plain words first", "cause first, then the fix", "in context", "3.89e+09", "raw log lines", "cannot change miners"):
            self.assertIn(needle, p)

    def test_chat_sends_coaching_prompt_facts_and_matching_beginner_notes(self):
        seen = {}

        def http(url, headers, body, timeout, method="POST"):
            seen["body"] = json.loads(body.decode())
            return 200, json.dumps({"message": {"content": "Axe-1 holds the record: 3.89G."}}).encode()

        m = nk_ai.AIManager(None, http=http, clock=lambda: _snap()[1])
        s = nk_ai.default_settings()
        s.update(enabled=True, ollama_model="small-model")
        r = m.chat("show me the highest share difficulty achieved by any connected miner", [], _snap()[0], s)
        self.assertTrue(r["ok"], r)
        sysmsg = seen["body"]["messages"][0]["content"]
        self.assertIn("Plain words first", sysmsg)
        self.assertIn("Highest share difficulty by any connected miner: 3.89G by Axe-1", sysmsg)
        self.assertIn("Background notes", sysmsg)
        self.assertIn("Best share = the highest difficulty", sysmsg)
        self.assertNotIn("Odds of a block", sysmsg)  # only matching topics
        self.assertLess(len(sysmsg), 6500)  # small enough for little local models (v1.18.1.9: +~120 for the per-machine type / firmware text)

    def test_knowledge_base_covers_beginner_topics_and_is_generic(self):
        for tid in ("hashrate", "shares", "best_share", "blocks", "solo_pool", "odds", "efficiency", "electricity", "temps", "nodes",
                    "orphan", "payouts", "braiins", "failover", "errors"):
            self.assertIn(tid, nk_ai_kb.TOPICS)
        self.assertEqual(nk_ai_kb.select("how does hashrate work? what is TH/s")[0], "hashrate")
        self.assertIn("odds", nk_ai_kb.select("what are my odds of finding a block solo"))
        self.assertIn("orphan", nk_ai_kb.select("my block was invalidated by avalanche"))
        self.assertEqual(nk_ai_kb.select("hello there"), [])
        self.assertLessEqual(len(nk_ai_kb.select("hashrate share block solo odds temps node payout")), nk_ai_kb.MAX_TOPICS)
        text = " ".join(t for _k, t in nk_ai_kb.TOPICS.values())
        self.assertLess(len(text), 9000)
        self.assertEqual(nk_ai.scrub_text(text), text)  # nothing that looks like an address, key, MAC, e-mail or IP
        self.assertNotRegex(text, r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


class PackagingTests(unittest.TestCase):
    def test_version_spec_and_changelog(self):
        self.assertEqual(autotune.APP_VERSION, "1.19.0")
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")
        self.assertIn("(1, 19, 0, 0)", (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"))
        self.assertIn("## v1.18.1.3", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        self.assertIn('"nk_ai_kb"', spec)
        self.assertIn('"test_v11813"', spec)
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.assertIn("v1.19.0", cfg["_comment"])


if __name__ == "__main__":
    unittest.main()
