#!/bin/sh
# setup-lxqt.sh: LXQt on labwc for the HP Chromebook x2 11 (google-coachz), Nura v26.12.
#
# Run ON THE TABLET as the normal user, with sudo available:
#     sh setup-lxqt.sh
#
# Safe to run again: it overwrites only the files it creates itself.
# Written 2026-12-15 during Phase 3; replayed in Phase 6 on the internal install.
#
# Why a hand-built session: v26.12 has no lxqt-wayland-session package, and
# postmarketos-ui-lxqt is an X11 desktop. This adds a Wayland session that
# starts labwc with lxqt-session inside it, and keeps the X11 one as a fallback.
set -eu

# 1.625 since 27 Dec 2026 (1329x886 units; 1.75 before, 1234x822): darktable needs
# 1259 across. labwc takes scales in steps of 1/256 and programs draw in steps of
# 1/120, so only multiples of 1/8 are exact in both; others are drawn a little
# off size (1.667 becomes 1.664 or 1.668). x2-vnc's small screen follows it: its
# scale is half of this one.
SCALE="${SCALE:-1.625}"
OUTPUT="${OUTPUT:-eDP-1}"
MODE="${MODE:-2160x1440@39.992001Hz}"

echo "== 1. packages"
sudo apk add postmarketos-ui-lxqt labwc swaylock wlr-randr swayidle wlopm
# Fetches the two fonts of step 8b; not on the console image (27 Dec).
sudo apk add curl
# Browser: Firefox with the packaged uBlock Origin extension (installed for all
# users; Firefox asks once to enable it on first start).
sudo apk add firefox ublock-origin
# Cameras in Firefox: they are offered by PipeWire only (libcamera), which
# Firefox has to be told to ask; by itself it reported "no camera found". A
# default for all users, which about:config can still change. The first use asks
# in a window of the system's own, which can open behind Firefox.
echo 'pref("media.webrtc.camera.allow-pipewire", true);' |
    sudo tee /usr/lib/firefox/browser/defaults/preferences/x2-camera.js >/dev/null
# Video player (18 Dec). It decodes in software, its default: that plays
# 1080p60 smoothly here, and the hardware decoder's driver is not loaded
# (setup-hardware.sh, step 17; with it, --hwdec=v4l2m2m-copy stuttered).
sudo apk add mpv
# Remote desktop client (VNC and RDP), e.g. for macOS Screen Sharing.
sudo apk add remmina
# (The other direction, a VNC server for this desktop: step 8l.)
# Text: nano for the terminal, Mousepad for .txt files in the file manager
# (3 MB). md4c turns Markdown into a page for x2-mdview (step 8l; 330 KB, where
# ghostwriter and Okular bring 300 to 480 MB with them).
sudo apk add nano mousepad md4c
# On-screen keyboard, used only while the keyboard cover is detached or folded back.
# gsettings-desktop-schemas and dconf hold the setting that lets it appear.
sudo apk add squeekboard gsettings-desktop-schemas dconf
# Touch lock screen for when the keyboard is detached (see x2-lock below).
sudo apk add peanutbutter
# Look: icon theme (LXQt ships none; Adwaita alone lacks most app and action
# icons). grim takes screenshots; labwc-doc has the man pages for the theme keys.
sudo apk add breeze-icons grim labwc-doc
# Audio mixer (runs only when opened) and the bar for volume and brightness keys.
sudo apk add pavucontrol-qt wob
# App launcher, opened by a four-finger pinch (x2-launcher; x2-gestures in
# setup-hardware.sh). Runs only while it is open.
sudo apk add fuzzel
# Wi-Fi tray icon and Bluetooth manager (both GTK; see step 8c).
# No wlsunset: tried 2026-12-16, it cannot work here, the display driver
# offers no gamma table. The night light is the display's colour matrix
# instead, through labwc's own build (step 8i) and x2-nightlight.
sudo apk add network-manager-applet blueman
# Program menus in the title bar button (step 8e): wlrctl tells x2-appmenu
# which window has the focus; py3-gobject3 is its D-Bus library. py3-cairo
# draws the battery graph in Tablet settings (step 8j).
sudo apk add wlrctl py3-gobject3 py3-cairo
# Removable storage (SD cards, USB sticks): udisks2 mounts them, gvfs shows
# them in the file manager's side pane with an eject button; exfatprogs
# checks and formats exFAT (the kernel reads and writes it by itself).
# About 117 MB with what gvfs pulls in.
sudo apk add udisks2 gvfs exfatprogs
# Top-row keys: slurp to choose an area for a screenshot, wl-clipboard to copy
# the picture, wtype to send F5 for the refresh key.
sudo apk add slurp wl-clipboard wtype
# Lock screen with the cover attached: swaylock-effects takes the place of
# swaylock (same command, same use by x2-lock) and adds the time and date.
# Dark look in ~/.config/swaylock/config; without that file it is white.
sudo apk add swaylock-effects
mkdir -p "$HOME/.config/swaylock"
cat > "$HOME/.config/swaylock/config" <<'EOF_SWAYLOCK'
# Lock screen look (swaylock-effects), from setup-lxqt.sh. Dark, in the greys
# of the title bars, with the time and date inside the ring. There is no
# password box: the ring is where typing shows, one mark per key. The ring
# is light and thick enough to read as "waiting for the password", a key
# cuts a gap in it (the background's colour), and Caps Lock turns it amber (since 18 Dec).
color=1b1b1b
font=Manrope
clock
timestr=%H:%M
datestr=%a %e %b
indicator
indicator-radius=120
indicator-thickness=12
inside-color=232323
inside-clear-color=232323
inside-ver-color=232323
inside-wrong-color=232323
ring-color=8a9494
ring-clear-color=707070
ring-ver-color=e1e6e6
ring-wrong-color=c0392b
line-color=00000000
line-clear-color=00000000
line-ver-color=00000000
line-wrong-color=00000000
separator-color=00000000
key-hl-color=1b1b1b
bs-hl-color=c0392b
text-color=e1e6e6
text-clear-color=e1e6e6
text-ver-color=e1e6e6
text-wrong-color=c0392b
show-failed-attempts
indicator-caps-lock
inside-caps-lock-color=232323
ring-caps-lock-color=d9a441
line-caps-lock-color=00000000
text-caps-lock-color=d9a441
caps-lock-key-hl-color=1b1b1b
caps-lock-bs-hl-color=c0392b
EOF_SWAYLOCK
# A shop window for the system's packages (browse, install, update), with
# the plugin that makes it use apk. About 27 MB once gvfs is there.
sudo apk add gnome-software gnome-software-plugin-apk2
# Software reaches apk through this service; the package enables it for the
# next boot but does not start it, and without it Software shows no
# repositories and offers nothing to install.
sudo systemctl enable --now apk-polkit-server
# Its list of programs (names, descriptions, icons; about 9 MB) is not part of
# any package: fetch it from Alpine, or Explore is empty and a search finds
# nothing. Run the same command again now and then to refresh the list.
sudo alpine-appstream-downloader || echo "   list of programs for Software NOT fetched" >&2

echo "== 2. session launcher: /usr/local/bin/startlxqt-labwc"
sudo mkdir -p /usr/local/bin
sudo tee /usr/local/bin/startlxqt-labwc >/dev/null <<'EOF'
#!/bin/sh
# LXQt session on the labwc Wayland compositor.
# Stand-in for upstream's startlxqtwayland, which is not packaged here.

export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CACHE_HOME="${XDG_CACHE_HOME:-$HOME/.cache}"

# /etc/xdg/lxqt-labwc goes first so it can switch off the X11-only autostarts
# that postmarketos-ui-lxqt ships (onboard, unclutter, xfce4-screensaver).
export XDG_CONFIG_DIRS="/etc/xdg/lxqt-labwc:${XDG_CONFIG_DIRS:-/etc/xdg:/etc:/usr/share}"

if [ -e "$XDG_CONFIG_HOME/user-dirs.dirs" ]; then
    . "$XDG_CONFIG_HOME/user-dirs.dirs"
else
    XDG_DESKTOP_DIR="$HOME/Desktop"
fi
mkdir -p "$XDG_DESKTOP_DIR"

export XDG_SESSION_TYPE=wayland
export XDG_CURRENT_DESKTOP="LXQt:labwc:wlroots"
export XDG_MENU_PREFIX="lxqt-"
export QT_QPA_PLATFORM="wayland;xcb"
# x2lxqt is LXQt's Qt theme plus the hand-over of menu bars to the title bar
# button (step 8e of setup-lxqt.sh). If that plugin is missing or no longer
# loads, Qt falls back to "lxqt" by itself (from XDG_CURRENT_DESKTOP) and
# programs show their own menu rows again.
export QT_QPA_PLATFORMTHEME=x2lxqt
export QT_PLATFORM_PLUGIN=lxqt
export MOZ_ENABLE_WAYLAND=1

# Our build of labwc (step 8i of setup-lxqt.sh: a cancelled touch is handled)
# is used only while it runs and reports the same version as the packaged
# one; after a labwc upgrade, or if it no longer starts, the packaged one.
labwc=/usr/bin/labwc
if [ -x /usr/local/bin/labwc ]; then
    ours=$(/usr/local/bin/labwc -v 2>/dev/null) || ours=
    [ -n "$ours" ] && [ "$ours" = "$(/usr/bin/labwc -v 2>/dev/null)" ] && labwc=/usr/local/bin/labwc
fi

# -S: run lxqt-session inside labwc and end the compositor when it exits,
# so "Leave > Logout" ends the whole session.
exec "$labwc" -S lxqt-session
EOF
sudo chmod 755 /usr/local/bin/startlxqt-labwc

echo "== 3. session entry: /usr/share/wayland-sessions/lxqt-labwc.desktop"
sudo tee /usr/share/wayland-sessions/lxqt-labwc.desktop >/dev/null <<'EOF'
[Desktop Entry]
Type=Application
Name=LXQt (labwc)
Comment=LXQt desktop on the labwc Wayland compositor
Exec=/usr/local/bin/startlxqt-labwc
TryExec=lxqt-session
DesktopNames=LXQt;labwc;wlroots
EOF

echo "== 4. switch off X11-only autostart entries for this session only"
sudo mkdir -p /etc/xdg/lxqt-labwc/autostart
for name in onboard-autostart unclutter-xfixes xfce4-screensaver lxqt-xscreensaver-autostart; do
    sudo tee "/etc/xdg/lxqt-labwc/autostart/$name.desktop" >/dev/null <<EOF
[Desktop Entry]
Type=Application
Name=$name (disabled under labwc)
Hidden=true
EOF
done

echo "== 4b. tablet mode helpers: x2-tabletmode (on-screen keyboard) and x2-rotate"
sudo tee /usr/local/bin/x2-tabletmode >/dev/null <<'EOF'
#!/bin/sh
# x2-tabletmode: desktop session helper, started from labwc's autostart.
# Written by setup-lxqt.sh. Watches /run/x2-switchd/state (written by x2-switchd)
# and runs the on-screen keyboard only in tablet mode, that is while the keyboard
# cover is detached or folded back. Squeekboard then shows itself whenever a text
# field has focus. x2-rotate turns the screen with the tablet, with the keyboard
# attached as well as without; it stops while the cover is closed, and while
# $XDG_RUNTIME_DIR/x2-rotate-lock exists (the rotation lock in x2-settings). The
# screen then stays as it is.
DIR=/run/x2-switchd
STATE=$DIR/state

apply() {
    mode=laptop lid=open
    [ -r "$STATE" ] && mode=$(sed -n 's/^mode=//p' "$STATE") && lid=$(sed -n 's/^lid=//p' "$STATE")
    if [ "$mode" = tablet ]; then
        pgrep -x squeekboard >/dev/null || squeekboard >/dev/null 2>&1 &
    else
        pkill -x squeekboard
    fi
    if [ "$lid" = closed ]; then
        # Nobody sees the screen; the sensor would turn it as the tablet is carried.
        pkill -f "^/bin/sh /usr/local/bin/x2-rotate\$"
        pkill -x monitor-sensor
    elif [ ! -e "${XDG_RUNTIME_DIR:-/tmp}/x2-rotate-lock" ]; then
        pgrep -f "^/bin/sh /usr/local/bin/x2-rotate\$" >/dev/null || x2-rotate >/dev/null 2>&1 &
    fi
    return 0
}

