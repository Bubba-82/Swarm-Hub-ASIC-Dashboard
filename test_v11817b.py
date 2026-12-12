"""v1.18.1.7 tests, part 2: fleet health & extras (node disks / solo-pool work, early warnings, TOU prices, solo odds,
coin suggestions, internet check, repair log, weekly summary, scheduled backups, Braiins Pool token, eCash Avalanche
note, UI map). Synthetic names, addresses and numbers only."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import dashboard
import nk_ai
import nk_extras
import nk_ops as O
import nk_poolstats
import nk_uimap
import nk_userstats as U

T0 = 1_900_000_000.0  # a fixed moment for every test


def ops(**patch):
    s = O.default_settings()
    for k, v in patch.items():
        if isinstance(v, dict):
            s[k].update(v)
        else:
            s[k] = v
    return O.normalize_settings(s)


class SettingsTests(unittest.TestCase):
    def test_defaults_send_and_fetch_nothing(self):
        s = O.default_settings()
        self.assertFalse(s["disk"]["enabled"])
        self.assertFalse(s["early"]["notify"])
        self.assertTrue(s["early"]["enabled"])  # read-only, shown on the card only
        self.assertFalse(s["tou_power"]["enabled"])
        self.assertIsNone(s["tou_power"]["peak_rate"])
        self.assertIsNone(s["tou_power"]["offpeak_rate"])
        self.assertFalse(s["helios"]["netdiff"])
        self.assertFalse(s["helios"]["suggest_coins"])
        self.assertFalse(s["wan"]["enabled"])
        self.assertFalse(s["weekly"]["notify"])
        self.assertFalse(s["weekly"]["ai_line"])
        self.assertFalse(s["backup"]["auto"])

    def test_normalize_clamps_and_cleans(self):
        s = O.normalize_settings({"disk": {"warn_pct": 500, "paths": "D:\\Node\n\nD:\\Node\nE:\\Other"}, "wan": {"hosts": "bad_host!, 192.0.2.1:53", "interval_sec": 1},
                                  "tou_power": {"peak_rate": "-1", "offpeak_rate": "0.08"}, "weekly": {"time": "25:00", "day": 9}, "backup": {"keep": 0}})
        self.assertEqual(s["disk"]["warn_pct"], 50.0)
        self.assertEqual(s["disk"]["paths"], ["D:\\Node", "E:\\Other"])
        self.assertEqual(s["wan"]["hosts"], ["192.0.2.1:53"])
        self.assertEqual(s["wan"]["interval_sec"], 10)
        self.assertIsNone(s["tou_power"]["peak_rate"])
        self.assertEqual(s["tou_power"]["offpeak_rate"], 0.08)
        self.assertEqual(s["weekly"]["time"], "09:00")
        self.assertEqual(s["weekly"]["day"], 6)
        self.assertEqual(s["backup"]["keep"], 1)

    def test_app_settings_have_ops_section(self):
        import miner_hearth
        d = miner_hearth.default_app_settings()
        self.assertIn("ops", d)
        n = miner_hearth.normalize_app_settings({"ops": {"wan": {"enabled": True}}})
        self.assertTrue(n["ops"]["wan"]["enabled"])
        self.assertEqual(miner_hearth.merge_settings(d, {"ops": {"early": {"temp_rise_c": 6}}})["ops"]["early"]["temp_rise_c"], 6.0)

    def test_config_ships_without_devices(self):
        cfg = json.loads((Path(__file__).resolve().parent / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg.get("devices"), [])


class NodeHealthTests(unittest.TestCase):
    def test_disk_report_thresholds(self):
        fake = {"D:\\Node": {"free_gb": 15.0, "total_gb": 1000.0, "free_pct": 1.5}, "E:\\Ok": {"free_gb": 600.0, "total_gb": 1000.0, "free_pct": 60.0}}
        s = ops(disk={"enabled": True, "paths": ["D:\\Node", "E:\\Ok", "Z:\\Missing"], "system_drive": False, "warn_pct": 10, "warn_gb": 20})
        rep = O.disk_report(s, usage=lambda p: fake.get(p))
        by = {r["path"]: r for r in rep}
        self.assertTrue(by["D:\\Node"]["low"])
        self.assertFalse(by["E:\\Ok"]["low"])
        self.assertFalse(by["Z:\\Missing"]["ok"])
        # GB threshold alone
        s2 = ops(disk={"enabled": True, "paths": ["E:\\Ok"], "system_drive": False, "warn_pct": 5, "warn_gb": 700})
        self.assertTrue(O.disk_report(s2, usage=lambda p: fake.get(p))[0]["low"])
        self.assertEqual(O.disk_report(ops(), usage=lambda p: fake.get(p)), [])

    def test_system_drive_is_included(self):
        s = ops(disk={"enabled": True, "paths": [], "system_drive": True})
        rep = O.disk_report(s, usage=lambda p: {"free_gb": 100.0, "total_gb": 200.0, "free_pct": 50.0})
        self.assertEqual([r["label"] for r in rep], ["System drive"])

    def test_real_disk_usage(self):
        u = O.disk_usage(tempfile.gettempdir())
        self.assertIsNotNone(u)
        self.assertGreater(u["total_gb"], 0)

    def test_ckpool_log_marker(self):
        log = ("[2026-01-01 00:00:00.000] Block hash changed to 00000000000000000001aaaabbbbccccddddeeeeffff0000111122223333\n"
               "[2026-01-01 00:10:00.000] Block hash changed to 00000000000000000002aaaabbbbccccddddeeeeffff0000111122224444\n")
        b = nk_poolstats.parse_blocks(log)
        self.assertEqual(b["work_changes"], 2)
        self.assertTrue(b["work_marker"].endswith("4444"))
        self.assertEqual(b["blocks_found"], 0)
        self.assertNotIn("work_marker", nk_poolstats.parse_blocks("nothing here"))

    def test_stale_template(self):
        w = O.WorkWatch()
        self.assertEqual(w.observe("n1", 100, "aaa", 5, T0, 15)["state"], "ok")
        w.observe("n1", 101, "bbb", 5, T0 + 60, 15)          # node and pool both moved: fine
        r = w.observe("n1", 102, "bbb", 5, T0 + 600, 15)     # node moved, pool did not (yet)
        self.assertEqual(r["state"], "ok")
        r = w.observe("n1", 102, "bbb", 5, T0 + 600 + 16 * 60, 15)
        self.assertEqual(r["state"], "stale")
        self.assertIn("stale block template", r["message"])
        r = w.observe("n1", 102, "ccc", 5, T0 + 600 + 17 * 60, 15)  # pool switched: ok again
        self.assertEqual(r["state"], "ok")

    def test_status_file_not_updating_is_stale_and_unknown_without_marker(self):
        w = O.WorkWatch()
        self.assertEqual(w.observe("n2", 100, "aaa", 3600, T0, 15)["state"], "stale")
        self.assertEqual(O.WorkWatch().observe("n3", 100, None, 5, T0, 15)["state"], "unknown")


def hours(days_base=7, recent=24, base=None, rec=None, now=T0):
    """Synthetic hourly buckets: base values for the week before, rec values for the last 24 h."""
    base = dict({"asic": 60.0, "board": 55.0, "vr": 50.0, "fan": 4000.0, "freq": 500.0, "err": 0.3, "rej": 0.2, "amb": 22.0, "hr": 1000.0, "pw": 20.0, "ch": None}, **(base or {}))
    rec = dict(base, **(rec or {}))
    out = []
    for h in range(days_base * 24 + 30, 30, -1):
        out.append(dict(base, ts=now - h * 3600, n=60))
    for h in range(recent, 0, -1):
        out.append(dict(rec, ts=now - h * 3600 + 1800, n=60))
    return out


class EarlyWarningTests(unittest.TestCase):
    def kinds(self, hrs, is_axe=True, **s):
        return [w["kind"] for w in O.early_warnings(hrs, T0, ops(**s), is_axe)]

    def test_quiet_when_nothing_changes(self):
        self.assertEqual(self.kinds(hours()), [])

    def test_temperature_creep(self):
        ws = O.early_warnings(hours(rec={"asic": 66.0}), T0, ops(), True)
        self.assertEqual([w["kind"] for w in ws], ["temp_creep"])
        self.assertTrue(ws[0]["title"].startswith("Early warning:"))
        self.assertIn("same clock", ws[0]["message"])

    def test_room_temperature_is_allowed_for(self):
        self.assertEqual(self.kinds(hours(rec={"asic": 66.0, "board": 61.0, "vr": 56.0, "amb": 28.0})), [])

    def test_fan_creep_at_same_clock(self):
        self.assertIn("fan_creep", self.kinds(hours(rec={"fan": 4700.0})))

    def test_other_clock_is_not_compared(self):
        hrs = hours(rec={"asic": 70.0, "freq": 600.0})
        self.assertEqual(self.kinds(hrs), [])  # baseline at 500 MHz, recent at 600 MHz: nothing to compare

    def test_error_and_reject_rise(self):
        k = self.kinds(hours(rec={"err": 1.5, "rej": 2.0}))
        self.assertIn("error_rise", k)
        self.assertIn("reject_rise", k)

    def test_one_hashboard_dropping(self):
        k = self.kinds(hours(base={"ch": [100.0, 100.0, 100.0]}, rec={"ch": [100.0, 70.0, 99.0]}), is_axe=False)
        self.assertEqual(k, ["board_drop"])
        ws = O.early_warnings(hours(base={"ch": [100.0, 100.0, 100.0]}, rec={"ch": [100.0, 70.0, 99.0]}), T0, ops(), False)
        self.assertIn("hashboard 2", ws[0]["title"])

    def test_all_boards_down_is_not_one_board(self):
        self.assertEqual(self.kinds(hours(base={"ch": [100.0, 100.0]}, rec={"ch": [70.0, 70.0]}), is_axe=False), [])

    def test_vr_only_on_axes(self):
        self.assertIn("vr_creep", self.kinds(hours(rec={"vr": 57.0}), is_axe=True))
        self.assertNotIn("vr_creep", self.kinds(hours(rec={"vr": 57.0}), is_axe=False))

    def test_needs_enough_data_and_can_be_off(self):
        self.assertEqual(self.kinds(hours(days_base=0, rec={"asic": 70.0})), [])
        self.assertEqual(self.kinds(hours(recent=4, rec={"asic": 70.0})), [])
        self.assertEqual(self.kinds(hours(rec={"asic": 70.0}), early={"enabled": False}), [])

    def test_trend_store_roundtrip_and_sample(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "trends.json"
            t = O.TrendStore(p)
            r = SimpleNamespace(asic_temps=[61.0, 63.0], asic_temp=None, board_temps=[50.0, 52.0], vr_temp=48.0, fan_rpms=[4000, 4200],
                                actual_frequency=None, frequency=500.0, error_percentage=0.4, pool_rejected_pct=0.1, ambient_temp=21.0,
                                hashrate=1000.0, power=20.0, boards=[{"hashrate_15m_ghs": 10.0}, {"hashrate_15m_ghs": 12.0}])
            smp = O.sample_from_reading(r)
            self.assertEqual(smp["asic"], 63.0)
            self.assertEqual(smp["board"], 52.0)
            self.assertEqual(smp["fan"], 4100.0)
            self.assertEqual(smp["ch"], [10.0, 12.0])
            t.add("Test-Axe", smp, T0)
            t.add("Test-Axe", dict(smp, asic=65.0), T0 + 10)
            t.save(T0)
            h = O.TrendStore(p).hours("Test-Axe")
            self.assertEqual(len(h), 1)
            self.assertAlmostEqual(h[0]["asic"], 64.0)
            self.assertEqual(h[0]["n"], 2)
            t.add("Test-Axe", smp, T0 + 9 * 86400)  # old hours pruned
            self.assertEqual(len(t.hours("Test-Axe")), 1)


class PowerTests(unittest.TestCase):
    def test_peak_window_text(self):
        w = O.parse_peak_windows("Mon-Fri 16:00-21:00\nSat,Sun 17:00-20:00\n22:00-06:00\nnonsense")
        self.assertEqual(w[0]["days"], [0, 1, 2, 3, 4])
        self.assertEqual(w[1]["days"], [5, 6])
        self.assertEqual(w[2]["days"], list(range(7)))
        self.assertEqual(len(w), 3)
        self.assertEqual(O.parse_peak_windows("Fri-Mon 10:00-11:00")[0]["days"], [0, 4, 5, 6])

    def test_rates(self):
        mon17 = datetime(2026, 12, 7, 17, 0).timestamp()   # a Monday
        mon10 = datetime(2026, 12, 7, 10, 0).timestamp()
        r = O.Rates(ops(tou_power={"enabled": True, "peak_rate": 0.40, "offpeak_rate": 0.10, "peak_windows": "Mon-Fri 16:00-21:00"}), 0.15)
        self.assertEqual(r.at(mon17), 0.40)
        self.assertEqual(r.at(mon10), 0.10)
        flat = O.Rates(ops(), 0.15)
        self.assertFalse(flat.tou)
        self.assertEqual(flat.at(mon17), 0.15)
        # TOU on but no rates entered: flat rate
        self.assertFalse(O.Rates(ops(tou_power={"enabled": True}), 0.15).tou)
        # peak hours from the Time-of-Use Schedule
        sched = [{"enabled": True, "days": [0], "start": "16:00", "end": "21:00"}]
        r2 = O.Rates(ops(tou_power={"enabled": True, "peak_rate": 0.4, "offpeak_rate": 0.1}), 0.15, sched)
        self.assertEqual(r2.at(mon17), 0.4)

    def test_day_cost(self):
        now = datetime(2026, 12, 8, 0, 0).timestamp()  # midnight after a Monday
        rows = [[now - 86400 + i * 300, 1000.0, 60.0, 50.0, 1000.0] for i in range(288)]  # 1 kW for 24 h
        r = O.Rates(ops(tou_power={"enabled": True, "peak_rate": 0.40, "offpeak_rate": 0.10, "peak_windows": "Mon-Fri 16:00-21:00"}), 0.15)
        c = O.day_cost(rows, now, r, None)
        self.assertAlmostEqual(c["kwh_day"], 24.0, places=2)
        self.assertAlmostEqual(c["peak_kwh"], 5.0, places=2)
        self.assertAlmostEqual(c["cost_day"], 5 * 0.40 + 19 * 0.10, places=2)
        self.assertEqual(c["basis"], "measured")
        c2 = O.day_cost([], now, O.Rates(ops(), 0.15), 500.0)
        self.assertAlmostEqual(c2["cost_day"], 12 * 0.15, places=3)
        self.assertIsNone(O.day_cost([], now, O.Rates(ops(), 0.15), None))


POOL_STATUS = (b'{"runtime": 100, "lastupdate": 1900000000, "Users": 3, "Workers": 5}\n'
               b'{"hashrate1m": "10T", "hashrate5m": "10T"}\n'
               b'{"diff": 1.5, "netdiff": 7700000000.0, "accepted": 100, "rejected": 1}\n')


class OddsTests(unittest.TestCase):
    def test_netdiff_and_odds(self):
        self.assertEqual(O.parse_netdiff(POOL_STATUS), 7.7e9)
        self.assertIsNone(O.parse_netdiff(b"<html>"))
        o = O.solo_odds(1.2e12, 7.7e9)
        self.assertAlmostEqual(o["expected_sec"], 7.7e9 * 2 ** 32 / 1.2e12, delta=1)
        self.assertGreater(o["chance_day"], 0)
        self.assertLess(o["chance_day"], 1)
        self.assertIsNone(O.solo_odds(0, 7.7e9))

    def test_helios_uses_pool_wide_status_only(self):
        seen = []

        def get(url, timeout):
            seen.append(url)
            return POOL_STATUS
        h = O.HeliosNet(get=get, clock=lambda: T0)
        h.refresh(["xec", "zec", "btc"])
        self.assertEqual(sorted(h.values()), ["BTC", "XEC"])  # ZEC is not SHA-256
        self.assertTrue(all(u.endswith("/pool/pool.status") and "heliospool.com" in u for u in seen))
        self.assertFalse(any("/users/" in u or "/api/" in u for u in seen))
        n = len(seen)
        h.refresh(["xec"])  # cached
        self.assertEqual(len(seen), n)

    def test_coin_suggestions(self):
        nd = {"XEC": {"netdiff": 7.7e9}, "CHTA": {"netdiff": 6.2e6}, "BTC": {"netdiff": 1.4e14}}
        devs = [{"name": "Axe-1", "type": "bitaxe", "online": True, "hashrate_hs": 1.2e12},
                {"name": "Rig-A", "type": "antminer", "online": True, "hashrate_hs": 1e14},
                {"name": "Axe-2", "type": "bitaxe", "online": False, "hashrate_hs": 1.2e12}]
        sg = O.coin_suggestions(devs, nd, lambda n: "XEC")
        self.assertEqual([s["device"] for s in sg], ["Axe-1"])
        self.assertEqual(sg[0]["best"], "CHTA")
        self.assertIn("Nothing is switched", sg[0]["text"])
        self.assertEqual([t["coin"] for t in sg[0]["table"]], ["CHTA", "XEC", "BTC"])
        same = O.coin_suggestions(devs[:1], nd, lambda n: "CHTA")
        self.assertIn("already mines", same[0]["text"])


class WanTests(unittest.TestCase):
    def setUp(self):
        self.s = ops(wan={"enabled": True, "gateway": "192.0.2.1", "fails": 2, "interval_sec": 10})
        self.alive = {"gw": True, "pub": True}
        self.events = []
        self.now = [T0]

        def probe(hp, timeout):
            return self.alive["gw"] if hp.startswith("192.0.2.1") else self.alive["pub"]
        self.w = O.WanMonitor(lambda: self.s, lambda *a: self.events.append(a), probe=probe, gateway=lambda: "", clock=lambda: self.now[0])

    def step(self, n=1):
        for _ in range(n):
            self.now[0] += 11
            self.w.tick()

    def test_one_event_for_an_outage_and_alerts_held(self):
        self.step()
        self.assertEqual(self.w.state, "up")
        self.alive["pub"] = False
        self.step(5)
        self.assertEqual(self.w.state, "wan_down")
        self.assertEqual([e[0] for e in self.events], ["internet_down"])
        self.assertTrue(self.w.hold({"kind": "no_shares", "level": "problem", "title": "No shares: Axe-1", "device": "Axe-1"}))
        self.assertTrue(self.w.hold({"kind": "fallback_pool", "level": "warn", "title": "Fallback pool: Axe-2", "device": "Axe-2"}))
        self.assertFalse(self.w.hold({"kind": "offline", "level": "problem", "title": "Axe-1 is offline"}))  # LAN still fine
        self.assertFalse(self.w.hold({"kind": "block_possible", "level": "info", "title": "Block Found"}))
        self.alive["pub"] = True
        self.step()
        self.assertEqual(self.w.state, "up")
        back = self.events[-1]
        self.assertEqual(back[0], "internet_back")
        self.assertIn("Held back 2 alert(s)", back[3])

    def test_router_down_is_a_local_network_outage(self):
        self.step()
        self.alive.update(gw=False, pub=False)
        self.step(3)
        self.assertEqual(self.w.state, "lan_down")
        self.assertEqual(self.events[0][2], "Local network down")
        self.assertTrue(self.w.hold({"kind": "offline", "level": "problem", "title": "Axe-1 is offline"}))

    def test_short_blip_and_off(self):
        self.step()
        self.alive["pub"] = False
        self.step(1)
        self.alive["pub"] = True
        self.step(1)
        self.assertEqual(self.events, [])
        self.s = ops()
        self.w.settings = lambda: self.s
        self.alive["pub"] = False
        self.step(5)
        self.assertEqual(self.events, [])
        self.assertFalse(self.w.hold({"kind": "no_shares", "level": "problem"}))

    def test_tcp_alive_refused_counts_as_alive(self):
        import socket
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        srv.close()  # nothing listens: refused = the host answered
        self.assertTrue(O.tcp_alive(f"127.0.0.1:{port}", 2.0))

    def test_gateway_from_route_table(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "route"
            p.write_text("Iface\tDestination\tGateway\tFlags\neth0\t00000000\t0102000A\t0003\n")
            self.assertEqual(O.default_gateway(route_file=str(p)), "10.0.2.1")
        win = "IPv4 Route Table\n  0.0.0.0          0.0.0.0      192.0.2.1    192.0.2.50     25\n"
        self.assertEqual(O.default_gateway(run=lambda cmd: win, route_file="/nonexistent"), "192.0.2.1")


class RepairLogTests(unittest.TestCase):
    def test_add_list_delete_and_ai_lines(self):
        with tempfile.TemporaryDirectory() as d:
            r = O.RepairLog(Path(d) / "repair_log.json")
            self.assertEqual(r.list(), [])
            e = r.add({"device": "Axe-1", "date": "2026-11-02", "kind": "part", "text": "replaced fan 2"})
            r.add({"device": "Axe-1", "date": "2026-11-20", "kind": "firmware", "text": "updated to 2.5.0"})
            r.add({"device": "Rig-A", "date": "2026-10-01", "kind": "repair", "text": "reflowed board 1"})
            self.assertEqual([x["date"] for x in r.list("Axe-1")], ["2026-11-20", "2026-11-02"])
            with self.assertRaises(ValueError):
                r.add({"device": "Axe-1", "kind": "teleport", "text": "x"})
            with self.assertRaises(ValueError):
                r.add({"device": "", "kind": "note", "text": "x"})
            self.assertEqual(len(O.RepairLog(Path(d) / "repair_log.json").list()), 3)
            lines = r.ai_lines(lambda t: t)
            self.assertIn("NOT the current state", lines[0])
            self.assertTrue(any("replaced fan 2" in ln for ln in lines))
            self.assertTrue(r.delete(e["id"]))
            self.assertEqual(len(r.list("Axe-1")), 1)
            r.rename("Axe-1", "Axe-9")
            self.assertEqual(len(r.list("Axe-9")), 1)

    def test_ships_empty(self):
        self.assertFalse((Path(__file__).resolve().parent / "userdata" / "repair_log.json").exists())


class WeeklyTests(unittest.TestCase):
    def test_numbers_are_computed(self):
        now = T0
        rows = [[now - 7 * 86400 + i * 300, 1000.0 if i % 10 else 0.0, 60.0, 50.0, 20.0] for i in range(7 * 288)]
        w = O.weekly_summary({"Axe-1": rows}, [{"ts": now - 3600, "announced": True, "status": "confirmed"},
                                              {"ts": now - 7200, "announced": True, "status": "rejected", "orphaned": True},
                                              {"ts": now - 30 * 86400, "announced": True, "status": "confirmed"}],
                             {"offline": 2, "no_shares": 1}, O.Rates(ops(), 0.10), now, "USD")
        m = w["machines"][0]
        self.assertAlmostEqual(m["uptime_pct"], 90.0, delta=0.2)
        self.assertAlmostEqual(m["kwh"], 20 * 24 * 7 / 1000, places=2)
        self.assertAlmostEqual(w["cost"], round(20 * 24 * 7 / 1000 * 0.10, 2), places=2)
        self.assertEqual(w["blocks_found"], 1)
        self.assertEqual(w["orphaned"], 1)
        self.assertEqual(w["alerts"], 3)
        self.assertIn("Axe-1: up 90 %", w["text"])

    def test_ai_line_cannot_add_numbers(self):
        text = "Total: 3.4 kWh, 0.34 USD. Blocks found: 0. Alerts: 3."
        self.assertTrue(O.ai_line_ok("A calm week with 3 alerts and steady hashing.", text))
        self.assertFalse(O.ai_line_ok("You earned 12 dollars this week.", text))
        self.assertFalse(O.ai_line_ok("", text))

    def test_weekly_due(self):
        s = ops(weekly={"notify": True, "day": 0, "time": "09:00"})
        mon = datetime(2026, 12, 7, 9, 0, 30).timestamp()
        self.assertTrue(O.weekly_due(s, mon, 0))
        self.assertFalse(O.weekly_due(s, mon, mon - 10))
        self.assertFalse(O.weekly_due(s, mon + 3600, mon + 60))
        self.assertTrue(O.weekly_due(s, mon + 7 * 86400, mon + 60))


class BackupTests(unittest.TestCase):
    def test_write_prune_and_read(self):
        with tempfile.TemporaryDirectory() as d:
            b = O.AutoBackup(Path(d) / "backups")
            s = ops(backup={"auto": True, "every_days": 7, "keep": 2})
            self.assertTrue(b.due(s, T0))
            names = [b.write({"n": i}, 2, T0 + i) for i in range(4)]
            self.assertEqual([x["name"] for x in b.list()], sorted(names, reverse=True)[:2])
            self.assertFalse(b.due(s, T0 + 10))
            self.assertIsNone(b.read("../secret.json"))
            self.assertEqual(json.loads(b.read(names[-1]))["n"], 3)
            self.assertFalse(b.due(ops(), T0 + 30 * 86400))


class BraiinsTests(unittest.TestCase):
    PROFILE = {"username": "synthetic_user", "btc": {"hash_rate_unit": "Gh/s", "hash_rate_5m": 1200.0, "hash_rate_60m": 1150.0, "hash_rate_24h": 1100.0,
                                                     "ok_workers": 2, "low_workers": 0, "off_workers": 1, "current_balance": 0.00012,
                                                     "today_reward": 0.00001, "estimated_reward": 0.00002, "all_time_reward": 0.003, "shares_5m": 900}}
    WORKERS = {"btc": {"workers": {"synthetic_user.rig1": {"state": "ok", "last_share": 1899999990, "hash_rate_unit": "Gh/s", "hash_rate_5m": 600.0, "hash_rate_60m": 590.0},
                                   "synthetic_user.rig2": {"state": "off", "last_share": 1899000000, "hash_rate_unit": "Gh/s", "hash_rate_5m": 0.0, "hash_rate_60m": 0.0}}}}

    def test_parse(self):
        st = U.parse_braiins(self.PROFILE, self.WORKERS, T0)
        self.assertEqual(st["hashrates"][0], ["5 min", 1.2e12])
        self.assertEqual(st["workers_online"], 2)
        self.assertEqual(st["workers_total"], 3)
        self.assertEqual(st["unpaid"], 0.00012)
        self.assertEqual([w["name"] for w in st["workers"]], ["rig1", "rig2"])
        self.assertEqual([w["online"] for w in st["workers"]], [True, False])

    def test_token_stays_local_and_is_sent_only_to_braiins(self):
        tok = "SyntheticToken1234567890"
        with tempfile.TemporaryDirectory() as d:
            acc = U.PoolAccounts(Path(d))
            a = U.BraiinsAdapter(acc)
            self.assertIsNotNone(a.match("stratum.braiins.com", 3333, "synthetic_user"))
            self.assertIsNotNone(a.match("eu.stratum.braiins.com", 3333, "synthetic_user"))
            self.assertIsNone(a.match("pool.example.org", 3333, "synthetic_user"))
            with self.assertRaises(U.StatsError) as cm:
                a.fetch({}, "synthetic_user", lambda u, h, t: (200, b"{}"), T0)
            self.assertEqual(cm.exception.kind, "no_token")
            acc.set_token("braiins", tok)
            if os.name != "nt":
                self.assertEqual(os.stat(Path(d) / U.ACCOUNTS_FILE).st_mode & 0o777, 0o600)
            calls = []

            def http(url, headers, timeout):
                calls.append((url, dict(headers)))
                return 200, json.dumps(self.PROFILE if "/profile/" in url else self.WORKERS).encode()
            st = a.fetch({}, "synthetic_user", http, T0)
            self.assertEqual(st["workers_total"], 3)
            self.assertTrue(all(u.startswith("https://pool.braiins.com/") for u, _h in calls))
            self.assertTrue(all(h.get("Pool-Auth-Token") == tok for _u, h in calls))
            with self.assertRaises(U.StatsError) as cm:
                a.fetch({}, "synthetic_user", lambda u, h, t: (403, b"forbidden " + tok.encode()), T0)
            self.assertNotIn(tok, str(cm.exception))
            with self.assertRaises(U.StatsError):
                acc.set_token("braiins", "has spaces in it")
            self.assertTrue(acc.has("braiins"))
            acc.set_token("braiins", "")
            self.assertFalse(acc.has("braiins"))


class AvalancheTests(unittest.TestCase):
    def test_note_only_for_ecash(self):
        self.assertIn("Avalanche", O.avalanche_note("XEC", "possible"))
        self.assertIn("orphaned", O.avalanche_note("XEC", "orphaned"))
        self.assertIn("Avalanche", O.avalanche_note("XEC", "unconfirmed"))
        self.assertEqual(O.avalanche_note("BTC", "possible"), "")


class HubTests(unittest.TestCase):
    def setUp(self):
        import autotune
        import miner_hearth
        from dashboard import SharedState
        self.mh = miner_hearth
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ud = d / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True)
        ud.write_text(json.dumps({"schema": 3, "devices": [{"name": "Axe-1", "ip": "192.0.2.21", "type": "axeos-generic"}]}))
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(d / "run"), "state_file": str(d / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        g = autotune.parse_config(autotune.load_raw_config(cfg), d, config_path=cfg, use_userdata=True)
        self.shared = SharedState([x.name for x in g.devices], g.state_file)
        self.tuner = autotune.Tuner(g, shared=self.shared, clock=lambda: T0, sleeper=lambda _s: None)
        self.shared.attach_tuner(self.tuner)
        self.hub = miner_hearth.attach_feature_hub(self.tuner, self.shared, start=False)
        self.hub.clock = lambda: T0
        self.hub.webhooks.send = lambda *a, **k: None
        self.hub.notifier.toast = lambda *a, **k: None
        self.hub.notifier.play_local = lambda *a, **k: None

    def tearDown(self):
        self.tmp.cleanup()

    def call(self, method, route, body=None, remote=False, query=""):
        code, raw, _ = self.hub.handle(method, route, query, json.dumps(body or {}).encode(), remote)
        return code, json.loads(raw) if raw[:1] in (b"{", b"[") else raw

    def test_repair_routes_backup_and_restore(self):
        code, r = self.call("POST", "/api/nk/repairs/add", {"device": "Axe-1", "date": "2026-11-02", "kind": "repair", "text": "new heatsink"}, remote=True)
        self.assertEqual(code, 403)
        code, r = self.call("POST", "/api/nk/repairs/add", {"device": "Axe-1", "date": "2026-11-02", "kind": "repair", "text": "new heatsink"})
        self.assertEqual(code, 200)
        code, r = self.call("GET", "/api/nk/repairs", query="device=Axe-1", remote=True)
        self.assertEqual(len(r["entries"]), 1)
        data = self.hub.make_backup()
        self.assertEqual(data["userdata"]["repair_log"][0]["text"], "new heatsink")
        self.hub.repairs.replace_all([])
        ok, _err, summary = self.hub.restore_backup(data)
        self.assertTrue(ok)
        self.assertEqual(summary.get("repair_log"), 1)
        snap = self.hub.ai_snapshot()
        ctx = nk_ai.build_context(snap, True, T0, question="what was repaired", compact=False)
        self.assertIn("new heatsink", ctx)
        self.assertIn("NOT the current state", ctx)

    def test_scheduled_backup_has_no_secrets(self):
        self.hub.settings.update({"lan": {"pin": "123456"}, "webhooks": {"telegram_token": "123:SyntheticTelegramToken"},
                                  "ops": {"backup": {"auto": True, "keep": 3}}})
        self.hub._ops_tick(self.hub.settings.get(), T0, force=True)
        items = self.hub.autobackup.list()
        self.assertEqual(len(items), 1)
        raw = self.hub.autobackup.read(items[0]["name"]).decode()
        self.assertNotIn("123456", raw)
        self.assertNotIn("SyntheticTelegramToken", raw)
        code, r = self.call("GET", "/api/nk/ops/backup_file", query="name=" + items[0]["name"], remote=True)
        self.assertEqual(code, 403)

    def test_internet_outage_holds_pool_alerts(self):
        self.hub.settings.update({"ops": {"wan": {"enabled": True}}})
        self.hub.wan.state = "wan_down"
        ev = self.mh._event("no_shares", "problem", "Axe-1", "No shares: Axe-1", "test")
        out = self.hub.emit(ev)
        self.assertEqual(out.get("suppressed"), "internet_down")
        self.assertFalse(any(e.get("title") == "No shares: Axe-1" for e in self.hub.events))
        self.hub.wan.state = "up"
        self.hub.emit(self.mh._event("no_shares", "problem", "Axe-1", "No shares again: Axe-1", "test"))
        self.assertTrue(any(e.get("title") == "No shares again: Axe-1" for e in self.hub.events))

    def test_trend_samples_skip_tou_capped_readings(self):
        cfg = SimpleNamespace(name="Axe-1", type="axeos-generic", ip="192.0.2.21")
        r = SimpleNamespace(ok=True, hashrate=1000.0, uptime_sec=7200, asic_temps=[60.0], asic_temp=60.0, board_temps=[], vr_temp=50.0, fan_rpms=[4000],
                            actual_frequency=None, frequency=500.0, error_percentage=0.2, pool_rejected_pct=0.1, ambient_temp=None, power=18.0, boards=[],
                            hostname="")
        s = self.hub.settings.get()
        self.hub._trend_sample(cfg, r, s, T0, {"limited": True})
        self.assertEqual(self.hub.trends.hours("Axe-1"), [])
        self.hub._trend_sample(cfg, SimpleNamespace(**dict(vars(r), uptime_sec=60)), s, T0, {"limited": False})
        self.assertEqual(self.hub.trends.hours("Axe-1"), [])
        self.hub._trend_sample(cfg, r, s, T0, {"limited": False})
        self.assertEqual(len(self.hub.trends.hours("Axe-1")), 1)

    def test_early_warning_notify_once(self):
        for h in hours(rec={"asic": 67.0}):
            self.hub.trends.data.setdefault("Axe-1", {})[str(int(h["ts"] // 3600) * 3600)] = {
                "n": 60, **{f: h[f] * 60 for f in O.TREND_FIELDS if h.get(f) is not None}, **{f + "#": 60 for f in O.TREND_FIELDS if h.get(f) is not None}}
        self.hub.settings.update({"ops": {"early": {"notify": True}}})
        self.hub._ops_tick(self.hub.settings.get(), T0, force=True)
        self.hub._ops_tick(self.hub.settings.get(), T0 + 60, force=True)
        ews = [e for e in self.hub.events if e.get("kind") == "early_warning"]
        self.assertEqual(len(ews), 1)
        self.assertTrue(ews[0]["title"].startswith("Early warning:"))
        self.assertEqual([w["kind"] for w in self.hub.ops_early["Axe-1"]], ["temp_creep"])

    def test_status_payload_has_ops_and_no_token(self):
        tok = "SyntheticToken0987654321"
        code, r = self.call("POST", "/api/nk/userstats/braiins_token", {"token": tok}, remote=True)
        self.assertEqual(code, 403)
        code, r = self.call("POST", "/api/nk/userstats/braiins_token", {"token": tok})
        self.assertTrue(r["braiins_token"])
        devs = [{"name": "Axe-1", "type": "axeos-generic", "online": True, "hashrate_ghs": 1200.0, "hashrate_hs": 1.2e12, "power_w": 18.0, "version": "v2.5.0"}]
        p = self.hub.status_payload(devs)
        self.assertNotIn("error", p["ops"])
        self.assertTrue(p["ops"]["braiins_token"])
        self.assertEqual(p["ops"]["machines"][0]["version"], "v2.5.0")
        blob = json.dumps(p, default=str)
        self.assertNotIn(tok, blob)
        code, r = self.call("GET", "/api/nk/userstats")
        self.assertNotIn(tok, json.dumps(r))
        self.assertTrue(r["braiins_token"])
        self.assertNotIn(tok, json.dumps(self.hub.diagnostics(""), default=str))

    def test_avalanche_note_on_ecash_block_found(self):
        c = {"id": "cand-x1", "device": "Axe-1", "coin": "XEC", "status": "pending", "notified": [], "trigger": "share", "share_diff": 1e10,
             "network_difficulty": 7.7e9, "trigger_ts": T0, "since_ts": T0}
        self.hub.blocks.candidates.append(c)
        ev = self.hub._notify_block(c, "possible")
        self.assertIn("Avalanche", ev.get("message", ""))

    def test_weekly_route(self):
        code, r = self.call("GET", "/api/nk/ops/weekly")
        self.assertEqual(code, 200)
        self.assertIn("text", r["weekly"])


class UiTests(unittest.TestCase):
    def test_dashboard_has_the_new_parts(self):
        h = dashboard.DASHBOARD_HTML
        for needle in ('id="mhFleetHealth"', 'id="nkSetOps"', 'id="mh_braiins_token"', '["repairs", "Repair log"]', "nk11817Render(data)",
                       'internet_down: "Internet down"', "nk11817EarlyBadge"):
            self.assertIn(needle, h)

    def test_ui_map_knows_the_new_places(self):
        for eid in ("panel.fleethealth", "set.ops", "card.repairs", "card.early", "opt.braiins_token"):
            self.assertIn(eid, nk_uimap.BY_ID)
        self.assertEqual(nk_uimap.doc_for("ops.wan.enabled")[0], "set.ops")
        import miner_hearth
        self.assertEqual([p for p in nk_uimap.missing_docs(miner_hearth.default_app_settings()) if p.startswith("ops")], [])
        self.assertEqual(nk_uimap.nearest("Repair History")["id"], "card.repairs")

    def test_webhook_types(self):
        for k in ("internet_down", "internet_back", "early_warning", "weekly_summary"):
            self.assertIn(k, nk_extras.WEBHOOK_TYPES)


if __name__ == "__main__":
    unittest.main()
