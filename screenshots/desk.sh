#!/bin/sh
# desk.sh dark|light: photograph the desktop in a hidden labwc. Runs on the tablet
# as the agent account; sent there and started by take.sh.
# Tablet settings acts on the real tablet from here too: its window is opened at
# a tab and closed again, never clicked.
B=/home/agent/x2-setup/screenshots
H=$B/home
if [ -z "$X2_INSIDE" ]; then
    look=$1
    case "$look" in dark|light) ;; *) echo "usage: desk.sh dark|light" >&2; exit 2 ;; esac
    rm -rf "$H" "$B/run"
    mkdir -p "$H" "$B/run" "$B/shots"; chmod 700 "$B/run"; rm -f "$B/shots/"*-"$look.png"
    # The installed desktop configuration, by name: no history, bookmarks or data.
    sudo -n -u user tar cf - -C /home/user --exclude='*.x2-*' \
        .config/labwc/rc.xml .config/labwc/menu.xml .config/labwc/themerc-override \
        .config/lxqt/lxqt.conf .config/lxqt/panel.conf .config/lxqt/session.conf .config/lxqt/notifications.conf \
        .config/gtk-3.0/settings.ini .config/gtk-3.0/gtk.css .config/gtk-4.0/settings.ini \
        .config/fuzzel/fuzzel.ini .config/fontconfig .config/xdg-desktop-portal .config/Kvantum .config/qterminal.org/qterminal.ini \
        .config/pcmanfm-qt/lxqt/settings.conf .local/share/themes .local/share/fonts .local/share/lxqt/themes \
        .local/share/squeekboard .local/share/applications/x2.settings.desktop .local/share/applications/x2-vnc.desktop \
        | tar xf - -C "$H" || { echo "could not copy the desktop configuration (sudo for agent on?)" >&2; exit 1; }
    # The test screen's name, this home, a clock that stands still, and the panel
    # without auto-hide, as panel/x2-shelf.py sets it, whatever is chosen on the tablet.
    P=$H/.config/lxqt/panel.conf
    sed -i -e "s|/home/user/|$H/|" -e 's|^screen-name=.*|screen-name=HEADLESS-1|' -e 's|^hidable=.*|hidable=false|' \
        -e '/^\[worldclock\]/a formatType=custom\ncustomFormat="'"'10:24'"'"' "$P"
    # And the same quick launch at every run, whatever is in the owner's.
    sed -i -e '/^\[quicklaunch\]/,/^\[/{/^apps/d}' "$P"
    n=0
    for d in /usr/share/applications/qterminal /usr/share/applications/pcmanfm-qt /usr/share/applications/firefox \
             "$H/.local/share/applications/x2.settings" "$H/.local/share/applications/x2-vnc"; do
        n=$((n + 1)); sed -i "/^\[quicklaunch\]/a apps\\\\$n\\\\desktop=$d.desktop" "$P"
    done
    sed -i "/^\[quicklaunch\]/a apps\\\\size=$n" "$P"
    # No hidden files, and no question for the passphrase of a card in the slot.
    sed -i -e 's/^ShowHidden=.*/ShowHidden=false/' -e 's/^MountOnStartup=.*/MountOnStartup=false/' \
        -e 's/^MountRemovable=.*/MountRemovable=false/' -e 's/^AutoRun=.*/AutoRun=false/' \
        "$H/.config/pcmanfm-qt/lxqt/settings.conf"
    sed -i '/^\[Settings\]/a gtk-cursor-blink=0' "$H/.config/gtk-3.0/settings.ini"
    # A screen without a size in mm gets the keyboard files without "_wide".
    for f in $(find "$H/.local/share/squeekboard" -name '*_wide.yaml'); do cp -L "$f" "${f%_wide.yaml}.yaml"; done
    mkdir -p "$H/Documents" "$H/Pictures" "$H/Music" "$H/Projects" "$H/Downloads"
    cat > "$H/Notes.txt" <<'EOF'
HP Chromebook x2 11, Linux on the tablet

  - Files and the terminal are Qt programs.
  - This editor is a GTK program.
  - One switch makes both dark or light.

Without the keyboard cover

  - The on-screen keyboard comes up in text fields.
  - A second layout is split in two, for the thumbs.
  - The screen turns with the tablet; so do touch and pen.
EOF
    # Places for the windows, so that every run looks alike.
    rules='<windowRules>
