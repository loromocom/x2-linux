#!/bin/sh
# Tests of built.sh, on any machine, with a copy of the sources in a folder of its own
# and a stand-in for sudo. Changes nothing.
#     sh install/test-built.sh [shell]        (default: sh)
set -u
SH=${1:-sh}
SRC=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
n=0; failed=0
mkdir "$W/bin" "$W/repo"
printf '%s\n' '#!/bin/sh' 'exec "$@"' > "$W/bin/sudo"; chmod +x "$W/bin/sudo"
for d in labwc nightlight panel appmenu quick install; do cp -R "$SRC/$d" "$W/repo/"; done
b() { PATH="$W/bin:$PATH" X2_BUILDS="$W/notes" "$SH" "$W/repo/install/built.sh" "$@" 2>/dev/null; }
t() {           # what is tested, the exit code there should be, then built.sh's words
    n=$((n + 1)); what=$1; want=$2; shift 2; rc=0; b "$@" || rc=$?
    if [ "$rc" = "$want" ]; then echo "ok $n $what"; else echo "NOT ok $n $what (exit $rc)"; failed=1; fi
}
has() {         # what is tested, file, words in it
    n=$((n + 1)); if grep -qF -- "$3" "$SRC/$2"; then echo "ok $n $1"; else echo "NOT ok $n $1"; failed=1; fi
}

for name in labwc panel appmenu quick; do
    t "$name: not known at first"       1 check $name
    t "$name: noted"                    0 note $name
    t "$name: known then"               0 check $name
done
echo >> "$W/repo/labwc/edge-swipe.patch"
t "a changed patch"                     1 check labwc
t "the others are not touched by it"    0 check panel
b note labwc; echo >> "$W/repo/nightlight/x2-nightlight.c"
t "the night light belongs to labwc"    1 check labwc
b note labwc; echo > "$W/repo/labwc/one-more.patch"
t "a new patch"                         1 check labwc
b note labwc; mv "$W/repo/labwc/one-more.patch" "$W/repo/labwc/other-name.patch"
t "a patch under another name"          1 check labwc
echo >> "$W/repo/quick/test-x2-quick.c"
t "a changed test is no reason"         0 check quick
echo >> "$W/repo/quick/x2-quick.c"
t "the quick panel's window"            1 check quick
echo >> "$W/repo/panel/x2-shelf.py"
t "the panel's settings are not built"  0 check panel
rm "$W/repo/panel/edit.sh"
t "a source is missing"                 2 check panel
t "an unknown name"                     2 check nothing
t "no words"                            2

# Each build script notes its build, and setup-lxqt.sh asks before it leaves one out.
for p in labwc:labwc/build-x2-labwc.sh panel:panel/build-x2-panel.sh \
         appmenu:appmenu/build-x2lxqt.sh quick:quick/build-x2-quick.sh; do
    has "${p%%:*}: its build script notes it" "${p#*:}" "install/built.sh\" note ${p%%:*}"
    has "${p%%:*}: setup-lxqt.sh asks"        setup-lxqt.sh "! x2_built ${p%%:*}"
done

echo
if [ "$failed" = 0 ]; then echo "all $n passed"; else echo "some FAILED"; exit 1; fi