# inotifyd calls this script back with "EVENTS DIR FILE" when the state changes.
if [ $# -ge 2 ]; then
    apply
    exit 0
fi

while :; do
    apply
    if [ -d "$DIR" ]; then
        inotifyd "$0" "$DIR:y"      # returns only if the directory goes away
    fi
    sleep 5
done
EOF
sudo chmod 755 /usr/local/bin/x2-tabletmode
sudo tee /usr/local/bin/x2-rotate >/dev/null <<'EOF'
#!/bin/sh
# x2-rotate: turn the screen to follow the rotation sensor. Written by
# setup-lxqt.sh; started and stopped by x2-tabletmode, so it only runs (and the
# sensor is only read) while the cover is not closed and rotation is not locked.
#   x2-rotate         follow the sensor until killed
#   x2-rotate reset   back to landscape
# labwc 0.20 does not turn touch input or re-fit maximised windows when an
# output is rotated, so each change also rewrites the touchscreen's calibration
# matrix and the pen's angle in rc.xml and asks labwc to reconfigure.
OUTPUT="${X2_OUTPUT:-eDP-1}"
RC="${XDG_CONFIG_HOME:-$HOME/.config}/labwc/rc.xml"

set_orientation() { # normal | 90 | 180 | 270 (wlr-randr transform names)
    case "$1" in
        normal) m="1 0 0 0 1 0";   r=0 ;;
        90)     m="0 -1 1 1 0 0";  r=90 ;;
        180)    m="-1 0 1 0 -1 1"; r=180 ;;
        270)    m="0 1 0 -1 0 1";  r=270 ;;
        *) return 1 ;;
    esac
    # "x2-vnc small" lays a virtual screen over the panel. It is turned with it, or
    # part of it would stand out beside the panel: with the pointer left there,
    # labwc opens every new window on that screen, in the wrong shape.
    case "$1" in 90|270) small=720x1080 ;; *) small=1080x720 ;; esac
    { wlr-randr | grep -q '^x2-vnc ' &&
        wlr-randr --output "$OUTPUT" --transform "$1" --pos 0,0 \
            --output x2-vnc --custom-mode $small --pos 0,0; } >/dev/null 2>&1 ||
        wlr-randr --output "$OUTPUT" --transform "$1" >/dev/null 2>&1
    # For x2-gestures: which way up the screen is now.
    [ -n "$XDG_RUNTIME_DIR" ] && echo "$1" > "$XDG_RUNTIME_DIR/x2-orientation"
    if [ -w "$RC" ]; then
        sed -e "s|<calibrationMatrix>[^<]*</calibrationMatrix>|<calibrationMatrix>$m</calibrationMatrix>|" \
            -e "s|<tablet rotate=\"[0-9]*\"|<tablet rotate=\"$r\"|" "$RC" > "$RC.x2tmp" \
            && mv "$RC.x2tmp" "$RC"
    fi
    # The split on-screen keyboard has a layout for each shape of the screen, in
    # every language. The list of layouts names the ones that fit; Squeekboard
    # follows it at once.
    case "$1" in
        90|270) from="+split'"; to="+split-tall'" ;;
        *)      from="+split-tall'"; to="+split'" ;;
    esac
    list=$(gsettings get org.gnome.desktop.input-sources sources 2>/dev/null)
    case "$list" in
        *"$from"*) gsettings set org.gnome.desktop.input-sources sources "$(echo "$list" | sed "s/$from/$to/g")" ;;
    esac
    sleep 0.3
    pkill -HUP -x labwc
}

cur=$(wlr-randr 2>/dev/null | awk -v o="$OUTPUT" '/^[^ ]/ { n = $1 } n == o && /^ *Transform:/ { print $2 }')
if [ "$1" = reset ]; then
    if [ "$cur" != normal ] || ! grep -q '<calibrationMatrix>1 0 0 0 1 0</calibrationMatrix>' "$RC" 2>/dev/null; then
        set_orientation normal
    fi
    exit 0
fi

# The cover was just opened in desk mode: x2-dock is still switching the panel on
# (its file goes when that is done), and a turn before then would be lost.
i=0
while [ -e "${XDG_RUNTIME_DIR:-/tmp}/x2-dock.layout" ] && [ $i -lt 20 ]; do sleep 0.5; i=$((i + 1)); done

# The screen may be the right way up already (every opening of the cover starts
# this anew): then nothing is written and labwc is left alone.
last=""
[ "$cur" = normal ] && grep -q '<calibrationMatrix>1 0 0 0 1 0</calibrationMatrix>' "$RC" 2>/dev/null &&
    [ "$(cat "$XDG_RUNTIME_DIR/x2-orientation" 2>/dev/null)" = normal ] && last=normal
monitor-sensor --accel 2>/dev/null | while read -r line; do
    case "$line" in
        *orientation*normal*)    t=normal ;;
        *orientation*left-up*)   t=90 ;;
        *orientation*right-up*)  t=270 ;;
        *orientation*bottom-up*) t=180 ;;
        *) continue ;;
    esac
    [ "$t" = "$last" ] && continue
    last=$t
    set_orientation "$t"
done
EOF
sudo chmod 755 /usr/local/bin/x2-rotate
# Squeekboard only shows itself on text fields when this accessibility key is on.
gsettings set org.gnome.desktop.a11y.applications screen-keyboard-enabled true || true
# On-screen keyboard with Esc, Tab, Ctrl, Alt and arrows in every program:
# Squeekboard's terminal layout, installed as the normal US layout and
# rearranged like a tablet keyboard (Backspace after "p", Enter after "l").
# The files sit next to this script in squeekboard/. "us+split" is the same
# keyboard in two halves for the thumbs (trial, 2026-12-23), a second layout in
# the menu of the keyboard's own layout key; "us+split-tall" is the same for
# portrait, and x2-rotate puts the one that fits into the list. The "ru" files
# are the same three in Russian (2026-12-25).
here=$(dirname "$0")
if [ -e "$here/squeekboard/us.yaml" ]; then
    mkdir -p "$HOME/.local/share/squeekboard/keyboards"
    cp "$here/squeekboard/us.yaml" "$here/squeekboard/us_wide.yaml" "$here/squeekboard/us+split_wide.yaml" "$here/squeekboard/us+split-tall_wide.yaml" \
        "$here/squeekboard/ru_wide.yaml" "$here/squeekboard/ru+split_wide.yaml" "$here/squeekboard/ru+split-tall_wide.yaml" "$HOME/.local/share/squeekboard/keyboards/"
    # Address, mail and terminal fields ask for a layout from a folder of their
    # own; without these links they would get Squeekboard's unsplit one.
    for d in url email terminal; do
        mkdir -p "$HOME/.local/share/squeekboard/keyboards/$d"
        for f in us+split_wide.yaml us+split-tall_wide.yaml ru+split_wide.yaml ru+split-tall_wide.yaml; do
            ln -sf "../$f" "$HOME/.local/share/squeekboard/keyboards/$d/$f"
        done
    done
    # The first in the list is the one in use; a list that is there is left alone.
    case "$(gsettings get org.gnome.desktop.input-sources sources 2>/dev/null)" in
        "@a(ss) []") gsettings set org.gnome.desktop.input-sources sources "[('xkb', 'us+split'), ('xkb', 'ru+split'), ('xkb', 'us'), ('xkb', 'ru')]" || true ;;
    esac
# Narrower gaps between the keys (Squeekboard reads the user's GTK 3 style).
# Left alone if a gtk.css is already there.
mkdir -p "$HOME/.config/gtk-3.0"
[ -e "$HOME/.config/gtk-3.0/gtk.css" ] || cat > "$HOME/.config/gtk-3.0/gtk.css" <<'EOF'
/* x2: narrower gaps between the keys of the on-screen keyboard (Squeekboard's
   own value is 3px around every key). Written by setup-lxqt.sh. */
sq_view sq_button,
sq_view.wide sq_button {
    margin: 1px;
}
EOF
# The blank parts of the split layout, also into a gtk.css that is there already.
grep -q 'sq_button.gap-low' "$HOME/.config/gtk-3.0/gtk.css" || cat >> "$HOME/.config/gtk-3.0/gtk.css" <<'EOF'

/* x2: the blank parts of the split on-screen keyboard layout
   (squeekboard/us+split_wide.yaml): keys that are not drawn. */
sq_button.gap,
sq_button.gap-2,
sq_button.gap-3,
sq_button.gap-low,
sq_button.gap-top,
sq_button.edge,
sq_button.edge-2,
sq_button.edge-top {
    background: none;
    border: none;
    box-shadow: none;
    color: transparent;
}
EOF
else
    echo "   squeekboard/ folder not found next to this script: keyboard layout not installed"
fi

echo "== 4c. desk mode helper: x2-dock (cover closed with an external display)"
sudo tee /usr/local/bin/x2-dock >/dev/null <<'EOF'
#!/bin/sh
# x2-dock: desktop session helper, started from labwc's autostart.
# Written by setup-lxqt.sh. Desk mode: with an external display attached,
# closing the keyboard cover does not put the tablet to sleep (logind's rule
# for a docked lid). This helper then switches the built-in screen off, so
# windows and the panel move to the external display, and switches it back on
# when the cover is opened. If the external display is unplugged while the
# cover is closed, the built-in screen comes back and the tablet goes to sleep,
# as it would have without a display.
# The lid state comes from /run/x2-switchd/state (x2-switchd, which also
# switches the cover's keys and trackpad off while it is closed).
OUTPUT="${X2_OUTPUT:-eDP-1}"
MODE="${X2_MODE:-2160x1440@39.992001Hz}"
SCALE="${X2_SCALE:-1.625}"
DIR=/run/x2-switchd
STATE=$DIR/state
SAVED="${XDG_RUNTIME_DIR:-/tmp}/x2-dock.layout"

lid() { sed -n 's/^lid=//p' "$STATE" 2>/dev/null; }

# Is a display other than the built-in one connected?
external() {
    for c in /sys/class/drm/card*-*; do
        case "$c" in *-"$OUTPUT"|*Writeback*) continue ;; esac
        [ "$(cat "$c/status" 2>/dev/null)" = connected ] && return 0
    done
    return 1
}

# "name x,y" for every enabled output.
layout() {
    wlr-randr 2>/dev/null | awk '
        /^[^ ]/ { name = $1 }
        /^  Enabled: yes/ { on[name] = 1 }
        /^  Position:/ { if (on[name]) print name, $2 }'
}

# The small screen that x2-vnc lays over the built-in one goes first and comes
# back last: windows would move to it, where nobody sees them.
sharing() { command -v x2-vnc >/dev/null 2>&1 && X2_OUTPUT=$OUTPUT x2-vnc "$1" >/dev/null 2>&1; }

screen_off() {
    sharing away
    layout > "$SAVED"
    wlr-randr --output "$OUTPUT" --off >/dev/null 2>&1
}

screen_on() {
    wlr-randr --output "$OUTPUT" --on --mode "$MODE" --scale "$SCALE" >/dev/null 2>&1
    # Put the screens back where they were.
    now=$(layout)
    while read -r name pos; do
        echo "$now" | grep -q "^$name " && wlr-randr --output "$name" --pos "$pos" >/dev/null 2>&1
    done < "$SAVED" 2>/dev/null
    rm -f "$SAVED"
    sharing back
}

# A helper that was stopped while the screen was off: switch it on again.
[ -f "$SAVED" ] && [ "$(lid)" != closed ] && screen_on

off=0
[ -f "$SAVED" ] && off=1
while :; do
    if [ "$(lid)" = closed ]; then
        if external; then
            [ $off = 1 ] || { screen_off; off=1; }
        elif [ $off = 1 ]; then
            screen_on; off=0
            sleep 2
            [ "$(lid)" = closed ] && ! external && systemctl suspend
        fi
        sleep 2     # closed: look again for the display being unplugged
    else
        # It takes some seconds; the cover may have been closed again meanwhile.
        [ $off = 1 ] && { screen_on; off=0; continue; }
        # Open: nothing to watch but the lid.
        if [ -d "$DIR" ]; then
            inotifywait -qq -e moved_to -e close_write -e create "$DIR" 2>/dev/null || sleep 5
        else
            sleep 5
        fi
    fi
done
EOF
sudo chmod 755 /usr/local/bin/x2-dock

echo "== 5. labwc autostart: display mode and scale ($OUTPUT, $MODE, scale $SCALE)"
# x2-idle (see the comments in idle/x2-idle), started by the autostart below.
sudo install -m755 "$here/idle/x2-idle" /usr/local/bin/x2-idle
mkdir -p "$HOME/.config/labwc"
if [ -e "$HOME/.config/labwc/autostart" ] && [ ! -e "$HOME/.config/labwc/autostart.x2-orig" ]; then
    cp -p "$HOME/.config/labwc/autostart" "$HOME/.config/labwc/autostart.x2-orig"
fi
cat > "$HOME/.config/labwc/autostart" <<EOF
# labwc autostart, written by setup-lxqt.sh

# Let D-Bus and systemd user services (portals, etc.) see the Wayland session.
if command -v dbus-update-activation-environment >/dev/null 2>&1; then
    dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE >/dev/null 2>&1
fi

# 2160x1440 panel: scale in the compositor. LXQt's own scaling setting is X11 only.
# 40 Hz mode: about 0.06 W less than 60 Hz when idle (measured 2026-12-16).
# For 60 Hz use --mode 2160x1440@60.001999Hz.
wlr-randr --output $OUTPUT --mode $MODE --scale $SCALE >/dev/null 2>&1 &

# Switch the display off when idle (every attached screen); any input
# switches it back on. The times
# are those of LXQt's Power Management window (Idle tab, "Turn monitor off",
# on battery and on the charger): LXQt cannot switch the display off in this
# session, so x2-idle reads its settings and has swayidle and wlopm do it.
# Measured 2026-12-16: about 1.4 W idle with the display on, 0.43 W with it
# off. LXQt Power Management itself still handles dimming and suspend.
x2-idle >/dev/null 2>&1 &

