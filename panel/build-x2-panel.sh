#!/bin/sh
# Builds lxqt-panel 2.4.0 with one fix (see panel/edit.sh: the context menu of
# a window in a group's list) and installs the one program file as
# /usr/local/bin/lxqt-panel. The session starts "lxqt-panel" by name and
# /usr/local/bin comes first in PATH, so this copy runs in place of the
# packaged /usr/bin/lxqt-panel, which stays untouched; the packaged plugins,
# translations and settings are used as they are.
#
# Back to the packaged panel:  sudo rm /usr/local/bin/lxqt-panel  (then log
# out and in). Do that, or run this script again, after an lxqt-panel upgrade:
# this copy does not follow upgrades.
#
# Usage: build-x2-panel.sh            (run as the normal user; uses sudo)
#   X2PANEL_KEEP_BUILD_DEPS=1  leave the build packages installed
set -eu
VER=2.4.0
SHA=23b9cda6e6ad47df61d2e813de2fced52597fd547de120d2eae8df5db4573702
URL=https://github.com/lxqt/lxqt-panel/releases/download/$VER/lxqt-panel-$VER.tar.xz
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${XDG_CACHE_HOME:-$HOME/.cache}/x2-panel
DEST=/usr/local/bin/lxqt-panel

inst=$(apk list -I lxqt-panel 2>/dev/null | cut -d' ' -f1)
case "$inst" in
    lxqt-panel-$VER-*) ;;
    *) echo "installed panel is '$inst', this fix is for $VER: not building" >&2; exit 1 ;;
esac

# The build packages come off again however the build ends.
[ "${X2PANEL_KEEP_BUILD_DEPS:-0}" = 1 ] || trap 'sudo apk del .x2-panel-build' EXIT
sudo apk add curl
# The package's own build list (Alpine community/lxqt-panel), plus a compiler.
sudo apk add -t .x2-panel-build build-base cmake samurai perl lxqt-build-tools \
    qt6-qtbase-dev qt6-qtbase-private-dev qt6-qttools-dev \
    kguiaddons-dev kwindowsystem-dev layer-shell-qt-dev libdbusmenu-lxqt-dev \
    liblxqt-dev libsoundio-dev libstatgrab-dev libsysstat-dev libxrender-dev \
    libxtst-dev lm-sensors-dev lxqt-globalkeys-dev menu-cache-dev \
    pulseaudio-dev solid-dev xcb-util-dev xcb-util-image-dev

mkdir -p "$WORK"
cd "$WORK"
[ -f "lxqt-panel-$VER.tar.xz" ] || curl -fsSL -o "lxqt-panel-$VER.tar.xz" "$URL"
echo "$SHA  lxqt-panel-$VER.tar.xz" | sha256sum -c -
rm -rf "lxqt-panel-$VER" build
tar xJf "lxqt-panel-$VER.tar.xz"
( cd "lxqt-panel-$VER" && sh "$HERE/edit.sh" )
cmake -S "lxqt-panel-$VER" -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib -DBUILD_SHARED_LIBS=True \
    >build.log 2>&1 || { tail -30 build.log; exit 1; }
# -k 0: on a failure go on and list every error, not only the first.
cmake --build build --target lxqt-panel -- -k 0 >>build.log 2>&1 || {
    grep -E "error:|FAILED" build.log | cut -c1-300 | head -40; exit 1; }
sudo install -m755 build/panel/lxqt-panel "$DEST"
ls -l "$DEST"
