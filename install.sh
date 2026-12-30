#!/bin/sh
# install.sh: the whole setup on a fresh Nura v26.12 (console image) on an HP
# Chromebook x2 11 (google-coachz). Run ON THE TABLET as the normal user, from a
# copy of this repository, with the network up and the charger connected:
#
#     sh install.sh          ask, then install; safe to run again, and the way to bring a
#                            tablet set up earlier to the state of a newer copy
#     sh install.sh check    look only: is this tablet ready, what would be chosen
#
# It checks the tablet, asks about the parts not everybody wants, runs
# setup-lxqt.sh and then setup-hardware.sh, and says at the end what did not
# work. In that order: the desktop's packages bring some that the console image
# lacks and the hardware steps need (nftables). All the work is in those two; read them to know what is changed.
#
# Before it, by hand: developer mode and the install of Nura itself (README.md).
#
# Every step's own switch works here too, and is then not asked about:
#     X2_HIBERNATE=0 X2_TAILSCALE=1 X2_AGENT=0 TIMEZONE=Europe/Berlin sh install.sh
#     X2_FINGERPRINT=0, X2_CAMERA=0, ...  (grep "skip with" setup-*.sh)
#     X2_YES=1            ask nothing, take the defaults
#     X2_ANY_DEVICE=1     go on although the model or the release is another one
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=${X2_ROOT:-}       # only for the test (install/test-install.sh)
MODE_ARG=${1:-install}
RELEASE=v26.12
ME=$(id -un)

case "$MODE_ARG" in
    install|check) ;;
    *) sed -n '2,23s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac

bad=0
ok()   { echo "  ok    $*"; }
warn() { echo "  note  $*"; }
no()   { echo "  NO    $*"; bad=1; }

ask() {     # question, default (y or n): true for yes
    if [ "$MODE_ARG" = check ] || [ "${X2_YES:-0}" = 1 ]; then [ "$2" = y ]; return; fi
    while :; do
        if [ "$2" = y ]; then printf '%s [Y/n] ' "$1"; else printf '%s [y/N] ' "$1"; fi
        read -r answer || { echo; echo "No answer: nothing done." >&2; exit 1; }
        case "${answer:-$2}" in
            [Yy]*) return 0 ;;
            [Nn]*) return 1 ;;
        esac
    done
}

echo "== is this tablet ready?"
if [ "$(id -u)" = 0 ]; then
    no "this is root: run it as the normal user, it calls sudo itself"
else
    ok "user $ME"
fi
[ -n "$(command -v sudo)" ] || no "sudo is missing"

if tr '\0' '\n' < "$ROOT/proc/device-tree/compatible" 2>/dev/null | grep -q '^google,coachz'; then
    ok "HP Chromebook x2 11 (google-coachz)"
elif [ "${X2_ANY_DEVICE:-0}" = 1 ]; then
    warn "not a google-coachz; going on because of X2_ANY_DEVICE=1"
else
    no "not an HP Chromebook x2 11 (google-coachz): the fixes are for that model only"
fi

release=$(sed -n 's/^VERSION_ID="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' "$ROOT/etc/os-release" 2>/dev/null || true)
if [ "$release" = "$RELEASE" ]; then
    ok "Nura $release"
elif [ "${X2_ANY_DEVICE:-0}" = 1 ]; then
    warn "release '$release', written for $RELEASE; going on because of X2_ANY_DEVICE=1"
else
    no "release '$release': this is written for Nura $RELEASE"
fi

if [ -d "$ROOT/lib/modules/$(uname -r)" ]; then
    ok "kernel $(uname -r)"
else
    no "the running kernel is not the installed one: restart first"
fi

missing=
for f in setup-hardware.sh setup-lxqt.sh install/built.sh appmenu battery camera fingerprint hibernate idle labwc \
        launch-notify look mdview nightlight panel quick settings squeekboard vnc; do
    [ -e "$HERE/$f" ] || missing="$missing $f"
done
[ -z "$missing" ] || no "not beside this script (take the whole repository):$missing"

