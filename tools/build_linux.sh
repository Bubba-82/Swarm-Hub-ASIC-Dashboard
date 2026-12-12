#!/usr/bin/env bash
# Swarm Hub Linux packages: portable .tar.gz, .deb and .AppImage (x86_64 by default; run on an arm64 box for arm64).
#   tools/build_linux.sh [out_dir]          needs: python3 (3.9+), pip, dpkg-deb; AppImage also needs appimagetool
# The program is pure-standard-library Python; the PyInstaller one-folder build bundles its own Python.
set -euo pipefail
cd "$(dirname "$0")/.."
VER="$(cat VERSION)"
OUT="${1:-dist-release}"
ARCH="$(uname -m)"; DEBARCH="$( [ "$ARCH" = "aarch64" ] && echo arm64 || echo amd64 )"
mkdir -p "$OUT"
python3 -m pip install --quiet "pyinstaller==6.11.1"
python3 -m PyInstaller --noconfirm --clean --distpath build-linux/dist --workpath build-linux/work packaging/SwarmHub-unix.spec

# 1) portable .tar.gz
tar -C build-linux/dist -czf "$OUT/SwarmHub-v${VER}-linux-${ARCH}.tar.gz" swarm-hub

# 2) .deb (installs to /opt/swarm-hub, launcher /usr/bin/swarm-hub, desktop entry, optional systemd user unit)
D=build-linux/deb; rm -rf "$D"; mkdir -p "$D/DEBIAN" "$D/opt" "$D/usr/bin" "$D/usr/share/applications" "$D/usr/share/icons/hicolor/512x512/apps" "$D/usr/lib/systemd/user"
cp -a build-linux/dist/swarm-hub "$D/opt/swarm-hub"
ln -s /opt/swarm-hub/swarm-hub "$D/usr/bin/swarm-hub"
cp packaging/linux/swarm-hub.desktop "$D/usr/share/applications/"
cp packaging/miner_hearth_512.png "$D/usr/share/icons/hicolor/512x512/apps/swarm-hub.png"
cp packaging/linux/swarm-hub.service "$D/usr/lib/systemd/user/"
sed -e "s/@VERSION@/${VER}/" -e "s/@ARCH@/${DEBARCH}/" packaging/linux/control > "$D/DEBIAN/control"
dpkg-deb --root-owner-group --build "$D" "$OUT/swarm-hub_${VER}_${DEBARCH}.deb"

# 3) AppImage
if command -v appimagetool >/dev/null 2>&1; then
  A=build-linux/AppDir; rm -rf "$A"; mkdir -p "$A/usr"
  cp -a build-linux/dist/swarm-hub "$A/usr/swarm-hub"
  cp packaging/linux/swarm-hub.desktop "$A/"; cp packaging/miner_hearth_512.png "$A/swarm-hub.png"
  printf '#!/bin/sh\nexec "$(dirname "$(readlink -f "$0")")/usr/swarm-hub/swarm-hub" "$@"\n' > "$A/AppRun"; chmod +x "$A/AppRun"
  ARCH="$ARCH" appimagetool "$A" "$OUT/SwarmHub-v${VER}-${ARCH}.AppImage"
else
  echo "appimagetool not found: skipped the AppImage (the GitHub workflow downloads it)" >&2
fi
( cd "$OUT" && sha256sum SwarmHub-v${VER}-linux-* swarm-hub_${VER}_* SwarmHub-v${VER}-*.AppImage 2>/dev/null > SHA256SUMS-linux-${ARCH}.txt || true )
ls -l "$OUT"
