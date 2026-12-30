#!/bin/sh
# built.sh: were our own builds made from the sources as they are now?
#     sh install/built.sh check NAME    exit 0: yes; 1: not known, or a source has changed since
#     sh install/built.sh note NAME     notes it; the build scripts do so once they have installed
# NAME is labwc, panel, appmenu or quick. These four take minutes and gigabytes, so
# setup-lxqt.sh builds each once; this is how a later run of it (or of install.sh)
# finds that a patch has come since, and builds that one again.
# The notes: checksums in /usr/local/share/x2-builds (X2_BUILDS: another folder, for
# the test, install/test-built.sh). Tests beside the sources do not count.
set -eu
LC_ALL=C; export LC_ALL         # the same order of files everywhere
cd "$(dirname "$0")/.."
D=${X2_BUILDS:-/usr/local/share/x2-builds}
what=${1:-}; name=${2:-}
case "$name" in
    labwc)   set -- labwc/build-x2-labwc.sh labwc/*.patch labwc/*.h nightlight/*.[ch] ;;
    panel)   set -- panel/build-x2-panel.sh panel/edit.sh panel/*.patch ;;
    appmenu) set -- appmenu/build-x2lxqt.sh appmenu/x2lxqt/* ;;
    quick)   set -- quick/build-x2-quick.sh quick/*.[ch] ;;
    *)       what= ;;
esac
case "$what" in check|note) ;; *) echo "usage: built.sh check|note labwc|panel|appmenu|quick" >&2; exit 2 ;; esac

for f in "$@"; do
    [ -f "$f" ] || { echo "built.sh: $f is missing" >&2; exit 2; }
done
sum=$(for f in "$@"; do
          case "$f" in (*/test-*) continue ;; esac
          echo "$f"; cat "$f"
      done | if command -v sha256sum >/dev/null 2>&1; then sha256sum; else shasum -a 256; fi | cut -d' ' -f1)

if [ "$what" = check ]; then
    [ "$(cat "$D/$name" 2>/dev/null)" = "$sum" ]
else
    sudo mkdir -p "$D"
    echo "$sum" | sudo tee "$D/$name" >/dev/null
fi
