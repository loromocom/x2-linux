#!/bin/sh
# Tests of install.sh, on any machine: a made-up tablet (X2_ROOT) and stand-ins
# for sudo, apk, df, id, uname and the two setup scripts. Changes nothing.
#     sh install/test-install.sh [shell]        (default: sh)
set -u
SH=${1:-sh}
SRC=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
n=0; failed=0

fresh() {       # a fresh made-up tablet and a repository with stand-in scripts
    rm -rf "${W:?}"/*
    mkdir -p "$W/root/proc/device-tree" "$W/root/etc" "$W/root/lib/modules/6.18.0" \
        "$W/root/usr/share/zoneinfo/Europe" "$W/bin" "$W/home" "$W/repo"
    printf 'google,coachz\0qcom,sc7180\0' > "$W/root/proc/device-tree/compatible"
    printf 'ID="nura"\nVERSION_ID="v26.12"\n' > "$W/root/etc/os-release"
    echo 'user:x:10000:10000::/home/user:/bin/ash' > "$W/root/etc/passwd"
    : > "$W/root/usr/share/zoneinfo/Europe/Berlin"
    cp "$SRC/install.sh" "$W/repo/"
    for d in appmenu battery camera fingerprint hibernate idle labwc launch-notify look mdview \
            nightlight panel quick settings squeekboard vnc install; do mkdir "$W/repo/$d"; done
    : > "$W/repo/install/built.sh"
    printf '%s\n' '#!/bin/sh' 'echo "sudo $*" >> "$W/calls"' '[ "$1" = apk ] && [ -e "$W/no-network" ] && exit 1' 'exit 0' > "$W/bin/sudo"
    printf '%s\n' '#!/bin/sh' 'echo "Filesystem 1024-blocks Used Available Capacity Mounted"' 'echo "x $(($(cat "$W/total") * 1048576)) 1 $(($(cat "$W/free") * 1048576)) 1% /"' > "$W/bin/df"
    printf '%s\n' '#!/bin/sh' 'case "$1" in -u) cat "$W/uid" ;; *) echo user ;; esac' > "$W/bin/id"
    printf '%s\n' '#!/bin/sh' 'echo 6.18.0' > "$W/bin/uname"
    printf '%s\n' '#!/bin/sh' 'echo 253:0' > "$W/bin/mountpoint"
    dev="$W/root/sys/dev/block/253:0"; mkdir -p "$dev/dm"      # encrypted, 57 GB
    echo root > "$dev/dm/name"; echo CRYPT-LUKS2-0-root > "$dev/dm/uuid"
    echo $((57 * 2097152)) > "$dev/size"; echo DEVNAME=dm-0 > "$dev/uevent"
    echo 40 > "$W/free"; echo 56 > "$W/total"; echo 10000 > "$W/uid"
    for s in hardware lxqt; do
        printf '%s\n' 'set -eu' 'echo "== 1. first"' \
            "echo \"$s hib=\$X2_HIBERNATE ts=\$X2_TAILSCALE agent=\$X2_AGENT tz=\${TIMEZONE-none}\" >> \"\$W/calls\"" \
            'echo "== 2. second (skip with X2_TWO=0)"' "[ ! -e \"\$W/fail-$s\" ] || false" \
            "[ ! -e \"\$W/soft-$s\" ] || echo \"   the $s thing was NOT built (see above)\" >&2" > "$W/repo/setup-$s.sh"
    done
    chmod +x "$W"/bin/*
    : > "$W/calls"
}
go() {          # answers, then arguments; the output goes to $W/out, the exit code to $rc
    a=$1; shift
    rc=0
    printf "$a" | env -u TIMEZONE -u DBUS_SESSION_BUS_ADDRESS W="$W" X2_ROOT="$W/root" HOME="$W/home" \
        PATH="$W/bin:/usr/bin:/bin" $EXTRA "$SH" "$W/repo/install.sh" "$@" > "$W/out" 2>&1 || rc=$?
}
t() {           # what is tested, then a command that must be true
    n=$((n + 1)); what=$1; shift
    if "$@"; then echo "ok $n $what"; else echo "NOT ok $n $what"; failed=1; sed 's/^/    | /' "$W/out"; fi
}
out()   { grep -q -- "$1" "$W/out"; }
calls() { grep -q -- "$1" "$W/calls"; }
quiet() { [ ! -s "$W/calls" ] && [ ! -e "$W/home/x2-setup" ]; }
EXTRA=

fresh; go '' check
t "check: a ready tablet"                          [ "$rc" = 0 ]
t "check: changes nothing"                         quiet
t "check: the optional parts are off when fresh"   out "hibernation no, Tailscale no, account 'agent' no"

fresh; : > "$W/root/swapfile"; echo 'agent:x:1::/:/bin/ash' >> "$W/root/etc/passwd"; go '' check
t "a part that is there stays by default"          out "hibernation yes, Tailscale no, account 'agent' yes"

fresh; printf 'google,lazor\0' > "$W/root/proc/device-tree/compatible"; go '\n\n\n\n\n'
t "another model: refused"                         [ "$rc" = 1 ]
t "another model: nothing done"                    quiet
EXTRA="X2_ANY_DEVICE=1"; go '' check; EXTRA=
t "another model: X2_ANY_DEVICE goes on"           [ "$rc" = 0 ]

fresh; echo 'VERSION_ID=v27.06' > "$W/root/etc/os-release"; go '' check
t "another release: refused"                       [ "$rc" = 1 ]
fresh; echo 0 > "$W/uid"; go '' check
t "root: refused"                                  [ "$rc" = 1 ]
fresh; rmdir "$W/root/lib/modules/6.18.0"; go '' check
t "kernel updated, not restarted: refused"         [ "$rc" = 1 ]
fresh; rmdir "$W/repo/camera"; go '' check
t "half a repository: refused"                     [ "$rc" = 1 ]
fresh; echo 12 > "$W/free"; go '' check
t "12 GB free are enough without hibernation"      [ "$rc" = 0 ]
EXTRA="X2_HIBERNATE=1"; go '' check; EXTRA=
t "and not with it"                                [ "$rc" = 1 ]
t "a full disk is not taken for one that did not grow"  [ "$(grep -c resize2fs "$W/out")" = 0 ]

fresh; rm -r "$dev/dm"; echo DEVNAME=sdb3 > "$dev/uevent"; echo $((29 * 2097152)) > "$dev/size"
echo 0 > "$W/free"; echo 1 > "$W/total"; go '' check
t "file system smaller than its partition: refused" [ "$rc" = 1 ]
t "and the way out is named"                       out "sudo resize2fs /dev/sdb3"

fresh; rm -r "$dev/dm"; go '\n\n\n\n'
t "not encrypted: hibernation not asked, left out" calls "hardware hib=0 ts=0 agent=0"
EXTRA="X2_HIBERNATE=1 X2_YES=1"; : > "$W/calls"; go ''; EXTRA=
t "not encrypted: left out also when asked for"    calls "hardware hib=0 ts=0 agent=0"

fresh; go '\n\n\n\n\n'
t "defaults: installs"                             [ "$rc" = 0 ]
t "defaults reach the scripts"                     calls "hardware hib=0 ts=0 agent=0 tz=none"
t "the desktop first, then the hardware"           [ "$(grep -o -E '^(hardware|lxqt)' "$W/calls" | tr '\n' ' ')" = "lxqt hardware " ]
t "/usr/local/sbin is there before the scripts"    [ "$(grep -n -m1 'mkdir -p /usr/local/bin /usr/local/sbin' "$W/calls" | cut -d: -f1)" -lt "$(grep -n -m1 hib= "$W/calls" | cut -d: -f1)" ]
t "nothing reported as failed"                     [ "$(grep -c 'did not work' "$W/out")" = 0 ]

fresh; go 'y\nn\nyes\nNowhere/Land\n../../etc/passwd\nEurope/Berlin\n\n'
t "answers reach both scripts"                     [ "$(grep -c 'hib=1 ts=0 agent=1 tz=Europe/Berlin' "$W/calls")" = 2 ]
t "a wrong time zone is asked for again"           out "no time zone 'Nowhere/Land'"

fresh; go '\n\n\n\nn\n'
t "no at the last question: nothing done"          quiet
fresh; go '\n'
t "input ends early: stops, nothing done"          quiet
t "input ends early: exit 1"                       [ "$rc" = 1 ]

fresh; EXTRA="X2_YES=1 X2_TAILSCALE=1"; go ''; EXTRA=
t "X2_YES with a switch"                           calls "lxqt hib=0 ts=1 agent=0"

fresh; : > "$W/no-network"; EXTRA="X2_YES=1"; go ''; EXTRA=
t "no network: exit 1"                             [ "$rc" = 1 ]
t "no network: no script is run"                   [ "$(grep -c hib= "$W/calls")" = 0 ]

fresh; : > "$W/fail-lxqt"; EXTRA="X2_YES=1"; go ''; EXTRA=
t "a script fails: exit 1"                         [ "$rc" = 1 ]
t "a script fails: the step is named"              out "^    == 2. second (skip with X2_TWO=0)"
t "a script fails: the next is not run"            [ "$(grep -c '^hardware' "$W/calls")" = 0 ]

fresh; : > "$W/soft-hardware"; : > "$W/soft-lxqt"; EXTRA="X2_YES=1"; go ''; EXTRA=
t "a part not built: goes on"                      [ "$rc" = 0 ]
t "a part not built: listed at the end"            [ "$(grep -c '^  - the .* thing was NOT built' "$W/out")" = 2 ]

fresh; echo 'echo "   Manrope not installed (download failed, or the file has changed upstream)" >&2' >> "$W/repo/setup-lxqt.sh"
EXTRA="X2_YES=1"; go ''; EXTRA=
t "a font not fetched: listed at the end"          out "^  - Manrope not installed"

echo
if [ "$failed" = 0 ]; then echo "all $n passed"; else echo "some FAILED"; exit 1; fi
