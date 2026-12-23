#!/bin/sh
# install-look.sh: the look of the desktop (18 Dec 2026), called by setup-lxqt.sh.
# One style across Qt, GTK 3, GTK 4, labwc's frames and the launcher, in the
# greys and the blue of libadwaita (what GTK 4 programs draw themselves in),
# rounder and with more room in rows than before, in a dark and a light form.
#   X2_LOOK_PART=system  only the part that needs root (packages, programs)
#   X2_LOOK_PART=user    only the files in the home of the user who runs it
# Parts:
# - Qt: Kvantum with the themes look/kvantum/x2-dark and x2-light (KvMojave and
#   KvMojaveLight by Tsu Jan, recoloured, opaque, with larger margins);
# - GTK 3: adw-gtk3; GTK 4 and Firefox: the settings portal, so that they
#   learn the dark or light setting (without it GTK 4 programs stayed light);
# - labwc: corner radius 11, drop shadows, room in its menus; a second set of
#   title bar button pictures (x2-light) for the light look;
# - launcher: Manrope, taller rows, rounder;
# - notifications: top right, rounded, in the same greys;
# - LXQt's own parts (start menu, the panel's and the tray's menus, calendar,
#   volume popup, power menu): the same greys and blue, taller rows
#   (lxqt-panel-look.qss, lxqt-leave-look.qss; 23 Dec);
# - the desktop's icon labels in the font set in LXQt, family and size;
# - x2-appearance switches dark and light ("Dark look" in x2-settings).
# Back to the old look: style=Fusion in ~/.config/lxqt/lxqt.conf, and the
# files this replaces are kept beside them as *.x2-before-look.
set -e
here=$(cd "$(dirname "$0")" && pwd)
part="${X2_LOOK_PART:-all}"

if [ "$part" != user ]; then
    sudo apk add kvantum adw-gtk3 xdg-desktop-portal xdg-desktop-portal-gtk
    sudo install -m755 "$here/x2-appearance" /usr/local/bin/x2-appearance
fi
[ "$part" = system ] && exit 0

C="${XDG_CONFIG_HOME:-$HOME/.config}"
D="${XDG_DATA_HOME:-$HOME/.local/share}"
keep() { [ -f "$1" ] && [ ! -e "$1.x2-before-look" ] && cp -p "$1" "$1.x2-before-look"; return 0; }
setini() { if grep -q "^$2=" "$1"; then sed -i "s|^$2=.*|$2=$3|" "$1"; else echo "$2=$3" >> "$1"; fi; }

# Qt themes
mkdir -p "$C/Kvantum"
cp -r "$here/kvantum/x2-dark" "$here/kvantum/x2-light" "$C/Kvantum/"

# the portal's choice of backend for this desktop (its name is not one the portal knows)
mkdir -p "$C/xdg-desktop-portal"
printf '[preferred]\ndefault=gtk\n' > "$C/xdg-desktop-portal/portals.conf"

# labwc: frames and menus
T="$C/labwc/themerc-override"; R="$C/labwc/rc.xml"
keep "$T"; keep "$R"
setrc() { if grep -q "^$1:" "$T"; then sed -i "s|^$1:.*|$1: $2|" "$T"; else echo "$1: $2" >> "$T"; fi; }
if [ -f "$T" ]; then
    setrc window.button.hover.bg.corner-radius 6
    setrc menu.items.padding.x 14; setrc menu.items.padding.y 9
    setrc menu.separator.padding.height 6; setrc menu.width.min 180
    setrc window.active.shadow.size 48; setrc window.inactive.shadow.size 36
    setrc window.active.shadow.color '#00000070'; setrc window.inactive.shadow.color '#00000050'
fi
if [ -f "$R" ]; then
    sed -i 's|<cornerRadius>[0-9]*</cornerRadius>|<cornerRadius>11</cornerRadius>|' "$R"
    grep -q dropShadows "$R" || sed -i 's|</cornerRadius>|</cornerRadius>\n    <dropShadows>yes</dropShadows>|' "$R"
fi
# title bar buttons for the light look: the dark set with dark strokes
if [ -d "$D/themes/x2-dark" ]; then
    rm -rf "$D/themes/x2-light"; cp -r "$D/themes/x2-dark" "$D/themes/x2-light"
    sed -i -e 's/#e1e6e6/#2e2e32/g' -e 's/#808080/#9a9a9e/g' "$D/themes/x2-light"/labwc/*.svg
fi

# launcher
F="$C/fuzzel/fuzzel.ini"
if [ -f "$F" ]; then
    keep "$F"
    sed -i -e 's|^font=.*|font=Manrope:size=13|' -e 's|^line-height=.*|line-height=40|' -e 's|^radius=.*|radius=16|' \
        -e 's|^inner-pad=.*|inner-pad=12|' -e 's|^vertical-pad=.*|vertical-pad=18|' -e 's|^horizontal-pad=.*|horizontal-pad=22|' "$F"
fi

# The portal's unit only starts while systemd's graphical-session.target is
# active, and nothing in this session (tinydm, labwc) ever activated it: the
# portal's start failed with "dependency" and GTK 4 programs stayed light
# (seen 18 Dec). A target of our own is bound to it and started from labwc's
# autostart, after the line there that hands WAYLAND_DISPLAY to systemd.
mkdir -p "$C/systemd/user"
cat > "$C/systemd/user/x2-graphical-session.target" <<'EOF'
[Unit]
Description=x2: the labwc session, for units that wait for graphical-session.target
BindsTo=graphical-session.target
Wants=graphical-session-pre.target
After=graphical-session-pre.target
EOF
A="$C/labwc/autostart"
if [ -f "$A" ] && ! grep -q x2-graphical-session "$A"; then
    keep "$A"
    cat >> "$A" <<'EOF'

# The settings portal (light or dark for GTK 4 programs and Firefox) waits for
# systemd's graphical-session.target. From look/install-look.sh.
if command -v systemctl >/dev/null 2>&1; then
    (systemctl --user daemon-reload; systemctl --user stop x2-graphical-session.target; systemctl --user start x2-graphical-session.target) >/dev/null 2>&1 &
fi
EOF
fi

# notifications: top right, and the bubble's look in the LXQt theme
N="$C/lxqt/notifications.conf"
[ -f "$N" ] || printf '[General]\n' > "$N"
keep "$N"; setini "$N" placement top-right; setini "$N" spacing 10; setini "$N" width 340
Q="$D/lxqt/themes/x2-dark/lxqt-notificationd.qss"
if [ -f "$Q" ]; then
    keep "$Q"
    # our block is always the file's end: drop an earlier one, then add it
    sed -i '/x2 look: the bubble/,$d' "$Q"
    cat >> "$Q" <<'EOF'
/* x2 look: the bubble in the greys of the windows, rounded, with more room.
   The text colour is set for every label, or the Qt theme's own would show. */
