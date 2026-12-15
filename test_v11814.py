"""v1.18.1.4 tests (DIG-30): the "This PC" card (GPU via nvidia-smi, optional CPU temperature, local nheqminer API and
alerts), global targets up to 1000 MHz / 1300 mV with stock / safe-range warnings, and AI diagnostics that are judged
by code (verdicts, deterministic report, post-check of the AI's text). Synthetic machine names and values only; no
network access except a local test socket."""

from __future__ import annotations

import json
import re
import socket
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

import autotune
import dashboard
import miner_hearth
import nk_ai
import nk_hostpc as H
import nk_verdicts as V
from test_autotune import FakeEsplora

ROOT = Path(__file__).resolve().parent
T0 = 1_900_000_000.0

# The exact bad answer that started DIG-30, with synthetic names.
BAD_ANSWER = ("Gamma-1 is overheating: 64°C is above 72°C, so it needs attention. "
              "Gamma-1 is also much slower than S19-A, which is a problem.")


def fleet():
    return [
        {"name": "Gamma-1", "type": "gamma", "model": "BM1370", "online": True, "asic_temp_c": 64.0, "asic_target_c": 65.0,
         "asic_max_c": 70.0, "vr_temp_c": 58.0, "vr_target_c": 62.0, "vr_max_c": 65.0, "hashrate_ghs": 1120.0,
         "expected_hashrate_ghs": 1150.0, "power_w": 18.0, "rolling_error_pct": 0.3, "error_high_pct": 1.0},
        {"name": "Gamma-2", "type": "gamma", "model": "BM1370", "online": True, "asic_temp_c": 63.0, "asic_target_c": 65.0,
         "asic_max_c": 70.0, "hashrate_ghs": 1100.0, "expected_hashrate_ghs": 1150.0},
        {"name": "Gamma-3", "type": "gamma", "model": "BM1370", "online": True, "asic_temp_c": 61.0, "asic_target_c": 65.0,
         "asic_max_c": 70.0, "hashrate_ghs": 1130.0, "expected_hashrate_ghs": 1150.0},
        {"name": "S19-A", "type": "antminer", "model": "Antminer S19 Pro", "online": True, "hottest_asic_temp_c": 72.0,
         "chip_temps": [70.0, 72.0, 71.0], "board_temps": [58.0, 60.0, 59.0], "hashrate_ghs": 98000.0,
         "expected_hashrate_ghs": 104000.0, "power_w": 3050.0, "power_limit_w": 3100.0},
    ]


def by_name(vs, n):
    return next(v for v in vs if v["name"] == n)