# The device the system is on, as the kernel numbers it (major:minor).
rootdev="$ROOT/sys/dev/block/$(mountpoint -d / 2>/dev/null || true)"
case "$(cat "$rootdev/dm/name" 2>/dev/null) $(cat "$rootdev/dm/uuid" 2>/dev/null)" in
    "root CRYPT-"*) encrypted=y ;;
    *) encrypted=n ;;
esac

# On a system that has a part already, "yes" is the default: X2_HIBERNATE=0
# takes hibernation out again, swap file and all.
hib=n; [ ! -e "$ROOT/swapfile" ] || hib=y
agent=n; ! grep -q '^agent:' "$ROOT/etc/passwd" 2>/dev/null || agent=y
tail=n; [ -z "$(command -v tailscale)" ] || tail=y

echo
echo "== what to install"
echo "Always: fixes for this hardware, battery and sleep settings, LXQt on labwc, the lock screen."
if [ "$encrypted" = n ]; then
    echo "Hibernation: left out. It writes the memory to the disk, and this system is not encrypted."
    X2_HIBERNATE=0
elif [ -z "${X2_HIBERNATE:-}" ]; then
    echo "Hibernation: saves the session to an 8 GB file and powers off, by itself after a"
    echo "day asleep or at 15%. Still in testing; it changes the start-up image."
    if ask "Hibernation?" $hib; then X2_HIBERNATE=1; else X2_HIBERNATE=0; fi
fi
if [ -z "${X2_TAILSCALE:-}" ]; then
    echo "Tailscale: reach the tablet from other networks. Needs an account there."
    if ask "Tailscale?" $tail; then X2_TAILSCALE=1; else X2_TAILSCALE=0; fi
fi
if [ -z "${X2_AGENT:-}" ]; then
    echo "An account named 'agent', for work on the tablet over SSH by somebody else or by"
    echo "a coding agent, kept out of your files. Not needed for using the tablet."
    if ask "The account 'agent'?" $agent; then X2_AGENT=1; else X2_AGENT=0; fi
