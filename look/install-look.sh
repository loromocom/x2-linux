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

# LXQt's own parts (panel and its menus, power menu, notifications) take
# their colours from the LXQt theme: the light twin of x2-dark
python3 "$here/x2-lxqt-light.py"

# and the colours, dark unless light was chosen before
m=dark; grep -q '^theme=x2-light' "$C/Kvantum/kvantum.kvconfig" 2>/dev/null && m=light
sh "$here/x2-appearance" "$m" >/dev/null
echo "look installed ($m)"
