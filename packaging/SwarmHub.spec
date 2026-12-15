# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for SwarmHub.exe (one file, no console window). Was MinerDashboard.exe up to v1.7.
# Build from the miner-autotune folder:  build-exe.bat   (or: pyinstaller --noconfirm packaging\SwarmHub.spec)
import os
import re

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
PKG = os.path.join(ROOT, "packaging")

# v1.18.1.9: Bitmain-guide-derived test-point values are link-only unless nk_tpconfig.BITMAIN_VALUES is True AND the separate overlay module exists.
# Link-only builds exclude the overlay module even if a copy is lying around in the source folder.
_tpcfg = open(os.path.join(ROOT, "nk_tpconfig.py"), encoding="utf8").read()
BITMAIN_VALUES = re.search(r"^BITMAIN_VALUES\s*=\s*True\b", _tpcfg, re.M) is not None
TP_BITMAIN_EXCLUDE = [] if BITMAIN_VALUES else ["nk_tpdata_bitmain"]
TP_BITMAIN_IMPORT = ["nk_tpdata_bitmain"] if (BITMAIN_VALUES and os.path.exists(os.path.join(ROOT, "nk_tpdata_bitmain.py"))) else []

a = Analysis(
    [os.path.join(ROOT, "miner_dashboard.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (os.path.join(ROOT, "VERSION"), "."),
        (os.path.join(ROOT, "config.json"), "."),
        (os.path.join(PKG, "miner_dashboard.ico"), "."),
        (os.path.join(ROOT, "assets", "dashboard-bg.jpg"), "assets"),
        (os.path.join(ROOT, "schematics"), "schematics"),  # v1.19.0: open-source board schematics (PDFs + licence texts)
    ],
    hiddenimports=["autotune", "braiins_api", "dashboard", "scanner", "miner_hearth", "nk_net", "nk_math", "nk_sounds", "nk_ui", "nk_ui19", "nk_coins", "nk_extras", "nk_faults", "nk_fault_codes", "nk_ui110", "nk_ui113", "nk_compat", "nk_adapters", "nk_adapters.base", "nk_adapters.axeos", "nk_adapters.braiins", "nk_adapters.apollo", "nk_adapters.avalon", "nk_adapters.vnish", "nk_adapters.luxos", "nk_adapters.bitmain", "nk_ui114", "nk_ui115", "nk_eventlog", "nk_ui1155", "nk_grace", "nk_poolfeed", "nk_update", "nk_ui116", "nk_pools", "nk_ui1162", "nk_proc", "nk_legacy", "nk_nodes", "nk_ui117", "nk_ui1171", "nk_poolstats", "nk_ui118", "nk_userstats", "nk_ui11811", "nk_tls", "nk_cacerts", "nk_ai", "nk_ui11812", "nk_ai_kb", "nk_verdicts", "nk_hostpc", "nk_ui11814", "nk_uimap", "nk_uimap_gen", "nk_aiextra", "nk_ui11816", "nk_ops", "nk_ui11817", "nk_facts", "nk_prices", "nk_ui11818", "nk_testpoints", "nk_tpconfig", "nk_tpdata", "nk_tpguides", "nk_ui11819", "nk_ui1190", "nk_repairkb", "nk_ui_repairkb", "nk_s19sensor", "nk_s19temp_tp", "nk_repairkb_more", "nk_repairkb_index", "nk_repairkb_revolve", "nk_wallet", "nk_schematics", "nk_layout", "nk_layout_ui", "nk_adapters.whatsminer", "nk_adapters.goldshell", "nk_adapters.elphapex", "nk_adapters.iceriver", "nk_adapters.sealminer", "nk_adapters.generic", "winsound", "webview.platforms.edgechromium", "webview.platforms.winforms"] + TP_BITMAIN_IMPORT,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "test", "pydoc_data", "mock_server", "test_autotune", "test_v113", "test_v114", "test_v1154", "test_v1155", "test_v1155_blocks", "test_v1155_chta", "test_v116", "test_v1161", "test_v1162", "test_v1163", "test_v117", "test_v1171", "test_v118", "test_v1181", "test_v11811", "test_v11812", "test_v11813", "test_v11814", "test_v11815", "test_v11816", "test_v11817", "test_v11817b", "test_v11818", "test_v11818b", "test_v11819", "test_v11819b", "test_v1190"] + TP_BITMAIN_EXCLUDE,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="SwarmHub",
    debug=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(PKG, "miner_dashboard.ico"),
    # macOS / Linux builds use the same spec (tools/build_*.sh); the icon is ignored where unsupported.
    version=os.path.join(PKG, "version_info.txt"),
)
