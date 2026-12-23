#!/bin/sh
# Does the panel survive a tap on a network while the Wi-Fi menu is being read
# again? Runs a panel in a desktop of its own (labwc without a screen) with a
# made-up tray program (menu-crash-driver.py), tray at the right and at the left.
#
# Run on the tablet as an account that has no LXQt session of its own
# (agent): it uses that account's session bus. Never as the owner.
#
# usage: test-menu-crash.sh [folder]   the folder of X2PANEL_STAGE (see
#        build-x2-panel.sh); without it the installed panel is tested.
#   X2_CASES="tap plain"  only these cases
#   X2_SEEDS="1 2 3"      for "random": one run of 70 s each, on both sides
HERE=$(cd "$(dirname "$0")" && pwd)
STAGE=${1:-}
if [ "${2:-}" != inside ]; then
    busctl --user status org.kde.StatusNotifierWatcher >/dev/null 2>&1 && { echo "a panel runs in this session: not here" >&2; exit 2; }
    bad=0
    for case in ${X2_CASES:-plain none move leave tap again random}; do
      seeds=-; [ "$case" != random ] || seeds=${X2_SEEDS:-1 2}
      for SEED in $seeds; do
        for SIDE in Right Left; do
            T=$(mktemp -d); export T SIDE SEED CASE=$case
            mkdir -p "$T/run" "$T/home/.config/labwc" "$T/home/.config/lxqt" "$T/xdg"; chmod 700 "$T/run"
            printf '[General]\n__userfile__=true\n\n[panel1]\nplugins=statusnotifier\niconSize=26\npanelSize=42\nposition=Bottom\nwidth=100\nwidth-percent=true\n\n[statusnotifier]\ntype=statusnotifier\nalignment=%s\n' "$SIDE" >"$T/home/.config/lxqt/panel.conf"
            env -u WAYLAND_DISPLAY -u DISPLAY HOME="$T/home" XDG_CONFIG_HOME="$T/home/.config" XDG_CACHE_HOME="$T/home/.cache" \
                XDG_DATA_HOME="$T/home/.local/share" XDG_CONFIG_DIRS="$T/xdg" XDG_RUNTIME_DIR="$T/run" \
                DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 \
                QT_QPA_PLATFORM=wayland QT_QPA_PLATFORMTHEME= XDG_CURRENT_DESKTOP=LXQt:labwc:wlroots XDG_SESSION_TYPE=wayland LANG=C.UTF-8 \
                timeout 130 labwc -C "$T/home/.config/labwc" -s "sh '$HERE/test-menu-crash.sh' '$STAGE' inside" >"$T/labwc.log" 2>&1
            r=$(cat "$T/result" 2>/dev/null || echo 2)
            case $r in 0) w=pass ;; 1) w=CRASH ;; *) w="TEST FAILED" ;; esac
            [ "$r" = 0 ] || bad=1
            printf '%-6s %-6s %-6s %s\n' "$case" "$SIDE" "$w" "$(cat "$T/out" 2>/dev/null)"
            rm -rf "$T"
        done
      done
    done
    exit $bad
fi
# Inside the desktop of the test. STAGE's library comes before the installed one.
env ${STAGE:+LD_LIBRARY_PATH="$STAGE"} "${STAGE:-/usr/local/bin}/lxqt-panel" >"$T/panel.log" 2>&1 &
P=$!
( sleep 2; grep -m1 -o '/.*libdbusmenu-lxqt[^ ]*' "/proc/$P/maps" >"$T/lib" 2>/dev/null ) &
if [ "$CASE" = random ]; then set -- "$SEED" 70; else set -- 400 3; fi
python3 -B "$HERE/menu-crash-driver.py" "$CASE" "$@" >"$T/out" 2>&1; r=$?
[ $r != 0 ] || kill -0 $P 2>/dev/null || r=1
echo "       with $(cat "$T/lib")" >>"$T/out"
grep -h 'error 1:' "$T/panel.log" >>"$T/out"
echo $r >"$T/result"
kill $P 2>/dev/null
labwc --exit
