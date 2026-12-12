# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Linux and macOS (one folder; tools/build_linux.sh and tools/build_macos.sh wrap it).
# Build from the repo root:  pyinstaller --noconfirm packaging/SwarmHub-unix.spec
import glob
import os
import sys

ROOT = os.path.abspath(".")
PKG = os.path.join(ROOT, "packaging")
mods = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(ROOT, "nk_*.py")) if "bitmain" not in p)
a = Analysis(
    [os.path.join(PKG, "swarmhub_entry.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "config.json"), "."), (os.path.join(ROOT, "VERSION"), "."), (os.path.join(ROOT, "assets"), "assets"),
           (os.path.join(ROOT, "schematics"), "schematics")],
    hiddenimports=["autotune", "braiins_api", "dashboard", "scanner", "miner_hearth", "nk_adapters"] + mods
    + [f"nk_adapters.{os.path.splitext(os.path.basename(p))[0]}" for p in glob.glob(os.path.join(ROOT, "nk_adapters", "*.py")) if not p.endswith("__init__.py")],
    excludes=["tkinter", "unittest", "test", "mock_server", "nk_tpdata_bitmain"] + [os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(ROOT, "test_*.py"))],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="swarm-hub", console=True, upx=False,
          target_arch=os.environ.get("SH_TARGET_ARCH") or None)
coll = COLLECT(exe, a.binaries, a.datas, name="swarm-hub", upx=False)
if sys.platform == "darwin":
    app = BUNDLE(coll, name="Swarm Hub.app", icon=None, bundle_identifier="io.github.swarmhub",
                 info_plist={"CFBundleShortVersionString": open(os.path.join(ROOT, "VERSION")).read().strip(),
                             "CFBundleName": "Swarm Hub", "NSHighResolutionCapable": True})