# Tablet mode helper: on-screen keyboard while the keyboard cover is detached or
# folded back. Needs x2-switchd from setup-hardware.sh; harmless without it.
if command -v x2-tabletmode >/dev/null 2>&1; then
    x2-tabletmode >/dev/null 2>&1 &
fi

# Desk mode: cover closed with an external display attached switches the
# built-in screen off instead of leaving it lit under the cover.
if command -v x2-dock >/dev/null 2>&1; then
    X2_OUTPUT=$OUTPUT X2_MODE=$MODE X2_SCALE=$SCALE x2-dock >/dev/null 2>&1 &
fi

# Bar shown by the volume and brightness keys (x2-osd, x2-volume, x2-brightness).
if command -v x2-osd >/dev/null 2>&1 && command -v wob >/dev/null 2>&1; then
    x2-osd start >/dev/null 2>&1 &
fi

# GTK programs get the font set in LXQt (x2-gtk-font, written further down).
if command -v x2-gtk-font >/dev/null 2>&1; then
    x2-gtk-font >/dev/null 2>&1 &
fi

# Night light back on at login if it was left on (Tablet settings; the helper
# ends at once when it is off). Built with labwc in step 8i.
if command -v x2-nightlight >/dev/null 2>&1; then
    x2-nightlight >/dev/null 2>&1 &
fi
EOF

echo "== 6. lock command under Wayland: x2-lock (swaylock, or a touch locker in tablet mode)"
# swaylock needs a physical keyboard, and no locker can show the on-screen
# keyboard. x2-lock therefore picks the locker when the screen is locked:
#   keyboard attached           -> swaylock (account password)
#   detached, passcode is set   -> peanutbutter (tap sequence on a 3x3 grid)
# "x2-lock set" stores the tap passcode; only the user ever types it.
sudo tee /usr/local/bin/x2-lock >/dev/null <<'EOF'
#!/bin/sh
# x2-lock: lock the screen. Written by setup-lxqt.sh.
#   x2-lock        lock now
#   x2-lock set    choose the touch passcode used while the keyboard is detached
#   x2-lock unset  remove the touch passcode (swaylock is then used always)
#   x2-lock fingerprint off|on   stop or allow unlocking by fingerprint (for
#                  comparing battery use; the log below records which it was)
#   x2-lock fingerprint wake-off|wake-on   stop or allow the touch that wakes
#                  the tablet from sleep and unlocks it in one go
#   x2-lock resleep off|on   stop or allow going back to sleep when the
#                  tablet wakes locked and nothing is touched or typed for
#                  15 seconds, about 20 from the wake (on battery only)
# ~/.cache/x2-lock.log records every lock and unlock with the battery gauge.
DIR="${XDG_CONFIG_HOME:-$HOME/.config}/x2-lock"
PASS="$DIR/passcode"
STATE=/run/x2-switchd/state

case "$1" in
    set)
        echo "Touch passcode: a sequence of taps on a 3x3 grid, numbered like a phone keypad:"
        echo "    1 2 3"
        echo "    4 5 6"
        echo "    7 8 9"
        printf "New passcode (digits 1-9, at least 4): "
        stty -echo; read -r a; stty echo; echo
        printf "Again: "
        stty -echo; read -r b; stty echo; echo
        if [ "$a" != "$b" ]; then echo "They differ. Nothing changed." >&2; exit 1; fi
        case "$a" in
            ""|*[!1-9]*) echo "Use only the digits 1 to 9. Nothing changed." >&2; exit 1 ;;
        esac
        if [ ${#a} -lt 4 ]; then echo "Too short. Nothing changed." >&2; exit 1; fi
        mkdir -p "$DIR" && chmod 700 "$DIR"
        ( umask 077; printf '%s\n' "$a" > "$PASS" )
        echo "Saved. It is used when the screen locks while the keyboard is detached."
        exit 0 ;;
    unset)
        rm -f "$PASS"; echo "Touch passcode removed."; exit 0 ;;
    fingerprint)
        mkdir -p "$DIR"
        case "$2" in
            off) : > "$DIR/no-fingerprint"; echo "Fingerprint unlock is off." ;;
            on)  rm -f "$DIR/no-fingerprint"; echo "Fingerprint unlock is on." ;;
            wake-off) : > "$DIR/no-fingerprint-wake"; echo "Waking and unlocking by a touch on the reader is off." ;;
            wake-on)  rm -f "$DIR/no-fingerprint-wake"; echo "Waking and unlocking by a touch on the reader is on." ;;
            *)   [ -e "$DIR/no-fingerprint" ] && echo off || echo on ;;
        esac
        exit 0 ;;
    resleep)
        mkdir -p "$DIR"
        case "$2" in
            off) : > "$DIR/no-resleep"; echo "Going back to sleep after an unanswered wake is off." ;;
            on)  rm -f "$DIR/no-resleep"; echo "Going back to sleep after an unanswered wake is on." ;;
            *)   [ -e "$DIR/no-resleep" ] && echo off || echo on ;;
        esac
        exit 0 ;;
esac

LOG="${XDG_CACHE_HOME:-$HOME/.cache}/x2-lock.log"
mkdir -p "${LOG%/*}"
note() { echo "$(date '+%F %T') $*" >> "$LOG"; }
# Battery gauge, for working out the draw while locked (see also
# /var/log/x2-sleep.log, which has the readings around every suspend).
BAT=/sys/class/power_supply/sbs-12-000b
batt() { echo "charge_uAh=$(cat $BAT/charge_now 2>/dev/null) current_uA=$(cat $BAT/current_now 2>/dev/null)"; }