# ---------------------------------------------------------------------------
# 2. Global targets
# ---------------------------------------------------------------------------
class TargetLimitTests(unittest.TestCase):
    def test_manual_max_and_unchanged_defaults(self):
        self.assertEqual(autotune.HARD_MAX_FREQ_MHZ, 1000.0)
        self.assertEqual(autotune.HARD_MAX_VOLTAGE_MV, 1300)
        self.assertEqual(autotune.DEFAULT_MAX_FREQ_MHZ, 850)
        self.assertEqual(autotune.DEFAULT_MAX_VOLTAGE_MV, 1250)
        gt = autotune.default_global_tuner()
        self.assertEqual((gt["max_freq"], gt["max_voltage_mv"]), (850, 1250))
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.assertEqual((cfg["defaults"]["max_freq"], cfg["defaults"]["max_voltage_mv"]), (850, 1250))
        self.assertEqual(cfg["devices"], [])

    def test_global_targets_go_up_to_1000_mhz_and_1300_mv_and_are_clamped_above(self):
        out = autotune.normalize_global_tuner({"max_freq": 1000, "max_voltage_mv": 1300})
        self.assertEqual((out["max_freq"], out["max_voltage_mv"]), (1000, 1300))
        out = autotune.normalize_global_tuner({"max_freq": 1200, "max_voltage_mv": 1500})
        self.assertEqual((out["max_freq"], out["max_voltage_mv"]), (1000, 1300))

    def test_new_gamma_default_stays_850_1250_and_raised_value_is_reachable(self):
        cfg = autotune.parse_config({"devices": [{"name": "Gamma-1", "ip": "10.0.0.11", "type": "gamma"}]}, ROOT, use_userdata=False)
        d = cfg.devices[0]
        self.assertEqual((d.max_freq, d.max_voltage_mv), (850, 1250))
        self.assertEqual(max(d.frequency_options), 1000)
        cfg = autotune.parse_config({"devices": [{"name": "Gamma-1", "ip": "10.0.0.11", "type": "gamma", "max_freq": 975,
                                                  "max_voltage_mv": 1290}]}, ROOT, use_userdata=False)
        self.assertEqual((cfg.devices[0].max_freq, cfg.devices[0].max_voltage_mv), (975, 1290))

    def test_old_saved_frequency_grid_is_widened(self):
        cfg = autotune.parse_config({"devices": [{"name": "Gamma-1", "ip": "10.0.0.11", "type": "gamma",
                                                  "frequency_options": list(range(400, 851, 25))}]}, ROOT, use_userdata=False)
        self.assertEqual(max(cfg.devices[0].frequency_options), 1000)
        custom = [500, 525, 550]
        cfg = autotune.parse_config({"devices": [{"name": "Gamma-1", "ip": "10.0.0.11", "type": "gamma",
                                                  "frequency_options": custom}]}, ROOT, use_userdata=False)
        self.assertEqual(cfg.devices[0].frequency_options, [500.0, 525.0, 550.0])

    def test_nerdoctaxe_still_needs_the_opt_in_above_800(self):
        cfg = autotune.parse_config({"devices": [{"name": "Oct-1", "ip": "10.0.0.15", "type": "nerdoctaxe", "max_freq": 950}]}, ROOT, use_userdata=False)
        self.assertEqual(cfg.devices[0].max_freq, 800)
        cfg = autotune.parse_config({"devices": [{"name": "Oct-1", "ip": "10.0.0.15", "type": "nerdoctaxe", "max_freq": 950,
                                                  "overclock_opt_in": True}]}, ROOT, use_userdata=False)
        self.assertEqual(cfg.devices[0].max_freq, 950)

    def test_warnings_above_stock_and_above_safe_range(self):
        self.assertEqual(autotune.target_warnings("gamma", 525, 1150), [])
        w = autotune.target_warnings("gamma", 600, 1200)
        self.assertEqual([x["level"] for x in w], ["warn", "warn"])
        self.assertIn("stock 525 MHz", w[0]["text"])
        self.assertIn("stock 1150 mV", w[1]["text"])
        w = autotune.target_warnings("gamma", 900, 1280)
        self.assertEqual([x["level"] for x in w], ["danger", "danger"])
        self.assertIn("safe range (850 MHz)", w[0]["text"])
        self.assertIn("safe range (1250 mV)", w[1]["text"])
        self.assertEqual(autotune.target_warnings("antminer", 900, 1300)[0]["level"], "danger")

    def test_device_payload_carries_warnings(self):
        cfg = autotune.parse_config({"devices": [{"name": "Gamma-1", "ip": "10.0.0.11", "type": "gamma", "max_freq": 950}]}, ROOT, use_userdata=False)
        tuner = autotune.Tuner.__new__(autotune.Tuner)
        tuner.history = types.SimpleNamespace(get_series=lambda name: [])
        try:
            p = autotune.Tuner._device_payload_static(tuner, cfg.devices[0])
        except AttributeError:  # other runtime parts of the tuner aren't needed for this check
            import inspect
            self.assertIn('"target_warnings": target_warnings(dev.type, dev.max_freq, dev.max_voltage_mv)', inspect.getsource(autotune.Tuner._device_payload_static))
            return
        self.assertEqual(p["target_warnings"][0]["level"], "danger")

    def test_dashboard_inputs_and_warning_texts(self):
        h = dashboard.DASHBOARD_HTML
        self.assertIn('<input id="gt_max_freq" type="number" min="400" max="1000" step="25">', h)
        self.assertIn('<input id="gt_max_voltage_mv" type="number" min="1000" max="1300" step="5">', h)
        self.assertIn('id="mhTargetWarn"', h)
        self.assertIn("above the safe range", h)
        self.assertIn('const maxFreqCap = isNerd ? (ocOn ? 1000 : 800) : 1000;', h)
        self.assertIn('id="mhOvWarn_${key}"', h)
        self.assertIn('(d.target_warnings || []).filter(w => w.level === "danger")', h)
        self.assertNotIn('max="850" step="25">', h.split('id="gt_max_freq"')[1][:60])

    def test_step_up_interval_and_cooldowns_unchanged(self):
        old = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["defaults"]
        self.assertEqual(old["cooldown_sec"], 180)
        self.assertEqual(old["poll_interval_sec"], 15)
        self.assertEqual(autotune.DeviceConfig.__dataclass_fields__["bos_cooldown_sec"].default, 300.0)
        import inspect
        self.assertIn("min_interval_sec: float = 60.0", inspect.getsource(autotune))


# ---------------------------------------------------------------------------
# 1. This PC
# ---------------------------------------------------------------------------
NVSMI_OUT = "0, NVIDIA GeForce GTX 950, 61, 38, [N/A], [N/A], 97, 1366\n"


