"""v1.18.0 tests: the mining pool (ckpool) on each node: found through Docker (mocked), common folders or a folder
set by hand; pool.status / users / ckpool.conf parsing; port matching; no Docker; secrets never reach the browser.
All values are synthetic."""

from __future__ import annotations

import io
import json
import os
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

import dashboard
import miner_hearth
import nk_nodes
import nk_poolstats as ps

ROOT = Path(__file__).resolve().parent
NOW = 1_800_000_000.0
RPC_PASS = "synthetic-ckpool-rpc-pass-93"
SIG = "/synthetic-sig/"
ADDR = "ecash:qsynthetic0000000000000000000000000000000abcd"

POOL_STATUS = (
    json.dumps({"runtime": 86400, "lastupdate": int(NOW) - 30, "Users": 2, "Workers": 3, "Idle": 1, "Disconnected": 0}) + "\n"
    + json.dumps({"hashrate1m": "1.52T", "hashrate5m": "1.50T", "hashrate15m": "1.49T", "hashrate1hr": "1.47T",
                  "hashrate6hr": "1.4T", "hashrate1d": "1.38T", "hashrate7d": "980G"}) + "\n"
    + json.dumps({"diff": 0.42, "accepted": 123456789, "rejected": 4321, "bestshare": 98765432, "SPS1m": 0.31, "SPS5m": 0.3,
                  "SPS15m": 0.29, "SPS1h": 0.28}) + "\n")


def user_file(name, workers):
    return json.dumps({"hashrate1m": "1.0T", "hashrate5m": "1.0T", "hashrate1hr": "990G", "hashrate1d": "950G", "hashrate7d": "900G",
                       "lastshare": int(NOW) - 5, "workers": len(workers), "shares": 1000, "bestshare": 5e6, "bestever": 9e6,
                       "authorised": int(NOW) - 9000,
                       "worker": [{"workername": f"{name}.{w}", "hashrate1m": hr, "hashrate5m": hr, "hashrate1hr": hr, "hashrate1d": hr,
                                   "hashrate7d": hr, "lastshare": int(NOW) - age, "shares": 10, "bestshare": 1e5, "bestever": 2e5}
                                  for w, hr, age in workers]}, indent=1)


CONF = """{
 "btcd" : [ { "url" : "127.0.0.1:8332", "auth" : "synthuser", "pass" : "%s", "notify" : true } ],
 "btcaddress" : "%s",
 "btcsig" : "%s",
 "serverurl" : [ "0.0.0.0:3333" ],
 "mindiff" : 1000, "startdiff" : 10000,
 "logdir" : "/ckpool/logs"
}""" % (RPC_PASS, ADDR, SIG)


def make_logdir(base: Path) -> Path:
    logs = base / "logs"
    (logs / "pool").mkdir(parents=True)
    (logs / "users").mkdir()
    (logs / "pool" / "pool.status").write_text(POOL_STATUS)
    (logs / "users" / ADDR).write_text(user_file(ADDR, [("rig-a", "800G", 5), ("rig-b", "700G", 2000)]))
    (logs / "users" / "synthuser2").write_text(user_file("synthuser2", [("bitaxe-1", "1.2T", 10)]))
    (logs / "ckpool.log").write_text("[2026-11-01 10:00:00.123] Pool:{...}\n[2026-11-02 11:22:33.456] Solved and confirmed block 900001 by synth.rig-a\n")
    return logs


def tar_of(files: dict[str, bytes]) -> bytes:
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w") as tf:
        for name, data in files.items():
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
    return bio.getvalue()


class FakeDocker:
    """Mocks the docker command line (ps / inspect / cp)."""

    def __init__(self, containers, inspect, files=None, rc=0):
        self.containers, self.inspect_map, self.files, self.rc = containers, inspect, files or {}, rc
        self.calls = []

    def __call__(self, cmd, timeout):
        self.calls.append(cmd[1:])
        if self.rc:
            return self.rc, b""
        if cmd[1] == "ps":
            return 0, "\n".join(json.dumps(c) for c in self.containers).encode()
        if cmd[1] == "inspect":
            return 0, json.dumps([self.inspect_map[cmd[-1]]]).encode()
        if cmd[1] == "cp":
            cid, path = cmd[2].split(":", 1)
            hit = {k: v for k, v in self.files.get(cid, {}).items() if k == path or k.startswith(path.rstrip("/") + "/")}
            if not hit:
                return 1, b""
            base = os.path.dirname(path.rstrip("/"))
            return 0, tar_of({os.path.relpath(k, base): v for k, v in hit.items()})
        return 1, b""