Notification {
    color: #f2f2f2;
    background: #2e2e32;
    border: 1px solid #46464b;
    border-radius: 12px;
    padding: 8px;
}
Notification QLabel, Notification #appLabel, Notification #summaryLabel, Notification #bodyLabel { color: #f2f2f2; }
#closeButton { border-radius: 8px; padding: 5px; }
#closeButton:hover { background: #46464b; border: 1px solid transparent; }
#closeButton:pressed { background: #55555b; border: 1px solid transparent; }
EOF
fi

# The start menu, the menus the panel draws (its own and the tray icons'),
# calendar, volume popup and tooltips, and the power menu: until 23 Dec still
# the Leech theme's black and navy. Our block is always the file's end, as
# with the notifications above.
[ -d "$D/lxqt/themes/x2-dark/assets" ] && cp "$here"/lxqt-assets/*.svg "$D/lxqt/themes/x2-dark/assets/"
for pair in lxqt-panel.qss:lxqt-panel-look.qss lxqt-leave.qss:lxqt-leave-look.qss; do
    Q="$D/lxqt/themes/x2-dark/${pair%%:*}"
    [ -f "$Q" ] || continue
    keep "$Q"
    sed -i '/^\/\* x2 look: /,$d' "$Q"
    cat "$here/${pair##*:}" >> "$Q"
done

# LXQt's own parts (panel and its menus, power menu, notifications) take
# their colours from the LXQt theme: the light twin of x2-dark
python3 "$here/x2-lxqt-light.py"
# its running parts read the theme again when this stamp changes
grep -q '^__theme_updated__=' "$C/lxqt/lxqt.conf" 2>/dev/null &&
    sed -i "s|^__theme_updated__=.*|__theme_updated__=$(date +%s)000|" "$C/lxqt/lxqt.conf"

# The desktop's icon labels: the font set in LXQt, family and size (they were
# in "Sans 11", the file manager's own default, beside Manrope 10 everywhere
# else). The desktop program writes this file itself when it ends, so while it
# runs it is stopped for the edit through LXQt's session, which runs it. File
# manager windows are the same program and would close with it: while one is
# open the labels are left, with a line saying so.
P="$C/pcmanfm-qt/lxqt/settings.conf"
font=$(awk '/^\[/ { s = $0 } s == "[Qt]" && /^font=/ { sub(/^font="?/, ""); print; exit }' "$C/lxqt/lxqt.conf" 2>/dev/null)
fam=${font%%,*}; size=${font#*,}; size=${size%%,*}
case "$size" in ''|*[!0-9.]*) fam= ;; esac      # no size to read: leave the labels
if [ -f "$P" ] && [ -n "$fam" ] && ! sed -n '/^\[Desktop\]/,/^\[/p' "$P" | grep -q "^Font=\"\{0,1\}$fam,$size,"; then
    desk() { pgrep -u "$(id -u)" -x pcmanfm-qt >/dev/null 2>&1; }
    lx() { gdbus call --session --dest org.lxqt.session --object-path /LXQtSession --method "org.lxqt.session.$1" lxqt-desktop.desktop >/dev/null 2>&1; }
    was=no
    if desk; then
        if command -v wlrctl >/dev/null 2>&1 && wlrctl toplevel list 2>/dev/null | grep -q '^pcmanfm-qt:'; then
            was=window
        else
            was=yes; lx stopModule || true
            i=0; while desk && [ $i -lt 30 ]; do sleep 0.1; i=$((i+1)); done
        fi
    fi
    if [ "$was" = window ]; then
        echo "   desktop font NOT set: a file manager window is open and would close; close it and run this again" >&2
    elif desk; then
        echo "   desktop font NOT set: the desktop program runs and could not be stopped" >&2
    else
        keep "$P"
        if sed -n '/^\[Desktop\]/,/^\[/p' "$P" | grep -q '^Font='; then
            sed -i "/^\[Desktop\]/,/^\[/ s|^Font=\(\"\{0,1\}\)[^,]*,[^,]*,|Font=\1$fam,$size,|" "$P"
        else
            sed -i "/^\[Desktop\]/a Font=\"$fam,$size,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0\"" "$P"
        fi
        [ "$was" = no ] || lx startModule || echo "   the desktop program was NOT started again" >&2
    fi
fi

# and the colours, dark unless light was chosen before
m=dark; grep -q '^theme=x2-light' "$C/Kvantum/kvantum.kvconfig" 2>/dev/null && m=light
sh "$here/x2-appearance" "$m" >/dev/null
echo "look installed ($m)"