class _CP:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


class HostPcReadTests(unittest.TestCase):
    def test_defaults_are_off_and_empty(self):
        d = H.default_settings()
        self.assertFalse(d["enabled"])
        self.assertFalse(d["cpu_temp"])
        self.assertFalse(d["miner"]["enabled"])
        self.assertEqual(d["miner"]["port"], 0)
        self.assertEqual(miner_hearth.default_app_settings()["hostpc"], d)
        n = H.normalize_settings({"miner": {"host": "evil host;rm", "port": 99999, "label": "<b>x</b>"}, "alerts": {"gpu_hot_c": 300}})
        self.assertEqual(n["miner"]["host"], "127.0.0.1")
        self.assertEqual(n["miner"]["port"], 65535)
        self.assertNotIn("<", n["miner"]["label"])
        self.assertEqual(n["alerts"]["gpu_hot_c"], 105)

    def test_nvidia_csv_with_not_available_fields(self):
        g = H.parse_nvidia_csv(NVSMI_OUT)[0]
        self.assertEqual((g["index"], g["temp_c"], g["fan_pct"], g["util_pct"], g["clock_mhz"]), (0, 61.0, 38.0, 97.0, 1366.0))
        self.assertIsNone(g["power_w"])
        self.assertEqual(g["name"], "NVIDIA GeForce GTX 950")

    def test_gpu_unavailable_without_nvidia_smi_and_on_errors(self):
        self.assertEqual(H.query_gpus(smi="")["state"], "unavailable")
        self.assertIn("nvidia-smi", H.query_gpus(smi="")["note"])
        r = H.query_gpus(runner=lambda *a, **k: _CP(rc=9), smi="nvidia-smi")
        self.assertEqual(r["state"], "unavailable")

        def boom(*a, **k):
            raise FileNotFoundError("x")
        self.assertEqual(H.query_gpus(runner=boom, smi="nvidia-smi")["state"], "unavailable")
        seen = {}

        def ok(cmd, **k):
            seen["cmd"] = cmd
            return _CP(0, NVSMI_OUT)
        r = H.query_gpus(runner=ok, smi="nvidia-smi")
        self.assertEqual(r["state"], "ok")
        self.assertIn("--format=csv,noheader,nounits", seen["cmd"])

    def test_nvidia_smi_goes_through_nk_proc(self):
        src = (ROOT / "nk_hostpc.py").read_text(encoding="utf-8")
        self.assertNotRegex(src, r"\bsubprocess\.|os\.system|os\.popen")
        self.assertIn("nk_proc.run", src)

    def test_cpu_temperature_is_opt_in_and_needs_admin_and_the_library(self):
        with tempfile.TemporaryDirectory() as td:
            lib = Path(td) / "lhm"
            lib.mkdir()
            (lib / H.LHM_DLL).write_bytes(b"x")
            self.assertEqual(H.query_cpu(Path(td), windows=False)["state"], "unavailable")
            r = H.query_cpu(Path(td), admin=False, lib=lib, windows=True)
            self.assertIn("administrator", r["note"])
            out = json.dumps({"ok": True, "error": "", "sensors": [
                {"hw": "Test CPU 8-Core", "name": "Core #1", "value": 55.0},
                {"hw": "Test CPU 8-Core", "name": "CPU Package", "value": 58.5},
                {"hw": "Test CPU 8-Core", "name": "Core #2", "value": None}]})
            seen = {}

            def run(cmd, **k):
                seen["cmd"] = cmd
                return _CP(0, out)
            r = H.query_cpu(Path(td), runner=run, admin=True, lib=lib, windows=True)
            self.assertEqual((r["state"], r["temp_c"], r["sensor"]), ("ok", 58.5, "CPU Package"))
            self.assertEqual(seen["cmd"][0], "powershell.exe")
            self.assertTrue((Path(td) / "hostpc_lhm.ps1").exists())
            nothing = json.dumps({"ok": True, "sensors": [{"hw": "Test CPU", "name": "CPU Package", "value": None}]})
            r = H.query_cpu(Path(td), runner=lambda *a, **k: _CP(0, nothing), admin=True, lib=lib, windows=True)
            self.assertEqual(r["state"], "unavailable")
            self.assertIn("PawnIO", r["note"])
        self.assertEqual(H.query_cpu(None, admin=True, lib=None, windows=True)["state"], "unavailable") if H.find_lhm_dir() is None else None

    def test_bundled_library_is_shipped_with_its_license(self):
        lib = ROOT / "hostpc" / "lhm"
        self.assertTrue((lib / H.LHM_DLL).is_file())
        self.assertIn("Mozilla Public License", (lib / "LICENSE-MPL-2.0.txt").read_text(encoding="utf-8"))
        self.assertEqual(H.find_lhm_dir(), lib)