# Back to sleep after a wake that nobody follows up (2026-12-18). Things
# other than the owner wake the tablet: the pen being docked, the controller's
# clock, a brush against the fingerprint reader. Until now it then stayed
# awake, locked, for LXQt's idle time (4 minutes). While a lock is up, a
# swayidle started further down runs "x2-lock wake-idle" after every resume;
# that starts a second swayidle, which runs "x2-lock wake-idle-sleep" once
# nothing has been touched or typed for 15 seconds. Any input starts the 15
# seconds again. On battery only, and not with a second screen attached.
# "x2-lock resleep off" turns it off.
# The 15 seconds stand still while the session is frozen. Begun when the clock
# woke the tablet only to hibernate, they ended in the second after the next
# start, and the tablet went to sleep again (2 Jan 2027). So each watch is
# given the time it began, and does nothing if there was a resume since; that
# one has a watch of its own. RESUMED is written by the sleep hook
# (setup-hardware.sh, step 3) at every resume.
RESUMED=/run/x2-last-resume
RSPID="${XDG_RUNTIME_DIR:-/tmp}/x2-lock-resleep.pid"
rs_kill() { # ends the 15-second watch, if one is running
    old=$(cat "$RSPID" 2>/dev/null)
    case "$old" in ""|*[!0-9]*) ;; *)
        [ "$(cat "/proc/$old/comm" 2>/dev/null)" = swayidle ] && kill "$old" 2>/dev/null ;;
    esac
    rm -f "$RSPID"
}
case "$1" in
    wake-idle)
        rs_kill
        [ -e "$DIR/no-resleep" ] && exit 0
        swayidle timeout 15 "x2-lock wake-idle-sleep $(date +%s)" >/dev/null 2>&1 &
        echo $! > "$RSPID"
        exit 0 ;;
    wake-idle-sleep)
        [ "$(cat "$RESUMED" 2>/dev/null)" -gt "$2" ] 2>/dev/null && exit 0
        for d in /sys/class/power_supply/*; do
            [ "$(cat "$d/type" 2>/dev/null)" = Battery ] && continue
            [ "$(cat "$d/online" 2>/dev/null)" = 1 ] && exit 0
        done
        for c in /sys/class/drm/card*-*; do
            case "$c" in *-eDP-1|*Writeback*) continue ;; esac
            [ "$(cat "$c/status" 2>/dev/null)" = connected ] && exit 0
        done
        note "nothing touched or typed for 15 s after the wake: back to sleep $(batt)"
        systemctl suspend
        exit 0 ;;
esac

mode=laptop
[ -r "$STATE" ] && mode=$(sed -n 's/^mode=//p' "$STATE")
havepass=no; [ -s "$PASS" ] && havepass=yes
havepb=no; command -v peanutbutter >/dev/null 2>&1 && havepb=yes
fpuse=off
command -v fprintd-verify >/dev/null 2>&1 && [ ! -e "$DIR/no-fingerprint" ] && fpuse=on
fpwake=off
[ $fpuse = on ] && [ ! -e "$DIR/no-fingerprint-wake" ] && fpwake=on
LOCKSTART=$(date +%s)
note "lock requested: mode=$mode passcode=$havepass peanutbutter=$havepb fingerprint=$fpuse wake=$fpwake $(batt) args='$*'"

# Fingerprint (fprintd; setup-hardware.sh step 11): while the screen is locked,
# a matching finger unlocks it. Password and passcode work as before. The
# watcher stops after 5 wrong fingers, or 5 errors in a row (no reader, no
# finger enrolled).
FPFLAG="${XDG_RUNTIME_DIR:-/tmp}/x2-lock-fingerprint"
PBSTART="${XDG_RUNTIME_DIR:-/tmp}/x2-lock-pbstart"
# The touch that wakes the tablet (2026-12-17). The reader's controller can
# match a finger while the tablet sleeps, and a match wakes it. While
# WAKEMARK exists the sleep hook (x2-battery-log, setup-hardware.sh) arms the
# reader before every sleep and, after the resume, leaves what the controller
# found in WAKE: "match <time>" or "nomatch <time>". Only root can write
# there. A result counts once, only if it is from after this lock began and
# no more than 15 seconds old.
WAKE=/run/x2-fp-wake
WAKEMARK="${XDG_RUNTIME_DIR:-/tmp}/x2-lock-fpwake"
wake_seen=0
wake_fresh() { # sets wake_res and wake_at; true if WAKE holds a result for this lock
    wake_res=; wake_at=
    [ -r "$WAKE" ] || return 1
    read -r wake_res wake_at < "$WAKE" 2>/dev/null
    case "$wake_at" in ""|*[!0-9]*) return 1 ;; esac
    [ "$wake_at" -gt "$LOCKSTART" ] && [ $(( $(date +%s) - wake_at )) -le 15 ]
}
wake_result() { # as wake_fresh, but true only once for each result
    wake_fresh && [ "$wake_at" != "$wake_seen" ] || return 1
    wake_seen=$wake_at
}
fp_pid=
fp_watch() {
    wrong=0; errors=0
    while [ $wrong -lt 5 ] && [ $errors -lt 5 ]; do
        began=$(date +%s)
        if wake_result; then
            out="wake-$wake_res"
            # Let swaylock settle after the resume before it is told to unlock.
            [ "$out" = wake-match ] && pgrep -x swaylock >/dev/null 2>&1 && sleep 0.5
        else
            out=$(fprintd-verify 2>&1)
        fi
        case "$out" in
            wake-nomatch)
                wrong=$((wrong + 1)); errors=0
                note "fingerprint: no match at the wake touch ($wrong)" ;;
            *verify-match*|wake-match)
                if [ "$out" = wake-match ]; then
                    note "fingerprint: match at the wake touch"
                else
                    note "fingerprint: match"
                    # The display may have gone off since; a touch on the
                    # reader is no input to the desktop and leaves it off.
                    x2-idle wake 2>/dev/null
                fi
                if pgrep -x swaylock >/dev/null 2>&1; then
                    pkill -USR1 -x swaylock
                else
                    # The touch locker cannot be told to unlock. Stop it; the
                    # loop below hands the lock to swaylock and unlocks that.
                    # Never stop a locker that has only just started: on
                    # 2026-12-16 labwc crashed twice (SIGSEGV, the whole
                    # session lost) when peanutbutter had aborted after a
                    # resume, was started again, and was stopped one second
                    # later for swaylock to take over.
                    : > "$FPFLAG"
                    age=$(( $(date +%s) - $(cat "$PBSTART" 2>/dev/null || echo 0) ))
                    [ $age -lt 4 ] && sleep $((4 - age))
                    pkill -x peanutbutter
                fi
                return ;;
            *verify-no-match*)
                wrong=$((wrong + 1)); errors=0
                note "fingerprint: no match ($wrong)"
                x2-idle wake 2>/dev/null ;;
            *)
                # An error after a long wait is a suspend or the like, not a
                # broken reader: do not count it, and wait again almost at
                # once (the sleep hook has stopped fprintd and this wait; a
                # touch is ignored until the next wait has begun). Half a
                # second lets the hook finish first. A quick error is the
                # reader's own: count it and leave it two seconds.
                if [ $(( $(date +%s) - began )) -lt 5 ]; then
                    errors=$((errors + 1)); sleep 2
                else
                    errors=0; wake_fresh || sleep 0.5
                fi ;;
        esac
    done
    note "fingerprint: watcher stopped (wrong=$wrong errors=$errors)"
    rm -f "$WAKEMARK"
}
fp_stop() {
    [ -n "$fp_pid" ] || return 0
    pkill -P "$fp_pid" 2>/dev/null
    kill "$fp_pid" 2>/dev/null
    fp_pid=
}
# The watch for a wake that nobody follows up (see "wake-idle" above).
rs_pid=
rs_stop() {
    [ -n "$rs_pid" ] && kill "$rs_pid" 2>/dev/null
    rs_kill
}
trap 'fp_stop; rs_stop; rm -f "$WAKEMARK"; note "lock ended: fingerprint=$fpuse $(batt)"' EXIT
if [ ! -e "$DIR/no-resleep" ] && command -v swayidle >/dev/null 2>&1; then
    swayidle after-resume 'x2-lock wake-idle' >/dev/null 2>&1 &
    rs_pid=$!
fi
if [ $fpuse = on ]; then
    rm -f "$FPFLAG"
    # With the display off x2-idle may be listening to the reader, which takes
    # only one program at a time.
    x2-idle leave-reader 2>/dev/null
    [ $fpwake = on ] && echo "$LOCKSTART" > "$WAKEMARK"
    fp_watch &
    fp_pid=$!
fi

if [ "$mode" = tablet ] && [ $havepass = yes ] && [ $havepb = yes ]; then
    # Peanutbutter 0.5.1 can abort when the tablet suspends and resumes while it
    # is up ("read guard must work: WouldBlock"). The session stays locked when
    # a locker dies, so start it again. Give up and use swaylock only if it keeps
    # failing straight away.
    quick=0
    while [ $quick -lt 3 ]; do
        start=$(date +%s)
        echo "$start" > "$PBSTART"
        PEANUTBUTTER_PASSCODE=$(cat "$PASS") peanutbutter -3 2>> "$LOG"
        rc=$?
        took=$(( $(date +%s) - start ))
        note "peanutbutter exited: status=$rc after ${took}s"
        # A clean exit means it was unlocked.
        [ $rc -eq 0 ] && exit 0
        # A match at the wake touch is on its way to the watcher: give it up
        # to three seconds to raise the flag, so the lock goes straight to
        # swaylock and peanutbutter is not started again only to be stopped.
        if [ $fpuse = on ] && [ ! -e "$FPFLAG" ] && wake_fresh && [ "$wake_res" = match ]; then
            i=0
            while [ $i -lt 30 ] && [ ! -e "$FPFLAG" ]; do sleep 0.1; i=$((i + 1)); done
        fi
        if [ -e "$FPFLAG" ]; then
            rm -f "$FPFLAG"
            note "fingerprint: handing the lock to swaylock to unlock"
            # Give labwc a moment between the lockers (see the note above).
            # -f returns once swaylock holds the lock; USR1 makes it unlock.
            sleep 1
            if swaylock -f; then
                sleep 1
                pkill -USR1 -x swaylock
                exit 0
            fi
            note "swaylock could not take the lock"
        fi
        if [ $took -lt 2 ]; then quick=$((quick + 1)); else quick=0; fi
        note "restarting peanutbutter (quick failures in a row: $quick)"
    done
    note "falling back to swaylock"
fi
note "starting swaylock"
swaylock
exit $?
EOF
sudo chmod 755 /usr/local/bin/x2-lock
# The Session Settings dialog showed no Wayland page, so the key is set directly.
mkdir -p "$HOME/.config/lxqt"
conf="$HOME/.config/lxqt/lxqt.conf"
[ -e "$conf" ] || printf '[General]\n__userfile__=true\n' > "$conf"
[ -e "$conf.x2-orig" ] || cp -p "$conf" "$conf.x2-orig"
if grep -q '^lock_command_wayland=' "$conf"; then
    sed -i 's|^lock_command_wayland=.*|lock_command_wayland=x2-lock|' "$conf"
elif grep -q '^\[Screensaver\]' "$conf"; then
    sed -i '/^\[Screensaver\]/a lock_command_wayland=x2-lock' "$conf"
else
    printf '\n[Screensaver]\nlock_command_wayland=x2-lock\n' >> "$conf"
fi

echo "== 7. brightness keys: let the user change the backlight"
# labwc has built-in bindings for the brightness keys (brightnessctl) and the
# volume keys (pactl). The backlight is writable by group video only.
# Takes effect at the next login (Leave > Logout, or a reboot).
sudo adduser "$(id -un)" video

echo "== 8. labwc settings: keys, trackpad scroll direction, touch and pen mapping"
# Brightness key helper: a ladder with a limit (see the comments in the script).
sudo tee /usr/local/bin/x2-brightness >/dev/null <<'EOF'
#!/bin/sh
# x2-brightness: step the backlight along a ladder, with a limit.
#   x2-brightness up|down        one step (the brightness keys)
#   x2-brightness sun on|off     on: lift the limit and go to full; off: back to
#                                the level before, or to the one chosen since if
#                                that is within the limit; "sun" alone prints it
# The backlight's scale is perceptual (/sys/class/backlight/backlight/scale
# reads "non-linear"): equal steps in the value look like equal steps, while
# the power rises faster and faster. Measured 2026-12-18, idle on battery, in
# mA: off 167, 16: 185, 100: 190, 200: 199, 400: 219, 800: 277, 1200: 362,
# 1600: 477. So the ladder is fine at the dim end, goes in even steps of 100
# from 400, and stops at 1200 of 1600, which looks like three quarters and
# draws 115 mA less than full. "Sun mode" adds 1400 and 1600 for use in
# direct sunlight; it lasts until logout (x2-settings has the switch, and a
# slider that sets the level directly, within the same limit).
# Written by setup-lxqt.sh. Needs write access to the backlight (group video).
D=/sys/class/backlight/backlight
SUN="${XDG_RUNTIME_DIR:-/tmp}/x2-sun"       # there: it is on; in it: the level before
max=$(cat $D/max_brightness); cur=$(cat $D/brightness)
if [ "$1" = sun ]; then
    case "$2" in
        on)  [ -e "$SUN" ] || echo "$cur" > "$SUN"
             echo $max > $D/brightness ;;
        off) cap=$(( 1200 * max / 1600 ))
             before=$(cat "$SUN" 2>/dev/null)
             rm -f "$SUN"
             case "$before" in ''|*[!0-9]*) before=$cap ;; esac
             [ "$before" -gt "$cap" ] && before=$cap
             [ "$before" -lt 1 ] && before=1         # not back to a dark screen
             [ "$cur" -gt "$cap" ] && echo "$before" > $D/brightness ;;
        *)   [ -e "$SUN" ] && echo on || echo off ;;
    esac
    exit 0
fi
# Ladder in 1/1600ths of full brightness; scaled if max is not 1600.
ladder="0 1 8 16 32 64 100 150 200 300 400 500 600 700 800 900 1000 1100 1200"
[ -e "$SUN" ] && ladder="$ladder 1400 1600"
levels=""; n=0
for l in $ladder; do
    v=$(( l * max / 1600 )); [ $l -gt 0 ] && [ $v -lt 1 ] && v=1
    levels="$levels $v"; n=$((n + 1))
done
new=$cur
case "$1" in
    up)   for l in $levels; do [ $l -gt $cur ] && { new=$l; break; }; done ;;
    down) for l in $levels; do [ $l -lt $cur ] && new=$l; done ;;
    *)    echo "usage: x2-brightness up|down|sun [on|off]" >&2; exit 2 ;;
esac
echo $new > $D/brightness
# Show the position on the ladder on the x2-osd bar.
i=0; for l in $levels; do [ $l -ge $new ] && break; i=$((i + 1)); done
command -v x2-osd >/dev/null 2>&1 && x2-osd $((i * 100 / (n - 1)))
EOF
sudo chmod 755 /usr/local/bin/x2-brightness
# Volume keys and the on-screen bar for both kinds of key.
sudo tee /usr/local/bin/x2-osd >/dev/null <<'EOF'
#!/bin/sh
# x2-osd: small on-screen bar for the volume and brightness keys (wob).
# Written by setup-lxqt.sh.
#   x2-osd start   run the bar (from labwc's autostart); it shows on demand
#   x2-osd N       show the bar at N percent
FIFO="${XDG_RUNTIME_DIR:-/tmp}/x2-osd.fifo"
if [ "$1" = start ]; then
    pkill -x wob
    rm -f "$FIFO"; mkfifo -m 600 "$FIFO" || exit 1
    # Opened read-write, so the pipe never closes between writers.
    exec wob <> "$FIFO"
fi
# Without a running bar a write to the pipe would block the key press.
[ -p "$FIFO" ] && pgrep -x wob >/dev/null && echo "$1" > "$FIFO"
exit 0
EOF
sudo tee /usr/local/bin/x2-screenshot >/dev/null <<'EOF'
#!/bin/sh
# x2-screenshot: picture of an area of the screen. Drag out the area with the
# pointer, a finger or the pen; Esc, a plain click or the key again cancels. The picture goes
# to Pictures/Screenshots and to the clipboard. Bound to the fullscreen key
# (4th in the top row, which sends Print). Written by setup-lxqt.sh.
dir="$(xdg-user-dir PICTURES 2>/dev/null || echo "$HOME/Pictures")/Screenshots"
mkdir -p "$dir"
file="$dir/$(date +%Y-%m-%d_%H-%M-%S).png"
# The key again while the selection is open: cancel it.
if pgrep -x slurp >/dev/null 2>&1; then pkill -x slurp; exit 0; fi
area=$(slurp -b 00000066 -c e1e6e6ff -w 2) || exit 0
case "$area" in *" 0x0"|*" 1x1"|"") exit 0 ;; esac
sleep 0.2                                    # let the selection frame go
grim -t png -g "$area" "$file" || exit 1
wl-copy --type image/png < "$file" 2>/dev/null
busctl --user call org.freedesktop.Notifications /org/freedesktop/Notifications \
    org.freedesktop.Notifications Notify susssasa{sv}i \
    x2-screenshot 0 camera-photo "Screenshot saved" "$file (also on the clipboard)" 0 0 4000 >/dev/null 2>&1
EOF
sudo chmod 755 /usr/local/bin/x2-screenshot

sudo tee /usr/local/bin/x2-switcher >/dev/null <<'EOF'
#!/bin/sh
# x2-switcher: open the window switcher and leave it open, as the swipe up
# from the bottom edge does (again: close). It asks x2-gestures, which holds
# Alt and presses Tab. The tasks key does the same without this command
# (x2-gestures reads that key itself); this is for scripts and menus.
# Written by setup-lxqt.sh.
ctl=/run/x2-gestures/ctl
[ -p "$ctl" ] && [ -w "$ctl" ] && echo "${1:-overview}" > "$ctl"
EOF
sudo chmod 755 /usr/local/bin/x2-switcher

sudo tee /usr/local/bin/x2-osk >/dev/null <<'EOF'
#!/bin/sh
# x2-osk [toggle|show|hide]: the on-screen keyboard by hand, for programs that
# never ask for it (Remmina: the text field is at the other end). The keyboard
# button on the panel runs it.
# x2-osk button: feeds that button (panel/x2-shelf.py). Writes the name of its
# icon in tablet mode and an empty line with the keyboard cover on, now and at
# every change: Squeekboard runs only in tablet mode (x2-tabletmode).
# Written by setup-lxqt.sh.
DIR=/run/x2-switchd
OSK="sm.puri.OSK0 /sm/puri/OSK0 sm.puri.OSK0"

icon() {
    if grep -qs '^mode=tablet$' "$DIR/state"; then echo input-keyboard-virtual; else echo; fi
}

# inotifyd calls this script back with "EVENTS DIR FILE" when the state changes.
if [ $# -ge 2 ]; then
    icon
    exit 0
fi
case "${1:-toggle}" in
    button)
        icon
        # In this process's place, so that it ends with the panel.
        [ -d "$DIR" ] && exec inotifyd "$0" "$DIR:y"
        exit 0 ;;
    show) want=true ;;
    hide) want=false ;;
    toggle)
        want=true
        [ "$(busctl --user get-property $OSK Visible 2>/dev/null)" = "b true" ] && want=false ;;
    *)  echo "usage: x2-osk [toggle|show|hide|button]" >&2; exit 2 ;;
esac
exec busctl --user --auto-start=no call $OSK SetVisible b $want
EOF
sudo chmod 755 /usr/local/bin/x2-osk

sudo tee /usr/local/bin/x2-volume >/dev/null <<'EOF'
#!/bin/sh
# x2-volume up|down|mute: volume keys, with the x2-osd bar. Written by
# setup-lxqt.sh. Replaces labwc's built-in pactl bindings (same 5% steps);
# "up" also unmutes, and the volume stops at 100%.
S=@DEFAULT_SINK@
case "$1" in
    up)   pactl set-sink-mute $S 0; pactl set-sink-volume $S +5% ;;
    down) pactl set-sink-volume $S -5% ;;
    mute) pactl set-sink-mute $S toggle ;;
    *)    echo "usage: x2-volume up|down|mute" >&2; exit 2 ;;
esac
v=$(pactl get-sink-volume $S | sed -n 's/^[^/]*\/ *\([0-9]*\)%.*/\1/p' | head -1)
[ -n "$v" ] || exit 0
if [ "$v" -gt 100 ]; then pactl set-sink-volume $S 100%; v=100; fi
case "$(pactl get-sink-mute $S)" in *yes*) v=0 ;; esac
x2-osd "$v"
EOF
sudo chmod 755 /usr/local/bin/x2-osd /usr/local/bin/x2-volume
sudo tee /usr/local/bin/x2-launcher >/dev/null <<'EOF'
#!/bin/sh
# x2-launcher: show the app launcher (fuzzel); a second call closes it.
# Written by setup-lxqt.sh. Bound in labwc's rc.xml to XF86Launch2, which
# x2-gestures sends on a four-finger pinch on the trackpad. In tablet mode
# the panel's start button runs it in place of the start menu (our panel
# build, panel/edit.sh), and it brings the on-screen keyboard with it: fuzzel
# does not ask for one, so the keyboard is told to show, and to go when the
# launcher closes.
command -v fuzzel >/dev/null 2>&1 || exit 0
pkill -x fuzzel && exit 0
mode=$(sed -n 's/^mode=//p' /run/x2-switchd/state 2>/dev/null)
[ "$mode" = tablet ] || exec fuzzel
OSK="sm.puri.OSK0 /sm/puri/OSK0 sm.puri.OSK0"
( sleep 0.3; busctl --user call $OSK SetVisible b true ) >/dev/null 2>&1 &
fuzzel
busctl --user call $OSK SetVisible b false >/dev/null 2>&1
exit 0
EOF
sudo chmod 755 /usr/local/bin/x2-launcher
mkdir -p "$HOME/.config/fuzzel"
cat > "$HOME/.config/fuzzel/fuzzel.ini" <<'EOF'
# fuzzel (app launcher), written by setup-lxqt.sh
[main]
font=Droid Sans:size=13
icon-theme=breeze-dark
terminal=qterminal -e
dpi-aware=no
prompt="> "
width=36
lines=9
horizontal-pad=16
vertical-pad=12
inner-pad=8
line-height=30

