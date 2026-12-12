#!/usr/bin/env bash
# Swarm Hub for macOS: "Swarm Hub.app" in a .dmg. Run on a Mac (or the GitHub macos-latest / macos-13 runners).
#   tools/build_macos.sh [out_dir] [arm64|x86_64]      default: this Mac's architecture
# Unsigned build: on first open, right-click the app > Open (Gatekeeper). Signing / notarization needs Mark's
# Apple Developer ID and is not done here.
set -euo pipefail
cd "$(dirname "$0")/.."
VER="$(cat VERSION)"; OUT="${1:-dist-release}"; ARCH="${2:-$(uname -m)}"
mkdir -p "$OUT"
python3 -m pip install --quiet "pyinstaller==6.11.1"
SH_TARGET_ARCH="$ARCH" python3 -m PyInstaller --noconfirm --clean --distpath build-macos/dist --workpath build-macos/work packaging/SwarmHub-unix.spec
STAGE=build-macos/dmg; rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -R "build-macos/dist/Swarm Hub.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Swarm Hub ${VER}" -srcfolder "$STAGE" -ov -format UDZO "$OUT/SwarmHub-v${VER}-macos-${ARCH}.dmg"
( cd "$OUT" && shasum -a 256 "SwarmHub-v${VER}-macos-${ARCH}.dmg" > "SHA256SUMS-macos-${ARCH}.txt" )