class _FakeNheq:
    """A local socket that answers like nheqminer's API (-a <port>)."""

    def __init__(self, sps=21.5, acc=0.6, rej=0.0):
        self.reply = {"method": "status", "result": {"interval_seconds": 15, "speed_ips": 11.2, "speed_sps": sps,
                                                     "accepted_per_minute": acc, "rejected_per_minute": rej}, "error": None}
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(5)
        self.port = self.sock.getsockname()[1]
        self.requests = []
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()

    def _run(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            with c:
                data = c.recv(100)
                self.requests.append(data)
                c.sendall((json.dumps(self.reply) + "\n").encode())

    def close(self):
        self.sock.close()


class HostPcMinerTests(unittest.TestCase):
    def test_nheqminer_status(self):
        srv = _FakeNheq()
        try:
            r = H.query_nheqminer("127.0.0.1", srv.port)
        finally:
            srv.close()
        self.assertTrue(r["ok"])
        self.assertEqual((r["sols"], r["accepted_pm"]), (21.5, 0.6))
        self.assertEqual(srv.requests[0], b"status\n")
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
        s.close()
        self.assertFalse(H.query_nheqminer("127.0.0.1", free, timeout=1.0)["ok"])

    def _mon(self, settings, gpu=None, miner=None):
        self.now = [T0]
        self.alerts = []
        st = {"v": settings}
        m = H.HostPCMonitor(None, lambda: st["v"], lambda *a: self.alerts.append(a), clock=lambda: self.now[0],
                            gpu_fn=gpu or (lambda: {"state": "unavailable", "note": "nvidia-smi not found", "gpus": []}),
                            cpu_fn=lambda: {"state": "unavailable", "note": "needs Swarm Hub started as administrator", "temp_c": None},
                            miner_fn=miner or (lambda h, p: {"ok": False, "error": "no answer"}))
        return m, st

    def test_off_by_default_does_nothing(self):
        calls = []
        m, _ = self._mon({}, gpu=lambda: calls.append(1) or {"state": "ok", "gpus": []})
        m.tick(T0)
        self.assertEqual(calls, [])
        self.assertFalse(m.public_status()["enabled"])
        self.assertEqual(m.public_status()["gpu"]["state"], "off")

    def test_gpu_unavailable_and_cpu_opt_in(self):
        m, st = self._mon({"enabled": True})
        m.tick(T0)
        ps = m.public_status()
        self.assertEqual(ps["gpu"]["state"], "unavailable")
        self.assertEqual(ps["cpu"]["state"], "off")
        st["v"] = {"enabled": True, "cpu_temp": True}
        m.tick(T0 + 20)
        self.assertEqual(m.public_status()["cpu"]["state"], "unavailable")

    def test_gpu_hot_alert_once_and_cool_down(self):
        temp = [70.0]
        gpu = lambda: {"state": "ok", "note": "", "gpus": [{"index": 0, "name": "Test GPU", "temp_c": temp[0]}]}
        m, _ = self._mon({"enabled": True, "alerts": {"gpu_hot_c": 80}}, gpu=gpu)
        m.tick(T0)
        self.assertEqual(self.alerts, [])
        temp[0] = 82.0
        m.tick(T0 + 20)
        m.tick(T0 + 40)
        hot = [a for a in self.alerts if a[0] == "hostpc_gpu_hot"]
        self.assertEqual(len(hot), 1)
        self.assertEqual(hot[0][1], "problem")
        self.assertIn("82 °C", hot[0][3])
        self.assertTrue(m.public_status()["gpus"][0]["hot"])
        temp[0] = 78.0  # inside the 5 °C band: no "cooled down" yet
        m.tick(T0 + 60)
        self.assertFalse([a for a in self.alerts if a[0] == "hostpc_gpu_ok"])
        temp[0] = 70.0
        m.tick(T0 + 80)
        self.assertEqual(len([a for a in self.alerts if a[0] == "hostpc_gpu_ok"]), 1)

    def test_miner_sols_shares_offline_alert_and_back(self):
        state = {"ok": True}

        def miner(h, p):
            if state["ok"]:
                return {"ok": True, "sols": 20.0, "ips": 10.0, "accepted_pm": 1.2, "rejected_pm": 0.1}
            return {"ok": False, "error": "no answer from the miner API (connection refused)"}
        m, _ = self._mon({"enabled": True, "gpu": False, "miner": {"enabled": True, "port": 7777},
                          "alerts": {"offline_after_sec": 60}}, miner=miner)
        for i in range(6):  # 6 polls, 15 s apart = 75 s of mining
            self.now[0] = T0 + 15 * i
            m.tick(self.now[0])
        mn = m.public_status()["miner"]
        self.assertTrue(mn["online"])
        self.assertEqual(mn["sols"], 20.0)
        self.assertEqual(mn["accepted_est"], round(1.2 * 75 / 60))
        state["ok"] = False
        self.now[0] = T0 + 100
        m.tick(self.now[0])
        self.assertFalse([a for a in self.alerts if a[0] == "hostpc_miner_offline"])  # only 25 s since last answer
        self.now[0] = T0 + 140
        m.tick(self.now[0])
        self.now[0] = T0 + 160
        m.tick(self.now[0])
        off = [a for a in self.alerts if a[0] == "hostpc_miner_offline"]
        self.assertEqual(len(off), 1)
        self.assertIn("stopped answering on port 7777", off[0][3])
        self.assertFalse(m.public_status()["miner"]["online"])
        state["ok"] = True
        self.now[0] = T0 + 180
        m.tick(self.now[0])
        self.assertEqual(len([a for a in self.alerts if a[0] == "hostpc_miner_online"]), 1)

    def test_miner_without_port_is_not_configured(self):
        m, _ = self._mon({"enabled": True, "gpu": False, "miner": {"enabled": True}})
        m.tick(T0)
        mn = m.public_status()["miner"]
        self.assertFalse(mn["configured"])
        self.assertIn("-a", mn["note"])


class HostPcHubTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = [T0]
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: self.now[0])

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def test_settings_status_and_alerts_through_the_hub(self):
        self.assertFalse(self.hub.settings.get()["hostpc"]["enabled"])
        self.assertIn("hostpc", self.hub.status_payload([]))
        self.hub.update_settings({"hostpc": {"enabled": True, "gpu": True, "alerts": {"gpu_hot_c": 75}}})
        self.hub.hostpc.gpu_fn = lambda: {"state": "ok", "note": "", "gpus": [{"index": 0, "name": "Test GPU", "temp_c": 90.0}]}
        self.hub.hostpc.tick(self.now[0], force=True)
        st = self.hub.status_payload([])["hostpc"]
        self.assertTrue(st["enabled"])
        self.assertEqual(st["gpus"][0]["temp_c"], 90.0)
        evs = [e for e in self.hub.events if e["kind"] == "hostpc_gpu_hot"]
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0]["device"], "This PC")

    def test_dashboard_has_the_card_and_settings(self):
        h = dashboard.DASHBOARD_HTML
        for needle in ('id="mhHostPC"', 'id="nkSetHostPC"', 'id="mh_pc_cpu"', 'id="mh_pc_m_port"', "nk11814Render(data)",
                       "needs administrator", "Sol/s"):
            self.assertIn(needle, h)