def inspect_doc(cid, name, mounts, cmd=("ckpool", "-B", "-c", "/ckpool/ckpool.conf")):
    return {"Id": cid, "Name": "/" + name, "Path": cmd[0], "Args": list(cmd[1:]),
            "Config": {"Image": "synthetic/ckpool:latest", "Cmd": list(cmd), "WorkingDir": "/ckpool",
                       "Env": ["RPC_PASSWORD=" + RPC_PASS]},
            "Mounts": [{"Type": "bind", "Source": s, "Destination": d} for s, d in mounts]}


def node(**kw):
    return dict({"id": "n1", "kind": "bitcoind", "name": "Test node", "coin": "BTC", "host": "127.0.0.1", "port": 8332,
                 "pool_auto": True, "pool_dir": ""}, **kw)


class FormatTests(unittest.TestCase):
    def test_hashrate_suffixes(self):
        self.assertEqual(ps.parse_hashrate("1.5T"), 1.5e12)
        self.assertEqual(ps.parse_hashrate("980G"), 980e9)
        self.assertEqual(ps.parse_hashrate("12.3K"), 12300.0)
        self.assertEqual(ps.parse_hashrate("2P"), 2e15)
        self.assertEqual(ps.parse_hashrate("0"), 0.0)
        self.assertIsNone(ps.parse_hashrate("fast"))
        self.assertEqual(ps.fmt_hashrate(1.5e12), "1.50 TH/s")

    def test_pool_status(self):
        st = ps.parse_pool_status(POOL_STATUS)
        self.assertEqual((st["users"], st["workers"], st["idle"], st["disconnected"]), (2, 3, 1, 0))
        self.assertEqual(st["hashrate"]["5m"], 1.5e12)
        self.assertEqual(st["hashrate"]["7d"], 980e9)
        self.assertEqual((st["round_pct"], st["accepted"], st["rejected"], st["bestshare"], st["sps1m"]), (0.42, 123456789, 4321, 98765432, 0.31))
        with self.assertRaises(ValueError):
            ps.parse_pool_status("not json\n")

    def test_user_file_and_short_names(self):
        u = ps.parse_user_file(user_file(ADDR, [("rig-a", "800G", 5), ("rig-b", "700G", 2000)]), NOW)
        self.assertEqual([w["name"] for w in u["worker_list"]], ["rig-a", "rig-b"])
        self.assertEqual([w["active"] for w in u["worker_list"]], [True, False])
        self.assertEqual(u["worker_list"][0]["hashrate_5m"], 800e9)
        self.assertEqual(ps.short_user(ADDR), "ecash:qsyn…abcd")
        self.assertEqual(ps.short_user("synthuser2"), "synthuser2")

    def test_conf_keeps_no_secrets(self):
        c = ps.parse_ckpool_conf(CONF)
        self.assertEqual(c["btcd"], [{"host": "127.0.0.1", "port": 8332}])
        self.assertEqual((c["logdir"], c["mindiff"], c["serverurl"]), ("/ckpool/logs", 1000.0, ["0.0.0.0:3333"]))
        blob = json.dumps(c)
        for secret in (RPC_PASS, "synthuser", SIG, ADDR):
            self.assertNotIn(secret, blob)
        # comments and trailing commas (hand-edited configs)
        c2 = ps.parse_ckpool_conf('{ // my pool\n "btcd": [{"url": "http://node.lan:18332",}], "logdir": "l", }')
        self.assertEqual(c2["btcd"], [{"host": "node.lan", "port": 18332}])

    def test_blocks_from_log(self):
        b = ps.parse_blocks("[2026-11-02 11:22:33.456] Solved and confirmed block 900001 by x.y\n[2026-11-03 01:02:03.000] Solved and confirmed block!\n")
        self.assertEqual(b["blocks_found"], 2)
        self.assertIsNone(b["last_block_height"])
        self.assertEqual(ps.parse_blocks("")["blocks_found"], 0)

    def test_debug_log(self):
        tail = ("2026-11-02T10:00:00Z UpdateTip: new best=00ab height=900000 version=0x20000000 log2_work=95.1 tx=1 "
                "date='2026-11-02T09:59:00Z' progress=1.000000 cache=12.5MiB(90000txo)\n2026-11-02T10:00:01Z Warning: synthetic\n")
        d = ps.parse_debug_log(tail)
        self.assertEqual((d["last_tip_log"], d["cache_mib"], d["log_warnings"]), ("2026-11-02T10:00:00Z", 12.5, 1))