[colors]
background=232323f5
text=e1e6e6ff
prompt=808080ff
input=e1e6e6ff
match=8c9bffff
selection=640b0cff
selection-text=ebfdffff
selection-match=ffffffff
border=3c3c3cff

[border]
width=1
radius=8
EOF
mkdir -p "$HOME/.config/wob"
cat > "$HOME/.config/wob/wob.ini" <<'EOF'
# wob (volume and brightness bar), written by setup-lxqt.sh
timeout = 1200
max = 100
width = 320
height = 30
border_size = 1
border_offset = 3
bar_padding = 3
anchor = bottom
margin = 90
background_color = 232323ee
border_color = 3c3c3cff
bar_color = e1e6e6ff
EOF
# Under Wayland, LXQt leaves the power keys to the compositor.
# The cover's lock key is Delete since 19 Dec (keyd, setup-hardware.sh step 2):
# Ctrl+Alt+Delete opens the power menu, Ctrl+Alt+Q locks. (Should the lock key
# ever be bound again: by keysym number, 0x1008ff2d, not by name. libxkbcommon
# has both XF86ScreenSaver and XF86Screensaver, and labwc's case-insensitive
# lookup picks the wrong one.)
if [ -e "$HOME/.config/labwc/rc.xml" ] && [ ! -e "$HOME/.config/labwc/rc.xml.x2-orig" ]; then
    cp -p "$HOME/.config/labwc/rc.xml" "$HOME/.config/labwc/rc.xml.x2-orig"
fi
cat > "$HOME/.config/labwc/rc.xml" <<'EOF'
<?xml version="1.0"?>
<!-- labwc configuration, written by setup-lxqt.sh -->
<labwc_config>
  <keyboard>
    <!-- Keep labwc's built-in bindings (brightness, volume, Alt-Tab, ...). -->
    <default />
    <!-- Power button: x2-gestures times the press (setup-hardware.sh) and
         sends XF86Launch4 for a short one: suspend (LXQt locks the screen
         first); XF86Launch3 when held for 0.8 s: the power menu. The key
         itself does nothing here, so that a long press is not a suspend. -->
    <keybind key="XF86PowerOff">
      <action name="None" />
    </keybind>
    <keybind key="XF86Launch4">
      <action name="Execute" command="systemctl suspend" />
    </keybind>
    <keybind key="XF86Launch3">
      <action name="Execute" command="lxqt-leave" />
    </keybind>
    <!-- Ctrl+Esc: what the panel's start button does (start menu, or the
         launcher in tablet mode). Needs our panel build (panel/edit.sh). -->
    <keybind key="C-Escape">
      <action name="Execute" command="busctl --user call eco.x2.Panel /X2Menu eco.x2.Menu Toggle" />
    </keybind>
    <!-- Brightness keys: x2-brightness steps along its ladder, up to its limit. -->
    <!-- These replace labwc's built-in 10% steps. -->
    <keybind key="XF86MonBrightnessUp">
      <action name="Execute" command="x2-brightness up" />
    </keybind>
    <keybind key="XF86MonBrightnessDown">
      <action name="Execute" command="x2-brightness down" />
    </keybind>
    <!-- Ctrl+Alt+Delete: the power menu. Delete is the cover's lock key
         (top right; keyd, setup-hardware.sh); Ctrl+Alt+Backspace gives the
         same. -->
    <keybind key="C-A-Delete">
      <action name="Execute" command="lxqt-leave" />
    </keybind>
    <!-- Ctrl+Alt+Q: lock the screen. -->
    <keybind key="C-A-q">
      <action name="Execute" command="x2-lock" />
    </keybind>
    <!-- Not keys of any keyboard here: x2-vnc small and full send them, to add
         and remove its small virtual screen. -->
    <keybind key="XF86Launch8">
      <action name="VirtualOutputAdd" output_name="x2-vnc" />
    </keybind>
    <keybind key="XF86Launch9">
      <action name="VirtualOutputRemove" output_name="x2-vnc" />
    </keybind>
    <!-- Volume keys: x2-volume changes the volume and shows the x2-osd bar. -->
    <keybind key="XF86AudioRaiseVolume">
      <action name="Execute" command="x2-volume up" />
    </keybind>
    <keybind key="XF86AudioLowerVolume">
      <action name="Execute" command="x2-volume down" />
    </keybind>
    <keybind key="XF86AudioMute">
      <action name="Execute" command="x2-volume mute" />
    </keybind>
    <!-- Top row of the keyboard cover. Refresh (3rd key): F5 to the program
         in front, which reloads in the browser and the file manager alike.
         Fullscreen (4th; keyd makes it send Print, see setup-hardware.sh):
         screenshot of a chosen area. Tasks (5th): the window switcher. -->
    <keybind key="XF86Reload">
      <action name="Execute" command="wtype -k F5" />
    </keybind>
    <keybind key="Print">
      <action name="Execute" command="x2-screenshot" />
    </keybind>
    <!-- Tasks: x2-gestures reads the key itself and opens or closes the
         switcher (labwc runs no bindings while the switcher is open). The
         binding only keeps the key from reaching programs. -->
    <keybind key="XF86LaunchA">
      <action name="None" />
    </keybind>
    <!-- Four-finger pinch on the trackpad: x2-gestures sends XF86Launch2. -->
    <keybind key="XF86Launch2">
      <action name="Execute" command="x2-launcher" />
    </keybind>
    <!-- x2-gestures presses Esc with Alt held to close the window switcher.
         If the switcher is already closed, this keeps that Esc from programs. -->
    <keybind key="A-Escape">
      <action name="None" />
    </keybind>
    <!-- Two desktops (<desktops> below). Ctrl+Alt+Left or Right: the other
         desktop; with Shift the window in front goes along. x2-gestures
         presses the first two for a four-finger swipe on the trackpad. -->
    <keybind key="C-A-Left">
      <action name="GoToDesktop" to="left" wrap="yes" />
    </keybind>
    <keybind key="C-A-Right">
      <action name="GoToDesktop" to="right" wrap="yes" />
    </keybind>
    <keybind key="C-A-S-Left">
      <action name="SendToDesktop" to="left" follow="yes" wrap="yes" />
    </keybind>
    <keybind key="C-A-S-Right">
      <action name="SendToDesktop" to="right" follow="yes" wrap="yes" />
    </keybind>
    <!-- The window switcher with the windows of both desktops; Alt+Tab shows
         those of the desktop in view. x2-gestures presses Ctrl+Alt+Tab for
         four fingers up on the trackpad, then steps with Alt+Tab. -->
    <keybind key="C-A-Tab">
      <action name="NextWindow" workspace="all" />
    </keybind>
    <keybind key="C-A-S-Tab">
      <action name="PreviousWindow" workspace="all" />
    </keybind>
  </keyboard>
  <!-- Two desktops, so that the panel's switcher (1, 2) has a use. A window
       goes to the other one with the keys above, or from its window menu
       (the icon in the title bar: Workspace). -->
  <desktops number="2" />
  <!-- Title bar: the menu button (three lines, see <theme> below) opens the
       program's own menus (File, Edit, ...), which x2-appmenu builds. The
       application icon beside it keeps labwc's window menu. -->
  <mouse>
    <default />
    <context name="WindowMenu">
      <mousebind button="Left" action="Click">
        <!-- atCursor no: open under the button, not where it was tapped. -->
        <action name="ShowMenu" menu="x2-appmenu" atCursor="no" />
      </mousebind>
    </context>
    <!-- Empty desktop: no menu on a plain click or tap (labwc's default
         opens it; it came up at every click beside a window). A right-click
         still opens it, and so does a long press where x2-gestures turns
         that into a right-click. -->
    <context name="Root">
      <mousebind button="Left" action="Press">
        <action name="None" />
      </mousebind>
    </context>
  </mouse>
  <!-- labwc closes its own menu when a button (or a finger) is let go more
       than this long after the menu opened and not on an entry. The default,
       250 ms, closed the desktop's menu as soon as the finger of the long
       press that opened it was lifted. -->
  <menu>
    <ignoreButtonReleasePeriod>1500</ignoreButtonReleasePeriod>
  </menu>
  <libinput>
    <!-- Trackpad: two-finger scrolling moves the content with the fingers. -->
    <device category="touchpad">
      <naturalScroll>yes</naturalScroll>
    </device>
    <!-- Touchscreen: x2-rotate rewrites this matrix when it rotates the screen,
         so that touches land where the finger is. Identity = landscape. -->
    <device category="touch">
      <calibrationMatrix>1 0 0 0 1 0</calibrationMatrix>
    </device>
  </libinput>
  <!-- Pen: x2-rotate rewrites this angle together with the matrix above. -->
  <tablet rotate="0" />
  <!-- Alt-Tab and the three-finger gestures (x2-gestures): thumbnails, which
       can also be picked by a tap or click. -->
  <windowSwitcher>
    <osd style="thumbnail" />
  </windowSwitcher>
  <!-- Look of labwc's own title bars; colours are in themerc-override. -->
  <theme>
    <name>x2-dark</name>
    <icon>breeze-dark</icon>
    <cornerRadius>6</cornerRadius>
    <!-- Left: the program-menu button, then the application icon (window
         menu). Keep this order: with the icon first, the program menu
         opened at the window's left edge instead of under its button. -->
    <titlebar>
      <layout>menu,icon:iconify,max,close</layout>
    </titlebar>
    <!-- Manrope is installed by setup-lxqt.sh (step 8b). Window titles in
         bold; labwc's menus and the window switcher in the normal weight. -->
    <font place="">
      <name>Manrope</name>
      <size>10</size>
    </font>
    <font place="ActiveWindow">
      <name>Manrope</name>
      <size>10</size>
      <weight>bold</weight>
    </font>
    <font place="InactiveWindow">
      <name>Manrope</name>
      <size>10</size>
      <weight>bold</weight>
    </font>
  </theme>
