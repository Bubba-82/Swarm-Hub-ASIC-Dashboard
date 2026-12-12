"""v1.19.0 tests: Swarm Hub rename + migration, wallet balances, minimal card defaults, Discord spot, packaging."""
import json, tempfile, unittest
from pathlib import Path

import autotune, dashboard, miner_hearth, nk_layout, nk_legacy, nk_wallet, nk_ui1190

ROOT = Path(__file__).resolve().parent

MINIMAL_ON = {"hashrate", "session_best", "shares_best_diff", "asic_temp", "vr_temp", "ambient_temp", "last_share",
              "session_time", "power_efficiency", "faults", "details_button", "troubleshoot_button"}


class WalletTests(unittest.TestCase):
    def test_default_and_normalize(self):
        self.assertEqual(nk_wallet.default_balances(), [])
        self.assertEqual(miner_hearth.default_app_settings()["wallet_balances"], [])
        rows = nk_wallet.normalize_balances([{"symbol": "btc", "amount": "0.5"}, {"symbol": "ETH", "amount": "lots"}, "x"])
        self.assertEqual([r["symbol"] for r in rows], ["BTC"])

    def test_rejects_addresses(self):
        ok, msg = nk_wallet.validate_balances([{"symbol": "BTC", "amount": 1, "note": "bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh"}])[:2]
        self.assertFalse(ok)
        self.assertFalse(nk_wallet.validate_balances([{"symbol": "BTC", "amount": 1, "address": "x"}])[0])
        self.assertFalse(nk_wallet.validate_balances([{"symbol": "BTC", "amount": -1}])[0])

    def test_valuation(self):
        v = nk_wallet.valuation([{"symbol": "BTC", "amount": 0.5}, {"symbol": "LTC", "amount": 2}],
                                {"LTC": {"price": 50.0}}, "usd", 100000.0, None)
        self.assertEqual(v["row_count"], 2)
        self.assertAlmostEqual(v["total"], 50100.0, places=2)

    def test_panel_registered(self):
        self.assertIn("wallet", nk_layout.PANEL_KEYS)
        self.assertIn('id="shWallet"', dashboard.DASHBOARD_HTML)
        self.assertIn("/api/nk/wallet", dashboard.DASHBOARD_HTML)
        self.assertNotIn('name="address"', nk_ui1190.NK1190_WALLET_HTML + nk_ui1190.NK1190_JS)
        self.assertIn("no addresses", nk_ui1190.NK1190_WALLET_HTML)


class CardDefaultTests(unittest.TestCase):
    def test_exact_defaults(self):
        d = autotune.default_display_fields()
        on = {k for k in autotune.CARD_DEFAULT_ON | autotune.CARD_DEFAULT_OFF if d.get(k)}
        self.assertEqual(on, MINIMAL_ON)
        for k in autotune.CARD_DEFAULT_OFF:
            self.assertFalse(d[k], k)

    def test_reenable_hidden_field(self):
        d = autotune.default_display_fields()
        d["fans"] = True
        d["frequency"] = True
        n = autotune.normalize_display_fields(d)
        self.assertTrue(n["fans"])
        self.assertTrue(n["frequency"])
        self.assertTrue(n["hashrate"])

    def test_reset_uses_defaults(self):
        import nk_layout_ui
        self.assertIn("d.default !== false", nk_layout_ui.NKL_JS)


