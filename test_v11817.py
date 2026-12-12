"""v1.18.1.7 tests (DIG-30): the AI helper never tells the owner that an online machine is offline (or the reverse).
Synthetic machine names and data only."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import dashboard
import nk_ai
import nk_aiextra as X
import nk_uimap
import nk_verdicts as V

ROOT = Path(__file__).resolve().parent
T0 = 1_900_000_000.0


def s19(name, online=True, ghs=95000.0):
    d = {"name": name, "type": "antminer", "model": "Antminer S19", "firmware": "Braiins OS", "online": online, "ip": "192.168.7.11",
         "pool_url": "stratum+tcp://pool.example.org:3333", "pool_user": "synthetic." + name}
    if online:
        d.update(hashrate_ghs=ghs, power_w=3100, hottest_asic_temp_c=68, chip_temps=[66, 67, 68], fan_rpms=[5400, 5380],
                 frequency_mhz=600, uptime_sec=3 * 86400, asic_target_c=75, asic_max_c=85)
    return d


def ev(kind, dev, ago, title=None, level=None):
    return {"ts": T0 - ago, "kind": kind, "device": dev, "level": level or ("info" if kind == "recovered" else "problem"),
            "title": title or (f"{dev} is offline" if kind == "offline" else f"{dev} is back online"), "message": f"{dev} test event"}


def snap_two_online():
    return {"devices": [s19("Rig-A"), s19("Rig-B")],
            "events": [ev("offline", "Rig-A", 7200), ev("recovered", "Rig-A", 6000), ev("offline", "Rig-B", 7000), ev("recovered", "Rig-B", 6500)],
            "notes": [{"id": "1", "text": "Rig-A and Rig-B were offline for repair last week."}]}


def _fake(answer):
    calls = []

    def http(url, headers, body, timeout, method="POST"):
        calls.append(url)
        _fake.last_body = json.loads(body.decode()) if body else None
        if url.endswith("/chat/completions"):
            return 200, json.dumps({"choices": [{"message": {"content": answer}}]}).encode()
        return 200, json.dumps({"message": {"content": answer}}).encode()
    return http, calls


def _settings(**kw):
    s = nk_ai.default_settings()
    s.update(enabled=True, ollama_model="small-model")
    s.update(kw)
    return s


class ContextIsUnambiguous(unittest.TestCase):
    def setUp(self):
        self.ctx = nk_ai.build_context(snap_two_online(), True, T0, question="What should I check today?", compact=True)

    def test_every_machine_has_one_explicit_live_status_line(self):
        self.assertIn("Live status right now", self.ctx)
        self.assertIn("- Rig-A: ONLINE, hashing 95.00 TH/s", self.ctx)
        self.assertIn("- Rig-B: ONLINE, hashing 95.00 TH/s", self.ctx)
        self.assertIn("Offline machines right now: none", self.ctx)

    def test_old_alerts_and_notes_are_marked_as_past(self):
        self.assertIn("PAST events, not the current state", self.ctx)
        self.assertIn("[PAST - Rig-A ONLINE now]", self.ctx)
        self.assertIn("[Swarm Hub sees Rig-A ONLINE right now, so this note may be out of date]", self.ctx)

    def test_no_ambiguous_online_yes_field_and_verdicts_say_online(self):
        self.assertNotIn("online=yes", self.ctx)
        self.assertIn("status=ONLINE", self.ctx)
        self.assertIn("Rig-A (Antminer, Antminer S19): ONLINE, overall OK", self.ctx)

    def test_status_comes_first_and_context_stays_small(self):
        self.assertLess(self.ctx.index("Live status right now"), self.ctx.index("Checks done by Swarm Hub"))
        self.assertLessEqual(len(self.ctx), nk_ai.COMPACT_CONTEXT_CHARS + 200)

    def test_offline_machine_is_explicit(self):
        snap = {"devices": [s19("Rig-A"), s19("Rig-B", online=False)]}
        ctx = nk_ai.build_context(snap, True, T0, question="status", compact=True)
        self.assertIn("- Rig-B: OFFLINE (not answering)", ctx)
        self.assertIn("Offline machines right now: Rig-B", ctx)
        self.assertIn("Online machines right now: Rig-A", ctx)

    def test_answering_but_no_hashrate_is_still_online(self):
        d = s19("Rig-A", ghs=0.0)
        lines = X.status_lines([d])
        self.assertIn("- Rig-A: ONLINE, answering but no hashrate reported", lines)
        self.assertIn("Offline machines right now: none", lines)

    def test_big_fleet_uses_two_short_lines(self):
        devs = [s19(f"Rig-{i}") for i in range(20)] + [s19("Rig-X", online=False)]
        lines = X.status_lines(devs)
        self.assertTrue(any(x.startswith("- ONLINE (20):") for x in lines))
        self.assertIn("Offline machines right now: Rig-X", lines)
        self.assertLess(sum(len(x) for x in lines), 700)

    def test_prompt_has_the_status_rule_and_stays_short(self):
        self.assertIn("Live status right now", nk_ai.SYSTEM_PROMPT)
        self.assertLess(len(nk_ai.SYSTEM_PROMPT), 3000)


class StateClaims(unittest.TestCase):
    def setUp(self):
        self.devs = [s19("Rig-A"), s19("Rig-B", online=False), s19("Rig2")]
        self.events = [ev("offline", "Rig-A", 3600)]

    def claims(self, text, events=None):
        return [(c["device"], c["claim"]) for c in X.state_claims(text, self.devs, events if events is not None else [], T0)]

    def test_marks_answers_are_caught(self):
        self.assertEqual(self.claims('I flagged Rig-A and Rig2 as offline because their "online" status is "yes" and I have no connection information.'),
                         [("Rig-A", "offline"), ("Rig2", "offline")])
        self.assertEqual(self.claims("Flagged readings: none\nOffline machines: Rig-A, Rig2\nFaults: none"), [("Rig-A", "offline"), ("Rig2", "offline")])
        self.assertEqual(self.claims("Check the notes for Rig-A and Rig2 as they are offline."), [("Rig-A", "offline"), ("Rig2", "offline")])

    def test_name_spelling_variants(self):
        self.assertEqual(self.claims("Rig 2 is offline right now."), [("Rig2", "offline")])
        self.assertEqual(self.claims("rig-2 appears to be down."), [("Rig2", "offline")])

    def test_the_reverse_is_caught(self):
        self.assertEqual(self.claims("Rig-B is online and hashing normally."), [("Rig-B", "online")])
        self.assertEqual(self.claims("Online machines: Rig-A, Rig-B"), [("Rig-B", "online")])

    def test_true_statements_pass(self):
        for t in ["Rig-B is offline.", "Rig-A is online.", "Offline machines: Rig-B", "Offline machines: none",
                  "Rig-A is online but Rig-B is offline.", "Rig-A is not offline.", "Nothing is offline.",
                  "Rig-A was offline at 08:46 and came back at 09:06.", "Rig-A went offline earlier today.",
                  "Check that Rig-B is online and has power.", "If Rig-A goes offline you will get an alert.",
                  "Rig-A: ONLINE, hashing 95.00 TH/s"]:
            self.assertEqual(self.claims(t), [], t)

    def test_flagged_offline_is_fine_when_there_was_a_recent_offline_alert(self):
        self.assertEqual(self.claims("Swarm Hub flagged Rig-A as offline because it stopped answering."), [("Rig-A", "offline")])
        self.assertEqual(self.claims("Swarm Hub flagged Rig-A as offline because it stopped answering.", self.events), [])

    def test_code_answer_for_state_questions(self):
        answer = "\n".join(X.status_answer(self.devs, self.events + [ev("recovered", "Rig-A", 3000)], T0, ["Rig-A", "Rig-B"]))
        self.assertIn("Rig-A is ONLINE right now", answer)
        self.assertIn("went offline at", answer)
        self.assertIn("came back online at", answer)
        self.assertIn("Rig-B is OFFLINE right now", answer)
        self.assertEqual(self.claims(answer), [])

    def test_state_question_detection(self):
        names = lambda q: X.state_question(q, self.devs)  # noqa: E731
        self.assertEqual(names("Why did you flag Rig-A and Rig 2 as offline?"), ["Rig-A", "Rig2"])
        self.assertEqual(names("is rig-b down?"), ["Rig-B"])
        self.assertEqual(names("Why is Rig-A's hashrate down?"), [])
        self.assertEqual(names("How do I stop the offline alert for Rig-A?"), [])
        self.assertEqual(names("What is offline?"), [])


class ChatUsesLiveState(unittest.TestCase):
    def setUp(self):
        self.ai = nk_ai.AIManager(Path(tempfile.mkdtemp()), clock=lambda: T0)

    def test_why_did_you_flag_is_answered_by_code_without_the_model(self):
        http, calls = _fake("should never be used")
        self.ai.http = http
        r = self.ai.chat("Why did you flag Rig-A and Rig-B as offline?", [], snap_two_online(), _settings())
        self.assertTrue(r["ok"])
        self.assertEqual(r["source"], "code")
        self.assertEqual(calls, [])
        self.assertIn("Rig-A is ONLINE right now", r["answer"])
        self.assertIn("went offline at", r["answer"])
        self.assertTrue(r["id"])

    def test_wrong_model_answer_is_replaced_by_the_live_state(self):
        bad = ('I flagged Rig-A and Rig-B as offline because their "online" status is currently set to "yes", but I do not have any '
               'information on their connection. Click on the "online" status for each machine to find out.')
        http, calls = _fake(bad)
        self.ai.http = http
        snap = dict(snap_two_online(), events=[])  # no offline alert, so "I flagged them as offline" is also untrue
        r = self.ai.chat("Tell me about my two miners", [], snap, _settings())
        self.assertTrue(r["ok"])
        self.assertTrue(r["state_fix"])
        self.assertIn("replaced the AI's answer", r["answer"])
        self.assertIn("Rig-A is ONLINE right now", r["answer"])
        self.assertNotIn("Click on", r["answer"])
        self.assertEqual(len(r["postcheck"]), 2)

    def test_good_answer_is_kept(self):
        http, _ = _fake("Both machines are online and hashing; nothing is flagged.")
        self.ai.http = http
        r = self.ai.chat("Tell me about my two miners", [], snap_two_online(), _settings())
        self.assertFalse(r["state_fix"])
        self.assertIn("Both machines are online", r["answer"])

    def test_invented_online_status_button_is_corrected(self):
        probs = nk_uimap.find_unknown_ui('Click on the "online" status for each machine to see more.', ["Rig-A"])
        self.assertTrue(probs)
        self.assertIn("not a button", probs[0]["honest"])
        self.assertIn("Details", probs[0]["honest"])
        self.assertEqual(nk_uimap.find_unknown_ui("Open Settings → Alerts, Sounds & Notifications to change the offline alert.", ["Rig-A"]), [])

    def test_ollama_context_for_the_two_machines_is_small(self):
        http, calls = _fake("Both are online.")
        self.ai.http = http
        self.ai.chat("Anything wrong?", [], snap_two_online(), _settings())
        self.assertEqual(len(calls), 1)
        msgs = _fake.last_body["messages"]
        self.assertLess(len(msgs[0]["content"]), nk_ai.COMPACT_CONTEXT_CHARS + len(nk_ai.SYSTEM_PROMPT) + 900)
        self.assertEqual(_fake.last_body["options"]["num_ctx"], 8192)
        self.assertIn("Offline machines right now: none", msgs[0]["content"])


class QuickCheckIsCode(unittest.TestCase):
    def setUp(self):
        self.ai = nk_ai.AIManager(Path(tempfile.mkdtemp()), clock=lambda: T0)
        self.http, self.calls = _fake("Offline machines: Rig-A, Rig-B")
        self.ai.http = self.http
        self.ai.notes.add("Rig-A and Rig-B were offline for repair last week.", source="settings")

    def test_check_never_calls_the_model_and_says_nothing_to_do(self):
        r = self.ai.quick("check", snap_two_online(), _settings())
        self.assertEqual(self.calls, [])
        self.assertEqual(r["source"], "code")
        self.assertIn("Offline machines right now: none", r["answer"])
        self.assertIn("Flagged readings: none", r["answer"])
        self.assertIn("Faults: none", r["answer"])
        self.assertIn("Nothing needs doing.", r["answer"])
        self.assertIn("may be out of date", r["answer"])
        self.assertTrue(r["id"])

    def test_check_lists_the_offline_machine_and_the_fault(self):
        snap = {"devices": [s19("Rig-A"), s19("Rig-B", online=False)], "faults": {"Rig-A": [{"severity": "warn", "title": "Fan slow", "text": "x"}]}}
        r = self.ai.quick("check", snap, _settings())
        self.assertIn("Offline machines right now: Rig-B", r["answer"])
        self.assertIn("Faults: Rig-A: Fan slow", r["answer"])
        self.assertNotIn("Nothing needs doing", r["answer"])

    def test_other_quick_questions_still_use_the_model(self):
        self.ai.quick("tuner", snap_two_online(), _settings())
        self.assertTrue(self.calls)


class ReportIsCodeForFlagged(unittest.TestCase):
    def make(self, ai_text):
        ai = nk_ai.AIManager(Path(tempfile.mkdtemp()), clock=lambda: T0)
        ai.notes.add("Rig-A and Rig-B were offline for repair last week.", source="settings")
        ai._chat_raw = lambda s, msgs: ai_text
        return ai.make_report(snap_two_online(), _settings(), T0, manual=True)

    def test_ai_only_writes_what_changed(self):
        rep = self.make("Both machines ran all day.\nFlagged: Rig-A is a problem.\nWhat to check: everything.")
        self.assertEqual(rep["source"], "ai")
        self.assertIn("Both machines ran all day.", rep["text"])
        self.assertNotIn("Rig-A is a problem", rep["text"])
        self.assertIn("Flagged by Swarm Hub's checks:", rep["text"])
        self.assertIn("nothing - every reading is within its machine's normal range", rep["text"])
        self.assertIn("Nothing needs doing.", rep["text"])

    def test_ai_report_claiming_offline_is_not_used(self):
        rep = self.make("Rig-A and Rig-B are offline today.")
        self.assertEqual(rep["source"], "plain")
        self.assertIn("live state", rep["note"])
        self.assertNotIn("are offline today", rep["text"])
        self.assertIn("What to check:", rep["text"])

    def test_plain_report_notes_are_marked_when_stale(self):
        rep = self.make("Quiet day.")
        self.assertIn("may be out of date", rep["text"])
        self.assertIn("(earlier - it is online now)", rep["text"])


class HubIntegration(unittest.TestCase):
    """The same scenario through the real hub snapshot: two online Antminer-class machines, old offline alerts, an old note."""

    def setUp(self):
        import autotune
        import miner_hearth
        from dashboard import SharedState
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ud = d / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True)
        ud.write_text(json.dumps({"schema": 3, "devices": [{"name": "Rig-A", "ip": "192.0.2.11", "type": "antminer"},
                                                           {"name": "Rig-B", "ip": "192.0.2.12", "type": "antminer"}]}))
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(d / "run"), "state_file": str(d / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        g = autotune.parse_config(autotune.load_raw_config(cfg), d, config_path=cfg, use_userdata=True)
        self.shared = SharedState([x.name for x in g.devices], g.state_file)
        self.tuner = autotune.Tuner(g, shared=self.shared, clock=lambda: T0, sleeper=lambda _s: None)
        self.shared.attach_tuner(self.tuner)
        self.hub = miner_hearth.attach_feature_hub(self.tuner, self.shared, start=False)
        self.hub.clock = lambda: T0
        with self.shared.lock:
            for n in ("Rig-A", "Rig-B"):
                self.shared.snapshots[n] = dict(s19(n), name=n)
        with self.hub._lock:
            for e in snap_two_online()["events"]:
                self.hub.events.append(dict(e))
        self.hub.ai.notes.add("Rig-A and Rig-B were offline for repair last week.", source="settings")
        self.hub.ai.clock = lambda: T0

    def tearDown(self):
        self.tmp.cleanup()

    def test_snapshot_says_online_and_context_is_unambiguous(self):
        snap = self.hub.ai_snapshot()
        self.assertEqual([bool(d.get("online")) for d in snap["devices"]], [True, True])
        snap["notes"] = self.hub.ai.notes.list()
        ctx = nk_ai.build_context(snap, True, T0, question="What should I check today?", compact=True)
        self.assertIn("- Rig-A: ONLINE, hashing", ctx)
        self.assertIn("Offline machines right now: none", ctx)
        self.assertIn("[PAST - Rig-A ONLINE now]", ctx)
        self.assertLessEqual(len(ctx), nk_ai.COMPACT_CONTEXT_CHARS + 200)

    def test_check_today_through_the_hub_snapshot(self):
        r = self.hub.ai.quick("check", self.hub.ai_snapshot(), _settings())
        self.assertEqual(r["source"], "code")
        self.assertIn("Offline machines right now: none", r["answer"])
        self.assertIn("Nothing needs doing.", r["answer"])

    def test_why_flag_question_through_the_hub_snapshot(self):
        http, calls = _fake("unused")
        self.hub.ai.http = http
        r = self.hub.ai.chat("Why did you flag Rig-A and Rig-B as offline?", [], self.hub.ai_snapshot(), _settings())
        self.assertEqual(calls, [])
        self.assertIn("Rig-A is ONLINE right now", r["answer"])
        self.assertIn("Rig-B is ONLINE right now", r["answer"])

    def test_offline_machine_flows_through(self):
        with self.shared.lock:
            self.shared.snapshots["Rig-B"] = dict(s19("Rig-B", online=False), name="Rig-B")
        r = self.hub.ai.quick("check", self.hub.ai_snapshot(), _settings())
        self.assertIn("Offline machines right now: Rig-B", r["answer"])
        self.assertNotIn("Nothing needs doing", r["answer"])


class ModelHint(unittest.TestCase):
    def test_hint_for_small_models_only(self):
        for m in ("llama3.2:3b", "llama3.2", "qwen2.5:1.5b", "gemma2:2b", "llama3.2:1b"):
            self.assertIn("llama3.1:8b", nk_ai.model_hint("ollama", m), m)
        for m in ("llama3.1:8b", "qwen2.5:7b", "mistral", ""):
            self.assertEqual(nk_ai.model_hint("ollama", m), "", m)
        self.assertEqual(nk_ai.model_hint("openai", "gpt-4o-mini"), "")

    def test_status_and_dashboard_carry_the_hint(self):
        ai = nk_ai.AIManager(Path(tempfile.mkdtemp()))
        st = ai.public_status(dict(nk_ai.default_settings(), ollama_model="llama3.2:3b"))
        self.assertIn("qwen2.5:7b", st["model_hint"])
        self.assertIn("mh_ai_model_hint", dashboard.DASHBOARD_HTML)
        self.assertIn("nk11817ModelHint", dashboard.DASHBOARD_HTML)
        self.assertEqual(st["suggestions"], False)  # nothing else changed by default


class ReleaseTests(unittest.TestCase):
    def test_version_bumped(self):
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")
        self.assertIn("(1, 19, 0, 0)", (ROOT / "packaging" / "version_info.txt").read_text(encoding="utf-8"))
        self.assertIn("## v1.18.1.7", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_config_still_ships_no_devices_and_step_interval_unchanged(self):
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["devices"], [])
        import autotune
        self.assertEqual(getattr(autotune, "BOS_STEP_INTERVAL_SEC", 60), 60)

    def test_no_real_machine_names_in_new_files(self):
        import re
        names = ["An" + "t ?[12]", "Do" + "c", "Ha" + "ppy", "Dop" + "ey", "Grum" + "py"]
        bad = re.compile(r"\b(?:" + "|".join(names) + r")\b")
        for f in ("test_v11817.py", "nk_aiextra.py", "nk_ai.py", "nk_uimap.py", "nk_ui11816.py", "nk_verdicts.py"):
            self.assertIsNone(bad.search((ROOT / f).read_text(encoding="utf-8")), f)

    def test_spec_and_builder(self):
        self.assertIn("test_v11817", (ROOT / "packaging" / "SwarmHub.spec").read_text(encoding="utf-8"))



class OllamaModelList(unittest.TestCase):
    """v1.18.1.7: installed Ollama models appear in a real dropdown (synthetic names only)."""

    def tags_http(self, models, raise_exc=None, record=None):
        def http(url, headers, body, timeout, method="POST"):
            if record is not None:
                record.append({"url": url, "timeout": timeout, "method": method, "headers": dict(headers or {}), "body": body})
            if raise_exc is not None:
                raise raise_exc
            if url.rstrip("/").endswith("/api/tags"):
                rows = []
                for m in models:
                    rows.append({"name": m} if isinstance(m, str) else dict(m))
                return 200, json.dumps({"models": rows, "digest": "should-not-be-copied"}).encode()
            if url.rstrip("/").endswith("/models"):
                ids = [m if isinstance(m, str) else m["name"] for m in models]
                return 200, json.dumps({"data": [{"id": i} for i in ids]}).encode()
            return 404, b"{}"
        return http

    def test_parse_includes_name_and_size_not_digest(self):
        raw = json.dumps({"models": [
            {"name": "qwen2.5:7b", "size": 4683075271, "digest": "sha256:deadbeef", "details": {"parameter_size": "7.6B"}},
            {"name": "llama3.1:8b", "size": 4900000000},
            {"model": "tiny:1b"},
        ]}).encode()
        rows = nk_ai.parse_ollama_models(raw)
        names = [r["name"] for r in rows]
        self.assertEqual(names, ["llama3.1:8b", "qwen2.5:7b", "tiny:1b"])  # sorted
        q = next(r for r in rows if r["name"] == "qwen2.5:7b")
        self.assertEqual(q["size_text"], "4.7 GB")
        self.assertEqual(q["parameter_size"], "7.6B")
        self.assertNotIn("digest", q)
        self.assertEqual(nk_ai.fmt_model_size(12_000_000), "12 MB")

    def test_llama32_matches_latest_tag(self):
        self.assertTrue(nk_ai.model_installed("llama3.2", ["llama3.2:latest"]))
        self.assertTrue(nk_ai.model_installed("llama3.2:latest", ["llama3.2"]))
        self.assertFalse(nk_ai.model_installed("qwen2.5:7b", ["llama3.2:latest"]))

    def test_list_models_returns_rows_and_uses_a_short_timeout(self):
        rec = []
        ai = nk_ai.AIManager(None, http=self.tags_http([
            {"name": "qwen2.5:7b", "size": 4683075271},
            {"name": "llama3.2:latest", "size": 2_000_000_000},
        ], record=rec), clock=lambda: T0)
        r = ai.list_models({"provider": "ollama", "ollama_url": "http://127.0.0.1:11434", "ollama_model": "llama3.2"})
        self.assertTrue(r["ok"] and r["reachable"])
        self.assertTrue(r["current_installed"])
        self.assertEqual(r["current"], "llama3.2")
        self.assertIn("qwen2.5:7b", [m["name"] for m in r["models"]])
        self.assertEqual(next(m for m in r["models"] if m["name"] == "qwen2.5:7b")["size_text"], "4.7 GB")
        self.assertEqual(rec[-1]["url"], "http://127.0.0.1:11434/api/tags")
        self.assertEqual(rec[-1]["method"], "GET")
        self.assertLessEqual(rec[-1]["timeout"], 8.0)
        self.assertNotIn("Authorization", rec[-1]["headers"])

    def test_saved_model_is_flagged_when_not_installed(self):
        ai = nk_ai.AIManager(None, http=self.tags_http(["qwen2.5:7b"]), clock=lambda: T0)
        r = ai.list_models({"provider": "ollama", "ollama_model": "llama3.1:8b"})
        self.assertTrue(r["reachable"])
        self.assertFalse(r["current_installed"])
        self.assertIn("not installed", r["hint"])
        self.assertEqual(r["current"], "llama3.1:8b")

    def test_refused_connection_has_a_clear_message_and_pull_hint(self):
        ai = nk_ai.AIManager(None, http=self.tags_http([], raise_exc=nk_ai.AIError("Connection refused: is Ollama (or the API) running at that address?", "refused")))
        r = ai.list_models({"provider": "ollama", "ollama_model": "qwen2.5:7b"})
        self.assertFalse(r["ok"])
        self.assertFalse(r["reachable"])
        self.assertIn("Ollama not running at that address", r["message"])
        self.assertIn("ollama pull", r["hint"])
        self.assertEqual(r["models"], [])

    def test_test_connection_still_returns_string_names(self):
        ai = nk_ai.AIManager(None, http=self.tags_http(["llama3.2:latest", "qwen2.5:7b"]))
        r = ai.test({"provider": "ollama", "ollama_model": "llama3.2"})
        self.assertTrue(r["ok"], r)
        self.assertIn("qwen2.5:7b", r["models"])
        self.assertTrue(any(m["name"] == "qwen2.5:7b" for m in r["model_rows"]))

    def _hub(self):
        import autotune
        import miner_hearth
        from dashboard import SharedState
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        ud = d / "userdata" / "devices.json"
        ud.parent.mkdir(parents=True)
        ud.write_text(json.dumps({"schema": 3, "devices": []}))
        cfg = d / "config.json"
        cfg.write_text(json.dumps({"devices": [], "log_dir": str(d / "run"), "state_file": str(d / "state.json"),
                                   "userdata_file": str(ud), "dashboard": {"enabled": False}}))
        g = autotune.parse_config(autotune.load_raw_config(cfg), d, config_path=cfg, use_userdata=True)
        shared = SharedState([], g.state_file)
        tuner = autotune.Tuner(g, shared=shared, clock=lambda: T0, sleeper=lambda _s: None)
        shared.attach_tuner(tuner)
        hub = miner_hearth.attach_feature_hub(tuner, shared, start=False)
        hub.clock = lambda: T0
        return hub

    def test_models_endpoint_is_local_only_and_uses_the_form_url(self):
        hub = self._hub()
        rec = []
        hub.ai.http = self.tags_http([{"name": "qwen2.5:7b", "size": 4683075271}], record=rec)
        code, body, _ = hub.handle("POST", "/api/nk/ai/models", "", b"{}", True)
        self.assertEqual(code, 403)
        self.assertNotIn("qwen2.5:7b", body.decode())
        code, body, _ = hub.handle("GET", "/api/nk/ai/models", "", b"", True)
        self.assertEqual(code, 403)
        payload = json.dumps({"settings": {"provider": "ollama", "ollama_url": "http://192.0.2.9:11434", "ollama_model": "llama3.2:3b"}}).encode()
        code, body, _ = hub.handle("POST", "/api/nk/ai/models", "", payload, False)
        self.assertEqual(code, 200)
        r = json.loads(body)
        self.assertTrue(r["ok"])
        self.assertEqual(r["models"][0]["name"], "qwen2.5:7b")
        self.assertEqual(r["models"][0]["size_text"], "4.7 GB")
        self.assertFalse(r["current_installed"])
        self.assertEqual(rec[-1]["url"], "http://192.0.2.9:11434/api/tags")
        self.assertLessEqual(rec[-1]["timeout"], 8.0)
        blob = body.decode()
        for bad in ("Authorization", "sk-", "password", "digest"):
            self.assertNotIn(bad, blob)
        self.tmp.cleanup()

    def test_openai_list_keeps_the_key_on_the_server(self):
        hub = self._hub()
        key = "sk-test" + "Q" * 30
        rec = []
        hub.ai.http = self.tags_http(["gpt-4o-mini", "gpt-4o"], record=rec)
        hub.update_settings({"ai": {"provider": "openai", "openai_model": "gpt-4o-mini"}})
        code, body, _ = hub.handle("POST", "/api/nk/ai/key", "", json.dumps({"key": key}).encode(), False)
        self.assertEqual(code, 200)
        code, body, _ = hub.handle("POST", "/api/nk/ai/models", "", b"{}", False)
        r = json.loads(body)
        self.assertTrue(r["ok"], r)
        self.assertEqual([m["name"] for m in r["models"]], ["gpt-4o", "gpt-4o-mini"])
        self.assertTrue(r["current_installed"])
        self.assertEqual(rec[-1]["headers"]["Authorization"], "Bearer " + key)
        self.assertNotIn(key, body.decode())
        self.assertNotIn(key, json.dumps(hub.status_payload([])))
        self.tmp.cleanup()

    def test_dashboard_has_a_real_select_and_refresh(self):
        html = dashboard.DASHBOARD_HTML
        self.assertIn('id="mh_ai_ollama_pick"', html)
        self.assertIn('id="mh_ai_models_refresh"', html)
        self.assertIn("Other…", html)
        self.assertIn("nk11812AiModels", html)
        self.assertIn("/api/nk/ai/models", html)
        self.assertIn("Ollama not running at that address", html)
        self.assertIn("nk11812HookSettingsOpen", html)
        self.assertIn("not installed", html)
        # the typed box is still there for Other… / fallback, but the datalist is no longer the way to pick an Ollama model
        self.assertIn('id="mh_ai_ollama_model"', html)




if __name__ == "__main__":
    unittest.main()