</labwc_config>
EOF
echo "== 8b. look: dark title bars, icon theme, pointer size, dark GTK apps"
# Costs no memory: these are settings and files, no extra programs run.
# labwc title bars and menus: colours matching LXQt's "Dark" palette.
cat > "$HOME/.config/labwc/themerc-override" <<'EOF'
# labwc theme overrides, written by setup-lxqt.sh
# Dark title bars and menus to match LXQt's "Dark" palette (window #232323,
# text #e1e6e6, highlight #640b0c). Sizes are in unscaled pixels.
border.width: 1
# No padding: the bar is as high as its buttons and the first and last button
# touch the window's edge, so on a maximised window the pointer pushed into a
# top corner of the screen is on the menu button (left) or on close (right).
# The button width also sets the size of the program's icon: labwc 0.20 draws
# it in a box of width minus 2 x (width / 10), here 24, which leaves it room
# above and below in the 32-high bar. A wider button means a bigger icon.
window.titlebar.padding.width: 0
window.titlebar.padding.height: 0
window.active.border.color: #3c3c3c
window.inactive.border.color: #2a2a2a
window.active.title.bg: Solid
window.active.title.bg.color: #2d2d2d
window.inactive.title.bg: Solid
window.inactive.title.bg.color: #232323
window.active.label.text.color: #e1e6e6
window.inactive.label.text.color: #808080
# Title next to the icon, not centred.
window.label.text.justify: Left
# Slightly wider buttons with gaps: easier to hit by finger.
window.button.width: 30
window.button.height: 32
window.button.spacing: 4
window.button.hover.bg.color: #ffffff20
window.button.hover.bg.corner-radius: 4
window.active.button.unpressed.image.color: #e1e6e6
window.inactive.button.unpressed.image.color: #808080
menu.border.color: #3c3c3c
menu.items.bg.color: #232323
menu.items.text.color: #e1e6e6
menu.items.active.bg.color: #640b0c
menu.items.active.text.color: #ebfdff
menu.separator.color: #444444
menu.title.bg.color: #2d2d2d
menu.title.text.color: #e1e6e6
osd.bg.color: #232323
osd.border.color: #3c3c3c
osd.label.text.color: #e1e6e6
osd.window-switcher.style-classic.item.active.border.color: #640b0c
osd.window-switcher.style-classic.item.active.bg.color: #3a3a3a
EOF
# Title bar buttons as SVG (labwc's built-in ones are small 1-bit bitmaps).
tdir="$HOME/.local/share/themes/x2-dark/labwc"
mkdir -p "$tdir"
echo '# x2-dark: button images only. Colours and sizes are in ~/.config/labwc/themerc-override.' > "$tdir/themerc"
x2_button() { # name, svg body
    for state in active:#e1e6e6 inactive:#808080; do
        printf '<svg xmlns="http://www.w3.org/2000/svg" width="30" height="32" viewBox="-2 -3 30 32"><g fill="none" stroke="%s" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">%s</g></svg>\n' \
            "${state#*:}" "$2" > "$tdir/$1-${state%%:*}.svg"
    done
}
x2_button close '<path d="M8 8l10 10M18 8L8 18"/>'
x2_button max '<rect x="8" y="8" width="10" height="10" rx="1"/>'
x2_button max_toggled '<rect x="7.5" y="10.5" width="8" height="8" rx="1"/><path d="M10.5 10.5v-3h8v8h-3"/>'
x2_button iconify '<path d="M8 17.5h10"/>'
# Three lines: the program's menus (x2-appmenu, step 8e).
x2_button menu '<path d="M7.5 9h11M7.5 13h11M7.5 17h11"/>'
cat > "$tdir/close_hover-active.svg" <<'EOF'
<svg xmlns="http://www.w3.org/2000/svg" width="30" height="32" viewBox="-2 -3 30 32"><rect x="1" y="1" width="24" height="24" rx="4" fill="#c0392b"/><g fill="none" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"><path d="M8 8l10 10M18 8L8 18"/></g></svg>
EOF
# Pointer theme and size for labwc and everything started from it.
cat > "$HOME/.config/labwc/environment" <<'EOF'
# labwc environment, written by setup-lxqt.sh
# Pointer theme and size (unscaled pixels; the default is 24).
XCURSOR_THEME=Adwaita
XCURSOR_SIZE=32
# GTK 4 programs (Software, Shortwave): draw with OpenGL. Left to itself
# GTK 4 picks Vulkan, and Software then crashes inside the Vulkan driver for
# this graphics chip (libvulkan_freedreno) when an app's page opens.
GSK_RENDERER=ngl
EOF
# LXQt: icon theme; pointer size for Qt programs (applies at the next login).
conf="$HOME/.config/lxqt/lxqt.conf"
if grep -q '^icon_theme=' "$conf"; then
    sed -i 's|^icon_theme=.*|icon_theme=breeze-dark|' "$conf"
else
    sed -i '/^\[General\]/a icon_theme=breeze-dark' "$conf"
fi
sconf="$HOME/.config/lxqt/session.conf"
[ -e "$sconf" ] || printf '[General]\n__userfile__=true\n' > "$sconf"
grep -q '^\[Mouse\]' "$sconf" || printf '\n[Mouse]\ncursor_size=32\ncursor_theme=Adwaita\n' >> "$sconf"
# GTK programs (Firefox, Remmina, Xournal++): dark, same icons and pointer.
mkdir -p "$HOME/.config/gtk-3.0"
cat > "$HOME/.config/gtk-3.0/settings.ini" <<'EOF'
[Settings]
gtk-application-prefer-dark-theme=1
gtk-icon-theme-name=breeze-dark
gtk-cursor-theme-name=Adwaita
gtk-cursor-theme-size=32
gtk-font-name=Droid Sans 11
EOF
gsettings set org.gnome.desktop.interface color-scheme prefer-dark || true
gsettings set org.gnome.desktop.interface icon-theme breeze-dark || true
gsettings set org.gnome.desktop.interface cursor-size 32 || true
gsettings set org.gnome.desktop.interface font-name 'Droid Sans 11' || true

# GTK programs get LXQt's font (2026-12-18). LXQt's Appearance window sets the
# font for Qt programs only; GTK ones (Software, Shortwave, x2-settings, the
# Bluetooth manager) kept the 'Droid Sans 11' written above after LXQt's font
# was changed. x2-gtk-font reads LXQt's font and writes it where GTK looks:
# the GNOME interface setting (GTK 4 reads it directly; no settings portal
# runs in this session) and gtk-font-name in the settings.ini of GTK 3 and 4.
# labwc's autostart runs it at every login, so a font changed in LXQt reaches
# GTK programs at the next login, or at once with "x2-gtk-font".
sudo tee /usr/local/bin/x2-gtk-font >/dev/null <<'EOF'
#!/bin/sh
# x2-gtk-font: give GTK programs the font set in LXQt (Appearance, Font).
# Written by setup-lxqt.sh; run at login from labwc's autostart. Prints the
# font it applied, as GTK names it.
CONF="${XDG_CONFIG_HOME:-$HOME/.config}"
# LXQt keeps a Qt font description: family,point size,pixel size,style hint,
# weight,italic,...
font=$(awk '/^\[/ { sect = $0 } sect == "[Qt]" && /^font=/ { sub(/^font=/, ""); gsub(/"/, ""); print; exit }' "$CONF/lxqt/lxqt.conf" 2>/dev/null)
[ -n "$font" ] || { echo "x2-gtk-font: no font in $CONF/lxqt/lxqt.conf" >&2; exit 1; }
family=$(echo "$font" | cut -d, -f1)
size=$(echo "$font" | cut -d, -f2)
case "$size" in ""|-*|*[!0-9.]*) size=10 ;; esac
case "$(echo "$font" | cut -d, -f5)" in
    100) weight=" Thin" ;; 200) weight=" Extra-Light" ;; 300) weight=" Light" ;;
    500) weight=" Medium" ;; 600) weight=" Semi-Bold" ;; 700) weight=" Bold" ;;
    800) weight=" Extra-Bold" ;; 900) weight=" Black" ;; *) weight= ;;
esac
italic=; [ "$(echo "$font" | cut -d, -f6)" = 1 ] && italic=" Italic"
name="$family$weight$italic $size"
if command -v gsettings >/dev/null 2>&1; then
    for key in font-name document-font-name; do
        [ "$(gsettings get org.gnome.desktop.interface $key 2>/dev/null)" = "'$name'" ] ||
            gsettings set org.gnome.desktop.interface $key "$name" 2>/dev/null
    done
    # Fixed-width text: "Monospace" is whatever fontconfig gives for it, which
    # is what Qt programs use too (Geist Mono, by ~/.config/fontconfig/fonts.conf);
    # GTK's own default names Adwaita Mono outright. Same size as the font above.
    mono="Monospace $size"
    [ "$(gsettings get org.gnome.desktop.interface monospace-font-name 2>/dev/null)" = "'$mono'" ] ||
        gsettings set org.gnome.desktop.interface monospace-font-name "$mono" 2>/dev/null
fi
# GTK 4 has no settings.ini here until now: start it from GTK 3's (dark, icons, cursor).
[ -e "$CONF/gtk-4.0/settings.ini" ] || { mkdir -p "$CONF/gtk-4.0"; cp "$CONF/gtk-3.0/settings.ini" "$CONF/gtk-4.0/settings.ini" 2>/dev/null || printf '[Settings]\n' > "$CONF/gtk-4.0/settings.ini"; }
for ini in "$CONF/gtk-3.0/settings.ini" "$CONF/gtk-4.0/settings.ini"; do
    [ -e "$ini" ] || continue
    grep -qx "gtk-font-name=$name" "$ini" && continue
    if grep -q '^gtk-font-name=' "$ini"; then
        sed -i "s|^gtk-font-name=.*|gtk-font-name=$name|" "$ini"
    else
        sed -i "/^\[Settings\]/a gtk-font-name=$name" "$ini"
    fi
done
echo "$name"
EOF
sudo chmod 755 /usr/local/bin/x2-gtk-font

# Manrope (a sans-serif font, SIL Open Font License; not packaged) for the
# user to choose in LXQt's Appearance settings. One variable-weight file from
# the Google Fonts repository, checked against the copy installed 2026-12-16.
x2_font_dir="$HOME/.local/share/fonts/manrope"
if [ ! -e "$x2_font_dir/Manrope[wght].ttf" ]; then
    mkdir -p "$x2_font_dir"
    if curl -fsSL -o "$x2_font_dir/Manrope[wght].ttf" 'https://github.com/google/fonts/raw/main/ofl/manrope/Manrope%5Bwght%5D.ttf' &&
        curl -fsSL -o "$x2_font_dir/OFL.txt" 'https://github.com/google/fonts/raw/main/ofl/manrope/OFL.txt' &&
        echo "3ae11c49db0455a3cc33e37d380f20fdb8c7f8b41dc07625c177e3d87a9d6ae6  $x2_font_dir/Manrope[wght].ttf" | sha256sum -c - >/dev/null; then
        fc-cache -f "$HOME/.local/share/fonts"
    else
        echo "   Manrope not installed (download failed, or the file has changed upstream)" >&2
        rm -f "$x2_font_dir/Manrope[wght].ttf"
    fi
fi

# Geist Mono (a fixed-width font, SIL Open Font License; not packaged) for the
# user to choose in the terminal and editors. One variable-weight file from
# the Google Fonts repository, checked against the copy installed 2026-12-17.
x2_mono_font() { # folder  file name  name in the URL  sha256
    x2_font_dir="$HOME/.local/share/fonts/$1"
    [ -e "$x2_font_dir/$2" ] && return 0
    mkdir -p "$x2_font_dir"
    if curl -fsSL -o "$x2_font_dir/$2" "https://github.com/google/fonts/raw/main/ofl/$1/$3" &&
        curl -fsSL -o "$x2_font_dir/OFL.txt" "https://github.com/google/fonts/raw/main/ofl/$1/OFL.txt" &&
        echo "$4  $x2_font_dir/$2" | sha256sum -c - >/dev/null; then
        fc-cache -f "$HOME/.local/share/fonts"
    else
        echo "   $2 not installed (download failed, or the file has changed upstream)" >&2
        rm -f "$x2_font_dir/$2"
    fi
}
x2_mono_font geistmono 'GeistMono[wght].ttf' 'GeistMono%5Bwght%5D.ttf' d00e590b8eb3a59acc329b2d044fd143ae935090b7da33199ebee27cc7de8196

# Manrope 10 for the desktop and Geist Mono for fixed-width text, but only where
# nothing is chosen yet (a fresh system: 27 Dec). To choose others: LXQt's
# Appearance settings, Font; it writes the same two files.
lxqt_conf="$HOME/.config/lxqt/lxqt.conf"
if [ -e "$HOME/.local/share/fonts/manrope/Manrope[wght].ttf" ] &&
    ! sed -n '/^\[Qt\]/,/^\[/p' "$lxqt_conf" 2>/dev/null | grep -q '^font='; then
    mkdir -p "${lxqt_conf%/*}"
    x2_font='font="Manrope,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0"'
    if grep -q '^\[Qt\]' "$lxqt_conf" 2>/dev/null; then
        sed -i "/^\[Qt\]/a $x2_font" "$lxqt_conf"
    else
        printf '\n[Qt]\n%s\n' "$x2_font" >> "$lxqt_conf"
    fi
fi
if [ -e "$HOME/.local/share/fonts/geistmono/GeistMono[wght].ttf" ] && [ ! -e "$HOME/.config/fontconfig/fonts.conf" ]; then
    mkdir -p "$HOME/.config/fontconfig"
    cat > "$HOME/.config/fontconfig/fonts.conf" <<'EOF'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<!-- From setup-lxqt.sh; LXQt's Appearance settings write their own over it. -->
<fontconfig>
  <include ignore_missing="yes">conf.d</include>
  <alias>
    <family>monospace</family>
    <prefer><family>Geist Mono</family></prefer>
  </alias>
</fontconfig>
EOF
fi
x2-gtk-font || true

# The same setting for programs the session starts in the background
# (Software runs as a service of the user's systemd, which does not read
# labwc's environment file).
mkdir -p "$HOME/.config/environment.d"
printf '%s\n' '# GTK 4: OpenGL, not Vulkan (see ~/.config/labwc/environment). From setup-lxqt.sh.' 'GSK_RENDERER=ngl' > "$HOME/.config/environment.d/x2-gtk4.conf"

