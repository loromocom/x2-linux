#!/bin/sh
# Builds x2-quick, the window of the quick panel (quick/README.md), and installs it
# as /usr/local/bin/x2-quick. Installs what it needs to run: gtk4-layer-shell (137 KiB)
# and adwaita-icon-theme, whose outlines are its pictures (there already, but only
# because Xournal++ asks for it); the build packages (about 100, 600 MB) are taken off again at the end.
# Run by setup-lxqt.sh (step 8n), as the owner's account or as agent (sudo).
#   X2QUICK_NO_INSTALL=1       only builds: ~/.cache/x2-quick/x2-quick
#   X2QUICK_KEEP_BUILD_DEPS=1  leaves the build packages in place
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${XDG_CACHE_HOME:-$HOME/.cache}/x2-quick

[ "${X2QUICK_KEEP_BUILD_DEPS:-0}" = 1 ] || trap 'sudo apk del .x2-quick-build' EXIT
sudo apk add gtk4-layer-shell adwaita-icon-theme
sudo apk add -t .x2-quick-build build-base gtk4.0-dev gtk4-layer-shell-dev

mkdir -p "$WORK"
cd "$WORK"
# The unit test first: nothing is built if it fails.
cc -std=c11 -Wall -Wextra -o test-x2-quick "$HERE/test-x2-quick.c"
./test-x2-quick
# gtk4-layer-shell comes before GTK: it has to be loaded before libwayland-client.
cc -O2 -std=c11 -Wall -Wextra -o x2-quick "$HERE/x2-quick.c" \
    $(pkg-config --cflags --libs gtk4-layer-shell-0 gtk4)
ls -l "$WORK/x2-quick"
if [ "${X2QUICK_NO_INSTALL:-0}" = 1 ]; then echo "built, not installed"; exit 0; fi
sudo install -m755 x2-quick /usr/local/bin/x2-quick
ls -l /usr/local/bin/x2-quick
sh "$HERE/../install/built.sh" note quick