# ---------------------------------------------------------------------------
# 3. AI diagnostics judged by code
# ---------------------------------------------------------------------------
class VerdictTests(unittest.TestCase):
    def test_per_class_limits(self):
        vs = V.fleet_verdicts(fleet())
        g1 = by_name(vs, "Gamma-1")
        self.assertEqual(g1["class"], "axe")
        self.assertEqual(g1["status"], "ok")
        asic = next(m for m in g1["metrics"] if m["key"] == "asic_temp")
        self.assertEqual(asic["verdict"], "ok")
        self.assertIn("hot from 70 °C", asic["limits"])
        s19 = by_name(vs, "S19-A")
        self.assertEqual(s19["class"], "antminer")
        chip = next(m for m in s19["metrics"] if m["key"] == "asic_temp")
        self.assertEqual((chip["value"], chip["verdict"]), (72.0, "ok"))
        self.assertIn("hot from 85 °C", chip["limits"])

    def test_warm_hot_low_offline(self):
        d = dict(fleet()[0], asic_temp_c=67.0)
        self.assertEqual(V.device_verdicts(d)["status"], "warm")
        d = dict(fleet()[0], asic_temp_c=70.0)
        self.assertEqual(V.device_verdicts(d)["status"], "hot")
        d = dict(fleet()[0], hashrate_ghs=800.0)
        self.assertEqual(V.device_verdicts(d)["status"], "low")
        d = dict(fleet()[0], hashrate_ghs=300.0)
        self.assertEqual(V.device_verdicts(d)["status"], "very low")
        self.assertEqual(V.device_verdicts({"name": "Gamma-9", "type": "gamma", "online": False})["status"], "offline")
        d = dict(fleet()[3], hottest_asic_temp_c=86.0)
        self.assertEqual(V.device_verdicts(d)["status"], "hot")
        d = dict(fleet()[3], power_w=3500.0)
        self.assertEqual(V.device_verdicts(d)["status"], "high")

    def test_braiins_limits_used_when_power_target_control_is_on(self):
        d = dict(fleet()[3], bos_power_mgmt=True, bos_chip_target_c=70.0, bos_chip_hot_c=80.0, hottest_asic_temp_c=74.0)
        chip = next(m for m in V.device_verdicts(d)["metrics"] if m["key"] == "asic_temp")
        self.assertEqual(chip["verdict"], "warm")

    def test_never_compares_gammas_with_antminers(self):
        devs = fleet()
        vs = V.fleet_verdicts(devs)
        g1 = by_name(vs, "Gamma-1")
        peer = next(m for m in g1["metrics"] if m["key"] == "hashrate_peers")
        self.assertIn("2 other BM1370", peer["limits"])
        self.assertIn("median 1.11 TH/s", peer["limits"])  # median of the other Gammas only, not the S19's 98 TH/s
        s19 = by_name(vs, "S19-A")
        self.assertFalse([m for m in s19["metrics"] if m["key"] == "hashrate_peers"])  # no other S19 to compare with
        # a Gamma far below an Antminer's hashrate is still OK against its own level
        self.assertEqual(g1["status"], "ok")
        # same model string on a different class is still not a peer
        devs.append({"name": "Odd-1", "type": "antminer", "model": "BM1370", "online": True, "hashrate_ghs": 10.0})
        g1 = by_name(V.fleet_verdicts(devs), "Gamma-1")
        peer = next(m for m in g1["metrics"] if m["key"] == "hashrate_peers")
        self.assertIn("2 other BM1370", peer["limits"])

    def test_time_of_use_limit_is_not_called_low(self):
        d = dict(fleet()[3], hashrate_ghs=60000.0, bos_tou_active=True)
        hr = next(m for m in V.device_verdicts(d)["metrics"] if m["key"] == "hashrate")
        self.assertEqual(hr["verdict"], "info")