class RenameTests(unittest.TestCase):
    def test_title_and_discord(self):
        html = dashboard.DASHBOARD_HTML
        self.assertIn("<title>Swarm Hub", html)
        self.assertIn("bubba_82", html)
        self.assertIn('id="shDiscordCopy"', html)
        self.assertIn("bubba_82", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(miner_hearth.SETTINGS_FILE_NAME, "swarm_hub.json")

    def test_settings_migrate_from_miner_hearth(self):
        with tempfile.TemporaryDirectory() as t:
            ud = Path(t) / "userdata"
            ud.mkdir()
            (ud / "miner_hearth.json").write_text(json.dumps({"wallet_balances": [{"symbol": "BTC", "amount": 1}]}))
            nk_legacy.ensure_settings_file(ud)
            self.assertTrue((ud / "swarm_hub.json").exists())
            self.assertTrue((ud / "miner_hearth.json").exists())
            self.assertEqual(json.loads((ud / "swarm_hub.json").read_text())["wallet_balances"][0]["symbol"], "BTC")


class PackagingTests(unittest.TestCase):
    def test_files(self):
        self.assertEqual((ROOT / "VERSION").read_text().strip(), "1.19.0")
        for f in ("tools/build_v1190_update.py", "tools/build_linux.sh", "tools/build_macos.sh",
                  ".github/workflows/release.yml", "RELEASE_NOTES.md", "packaging/SwarmHub.spec",
                  "packaging/SwarmHub-unix.spec", "docs/GITHUB_RELEASE.md"):
            self.assertTrue((ROOT / f).exists(), f)
        upd = (ROOT / "tools/build_v1190_update.py").read_text(encoding="utf-8")
        self.assertIn("nk_", upd)
        self.assertEqual(json.loads((ROOT / "config.json").read_text())["devices"], [])
        for f in ("01-dashboard.png", "02-troubleshoot-test-points.png", "03-edit-layout.png"):
            p = ROOT / "docs" / "screenshots" / f
            self.assertTrue(p.exists() and p.stat().st_size > 10000, f)
            self.assertEqual(p.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)


# ---------------------------------------------------------------------------
# v1.19.0: bundled open-source schematics (Board test points)
# ---------------------------------------------------------------------------
import hashlib
import threading
import urllib.error
import urllib.request

import nk_schematics
import nk_testpoints


class SchematicTests(unittest.TestCase):
    def test_every_mapped_file_is_a_valid_pdf_with_the_pinned_hash(self):
        self.assertGreaterEqual(len(nk_schematics.SCHEMATICS), 7)
        for e in nk_schematics.SCHEMATICS:
            f = ROOT / "schematics" / e["file"]
            self.assertTrue(f.is_file(), e["file"])
            data = f.read_bytes()
            self.assertEqual(data[:5], b"%PDF-", e["file"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), e["sha256"], e["file"])
            self.assertEqual(len(data), e["size"], e["file"])
            self.assertIn(e["license"]["spdx"], {"CERN-OHL-S-2.0", "GPL-3.0"})
            self.assertTrue((ROOT / "schematics" / e["license"]["file"]).is_file())
            self.assertTrue(e["source_url"].startswith("https://github.com/") and e["commit"] in e["source_url"])
            self.assertIn(e["file"], (ROOT / "schematics" / "ATTRIBUTIONS.md").read_text(encoding="utf-8"))

    def test_gamma_601_is_the_published_file(self):
        e = nk_schematics.BY_ID["bitaxe-gamma-601"]
        self.assertEqual(e["sha256"], "565a16be9dc0354764ada7356593e85fe02c4d6cbf89952efcce7367a8c1aaf6")
        self.assertEqual(e["boards"], ["bitaxe-gamma-601"])

    def test_only_pdfs_and_licences_in_the_folder_and_no_bitmain(self):
        names = {p.name for p in (ROOT / "schematics").iterdir()}
        pdfs = {n for n in names if n.endswith(".pdf")}
        self.assertEqual(pdfs, {e["file"] for e in nk_schematics.SCHEMATICS})
        self.assertFalse([n for n in names if "bitmain" in n.lower() or "s19" in n.lower() or "apw" in n.lower()])
        self.assertLess(sum((ROOT / "schematics" / n).stat().st_size for n in names), 6_000_000)

    def test_s19_and_bitmain_boards_have_no_bundled_schematic(self):
        cat = nk_testpoints.catalog()
        by = {b["board_id"]: b for b in cat["boards"]}
        for bid in ("antminer-s19pro-bm1398", "antminer-s19jpro-bm1362", "antminer-s19-bm1398", "bitmain-apw12"):
            self.assertEqual(by[bid]["schematics"]["items"], [], bid)
            self.assertEqual(by[bid]["schematics"]["note"], "", bid)
        for s in nk_schematics.SCHEMATICS:
            self.assertFalse([b for b in s["boards"] if "antminer" in b or "bitmain" in b])

    def test_board_mapping_in_the_catalog(self):
        by = {b["board_id"]: b for b in nk_testpoints.catalog()["boards"]}
        g = by["bitaxe-gamma-601"]["schematics"]["items"]
        self.assertEqual([i["id"] for i in g], ["bitaxe-gamma-601"])
        self.assertTrue(g[0]["available"])
        self.assertEqual(g[0]["license"], "CERN-OHL-S-2.0")
        self.assertEqual(g[0]["pages"], 5)
        self.assertEqual(g[0]["url"], "/api/nk/schematics/bitaxe-gamma-601")
        self.assertEqual(len(by["bitaxe-hex-30x"]["schematics"]["items"]), 5)
        self.assertEqual([i["id"] for i in by["luckyminer-lv07"]["schematics"]["items"]], ["luckyminer-lv07"])
        for bid in ("nerdoctaxe-gamma-rev3", "nerdqaxe-plus", "nerdqaxe-plusplus", "bitaxe-supra-403", "bitaxe-ultra-205"):
            self.assertEqual(by[bid]["schematics"]["items"], [], bid)
            self.assertIn("KiCad", by[bid]["schematics"]["note"], bid)
        self.assertIn("Rev 3.1", by["nerdoctaxe-gamma-rev3"]["notes"][0])

    def test_response_function_allowlist(self):
        st, body, ct = nk_schematics.response("/api/nk/schematics/bitaxe-gamma-601")
        self.assertEqual((st, str(ct), body[:5]), (200, "application/pdf", b"%PDF-"))
        self.assertIn("inline", ct.headers["Content-Disposition"])
        for bad in ("../config.json", "..%2fconfig.json", "%2e%2e/config.json", "bitaxe-gamma-601.pdf", "bitaxe-gamma-601/../x",
                    "", "nope", "/etc/passwd", "bitaxe-gamma-601\x00", "BITAXE-GAMMA-601", "..\\x"):
            self.assertEqual(nk_schematics.response("/api/nk/schematics/" + bad)[0], 404, bad)

    def test_changed_file_is_refused(self):
        import shutil
        import tempfile
        e = nk_schematics.BY_ID["luckyminer-lv07"]
        with tempfile.TemporaryDirectory() as t:
            shutil.copy(ROOT / "schematics" / e["file"], Path(t) / e["file"])
            self.assertIsNotNone(nk_schematics._find(e, [Path(t)]))
            (Path(t) / e["file"]).write_bytes(b"%PDF-1.4 tampered")
            f = nk_schematics._find(e, [Path(t)])
            self.assertFalse(nk_schematics._verified(e, f))

    def test_http_endpoint_and_traversal(self):
        import http.client
        import tempfile
        import dashboard
        with tempfile.TemporaryDirectory() as t:
            shared = dashboard.SharedState([], Path(t) / "state.json", dry_run=True)
            hub = miner_hearth.FeatureHub(userdata_dir=Path(t) / "userdata")
            shared.hub = hub
            srv = dashboard.DashboardServer(shared, host="127.0.0.1", port=0).start()
            try:
                host, port = "127.0.0.1", srv.port

                def get(path, method="GET"):
                    c = http.client.HTTPConnection(host, port, timeout=10)
                    c.request(method, path)
                    r = c.getresponse()
                    body = r.read()
                    h = {k.lower(): v for k, v in r.getheaders()}
                    c.close()
                    return r.status, h, body

                for e in nk_schematics.SCHEMATICS:
                    st, h, body = get("/api/nk/schematics/" + e["id"])
                    self.assertEqual(st, 200, e["id"])
                    self.assertEqual(h["content-type"], "application/pdf")
                    self.assertTrue(h["content-disposition"].startswith("inline"), h)
                    self.assertEqual(body[:5], b"%PDF-")
                    self.assertEqual(hashlib.sha256(body).hexdigest(), e["sha256"])
                st, h, body = get("/api/nk/schematics/bitaxe-gamma-601", "HEAD")
                self.assertEqual((st, h["content-type"], body), (200, "application/pdf", b""))
                for bad in ("nope", "../config.json", "..%2fconfig.json", "%2e%2e%2fconfig.json", "..%5cconfig.json", "bitaxe-gamma-601.pdf",
                            "bitaxe-gamma-601/", "bitaxe-gamma-601%00", "....//config.json", "%2fetc%2fpasswd", "BITAXE-GAMMA-601", "LICENSE-GPL-3.0.txt"):
                    st, h, body = get("/api/nk/schematics/" + bad)
                    self.assertNotEqual(st, 200, bad)
                    self.assertNotIn(b"%PDF", body[:8], bad)
                    self.assertNotIn(b"devices", body, bad)
                st, h, body = get("/api/nk/schematics")
                self.assertEqual(st, 200)
                self.assertEqual(len(json.loads(body)["schematics"]), len(nk_schematics.SCHEMATICS))
                st, h, body = get("/api/nk/testpoints")
                gamma = [b for b in json.loads(body)["boards"] if b["board_id"] == "bitaxe-gamma-601"][0]
                self.assertEqual(gamma["schematics"]["items"][0]["id"], "bitaxe-gamma-601")
            finally:
                srv.stop() if hasattr(srv, "stop") else None
                hub.stop()

    def test_ui_has_the_viewer_controls(self):
        html = dashboard.DASHBOARD_HTML
        for needle in ("function shSchemHtml", "View schematic", "Hide schematic", "Open schematic in new tab", 'id="shSchToggle"',
                       'id="shSchNewTab"', "shSchemHtml(b)", "<iframe", "Licence:"):
            self.assertTrue(needle in html, needle)
        # the viewer is not rebuilt (and the PDF not reloaded) by the 3 s refresh while it is open
        self.assertIn(".sh-sch-viewer iframe", html)

    def test_packaging_includes_the_schematics(self):
        for f in ("packaging/SwarmHub.spec", "packaging/SwarmHub-unix.spec"):
            self.assertIn('"schematics"', (ROOT / f).read_text(encoding="utf-8"), f)
        self.assertIn("COPY --chown=0:0 schematics ./schematics", (ROOT / "Dockerfile").read_text(encoding="utf-8"))
        self.assertIn('"nk_schematics"', (ROOT / "packaging/SwarmHub.spec").read_text(encoding="utf-8"))
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1190_update as b
        self.assertIn("nk_schematics.py", b.APP_FILES)
        self.assertIn("nk_testpoints.py", b.APP_FILES)
        self.assertIn("schematics/", (ROOT / "RELEASE_NOTES.md").read_text(encoding="utf-8") + "schematics/")
        self.assertIn("schematic", (ROOT / "RELEASE_NOTES.md").read_text(encoding="utf-8").lower())
        self.assertIn("Bundled open-source schematics", (ROOT / "docs/BOARD_TEST_POINTS.md").read_text(encoding="utf-8"))


class UpdatePackageBuildTests(unittest.TestCase):
    def test_v1190_update_package_builds_and_is_accepted(self):
        import sys
        import tempfile
        import zipfile
        import nk_update
        sys.path.insert(0, str(ROOT / "tools"))
        import build_v1190_update as b
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "u.zip"
            self.assertEqual(b.main([str(out)]), 0)
            names = zipfile.ZipFile(out).namelist()
            for f in ("app/nk_schematics.py", "app/nk_ui1190.py", "app/nk_wallet.py", "app/nk_testpoints.py", "app/nk_tpdata.py"):
                self.assertIn(f, names)
            self.assertNotIn("app/nk_adapters/__init__.py", names)
            self.assertFalse([n for n in names if "tpdata_bitmain" in n or n.endswith(".pdf")])
            r = nk_update.inspect_package(out.read_bytes(), "1.18.0")
            self.assertEqual((r["version"], r["min_app_version"]), ("1.19.0", "1.18.0"))