class MatchTests(unittest.TestCase):
    LOCAL = {"127.0.0.1", "localhost", "host.docker.internal", "192.0.2.10"}

    def test_scores(self):
        m = ps.match_score
        self.assertEqual(m("127.0.0.1", 8332, [{"host": "127.0.0.1", "port": 8332}], self.LOCAL), 3)
        self.assertEqual(m("192.0.2.10", 8332, [{"host": "host.docker.internal", "port": 8332}], self.LOCAL), 2)
        self.assertEqual(m("localhost", 8332, [{"host": "bitcoind", "port": 8332}], self.LOCAL), 1)
        self.assertEqual(m("127.0.0.1", 8332, [{"host": "127.0.0.1", "port": 18332}], self.LOCAL), 0)
        self.assertEqual(m("198.51.100.7", 8332, [{"host": "198.51.100.7", "port": 8332}], self.LOCAL), 3)

    def test_split_hostport(self):
        self.assertEqual(ps.split_hostport("127.0.0.1:8332"), ("127.0.0.1", 8332))
        self.assertEqual(ps.split_hostport("http://u:p@Node.LAN:8332/"), ("node.lan", 8332))
        self.assertEqual(ps.split_hostport("[::1]:8332"), ("::1", 8332))


class DockerDetectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def finder(self, fake, folders=()):
        dk = ps.Docker(run=fake, exe="docker")
        return ps.PoolFinder(docker=dk, clock=lambda: NOW, folders=lambda: list(folders), local=lambda: {"127.0.0.1", "localhost"})

    def test_bind_mounted_logs_on_host(self):
        logs = make_logdir(self.base)
        (self.base / "ckpool.conf").write_text(CONF)
        fake = FakeDocker([{"ID": "c1", "Names": "solo-ckpool", "Image": "synthetic/ckpool:latest"},
                           {"ID": "c2", "Names": "webserver", "Image": "nginx"}],
                          {"c1": inspect_doc("c1", "solo-ckpool", [(str(logs), "/ckpool/logs"), (str(self.base / "ckpool.conf"), "/ckpool/ckpool.conf")])})
        f = self.finder(fake)
        st = f.stats(node())
        self.assertTrue(st["found"], st)
        self.assertEqual(st["detected"], "Auto-detected from container solo-ckpool")
        self.assertEqual((st["workers"], st["users"], st["hashrate_hs"]), (3, 2, 1.5e12))
        self.assertEqual(st["workers_active"], 2)
        self.assertEqual(st["blocks_found"], 1)
        self.assertEqual(st["stratum"], ["0.0.0.0:3333"])
        self.assertNotIn(["inspect", "--type", "container", "c2"], fake.calls, "only pool-like containers are inspected")
        for c in fake.calls:
            self.assertIn(c[0], {"ps", "inspect", "cp"}, "read-only docker commands only")
        blob = json.dumps(st)
        for secret in (RPC_PASS, SIG, "synthuser\"", ADDR):
            self.assertNotIn(secret, blob)

    def test_files_only_inside_container_read_with_docker_cp(self):
        files = {"/ckpool/ckpool.conf": CONF.encode(), "/ckpool/logs/pool/pool.status": POOL_STATUS.encode(),
                 f"/ckpool/logs/users/{ADDR}": user_file(ADDR, [("rig-a", "800G", 5)]).encode()}
        fake = FakeDocker([{"ID": "c9", "Names": "ckpool", "Image": "synthetic/ckpool"}],
                          {"c9": inspect_doc("c9", "ckpool", [("/var/lib/docker/volumes/x/_data", "/data")])}, files={"c9": files})
        st = self.finder(fake).stats(node())
        self.assertTrue(st["found"], st)
        self.assertEqual(st["workers"], 3)
        self.assertEqual(st["user_list"][0]["worker_list"][0]["name"], "rig-a")
        self.assertIn(["cp", "c9:/ckpool/logs/pool/pool.status", "-"], fake.calls)

    def test_port_must_match(self):
        logs = make_logdir(self.base)
        fake = FakeDocker([{"ID": "c1", "Names": "ckpool-test", "Image": "x/ckpool"}],
                          {"c1": inspect_doc("c1", "ckpool-test", [(str(logs), "/ckpool/logs")])},
                          files={"c1": {"/ckpool/ckpool.conf": CONF.replace("8332", "18332").encode()}})
        st = self.finder(fake).stats(node())
        self.assertFalse(st["found"])
        self.assertIn("none using port 8332", st["message"])
        st2 = self.finder(fake).stats(node(port=18332))
        self.assertTrue(st2["found"], st2)

    def test_two_pools_two_nodes(self):
        a, b = make_logdir(self.base / "a"), make_logdir(self.base / "b")
        (b / "pool" / "pool.status").write_text(POOL_STATUS.replace('"Workers": 3', '"Workers": 7'))
        fake = FakeDocker([{"ID": "ca", "Names": "ckpool-first", "Image": "ckpool"}, {"ID": "cb", "Names": "ckpool-second", "Image": "ckpool"}],
                          {"ca": inspect_doc("ca", "ckpool-first", [(str(a), "/ckpool/logs")]),
                           "cb": inspect_doc("cb", "ckpool-second", [(str(b), "/ckpool/logs")])},
                          files={"ca": {"/ckpool/ckpool.conf": CONF.encode()},
                                 "cb": {"/ckpool/ckpool.conf": CONF.replace("127.0.0.1:8332", "host.docker.internal:8331").encode()}})
        f = self.finder(fake)
        self.assertEqual(f.stats(node())["workers"], 3)
        self.assertEqual(f.stats(node(port=8331))["workers"], 7)
        self.assertEqual(f.stats(node(port=8331))["detected"], "Auto-detected from container ckpool-second")

    def test_docker_missing_or_stopped(self):
        f = ps.PoolFinder(docker=ps.Docker(run=lambda c, t: (0, b""), exe="", http=None, socket_path="/nonexistent"),
                          clock=lambda: NOW, folders=lambda: [], local=lambda: {"127.0.0.1"})
        st = f.stats(node())
        self.assertFalse(st["found"])
        self.assertIn("Docker not found", st["message"])
        self.assertIn("Set the pool log folder", st["message"])
        stopped = self.finder(FakeDocker([], {}, rc=1)).stats(node())
        self.assertFalse(stopped["found"])
        self.assertIn("Docker isn't running", stopped["message"])

    def test_engine_socket_backend(self):
        logs = make_logdir(self.base)

        class Http:
            def get(self, url):
                if url == "/containers/json":
                    return 200, json.dumps([{"Id": "s1", "Names": ["/ckpool"], "Image": "ckpool"}]).encode()
                if url == "/containers/s1/json":
                    return 200, json.dumps(inspect_doc("s1", "ckpool", [(str(logs), "/ckpool/logs")])).encode()
                if url.startswith("/containers/s1/archive"):
                    return 200, tar_of({"ckpool.conf": CONF.encode()})
                return 404, b""
        f = ps.PoolFinder(docker=ps.Docker(exe="", http=Http()), clock=lambda: NOW, folders=lambda: [], local=lambda: {"127.0.0.1"})
        st = f.stats(node())
        self.assertTrue(st["found"], st)
        self.assertEqual(st["workers"], 3)

    def test_scan_is_cached(self):
        fake = FakeDocker([], {})
        f = self.finder(fake)
        f.stats(node())
        f.stats(node())
        self.assertEqual(sum(1 for c in fake.calls if c[0] == "ps"), 1)

    def test_windows_docker_desktop_paths(self):
        mounts = [{"source": "/run/desktop/mnt/host/c/synthetic/ckpool/logs", "dest": "/ckpool/logs"}]
        hp = ps.host_path("/ckpool/logs/pool", mounts)
        if os.name == "nt":
            self.assertEqual(hp, "C:\\synthetic\\ckpool\\logs/pool")
        else:
            self.assertEqual(hp, "/run/desktop/mnt/host/c/synthetic/ckpool/logs/pool")
        self.assertIsNone(ps.host_path("/elsewhere", mounts))


class FolderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.logs = make_logdir(self.base)

    def tearDown(self):
        self.tmp.cleanup()

    def test_manual_folder_any_form(self):
        for typed in (str(self.logs), str(self.logs / "pool"), str(self.logs / "pool" / "pool.status"), str(self.base)):
            self.assertEqual(ps.resolve_folder(typed), str(self.logs), typed)
        self.assertIsNone(ps.resolve_folder(str(self.base / "nope")))
        self.assertIsNone(ps.resolve_folder(""))

    def test_manual_override_wins(self):
        f = ps.PoolFinder(docker=ps.Docker(run=lambda c, t: (1, b""), exe="docker"), clock=lambda: NOW, folders=lambda: [], local=lambda: {"127.0.0.1"})
        st = f.stats(node(pool_dir=str(self.logs)))
        self.assertTrue(st["found"])
        self.assertTrue(st["detected"].startswith("From the folder set on this node"))
        bad = f.stats(node(pool_dir=str(self.base / "nope")))
        self.assertFalse(bad["found"])
        self.assertIn("no pool/pool.status", bad["message"])

    def test_common_folder_and_off_switch(self):
        f = ps.PoolFinder(docker=ps.Docker(exe="", http=None, socket_path="/nonexistent"), clock=lambda: NOW,
                          folders=lambda: [str(self.logs)], local=lambda: {"127.0.0.1"})
        st = f.stats(node())
        self.assertTrue(st["found"], st)   # one pool, no readable config, node on this PC
        self.assertEqual(st["source"], "folder")
        off = f.stats(node(pool_auto=False))
        self.assertFalse(off["found"])
        self.assertEqual(off["message"], "Pool detection is off for this node")
        remote = f.stats(node(host="198.51.100.9"))
        self.assertFalse(remote["found"])

    def test_stale_status(self):
        (self.logs / "pool" / "pool.status").write_text(POOL_STATUS.replace(str(int(NOW) - 30), str(int(NOW) - 3600)))
        f = ps.PoolFinder(docker=ps.Docker(exe="", http=None, socket_path="/nonexistent"), clock=lambda: NOW, folders=lambda: [], local=lambda: set())
        st = f.stats(node(pool_dir=str(self.logs)))
        self.assertTrue(st["stale"])


class MonitorIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ud = Path(self.tmp.name) / "userdata"
        self.logs = make_logdir(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def rpc(self, url, body, headers, timeout, insecure):
        method = json.loads(body)["method"]
        res = {"getblockchaininfo": {"chain": "main", "blocks": 900000, "headers": 900000, "verificationprogress": 1.0},
               "getnetworkinfo": {"connections": 8, "subversion": "/Synthetic:1.0/"}, "getmempoolinfo": {"size": 5, "bytes": 1000},
               "getrpcinfo": {"logpath": str(Path(self.tmp.name) / "no-debug.log")}}.get(method, {})
        return 200, json.dumps({"result": res, "error": None}).encode()

    def test_card_data_and_no_secrets(self):
        settings = nk_nodes.normalize_settings({"enabled": True})
        self.assertTrue(settings["pool_stats"])
        finder = ps.PoolFinder(docker=ps.Docker(exe="", http=None, socket_path="/nonexistent"), clock=lambda: NOW, folders=lambda: [], local=lambda: set())
        mon = nk_nodes.NodeMonitor(self.ud, lambda: settings, lambda *a: None, clock=lambda: NOW, http=self.rpc, pools=finder)
        mon.store.add({"kind": "bitcoind", "name": "Synthetic node", "host": "127.0.0.1", "port": 8332, "user": "u",
                       "password": RPC_PASS, "pool_dir": str(self.logs)})
        mon.tick(force=True)
        st = mon.public_status()
        n = st["nodes"][0]
        self.assertTrue(n["ok"], n)
        self.assertEqual(n["pool"]["workers"], 3)
        self.assertEqual(n["pool"]["hashrate_text"], "1.50 TH/s")
        self.assertNotIn(RPC_PASS, json.dumps(st))
        t = mon.test({"kind": "bitcoind", "host": "127.0.0.1", "port": 8332, "pool_dir": str(self.logs)})
        self.assertIn("Pool: From the folder set on this node", t["summary"])
        self.assertIn("3 worker(s), 1.50 TH/s", t["summary"])

    def test_pool_stats_switch_and_other_kinds(self):
        settings = nk_nodes.normalize_settings({"enabled": True, "pool_stats": False})
        mon = nk_nodes.NodeMonitor(self.ud, lambda: settings, lambda *a: None, clock=lambda: NOW, http=self.rpc,
                                   pools=ps.PoolFinder(docker=ps.Docker(exe="", http=None, socket_path="/x"), folders=lambda: []))
        self.assertIsNone(mon.pool_stats(node()))
        settings["pool_stats"] = True
        self.assertIsNone(mon.pool_stats(node(kind="electrum")))

    def test_pool_failure_never_breaks_monitoring(self):
        class Boom:
            def stats(self, n):
                raise RuntimeError("synthetic")

            def scan(self, force=False):
                raise RuntimeError("synthetic")
        settings = nk_nodes.normalize_settings({"enabled": True})
        mon = nk_nodes.NodeMonitor(self.ud, lambda: settings, lambda *a: None, clock=lambda: NOW, http=self.rpc, pools=Boom())
        mon.store.add({"kind": "bitcoind", "host": "127.0.0.1", "port": 8332})
        mon.tick(force=True)
        n = mon.public_status()["nodes"][0]
        self.assertTrue(n["ok"])
        self.assertFalse(n["pool"]["found"])

    def test_node_fields_saved(self):
        n = nk_nodes.validate_node({"kind": "bitcoind", "host": "127.0.0.1", "pool_dir": ' "C:\\synthetic\\logs" ', "pool_auto": False})
        self.assertEqual((n["pool_dir"], n["pool_auto"]), ("C:\\synthetic\\logs", False))
        e = nk_nodes.validate_node({"kind": "electrum", "host": "127.0.0.1", "pool_dir": "/x"})
        self.assertEqual(e["pool_dir"], "")
        with self.assertRaises(nk_nodes.NodeError):
            nk_nodes.validate_node({"kind": "bitcoind", "host": "127.0.0.1", "pool_dir": "a\nb"})
        kept = nk_nodes.validate_node({"kind": "bitcoind", "host": "127.0.0.1"}, {"kind": "bitcoind", "pool_dir": "/keep", "pool_auto": False})
        self.assertEqual((kept["pool_dir"], kept["pool_auto"]), ("/keep", False))

    def test_hub_settings_default(self):
        self.assertTrue(miner_hearth.normalize_app_settings({})["nodes"]["pool_stats"])
        self.assertFalse(miner_hearth.normalize_app_settings({})["nodes"]["enabled"], "node monitoring stays opt-in")


class UiTests(unittest.TestCase):
    def test_dashboard_has_pool_ui(self):
        h = dashboard.DASHBOARD_HTML
        for s in ('id="nk_nd_pool_dir"', 'id="nk_nd_pool_auto"', "Find the mining pool (ckpool) on this node", 'id="nk_nd_pools"',
                  "Show the mining pool on each node", "function nk118Pool(n)", "${nk118Pool(n)}", "Mining on this node",
                  "pool_dir: $(\"nk_nd_pool_dir\").value.trim(), pool_auto: $(\"nk_nd_pool_auto\").checked",
                  "pool_stats: $(\"nk_nd_pools\").checked", "Pool not found: "):
            self.assertIn(s, h)

    def test_packaging(self):
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        for s in ('"nk_poolstats"', '"nk_ui118"', '"test_v118"'):
            self.assertIn(s, spec)
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")
        self.assertIn("## v1.18.0", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_no_subprocess_outside_nk_proc(self):
        src = (ROOT / "nk_poolstats.py").read_text(encoding="utf-8")
        self.assertNotIn("subprocess.run(", src)
        self.assertNotIn("subprocess.Popen(", src)
        self.assertIn("nk_proc.run(", src)


if __name__ == "__main__":
    unittest.main()