fi
if [ -z "${TIMEZONE:-}" ] && [ "$MODE_ARG" = install ] && [ "${X2_YES:-0}" != 1 ]; then
    while :; do
        printf 'Time zone, as Area/City (Enter: leave it, or UTC on a fresh system): '
        read -r TIMEZONE || { echo; echo "No answer: nothing done." >&2; exit 1; }
        [ -n "$TIMEZONE" ] || break
        case "$TIMEZONE" in
            /*|*..*) ;;
            *) [ ! -f "$ROOT/usr/share/zoneinfo/$TIMEZONE" ] || break ;;
        esac
        echo "There is no time zone '$TIMEZONE' here; for example Europe/Berlin."
    done
fi
export X2_HIBERNATE X2_TAILSCALE X2_AGENT
[ -z "${TIMEZONE:-}" ] || export TIMEZONE

yn() { if [ "$1" = 0 ]; then echo no; else echo yes; fi; }
echo
echo "  hibernation $(yn "$X2_HIBERNATE"), Tailscale $(yn "$X2_TAILSCALE"), account 'agent' $(yn "$X2_AGENT")," \
    "fingerprint reader $(yn "${X2_FINGERPRINT:-1}"), cameras $(yn "${X2_CAMERA:-1}")"

# Build tools and sources come and go: at most about 3.5 GB at a time, and the
# kernel's source for the cameras.
need=10
[ "$X2_HIBERNATE" = 0 ] || [ -e "$ROOT/swapfile" ] || need=18
free=$(df -Pk / | awk 'NR == 2 { print int($4 / 1048576) }')
if [ "$free" -ge "$need" ]; then
    ok "$free GB free"
else
    no "$free GB free, $need GB needed"
    # Seen on a card (27 Dec 2026): at the first start Nura made the partition as
    # large as the card, but not the file system in it.
    part=$(( $(cat "$rootdev/size" 2>/dev/null || echo 0) / 2097152 ))
    fs=$(df -Pk / | awk 'NR == 2 { print int($2 / 1048576) }')
    dev=$(sed -n 's/^DEVNAME=//p' "$rootdev/uevent" 2>/dev/null || true)
    if [ -n "$dev" ] && [ "$part" -gt $((fs * 2 + 2)) ]; then
        echo "        The system's partition has $part GB, but its file system uses only $fs GB of it."
        echo "        This lets it use the rest, with the system running:"
        echo "            sudo resize2fs /dev/$dev"
        echo "        Then run this again."
    fi
fi

if [ "$bad" = 1 ]; then
    echo
    echo "Not ready (see the lines with NO). Nothing was changed." >&2
    exit 1
fi
if [ "$MODE_ARG" = check ]; then
    echo
    echo "Ready. Nothing was changed. To install:  sh install.sh"
    exit 0
fi

echo
echo "This downloads several GB and builds some programs on the tablet. Leave it on"
echo "the charger. Your password is asked for now and kept valid until the end."
ask "Start?" y || { echo "Nothing was changed."; exit 0; }

sudo -v
# The builds take longer than sudo remembers a password.
( while sleep 60; do sudo -n -v || exit 0; done ) >/dev/null 2>&1 &
keep=$!
trap 'kill $keep 2>/dev/null || true' EXIT
trap 'echo; echo "Stopped. It is safe to run it again." >&2; exit 130' INT TERM

# From a text console or over SSH these can be missing; "systemctl --user" needs them.
run="/run/user/$(id -u)"
if [ -z "${XDG_RUNTIME_DIR:-}" ] && [ -d "$run" ]; then export XDG_RUNTIME_DIR="$run"; fi
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ] && [ -S "$run/bus" ]; then
    export DBUS_SESSION_BUS_ADDRESS="unix:path=$run/bus"
fi

LOGS=$HOME/x2-setup/install-$(date +%Y%m%d-%H%M%S)
mkdir -p "$LOGS"

echo
echo "== package lists"
if ! sudo apk update; then
    echo "The package servers did not answer. Is the network up (nmtui)? An ad blocker in the" >&2
    echo "router has caused this before. Then run it again." >&2
    exit 1
fi

# setup-lxqt.sh writes to both, and only setup-hardware.sh makes the second.
sudo mkdir -p /usr/local/bin /usr/local/sbin

run_script() {      # name of the script, name of its log
    echo
    echo "=== $1"
    {
        rc=0
        sh "$HERE/$1" 2>&1 || rc=$?
        echo "$rc" > "$LOGS/rc"
    } | tee "$LOGS/$2"
    rc=$(cat "$LOGS/rc"); rm -f "$LOGS/rc"
    [ "$rc" = 0 ] && return 0
    step=$(grep -E '^== [0-9]' "$LOGS/$2" | tail -n 1)
    echo
    echo "$1 stopped with an error (exit $rc) in this step:" >&2
    echo "    ${step:-(before its first step)}" >&2
    echo "The steps after it were not done. The error is above, and in" >&2
    echo "    $LOGS/$2" >&2
    echo "Run sh install.sh again once it is mended: what is done already is kept. A step" >&2
    echo "with a \"skip with\" in its name can be left out:  X2_...=0 sh install.sh" >&2
    exit 1
}
run_script setup-lxqt.sh desktop.log
run_script setup-hardware.sh hardware.log

echo
echo "=== Both scripts ran to the end."
# A build that fails does not stop them: the packaged program stays in use.
left=$(grep -h -E '(^| )NOT |^ *note: |^ *could not |refused by| not installed \(' "$LOGS/desktop.log" "$LOGS/hardware.log" || true)
if [ -n "$left" ]; then
    echo
    echo "Parts that did not work or wait for something:"
    echo "$left" | sed 's/^ */  - /'
fi
echo
echo "The full output is in $LOGS"
echo
echo "Now restart:            sudo reboot"
echo "Then, in a terminal on the desktop:"
echo "  the touch passcode    x2-lock set"
[ "${X2_FINGERPRINT:-1}" = 0 ] || echo "  a finger              fprintd-enroll"
[ "$X2_TAILSCALE" = 0 ] || echo "  Tailscale             sudo tailscale up --accept-routes"
[ "${X2_CAMERA:-1}" = 0 ] || echo "  the cameras' colours  camera/README.md (they need a ChromeOS recovery drive)"