echo "== 8c. Wi-Fi tray icon, Bluetooth manager on demand"
# Measured 2026-12-16: nm-applet about 40 MB; Bluetooth's applet and tray
# together about 63 MB, so those run only while the manager window is open.
mkdir -p "$HOME/.config/autostart" "$HOME/.local/share/applications"
# X-LXQt-Need-Tray: LXQt's session starts it once the tray is ready. The panel
# claims the tray's name on the bus before it answers there; an applet that asks
# in between never shows its icon (seen on the slower SD card, 25 Dec 2026).
cat > "$HOME/.config/autostart/nm-applet.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Network (tray)
Comment=Written by setup-lxqt.sh: --indicator makes the icon appear in LXQt's tray under Wayland
Exec=nm-applet --indicator
X-LXQt-Need-Tray=true
Icon=nm-device-wireless
NotShowIn=KDE;GNOME;
EOF
cat > "$HOME/.config/autostart/blueman.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Blueman applet (not started at login)
Comment=Written by setup-lxqt.sh: Bluetooth's tray programs use about 63 MB, so they run only while the Bluetooth Manager is open (x2-bluetooth)
Exec=blueman-applet
Hidden=true
EOF
sudo tee /usr/local/bin/x2-bluetooth >/dev/null <<'EOF'
#!/bin/sh
# x2-bluetooth: open the Bluetooth Manager, and stop its helpers afterwards.
# Written by setup-lxqt.sh. blueman-manager starts blueman-applet and
# blueman-tray, which would stay until logout (about 63 MB, measured
# 2026-12-16). Paired devices keep working without them: connections belong to
# bluetoothd. But with no agent (blueman-applet) running, only a trusted device
# may connect by itself, and pairing in blueman does not trust a device (nor
# does pairing again after a removal). So every paired device is trusted when
# the Manager closes, as on a phone (2026-12-20). An untrust in the Manager
# does not last; to stop a device connecting, remove it.
blueman-manager "$@"
bluetoothctl devices Bonded 2>/dev/null | awk '$1 == "Device" { print $2 }' |
while read -r addr; do
    bluetoothctl trust "$addr" >/dev/null 2>&1
done
pkill -f 'blueman-applet|blueman-tray'
exit 0
EOF
sudo chmod 755 /usr/local/bin/x2-bluetooth
# The Wi-Fi icon's menu opens on a right click or a long press (x2-gestures).
# A left-click network list (x2-wifi-menu, x2-tray-click) existed for a few
# hours on 2026-12-16; the owner preferred nm-applet's own menu. Remove it.
sudo rm -f /usr/local/bin/x2-wifi-menu /usr/local/bin/x2-tray-click
# The menu's "Bluetooth Manager" entry starts the wrapper.
sed 's|^Exec=blueman-manager.*|Exec=x2-bluetooth|' /usr/share/applications/blueman-manager.desktop \
    > "$HOME/.local/share/applications/blueman-manager.desktop"

# Reload labwc if it is running.
pkill -HUP -x labwc 2>/dev/null || true

echo "== 8d. memory: leave out the runner and Xwayland at login"
# Measured 2026-12-16: about 45 MB less after login, with the file-manager
# desktop left out too; that one is back (see below).
# - lxqt-runner (19 MB) is not used: fuzzel (x2-launcher) is the launcher.
# - pcmanfm-qt --desktop (32 MB) draws the wallpaper and desktop icons. It was
#   left out until 18 Dec and is started again: right-click or long press on
#   the desktop, "Desktop Preferences", sets the picture or the colour.
# - start-pulseaudio-x11 was the only X11 client and kept Xwayland (29 MB)
#   running. labwc still starts Xwayland when an X11 program is opened.
mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/lxqt-runner.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=lxqt-runner (off)
# The LXQt runner is not used: fuzzel (x2-launcher) is the launcher. Written by setup-lxqt.sh; delete this file to turn it back on.
Hidden=true
EOF
# The file-manager desktop is on again since 18 Dec (owner: a wallpaper, and a
# desktop that does not look like a screen that is off): remove the file that
# kept it from starting.
rm -f "$HOME/.config/autostart/lxqt-desktop.desktop"
cat > "$HOME/.config/autostart/pulseaudio.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=pulseaudio (off)
# start-pulseaudio-x11 only publishes the sound server to X11 programs, and by doing so keeps Xwayland (about 30 MB) running. PulseAudio itself starts on demand. Written by setup-lxqt.sh; delete this file to turn it back on.
Hidden=true
EOF
# A click on the empty desktop now opens labwc's menu. Its built-in menu has
# an Exit entry, so give it a harmless one.
cat > "$HOME/.config/labwc/menu.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!-- labwc menu for a click on the empty desktop, written by setup-lxqt.sh.
     It replaces labwc's built-in menu, which has an Exit entry. -->
<openbox_menu>
  <menu id="root-menu" label="">
    <item label="Applications"><action name="Execute" command="x2-launcher"/></item>
    <item label="Terminal"><action name="Execute" command="qterminal"/></item>
    <item label="Files"><action name="Execute" command="pcmanfm-qt"/></item>
    <item label="Settings"><action name="Execute" command="lxqt-config"/></item>
  </menu>
  <!-- Opened from the title bar's menu button (rc.xml): filled in by x2-appmenu
       each time with the focused program's menus. -->
  <menu id="x2-appmenu" label="" execute="x2-appmenu menu" />
</openbox_menu>
EOF

echo "== 8e. program menus in the title bar button (skip with X2_APPMENU=0)"
# Qt programs (terminal, file manager, ...) give up their menu row; a tap on
# the three-line button in the title bar shows their menus as a dropdown.
# The application icon next to it keeps the window menu. Three parts:
# - the Qt theme plugin "x2lxqt" (LXQt's own plus the menu hand-over), built
#   here from source by appmenu/build-x2lxqt.sh; step 2 selects it;
# - x2-appmenu-name.service, which holds the bus name that makes Qt programs
#   hand their menus over (0.25 MB). Off switch:
#       systemctl --user disable --now x2-appmenu-name
#   Programs started after that have their own menu row again;
# - /usr/local/bin/x2-appmenu, run by labwc (rc.xml and menu.xml above).
# If the plugin ever stops loading after a Qt or LXQt upgrade, programs show
# their menu rows again. Fix: run appmenu/build-x2lxqt.sh once more.
# Firefox and GTK programs are not affected: their button shows "(No menus)".
# The plugin is built once (the build needs the network and about 3.5 GB of
# temporary packages); X2_APPMENU_REBUILD=1 builds it again.
# The same goes for our panel, labwc and quick panel (steps 8h, 8i, 8n). Until 30 Dec
# 2026 they were left alone once they were there, so a second run of this script kept
# an old labwc without its newer patches. Now each build notes what it was made from,
# and one whose sources have changed since, or that has no such note, is built again.
x2_built() { [ ! -e "$here/install/built.sh" ] || sh "$here/install/built.sh" check "$1"; }
x2_plugin=/usr/lib/qt6/plugins/platformthemes/libqtx2lxqt.so
x2_appmenu=on
if [ "${X2_APPMENU:-1}" = 0 ]; then
    x2_appmenu=off
elif [ ! -e "$here/appmenu/x2-appmenu" ]; then
    echo "   appmenu/ folder not found next to this script" >&2
    x2_appmenu=off
elif [ ! -e "$x2_plugin" ] || [ "${X2_APPMENU_REBUILD:-0}" = 1 ] || ! x2_built appmenu; then
    sh "$here/appmenu/build-x2lxqt.sh" || echo "   the x2lxqt plugin was NOT built (see above)" >&2
    [ -e "$x2_plugin" ] || x2_appmenu=off
fi
if [ "$x2_appmenu" = on ]; then
    sudo install -m755 "$here/appmenu/x2-appmenu" /usr/local/bin/x2-appmenu
    mkdir -p "$HOME/.config/systemd/user"
    cat > "$HOME/.config/systemd/user/x2-appmenu-name.service" <<'EOF'
[Unit]
Description=Hold the menu registrar name so Qt programs export their menus (x2-appmenu)

[Service]
ExecStart=/usr/bin/dbus-test-tool black-hole --session --name=com.canonical.AppMenu.Registrar
Restart=on-failure

[Install]
WantedBy=default.target
EOF
    { systemctl --user daemon-reload && systemctl --user enable --now x2-appmenu-name.service; } ||
        echo "   could not start x2-appmenu-name.service now; run: systemctl --user enable --now x2-appmenu-name" >&2
else
    # Off: programs keep their own menu rows, and the title bar has no menu
    # button (it would have nothing to show).
    echo "   program menus stay in the windows"
    systemctl --user disable --now x2-appmenu-name.service 2>/dev/null || true
    sed -i 's|<layout>menu,icon:|<layout>icon:|' "$HOME/.config/labwc/rc.xml"
fi
pkill -HUP -x labwc 2>/dev/null || true

echo "== 8f. \"Opening <program>\" notice while a program starts (skip with X2_LAUNCH_NOTIFY=0)"
# Neither labwc nor the panel shows that a program is loading. The watcher
# x2-launch-notify (see the comments in launch-notify/x2-launch-notify) shows
# a notification when a program with a menu entry starts and closes it when
# its window appears. About 1.5 MB; sleeps until a program starts.
# inotify-tools tells it when a program file is run; wlrctl lists the windows.
# Off switch:  systemctl --user disable --now x2-launch-notify
if [ "${X2_LAUNCH_NOTIFY:-1}" != 0 ] && [ -e "$here/launch-notify/x2-launch-notify" ]; then
    sudo apk add inotify-tools wlrctl
    sudo install -m755 "$here/launch-notify/x2-launch-notify" /usr/local/bin/x2-launch-notify
    mkdir -p "$HOME/.config/systemd/user"
    cat > "$HOME/.config/systemd/user/x2-launch-notify.service" <<'EOF'
[Unit]
Description=Show "Opening <program>" while a program starts (x2-launch-notify)

[Service]
ExecStart=/usr/local/bin/x2-launch-notify
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF
    { systemctl --user daemon-reload && systemctl --user enable x2-launch-notify.service &&
        systemctl --user restart x2-launch-notify.service; } ||
        echo "   could not start x2-launch-notify.service now; run: systemctl --user enable --now x2-launch-notify" >&2
else
    echo "   skipped"
    systemctl --user disable --now x2-launch-notify.service 2>/dev/null || true
fi

echo "== 8g. panel as a shelf (skip with X2_SHELF=0)"
# lxqt-panel, restyled: task buttons are icons only and grouped by program,
# with a line under running programs; flat look in the title bars' greys
# (own LXQt theme x2-dark). In tablet mode also a button for the on-screen
# keyboard (x2-osk), and one for the quick panel (step 8n). All of it is
# settings: panel/x2-shelf.py.
# To change things by hand: right-click or long-press the panel, "Configure
# Panel"; each part of the panel has its own "Configure ..." entry.
# Back to the old panel: copy panel.conf.x2-before-shelf and
# lxqt.conf.x2-before-shelf in ~/.config/lxqt over the files, log in again.
x2_session() {  # stopModule|startModule: only works inside a running session
    busctl --user call org.lxqt.session /LXQtSession org.lxqt.session "$1" s lxqt-panel.desktop >/dev/null 2>&1
}
if [ "${X2_SHELF:-1}" != 0 ] && [ -e "$here/panel/x2-shelf.py" ]; then
    # The panel writes panel.conf itself, so it must not run during the edit.
    x2_panel_was_running=no
    if pgrep -x lxqt-panel >/dev/null && x2_session stopModule; then
        x2_panel_was_running=yes
        sleep 2
    fi
    python3 "$here/panel/x2-shelf.py" || echo "   shelf settings NOT applied" >&2
    [ "$x2_panel_was_running" = yes ] && x2_session startModule
else
    echo "   skipped"
fi

echo "== 8h. our own build of the panel, with fixes (skip with X2_PANEL_FIX=0)"
# With grouping on (8g), a right-click on a window in a group's list showed a
# menu that vanished at once; and a hidden panel (auto-hide) could not be
# brought back by finger. panel/build-x2-panel.sh builds lxqt-panel with both
# fixes (x2-gestures asks this build to show the panel) and installs it as /usr/local/bin/lxqt-panel, which the session finds
# before the packaged /usr/bin/lxqt-panel. Built once (about 3.5 GB of
# temporary packages), and again when a patch has changed (x2_built, step 8e);
# X2_PANEL_FIX_REBUILD=1 builds it again in any case. Since 23 Dec 2026
# it brings its own copy of the tray-menu library in /usr/local/lib/x2-panel:
# with the packaged one the panel crashed on a tap on a network while the
# Wi-Fi menu was being read again (the two panel/dbusmenu-*.patch). It is for
# lxqt-panel 2.4.0 only and does not follow upgrades: after a panel upgrade
# delete /usr/local/bin/lxqt-panel, or the old program keeps running.
if [ "${X2_PANEL_FIX:-1}" != 0 ] && [ -e "$here/panel/build-x2-panel.sh" ]; then
    if [ ! -e /usr/local/bin/lxqt-panel ] || [ ! -e /usr/local/lib/x2-panel/libdbusmenu-lxqt.so.0 ] ||
            [ "${X2_PANEL_FIX_REBUILD:-0}" = 1 ] || ! x2_built panel; then
        sh "$here/panel/build-x2-panel.sh" || echo "   the fixed panel was NOT built; the packaged one stays in use" >&2
    fi
else
    echo "   skipped"
fi

