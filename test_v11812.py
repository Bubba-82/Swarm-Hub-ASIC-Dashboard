"""v1.18.1.2 (test build) tests: pool-stats TLS / error reporting, Restart button, clickable IP, best-share colour,
Braiins power-target cap detection, the read-only AI helper + daily report, and the updater minimum.
Only synthetic values and public test vectors (BIP173) are used; no network access."""

from __future__ import annotations

import json
import os
import socket
import ssl
import tempfile
import threading
import time
import types
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest import mock

import autotune
import dashboard
import miner_hearth
import nk_ai
import nk_cacerts
import nk_tls
import nk_userstats as U
from mock_server import (BraiinsMockState, CGMinerState, MinerState, MockBraiinsGrpc, MockBraiinsRest, MockCGMiner,
                         MockMiner)
import test_autotune as TA
from test_autotune import FakeEsplora, antminer_cfg, reading
from test_v11811 import BTC, XEC, FakeHttp, ck_user, dev

ROOT = Path(__file__).resolve().parent
T0 = 1_800_000_000.0


# ---------------------------------------------------------------------------
# 1. Pool user stats: certificates, errors, logging, connection test
# ---------------------------------------------------------------------------
class TlsTests(unittest.TestCase):
    def test_bundled_roots_include_lets_encrypt_and_verification_stays_on(self):
        self.assertGreater(nk_cacerts.COUNT, 100)
        self.assertEqual(nk_cacerts.PEM.count("BEGIN CERTIFICATE"), nk_cacerts.COUNT)
        ctx = nk_tls.client_context()
        self.assertIs(ctx, nk_tls.client_context())  # built once
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        subjects = json.dumps([c.get("subject") for c in ctx.get_ca_certs()])
        for cn in ("ISRG Root X1", "ISRG Root X2", "USERTrust RSA Certification Authority"):
            self.assertIn(cn, subjects)
        info = nk_tls.info()
        self.assertGreaterEqual(info["bundled_roots"], 100)
        self.assertIn("openssl", info)

    def test_error_descriptions(self):
        d = nk_tls.describe_error
        cert = ssl.SSLCertVerificationError(1, "certificate verify failed")
        cert.verify_message = "unable to get local issuer certificate"
        self.assertEqual(d(urllib.error.URLError(cert)), ("ssl", "SSL certificate error: unable to get local issuer certificate"))
        self.assertEqual(d(socket.timeout("timed out"), 10)[0], "timeout")
        self.assertIn("10 s", d(urllib.error.URLError(socket.timeout()), 10)[1])
        self.assertEqual(d(urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed")))[0], "dns")
        self.assertEqual(d(ConnectionRefusedError(10061, "refused"))[0], "refused")
        self.assertEqual(d(urllib.error.URLError(ssl.SSLError(1, "EOF occurred")))[0], "ssl")

    def test_every_https_client_uses_the_bundled_roots(self):
        for mod in ("nk_userstats", "nk_net", "nk_poolfeed", "nk_update", "nk_ai"):
            src = (ROOT / f"{mod}.py").read_text(encoding="utf-8")
            self.assertIn("nk_tls", src, mod)

    def test_a_certificate_failure_reaches_the_card(self):
        cert = ssl.SSLCertVerificationError(1, "certificate verify failed")
        cert.verify_message = "unable to get local issuer certificate"
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError(cert)):
            with self.assertRaises(U.StatsError) as cm:
                U.default_http(f"https://solo.ckpool.org/users/{BTC}", {}, 5)
        self.assertEqual(cm.exception.kind, "ssl")
        self.assertIn("SSL certificate error", str(cm.exception))
        self.assertNotIn(BTC, str(cm.exception))


class UserStatsErrorTests(unittest.TestCase):
    def setUp(self):
        self.now = [T0]
        self.url = f"https://solo.ckpool.org/users/{BTC}"
        self.http = FakeHttp({self.url: U.StatsError("SSL certificate error: unable to get local issuer certificate", "ssl")})
        self.m = U.UserStatsManager(None, http=self.http, clock=lambda: self.now[0])
        self.m.async_poll = False
        self.devs = [dev("b", "solo.ckpool.org:3333", f"{BTC}.rig", 1.1e12)]

    def poll(self, dt=0.0, force=False):
        self.now[0] += dt
        return self.m.poll(self.devs, {"enabled": True, "interval_sec": 300}, self.now[0], force=force)

    def test_error_is_shown_and_logged_once_as_a_warning(self):
        with self.assertLogs("autotune.minerhearth.userstats", "INFO") as logs:
            self.poll()
            self.poll(4000, force=True)
        warn = [r for r in logs.records if r.levelname == "WARNING"]
        self.assertEqual(len(warn), 1, logs.output)
        self.assertIn("[ssl]", warn[0].getMessage())
        self.assertIn("SSL certificate error", warn[0].getMessage())
        self.assertNotIn(BTC, "\n".join(logs.output))
        a = self.m.public_status({"enabled": True})["accounts"][0]
        self.assertFalse(a["ok"])
        self.assertEqual(a["kind"], "ssl")
        self.assertEqual(a["fails"], 2)
        self.assertIn("SSL certificate error", a["last_error"])
        self.assertIsNotNone(a["tried_ago_sec"])
        self.http.routes[self.url] = (200, ck_user())
        with self.assertLogs("autotune.minerhearth.userstats", "INFO") as logs2:
            self.poll(4000, force=True)
        self.assertIn("working again", "\n".join(logs2.output))
        a = self.m.public_status({"enabled": True})["accounts"][0]
        self.assertTrue(a["ok"])
        self.assertEqual(a["fails"], 0)

    def test_http_errors_say_the_status(self):
        self.http.routes[self.url] = (503, b"busy")
        self.poll()
        self.assertIn("HTTP 503", self.m.public_status({"enabled": True})["accounts"][0]["error"])

    def test_all_caps_addresses_and_worker_split(self):
        self.assertEqual(U.split_user(XEC.upper() + ".Rig1"), (XEC, "Rig1"))
        self.assertEqual(U.split_user(BTC.upper() + ".w"), (BTC, "w"))
        self.assertEqual(U.split_user(f"{XEC}.Worker.2"), (XEC, "Worker.2"))
        self.assertEqual(U.split_user("SomeUser.rig"), ("SomeUser", "rig"))  # plain user names keep their case

    def test_helios_xec_with_prefix_and_region_urls(self):
        m = U.UserStatsManager(None, http=FakeHttp())
        m.plan([dev("a", "stratum+tcp://xec.heliospool.com", f"{XEC}.w1", port=3335)])
        g = next(iter(m.groups.values()))
        self.assertEqual(g["adapter"].id, "heliospool")
        self.assertEqual(g["address"], XEC)
        self.assertEqual(sorted(U.HeliosAdapter.REGIONS), sorted(set(U.HeliosAdapter.REGIONS)))
        self.assertGreaterEqual(len(U.HeliosAdapter.REGIONS), 4)

    def test_connection_check_never_sends_an_address(self):
        self.m.plan([dev("a", "stratum+tcp://xec.heliospool.com", f"{XEC}.w1", port=3335)])
        http = FakeHttp({"re:https://api-xec-.*": (404, b"{}"), "https://solo.ckpool.org/": U.StatsError("SSL certificate error: x", "ssl")})
        self.m.http = http
        r = self.m.check_connections(timeout=2)
        self.assertFalse(r["all_ok"])
        by = {x["pool"]: x for x in r["results"]}
        self.assertTrue(by["HeliosPool (XEC, us-west)"]["ok"] if "HeliosPool (XEC, us-west)" in by else any(k.startswith("HeliosPool (XEC") and v["ok"] for k, v in by.items()))
        self.assertFalse(by["solo.ckpool.org"]["ok"])
        self.assertEqual(by["solo.ckpool.org"]["kind"], "ssl")
        self.assertTrue(all("xec" in u or "heliospool" not in u for u in http.calls))
        for u in http.calls:
            self.assertNotIn(XEC.split(":")[1], u)
            self.assertNotIn(BTC, u)
        self.assertIn("bundled_roots", r["tls"])


class HubLightTickTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.now = [T0]
        self.hub = miner_hearth.FeatureHub(userdata_dir=Path(self.tmp.name), fetch=FakeEsplora(), clock=lambda: self.now[0])
        self.hub.settings.update({"blocks": {"enabled": False}})
        self.http = FakeHttp({f"https://solo.ckpool.org/users/{BTC}": (200, ck_user())})
        self.hub.userstats.http = self.http
        self.hub.userstats.async_poll = False

        class Shared:
            lock = threading.RLock()
            snapshots = {"Ant-U": {"name": "Ant-U", "ip": "10.20.30.40", "online": True, "hashrate_ghs": 1250.0, "power_w": 3000.0,
                                   "pool_url": "stratum+tcp://solo.ckpool.org:3333", "pool_user": f"{BTC}.rig", "bos_password": "hunter22"}}

            def update_device(self, name, patch):
                pass
        self.hub.shared = Shared()
        self.hub.on_poll(antminer_cfg(name="Ant-U"), reading(pool_url="stratum+tcp://solo.ckpool.org", pool_port=3333, pool_user=f"{BTC}.rig"), T0)

    def tearDown(self):
        self.hub.stop()
        self.tmp.cleanup()

    def test_pool_stats_run_even_when_a_later_step_fails(self):
        self.hub.update_settings({"userstats": {"enabled": True}})
        with mock.patch.object(self.hub, "_eventlog_tick", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.hub.tick(self.now[0])
        self.assertEqual(len(self.http.calls), 1)
        self.assertTrue(callable(self.hub._light_loop))

    def test_check_route_is_local_only_and_logged(self):
        self.hub.userstats.http = FakeHttp({"re:https://.*": (200, b"{}")})
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/check", "", b"{}", True)
        self.assertEqual(code, 403)
        code, body, _ = self.hub.handle("POST", "/api/nk/userstats/check", "", b"{}", False)
        self.assertEqual(code, 200, body)
        r = json.loads(body)
        self.assertTrue(r["all_ok"])
        self.assertTrue(r["results"])
        self.assertIn("tls", self.hub.diagnostics()["pool_stats_accounts"])

    # --- AI helper -------------------------------------------------------------
    def _fake_ollama(self, answer="All fine.", models=("llama3.2:latest",), raise_exc=None):
        calls = []

        def http(url, headers, body, timeout, method="POST"):
            calls.append({"url": url, "headers": dict(headers), "body": body, "timeout": timeout, "method": method})
            if raise_exc is not None:
                raise raise_exc
            if url.endswith("/api/tags"):
                return 200, json.dumps({"models": [{"name": m} for m in models]}).encode()
            if url.endswith("/api/chat"):
                return 200, json.dumps({"message": {"role": "assistant", "content": answer}}).encode()
            return 404, b"{}"
        return http, calls

    def test_ai_off_by_default_and_chat_refused(self):
        s = self.hub.settings.get()
        self.assertFalse(s["ai"]["enabled"])
        self.assertFalse(s["ai"]["report"]["enabled"])
        self.assertEqual(s["ai"]["ollama_url"], "http://localhost:11434")
        self.assertEqual(s["ai"]["report"]["time"], "07:00")
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/chat", "", json.dumps({"question": "hi"}).encode(), False)
        self.assertFalse(json.loads(body)["ok"])

    def test_chat_with_ollama_sees_no_addresses_or_secrets(self):
        http, calls = self._fake_ollama("The S19 is fine.")
        self.hub.ai.http = http
        self.hub.update_settings({"ai": {"enabled": True, "ollama_model": "llama3.2"}})
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/chat", "", json.dumps({"question": f"is my {BTC} ok? password=abc123"}).encode(), False)
        r = json.loads(body)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["answer"], "The S19 is fine.")
        sent = calls[-1]
        self.assertTrue(sent["url"].startswith("http://localhost:11434/api/chat"))
        req = json.loads(sent["body"])
        self.assertFalse(req["stream"])
        self.assertEqual(req["model"], "llama3.2")
        blob = json.dumps(req)
        for bad in (BTC, "hunter22", "abc123", "10.20.30.40"):
            self.assertNotIn(bad, blob)
        self.assertIn("worker=rig", blob)
        self.assertIn("10.20.x.x", blob)
        self.assertTrue(self.hub.eventlog.tail(50, types={"ai_chat"}))
        # remote devices only when allowed
        code, _b, _ = self.hub.handle("POST", "/api/nk/ai/chat", "", json.dumps({"question": "hi"}).encode(), True)
        self.assertEqual(code, 403)
        self.hub.update_settings({"ai": {"allow_remote_chat": True}})
        code, _b, _ = self.hub.handle("POST", "/api/nk/ai/chat", "", json.dumps({"question": "hi"}).encode(), True)
        self.assertEqual(code, 200)

    def test_openai_key_stays_on_the_server(self):
        key = "sk-test" + "Q" * 30
        seen = []

        def http(url, headers, body, timeout, method="POST"):
            seen.append((url, dict(headers)))
            if url.endswith("/models"):
                return 200, json.dumps({"data": [{"id": "gpt-4o-mini"}]}).encode()
            return 200, json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()
        self.hub.ai.http = http
        self.hub.update_settings({"ai": {"enabled": True, "provider": "openai"}})
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/key", "", json.dumps({"key": key}).encode(), True)
        self.assertEqual(code, 403)
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/key", "", json.dumps({"key": key}).encode(), False)
        self.assertEqual(code, 200, body)
        self.assertTrue(json.loads(body)["has_key"])
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/test", "", b"{}", False)
        self.assertTrue(json.loads(body)["ok"], body)
        self.assertEqual(seen[-1][1]["Authorization"], "Bearer " + key)
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/chat", "", json.dumps({"question": "status?"}).encode(), False)
        self.assertTrue(json.loads(body)["ok"])
        for blob in (json.dumps(self.hub.status_payload([])), json.dumps(self.hub.status_payload([], remote=True)),
                     json.dumps(self.hub.diagnostics()), json.dumps(miner_hearth.build_backup(None, self.hub.settings.get(), include_passwords=True)),
                     json.dumps(self.hub.settings.get()), self.hub.handle("GET", "/api/nk/ai", "", b"", False)[1].decode()):
            self.assertNotIn(key, blob)
        self.assertTrue(self.hub.status_payload([])["ai"]["has_key"])
        if os.name == "posix":
            self.assertEqual(os.stat(Path(self.tmp.name) / nk_ai.SECRET_FILE).st_mode & 0o777, 0o600)
        # a remote browser can't point the key somewhere else
        code, body, _ = self.hub.handle("POST", "/api/nk/settings", "", json.dumps({"settings": {"ai": {"openai_base": "https://evil.example.net/v1"}}}).encode(), True)
        self.assertEqual(code, 403)
        self.assertEqual(self.hub.settings.get()["ai"]["openai_base"], "https://api.openai.com/v1")
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/test", "", b"{}", True)
        self.assertEqual(code, 403)

    def test_daily_report_at_seven_with_plain_fallback_on_timeout(self):
        day = datetime(2026, 12, 1, 6, 59).timestamp()
        http, calls = self._fake_ollama(raise_exc=nk_ai.AIError("The AI didn't answer within 60 s", "timeout"))
        self.hub.ai.http = http
        self.hub.update_settings({"ai": {"enabled": True, "ollama_model": "llama3.2", "report": {"enabled": True}}})
        s = self.hub.settings.get()
        self.assertFalse(self.hub.ai.report_due(s["ai"], day))
        self.assertTrue(self.hub.ai.report_due(s["ai"], day + 60))
        self.hub._light_tick(s, day + 60)
        for _ in range(100):
            if self.hub.ai.reports and not self.hub.ai.report_busy:
                break
            time.sleep(0.05)
        rep = self.hub.ai.reports[-1]
        self.assertEqual(rep["source"], "plain")
        self.assertIn("AI not used", rep["note"])
        self.assertIn("Machines online: 1 of 1", rep["text"])
        self.assertNotIn(BTC, rep["text"])
        self.assertFalse(self.hub.ai.report_due(s["ai"], day + 3600))  # once a day
        self.assertTrue(self.hub.ai.report_due(s["ai"], day + 86400 + 60))
        st = self.hub.status_payload([])["ai"]
        self.assertEqual(st["last_report"]["source"], "plain")
        # reports survive a restart
        again = nk_ai.AIManager(Path(self.tmp.name))
        self.assertEqual(again.reports[-1]["text"], rep["text"])

    def test_report_written_by_the_ai_and_sent_when_asked(self):
        http, calls = self._fake_ollama("Good morning: 1 machine, all fine.")
        self.hub.ai.http = http
        self.hub.update_settings({"ai": {"enabled": True, "ollama_model": "llama3.2", "report": {"enabled": True, "notify": True}},
                                  "webhooks": {"enabled": False}})
        sent = []
        self.hub.notifier.toast = lambda title, msg, *a, **k: sent.append((title, msg))
        rep = self.hub.ai.make_report(self.hub.ai_snapshot(), self.hub.settings.get()["ai"], T0)
        self.hub._ai_report_done(rep)
        self.assertEqual(rep["source"], "ai")
        self.assertIn("Good morning", rep["text"])
        self.assertTrue(sent)
        code, body, _ = self.hub.handle("POST", "/api/nk/ai/report/run", "", b"{}", False)
        self.assertTrue(json.loads(body)["ok"])

    def test_test_connection_helps_with_models(self):
        http, _calls = self._fake_ollama(models=())
        self.hub.ai.http = http
        r = self.hub.ai.test({"provider": "ollama"})
        self.assertFalse(r["ok"])
        self.assertIn("ollama pull", r["message"])
        http, _calls = self._fake_ollama(models=("llama3.2:latest", "qwen2.5:7b"))
        self.hub.ai.http = http
        r = self.hub.ai.test({"provider": "ollama", "ollama_model": "llama3.2"})
        self.assertTrue(r["ok"], r)
        self.assertIn("qwen2.5:7b", r["models"])
        http, _calls = self._fake_ollama(raise_exc=nk_ai.AIError("Connection refused: is Ollama running?", "refused"))
        self.hub.ai.http = http
        r = self.hub.ai.test({"provider": "ollama", "ollama_model": "llama3.2"})
        self.assertFalse(r["reachable"])


class ScrubTests(unittest.TestCase):
    def test_scrub(self):
        t = nk_ai.scrub_text(f"addr {XEC} and {XEC.split(':')[1]} and {BTC} password=hunter22 token: abcdef mac aa:bb:cc:dd:ee:ff "
                             "mail someone@example.com ip 192.168.7.9 version " + autotune.APP_VERSION, True)
        for bad in (XEC.split(":")[1], BTC, "hunter22", "abcdef", "aa:bb:cc", "someone@", "192.168.7.9"):
            self.assertNotIn(bad, t)
        self.assertIn("192.168.x.x", t)
        self.assertIn(autotune.APP_VERSION, t)
        self.assertIn("192.168.7.9", nk_ai.scrub_text("ip 192.168.7.9", False))

    def test_scrub_keeps_ordinary_words_and_hides_bearer_tokens(self):
        t = nk_ai.scrub_text("session best share=5; Authorization: Bearer abcdefghijk1234; api_key=sk-zzzzzzzz", True)
        self.assertIn("session best share=5", t)
        self.assertNotIn("abcdefghijk1234", t)
        self.assertNotIn("sk-zzzzzzzz", t)
        ctx = nk_ai.build_context({"devices": [{"name": "S", "bos_cap_note": "held", "last_reason": "held", "best_session_diff": 5.0}]})
        self.assertEqual(ctx.count("held"), 1)
        self.assertIn("session best share=5", ctx)

    def test_settings_normalize(self):
        s = nk_ai.normalize_settings({"timeout_sec": 1, "provider": "nope", "report": {"time": "25:99"}, "ollama_url": "javascript:alert(1)"})
        self.assertEqual(s["timeout_sec"], 10)
        self.assertEqual(s["provider"], "ollama")
        self.assertEqual(s["report"]["time"], "07:00")
        self.assertEqual(s["ollama_url"], "http://localhost:11434")
        self.assertEqual(nk_ai.normalize_settings({"timeout_sec": 9999})["timeout_sec"], 300)

    def test_api_errors_never_echo_a_key(self):
        e = nk_ai._err_from_status(401, json.dumps({"error": {"message": "Incorrect API key provided: sk-abcdefghijkl1234"}}).encode(), "openai")
        self.assertEqual(e.kind, "auth")
        self.assertNotIn("sk-abcdefghijkl1234", str(e))


# ---------------------------------------------------------------------------
# 2/3/5. Restart, IP link, power cap (real tuner against local mock miners)
# ---------------------------------------------------------------------------
class MachineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.mocks = []
        self.hubs = []
        self.loggers = []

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

    def test_axeos_restart_needs_confirmation_and_is_logged(self):
        g = MockMiner(MinerState(name="Gamma", kind="gamma"), port=0).start()
        self.mocks.append(g)
        _ud, _gc, shared, tuner, hub = self._stack([{"name": "Gamma", "ip": "127.0.0.1", "port": g.port, "type": "gamma"}])
        cap = tuner.restart_capability("Gamma")
        self.assertEqual((cap["supported"], cap["how"]), (True, "axeos"))
        self.assertEqual(tuner.web_url("Gamma"), f"http://127.0.0.1:{g.port}/")
        st, r, _ = self._req(shared, "POST", "/api/nk/device/restart", {"device": "Gamma"})
        self.assertEqual(st, 400)
        self.assertEqual(g.state.restarts, 0)
        shared.set_dry_run(True)
        st, r, _ = self._req(shared, "POST", "/api/nk/device/restart", {"device": "Gamma", "confirm": True})
        self.assertEqual(st, 200, r)
        self.assertTrue(r["dry_run"])
        self.assertEqual(g.state.restarts, 0)
        shared.set_dry_run(False)
        st, r, _ = self._req(shared, "POST", "/api/nk/device/restart", {"device": "Gamma", "confirm": True})
        self.assertEqual(st, 200, r)
        self.assertFalse(r["dry_run"])
        self.assertEqual(g.state.restarts, 1)
        self.assertEqual(len(hub.eventlog.tail(50, types={"user_restart"})), 2)
        self.assertIn("restart", [e["kind"] for e in hub.tuning_log.list("Gamma")])

    def test_open_web_page(self):
        g = MockMiner(MinerState(name="Gamma", kind="gamma"), port=0).start()
        self.mocks.append(g)
        _ud, _gc, shared, tuner, hub = self._stack([{"name": "Gamma", "ip": "127.0.0.1", "port": g.port, "type": "gamma"}])
        code, body, _ = hub.handle("POST", "/api/nk/device/open-web", "", json.dumps({"device": "Gamma"}).encode(), True)
        self.assertEqual(code, 403)
        with mock.patch("webbrowser.open", return_value=True) as wb:
            code, body, _ = hub.handle("POST", "/api/nk/device/open-web", "", json.dumps({"device": "Gamma"}).encode(), False)
        self.assertEqual(code, 200)
        wb.assert_called_once_with(f"http://127.0.0.1:{g.port}/", new=2)
        code, body, _ = hub.handle("POST", "/api/nk/device/open-web", "", json.dumps({"device": "nope"}).encode(), False)
        self.assertEqual(code, 404)

    def test_stock_antminer_has_no_restart_button(self):
        cg = MockCGMiner(CGMinerState(firmware_kind="stock"), port=0).start()
        self.mocks.append(cg)
        _ud, _gc, shared, tuner, hub = self._stack([{"name": "Ant", "ip": "127.0.0.1", "type": "antminer", "cgminer_port": cg.port}])
        tuner.run(once=True)
        cap = tuner.restart_capability("Ant")
        self.assertFalse(cap["supported"])
        self.assertIn("Braiins", cap["why"])
        st, r, _ = self._req(shared, "POST", "/api/nk/device/restart", {"device": "Ant", "confirm": True})
        self.assertEqual(st, 409)
        st, data, _ = self._req(shared, "GET", "/api/status")
        d = next(x for x in data["devices"] if x["name"] == "Ant")
        self.assertFalse(d["restart"]["supported"])
        self.assertEqual(d["web_url"], "http://127.0.0.1/")

    def _bos_stack(self, grpc_reboot=True, power_limit=3250.0, target=3250, clock=None):
        cg = MockCGMiner(CGMinerState(firmware_kind="braiins-plus", ghs_5s=95000.0, board_temps=[50.0, 51.0, 50.0],
                                      chip_temps=[60.0, 61.0, 60.0], power_limit_w=power_limit), port=0).start()
        bos = BraiinsMockState(username="root", password="pw-test", power_target_w=target, min_w=1800, max_w=3400, grpc_reboot=grpc_reboot)
        grpc = MockBraiinsGrpc(bos, port=0).start()
        rest = MockBraiinsRest(bos, port=0).start()
        self.mocks.extend([cg, grpc, rest])
        stack = self._stack([{"name": "S19", "ip": "127.0.0.1", "type": "antminer", "cgminer_port": cg.port, "port": rest.port,
                              "bos_grpc_port": grpc.port, "bos_username": "root", "bos_password": "pw-test", "bos_power_mgmt": True,
                              "bos_min_watts": 1800, "bos_max_watts": 3400, "bos_cooldown_sec": 60}], clock=clock)
        return cg, bos, stack

    def test_braiins_reboot_grpc_and_rest_fallback(self):
        for grpc_ok, expect in ((True, "reboot-grpc"), (False, "reboot")):
            cg, bos, (_ud, _gc, shared, tuner, hub) = self._bos_stack(grpc_reboot=grpc_ok)
            cap = tuner.restart_capability("S19")
            self.assertEqual((cap["supported"], cap["how"]), (True, "braiins"))
            st, r, _ = self._req(shared, "POST", "/api/nk/device/restart", {"device": "S19", "confirm": True})
            self.assertEqual(st, 200, r)
            self.assertIn(expect, bos.actions)
            self.assertIn("grpc" if grpc_ok else "rest", r["result"])

    def test_power_cap_is_detected_held_and_logged_once(self):
        now = [1_000_000.0]
        cg, bos, (_ud, _gc, shared, tuner, hub) = self._bos_stack(power_limit=2350.0, target=2600, clock=lambda: now[0])
        cg.state.tuner_chain_statuses = ["Stable"] * 3  # v1.18.1.3: a chain still "Tuning" is a ramp, not a cap
        st = tuner.states["S19"]
        st.bos_last_target_w = 2600
        st.bos_last_change_ts = now[0] - 10_000
        with self.assertLogs("autotune", "INFO") as logs:
            for _ in range(6):
                now[0] += 120
                tuner.run(once=True)
        ups = [c for c in bos.calls if "SetPowerTarget" in str(c.get("path")) or c.get("watt")]
        self.assertEqual(ups, [], "no power-up while the miner holds a lower limit")
        self.assertEqual(st.bos_cap_w, 2350)
        self.assertIn("Miner is holding 2350 W", st.bos_cap_note)
        self.assertEqual(sum("Miner is holding 2350 W" in m and "WARNING" in m for m in logs.output), 1)
        caps = [e for e in hub.tuning_log.list("S19") if e["kind"] == "power_cap"]
        self.assertEqual(len(caps), 1)
        self.assertEqual(st.cfg.bos_cooldown_sec, 60)  # the step interval is left alone
        _s, data, _ = self._req(shared, "GET", "/api/status")
        d = next(x for x in data["devices"] if x["name"] == "S19")
        self.assertEqual(d["power_limit_w"], 2350)
        self.assertEqual(d["bos_holding_w"], 2350)
        self.assertEqual(d["bos_requested_w"], 2600)
        self.assertIn("Braiins", d["bos_cap_note"])
        # Dynamic Power Scaling's scaled limit counts as the real one
        cg.state.power_limit_w = 2600.0
        cg.state.scaled_power_limit_w = 2200.0
        now[0] += 120
        tuner.run(once=True)
        self.assertEqual(st.bos_cap_w, 2200)
        self.assertIn("Dynamic Power Scaling", st.bos_cap_note)
        # the miner follows again -> released, no new cap entry
        cg.state.scaled_power_limit_w = None
        now[0] += 120
        tuner.run(once=True)
        self.assertIsNone(st.bos_cap_w)
        self.assertEqual(st.bos_cap_note, "")
        self.assertEqual(len([e for e in hub.tuning_log.list("S19") if e["kind"] == "power_cap"]), 1)


class CapUnitTests(unittest.TestCase):
    def test_cap_check(self):
        s = types.SimpleNamespace(bos_last_target_w=2600, bos_short_polls=0, bos_cap_w=None, bos_cap_note="")
        r = types.SimpleNamespace(power_limit_w=2350.0, scaled_power_limit_w=None)
        self.assertEqual(autotune.bos_cap_check(s, r), (None, ""))
        self.assertEqual(autotune.bos_cap_check(s, r)[0], None)
        ev, txt = autotune.bos_cap_check(s, r)
        self.assertEqual(ev, "capped")
        self.assertIn("2350 W", txt)
        self.assertIsNone(autotune.bos_cap_check(s, r)[0])  # once
        near = types.SimpleNamespace(power_limit_w=2590.0, scaled_power_limit_w=None)  # within tolerance
        self.assertEqual(autotune.bos_cap_check(s, near)[0], "released")
        self.assertEqual(autotune.effective_power_limit_w(types.SimpleNamespace(power_limit_w=3000.0, scaled_power_limit_w=2500.0)), 2500.0)
        self.assertEqual(autotune.effective_power_limit_w(types.SimpleNamespace(power_limit_w=3000.0, scaled_power_limit_w=None)), 3000.0)
        none = types.SimpleNamespace(bos_last_target_w=None, bos_short_polls=0, bos_cap_w=None, bos_cap_note="")
        self.assertEqual(autotune.bos_cap_check(none, r), (None, ""))

    def test_tunerstatus_scaled_limit_is_parsed(self):
        st = CGMinerState(firmware_kind="braiins-plus", power_limit_w=3000.0, scaled_power_limit_w=2400.0)
        cg = MockCGMiner(st, port=0).start()
        try:
            cfg = antminer_cfg(name="X", ip="127.0.0.1", cgminer_port=cg.port)
            rd = autotune.fetch_reading(cfg)
            self.assertEqual(rd.scaled_power_limit_w, 2400.0)
            self.assertEqual(autotune.effective_power_limit_w(rd), 2400.0)
        finally:
            cg.stop()


# ---------------------------------------------------------------------------
# 4. UI, packaging, version, updater
# ---------------------------------------------------------------------------
class UiTests(unittest.TestCase):
    def test_best_share_is_calm_blue_everywhere(self):
        h = dashboard.DASHBOARD_HTML
        self.assertIn(":root{--mh-best:#5aa9e6}", h)
        self.assertIn("body.theme-light{--mh-best:#1d6fb8}", h)
        self.assertIn("font-weight:400", h[h.index(".mh-best,"):h.index(".mh-best,") + 120])
        for needle in ('Best share: <span class="mh-best">', 'Sess: <span class="mh-best">', 'Best: <span class="mh-best">',
                       '<div class="val mh-best">${esc(bestStr)}', '<div class="val mh-best" style="font-size:.95rem">${esc(fmtDiff(sb.session_best))}',
                       '["Best share", nk118Num(p.bestshare), "mh-best"]', '["Best share", best, "mh-best"]'):
            self.assertIn(needle, h)
        for old in ("Best share: <b>", "Sess: <b>", "Best: <b>"):
            self.assertNotIn(old, h)

    def test_card_has_ip_link_restart_and_cap_note(self):
        h = dashboard.DASHBOARD_HTML
        for needle in ("function nk11812IpLink", 'class="mh-ip"', "/api/nk/device/open-web", "window.pywebview", "function nk11812RestartBtn",
                       "Are you sure you want to restart", "/api/nk/device/restart", "confirm: true", "disabled title=", "mh-cap-note",
                       "function nk11812CapTile", "nk11812Render(data)", 'id="nkSetAI"', 'id="mhAI"', "Test connection", "ollama pull llama3.2",
                       "/api/nk/ai/chat", "/api/nk/ai/key", "Make report now", "Test pool connections", "/api/nk/userstats/check",
                       'typeof nk11812UsHint === "function"'):
            self.assertIn(needle, h)
        self.assertLess(h.index('id="mhAI"'), h.index('id="nkUserStats"'))
        self.assertNotIn('id="mh_ai_key" type="text"', h)
        self.assertIn('id="mh_ai_key" type="password"', h)

    def test_packaging_version_and_changelog(self):
        spec = (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8")
        for mod in ('"nk_tls"', '"nk_cacerts"', '"nk_ai"', '"nk_ui11812"', '"test_v11812"'):
            self.assertIn(mod, spec)
        self.assertEqual(autotune.APP_VERSION, "1.19.0")
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")
        self.assertIn("(1, 19, 0, 0)", (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"))
        self.assertIn("## v1.18.1.2", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["devices"], [])
        self.assertIn("v1.19.0", cfg["_comment"])

    def test_update_builder_targets_the_oldest_exe_that_can_apply_it(self):
        import importlib.util
        p = ROOT / "tools" / "build_v11812_update.py"
        spec = importlib.util.spec_from_file_location("b11812", p)
        b = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(b)
        self.assertEqual(b.VERSION, "1.18.1.2")
        self.assertIn(b.MIN_APP, {"1.18.0", "1.18.1"})
        for f in ("nk_tls.py", "nk_cacerts.py", "nk_ai.py", "nk_ui11812.py", "nk_userstats.py", "autotune.py", "miner_hearth.py", "dashboard.py"):
            self.assertIn(f, b.APP_FILES)
        for f in ("nk_update.py", "miner_dashboard.py"):
            self.assertNotIn(f, b.APP_FILES)
        self.assertFalse([f for f in b.APP_FILES if f.startswith("test_")])


if __name__ == "__main__":
    unittest.main()