<windowRule identifier="pcmanfm-qt"><action name="ResizeTo" width="640" height="390"/><action name="MoveTo" x="36" y="56"/></windowRule>
<windowRule identifier="*qterminal*"><action name="ResizeTo" width="540" height="220"/><action name="MoveTo" x="116" y="500"/></windowRule>
<windowRule identifier="*mousepad*"><action name="ResizeTo" width="500" height="420"/><action name="MoveTo" x="700" y="130"/></windowRule>
<windowRule identifier="org.gnome.Software"><action name="ResizeTo" width="980" height="625"/><action name="MoveTo" x="174" y="75"/></windowRule>
</windowRules>'
    R=$H/.config/labwc/rc.xml
    awk -v r="$rules" '/<\/labwc_config>|<\/openbox_config>/ { print r } { print }' "$R" > "$R.new" && mv "$R.new" "$R"
    # A view of the system of its own (a private mount namespace, gone with the test
    # desktop): keyboard cover on, brightness in the middle. Nothing real is changed.
    mkdir -p "$B/run/switchd"
    printf 'mode=laptop\nlid=open\ntablet_mode=off\nbase=attached\n' > "$B/run/switchd/state"
    echo 600 > "$B/run/brightness"
    sudo -n unshare -m sh -c 'mount --make-rprivate / && mount --bind "$1/run/switchd" /run/x2-switchd || exit 1
        for f in /sys/class/backlight/*/brightness; do mount --bind "$1/run/brightness" "$f" || exit 1; done
        shift; exec sudo -n -u agent "$@"' sh "$B" \
    env -i PATH=/usr/local/bin:/usr/local/sbin:/usr/bin:/usr/sbin:/bin:/sbin LANG=C.UTF-8 \
        HOME="$H" USER=agent LOGNAME=agent SHELL=/bin/sh X2_INSIDE="$look" \
        XDG_CONFIG_HOME="$H/.config" XDG_DATA_HOME="$H/.local/share" XDG_CACHE_HOME="$H/.cache" \
        XDG_RUNTIME_DIR="$B/run" XDG_CONFIG_DIRS=/etc/xdg/lxqt-labwc:/etc/xdg:/etc:/usr/share \
        XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=LXQt:labwc:wlroots XDG_MENU_PREFIX=lxqt- \
        QT_QPA_PLATFORM=wayland QT_QPA_PLATFORMTHEME=x2lxqt QT_PLATFORM_PLUGIN=lxqt \
        XCURSOR_THEME=Adwaita XCURSOR_SIZE=32 GSK_RENDERER=cairo \
        WLR_BACKENDS=headless WLR_HEADLESS_OUTPUTS=1 WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 \
        timeout 170 dbus-run-session -- labwc -C "$H/.config/labwc" -s "sh $B/desk.sh" >"$B/labwc.log" 2>&1
    n=$(ls "$B/shots/"*-"$look.png" 2>/dev/null | wc -l)
    echo "$look: $n pictures"
    [ "$n" -eq 16 ]
    exit
fi

look=$X2_INSIDE
exec >"$B/scene-$look.log" 2>&1
shot() { sleep "${2:-1}"; grim -t png "$B/shots/$1-$look.png"; }
osk() { busctl --user call sm.puri.OSK0 /sm/puri/OSK0 sm.puri.OSK0 SetVisible b "$1"; }
layout() { gsettings set org.gnome.desktop.input-sources sources "[('xkb', '$1')]"; }
editor() { mousepad --disable-server "$HOME/Notes.txt" & ed=$!; sleep 2; }
dbus-update-activation-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE
wlr-randr --output HEADLESS-1 --custom-mode 2160x1440 --scale 1.625
x2-appearance "$look"
x2-gtk-font &
gsettings set org.gnome.desktop.a11y.applications screen-keyboard-enabled true
gsettings set sm.puri.Squeekboard scale-in-horizontal-screen-orientation 0.6667
gsettings set sm.puri.Squeekboard scale-in-vertical-screen-orientation 0.5357
sleep 1
cd "$HOME"
pcmanfm-qt --desktop --profile=lxqt &
lxqt-panel &
shot desktop 6

# The start menu, by its button in the corner.
python3 -B "$B/ptr.py" click 22 865
shot start-menu 2
python3 -B "$B/ptr.py" click 1150 200; sleep 0.5      # beside it, and beside the windows: closes the menu

# The launcher, which takes the menu's place without the keyboard cover.
fuzzel & pop=$!
shot launcher 2
kill $pop; sleep 0.5

# The quick panel, with made-up states: its stand-in takes the place of x2-settings,
# so nothing real is read or switched. A second start closes it.
export X2_QUICK_HELPER="exec python3 -IS $B/stand-in.py"
x2-quick
shot quick 2
x2-quick; sleep 0.5
unset X2_QUICK_HELPER

# Tablet settings, at its first tab.
X2_SETTINGS_TAB=screen x2-settings &
shot settings 6
wlrctl toplevel close app_id:x2.settings; sleep 1

# The same at its last tab, with updates that are made up.
cat > "$B/updates.json" <<EOF2
{"phase": "idle", "checked": "$(date -u +%Y-%m-%dT%H:%M:%SZ)", "error": "", "plan": "0123456789ab",
 "image": false, "kernel": false, "restart": false, "notes": [], "stale": [],
 "changes": [{"action": "Upgrading", "name": "busybox", "old": "1.38.0-r13", "new": "1.38.0-r14"},
             {"action": "Upgrading", "name": "mpv", "old": "0.41.0-r0", "new": "0.41.0-r1"},
             {"action": "Upgrading", "name": "nano", "old": "9.0-r0", "new": "9.1-r0"}],
 "last": {"when": "2026-12-20T12:00:00Z", "count": 14, "image": false, "problems": [], "notes": [], "finished": true}}
EOF2
X2_SETTINGS_TEST=updates X2_UPDATE_STATE="$B/updates.json" X2_SETTINGS_TAB=help x2-settings &
shot updates 6
wlrctl toplevel close app_id:x2.settings; sleep 1

# And at Power, with a made-up log (battery/example.log) and battery, and the
# readout of one part of the graph.
mkdir -p "$B/battery"
for f in charge_full:3400000 charge_now:2217000 capacity:65 current_now:-214000 status:Discharging; do
    echo "${f#*:}" > "$B/battery/${f%%:*}"
done
TZ=UTC X2_SETTINGS_TEST=battery X2_SLEEP_LOG="$B/example.log" X2_BATTERY_DIR="$B/battery" X2_BATTERY_POINT=0.67,0.45 \
    X2_SETTINGS_TAB=power x2-settings &
shot battery 6
wlrctl toplevel close app_id:x2.settings; sleep 1

# The software manager, at its first page, with nothing clicked and no updates
# downloaded. It chooses the programs shown there by the day. The window ends above
# the rows of icons that come from the network, which this account cannot reach.
gsettings set org.gnome.software first-run false
gsettings set org.gnome.software download-updates false
gnome-software & soft=$!
sleep 24
python3 -B "$B/ptr.py" top 664 500     # it scrolls down to its first row by itself
shot software 4
kill $soft; sleep 1

# Qt programs (files, terminal) beside a GTK one (editor).
pcmanfm-qt --profile=lxqt "$HOME" &
sleep 2
PS1='~ $ ' qterminal -e sh -c '. /etc/os-release; printf "~ $ uname -sm\n%s\n~ $ x2-appearance\n%s\n~ $ " "$(uname -sm)" "$(x2-appearance)"; exec sleep 300' & term=$!
sleep 2
editor
shot programs 3

# The window switcher as x2-gestures opens it: on the window in front, with the
# windows of this desktop (three fingers up), then of both (four fingers up), the
# editor having been sent to desktop 2. Then the sign at a change of desktop.
( shot windows 1.2 ) &
wtype -M alt -k Tab -M shift -k Tab -m shift -s 3000 -k Escape -m alt; sleep 0.5
wtype -M ctrl -M alt -M shift -k Right -m shift -m alt -m ctrl; sleep 2
( shot windows-both 1.2 ) &
wtype -M alt -M ctrl -k Tab -m ctrl -M shift -k Tab -m shift -s 3000 -k Escape -m alt; sleep 0.5
( shot desktops 0.5 ) &      # shown for a second, while the keys are held
wtype -M ctrl -M alt -k Left -s 2500 -m alt -m ctrl; sleep 0.5

# The on-screen keyboard: normal, in two halves, and upright.
# Without the cover, so that the panel shows its keyboard button.
wlrctl toplevel close app_id:pcmanfm-qt; kill $term $ed; sleep 1
sed 's/^mode=.*/mode=tablet/' "$B/run/switchd/state" > "$B/run/switchd/new" && mv "$B/run/switchd/new" "$B/run/switchd/state"
editor
layout us
squeekboard &
sleep 2; osk true
shot keyboard 2
layout us+split
shot keyboard-split 2
layout ru+split
shot keyboard-russian 2
kill $ed
wlr-randr --output HEADLESS-1 --transform 90
sleep 1
layout us+split-tall
editor
osk true
shot portrait 3
labwc --exit