echo "== 8i. labwc's own build: touch fixes, night light (skip with X2_LABWC_FIX=0)"
# libinput cancels every finger on the screen when the pen comes into range,
# and a contact the screen reports as a palm. labwc 0.20.3 has no handler for
# a cancelled touch and keeps that finger for good; from then on a touch on a
# title bar clicks where the pointer was, not where the finger is, until the
# next login. labwc/build-x2-labwc.sh builds labwc with a handler
# (labwc/touch-cancel.patch) and installs it as /usr/local/bin/labwc; the
# launcher of step 2 starts it while its version equals the packaged one's.
# Since 20 Dec 2026 it also carries wlroots 0.20.2 with a patch for the night
# light (the display's colour matrix stands in for the missing gamma table)
# and builds /usr/local/bin/x2-nightlight, which Tablet settings drives; see
# the script's own comments. Since 23 Dec 2026 also with
# labwc/virtual-pointer.patch: a VNC viewer's pointer turns with the screen, and
# since 27 Dec 2026 with labwc/window-fit.patch: windows that are not maximised
# stay on the screen, and keep its full width, when it is turned. Since 28 Dec
# 2026 with labwc/edge-swipe.patch: swipes from the screen's edges that the
# program under the finger does not get, and the panel and the on-screen keyboard
# over a fullscreen window (what the swipes do: x2-gestures, setup-hardware.sh).
# Built once (about 640 MB of temporary packages, a minute or two), and again when
# a patch has changed or a new one has come (x2_built, step 8e);
# X2_LABWC_FIX_REBUILD=1 builds it again. Takes effect at the next login.
# Back to the packaged labwc: sudo rm /usr/local/bin/labwc
if [ "${X2_LABWC_FIX:-1}" != 0 ] && [ -e "$here/labwc/build-x2-labwc.sh" ]; then
    # x2-nightlight missing: a build from before the night light (20 Dec 2026).
    if [ ! -e /usr/local/bin/labwc ] || [ ! -e /usr/local/bin/x2-nightlight ] ||
            [ "${X2_LABWC_FIX_REBUILD:-0}" = 1 ] || ! x2_built labwc; then
        sh "$here/labwc/build-x2-labwc.sh" || echo "   the fixed labwc was NOT built; the packaged one stays in use" >&2
    fi
else
    echo "   skipped"
fi

echo "== 8j. settings window: x2-settings (skip with X2_SETTINGS=0)"
# One window for the switches that are otherwise shell commands: brightness
# and sun mode, refresh rate, rotation lock, charge limit, no idle sleep, what
# is switched off in sleep, the lock's fingerprint options, radios, and a few
# things for troubleshooting (settings/x2-settings has the list). One page, a
# name on the left and a switch, slider or button on the right. It uses GTK 4
# and libadwaita through Python, all installed already (GNOME Software needs
# them); nothing runs once the window is closed. A first version was a list
# in the launcher's window: hard to use and to scroll (owner, 2026-12-18).
# The launcher entry is named after the window's application id, x2.settings,
# so the panel shows its icon. Three of its switches need root: they go through /usr/local/sbin/x2-setting, which takes
# fixed words only, and a sudoers file lets this user run that one program
# without a password.
# System updates (group "Updates", tab Help; since 26 Dec 2026) are installed by
# settings/x2-update, which looks after what apk cannot know: the start-up image,
# our own builds (settings/x2-patches), the cameras after a new kernel. A weekly
# timer looks for updates and shows a notification if there are any. The software
# manager no longer offers system updates (it named none of the packages); it is
# there for finding and installing programs.
# Off switch:  sudo rm /etc/sudoers.d/50-x2-setting /usr/local/sbin/x2-setting
#              /usr/local/sbin/x2-sudoless /usr/share/polkit-1/actions/x2.sudoless.policy
#              /usr/local/bin/x2-settings; rm ~/.local/share/applications/x2.settings.desktop
#   of the battery graphs only:  sudo rm -r /usr/local/share/x2-battery
#   of the updates only:  systemctl --user disable --now x2-updates.timer;
#              sudo rm /usr/local/sbin/x2-update /usr/local/share/x2-patches
#              /usr/share/polkit-1/actions/x2.update.policy; and the software
#              manager as before: gsettings reset org.gnome.software allow-updates
if [ "${X2_SETTINGS:-1}" != 0 ]; then
    sudo install -m755 "$here/settings/x2-setting" /usr/local/sbin/x2-setting
    sudo install -m755 "$here/settings/x2-settings" /usr/local/bin/x2-settings
    # The battery graphs of its tab Power (battery/README.md): two modules that
    # it loads; without them the tab is as before.
    sudo install -D -m644 "$here/battery/x2_battery.py" /usr/local/share/x2-battery/x2_battery.py
    sudo install -D -m644 "$here/battery/x2_battery_chart.py" /usr/local/share/x2-battery/x2_battery_chart.py
    # Sound with the microphone switched off (see settings/x2-pulseaudio):
    # programs start PulseAudio through this wrapper.
    sudo install -m755 "$here/settings/x2-pulseaudio" /usr/local/bin/x2-pulseaudio
    sudo mkdir -p /etc/pulse/client.conf.d
    printf '%s\n' '# From setup-lxqt.sh: see /usr/local/bin/x2-pulseaudio' 'daemon-binary = /usr/local/bin/x2-pulseaudio' | sudo tee /etc/pulse/client.conf.d/50-x2-mic.conf >/dev/null
    # The switch for passwordless sudo (see settings/x2-sudoless): off without
    # a password, on only with it, through the desktop's dialog.
    sudo install -m755 "$here/settings/x2-sudoless" /usr/local/sbin/x2-sudoless
    sudo install -m644 "$here/settings/x2.sudoless.policy" /usr/share/polkit-1/actions/x2.sudoless.policy
    # System updates: looked for without a password, installed only with it.
    sudo install -m755 "$here/settings/x2-update" /usr/local/sbin/x2-update
    sudo install -D -m644 "$here/settings/x2-patches" /usr/local/share/x2-patches
    sudo install -m644 "$here/settings/x2.update.policy" /usr/share/polkit-1/actions/x2.update.policy
    gsettings set org.gnome.software allow-updates false || true
    mkdir -p "$HOME/.config/systemd/user"
    cat > "$HOME/.config/systemd/user/x2-updates.service" <<'EOF'
[Unit]
Description=Look for system updates and say so if there are any (x2-settings remind)

[Service]
Type=oneshot
ExecStart=/usr/local/bin/x2-settings remind
# No network, or a server that does not answer: again in an hour.
Restart=on-failure
RestartSec=1h
EOF
    cat > "$HOME/.config/systemd/user/x2-updates.timer" <<'EOF'
[Unit]
Description=Look for system updates once a week

[Timer]
OnCalendar=weekly
Persistent=true
RandomizedDelaySec=1h

[Install]
WantedBy=timers.target
EOF
    { systemctl --user daemon-reload && systemctl --user enable --now x2-updates.timer; } ||
        echo "   could not start x2-updates.timer now; run: systemctl --user enable --now x2-updates.timer" >&2
    echo "$(id -un) ALL=(root) NOPASSWD: /usr/local/sbin/x2-setting" > /tmp/50-x2-setting
    if sudo visudo -cf /tmp/50-x2-setting >/dev/null; then
        sudo install -m440 -o root -g root /tmp/50-x2-setting /etc/sudoers.d/50-x2-setting
    else
        echo "sudoers line refused by visudo; the menu's root switches will not work" >&2
    fi
    rm -f /tmp/50-x2-setting
    mkdir -p "$HOME/.local/share/applications"
    rm -f "$HOME/.local/share/applications/x2-settings.desktop"
    cat > "$HOME/.local/share/applications/x2.settings.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Tablet settings
Comment=Switches for this tablet: screen, power and sleep, lock, keyboard and pen
Exec=x2-settings
Icon=preferences-system
Categories=Settings;
StartupWMClass=x2.settings
EOF
fi

echo "== 8k. the look: one style for Qt, GTK and labwc, dark or light (skip with X2_LOOK=0)"
# Kvantum themes, adw-gtk3, the settings portal, rounder frames with shadows,
# the launcher, notifications top right, LXQt's own menus (start menu, panel
# and tray menus, power menu) and the desktop's labels in the same look, and
# x2-appearance (the "Dark look" switch in x2-settings). It comes after 8g,
# which writes the theme file this adds to. All of it is in look/install-look.sh, with the
# reasons; the Kvantum themes were made on 18 Dec 2026 from KvMojave and
# KvMojaveLight (package kvantum-themes, not needed afterwards).
if [ "${X2_LOOK:-1}" != 0 ]; then
    sh "$here/look/install-look.sh"
fi

echo "== 8l. share the screen over VNC (skip with X2_VNC=0); viewers for text and Markdown"
# x2-vnc shares the screen on the tailnet and on the networks marked in Tablet
# settings ("Share on this network"), encrypted and
# with a password the owner sets. Off until "x2-vnc on"; from then on it starts
# at every login. The off switch is in vnc/install-vnc.sh.
if [ "${X2_VNC:-1}" != 0 ]; then
    sh "$here/vnc/install-vnc.sh"
fi
mkdir -p "$HOME/.local/share/applications"
# .txt opens in Mousepad; .md opens formatted, in Firefox (mdview/x2-mdview).
# To edit a .md file: "Open with", Mousepad.
sudo install -m755 "$here/mdview/x2-mdview" /usr/local/bin/x2-mdview
cat > "$HOME/.local/share/applications/x2-mdview.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Markdown viewer
Comment=Show a Markdown file formatted, in Firefox
Exec=/usr/local/bin/x2-mdview %F
Icon=text-markdown
MimeType=text/markdown;
NoDisplay=true
EOF
gio mime text/plain org.xfce.mousepad.desktop >/dev/null || true
gio mime text/markdown x2-mdview.desktop >/dev/null || true

echo "== 8m. start the panel again when it has lost the session bus (skip with X2_PANEL_CHECK=0)"
# Now and then the panel loses its connection to the session bus and goes on
# running, with a tray that no longer changes. x2-panel-check (see the comments
# in panel/x2-panel-check) has LXQt's session start it again after 10 s. It
# sleeps until the bus tells it that the panel's name has gone.
# Off switch:  systemctl --user disable --now x2-panel-check
if [ "${X2_PANEL_CHECK:-1}" != 0 ] && [ -e "$here/panel/x2-panel-check" ]; then
    sudo install -m755 "$here/panel/x2-panel-check" /usr/local/bin/x2-panel-check
    mkdir -p "$HOME/.config/systemd/user"
    cat > "$HOME/.config/systemd/user/x2-panel-check.service" <<'EOF'
[Unit]
Description=Start the panel again when it has lost the session bus (x2-panel-check)

[Service]
ExecStart=/usr/local/bin/x2-panel-check
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF
    { systemctl --user daemon-reload && systemctl --user enable x2-panel-check.service &&
        systemctl --user restart x2-panel-check.service; } ||
        echo "   could not start x2-panel-check.service now; run: systemctl --user enable --now x2-panel-check" >&2
else
    echo "   skipped"
    systemctl --user disable --now x2-panel-check.service 2>/dev/null || true
fi

echo "== 8n. the quick panel: tiles and sliders behind a button in the panel (skip with X2_QUICK=0)"
# x2-quick (quick/, with its README.md): a window that the button beside the volume
# opens (step 8g adds the button); the switches in it are those of x2-settings
# (step 8j). Nothing of it runs while it is closed. Built once, with about 100
# temporary packages (600 MB) and gtk4-layer-shell, which stays (137 KiB), and
# again when its source has changed (x2_built, step 8e);
# X2_QUICK_REBUILD=1 builds it again. If GTK is updated to a new major version,
# build it again too.
# To take it out: right-click the button, "Remove"; sudo rm /usr/local/bin/x2-quick
# /usr/local/libexec/x2-quick-child; sudo apk del gtk4-layer-shell adwaita-icon-theme
# (the second stays while Xournal++ needs it); and X2_QUICK=0
# from then on.
if [ "${X2_QUICK:-1}" != 0 ] && [ -e "$here/quick/build-x2-quick.sh" ]; then
    if [ ! -e /usr/local/bin/x2-quick ] || [ "${X2_QUICK_REBUILD:-0}" = 1 ] || ! x2_built quick; then
        sh "$here/quick/build-x2-quick.sh" || echo "   the quick panel was NOT built; its button does nothing. Again: sh quick/build-x2-quick.sh" >&2
    fi
    # x2-settings once more, under a name of its own: x2-launch-notify (step 8f) takes
    # a start of the other for an opening of Tablet settings. Always the same file.
    sudo install -D -m755 "$here/settings/x2-settings" /usr/local/libexec/x2-quick-child
else
    echo "   skipped"
fi

echo "== 9. make it the session tinydm starts at boot"
echo "previous session: $(readlink -f /var/lib/tinydm/default-session.desktop 2>/dev/null || echo none)"
sudo tinydm-set-session -f -s /usr/share/wayland-sessions/lxqt-labwc.desktop

echo
echo "Done. Start it now with:  sudo systemctl restart tinydm"
echo "Fall back to stock X11 LXQt with:"
echo "  sudo tinydm-set-session -f -s /usr/share/xsessions/lxqt.desktop && sudo systemctl restart tinydm"
echo "Session log: ~/.local/state/tinydm.log"