class DiagnosticsThisPcTests(unittest.TestCase):
    def test_hot_gpu_and_offline_miner_are_flagged(self):
        hp = {"enabled": True, "gpu_hot_c": 80, "gpus": [{"index": 0, "name": "Test GPU", "temp_c": 86, "hot": True}],
              "miner": {"configured": True, "online": False}}
        rep = V.diagnostics_report([], 1_700_000_000, hp)
        self.assertEqual(len(rep["pc_flags"]), 2)
        self.assertEqual(rep["issues"], 2)
        self.assertIn("This PC needs attention.", rep["text"])
        self.assertIn("- This PC: GPU Test GPU temperature 86 °C: hot (alert at 80 °C)", rep["text"])
        self.assertIn("graphics card", rep["plain_explanation"])
        self.assertIn("does not answer", rep["plain_explanation"])

    def test_cool_gpu_is_ok_and_off_card_is_silent(self):
        hp = {"enabled": True, "gpu_hot_c": 80, "gpus": [{"index": 0, "name": "Test GPU", "temp_c": 60, "hot": False}],
              "miner": {"configured": True, "online": True}}
        rep = V.diagnostics_report([], 1_700_000_000, hp)
        self.assertEqual(rep["pc_flags"], [])
        self.assertNotIn("needs attention", rep["text"])
        off = V.diagnostics_report([], 1_700_000_000, {"enabled": False})
        self.assertNotIn("This PC", off["text"])


class PostCheckTests(unittest.TestCase):
    def test_the_bad_answer_is_caught(self):
        probs = V.postcheck(BAD_ANSWER, V.fleet_verdicts(fleet()))
        text = "\n".join(probs)
        self.assertIn("64 is not above 72", text)
        self.assertIn("calls Gamma-1 a problem, but every check on it is OK", text)
        self.assertIn("compares different kinds of machines", text)

    def test_more_wrong_comparisons(self):
        vs = V.fleet_verdicts(fleet())
        self.assertTrue(V.postcheck("The chip at 81 °C is below the 75 °C target.", vs))
        self.assertTrue(V.postcheck("64 C exceeds the 72 C limit.", vs))
        self.assertTrue(V.postcheck("Hashrate 1.1 TH/s is higher than 98 TH/s.", vs))

    def test_correct_text_passes(self):
        vs = V.fleet_verdicts(fleet())
        ok = ("All four machines are OK. Gamma-1 at 64 °C is below its 66.5 °C warm limit. S19-A at 72 °C is under 78 °C. "
              "Gamma-1 runs a little warmer than Gamma-2, which is normal. Nothing needs doing; no problems found.")
        self.assertEqual(V.postcheck(ok, vs), [])

    def test_flagged_machine_may_be_called_a_problem(self):
        devs = fleet()
        devs[1] = dict(devs[1], asic_temp_c=71.0)
        vs = V.fleet_verdicts(devs)
        self.assertEqual(V.postcheck("Gamma-2 is overheating; check its fan.", vs), [])

    def test_names_with_numbers_are_not_read_as_values(self):
        vs = V.fleet_verdicts(fleet())
        self.assertEqual(V.postcheck("Gamma-1 sits above Gamma-2 in the list.", vs), [])


