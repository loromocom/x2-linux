#!/bin/sh
# Builds labwc 0.20.3 with ten changes (the first: labwc/touch-cancel.patch,
# a cancelled touch is taken off labwc's list of fingers, like a lifted one)
# and installs the one program file as /usr/local/bin/labwc. The packaged /usr/bin/labwc
# stays untouched. The session launcher (/usr/local/bin/startlxqt-labwc,
# step 2 of setup-lxqt.sh) starts this copy only while it runs and reports
# the same version as the packaged one; otherwise it starts the packaged one.
#
# Why: libinput cancels every finger on the screen when the pen comes into
# range (and a contact the screen reports as a palm). labwc 0.20.3 has no
# handler for that, keeps the finger for good, and from then on a touch on a
# title bar clicks where the pointer was, not where the finger is, until the
# next login (log.md, 17 Dec 2026).
#
# Second fix (labwc/touch-move.patch, 19 Dec 2026): a window that draws its own
# title bar (GTK 4: Software, Tablet settings) can be dragged by it with a
# finger. Such a window asks labwc to move it; labwc started a move only for
# the window a pointer press had noted, and a finger noted nothing.
#
# Third change (labwc/wlroots-ctm.patch with labwc/x2-ctm.h, 20 Dec 2026):
# night light. The built-in screen has no gamma table, which every night-light
# program needs, but it has a colour matrix (KMS CTM). wlroots 0.20.2 is built
# into this labwc (statically, as labwc's meson subproject) with a patch that
# gives gamma requests on that screen to the matrix; the system's wlroots
# package is not touched. Also built: /usr/local/bin/x2-nightlight
# (nightlight/x2-nightlight.c), the client that Tablet settings drives. The
# unit tests (labwc/test-x2-ctm.c, nightlight/test-x2-nightlight.c, and
# labwc/test-x2-fit.c, test-x2-edge.c and test-x2-hand.c for later changes) run before anything is built; the
# build stops if one fails. Design:
# docs/superpowers/specs/2026-12-19-night-light-design.md. X2_NO_CTM=1 in
# labwc's environment switches the matrix off without a rebuild.
#
# Fourth change (labwc/virtual-pointer.patch, 23 Dec 2026): the pointer of
# someone who looks on over VNC (x2-vnc) stays tied to the shared screen. labwc
# ties all pointers to their screens again at every change of the screens, by a
# name that such a pointer did not have; on a turned screen it then moved in the
# directions of the unturned one.
#
# Fifth change (labwc/window-fit.patch with labwc/x2-fit.h, 27 Dec 2026): windows
# that are not maximised stay on the screen when it is turned or gets another
# scale. labwc only saw to it that a window's middle was still on it. Now a window
# as wide (or high) as the screen is so again, any other keeps its size and its
# place in the free space, or shrinks if it does not fit, and turning back gives
# the size and place it had. Unit tests: labwc/test-x2-fit.c; with real windows, in
# a hidden desktop: labwc/test_x2_windows.py.
#
# Sixth change (labwc/edge-swipe.patch with labwc/x2-edge.h, 28 Dec 2026): swipes
# from the edges of the touchscreen. labwc holds back a finger that lands at the
# bottom edge or, in tablet mode, at a side until it is clear whether it is a
# swipe; a swipe never reaches the program under it (in Remmina it moved the
# mouse at the other end), anything else does, from its beginning. What a swipe
# does is x2-gestures' part (setup-hardware.sh step 9). And the panel and the
# on-screen keyboard can be seen over a fullscreen window: labwc hid their whole
# layer, so in tablet mode there was no way out of one. Unit tests:
# labwc/test-x2-edge.c.
#
# Seventh change (labwc/four-fingers.patch with labwc/x2-hand.h, 28 Dec 2026): four
# fingers on the touchscreen, pinched together or all one way. From the fourth
# on no program gets any of them. The first ones on a window are held back for a
# moment (60 ms one alone, 120 ms two or three), because a program that has had a
# touch cancelled may still think a mouse button is down (GTK 3). x2-gestures does
# the rest. Unit tests: labwc/test-x2-hand.c.
#
# Eighth change (labwc/dim-outside.patch, 28 Dec 2026): the screen around the
# launcher and around the window switcher is dimmed, and a click or tap there
# closes them without reaching the program underneath. The on-screen keyboard is
# left out. Tried with real windows, in a hidden desktop: labwc/test_x2_outside.py.
#
# Ninth change (labwc/touch-focus.patch, 28 Dec 2026): while a finger is on a
# program, the hidden pointer stays off all programs until it is moved, and a finger
# on the panel no longer brings a window to the front. A long press on a task in the
# panel often brought up the panel's own menu instead of the task's. Tried with a
# test touchscreen, in a hidden desktop: labwc/test_x2_touch.py.
#
# Tenth change (labwc/long-press.patch, 28 Dec 2026): long presses on the panel.
# labwc tells x2-gestures what a finger or the pen came down on: the panel, the
# on-screen keyboard or something else. x2-gestures went by the distance from the
# bottom edge, and took a panel above the keyboard for the keyboard: no long press
# there. And a finger that rests on the panel is held back until it is lifted or
# moves, so that after a long press lifting it is no click: in the list of windows
# over a button that click was on "Close". Same test.
#
# Back to the packaged labwc:  sudo rm /usr/local/bin/labwc  (then log out
# and in). After a labwc upgrade the launcher ignores this copy by itself;
# the fix then needs a new look (is it upstream? does the patch still fit?).
#
# Usage: build-x2-labwc.sh            (run as the normal user; uses sudo)
#   X2LABWC_KEEP_BUILD_DEPS=1  leave the build packages installed
#   X2LABWC_NO_INSTALL=1       build only; the program is left in the work folder,
#                              build/labwc, to be tried first
#   X2LABWC_TEST_TOUCH=1       also build/labwc-test-touch, the same with a
#                              touchscreen and a pen for a hidden desktop, moved by a pipe
#                              (labwc/test-touch.patch); it is never installed
set -eu
VER=0.20.3
SHA=1e70a5b74f149c5b47da76063dbdf967c44b2d7b6e94d3fdf65f70fc252f65c9
URL=https://github.com/labwc/labwc/archive/refs/tags/$VER.tar.gz
WLR_VER=0.20.2
# sha256 of the unpacked tar: the release page and Alpine's mirror compress
# the same archive differently (checked 20 Dec 2026, both copies).
WLR_TAR_SHA=29220f557bee55256fbc2315b628eb638c509696cc697c9a7c6b8eeaf062c2e4
WLR_URL=https://gitlab.freedesktop.org/wlroots/wlroots/-/releases/$WLR_VER/downloads/wlroots-$WLR_VER.tar.gz
WLR_URL2=https://distfiles.alpinelinux.org/distfiles/edge/wlroots-$WLR_VER.tar.gz
HERE=$(cd "$(dirname "$0")" && pwd)
NL=$HERE/../nightlight
WORK=${XDG_CACHE_HOME:-$HOME/.cache}/x2-labwc
DEST=/usr/local/bin/labwc

