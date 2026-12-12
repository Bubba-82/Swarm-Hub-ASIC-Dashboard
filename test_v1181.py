"""v1.18.1 tests: hashrate-drop alerts that follow time-of-use limits, the Braiins / CGMiner session best share,
and live-update fixes (version check, merging, import check, start-up crash log). Synthetic values only."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path

import miner_dashboard
import miner_hearth
import nk_update
from test_autotune import FakeEsplora, antminer_cfg, gamma_cfg, reading

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import make_update  # noqa: E402

T0 = 1_800_000_000.0
SETTINGS = {"alerts": {"cooldown_min": 30, "hashrate_drop": {"enabled": True, "drop_pct": 30, "baseline_min": 30,
                                                              "sustain_min": 5, "tou_grace_min": 15}}}


def feed(am, name, t0, minutes, step_s, make, caps=None):
    """Poll every step_s seconds for `minutes`; returns (events, end time)."""
    events = []
    t = t0
    end = t0 + minutes * 60
    while t < end:
        events += am.evaluate(name, make(t), SETTINGS, t, caps=caps(t) if callable(caps) else caps)
        t += step_s
    return [e for e in events if e.get("kind") == "hashrate_drop" or e.get("type") == "hashrate_drop"
            or "hashrate dropped" in str(e.get("title", ""))], t


class TouHashrateAlertTests(unittest.TestCase):
    def test_frequency_cap_scales_the_baseline(self):
        am = miner_hearth.AlertManager()
        ev, t = feed(am, "axe", T0, 40, 30, lambda t: reading(hashrate=1000.0, frequency=600))
        self.assertEqual(ev, [])
        cap = {"max_freq": 400.0, "power_w": None}
        # the tuner brings the clock down to the window's cap: hashrate follows (2/3)
        ev, t = feed(am, "axe", t, 40, 30, lambda t: reading(hashrate=660.0, frequency=400), caps=cap)
        self.assertEqual(ev, [], "an intentional time-of-use cap is not a hashrate drop")

    def test_real_drop_below_the_scaled_expectation_still_alerts(self):
        am = miner_hearth.AlertManager()
        _, t = feed(am, "axe", T0, 40, 30, lambda t: reading(hashrate=1000.0, frequency=600))
        cap = {"max_freq": 400.0, "power_w": None}
        ev, t = feed(am, "axe", t, 14, 30, lambda t: reading(hashrate=300.0, frequency=400), caps=cap)
        self.assertEqual(ev, [], "inside the grace period after the change")
        ev, t = feed(am, "axe", t, 8, 30, lambda t: reading(hashrate=300.0, frequency=400), caps=cap)
        self.assertEqual(len(ev), 1)
        self.assertIn("scaled to the time-of-use limit", ev[0]["message"])

    def test_power_cap_on_braiins_antminer(self):
        am = miner_hearth.AlertManager()
        _, t = feed(am, "s19", T0, 40, 30, lambda t: reading(hashrate=100000.0, frequency=None, power=3000.0))
        cap = {"max_freq": None, "power_w": 2000.0}
        ev, t = feed(am, "s19", t, 40, 30, lambda t: reading(hashrate=72000.0, frequency=None, power=1990.0), caps=cap)
        self.assertEqual(ev, [])
        ev, t = feed(am, "s19", t, 10, 30, lambda t: reading(hashrate=30000.0, frequency=None, power=1200.0), caps=cap)
        self.assertEqual(len(ev), 1, "a hashboard failing during the window is still reported")

    def test_without_limits_a_drop_alerts_as_before(self):
        am = miner_hearth.AlertManager()
        _, t = feed(am, "axe", T0, 40, 30, lambda t: reading(hashrate=1000.0, frequency=600))
        ev, t = feed(am, "axe", t, 6, 30, lambda t: reading(hashrate=500.0, frequency=600))
        self.assertEqual(len(ev), 1)
        self.assertNotIn("scaled", ev[0]["message"])

    def test_unscalable_samples_wait_instead_of_alerting(self):
        am = miner_hearth.AlertManager()
        _, t = feed(am, "axe", T0, 40, 30, lambda t: reading(hashrate=1000.0, frequency=None, power=None))
        cap = {"max_freq": 400.0, "power_w": None}
        ev, t = feed(am, "axe", t, 25, 30, lambda t: reading(hashrate=600.0, frequency=None, power=None), caps=cap)
        self.assertEqual(ev, [])

    def test_hub_reports_the_limits_it_applies(self):
        with tempfile.TemporaryDirectory() as td:
            hub = miner_hearth.FeatureHub(userdata_dir=Path(td), fetch=FakeEsplora(), clock=lambda: T0)
            dt = datetime.fromtimestamp(T0)
            win = {"name": "Peak", "enabled": True, "start": "00:00", "end": "00:00", "days": [dt.weekday()],
                   "axe_max_freq_mhz": 450, "bos_power_target_w": 2100}
            s = miner_hearth.merge_settings(miner_hearth.default_app_settings(), {"schedule": {"enabled": True, "windows": [win]}})
            axe = gamma_cfg(name="axe1")
            self.assertEqual(hub._alert_caps(axe, reading(), s, T0), {"max_freq": 450.0, "power_w": None})
            s19 = antminer_cfg(name="s19", bos_power_mgmt=True)
            self.assertEqual(hub._alert_caps(s19, reading(), s, T0), {"max_freq": None, "power_w": 2100.0})
            self.assertIsNone(hub._alert_caps(antminer_cfg(name="stock"), reading(), s, T0))
            off = miner_hearth.merge_settings(miner_hearth.default_app_settings(), {})
            self.assertIsNone(hub._alert_caps(axe, reading(), off, T0))
            self.assertEqual(miner_hearth.default_app_settings()["alerts"]["hashrate_drop"]["tou_grace_min"], 15)


POOL_A = "stratum+tcp://pool-a.example:3333"
POOL_B = "stratum+tcp://pool-b.example:3334"


def ant(summary, uptime, active_a=True, a_best=466_207_618.0, b_best=46_875.0, last=108_700.0):
    pools = [
        {"pool": 0, "url": POOL_A, "user": "synthuser.rig", "status": "Alive", "stratum_active": active_a, "best_share": a_best},
        {"pool": 1, "url": POOL_B, "user": "synthuser.rig", "status": "Alive", "stratum_active": not active_a, "best_share": b_best},
    ]
    if not active_a:
        pools.reverse()
    return reading(best_diff=summary, best_session_diff=None, uptime_sec=uptime, pools=pools, pool_url=pools[0]["url"],
                   pool_user="synthuser.rig", last_submitted_diff=last, last_share_estimated=False, frequency=None)


class SessionBestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = [T0]
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: self.now[0])
        self.hub.settings.update({"blocks": {"enabled": False}})
        self.cfg = antminer_cfg(name="Ant-S")

    def tearDown(self):
        self.tmp.cleanup()

    def poll(self, r):
        self.now[0] += 30
        self.hub.on_poll(self.cfg, r, self.now[0])
        return r

    def test_active_pool_best_after_failover_and_failback(self):
        self.poll(ant(1_674_815_121.0, 90_000))
        self.poll(ant(1_674_815_121.0, 90_030, active_a=False))          # failover to the backup pool
        self.assertEqual(self.hub.session_best.get("Ant-S")["session_best"], 46_875.0)
        r = self.poll(ant(1_674_815_121.0, 90_060, active_a=True))       # failback to the pool seen this boot
        self.assertEqual(r.best_session_diff, 466_207_618.0, "matches the miner's pool Best Share, not a later share")
        sb = self.hub.session_best.get("Ant-S")
        self.assertEqual(sb["since_boot_best"], 1_674_815_121.0)
        self.assertEqual(sb["pool_source"], "active_pool")
        self.assertFalse(sb["pool_switched"])

    def test_state_left_by_an_older_version_is_corrected(self):
        self.hub.session_best.data["Ant-S"] = {"session_best": 108_700.0, "session_start_ts": T0, "last_uptime": 89_000.0,
                                               "all_time_best": 1_674_815_121.0, "tracking_since": T0, "source": "pool_switch",
                                               "pool_source": "failback_reset", "active_pool_key": f"pool:0|{POOL_A}|synthuser.rig",
                                               "pool_switched": True, "api_best_baseline": 1_674_815_121.0,
                                               "pool_best_baseline": 466_207_618.0, "seen_pools": {f"pool:1|{POOL_B}|synthuser.rig": 46_875.0}}
        r = self.poll(ant(1_674_815_121.0, 90_000))
        self.assertEqual(r.best_session_diff, 466_207_618.0)

    def test_reboot_starts_a_new_session(self):
        self.poll(ant(1_674_815_121.0, 90_000))
        r = self.poll(ant(5_000_000.0, 60, a_best=2_000_000.0, b_best=0.0))
        self.assertEqual(r.best_session_diff, 2_000_000.0)
        self.assertEqual(self.hub.session_best.get("Ant-S")["since_boot_best"], 5_000_000.0)

    def test_diagnostics_include_the_tracker_without_pool_users(self):
        self.poll(ant(1_674_815_121.0, 90_000))
        self.poll(ant(1_674_815_121.0, 90_030, active_a=False))
        d = miner_hearth._session_best_diag(self.hub.session_best.get("Ant-S"))
        self.assertEqual(d["since_boot_best"], 1_674_815_121.0)
        self.assertIn("pool-b.example:3334", d["active_pool"])
        text = json.dumps(d)
        self.assertNotIn("synthuser", text)
        self.assertIn("user hidden", text)

    def test_card_no_longer_shows_since_boot(self):
        # v1.18.1.3: only "session / all-time" is shown on Antminer cards (the since-boot line was confusing)
        import nk_ui19
        src = Path(nk_ui19.__file__).read_text(encoding="utf-8")
        self.assertNotIn("Since boot (all pools)", src)


def make_pkg(files: dict[str, bytes], version="1.18.1", min_app="1.18.0") -> bytes:
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "pkg"
        for rel, body in files.items():
            (src / rel).parent.mkdir(parents=True, exist_ok=True)
            (src / rel).write_bytes(body)
        out = Path(td) / "u.zip"
        nk_update.build_package(src, out, version, min_app)
        return out.read_bytes()


class CardSessionBestTests(unittest.TestCase):
    def test_device_card_gets_the_corrected_session_best(self):
        import autotune
        cfg = antminer_cfg(name="Ant-C")
        with tempfile.TemporaryDirectory() as d:
            gcfg = autotune.GlobalConfig(devices=[cfg], log_dir=Path(d), log_file=Path(d) / "autotune.log",
                                         csv_file=Path(d) / "autotune.csv", dry_run=True)

            class Shared:
                def __init__(self):
                    self.snap = {}

                def update_device(self, name, fields):
                    self.snap.setdefault(name, {}).update(fields)

                def is_dry_run(self):
                    return True

            shared = Shared()
            tuner = autotune.Tuner(gcfg, clock=lambda: T0, sleeper=lambda _s: None, shared=shared)
            state = tuner.states["Ant-C"]
            r = reading(best_session_diff=108_700.0)

            def inner(st):
                st._nk_reading = r
                shared.update_device("Ant-C", {"best_session_diff": r.best_session_diff})
                return autotune.Decision("hold", None, "test", 0)

            class Hub:
                def on_poll(self, cfg, rd, now, state=None):
                    rd.best_session_diff = 466_207_618.0
                    rd.best_session_diff_display = ""

            tuner._poll_device_inner = inner
            tuner.hub = Hub()
            tuner.poll_device(state)
            self.assertEqual(shared.snap["Ant-C"]["best_session_diff"], 466_207_618.0)


class LiveUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ud = Path(self.tmp.name)
        self._has = nk_update.program_has_module

    def tearDown(self):
        nk_update.program_has_module = self._has
        self.tmp.cleanup()

    def mgr(self, shipped, running):
        m = nk_update.UpdateManager(self.ud, shipped, clock=lambda: T0)
        m.running_version = running
        st = nk_update._read_state(self.ud)
        st["enabled"] = True
        nk_update._write_state(self.ud, st)
        return m

    def test_import_scan_skips_optional_imports(self):
        body = b"import os\nimport nk_new_part\ntry:\n    import webview\nexcept ImportError:\n    webview = None\n" \
               b"def f():\n    from nk_lazy import x\n    return x\n"
        self.assertEqual(nk_update.package_imports({"app/nk_x.py": body}), {"os", "nk_new_part", "nk_lazy"})
        miss = nk_update.missing_imports({"app/nk_x.py": body}, has_module=lambda n: n == "os")
        self.assertEqual(miss, ["nk_lazy", "nk_new_part"])

    def test_min_version_uses_the_running_version(self):
        # a 1.17.0 program running the 1.17.1 update accepts a package that needs 1.17.1
        self.mgr("1.17.0", "1.17.1")
        cur = self.ud / "updates" / "current" / "app"
        cur.mkdir(parents=True)
        (cur / "nk_part_a.py").write_text("X = 1\n")
        st = nk_update._read_state(self.ud)
        st["current"] = {"version": "1.17.1"}
        nk_update._write_state(self.ud, st)
        m = nk_update.UpdateManager(self.ud, "1.17.0", clock=lambda: T0)
        m.running_version = "1.17.1"
        data = make_pkg({"app/dashboard.py": b"import nk_part_a\n"}, "1.18.0", "1.17.1")
        nk_update.program_has_module = lambda n: n not in {"nk_part_a"}
        rep = m.check({}, data=data)
        self.assertEqual(rep["merge"], ["app/nk_part_a.py"])
        res = m.apply({}, rep["token"])
        self.assertTrue(res["restart_required"])
        self.assertTrue((self.ud / "updates" / "current" / "app" / "nk_part_a.py").is_file(), "kept from the update before")
        self.assertTrue((self.ud / "updates" / "current" / "app" / "dashboard.py").is_file())
        self.assertEqual(nk_update._read_state(self.ud)["current"]["merged_from"], "1.17.1")
        self.assertEqual(m.status()["running_version"], "1.17.1")

    def test_shipped_version_alone_is_still_refused_when_too_old(self):
        m = self.mgr("1.17.0", "1.17.0")
        data = make_pkg({"app/nk_part_b.py": b"X = 2\n"}, "1.18.0", "1.17.1")
        with self.assertRaises(nk_update.UpdateError) as cm:
            m.check({}, data=data)
        self.assertIn("needs Swarm Hub 1.17.1", str(cm.exception))

    def test_package_needing_missing_program_parts_is_refused(self):
        m = self.mgr("1.18.0", "1.18.0")
        data = make_pkg({"app/dashboard.py": b"import nk_not_in_program\n"})
        nk_update.program_has_module = lambda n: n != "nk_not_in_program"
        with self.assertRaises(nk_update.UpdateError) as cm:
            m.check({}, data=data)
        self.assertIn("nk_not_in_program", str(cm.exception))
        self.assertIn("portable zip", str(cm.exception))

    def test_package_for_the_installed_program_replaces_the_old_update(self):
        m = self.mgr("1.18.0", "1.18.0")
        old = self.ud / "updates" / "current" / "app"
        old.mkdir(parents=True)
        (old / "nk_part_c.py").write_text("X = 3\n")
        data = make_pkg({"app/nk_part_d.py": b"X = 4\n"})
        rep = m.check({}, data=data)
        self.assertEqual(rep["merge"], [])
        m.apply({}, rep["token"])
        self.assertFalse((self.ud / "updates" / "current" / "app" / "nk_part_c.py").exists())

    def test_builder_checks_the_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            base, tree, pkg = Path(td) / "base", Path(td) / "tree", Path(td) / "pkg"
            for d in (base, tree, pkg / "app"):
                d.mkdir(parents=True)
            (base / "autotune.py").write_text("V = 1\n")
            (base / "dashboard.py").write_text("import autotune\n")
            (tree / "autotune.py").write_text("V = 2\n")
            (tree / "dashboard.py").write_text("import autotune\nimport nk_new_ui\n")
            (tree / "nk_new_ui.py").write_text("X = 1\n")
            self.assertEqual(sorted(make_update.changed_since(base, tree)), ["app/autotune.py", "app/dashboard.py", "app/nk_new_ui.py"])
            (pkg / "app" / "dashboard.py").write_bytes((tree / "dashboard.py").read_bytes())
            probs = make_update.check_against_baseline(pkg, base, tree)
            self.assertTrue(any("app/autotune.py changed" in p for p in probs))
            self.assertTrue(any("imports nk_new_ui" in p for p in probs))
            for n in ("autotune.py", "nk_new_ui.py"):
                (pkg / "app" / n).write_bytes((tree / n).read_bytes())
            self.assertEqual(make_update.check_against_baseline(pkg, base, tree), [])

    def test_v1181_package_builder(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1190_update as b  # v1.19.0 repo cleanup: the older per-release builders were removed
        self.assertEqual((b.VERSION, b.MIN_APP), ("1.19.0", "1.18.0"))
        for f in ("autotune.py", "miner_hearth.py", "dashboard.py"):
            self.assertIn(f, b.APP_FILES)
        for f in ("nk_update.py", "miner_dashboard.py"):
            self.assertNotIn(f, b.APP_FILES)

    def test_startup_crash_is_written_to_the_log(self):
        try:
            raise ModuleNotFoundError("No module named 'nk_synthetic_missing'")
        except ModuleNotFoundError as exc:
            miner_dashboard._log_startup_crash(self.ud, exc)
        text = (self.ud / "logs" / "autotune.log").read_text(encoding="utf-8")
        self.assertIn("Swarm Hub could not start", text)
        self.assertIn("nk_synthetic_missing", text)
        self.assertIn("Traceback", text)


class PackagingTests(unittest.TestCase):
    def test_version_and_notes(self):
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")
        self.assertIn("## v1.18.1", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        self.assertIn('"test_v1181"', spec)


if __name__ == "__main__":
    unittest.main()
