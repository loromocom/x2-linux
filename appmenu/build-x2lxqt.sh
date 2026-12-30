#!/bin/sh
# Builds the "x2lxqt" Qt theme plugin on the tablet and installs the one file
# /usr/lib/qt6/plugins/platformthemes/libqtx2lxqt.so. It is LXQt's theme
# plugin (lxqt-qtplugin) plus the hand-over of menu bars to D-Bus, which
# x2-appmenu shows from the title bar button. The packaged libqtlxqt.so is
# not touched. Run again after a Qt or LXQt upgrade.
#
# Usage: build-x2lxqt.sh            (run as the normal user; uses sudo)
#   X2LXQT_KEEP_BUILD_DEPS=1  leave the build packages installed
set -eu
VER=2.4.0
SHA=8c36b572613ccb0e35d39e87c044ac07e115c2de85bbdb646ffe4533af788a45
URL=https://github.com/lxqt/lxqt-qtplugin/releases/download/$VER/lxqt-qtplugin-$VER.tar.xz
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${XDG_CACHE_HOME:-$HOME/.cache}/x2lxqt
DEST=/usr/lib/qt6/plugins/platformthemes/libqtx2lxqt.so

# The build packages come off again however the build ends.
[ "${X2LXQT_KEEP_BUILD_DEPS:-0}" = 1 ] || trap 'sudo apk del .x2lxqt-build' EXIT
sudo apk add curl
sudo apk add -t .x2lxqt-build build-base cmake samurai qt6-qtbase-dev \
    qt6-qtbase-private-dev qt6-qttools-dev lxqt-build-tools libfm-qt-dev \
    libdbusmenu-lxqt-dev libqtxdg-dev

mkdir -p "$WORK"
cd "$WORK"
[ -f "lxqt-qtplugin-$VER.tar.xz" ] || curl -fsSL -o "lxqt-qtplugin-$VER.tar.xz" "$URL"
echo "$SHA  lxqt-qtplugin-$VER.tar.xz" | sha256sum -c -
rm -rf "lxqt-qtplugin-$VER" build
tar xJf "lxqt-qtplugin-$VER.tar.xz"
( cd "lxqt-qtplugin-$VER" && sh "$HERE/x2lxqt/edit.sh" )
cmake -S "lxqt-qtplugin-$VER" -B build -G Ninja -DCMAKE_BUILD_TYPE=Release >build.log 2>&1 || { tail -30 build.log; exit 1; }
cmake --build build >>build.log 2>&1 || { tail -40 build.log; exit 1; }
sudo install -m755 build/src/libqtx2lxqt.so "$DEST"
ls -l "$DEST"
sh "$HERE/../install/built.sh" note appmenu