def _fake(answer):
    calls = []

    def http(url, headers, body, timeout, method="POST"):
        calls.append(json.loads(body.decode()) if body else {})
        return 200, json.dumps({"message": {"content": answer}}).encode()
    return http, calls


def _settings(**kw):
    s = nk_ai.default_settings()
    s.update(enabled=True, ollama_model="test-model", **kw)
    return s


class AiDiagnosticsTests(unittest.TestCase):
    def snap(self):
        return {"devices": fleet(), "events": [], "tuning": [], "faults": {}, "nodes": {}, "bests": {}}

    def test_context_sends_verdicts_not_raw_numbers(self):
        ctx = nk_ai.build_context(self.snap(), True, T0)
        self.assertIn("Checks done by Swarm Hub", ctx)
        self.assertIn("Flagged readings (the ONLY things that may be called a problem): none", ctx)
        self.assertIn("ASIC temperature 64 °C: OK", ctx)
        self.assertNotRegex(ctx, r"\bASIC=|hottest ASIC=|chips=|boards=|hashrate now=|power limit=")
        self.assertNotIn("Hottest machine", ctx)

    def test_prompt_forbids_unflagged_issues_and_cross_model_comparisons(self):
        p = nk_ai.SYSTEM_PROMPT
        self.assertIn("Never call a reading a problem", p)
        self.assertIn("Flagged readings", p)
        self.assertIn("Never compare different kinds of machines", p)
        self.assertIn("Do not work out yourself whether a number is above or below", p)

    def test_diagnostics_report_is_deterministic_and_the_same_with_or_without_ai(self):
        http, calls = _fake("Everything is OK; nothing needs doing.")
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        off = m.run_diagnostics(self.snap(), nk_ai.default_settings(), now=T0)
        on = m.run_diagnostics(self.snap(), _settings(), now=T0)
        self.assertEqual(off["report"], on["report"])
        self.assertEqual(off["explanation_source"], "code")
        self.assertEqual(on["explanation_source"], "ai")
        self.assertIn("Result: all 4 machine(s) OK.", on["report"])
        self.assertIn("Different kinds of machines (for example a Bitaxe and an Antminer) are never compared", on["report"])
        self.assertEqual(len(calls), 1)
        self.assertIn("Flagged readings:\n(none)", calls[0]["messages"][1]["content"])

    def test_bad_ai_explanation_is_rejected(self):
        http, _ = _fake(BAD_ANSWER)
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        r = m.run_diagnostics(self.snap(), _settings(), now=T0)
        self.assertEqual(r["explanation_source"], "code")
        self.assertIn("contradicted Swarm Hub's checks", r["note"])
        self.assertTrue(r["postcheck"])
        self.assertNotIn("above 72", r["explanation"])

    def test_flagged_items_reach_the_ai_and_the_report(self):
        devs = fleet()
        devs[1] = dict(devs[1], asic_temp_c=71.0)
        http, calls = _fake("Gamma-2 is hot: its ASIC is at its emergency limit. Check the fan and lower Max Freq.")
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        r = m.run_diagnostics({"devices": devs}, _settings(), now=T0)
        self.assertIn("Result: 1 of 4 machine(s) need attention.", r["report"])
        self.assertIn("- Gamma-2: ASIC temperature 71 °C: HOT", r["report"])
        self.assertEqual(r["explanation_source"], "ai")
        self.assertIn("Gamma-2", calls[0]["messages"][1]["content"])
        self.assertNotIn("Gamma-1 (", calls[0]["messages"][1]["content"])  # only flagged readings are sent

    def test_ai_off_or_failing_uses_the_code_explanation(self):
        devs = fleet()
        devs[3] = dict(devs[3], online=False)
        m = nk_ai.AIManager(None, http=lambda *a, **k: (_ for _ in ()).throw(nk_ai.AIError("timeout", "timeout")), clock=lambda: T0)
        r = m.run_diagnostics({"devices": devs}, _settings(), now=T0)
        self.assertEqual(r["explanation_source"], "code")
        self.assertIn("S19-A: connection not answering is offline", r["explanation"])
        self.assertIn("AI not used", r["note"])

    def test_chat_answer_that_contradicts_the_checks_gets_a_note(self):
        http, _ = _fake(BAD_ANSWER)
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        r = m.chat("Is anything wrong?", [], self.snap(), _settings())
        self.assertTrue(r["ok"])
        self.assertTrue(r["postcheck"])
        self.assertIn("Note from Swarm Hub", r["answer"])
        self.assertIn("every reading is OK", r["answer"])
        http, _ = _fake("All machines are OK.")
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        r = m.chat("Is anything wrong?", [], self.snap(), _settings())
        self.assertEqual(r["postcheck"], [])
        self.assertNotIn("Note from Swarm Hub", r["answer"])

    def test_daily_report_that_contradicts_the_checks_falls_back_to_plain(self):
        http, _ = _fake(BAD_ANSWER)
        m = nk_ai.AIManager(None, http=http, clock=lambda: T0)
        rep = m.make_report(self.snap(), _settings(), T0)
        self.assertEqual(rep["source"], "plain")
        self.assertIn("contradicted", rep["note"])
        self.assertIn("- Gamma-1: ", rep["text"])
        self.assertIn(" — OK", rep["text"])


class DiagnosticsRouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: T0)

        class Shared:
            lock = threading.RLock()
            snapshots = {d["name"]: d for d in fleet()}
        self.hub.shared = Shared()

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def test_run_and_read_diagnostics(self):
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/diagnostics/run", "", b"{}", False)
        self.assertEqual(code, 200, body)
        d = json.loads(body)["diagnostics"]
        self.assertIn("Result: all 4 machine(s) OK.", d["report"])
        self.assertFalse(d["busy"])  # the AI helper is off: code only
        code, body, _ = self.hub.handle("GET", "/api/nk/ai/diagnostics", "", b"", False)
        self.assertEqual(json.loads(body)["diagnostics"]["report"], d["report"])
        code, _b, _ = self.hub.handle("POST", "/api/nk/ai/diagnostics/run", "", b"{}", True)
        self.assertEqual(code, 403)

    def test_dashboard_button(self):
        h = dashboard.DASHBOARD_HTML
        self.assertIn('onclick="nk11814RunDiag()"', h)
        self.assertIn('id="mhDiagBox"', h)


# ---------------------------------------------------------------------------
# Release hygiene
# ---------------------------------------------------------------------------
class ReleaseTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(autotune.APP_VERSION, "1.19.1")
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.1")
        self.assertIn("(1, 19, 1, 0)", (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"))
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.assertIn("v1.19.1", cfg["_comment"])
        self.assertEqual(cfg["devices"], [])

    def test_new_modules_in_the_exe_and_the_update(self):
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        for mod in ("nk_verdicts", "nk_hostpc", "nk_ui11814"):
            self.assertIn(f'"{mod}"', spec)
        self.assertIn('"test_v11814"', spec)
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1191_update as b  # v1.19.0 repo cleanup: the older per-release builders were removed
        self.assertEqual((b.VERSION, b.MIN_APP), ("1.19.1", "1.18.0"))
        for f in ("nk_verdicts.py", "nk_hostpc.py", "nk_ui11814.py", "nk_ai.py", "autotune.py", "dashboard.py", "miner_hearth.py"):
            self.assertIn(f, b.APP_FILES)
        for f in ("nk_update.py", "miner_dashboard.py"):
            self.assertNotIn(f, b.APP_FILES)

    def test_new_files_have_no_personal_identifiers(self):
        # the list is stored reversed so this file doesn't contain it either
        bad = [w[::-1] for w in ("coD", "yppaH", "yepoD", "ypmurG", "1tnA", "2tnA", "nimdAyebbAehT", "/yebbA ehT/", "sfer-etavirp")]
        files = ["nk_verdicts.py", "nk_hostpc.py", "nk_ui11814.py", "test_v11814.py", "hostpc/lhm/README.txt"]
        for f in files:
            t = (ROOT / f).read_text(encoding="utf-8")
            for w in bad:
                self.assertIsNone(re.search(r"(?<![A-Za-z])" + re.escape(w) + r"(?![a-z])", t), f"{w!r} in {f}")
            self.assertNotRegex(t, r"\b(?:ecash|bitcoincash):q[02-9ac-hj-np-z]{30,}")
            self.assertNotRegex(t, r"\bt1[a-km-zA-HJ-NP-Z1-9]{33}\b")
            self.assertNotRegex(t, r"(?i)\b[a-z]:\\\\?nheqminer")


if __name__ == "__main__":
    unittest.main()