inst=$(apk list -I labwc 2>/dev/null | cut -d' ' -f1)
case "$inst" in
    labwc-$VER-*) ;;
    *) echo "installed labwc is '$inst', this fix is for $VER: not building" >&2; exit 1 ;;
esac

# The build packages come off again however the build ends.
[ "${X2LABWC_KEEP_BUILD_DEPS:-0}" = 1 ] || trap 'sudo apk del .x2-labwc-build' EXIT
sudo apk add curl
# The package's own build list (Alpine community/labwc), plus a compiler,
# but not wlroots0.20-dev: it cannot be installed on this system (it needs
# libseat-dev, which needs elogind-dev, which conflicts with systemd-dev).
# What wlroots0.20-dev itself depends on is installed here by name (all but
# libseat, whose header files are unpacked into the build folder below), and
# what building wlroots itself needs: glslang and hwdata.
sudo apk add -t .x2-labwc-build build-base meson cairo-dev glib-dev \
    libinput-dev libsfdo-dev librsvg-dev libxml2-dev pango-dev \
    wayland-protocols xwayland-dev glslang pc:hwdata \
    pc:egl pc:gbm pc:glesv2 pc:lcms2 pc:libdisplay-info pc:libdrm \
    pc:libliftoff pc:libudev pc:pixman-1 pc:vulkan pc:wayland-client \
    pc:wayland-server pc:xcb pc:xcb-composite pc:xcb-dri3 pc:xcb-ewmh \
    pc:xcb-icccm pc:xcb-present pc:xcb-render pc:xcb-renderutil pc:xcb-res \
    pc:xcb-shm pc:xcb-xfixes pc:xcb-xinput pc:xkbcommon

mkdir -p "$WORK"
cd "$WORK"
# The unit tests first: nothing is built if one fails.
cc -std=c11 -Wall -Wextra -Werror -o test-x2-ctm "$HERE/test-x2-ctm.c" -lm
./test-x2-ctm
cc -std=c11 -Wall -Wextra -Werror -o test-x2-fit "$HERE/test-x2-fit.c"
./test-x2-fit
cc -std=c11 -Wall -Wextra -Werror -o test-x2-edge "$HERE/test-x2-edge.c" -lm
./test-x2-edge
cc -std=c11 -Wall -Wextra -Werror -o test-x2-hand "$HERE/test-x2-hand.c" -lm
./test-x2-hand
cc -std=c11 -Wall -Wextra -Werror -I"$HERE" -o test-x2-nightlight "$NL/test-x2-nightlight.c" -lm
./test-x2-nightlight

[ -f "labwc-$VER.tar.gz" ] || curl -fsSL -o "labwc-$VER.tar.gz" "$URL"
echo "$SHA  labwc-$VER.tar.gz" | sha256sum -c -
if [ ! -f "wlroots-$WLR_VER.tar.gz" ]; then
    curl -fsSL -o "wlroots-$WLR_VER.tar.gz" "$WLR_URL" ||
        curl -fsSL -o "wlroots-$WLR_VER.tar.gz" "$WLR_URL2"
fi
got=$(gzip -dc "wlroots-$WLR_VER.tar.gz" | sha256sum | cut -d' ' -f1)
if [ "$got" != "$WLR_TAR_SHA" ]; then
    echo "wlroots-$WLR_VER.tar.gz is not the checked archive ($got): not building" >&2
    rm -f "wlroots-$WLR_VER.tar.gz"
    exit 1
fi
rm -rf "labwc-$VER" build nl
tar xzf "labwc-$VER.tar.gz"
patch -d "labwc-$VER" -p1 < "$HERE/touch-cancel.patch"
patch -d "labwc-$VER" -p1 < "$HERE/touch-move.patch"
patch -d "labwc-$VER" -p1 < "$HERE/virtual-pointer.patch"
cp "$HERE/x2-fit.h" "labwc-$VER/include/x2-fit.h"
patch -d "labwc-$VER" -p1 < "$HERE/window-fit.patch"
cp "$HERE/x2-edge.h" "labwc-$VER/include/x2-edge.h"
patch -d "labwc-$VER" -p1 < "$HERE/edge-swipe.patch"
cp "$HERE/x2-hand.h" "labwc-$VER/include/x2-hand.h"
patch -d "labwc-$VER" -p1 < "$HERE/four-fingers.patch"
patch -d "labwc-$VER" -p1 < "$HERE/dim-outside.patch"
patch -d "labwc-$VER" -p1 < "$HERE/touch-focus.patch"
patch -d "labwc-$VER" -p1 < "$HERE/long-press.patch"
# wlroots with the colour matrix patch, as labwc's subproject.
WLR="labwc-$VER/subprojects/wlroots"
tar xzf "wlroots-$WLR_VER.tar.gz" -C "labwc-$VER/subprojects"
mv "labwc-$VER/subprojects/wlroots-$WLR_VER" "$WLR"
cp "$HERE/x2-ctm.h" "$WLR/backend/drm/x2-ctm.h"
patch -d "$WLR" -p1 < "$HERE/wlroots-ctm.patch"
# Headers of libseat, from its package, into ./dev (see above).
rm -rf dev apks
mkdir -p dev apks
apk fetch -q -o apks libseat-dev
for a in apks/*.apk; do tar xzf "$a" -C dev 2>/dev/null; done
sed -i "s|^prefix=/usr|prefix=$WORK/dev/usr|" dev/usr/lib/pkgconfig/*.pc
sed -i '/^Requires.private: libelogind/d' dev/usr/lib/pkgconfig/libseat.pc
# The package's link names the library beside it; the library is the system's.
ln -sf /usr/lib/libseat.so.1 dev/usr/lib/libseat.so
export PKG_CONFIG_PATH="$WORK/dev/usr/lib/pkgconfig"
# Same paths as the package, so translations and the rest are found. Every
# library comes from the system, as in the package, but for wlroots, which
# is the patched subproject, linked in statically, with the packaged
# wlroots' features (backends, renderers, Xwayland, session).
meson setup build "labwc-$VER" --prefix=/usr --buildtype=release \
    --wrap-mode=nodownload --force-fallback-for=wlroots-0.20 \
    -Dman-pages=disabled -Dxwayland=enabled \
    -Dwlroots:examples=false -Dwlroots:werror=false \
    -Dwlroots:xwayland=enabled -Dwlroots:session=enabled \
    -Dwlroots:backends=drm,libinput,x11 -Dwlroots:renderers=gles2,vulkan \
    -Dwlroots:libliftoff=enabled -Dwlroots:color-management=enabled \
    >build.log 2>&1 || { tail -30 build.log; exit 1; }
meson compile -C build labwc >>build.log 2>&1 || {
    grep -E "error:|FAILED" build.log | cut -c1-300 | head -40; exit 1; }
# Same version and features as the packaged one, or it is not installed.
want=$(/usr/bin/labwc -v)
got=$(build/labwc -v)
if [ "$want" != "$got" ]; then
    echo "built: $got" >&2; echo "packaged: $want" >&2
    echo "they differ: not installed" >&2; exit 1
fi
if [ "${X2LABWC_TEST_TOUCH:-0}" = 1 ]; then
    cp build/labwc build/labwc.real
    patch -d "labwc-$VER" -p1 < "$HERE/test-touch.patch"
    meson compile -C build labwc >>build.log 2>&1 || {
        grep -E "error:|FAILED" build.log | cut -c1-300 | head -40; exit 1; }
    mv build/labwc build/labwc-test-touch
    mv build/labwc.real build/labwc
fi
if [ "${X2LABWC_NO_INSTALL:-0}" = 1 ]; then echo "built, not installed: $WORK/build/labwc"; exit 0; fi
# The night light's client, against the same protocol file.
mkdir -p nl
XML="$WLR/protocol/wlr-gamma-control-unstable-v1.xml"
wayland-scanner client-header "$XML" nl/wlr-gamma-control-unstable-v1-client-protocol.h
wayland-scanner private-code "$XML" nl/wlr-gamma-control-unstable-v1-protocol.c
cc -O2 -std=c11 -Wall -Wextra -Werror -Wno-format-truncation -Inl -I"$NL" \
    -o nl/x2-nightlight "$NL/x2-nightlight.c" nl/wlr-gamma-control-unstable-v1-protocol.c \
    $(pkg-config --cflags --libs wayland-client)
sudo install -m755 build/labwc "$DEST"
sudo install -m755 nl/x2-nightlight /usr/local/bin/x2-nightlight
ls -l "$DEST" /usr/local/bin/x2-nightlight
sh "$HERE/../install/built.sh" note labwc
