#!/bin/sh
# setup-hardware.sh: hardware fixes for the HP Chromebook x2 11 (google-coachz), Nura v26.12.
#
# Run ON THE TABLET as the normal user, with sudo available:
#     sh setup-hardware.sh
#
# Safe to run again. Written 2026-12-15 during Phase 4; replayed in Phase 6.
set -eu

echo "== 1. diagnostic and hardware packages"
sudo apk add libinput-tools evtest mesa-utils bluez iio-sensor-proxy libwacom xournalpp
sudo systemctl enable --now bluetooth

echo "== 2. trackpad: stop keyd from grabbing it"
# keyd 2.6.0 grabs the keyboard cover's trackpad together with its keyboard and
# re-sends it as an absolute pointer, so the pointer jumps on every touch.
# keyd's config is regenerated at each boot by cros-keyboard-map.service
# (/etc/keyd/default.conf -> /tmp/cros-keymap/keyd.conf), so the exclusion is
# re-added after every generation by a small script and a systemd drop-in.
#
# TRACKPAD_ID is keyd's id for the trackpad half of "Google Inc. Hammer".
# Find it with:  journalctl -b -u keyd | grep "appears to be a trackpad"
TRACKPAD_ID="${TRACKPAD_ID:-18d1:504c:8df29ce8}"

sudo mkdir -p /usr/local/sbin
sudo tee /usr/local/sbin/x2-keyd-exclude-trackpad >/dev/null <<EOF
#!/bin/sh
# Changes to keyd's generated map: keeps keyd off the keyboard cover's
# trackpad, fullscreen key = Print, F keys by position, search key = Caps Lock,
# lock key = Delete.
# See setup-hardware.sh.
conf=/tmp/cros-keymap/keyd.conf
id="$TRACKPAD_ID"
[ -f "\$conf" ] || exit 0
grep -q -x -e "-\$id" "\$conf" || sed -i "/^\\[ids\\]/a -\$id" "\$conf"
# The fullscreen key (4th in the top row) sends Print, not F11: labwc binds
# Print to a screenshot of a chosen area (x2-screenshot, setup-lxqt.sh).
sed -i "/^\\[main\\]/,/^\\[meta\\]/{s/^f4 = f11\$/f4 = sysrq/;s/^zoom = f11\$/zoom = sysrq/}" "\$conf"
# With the search key held, the top row gives F1 to F10 by position. The
# stock map goes by what is printed on a key and keeps F2 for a "forward" key
# this cover lacks, so refresh (2nd key) was F3 and the 5th key (camera, which
# sends Print) gave nothing.
# Ctrl+Alt with a top-row key does the same. The stock map switches to a text
# console there (Ctrl+Alt+F1...), and coming back from one left the desktop
# without its panel and scaling until a reboot (2026-12-16). A keyboard with
# real F keys still switches consoles.
# The search key sits where Caps Lock is on other keyboards: a tap toggles
# Caps Lock, held it is still the modifier it was (search + top row = F keys).
# x2-switchd shows Caps Lock on the charging light.
grep -q "^leftmeta = " "\$conf" || sed -i "/^\\[main\\]\$/a leftmeta = overload(meta, capslock)" "\$conf"
# The lock key (top right) is Delete, which this keyboard lacks: programs get
# a Delete key and Ctrl+Alt+Delete opens the power menu (labwc's rc.xml,
# setup-lxqt.sh). The stock map sent the lock key as "coffee"
# (XF86ScreenSaver). Search+Backspace is Delete too, as on ChromeOS. The
# screen is locked with Ctrl+Alt+Q or from the power menu.
sed -i "/^\\[main\\]/,/^\\[meta\\]/{s/^f13 *= *coffee\$/f13 = delete/;s/^sleep *= *coffee\$/sleep = delete/}" "\$conf"
sed -n "/^\\[meta\\]\$/,/^\\[/p" "\$conf" | sed 1d | grep -q "^backspace = " || sed -i "/^\\[meta\\]\$/a backspace = delete" "\$conf"
for layer in meta control+alt; do
    grep -q "^\\[\$layer\\]\$" "\$conf" || continue
    # the layer's lines: from its header to the next header (or the end)
    range="/^\\[\$layer\\]\$/,/^\\[/"
    [ "\$layer" = control+alt ] && range="/^\\[\$layer\\]\$/,\\\$"
    sed -n "\$range p" "\$conf" | grep -q "^sysrq = " || sed -i "\$range s/^scale = .*\$/&\\nsysrq = f5/" "\$conf"
    sed -i "\$range {s/^back = .*\$/back = f1/;s/^refresh = .*\$/refresh = f2/;s/^zoom = .*\$/zoom = f3/;s/^scale = .*\$/scale = f4/;s/^sysrq = .*\$/sysrq = f5/;s/^brightnessdown = .*\$/brightnessdown = f6/;s/^brightnessup = .*\$/brightnessup = f7/;s/^mute = .*\$/mute = f8/;s/^volumedown = .*\$/volumedown = f9/;s/^volumeup = .*\$/volumeup = f10/}" "\$conf"
done
EOF
sudo chmod 755 /usr/local/sbin/x2-keyd-exclude-trackpad

sudo mkdir -p /etc/systemd/system/cros-keyboard-map.service.d
sudo tee /etc/systemd/system/cros-keyboard-map.service.d/10-x2-trackpad.conf >/dev/null <<'EOF'
# Keep keyd away from the keyboard cover's trackpad. See setup-hardware.sh.
[Service]
ExecStartPost=/usr/local/sbin/x2-keyd-exclude-trackpad
EOF
sudo systemctl daemon-reload

# Apply now as well, without waiting for a reboot.
sudo /usr/local/sbin/x2-keyd-exclude-trackpad
sudo keyd reload
sleep 1
journalctl -b -u keyd --no-pager | grep -E "Hammer" | tail -2

echo "== 3. battery log at every suspend and resume"
# Appends the fuel gauge reading to /var/log/x2-sleep.log before and after each
# sleep, so sleep drain can be worked out exactly. systemd-sleep on this release
# only runs hooks from /usr/lib/systemd/system-sleep.
sudo tee /usr/lib/systemd/system-sleep/x2-battery-log >/dev/null <<'EOF'
#!/bin/sh
# Logs the battery gauge reading at every suspend and resume, to measure sleep drain.
# Written by setup-hardware.sh. $1 = pre|post, $2 = suspend|hibernate|...
# fp_watch: 1 if the lock screen's fingerprint watcher is running (x2-lock);
# fp_mode: what the fingerprint controller is doing (0x0 idle, 0x40 matching).
B=/sys/class/power_supply/sbs-12-000b
# "check" (run by a timer eight seconds after each resume, see the end): is
# the session running again? Process states: S sleeping (normal), R running,
# T stopped, D blocked. frozen=1 means the cgroup freezer still holds it.
# Added after 2026-12-16, when swaylock showed its white screen after a resume
# and took no input, with nothing in any log.
if [ "$1" = check ]; then
    # Backstop for the cover's power cut: x2-switchd must be running by now.
    [ -e /run/x2-cover-off ] || pkill -CONT -x x2-switchd 2>/dev/null
    procs=
    for p in labwc swaylock peanutbutter fprintd-verify lxqt-session; do
        pid=$(pgrep -x "$p" 2>/dev/null | head -1)
        [ -n "$pid" ] && procs="$procs $p=$(sed 's/^.*) //' /proc/$pid/stat 2>/dev/null | cut -d' ' -f1)"
    done
    cg=
    for f in /sys/fs/cgroup/user.slice/cgroup.events /sys/fs/cgroup/user.slice/user-*.slice/cgroup.events /sys/fs/cgroup/user.slice/user-*.slice/session-*.scope/cgroup.events; do
        [ -r "$f" ] && cg="$cg $(basename "$(dirname "$f")"):$(sed -n 's/^frozen //p' "$f")"
    done
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) resume-check procs:$procs frozen:$cg" >> /var/log/x2-sleep.log
    # The backlight, now that a dimmed screen is lit again (x2-awake-log).
    [ -x /usr/local/sbin/x2-awake-log ] && /usr/local/sbin/x2-awake-log light
    exit 0
fi
# Counters of the devices that may wake the tablet (used further down).
wk() { for d in /sys/class/wakeup/wakeup*; do echo "$(cat "$d/name" 2>/dev/null) $(cat "$d/event_count" 2>/dev/null)"; done; }
# Keyboard cover: its power was cut for the sleep (see the end of this file).
# Give it back first thing, so the keys return a second or two after the wake.
# x2-switchd is let run again three seconds later, when the cover is back on
# USB, so the desktop never sees the cover as gone.
if [ "$1" = post ] && [ -e /run/x2-cover-off ]; then
    # Read the wake counters first: the controller reports the cover's return
    # as events of its own, which would pass for a wake by the power button.
    wk > /run/x2-wakeup.post 2>/dev/null
    /usr/local/sbin/ectool basestate reset >/dev/null 2>&1
    rm -f /run/x2-cover-off
    systemd-run --quiet --collect --on-active=3 --timer-property=AccuracySec=200ms /usr/bin/pkill -CONT -x x2-switchd 2>/dev/null || pkill -CONT -x x2-switchd
fi
# Bluetooth: switched off for the sleep (see the end of this file); back on.
if [ "$1" = post ] && [ -e /run/x2-bt-off ]; then
    rfkill unblock bluetooth 2>/dev/null
    rm -f /run/x2-bt-off
fi
# The touch that wakes the tablet and unlocks it (2026-12-17). The reader's
# controller can match a finger while the tablet sleeps; a match or a failed
# read wakes it. While a lock that wants this is up (x2-lock leaves
# /run/user/<id>/x2-lock-fpwake), arm the reader before the sleep and keep the
# time stamp of its last read. After the resume a new time stamp means it read
# a finger during the sleep: leave "match <time>" or "nomatch <time>" in
# /run/x2-fp-wake for x2-lock, before the fingerprint wait is restarted below.
# With the lid closed the reader is not armed, and a wait of the lock screen's
# own that is still on is ended: things pressing on the reader woke the closed
# tablet (19 and 21 Dec 2026). Opening the lid wakes it then, and the lock
# screen waits for a finger as after any wake. A tablet that is closed only
# after it fell asleep keeps its armed reader until the next wake.
# fp_wake in the log line: armed, match, nomatch, none (armed, nothing read),
# lid (not armed, the lid was closed).
FP="/usr/local/sbin/ectool --name=cros_fp"
fpt0() { sed -n 's/^FP stats (t0=\([0-9]*\) us).*/\1/p'; }
fwk=-
if [ "$1" = pre ]; then
    rm -f /run/x2-fp-wake /run/x2-fp-wake.pre
    if [ "$2" = hibernate ] || [ ! -x /usr/local/sbin/ectool ]; then
        :
    elif grep -qs '^lid=closed' /run/x2-switchd/state; then
        $FP fpmode reset >/dev/null 2>&1 && fwk=lid
    elif ls /run/user/*/x2-lock-fpwake >/dev/null 2>&1; then
        $FP fpmode match >/dev/null 2>&1 && $FP fpstats 2>/dev/null | fpt0 > /run/x2-fp-wake.pre && fwk=armed
    fi
elif [ "$1" = post ] && [ -s /run/x2-fp-wake.pre ]; then
    fps=$($FP fpstats 2>/dev/null)
    fpn=$(echo "$fps" | fpt0)
    fwk=none
    if [ -n "$fpn" ] && [ "$fpn" != "$(cat /run/x2-fp-wake.pre)" ]; then
        case "$fps" in
            *"(finger: -1)"*|*"matching time: Invalid"*) fwk=nomatch ;;
            *"(finger: "[0-9]*) fwk=match ;;
        esac
    fi
    case $fwk in match|nomatch) echo "$fwk $(date +%s)" > /run/x2-fp-wake ;; esac
    rm -f /run/x2-fp-wake.pre
fi
fpw=0; pgrep -x fprintd-verify >/dev/null 2>&1 && fpw=1
fpm=
[ -x /usr/local/sbin/ectool ] && fpm=$(/usr/local/sbin/ectool --name=cros_fp fpmode 2>/dev/null | sed -n 's/^FP mode: (\(0x[0-9a-f]*\)).*/\1/p')
echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $1 $2 charge_now_uAh=$(cat $B/charge_now 2>/dev/null) voltage_now_uV=$(cat $B/voltage_now 2>/dev/null) capacity=$(cat $B/capacity 2>/dev/null) status=$(cat $B/status 2>/dev/null) current_now_uA=$(cat $B/current_now 2>/dev/null) fp_watch=$fpw fp_mode=$fpm fp_wake=$fwk" >> /var/log/x2-sleep.log
# Software side: what ran while the tablet was awake (x2-awake-log, below in
# setup-hardware.sh). Before a sleep it writes the awake lines for the period
# that ends here; after a resume it keeps the counters the next one starts
# from (at the end of this file, so the 0.4 s it takes does not hold up the
# fingerprint restart).
[ "$1" = pre ] && [ -x /usr/local/sbin/x2-awake-log ] && /usr/local/sbin/x2-awake-log report
# What state the hardware is in as the tablet goes to sleep, to set beside the
# drain of each sleep (added 2026-12-17 after one sleep at 21.6 mA against the
# usual 16): cover and lid (from x2-switchd), Wi-Fi and Bluetooth, USB devices
# other than hubs, whether the cover keeps its power, the pen's charger,
# and the seconds since the last resume. bt: on, off (it was off already),
# off-for-sleep (on, and switched off for this sleep at the end of this file).
if [ "$1" = pre ]; then
    sw=$(tr '\n' ' ' < /run/x2-switchd/state 2>/dev/null)
    wifi=off; bt=off
    for r in /sys/class/rfkill/rfkill*; do
        [ "$(cat "$r/soft" 2>/dev/null)" = 0 ] || continue
        case "$(cat "$r/type" 2>/dev/null)" in wlan) wifi=on ;; bluetooth) bt=on ;; esac
    done
    [ $bt = on ] && [ -e /etc/x2-bt-off-in-sleep ] && [ "$2" != hibernate ] && bt=off-for-sleep
    if [ $wifi = on ]; then
        case "$(iw dev wlan0 link 2>/dev/null)" in Connected*) wifi=connected ;; *) wifi=not-connected ;; esac
    fi
    usb=0
    for d in /sys/bus/usb/devices/*; do
        [ -r "$d/bDeviceClass" ] && [ "$(cat "$d/bDeviceClass")" != 09 ] && usb=$((usb + 1))
    done
    # The keyboard cover in this sleep: powered, off (cut below), or - (not attached).
    cs=-
    if grep -qs '^base=attached' /run/x2-switchd/state; then
        cs=powered; [ -e /etc/x2-cover-off-in-sleep ] && [ "$2" != hibernate ] && cs=off
    fi
    pen=$(cat /sys/class/power_supply/peripheral0/status 2>/dev/null | tr ' ' '-')
    since=boot
    [ -r /run/x2-last-resume ] && since=$(( $(date +%s) - $(cat /run/x2-last-resume) ))
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) sleep-state ${sw}wifi=$wifi bt=$bt usb=$usb cover=$cs pen=${pen:-none} since_resume=$since" >> /var/log/x2-sleep.log
fi
# What woke the tablet: the kernel keeps a counter of events for every device
# that may wake it (/sys/class/wakeup). Keep the counters before the sleep and
# log those that moved by the time of the resume, e.g.
# "wake-sources spi6.0+1 a80000.spi:ec@0:keyboard-controller+1". This kernel
# has no /sys/power/pm_wakeup_irq. Added 2026-12-16 after two wakes with the
# cover closed that nothing explained.
if [ "$1" = pre ]; then
    rm -f /run/x2-wakeup.post
    wk > /run/x2-wakeup.pre 2>/dev/null
elif [ "$1" = post ] && [ -r /run/x2-wakeup.pre ]; then
    moved=$({ cat /run/x2-wakeup.post 2>/dev/null || wk; } | while read -r n c; do
        o=$(awk -v n="$n" '$1 == n { print $2; exit }' /run/x2-wakeup.pre)
        [ -n "$o" ] && [ -n "$c" ] && [ "$c" -gt "$o" ] && printf ' %s+%s' "$n" "$((c - o))"
    done)
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) wake-sources${moved:- none}" >> /var/log/x2-sleep.log
    rm -f /run/x2-wakeup.post
fi
# After a resume, give the lock screen's fingerprint wait a clean start: stop
# fprintd and end the waiting fprintd-verify; x2-lock starts a new one half
# a second later, which starts fprintd afresh and arms the sensor.
# 2026-12-16: a suspend that began in the same second as the lock left the
# sensor unarmed for the whole lock. Ending only fprintd-verify was worse:
# fprintd kept the device "busy" and every new wait failed.
if [ "$1" = post ]; then
    if pgrep -x fprintd-verify >/dev/null 2>&1; then
        systemctl stop fprintd.service 2>/dev/null
        pkill -x fprintd-verify 2>/dev/null
    fi
    # The kernel turns the accelerometer interrupts back on at every resume.
    [ -x /usr/local/sbin/x2-sensor-quiet ] && /usr/local/sbin/x2-sensor-quiet
    [ -x /usr/local/sbin/x2-awake-log ] && /usr/local/sbin/x2-awake-log snap
    date +%s > /run/x2-last-resume
    systemd-run --quiet --collect --on-active=8 --timer-property=AccuracySec=1s "$0" check 2>/dev/null
fi
# Charge cap (step 5): its watcher does not run during a sleep. Where the
# embedded controller has no limit of its own, this ends the charging now if
# the battery is at the lower limit or above; from below, it charges on, past
# the cap, until the next wake. Before a hibernation too: the controller stays
# on while the tablet is off.
[ "$1" = pre ] && [ -x /usr/local/sbin/x2-charge-cap ] && /usr/local/sbin/x2-charge-cap sleep
# Keyboard cover: cut its power for the sleep (2026-12-17). Attached, it costs
# about 3.5 to 6 mA asleep, and it keeps its power even when it may not wake
# the tablet. The embedded controller can be told the cover is gone, which
# switches its supply off ("basestate detach"); "basestate reset" after the
# resume (top of this file) lets the controller find it again. x2-switchd is
# stopped first and stays stopped until the cover is back, so the desktop does
# not go to tablet mode and back at every sleep. With the cover off a key
# press cannot wake the tablet: the lid, the power button and the fingerprint
# reader do. Only while /etc/x2-cover-off-in-sleep exists.
# Done with the cover detached too: left to itself the controller notices a
# cover being attached during the sleep, powers it and wakes the tablet. Told
# "detach", it looks for the cover only when asked again after the resume.
# Not before a hibernation: the tablet powers off, and the cover's keys are
# wanted at the passphrase prompt of the start that follows.
if [ "$1" = pre ] && [ "$2" != hibernate ] && [ -e /etc/x2-cover-off-in-sleep ] && [ -x /usr/local/sbin/ectool ]; then
    pkill -STOP -x x2-switchd 2>/dev/null
    : > /run/x2-cover-off
    if ! /usr/local/sbin/ectool basestate detach >/dev/null 2>&1; then
        rm -f /run/x2-cover-off
        pkill -CONT -x x2-switchd 2>/dev/null
    fi
    # The controller reports the cover's going as events too: let them arrive,
    # then take the wake counters again so they are not counted as the wake.
    sleep 0.3
    wk > /run/x2-wakeup.pre 2>/dev/null
fi
# Bluetooth off for the sleep (2026-12-18), if it is on: nothing uses it while
# the tablet sleeps and no Bluetooth device is meant to wake it. Switched on
# again first thing after the resume (top of this file); paired devices
# reconnect by themselves. Only while /etc/x2-bt-off-in-sleep exists. What it
# saves is not measured yet: compare sleeps with bt=on and bt=off-for-sleep.
if [ "$1" = pre ] && [ "$2" != hibernate ] && [ -e /etc/x2-bt-off-in-sleep ]; then
    for r in /sys/class/rfkill/rfkill*; do
        [ "$(cat "$r/type" 2>/dev/null)" = bluetooth ] && [ "$(cat "$r/soft" 2>/dev/null)" = 0 ] || continue
        : > /run/x2-bt-off
        rfkill block bluetooth 2>/dev/null || rm -f /run/x2-bt-off
        break
    done
fi
# Hibernation by itself (2026-12-18), on battery only, while
# /etc/x2-auto-hibernate exists (it holds hours= and percent=): after that
# many hours asleep, or once the battery is down to that percentage, the
# tablet hibernates. Asleep it can do nothing by itself, so before each sleep
# the clock chip is set to wake it: at the end of the hours, or earlier, when
# the battery would reach the percentage at 25 mA (more than any sleep
# measured, so the wake comes early and not late). A wake at the set time is
# the alarm's: then the tablet hibernates if a limit is reached, and goes
# straight back to sleep if not. A wake before the set time is somebody's, and
# nothing is done. The hours count from the first sleep and go on through
# wakes of under two minutes (alarm checks, wakes that nobody followed up).
# No alarm while a hibernation would be refused (x2-hib-ready: an update has
# rewritten the start-up image): the tablet sleeps on, and is not woken every
# ten minutes on a low battery for a refusal.
AH=/etc/x2-auto-hibernate
RTC=/sys/class/rtc/rtc0/wakealarm
if [ "$2" = suspend ] && [ -r $AH ] && [ -w $RTC ]; then
    hours=24; percent=15
    . $AH
    now=$(date +%s)
    st=$(cat $B/status 2>/dev/null)
    if [ "$1" = pre ]; then
        woke=$(cat /run/x2-ah-woke 2>/dev/null)
        if [ ! -r /run/x2-ah-since ] || [ -z "$woke" ] || [ $((now - woke)) -gt 120 ]; then
            echo "$now" > /run/x2-ah-since
        fi
        rm -f /run/x2-ah-alarm
        echo 0 > $RTC 2>/dev/null
        if [ "$st" = Discharging ] && { [ ! -x /usr/local/sbin/x2-hib-ready ] || /usr/local/sbin/x2-hib-ready 2>/dev/null; }; then
            at=$(( $(cat /run/x2-ah-since) + hours * 3600 ))
            left=$(( $(cat $B/charge_now 2>/dev/null || echo 0) - $(cat $B/charge_full 2>/dev/null || echo 0) / 100 * percent ))
            secs=600
            [ "$left" -gt 0 ] && secs=$(( left * 36 / 250 ))
            [ "$secs" -lt 600 ] && secs=600
            [ $((now + secs)) -lt "$at" ] && at=$((now + secs))
            [ "$at" -lt $((now + 60)) ] && at=$((now + 60))
            # Given as "+seconds", on the clock chip's own time.
            if echo "+$((at - now))" > $RTC 2>/dev/null; then
                echo "$at" > /run/x2-ah-alarm
                echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) auto-hibernate alarm in $((at - now)) s (limits: $hours h asleep, $percent%; asleep since $(( (now - $(cat /run/x2-ah-since)) / 60 )) min)" >> /var/log/x2-sleep.log
            fi
        fi
    else
        at=$(cat /run/x2-ah-alarm 2>/dev/null)
        rm -f /run/x2-ah-alarm
        echo 0 > $RTC 2>/dev/null
        echo "$now" > /run/x2-ah-woke
        if [ -n "$at" ] && [ "$now" -ge $((at - 2)) ]; then
            cap=$(cat $B/capacity 2>/dev/null || echo 100)
            slept=$(( now - $(cat /run/x2-ah-since 2>/dev/null || echo "$now") ))
            if [ "$st" = Discharging ] && { [ "$cap" -le "$percent" ] || [ "$slept" -ge $((hours * 3600 - 60)) ]; }; then
                echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) auto-hibernate: battery $cap%, asleep $((slept / 60)) min: hibernating" >> /var/log/x2-sleep.log
                systemd-run --quiet --collect --on-active=3 --timer-property=AccuracySec=500ms /usr/bin/systemctl hibernate --check-inhibitors=no 2>/dev/null
            else
                echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) auto-hibernate: battery $cap% ($st), asleep $((slept / 60)) min: back to sleep" >> /var/log/x2-sleep.log
                systemd-run --quiet --collect --on-active=3 --timer-property=AccuracySec=500ms /usr/bin/systemctl suspend --check-inhibitors=no 2>/dev/null
            fi
        fi
    fi
fi
# Hibernation (step 17). After it, x2-hib-quiesce attaches again the drivers
# that systemd-hibernate.service detached before it (those the start-up kernel
# does not have). Detaching is not done here: the session's programs are
# frozen by now, and a driver may wait for them to close its device.
# While /etc/x2-hibernate-debug exists, every kernel message goes to the
# consoles, so that a panic in a resume leaves the whole log in
# /var/lib/systemd/pstore at the next start. The consoles are left to be
# suspended as usual: with console_suspend=N the serial console's clocks are
# never released, and the restored kernel then touches a serial port whose
# clocks the start-up kernel had switched off (SError, panic, 18 Dec).
if [ "$2" = hibernate ]; then
    if [ "$1" = pre ]; then
        [ -e /etc/x2-hibernate-debug ] && dmesg -n 8
    else
        [ -x /usr/local/sbin/x2-hib-quiesce ] && /usr/local/sbin/x2-hib-quiesce up
        [ -e /etc/x2-hibernate-debug ] && dmesg -n 2
    fi
fi
exit 0
EOF
sudo chmod 755 /usr/lib/systemd/system-sleep/x2-battery-log
sudo touch /var/log/x2-sleep.log
sudo chmod 644 /var/log/x2-sleep.log
# The software side of the same log: which programs used the CPUs and woke
# them while the tablet was awake. The hook above calls it.
sudo tee /usr/local/sbin/x2-awake-log >/dev/null <<'X2AWAKE'
#!/bin/sh
# Software side of the power log: what ran while the tablet was awake.
# "snap" (after a resume) keeps counters; "report" (before a sleep) writes what
# moved since then to /var/log/x2-sleep.log:
#   awake      length, battery used, average current, how busy the CPUs were
#              and how deep they slept (wfi = clock stopped, core = core
#              powered down, rail = its supply off too, cluster = all cores
#              and their shared part down); then the screen (23 Dec 2026):
#              backlight=<after the wake>><at the sleep>, as set, out of
#              1600; vnc and nightlight: running at the sleep or not
#   awake-cpu  programs by CPU time, as a share of one core
#   awake-wake programs by how often they were put on a CPU, per second
#   awake-irq  hardware interrupts per second
# "light" (from the sleep hook's check, 8 s after a wake) reads the backlight
# once more for the first of its two values: LXQt dims an idle screen to 16,
# and right after the wake it is often still dimmed. What happens to it in
# between is not seen, and a sleep that began with the tablet idle ends in 16.
# "start" and "stop" (from x2-awake-log.service) are for the battery graphs in
# Tablet settings: a line with the battery's charge, and the counters as at a
# wake and a sleep. Without them the time around a restart has no details.
# It runs only at these moments, so it costs nothing in between. A
# program that ended before the report is not counted; "listed" in the
# awake line shows how much of the busy time the still-running ones explain.
B=/sys/class/power_supply/sbs-12-000b
S=${X2_AWAKE_STATE:-/run/x2-awake.snap}
L=${X2_AWAKE_LOG:-/var/log/x2-sleep.log}
light() { cat /sys/class/backlight/*/brightness 2>/dev/null | sed -n '1s/^/L /p'; }
snap() {
    light
    echo "T $(date +%s) $(cat $B/charge_now 2>/dev/null) $(cat $B/status 2>/dev/null)"
    sed -n 's/^cpu  */C /p' /proc/stat
    for d in /sys/devices/system/cpu/cpu[0-9]*/cpuidle/state*; do
        echo "I $(cat "$d/desc" 2>/dev/null | tr ' ' '-') $(cat "$d/time" 2>/dev/null)"
    done
    awk 'NR > 1 && $1 ~ /:$/ { n = 0; name = ""
        for (i = 2; i <= NF; i++) { if (name == "" && $i ~ /^[0-9]+$/) n += $i; else name = name (name == "" ? "" : "_") $i }
        if (name == "") name = $1
        print "Q", $1 name, n }' /proc/interrupts
    ls -d /proc/[0-9]*/task/[0-9]* 2>/dev/null | awk -F/ '
        { pid = $3; f = $0 "/schedstat"
          if ((getline l < f) > 0) { split(l, a, " "); run[pid] += a[1]; sl[pid] += a[3] }
          close(f) }
        END { for (pid in run) { c = "/proc/" pid "/comm"; n = "?"
                if ((getline l < c) > 0) n = l
                close(c); gsub(/ /, "_", n); sub(/\/.*/, "", n)
                print "P", pid, n, run[pid], sl[pid] } }'
}
keep() { snap > "$S.new" 2>/dev/null && mv "$S.new" "$S"; }
line() { # start | stop
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $1 charge_now_uAh=$(cat $B/charge_now 2>/dev/null) status=$(cat $B/status 2>/dev/null)" >> "$L"
}
report() {
    [ -r "$S" ] || return 0
    snap > "$S.now" 2>/dev/null
    vnc=off; pgrep -x wayvnc >/dev/null 2>&1 && vnc=on
    night=off; pgrep -x x2-nightlight >/dev/null 2>&1 && night=on
    awk -v ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)" -v screen="vnc=$vnc nightlight=$night" '
        function top(arr, div, unit, fmt,    out, k, best, i) {
            out = ""
            for (i = 0; i < 8; i++) { best = ""
                for (k in arr) if (!(k in used) && (best == "" || arr[k] > arr[best])) best = k
                if (best == "" || arr[best] <= 0) break
                used[best] = 1
                if (arr[best] / div >= 0.05) out = out sprintf(" %s=" fmt "%s", best, arr[best] / div, unit)
            }
            for (k in used) delete used[k]
            return out == "" ? " none" : out
        }
        FNR == 1 { file++ }
        $1 == "T" { t[file] = $2; ch[file] = $3; st[file] = $4 }
        $1 == "L" { bl[file] = $2 }
        $1 == "C" { tot = 0; for (i = 2; i <= NF; i++) tot += $i; ct[file] = tot; ci[file] = $5 + $6 }
        $1 == "I" { if (file == 1) i0[$2] += $3; else i1[$2] += $3 }
        $1 == "Q" { if (file == 1) q0[$2] = $3; else if ($2 in q0) q[$2] = $3 - q0[$2] }
        $1 == "P" { k = $2 " " $3
            if (file == 1) { r0[k] = $4; s0[k] = $5 }
            else if (k in r0) { cpu[$3] += $4 - r0[k]; wk[$3] += $5 - s0[k] }
            else { cpu[$3] += $4; wk[$3] += $5 } }
        END {
            secs = t[2] - t[1]; if (secs < 5) exit
            used_uah = ch[1] - ch[2]
            busy = ct[2] - ct[1] - (ci[2] - ci[1]); all = ct[2] - ct[1]; if (all <= 0) exit
            ncpu = all / 100 / secs
            idle = ""
            for (k in i1) { n = k ~ /WFI/ ? "wfi" : k ~ /cluster/ ? "cluster" : k ~ /rail/ ? "rail" : "core"
                g[n] += (i1[k] - i0[k]) / 1e6 }
            split("wfi core rail cluster", ord, " ")
            for (i = 1; i <= 4; i++) if (ord[i] in g) idle = idle sprintf(" %s=%.0f%%", ord[i], 100 * g[ord[i]] / (all / 100))
            if ((1 in bl) && (2 in bl)) screen = "backlight=" bl[1] ">" bl[2] " " screen
            listed = 0; for (k in cpu) listed += cpu[k]
            printf "%s awake secs=%d charge_used_uAh=%d avg_mA=%.0f status=%s>%s busy=%.1f%% listed=%.0f%% idle:%s %s\n", ts, secs, used_uah, used_uah * 3.6 / secs, st[1], st[2], 100 * busy / all, (busy > 0 ? 100 * (listed / 1e7) / busy : 0), idle, screen
            printf "%s awake-cpu%s\n", ts, top(cpu, secs * 1e7, "%", "%.1f")
            printf "%s awake-wake%s\n", ts, top(wk, secs, "/s", "%.1f")
            printf "%s awake-irq%s\n", ts, top(q, secs, "/s", "%.1f")
        }' "$S" "$S.now" >> "$L"
    rm -f "$S.now"
}
case "$1" in
snap) keep ;;
light) [ -r "$S" ] && light >> "$S" ;;
report) report ;;
start) # The battery may show a little after the start of the system.
    i=0; while [ $i -lt 10 ] && [ ! -r $B/charge_now ]; do sleep 1; i=$((i + 1)); done
    line start; keep ;;
stop) report; line stop ;;
esac
exit 0
X2AWAKE
sudo chmod 755 /usr/local/sbin/x2-awake-log
# Nothing stays running: systemd calls it once at the start and once at the
# shutdown. Not started here, in the middle of a session: its line would say
# that the tablet has just been switched on. It begins with the next restart.
sudo tee /etc/systemd/system/x2-awake-log.service >/dev/null <<'EOF'
[Unit]
Description=Start and shutdown in the battery log (x2-awake-log)

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/sbin/x2-awake-log start
ExecStop=/usr/local/sbin/x2-awake-log stop

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable x2-awake-log.service

echo "== 4. keyboard cover: allow USB power saving"
# The cover (Google Inc. Hammer, 18d1:504c) defaults to power/control=on and then
# never idles, which costs about 0.11 W. With "auto" it suspends after 2 s without
# input and wakes on the next key press or touch. Measured 2026-12-16.
sudo mkdir -p /etc/udev/rules.d
sudo tee /etc/udev/rules.d/50-x2-hammer-autosuspend.rules >/dev/null <<'EOF'
# Let the keyboard cover's USB device autosuspend. See setup-hardware.sh.
ACTION=="add", SUBSYSTEM=="usb", ATTR{idVendor}=="18d1", ATTR{idProduct}=="504c", TEST=="power/control", ATTR{power/control}="auto"
EOF
sudo udevadm control --reload
sudo udevadm trigger --action=add --subsystem-match=usb --attr-match=idVendor=18d1 --attr-match=idProduct=504c

echo "== 5. battery charge cap (75 to 80%) through the embedded controller"
# This kernel has no charge-control driver, so the cap is set with ectool, which
# talks to the Chromebook's embedded controller (EC) through /dev/cros_ec.
# The EC then holds the battery between the two levels by itself, also in sleep.
# ectool is not packaged for this release; build it as Alpine's testing/fw-ectool does.
ECTOOL_COMMIT=0ac6155abbb7d4622d3bcf2cdf026dde2f80dad7
ECTOOL_SHA512=f3bfedf08ab834d9102de1a0d65d12596e8ba993a84cffadea2e24690769798a285b777926fe3e135b912a5492623eb8ab9992adb220d12461b11aee879deb16
if [ ! -x /usr/local/sbin/ectool ]; then
    bdir="$HOME/x2-setup/ectool-build"
    if [ ! -x "$bdir/ectool-$ECTOOL_COMMIT/build/src/ectool" ]; then
        sudo apk add --virtual .x2-ectool-build build-base cmake samurai libftdi1-dev libusb-dev linux-headers
        mkdir -p "$bdir"
        wget -q -O "$bdir/src.tar.gz" "https://github.com/DHowett/ectool/archive/$ECTOOL_COMMIT.tar.gz"
        echo "$ECTOOL_SHA512  $bdir/src.tar.gz" | sha512sum -c -
        tar xzf "$bdir/src.tar.gz" -C "$bdir"
        ( cd "$bdir/ectool-$ECTOOL_COMMIT" \
          && cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 >/dev/null \
          && cmake --build build >/dev/null )
    fi
    sudo install -m 755 "$bdir/ectool-$ECTOOL_COMMIT/build/src/ectool" /usr/local/sbin/ectool
fi
# Keep the two runtime libraries, then drop the build tools if they are installed.
sudo apk add libusb libftdi1
if apk info -e .x2-ectool-build >/dev/null 2>&1; then sudo apk del .x2-ectool-build; fi

# x2-charge-cap combines two EC features:
#  - the EC's own "sustainer" (charge to UPPER, stop). It works in sleep and without
#    any program running, but on this firmware it then runs the tablet from the
#    battery down to LOWER and recharges, over and over, while plugged in.
#  - "idle" mode: the charger powers the tablet and the battery is left alone.
#    The EC does not enter it by itself, so a watcher switches to it at the cap.
# The sustainer is the fallback: at boot, and whenever the watcher stops.
# Older EC firmware has no sustainer: 6581, which came back on 20 Dec 2026 with
# the firmware's second slot, knows "normal" and "idle" only. Then the watcher
# alone holds the cap, while the tablet is awake. Before a sleep the sleep hook
# (step 3) has it hold the battery if that is at LOWER or above; from below
# LOWER it charges on, past the cap, until the next wake.
#   x2-charge-cap status   show who holds the cap, and the EC's setting
#   x2-charge-cap off      charge to 100% (until "on" or the next boot)
#   x2-charge-cap on       back to the cap
# The watcher also notes in the sleep log when the charger comes and goes (up to
# POLL seconds late), for the battery graphs in Tablet settings.
# Tests: charge-cap/test_x2_charge_cap.py
sudo tee /usr/local/sbin/x2-charge-cap >/dev/null <<'EOF'
#!/bin/sh
# Battery charge cap through the embedded controller. Written by setup-hardware.sh.
LOWER=75
UPPER=80
POLL=30
[ -r /etc/x2-charge-cap.conf ] && . /etc/x2-charge-cap.conf
E=/usr/local/sbin/ectool
B=/sys/class/power_supply/sbs-12-000b
FLAG=/run/x2-charge-cap.off
# Who holds the cap, for "status" and the settings window: ec (the EC's own
# limit), watcher (this program, while the tablet is awake), failed (the EC
# refuses). No file: nobody.
STATE=/run/x2-charge-cap.state
LOG=/var/log/x2-sleep.log

apply() { # Set the EC sustainer and read it back. Fails at once if this EC has none.
    # Two reasons to retry: /dev/cros_ec can appear a little after boot, and this
    # firmware drops the bounds when the command also has to leave IDLE or
    # DISCHARGE mode, so the first attempt from those modes only returns to NORMAL.
    i=0
    while [ $i -lt 15 ]; do
        # The sustainer came with version 2 of the command: bit 2 of the mask.
        case "$($E cmdversions 0x96 2>/dev/null)" in
            *mask*[4-7c-f])
                $E chargecontrol normal "$LOWER" "$UPPER" >/dev/null 2>&1
                $E chargecontrol 2>/dev/null | grep -q "sustainer = on ($LOWER% ~ $UPPER%)" && return 0 ;;
            *mask*) return 1 ;;
        esac
        i=$((i + 1)); sleep 2
    done
    return 1
}
on_ac() {
    for f in /sys/class/power_supply/CROS_USBPD_CHARGER*/online; do
        [ "$(cat "$f" 2>/dev/null)" = 1 ] && return 0
    done
    return 1
}
note() { # on | off: a line for the battery graphs when that has changed
    [ "$noted" = "$1" ] && return
    noted=$1
    echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) charger $1 charge_now_uAh=$(cat $B/charge_now 2>/dev/null) status=$(cat $B/status 2>/dev/null)" 2>/dev/null >> $LOG
}
hold() { # For a time without the watcher: on the charger, from LOWER on, charge no further.
    [ ! -e $FLAG ] && on_ac && [ "$(cat $B/capacity)" -ge "$LOWER" ] && $E chargecontrol idle >/dev/null 2>&1
}
setstate() { # ec | watcher | failed
    [ "$state" = "$1" ] && return
    state=$1; echo "$1" > $STATE
    echo "state: $1 (battery $(cat $B/capacity)%, $(cat $B/status))"
}
setmode() { # cap | idle | off
    case "$1" in
        cap)  if [ $kind = ec ]; then apply; else $E chargecontrol normal >/dev/null 2>&1; fi ;;
        idle) $E chargecontrol idle >/dev/null 2>&1 ;;
        off)  $E chargecontrol normal >/dev/null 2>&1 ;;
    esac && { [ "$mode" = "$1" ] || echo "mode $mode -> $1 (battery $(cat $B/capacity)%, $(cat $B/status))"; mode=$1; }
}

case "${1:-status}" in
    on)    rm -f $FLAG; systemctl is-active -q x2-charge-cap.service || apply ;;
    off)   touch $FLAG; systemctl is-active -q x2-charge-cap.service || $E chargecontrol normal ;;
    status)
        [ -e $FLAG ] && echo "Cap lifted with 'x2-charge-cap off' (until 'on' or the next boot)."
        echo "Watcher: $(systemctl is-active x2-charge-cap.service)   Range: $LOWER% to $UPPER%   State: $(cat $STATE 2>/dev/null || echo none)"
        echo "Battery: $(cat $B/capacity)%, $(cat $B/status)"
        # Older EC firmware does not tell: then only the reason, without ectool's help text.
        r=$($E chargecontrol 2>&1) && echo "$r" || echo "$r" | head -n 1 ;;
    sleep) # From the sleep hook, before a sleep. The EC's own limit needs no help.
        # The watcher does not hear of it; that puts itself right at the re-send below.
        [ "$(cat $STATE 2>/dev/null)" = watcher ] && hold
        exit 0 ;;
    stopped) # From systemd, however the watcher ended: leave what cap there can be.
        if [ ! -e $FLAG ] && apply; then echo ec > $STATE; exit 0; fi
        rm -f $STATE
        hold || $E chargecontrol normal >/dev/null 2>&1
        exit 0 ;;
    watch)
        mode=none; n=0; state=none; noted=none
        if apply; then kind=ec; mode=cap; else kind=watcher; fi
        setstate $kind
        while :; do
            cap=$(cat $B/capacity); st=$(cat $B/status)
            if on_ac; then ac=on; else ac=off; fi
            note $ac
            if [ -e $FLAG ]; then want=off
            elif [ $ac = off ]; then want=cap
            elif [ "$mode" = idle ]; then
                # Holding. Go back to charging only if the level has fallen below the band.
                if [ "$cap" -lt "$LOWER" ]; then want=cap; else want=idle; fi
            elif [ "$cap" -ge "$UPPER" ]; then want=idle
            elif [ $kind = ec ] && [ "$st" = Discharging ] && [ "$cap" -ge "$LOWER" ]; then
                # On the charger, inside the band and draining: the EC has reached the
                # cap and switched to battery power. Hold on charger power instead.
                want=idle
            else want=cap
            fi
            # Re-send the current mode every 20 polls in case something else changed it.
            n=$((n + 1))
            # Charging while it should be held: the EC has left idle mode on
            # its own (seen 2026-12-16 when the charger and a display adapter
            # were moved between the USB-C ports: 79% became 85% before the
            # next re-send). Send the mode again now.
            if [ "$mode" = idle ] && [ "$want" = idle ] && [ "$st" = Charging ]; then
                echo "charging at $cap% while holding: idle sent again"
                n=20
            fi
            if [ "$want" != "$mode" ] || [ $n -ge 20 ]; then
                # Refused: tried again at the next poll. "idle" is refused without the
                # charger too, which may just have gone.
                if setmode "$want"; then setstate $kind; n=0
                elif [ "$want" != idle ] || on_ac; then setstate failed
                fi
            fi
            sleep "$POLL"
        done ;;
    *) echo "usage: x2-charge-cap [status|on|off]" >&2; exit 2 ;;
esac
EOF
sudo chmod 755 /usr/local/sbin/x2-charge-cap
sudo tee /etc/systemd/system/x2-charge-cap.service >/dev/null <<'EOF'
[Unit]
Description=Battery charge cap through the embedded controller (x2-charge-cap)

[Service]
ExecStart=/usr/local/sbin/x2-charge-cap watch
# If the watcher stops for any reason, leave what cap there can be without it.
ExecStopPost=/usr/local/sbin/x2-charge-cap stopped
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable x2-charge-cap.service
sudo systemctl restart x2-charge-cap.service
sleep 2
sudo /usr/local/sbin/x2-charge-cap status

echo "== 6. lid switch bridge (x2-switchd)"
# The embedded controller (EC) knows whether the cover is closed, folded back or
# detached, but this kernel never receives its switch events, so Linux sees the
# lid as always open. x2-switchd asks the EC once a second and republishes the
# lid state as a virtual input device, which logind and the desktop then treat
# as a normal lid switch. It also writes /run/x2-switchd/state for the session
# helper x2-tabletmode (on-screen keyboard; installed by setup-lxqt.sh).
# Three more jobs ride along because this service is always running: it shows
# Caps Lock on the charging light (the cover has no light for it), it switches
# the cover's keys and trackpad off while the cover is closed, and it notes the
# lid in the sleep log, for the battery graphs in Tablet settings.
sudo tee /usr/local/sbin/x2-switchd >/dev/null <<'EOF'
#!/usr/bin/python3
"""x2-switchd: publish the Chromebook EC's lid switch as a Linux input device.

Written by setup-hardware.sh. Reads the EC's switch state through /dev/cros_ec
(command MKBP_INFO, current switches) and mirrors it to a uinput device named
"x2 EC switches" (SW_LID). It also writes all three switches to
/run/x2-switchd/state, where "mode=tablet" means the keyboard is detached or
folded back; the desktop session's x2-tabletmode helper reacts to that file.
"""
import fcntl
import glob
import os
import select
import struct
import sys
import time

STATE_DIR = "/run/x2-switchd"
LOG = "/var/log/x2-sleep.log"
BATTERY = "/sys/class/power_supply/sbs-12-000b"
POLL = 1.0            # seconds between EC queries
STABLE = 2            # identical readings needed before a change is published

# /dev/cros_ec: _IOWR(0xEC, 0, struct cros_ec_command), 20-byte header.
CROS_EC_DEV_IOCXCMD = 0xC014EC00
EC_CMD_MKBP_INFO = 0x61
EC_MKBP_INFO_CURRENT = 2
EC_MKBP_EVENT_SWITCH = 4
LID_OPEN, TABLET_MODE, BASE_ATTACHED = 1, 2, 4

# uinput
UI_DEV_CREATE = 0x5501
UI_DEV_SETUP = 0x405C5503
UI_SET_EVBIT = 0x40045564
UI_SET_SWBIT = 0x4004556D
EV_SYN, EV_SW = 0, 5
SW_LID, SW_TABLET_MODE = 0, 1
BUS_VIRTUAL = 0x06


def read_switches(fd):
    buf = bytearray(struct.pack("<IIIII", 0, EC_CMD_MKBP_INFO, 2, 4, 0)
                    + bytes([EC_MKBP_INFO_CURRENT, EC_MKBP_EVENT_SWITCH, 0, 0]))
    fcntl.ioctl(fd, CROS_EC_DEV_IOCXCMD, buf)
    result = struct.unpack_from("<I", buf, 16)[0]
    if result != 0:
        raise OSError("EC result %d" % result)
    return struct.unpack_from("<I", buf, 20)[0]


def describe(sw):
    return "lid %s, tablet mode %s, base %s" % (
        "open" if sw & LID_OPEN else "CLOSED",
        "on" if sw & TABLET_MODE else "off",
        "attached" if sw & BASE_ATTACHED else "detached")


def write_state(sw):
    tablet = bool(sw & TABLET_MODE) or not (sw & BASE_ATTACHED)
    text = "mode=%s\nlid=%s\ntablet_mode=%s\nbase=%s\n" % (
        "tablet" if tablet else "laptop",
        "open" if sw & LID_OPEN else "closed",
        "on" if sw & TABLET_MODE else "off",
        "attached" if sw & BASE_ATTACHED else "detached")
    os.makedirs(STATE_DIR, mode=0o755, exist_ok=True)
    tmp = STATE_DIR + "/.state.tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, STATE_DIR + "/state")


def read_line(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def external_display():
    """Is a display connected besides the tablet's own?"""
    return any("-eDP-" not in path and read_line(path) == "connected"
               for path in glob.glob("/sys/class/drm/card*-*/status"))


class LidLog:
    """A line in the sleep log when the lid closes or opens, and when a display
    comes or goes while it is closed: then the tablet stays awake on purpose."""
    def __init__(self):
        self.last = None

    def note(self, closed):
        if self.last and not closed and not self.last[0]:
            return               # open as before: the display does not matter
        now = (bool(closed), external_display())
        if now == self.last:
            return
        self.last = now
        try:
            with open(LOG, "a") as f:
                f.write("%s lid %s display=%s charge_now_uAh=%s status=%s\n" % (
                    time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "closed" if now[0] else "open",
                    "yes" if now[1] else "no", read_line(BATTERY + "/charge_now"), read_line(BATTERY + "/status")))
        except OSError as e:
            print("sleep log: %s" % e, flush=True)


def make_device():
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_SW)
    fcntl.ioctl(fd, UI_SET_SWBIT, SW_LID)
    fcntl.ioctl(fd, UI_DEV_SETUP,
                struct.pack("<HHHH80sI", BUS_VIRTUAL, 0x18D1, 0x5832, 1,
                            b"x2 EC switches", 0))
    fcntl.ioctl(fd, UI_DEV_CREATE)
    return fd


def emit(fd, code, value):
    ev = struct.pack("llHHi", 0, 0, EV_SW, code, value)
    syn = struct.pack("llHHi", 0, 0, EV_SYN, 0, 0)
    os.write(fd, ev + syn)


class CapsLight:
    """Caps Lock on the charging light (which is otherwise kept dark).

    The keyboard cover has no Caps Lock light. The desktop tells every
    keyboard whether Caps Lock is on; keyd's virtual keyboard gets that as an
    LED event, which is read here and copied to the light at the tablet's
    edge. Nothing happens if the light or the keyboard is missing.
    """
    LED = "/sys/class/leds/chromeos:multicolor:charging"
    COLOUR = "100 0"        # the light's two channels, "blue" and amber; the
                            # first one looks white
    EVENT = struct.Struct("llHHi")
    EV_LED, LED_CAPSL = 0x11, 1

    def __init__(self):
        self.fd = None
        self.retry = 0.0
        self.have_led = os.path.isdir(self.LED)

    def show(self, on):
        try:
            if on:
                with open(self.LED + "/multi_intensity", "w") as f:
                    f.write(self.COLOUR)
            with open(self.LED + "/brightness", "w") as f:
                f.write("1" if on else "0")
        except OSError:
            pass

    def open(self):
        for led in glob.glob("/sys/class/leds/input*::capslock"):
            try:
                if open(led + "/device/name").read().strip() != "keyd virtual keyboard":
                    continue
                event = [e for e in os.listdir(led + "/device") if e.startswith("event")][0]
                self.fd = os.open("/dev/input/" + event, os.O_RDONLY | os.O_NONBLOCK)
                self.show(open(led + "/brightness").read().strip() not in ("", "0"))
                return
            except (OSError, IndexError):
                self.fd = None

    def wait(self, seconds):
        """Sleep for the given time, handling Caps Lock changes meanwhile."""
        if not self.have_led:
            time.sleep(seconds)
            return
        end = time.monotonic() + seconds
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return
            if self.fd is None:
                if time.monotonic() >= self.retry:
                    self.retry = time.monotonic() + 5
                    self.open()
                if self.fd is None:
                    time.sleep(left)
                    return
            try:
                if not select.select([self.fd], [], [], left)[0]:
                    return
                data = os.read(self.fd, self.EVENT.size * 64)
            except OSError:
                data = b""
            if not data:
                # keyd was restarted: its keyboard is a new device
                try:
                    os.close(self.fd)
                except OSError:
                    pass
                self.fd = None
                continue
            for off in range(0, len(data) - self.EVENT.size + 1, self.EVENT.size):
                _, _, etype, code, value = self.EVENT.unpack_from(data, off)
                if etype == self.EV_LED and code == self.LED_CAPSL:
                    self.show(bool(value))


COVER = "Google Inc. Hammer"   # name of the keyboard cover's input devices


def quiet_cover(closed):
    """Switch the cover's keys and trackpad off while the cover is closed.

    Closed, the screen lies on the trackpad and presses it. Normally the
    tablet is asleep then, but with an external display attached it stays
    awake (logind's rule for a docked lid), and the pointer would jump and
    click. The kernel's "inhibited" switch of an input device stops that.
    """
    want = "1" if closed else "0"
    for dev in glob.glob("/sys/class/input/input*"):
        try:
            if open(dev + "/name").read().strip() != COVER:
                continue
            if open(dev + "/inhibited").read().strip() != want:
                with open(dev + "/inhibited", "w") as f:
                    f.write(want)
        except OSError:
            pass


def main():
    ec = os.open("/dev/cros_ec", os.O_RDWR)
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        sw = read_switches(ec)
        print("0x%x: %s" % (sw, describe(sw)))
        return
    ui = make_device()
    time.sleep(1.5)          # let udev and logind open the new device
    published = None         # last lid value sent (1 = closed)
    last, count = None, 0
    caps = CapsLight()
    lid = LidLog()
    while True:
        try:
            sw = read_switches(ec)
        except OSError as e:
            print("EC read failed: %s" % e, flush=True)
            time.sleep(5)
            continue
        if sw == last:
            count += 1
        else:
            last, count = sw, 1
        if count == STABLE:
            print("switches 0x%x: %s" % (sw, describe(sw)), flush=True)
            write_state(sw)
            closed = 0 if sw & LID_OPEN else 1
            if closed != published:
                lid.note(closed)     # first: the sleep may begin at once
                emit(ui, SW_LID, closed)
                published = closed
                quiet_cover(closed)
        if published == 1:
            quiet_cover(True)    # also a cover that was just put back on
            lid.note(True)       # also a display that has come or gone
        caps.wait(POLL)


if __name__ == "__main__":
    main()
EOF
sudo chmod 755 /usr/local/sbin/x2-switchd
sudo tee /etc/systemd/system/x2-switchd.service >/dev/null <<'EOF'
[Unit]
Description=Publish the embedded controller's lid switch to Linux (x2-switchd)

[Service]
ExecStart=/usr/local/sbin/x2-switchd
RuntimeDirectory=x2-switchd
RuntimeDirectoryPreserve=yes
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable x2-switchd.service
sudo systemctl restart x2-switchd.service
# LXQt Power Management takes over the lid switch (a logind inhibitor) but never
# acts on this virtual one, so nothing happens on close. Turn its lid watcher off
# and let logind's own HandleLidSwitch=suspend do the work. LXQt still locks the
# screen before any suspend.
pmconf="$HOME/.config/lxqt/lxqt-powermanagement.conf"
if [ -e "$pmconf" ]; then
    [ -e "$pmconf.x2-before-lid" ] || cp -p "$pmconf" "$pmconf.x2-before-lid"
    if grep -q '^enableLidWatcher=' "$pmconf"; then
        sed -i 's/^enableLidWatcher=.*/enableLidWatcher=false/' "$pmconf"
    else
        sed -i 's/^\[General\]$/[General]\nenableLidWatcher=false/' "$pmconf"
    fi
else
    mkdir -p "$HOME/.config/lxqt"
    printf '[General]\nenableLidWatcher=false\n' > "$pmconf"
fi

echo "== 7. measurement tools"
sudo apk add powertop iw

echo "== 8. long-press for right-click: now part of x2-gestures (step 9)"
# A finger or the pen held still sends a right-click, in apps that have no
# long-press of their own (file manager, terminal, LXQt apps). labwc already
# moves the hidden pointer to a single touch, so only the click is added.
# wlrctl tells the service which app is in front.
# Until 2026-12-16 this was a service of its own (x2-longpress); merging it
# into x2-gestures saved about 7 MB. Remove the old one if it is there.
sudo apk add wlrctl
if [ -e /etc/systemd/system/x2-longpress.service ]; then
    sudo systemctl disable --now x2-longpress.service || true
    sudo rm -f /etc/systemd/system/x2-longpress.service /usr/local/sbin/x2-longpress
    sudo systemctl daemon-reload
fi

echo "== 9. trackpad and touchscreen gestures (x2-gestures)"
# labwc 0.20 has no gesture bindings. This service reads the trackpad's
# three- and four-finger gestures from libinput and presses keys on a virtual
# keyboard: Ctrl+Alt+Left or Right for the other desktop and Ctrl+Alt+Tab for
# the window switcher over both (bound in the rc.xml of setup-lxqt.sh),
# Alt-Tab steps for window switching, and XF86Launch2,
# which setup-lxqt.sh binds to x2-launcher. It also acts on swipes from the edges
# of the touchscreen, which our labwc recognises (labwc/edge-swipe.patch, 28 Dec
# 2026): up from the bottom a short way shows the panel, farther the window
# switcher; in from a side, without the keyboard cover, is the Back key. And on
# four fingers there (labwc/four-fingers.patch, 28 Dec 2026): pinched together
# the window switcher, to a side the other desktop. A tap
# outside the switcher or the launcher closes it. A finger or the pen held still sends a
# right-click (step 8). Root, because it reads input devices and creates two;
# about 12 MB with its libinput reader.
sudo tee /usr/local/sbin/x2-gestures >/dev/null <<'EOF'
#!/usr/bin/env python3
"""x2-gestures: trackpad gestures for labwc, which has no gesture bindings.

Written by setup-hardware.sh. Reads the keyboard cover's trackpad gestures from
libinput and answers with key presses from a virtual keyboard:

  3 fingers left/right   step through the windows (Alt held, Tab per step);
                         lifting the fingers picks the highlighted window
  3 fingers up           open the window switcher and leave it open, the
                         window in front highlighted: pick with a tap or
                         click, or swipe left/right (3 or 4 fingers; lifting
                         picks); it closes by itself after a few seconds
  4 fingers up           the same with the windows of both desktops
                         (Ctrl+Alt+Tab, which labwc's rc.xml binds)
  3 or 4 fingers down    close the switcher without switching
  4 fingers left/right   the other desktop, once per swipe (Ctrl+Alt+Right or
                         Left, which labwc's rc.xml binds). The picture
                         follows the fingers: fingers to the left bring the
                         desktop on the right. With the window switcher open:
                         step through its windows, as with 3 fingers
  4 fingers pinch/spread XF86Launch2, bound in labwc's rc.xml to x2-launcher
                         (opens the launcher, or closes it; to close it a
                         small pinch or spread is enough)

and on the touchscreen:

  1 finger up from the bottom edge   a short way: show the panel (a hidden
                         one, and also over a fullscreen window); farther,
                         LONG_MM in one go: open the window switcher. With the
                         switcher open: close it. With the on-screen keyboard
                         showing, only in the empty corners beside the keys
  1 finger in from the left or right edge, without the keyboard cover   the
                         Back key, for the program in front. With the window
                         switcher or the launcher open: close that
  4 fingers pinched together   open the window switcher, or close it. (Not the
                         launcher, as on the trackpad)
  4 fingers left/right   the other desktop, as on the trackpad
  4 fingers up           the switcher with the windows of both desktops, as on
                         the trackpad; 4 fingers down close it

Our labwc (labwc/edge-swipe.patch, labwc/four-fingers.patch) sees to it that a
program does not get these too: it recognises them and writes edge-bottom,
edge-left or edge-right, fingers-together, fingers-left, fingers-right,
fingers-up or fingers-down to the control pipe below. With the packaged labwc
there is only the swipe up as it was before: a hidden panel first, the switcher
at the next swipe.

A tap or click ends an open switcher: on a thumbnail labwc picks that window,
anywhere else the switcher just closes. One outside the open launcher closes the
launcher. Our labwc does both itself (labwc/dim-outside.patch), for the mouse and
the pen too, dims what is outside, and writes switcher-closed. With the packaged
labwc this program does it, for the trackpad and the screen.

Holding a finger or the pen still on the screen sends a right-click from a
virtual mouse (this was the separate x2-longpress service until 2026-12-16).
It acts only when the app in front is on the allow list (app-id prefixes), so
apps with their own long-press are left alone; on the panel at the bottom
edge it always acts. Optional /etc/x2-longpress.conf:
one app-id prefix per line replaces the list.

  x2-gestures            run (as root, from x2-gestures.service)
  x2-gestures probe      show the devices found and the app in front, then exit
  x2-gestures test       read gesture lines from stdin, print the keys (no devices)
Other programs can write next, prev, overview, cancel, launcher, back or wake (a
key press that does nothing but count as input, for x2-idle) to
/run/x2-gestures/ctl (root and the group video). Set X2_GESTURES_DEBUG=1 to log every gesture line.
"""
import fcntl, glob, grp, os, pty, re, select, struct, subprocess, sys, time

PAD = "Google Inc. Hammer"   # name of the keyboard cover's input devices
# Swipe distances use libinput's unaccelerated values, so that distance decides
# and not speed. Measured 2026-12-16: a swipe across most of this trackpad is
# 320 to 450 units sideways and 300 to 500 units up or down.
START = 300.0         # sideways movement before a swipe counts
START_4 = 120.0       # the same with four fingers, which have about half the
                      # room: the pad is 104 mm wide and four fingers side by
                      # side take most of it. With 300, many swipes ended
                      # before they counted (2026-12-23)
STEP = 700.0          # further sideways movement per window step
STEP_4 = 280.0        # the same with four fingers, in proportion
                      # (STEP * START_4 / START)
START_V = 120.0       # up or down movement before a swipe counts
START_V_4 = 90.0      # the same with four fingers (2026-12-23: 19 such swipes
                      # moved 101 to 274; a hand only laid down, under 40)
PINCH_IN, PINCH_OUT = 0.75, 1.30   # scale at the end of a pinch that counts
# With the launcher open, much less closes it. A spread from a hand laid down
# in its usual way cannot reach 1.30 on a pad 104 mm wide: on 2026-12-23 such
# spreads ended at 0.93 to 1.30, the hand moving 50 to 175 units. Only a hand
# that just lies there (scale within EASY_SCALE of 1 and moved less than
# EASY_MOVE) is left alone.
EASY_SCALE, EASY_MOVE = 0.05, 40.0
OVERVIEW_OPEN = 6.0   # seconds the switcher stays open after a swipe up
SCREEN = "gt7375p"    # name prefix of the touchscreen
EDGE_MM = 8.0         # a bottom-edge swipe starts this close to the edge
SWIPE_MM = 15.0       # ... travels at least this far up
SWIPE_S = 1.0         # ... within this time
LONG_MM = 25.0        # this far up from where the finger landed, the swipe that
                      # showed the panel opens the window switcher
TAP_MM, TAP_S = 4.0, 0.5   # a tap moves and lasts less than this
LAUNCHER = "fuzzel"   # process name of the launcher that x2-launcher starts
QUICK = "x2-quick"    # ... and of the quick panel (quick/ in the repository)
LEAVE = "lxqt-leave"  # process name of the power menu
LEAVE_TITLE = "Leave" # its window title (its questions have other titles)
HOLD_TOUCH = 0.7      # seconds a finger must stay still for a right-click
HOLD_PEN = 0.9        # seconds the pen tip must stay still
OSK_MM = 45.0         # height of the on-screen keyboard (measured 2026-12-16:
                      # 42.5 mm) and a little more. A showing panel lies
                      # under the keyboard and adds PANEL_MM; a hidden one
                      # adds nothing.
OSK_SIDE_MM = ((13.0, 13.0), (14.0, 9.0))   # empty space left and right of the
                      # on-screen keyboard's keys, in landscape and in portrait
                      # (30 mm and 19.5 mm at the widest row of the normal
                      # layout; the split ones of 2026-12-23 leave 15 mm in
                      # landscape, 14 left and 10 right in portrait): with the
                      # keyboard showing, a bottom-edge swipe counts only if it
                      # starts this close to the left or right edge
PANEL_MM = 8.5        # the panel: a hold that begins this close to the bottom
                      # edge is always a right-click, whatever app is in front
                      # (not while the panel is hidden)
MOVE_MM = 2.5         # more movement than this cancels the hold
ALLOW = ["pcmanfm-qt", "qterminal", "lxqt-", "featherpad", "lximage-qt",
         "qps", "pavucontrol-qt"]
CONF = "/etc/x2-longpress.conf"
CTL = "/run/x2-gestures/ctl"
DEBUG = bool(os.environ.get("X2_GESTURES_DEBUG"))

EV_SYN, EV_KEY, EV_REL, EV_ABS = 0, 1, 2, 3
ABS_X, ABS_Y = 0, 1
BTN_LEFT, BTN_RIGHT = 0x110, 0x111
ABS_MT_SLOT, ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 0x2f, 0x35, 0x36
ABS_MT_TRACKING_ID = 0x39
BTN_TOOL_PEN, BTN_TOUCH = 0x140, 0x14a
EVIOCGABS = 0x80184540
KEY_ESC, KEY_TAB, KEY_LEFTSHIFT, KEY_LEFTALT, KEY_PROG2 = 1, 15, 42, 56, 149
KEY_LEFTCTRL, KEY_LEFT, KEY_RIGHT = 29, 105, 106
BTN_TOOL_FINGER = 0x145
KEY_SCALE = 120       # the tasks key of the keyboard cover (5th, top row)
KEY_PROG3, KEY_PROG4 = 202, 203
KEY_POWER = 116       # the power button
KEY_BACK = 158        # "Back" (XF86Back): browsers and many others know it
KEY_WAKEUP = 143      # does nothing by itself, but counts as input
POWER_HOLD = 0.8      # seconds: held this long, the power button opens the
                      # power menu; let go sooner, it suspends
NAMES = {KEY_ESC: "Esc", KEY_TAB: "Tab", KEY_LEFTSHIFT: "Shift",
         KEY_LEFTALT: "Alt", KEY_PROG2: "Launch2",
         KEY_PROG3: "Launch3", KEY_PROG4: "Launch4",
         KEY_LEFTCTRL: "Ctrl", KEY_LEFT: "Left", KEY_RIGHT: "Right",
         KEY_BACK: "Back", KEY_WAKEUP: "WakeUp"}
EVENT = struct.Struct("llHHi")
UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_RELBIT = 0x40045564, 0x40045565, 0x40045566
UI_DEV_SETUP, UI_DEV_CREATE = 0x405C5503, 0x5501
UI_SET_ABSBIT, UI_ABS_SETUP = 0x40045567, 0x401C5504

LINE = re.compile(r"(GESTURE_(?:SWIPE|PINCH)_(?:BEGIN|UPDATE|END)|POINTER_BUTTON)"
                  r"\s+(?:\d+\s+)?\+?[\d.]+s\s+(.*)")
# The unaccelerated pair, in brackets after the accelerated one.
COORDS = re.compile(r"\(\s*(-?[\d.]+)/\s*(-?[\d.]+)\s+unaccelerated")
# libinput writes to a terminal here: repeated events overwrite one line.
BREAK = re.compile(rb"\x1b\[[0-9;]*[A-Za-z]|[\r\n]")
SCALE = re.compile(r"\)\s+(-?[\d.]+)\s*@")


def log(msg):
    print(msg, flush=True)


def devices():
    """Yield (path, name, key bits) for every input event device."""
    for sysdev in sorted(glob.glob("/sys/class/input/event*/device")):
        try:
            name = open(sysdev + "/name").read().strip()
            words = open(sysdev + "/capabilities/key").read().split()
        except OSError:
            continue
        bits = int("".join(w.rjust(16, "0") for w in words), 16)
        yield "/dev/input/" + sysdev.split("/")[4], name, bits


def asleep():
    """Seconds this boot has spent suspended (it grows at every resume)."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


def find_keys():
    """Path of keyd's virtual keyboard (every key of the cover passes through
    it), or None."""
    for path, name, bits in devices():
        if name == "keyd virtual keyboard" and bits >> KEY_SCALE & 1:
            return path
    return None


def find_pad():
    """Path of the trackpad's event device, or None while the cover is off."""
    for path, name, bits in devices():
        if name == PAD and bits >> BTN_TOOL_FINGER & 1:
            return path
    return None


def node_id(path):
    """Something that changes when a device node is removed or made again."""
    try:
        st = os.stat(path)
        return st.st_ino, st.st_ctime_ns
    except (OSError, TypeError):
        return None


def find_touch():
    """Path of the touchscreen's event device (not the pen's), or None."""
    for path, name, bits in devices():
        if (name.startswith(SCREEN) and bits >> BTN_TOUCH & 1
                and not bits >> BTN_TOOL_PEN & 1):
            return path
    return None


def find_holds():
    """{'touch': path, 'pen': path} for the screen's devices that exist."""
    found = {}
    for path, name, bits in devices():
        if name.startswith(SCREEN) and bits >> BTN_TOUCH & 1:
            found.setdefault("pen" if bits >> BTN_TOOL_PEN & 1 else "touch", path)
    return found


def allow_list():
    try:
        lines = [l.strip() for l in open(CONF)]
        return [l for l in lines if l and not l.startswith("#")]
    except OSError:
        return ALLOW


def front_app():
    """App id of the focused window, or '' if it cannot be found."""
    return front_window()[0]


def front_window():
    """App id and title of the focused window, or '' for what cannot be
    found."""
    return (windows("state:focused") or [("", "")])[0]


def leave_menu_only():
    """The power menu is open and none of its questions ("do you really
    want to log out?") is: those are windows of the same program."""
    # The menu itself is not in the list of windows (a layer-shell surface,
    # it seems: wlrctl never showed it, 2026-12-17); its questions are.
    return all(t == LEAVE_TITLE for a, t in windows() if a == LEAVE)


def windows(*match):
    """App id and title of every window (or of those that match)."""
    found = []
    for sock in glob.glob("/run/user/*/wayland-*"):
        if sock.endswith(".lock"):
            continue
        try:
            st = os.stat(sock)
            env = {"XDG_RUNTIME_DIR": os.path.dirname(sock),
                   "WAYLAND_DISPLAY": os.path.basename(sock),
                   "PATH": "/usr/bin:/bin"}
            out = subprocess.run(
                ["wlrctl", "toplevel", "list", *match], env=env,
                user=st.st_uid, group=st.st_gid, extra_groups=[],
                capture_output=True, text=True, timeout=1).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        for line in out.splitlines():
            app, _, title = line.partition(": ")
            found.append((app.strip(), title.strip()))
    return found


def osk(*what):
    """Ask the on-screen keyboard (Squeekboard) something over the session
    bus; '' if it does not answer."""
    for bus in glob.glob("/run/user/*/bus"):
        try:
            st = os.stat(bus)
            env = {"XDG_RUNTIME_DIR": os.path.dirname(bus),
                   "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + bus,
                   "PATH": "/usr/bin:/bin"}
            out = subprocess.run(
                ["busctl", "--user", "--auto-start=no", *what], env=env,
                user=st.st_uid, group=st.st_gid, extra_groups=[],
                capture_output=True, text=True, timeout=1).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if out.strip():
            return out.strip()
    return ""


def osk_visible():
    """True while the on-screen keyboard is showing."""
    return osk("get-property", "sm.puri.OSK0", "/sm/puri/OSK0",
               "sm.puri.OSK0", "Visible") == "b true"


def osk_hide():
    """Put the on-screen keyboard away, so that it gives its part of the
    screen back."""
    osk("call", "sm.puri.OSK0", "/sm/puri/OSK0", "sm.puri.OSK0",
        "SetVisible", "b", "false")


def panel(*what):
    """Ask the panel something over the session bus; '' if it does not answer.
    Only our own build of lxqt-panel (panel/ in the x2-linux repository) has
    the name eco.x2.Panel; with the packaged panel this is always ''."""
    for bus in glob.glob("/run/user/*/bus"):
        try:
            st = os.stat(bus)
            env = {"XDG_RUNTIME_DIR": os.path.dirname(bus),
                   "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + bus,
                   "PATH": "/usr/bin:/bin"}
            out = subprocess.run(
                ["busctl", "--user", "--auto-start=no", "--timeout=1", *what],
                env=env, user=st.st_uid, group=st.st_gid, extra_groups=[],
                capture_output=True, text=True, timeout=2).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        if out.strip():
            return out.strip()
    return ""


def panel_hidden():
    """True while the panel is hidden (auto-hide)."""
    return panel("get-property", "eco.x2.Panel", "/X2Panel",
                 "eco.x2.Panel", "Hidden") == "b true"


def panel_reveal():
    """Show a hidden panel. True if it was hidden; False if it was showing
    already, or does not hide, or is not our build."""
    return panel("call", "eco.x2.Panel", "/X2Panel",
                 "eco.x2.Panel", "Reveal") == "b true"


def labwc_swipes():
    """True while the labwc that runs recognises the edge swipes itself (our
    build)."""
    return labwc_says() is not None


def labwc_closes_launcher():
    """True if that labwc also closes the launcher at a tap outside it."""
    return "closes-launcher" in (labwc_says() or ())


def pressed_on(h, told):
    """What the hold h is on: "panel", "list" (the windows of one of its buttons),
    "keyboard", "quick" (the quick panel, or beside it while it is open) or "other".
    told: the last word of labwc about a finger or the pen that came down, and when
    it came."""
    if quick_pids():
        return "quick"
    place, when = told
    if place and when > h.since - 0.3:
        # A hidden panel leaves a strip at the edge.
        return "other" if place == "panel" and panel_hidden() else place
    # The packaged labwc does not say. By the distance from the bottom edge:
    # right as long as the keyboard and the panel are not showing together.
    up = h.from_bottom()
    if up < PANEL_MM and not panel_hidden():
        return "panel"
    if up < OSK_MM + PANEL_MM and osk_visible() \
            and up < OSK_MM + (0 if panel_hidden() else PANEL_MM):
        return "keyboard"
    return "other"


def labwc_says():
    """Our labwc leaves a file with its process number and, after it, words for
    what else it sees to. Those words; None if no such labwc is running."""
    for path in glob.glob("/run/user/*/x2-labwc-edges"):
        try:
            pid, *words = open(path).read().split()
            if open(f"/proc/{int(pid)}/comm").read().strip() == "labwc":
                return words
        except (OSError, ValueError):
            pass
    return None


def orientation():
    """Screen rotation as x2-rotate last set it: normal, 90, 180 or 270."""
    for path in glob.glob("/run/user/*/x2-orientation"):
        try:
            return open(path).read().strip()
        except OSError:
            pass
    return "normal"


def pids_of(name, older=0.0):
    """Processes with this name that have been running for longer than
    "older" seconds."""
    pids = []
    now = time.clock_gettime(time.CLOCK_BOOTTIME)
    for path in glob.glob("/proc/[0-9]*/comm"):
        try:
            if open(path).read().strip() != name:
                continue
            pid = int(path.split("/")[2])
            # field 22 of stat: start time in clock ticks since boot
            start = int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[19])
            if now - start / os.sysconf("SC_CLK_TCK") >= older:
                pids.append(pid)
        except (OSError, ValueError, IndexError):
            pass
    return pids


def launcher_pids():
    # Not one that has only just started: the tap on the panel's start button
    # that opened it is not a tap outside it (seen 2026-12-17: the launcher
    # went away again at once, every other time or so). 0.4 s and not more:
    # with 1 s, a tap outside soon after opening was ignored.
    return pids_of(LAUNCHER, 0.4)


def quick_pids():
    return pids_of(QUICK)


def end(pids):
    for pid in pids:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


class Keyboard:
    """Virtual keyboard that has only the few keys used here."""

    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        for key in NAMES:
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, key)
        setup = struct.pack("HHHH80sI", 0x06, 0x1d6b, 0x0105, 1,
                            b"x2 gestures", 0)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        time.sleep(0.5)   # give the compositor time to pick the device up

    def key(self, code, value, pause=0.012):
        os.write(self.fd, EVENT.pack(0, 0, EV_KEY, code, value))
        os.write(self.fd, EVENT.pack(0, 0, EV_SYN, 0, 0))
        if pause:
            time.sleep(pause)


class PrintKeyboard:
    """Stand-in for 'x2-gestures test': prints instead of pressing."""

    def key(self, code, value, pause=0.0):
        print(f"  key {NAMES[code]} {'down' if value else 'up'}")


class Engine:
    """Turns gesture lines into key presses."""

    def __init__(self, kbd):
        self.kbd = kbd
        self.alt = False          # Alt is held: labwc's switcher is open
        self.wide = False         # ... with the windows of both desktops
        self.deadline = None      # when an open switcher is closed again
        self.fingers = 0
        self.dx = self.dy = 0.0
        self.axis = None
        self.steps = 0
        self.scale = 1.0

    def tap(self, code):
        self.kbd.key(code, 1)
        self.kbd.key(code, 0)

    def step(self, n):
        if not self.alt:
            self.kbd.key(KEY_LEFTALT, 1)
            self.alt = True
        for _ in range(abs(n)):
            if n < 0:
                self.kbd.key(KEY_LEFTSHIFT, 1)
            self.tap(KEY_TAB)
            if n < 0:
                self.kbd.key(KEY_LEFTSHIFT, 0)

    def sideways(self, start, step):
        """Fingers have moved sideways, for the switcher: the highlight goes
        on by one window when the travel passes start, and by one more for
        each further step; back again when the fingers come back."""
        want = 0
        if abs(self.dx) > start:
            want = 1 + int((abs(self.dx) - start) / step)
            want = want if self.dx > 0 else -want
        if want != self.steps:
            self.step(want - self.steps)
            self.steps = want
            self.deadline = None

    def overview(self, wide):
        """Open the switcher to stay open, with the window in front
        highlighted. labwc's switcher begins on the next window, which is
        right for Alt+Tab; in a switcher opened to look, the highlight then
        reads as "this is where I am" (2026-12-23), and a sideways swipe went
        on from there. So: open it and go one step back, with no pauses
        between these keys, so that no picture of the next window is drawn
        in between. wide: the windows of both desktops, Ctrl+Alt+Tab, which
        labwc's rc.xml binds (setup-lxqt.sh); Ctrl goes up again at once.
        Alt stays down and keeps the switcher open, as in step(), and Alt+Tab
        steps through it."""
        self.kbd.key(KEY_LEFTALT, 1)
        if wide:
            self.kbd.key(KEY_LEFTCTRL, 1)
        self.kbd.key(KEY_TAB, 1, 0)
        self.kbd.key(KEY_TAB, 0, 0)
        if wide:
            self.kbd.key(KEY_LEFTCTRL, 0, 0)
        self.kbd.key(KEY_LEFTSHIFT, 1, 0)
        self.kbd.key(KEY_TAB, 1, 0)
        self.kbd.key(KEY_TAB, 0, 0)
        self.kbd.key(KEY_LEFTSHIFT, 0)
        self.alt = True
        self.wide = wide
        self.deadline = time.monotonic() + OVERVIEW_OPEN

    def desktop(self, right):
        """To the desktop on the right, or on the left. labwc does it: its
        rc.xml binds Ctrl+Alt+Right and Left (setup-lxqt.sh)."""
        self.kbd.key(KEY_LEFTCTRL, 1)
        self.kbd.key(KEY_LEFTALT, 1)
        self.tap(KEY_RIGHT if right else KEY_LEFT)
        self.kbd.key(KEY_LEFTALT, 0)
        self.kbd.key(KEY_LEFTCTRL, 0)

    def close(self, pick):
        """End the switcher: pick the highlighted window, or cancel."""
        if self.alt:
            if not pick:
                self.tap(KEY_ESC)
            self.kbd.key(KEY_LEFTALT, 0)
        self.alt = False
        self.wide = False
        self.deadline = None

    def updown(self, fingers):
        """A swipe up or down has ended. Up: the switcher opens and stays,
        with the windows of this desktop for three fingers and of both
        desktops for four. Down: it closes."""
        if self.dy < 0:
            wide = fingers == 4
            if self.alt and wide != self.wide:
                self.close(False)     # the other list is open: start again
            if not self.alt:
                log(f"{fingers}-finger swipe up: switcher open"
                    + (", both desktops" if wide else ""))
                self.overview(wide)
        else:
            log(f"{fingers}-finger swipe down"
                + (": switcher closed" if self.alt else ""))
            self.close(False)

    def back(self):
        """A swipe in from a side: the Back key. The switcher, the launcher and
        the quick panel are closed by it instead, as by a tap outside."""
        if self.alt:
            self.close(False)
            log("back: switcher closed")
            return
        launcher, quick = launcher_pids(), quick_pids()
        end(launcher + quick)
        if launcher or quick:
            log("back: %s closed" % ("launcher" if launcher else "quick panel"))
        else:
            self.tap(KEY_BACK)
            log("back")

    def make_room(self):
        """Before the switcher opens: away with the on-screen keyboard (see
        Touch.frame()), the launcher and the quick panel."""
        end(launcher_pids() + quick_pids())
        if osk_visible():
            osk_hide()
            time.sleep(0.2)

    def hand(self, what):
        """Four fingers on the screen, as our labwc has seen them. Together:
        the switcher, or away with it. To a side: the other desktop, the picture
        following the fingers. Up and down: as on the trackpad, see updown()."""
        if what == "up" and self.alt and self.wide:
            return
        opened = self.alt
        self.close(False)
        if what == "up":
            log("touch: four fingers up: switcher, both desktops")
            self.make_room()
            self.overview(True)
        elif what == "down":
            log("touch: four fingers down" + (": switcher closed" if opened else ""))
        elif what in ("left", "right"):
            log(f"touch: four fingers to the {what}: the other desktop")
            self.desktop(what == "left")
        elif opened:
            log("touch: four fingers together: switcher closed")
        else:
            log("touch: four fingers together: switcher")
            self.make_room()
            self.overview(False)

    def command(self, word):
        if word == "back":
            self.back()
            return
        if word == "wake":
            # x2-idle: a finger on the fingerprint reader, the display is off.
            self.tap(KEY_WAKEUP)
            log("display: woken by the fingerprint reader")
            return
        if word.startswith("fingers-"):
            self.hand(word[8:])
            return
        if word == "switcher-closed":
            # Our labwc has ended it, at a click or tap. Let go of Alt now: a
            # mouse click is not seen here, and the next key would be typed
            # with Alt until the switcher's time is up.
            if self.alt:
                log("switcher: ended by a click or tap")
                self.close(True)
            return
        if word == "next":
            self.step(1); self.close(True)
        elif word == "prev":
            self.step(-1); self.close(True)
        elif word == "overview":
            if self.alt:
                self.close(False)
            else:
                self.overview(False)
        elif word == "cancel":
            self.close(False)
        elif word == "launcher":
            self.close(False)
            self.tap(KEY_PROG2)
        else:
            return
        log(f"command: {word}")

    def tapped(self, where, from_bottom=None):
        """A tap or click happened somewhere (we cannot see on what; for a
        tap on the screen, how many mm from the bottom edge)."""
        if self.alt:
            # On a thumbnail labwc has picked that window by now and Esc does
            # nothing (rc.xml binds Alt-Esc to no action, so no program gets
            # it). Anywhere else the switcher is still open and Esc closes it.
            time.sleep(0.15)
            self.close(False)
            log(f"switcher: ended by a tap ({where})")
        elif launcher_pids():
            if labwc_closes_launcher():
                return
            # Typing on the on-screen keyboard is not a tap outside.
            if from_bottom is not None and from_bottom < OSK_MM and osk_visible():
                return
            # A tap on an entry starts it and the launcher goes away by
            # itself. If it is still there, the tap was outside: close it.
            time.sleep(0.12)
            for pid in launcher_pids():
                try:
                    os.kill(pid, 15)
                    log(f"launcher: closed by a tap outside ({where})")
                except OSError:
                    pass
        elif pids_of(LEAVE, 1.0):
            # The power menu (a long press of the power button), the same
            # way: a tap on one of its buttons ends it by itself. Only while
            # the menu is its only window (not "in front": the tap outside
            # may have put another window in front): the same program then asks "do
            # you really want to log out?", and that question, like the one
            # the start menu's entries open, must stay (seen 2026-12-17: it
            # was closed at the first touch of the trackpad).
            time.sleep(0.2)
            if not leave_menu_only():
                return
            for pid in pids_of(LEAVE, 1.0):
                try:
                    # SIGKILL: lxqt-leave does not end on SIGTERM while its
                    # dialog is open (tried 2026-12-17), and it has nothing
                    # to save.
                    os.kill(pid, 9)
                    log(f"power menu: closed by a tap outside ({where})")
                except OSError:
                    pass

    def tick(self):
        if self.deadline is not None and time.monotonic() >= self.deadline:
            log("switcher left open: closed")
            self.close(False)

    def line(self, text):
        if "POINTER_BUTTON" in text:
            # A tap or click on the trackpad. Matched loosely: the layout of
            # this line differs from the gesture lines.
            if DEBUG:
                log("  " + " ".join(text.split()))
            if "released" in text:
                self.tapped("trackpad")
            return
        m = LINE.search(text)
        if not m:
            return
        if DEBUG:
            log("  " + " ".join(text.split()))
        kind, rest = m.groups()
        if kind == "POINTER_BUTTON":
            if "released" in rest:
                self.tapped("trackpad")
            return
        fingers = int(rest.split()[0]) if rest.split() else 0
        if kind.endswith("BEGIN"):
            self.fingers = fingers
            self.dx = self.dy = 0.0
            self.axis = None
            self.steps = 0
            self.scale = 1.0
            return
        if kind == "GESTURE_SWIPE_UPDATE" and self.fingers == 3:
            c = COORDS.search(rest)
            if not c:
                return
            self.dx += float(c.group(1))
            self.dy += float(c.group(2))
            if self.axis is None:
                # Up or down needs less travel, but must clearly lead.
                if abs(self.dy) > START_V and abs(self.dy) > 2 * abs(self.dx):
                    self.axis = "v"
                elif abs(self.dx) > START and abs(self.dx) > abs(self.dy):
                    self.axis = "h"
            if self.axis == "h":
                self.sideways(START, STEP)
        elif kind == "GESTURE_SWIPE_END" and self.fingers == 3:
            if self.axis == "h":
                log(f"3-finger swipe {'right' if self.dx > 0 else 'left'}: {self.steps:+d}")
                self.close(True)
            elif self.axis == "v":
                self.updown(3)
            self.fingers = 0
        elif kind == "GESTURE_SWIPE_UPDATE" and self.fingers == 4:
            # Up or down: as with three fingers. Sideways with the switcher
            # open: through its windows, as with three fingers (closing it
            # and changing desktop showed the preview, the old picture and
            # the new one in a row, seen 2026-12-23). Otherwise to the other
            # desktop, once per swipe; the picture follows the fingers:
            # fingers to the left bring the desktop on the right.
            c = COORDS.search(rest)
            if c and self.axis in (None, "h"):
                self.dx += float(c.group(1))
                self.dy += float(c.group(2))
                if self.axis is None:
                    if (abs(self.dy) > START_V_4
                            and abs(self.dy) > 2 * abs(self.dx)):
                        self.axis = "v"
                    elif abs(self.dx) > START_4 and abs(self.dx) > abs(self.dy):
                        self.axis = "h" if self.alt else "d"
                        if self.axis == "d":
                            right = self.dx < 0
                            log(f"4-finger swipe {'left' if right else 'right'}: the "
                                f"desktop on the {'right' if right else 'left'}")
                            self.desktop(right)
                if self.axis == "h":
                    self.sideways(START_4, STEP_4)
        elif kind == "GESTURE_SWIPE_END" and self.fingers == 4:
            if self.axis == "h":
                log(f"4-finger swipe {'right' if self.dx > 0 else 'left'}: "
                    f"{self.steps:+d}")
                self.close(True)
            elif self.axis == "v":
                self.updown(4)
            elif self.axis is None:
                # Said, so that the distances can be set by what swipes are.
                log(f"4-finger swipe, moved {self.dx:+.0f}/{self.dy:+.0f}: "
                    "too short or not straight, nothing")
            self.fingers = 0
        elif kind == "GESTURE_PINCH_UPDATE" and self.fingers == 4:
            s = SCALE.search(rest)
            if s:
                self.scale = float(s.group(1))
            c = COORDS.search(rest)
            if c:
                self.dx += float(c.group(1))
                self.dy += float(c.group(2))
        elif kind == "GESTURE_PINCH_END" and self.fingers == 4:
            what = (f"4-finger pinch (scale {self.scale:.2f}, moved "
                    f"{self.dx:+.0f}/{self.dy:+.0f})")
            if self.scale < PINCH_IN or self.scale > PINCH_OUT:
                log(f"4-finger pinch (scale {self.scale:.2f}): launcher")
                self.close(False)
                self.tap(KEY_PROG2)
            elif ((abs(self.scale - 1.0) > EASY_SCALE
                   or max(abs(self.dx), abs(self.dy)) > EASY_MOVE)
                  and pids_of(LAUNCHER, 0.0)):
                # The launcher is open: x2-launcher's second call closes it.
                log(what + ": launcher closed")
                self.close(False)
                self.tap(KEY_PROG2)
            else:
                # Said too: a swipe that libinput took for a pinch shows here.
                log(what + ": nothing")
            self.fingers = 0


class Placer:
    """Virtual pointer with absolute positions (like a virtual machine's
    tablet): puts the pointer at a place on the screen. A device of its own,
    because one device cannot be both a mouse and this."""
    SPAN = 32767

    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY)
        for bit in (EV_KEY, EV_ABS):
            fcntl.ioctl(self.fd, UI_SET_EVBIT, bit)
        fcntl.ioctl(self.fd, UI_SET_KEYBIT, BTN_LEFT)
        for axis in (ABS_X, ABS_Y):
            fcntl.ioctl(self.fd, UI_SET_ABSBIT, axis)
            fcntl.ioctl(self.fd, UI_ABS_SETUP,
                        struct.pack("HH6i", axis, 0, 0, 0, self.SPAN, 0, 0, 0))
        setup = struct.pack("HHHH80sI", 0x06, 0x1d6b, 0x0106, 1,
                            b"x2 long-press pointer", 0)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)

    def move(self, fx, fy):
        """To a place given as fractions (0..1) of the screen's width and
        height, as the screen is turned right now."""
        for axis, f in ((ABS_X, fx), (ABS_Y, fy)):
            os.write(self.fd, EVENT.pack(0, 0, EV_ABS, axis,
                                         int(min(1.0, max(0.0, f)) * self.SPAN)))
        os.write(self.fd, EVENT.pack(0, 0, EV_SYN, 0, 0))


class Mouse:
    """Virtual mouse that can only nudge the pointer and right-click."""

    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY)
        for bit in (EV_KEY, EV_REL):
            fcntl.ioctl(self.fd, UI_SET_EVBIT, bit)
        for key in (BTN_LEFT, BTN_RIGHT):
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, key)
        for rel in (0, 1):
            fcntl.ioctl(self.fd, UI_SET_RELBIT, rel)
        setup = struct.pack("HHHH80sI", 0x06, 0x1d6b, 0x0104, 1,
                            b"x2 long-press", 0)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, setup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        try:
            self.place = Placer()
        except OSError as err:
            log(f"long-press: no pointer placer: {err}")
            self.place = None

    def emit(self, etype, code, value):
        os.write(self.fd, EVENT.pack(0, 0, etype, code, value))
        os.write(self.fd, EVENT.pack(0, 0, EV_SYN, 0, 0))

    def right_click(self, at=None):
        # First put the pointer where the finger is: a touch does not always
        # take the pointer along (seen 2026-12-17: the desktop's menu opened
        # where the trackpad had left the pointer).
        if at is not None and self.place is not None:
            self.place.move(*at)
            time.sleep(0.03)
        # A one-pixel nudge and back makes the compositor give the pointer to
        # the window under it; a touch on its own takes the pointer away.
        self.emit(EV_REL, 0, 1)
        self.emit(EV_REL, 0, -1)
        time.sleep(0.03)
        self.emit(EV_KEY, BTN_RIGHT, 1)
        time.sleep(0.03)
        self.emit(EV_KEY, BTN_RIGHT, 0)


class Hold:
    """The finger or the pen held still on the screen: a right-click."""

    def __init__(self, kind, path):
        self.kind, self.path = kind, path
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            info = fcntl.ioctl(self.fd, EVIOCGABS + ABS_X, bytes(24))
        except OSError:
            os.close(self.fd)
            raise
        res = struct.unpack("6i", info)[5] or 55
        self.limit = MOVE_MM * res
        self.axes = []            # per axis: lowest value, span, size in mm
        for code in (ABS_X, ABS_Y):
            try:
                a = struct.unpack("6i", fcntl.ioctl(self.fd, EVIOCGABS + code, bytes(24)))
            except OSError:
                a = (0, 0, 0, 0, 0, 0)
            span = (a[2] - a[1]) or 1
            self.axes.append((a[1], span, span / (a[5] or res)))
        self.hold = HOLD_PEN if kind == "pen" else HOLD_TOUCH
        self.x = self.y = 0
        self.down = self.cancelled = self.fired = False
        self.origin = None
        self.since = 0.0
        self.slot = 0
        self.fingers = set()

    def deadline(self):
        if self.down and not self.cancelled and not self.fired:
            return self.since + self.hold
        return None

    def handle(self, etype, code, value):
        if etype == EV_ABS:
            if code == ABS_X:
                self.x = value
            elif code == ABS_Y:
                self.y = value
            elif code == ABS_MT_SLOT:
                self.slot = value
            elif code == ABS_MT_TRACKING_ID:
                if value < 0:
                    self.fingers.discard(self.slot)
                else:
                    self.fingers.add(self.slot)
        elif etype == EV_KEY and code == BTN_TOUCH:
            self.down = bool(value)
            if self.down:
                self.since = time.monotonic()
                self.origin = None
                self.cancelled = self.fired = False
        elif etype == EV_SYN and code == 0 and self.down:
            if len(self.fingers) > 1:
                self.cancelled = True
            if self.origin is None:
                self.origin = (self.x, self.y)
            elif (abs(self.x - self.origin[0]) > self.limit
                  or abs(self.y - self.origin[1]) > self.limit):
                self.cancelled = True

    def where(self):
        """Where the hold began, as fractions (0..1) of the screen's width and
        height, as the screen is turned right now."""
        x, y = self.origin or (self.x, self.y)
        (xlo, xspan, w), (ylo, yspan, h) = self.axes
        fx, fy = (x - xlo) / xspan, (y - ylo) / yspan
        rot = orientation()
        if rot == "90":
            return 1 - fy, fx
        if rot == "180":
            return 1 - fx, 1 - fy
        if rot == "270":
            return fy, 1 - fx
        return fx, fy

    def from_bottom(self):
        """mm from where the hold began to the bottom edge, as the screen is
        turned right now."""
        x, y = self.origin or (self.x, self.y)
        (xlo, xspan, w), (ylo, yspan, h) = self.axes
        px, py = (x - xlo) / xspan * w, (y - ylo) / yspan * h
        rot = orientation()
        if rot == "90":
            return w - px
        if rot == "180":
            return py
        if rot == "270":
            return px
        return h - py

    def read(self):
        data = os.read(self.fd, EVENT.size * 64)
        for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _, _, etype, code, value = EVENT.unpack_from(data, off)
            self.handle(etype, code, value)

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


def open_holds():
    """A Hold for the touchscreen and one for the pen; [] if one cannot open."""
    holds = []
    try:
        for kind, path in find_holds().items():
            holds.append(Hold(kind, path))
    except OSError as err:
        log(f"long-press: {err}")
        for h in holds:
            h.close()
        return []
    return holds


class Touch:
    """The touchscreen: one finger up from the bottom edge, and taps."""

    def __init__(self, path, engine):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        axes = []
        for code, fallback in ((ABS_MT_POSITION_X, 233.0), (ABS_MT_POSITION_Y, 155.0)):
            info = struct.unpack("6i", fcntl.ioctl(self.fd, EVIOCGABS + code, bytes(24)))
            lo, hi, res = info[1], info[2], info[5]
            axes.append((lo, (hi - lo) or 1, (hi - lo) / res if res else fallback))
        self.reset(engine, axes)

    def reset(self, engine, axes):
        self.engine = engine
        self.axes = axes          # per axis: lowest value, span, size in mm
        self.slot = 0
        self.raw = {}             # slot -> [x, y] as the device reports them
        self.down = set()         # slots with a finger on them
        self.touching = False
        self.up = 0.0             # how far up the finger has been, mm
        self.showing = False      # its swipe has shown the panel so far

    def point(self, slot):
        """(across, down, height) in mm, as the screen is turned right now."""
        x, y = self.raw.get(slot, [0, 0])
        (xlo, xspan, w), (ylo, yspan, h) = self.axes
        px, py = (x - xlo) / xspan * w, (y - ylo) / yspan * h
        if self.rot == "90":
            return h - py, px, w
        if self.rot == "180":
            return w - px, h - py, h
        if self.rot == "270":
            return py, w - px, w
        return px, py, h

    def handle(self, etype, code, value):
        if etype == EV_ABS:
            if code == ABS_MT_SLOT:
                self.slot = value
            elif code == ABS_MT_TRACKING_ID:
                if value < 0:
                    self.down.discard(self.slot)
                else:
                    self.down.add(self.slot)
            elif code == ABS_MT_POSITION_X:
                self.raw.setdefault(self.slot, [0, 0])[0] = value
            elif code == ABS_MT_POSITION_Y:
                self.raw.setdefault(self.slot, [0, 0])[1] = value
        elif etype == EV_SYN and code == 0:
            self.frame()

    def frame(self):
        now = time.monotonic()
        count = len(self.down)
        if not self.touching:
            if count == 0:
                return
            self.touching = True
            self.single = count == 1
            self.first = next(iter(self.down))
            self.since = now
            self.rot = orientation()
            self.start = self.point(self.first)
            self.edge = self.start[2] - self.start[1] <= EDGE_MM
            self.fired = False
            self.far = self.up = 0.0
            self.showing = False
            return
        if count > 1:
            self.single = False
        if self.first in self.down:
            across, down, _ = self.point(self.first)
            side = abs(across - self.start[0])
            up = self.start[1] - down
            self.far = max(self.far, side, abs(up))
            self.up = max(self.up, up)
            if self.showing and self.up >= LONG_MM:
                self.showing = False
                self.switcher()
            if (self.edge and self.single and not self.fired
                    and now - self.since < SWIPE_S
                    and up >= SWIPE_MM and up > 1.5 * side):
                self.fired = True
                if labwc_swipes():
                    return            # it says so itself: see swiped_up()
                # The packaged labwc.
                # With the panel hidden (auto-hide) the first swipe brings
                # the panel back; with it showing, a swipe opens the switcher.
                # While the on-screen keyboard is showing, only in the empty
                # corners beside it: a swipe over the keys types a few of
                # them, the panel then takes the keyboard away and the
                # switcher opens over the gap.
                width = self.axes[0][2] + self.axes[1][2] - self.start[2]
                left, right = OSK_SIDE_MM[self.rot in ("90", "270")]
                corner = self.start[0] <= left or width - self.start[0] <= right
                keyboard = osk_visible()
                if keyboard and corner:
                    # Put the keyboard away first: left to itself it goes
                    # only when the panel takes the focus, and keeps its part
                    # of the screen reserved, so the switcher showed a gap.
                    osk_hide()
                    time.sleep(0.2)
                if keyboard and not corner:
                    log("touch: swipe up from the bottom edge: over the on-screen keyboard, ignored")
                elif panel_reveal():
                    log("touch: swipe up from the bottom edge: panel shown")
                else:
                    log("touch: swipe up from the bottom edge")
                    self.engine.command("overview")
        if count == 0:
            self.touching = False
            if (self.single and not self.fired and self.far < TAP_MM
                    and now - self.since < TAP_S):
                self.engine.tapped("touch", self.start[2] - self.start[1])

    def swiped_up(self):
        """labwc has taken the finger for a swipe up from the bottom edge. It
        may still be on the screen, or have gone on or left already."""
        self.fired = True
        if self.engine.alt:
            self.engine.close(False)
            log("touch: swipe up from the bottom edge: switcher closed")
        elif self.up >= LONG_MM:
            self.switcher()
        else:
            # Over a fullscreen window labwc has brought the panel's layer into
            # view by now; a panel that hides itself has to come out as well.
            panel_reveal()
            self.showing = self.touching
            log("touch: short swipe up from the bottom edge: panel")

    def switcher(self):
        self.engine.make_room()
        log(f"touch: long swipe up from the bottom edge ({self.up:.0f} mm)")
        self.engine.command("overview")

    def read(self):
        data = os.read(self.fd, EVENT.size * 64)
        for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _, _, etype, code, value = EVENT.unpack_from(data, off)
            self.handle(etype, code, value)

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


def open_ctl():
    try:
        os.makedirs(os.path.dirname(CTL), exist_ok=True)
        if os.path.exists(CTL):
            os.unlink(CTL)
        os.mkfifo(CTL, 0o600)
        # Let the desktop user send words too (the "tasks" key on the keyboard
        # sends "overview" through x2-switcher): group video, which the user
        # is in for the backlight.
        try:
            os.chown(CTL, 0, grp.getgrnam("video").gr_gid)
            os.chmod(CTL, 0o620)
        except (KeyError, OSError) as err:
            log(f"control pipe stays root only: {err}")
        return os.open(CTL, os.O_RDWR | os.O_NONBLOCK)
    except OSError as err:
        log(f"no control pipe: {err}")
        return None


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "probe":
        print("trackpad:", find_pad() or "not found (keyboard cover detached?)")
        print("touchscreen:", find_touch() or "not found")
        print("screen rotation:", orientation())
        print("long-press devices:", find_holds() or "none found")
        print("long-press allow list:", ", ".join(allow_list()))
        print("app in front:", front_app() or "(none or unknown)")
        return 0
    if arg == "test":
        engine = Engine(PrintKeyboard())
        for text in sys.stdin:
            engine.line(text)
        engine.close(False)
        return 0
    engine = Engine(Keyboard())
    ctl = open_ctl()
    proc = master = None
    watching = None
    node = None          # identity of the trackpad's device node
    touch = None
    touch_retry = 0.0
    try:
        mouse = Mouse()
    except OSError as err:
        log(f"long-press: no virtual mouse: {err}")
        mouse = None
    allow = allow_list()
    told = ("", 0.0)     # what labwc says was pressed last, and when it said so
    holds = []
    holds_retry = 0.0
    keys = None          # keyd's keyboard, read for the tasks key and the
    keys_retry = 0.0     # power button
    power_at = None      # when the power button went down, while it is held
    gap = asleep()
    woke = -10.0         # when the last resume from sleep was noticed
    buf = b""
    while True:
        if proc is not None and proc.poll() is None and node_id(watching) != node:
            # The cover was taken off (and perhaps put back): the device node
            # is gone or new, but libinput keeps waiting on the old one.
            proc.terminate()
            proc.wait()
        if proc is not None and proc.poll() is not None:
            os.close(master)
            proc = master = None
            watching = "?"
            engine.close(False)
        if proc is None:
            pad = find_pad()
            if pad != watching:
                log(f"trackpad: {pad or 'gone'}")
                watching = pad
            if pad:
                # A pty, so that libinput writes each line as it happens.
                master, slave = pty.openpty()
                proc = subprocess.Popen(
                    # --enable-tap: without it this reader does not see
                    # taps as clicks (the compositor has its own setting).
                    ["libinput", "debug-events", "--enable-tap", "--device", pad],
                    stdin=subprocess.DEVNULL, stdout=slave,
                    stderr=subprocess.DEVNULL)
                os.close(slave)
                buf = b""
                node = node_id(pad)
        if touch is None and time.monotonic() >= touch_retry:
            touch_retry = time.monotonic() + 3.0
            path = find_touch()
            if path:
                try:
                    touch = Touch(path, engine)
                    log(f"touchscreen: {path}")
                except OSError as err:
                    log(f"touchscreen: {err}")
        if mouse is not None and not holds and time.monotonic() >= holds_retry:
            holds_retry = time.monotonic() + 3.0
            holds = open_holds()
            if holds:
                log("long-press: " + ", ".join(f"{h.kind} {h.path}" for h in holds))
        if keys is None and time.monotonic() >= keys_retry:
            keys_retry = time.monotonic() + 3.0
            path = find_keys()
            if path:
                try:
                    keys = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                    log(f"tasks key: {path}")
                except OSError as err:
                    log(f"tasks key: {err}")
        fds = [fd for fd in (master, ctl, keys) if fd is not None]
        if touch is not None:
            fds.append(touch.fd)
        fds.extend(h.fd for h in holds)
        # Wake up now and then to look for devices that came or went.
        timeout = 5.0 if proc and touch and (holds or not mouse) else 3.0
        waits = [engine.deadline] + [h.deadline() for h in holds]
        if power_at is not None:
            waits.append(power_at + POWER_HOLD)
        for d in waits:
            if d is not None:
                timeout = min(timeout, max(0.0, d - time.monotonic()))
        ready, _, _ = select.select(fds, [], [], timeout)
        engine.tick()
        if keys is not None and keys in ready:
            # The tasks key (5th in the top row): open the switcher, or close
            # it. Read here and not bound in labwc, because labwc runs no key
            # bindings while its switcher is open, so a binding could open
            # the switcher but never close it.
            try:
                data = os.read(keys, EVENT.size * 64)
            except OSError:
                data = b""
            if not data:
                # keyd was restarted: its keyboard is a new device
                os.close(keys)
                keys = None
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, off)
                if etype == EV_KEY and code == KEY_SCALE and value == 1:
                    engine.command("overview")
                elif etype == EV_KEY and code == KEY_POWER and value == 1:
                    # The press that woke the tablet is not a command.
                    if abs(asleep() - gap) > 0.5:
                        gap, woke = asleep(), time.monotonic()
                    if time.monotonic() - woke < 1.5:
                        log("power button: this press woke the tablet, ignored")
                    else:
                        power_at = time.monotonic()
                elif etype == EV_KEY and code == KEY_POWER and value == 0:
                    if power_at is not None:
                        power_at = None
                        log("power button: short press, suspend")
                        engine.tap(KEY_PROG4)
        if abs(asleep() - gap) > 0.5:
            gap, woke = asleep(), time.monotonic()
        if power_at is not None and time.monotonic() >= power_at + POWER_HOLD:
            power_at = None
            log("power button: held, power menu")
            engine.tap(KEY_PROG3)
        try:
            for h in holds:
                if h.fd in ready:
                    h.read()
        except OSError as err:
            # The device went away (for example across a suspend).
            log(f"long-press: {err}")
            for h in holds:
                h.close()
            holds = []
        for h in holds:
            d = h.deadline()
            if d is not None and time.monotonic() >= d:
                h.fired = True
                app = front_app()
                place = pressed_on(h, told)
                if place == "quick":
                    # Its tiles have a long press of their own.
                    log(f"long press ({h.kind}) in the quick panel: left alone")
                elif place == "list" and h.kind == "pen":
                    # The menu opens under the pen, with "Close" there, and
                    # lifting it is a click. (labwc keeps a finger from it.)
                    log("long press (pen) on a list of windows: left alone")
                elif place in ("panel", "list"):
                    # The panel has no long press of its own; its menus
                    # (close a window, configure) need a right-click.
                    mouse.right_click(h.where())
                    log(f"right-click ({h.kind}) on the panel")
                elif place == "keyboard":
                    # Holding a key (Backspace repeating, say) is not a
                    # right-click at wherever the pointer happens to be.
                    log(f"long press ({h.kind}) on the on-screen keyboard: left alone")
                elif any(app.startswith(a) for a in allow):
                    mouse.right_click(h.where())
                    log(f"right-click ({h.kind}) in {app}")
                elif not app:
                    # No window in front: the hold is on the empty desktop,
                    # whose menu opens on a right-click only. (labwc closes
                    # its menu when a button or touch is let go later than
                    # ignoreButtonReleasePeriod after it opened; rc.xml sets
                    # that to 1.5 s, time enough to lift the finger.)
                    mouse.right_click(h.where())
                    log(f"right-click ({h.kind}) on the desktop")
                else:
                    log(f"long press ({h.kind}) left to the app: {app or 'unknown'}")
        if master is not None and master in ready:
            try:
                data = os.read(master, 65536)
            except OSError:
                data = b""
            if not data:
                proc.wait()
                continue
            buf += data
            *lines, buf = BREAK.split(buf)
            for raw in lines:
                engine.line(raw.decode("utf-8", "replace"))
        if touch is not None and touch.fd in ready:
            try:
                touch.read()
            except OSError as err:
                # The device went away (for example across a suspend).
                log(f"touchscreen: {err}")
                touch.close()
                touch = None
        if ctl is not None and ctl in ready:
            try:
                words = os.read(ctl, 4096).decode("ascii", "replace").split()
            except OSError:
                words = []
            for word in words:
                if word == "edge-bottom":
                    if touch is not None:
                        touch.swiped_up()
                elif word in ("edge-left", "edge-right"):
                    engine.back()
                elif word in ("on-panel", "on-list", "on-keyboard", "on-other"):
                    told = (word[3:], time.monotonic())
                else:
                    engine.command(word)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
EOF
sudo chmod 755 /usr/local/sbin/x2-gestures
sudo tee /etc/systemd/system/x2-gestures.service >/dev/null <<'EOF'
[Unit]
Description=x2: trackpad and touchscreen gestures, long-press right-click, for labwc

[Service]
ExecStart=/usr/local/sbin/x2-gestures
RuntimeDirectory=x2-gestures
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable x2-gestures.service
sudo systemctl restart x2-gestures.service

echo "== 10. time zone"
# The image comes set to GMT. TIMEZONE=Area/City sets a zone; without it a zone
# already chosen is kept, and a fresh image goes to UTC.
if [ -n "${TIMEZONE:-}" ]; then
    sudo timedatectl set-timezone "$TIMEZONE"
else
    case "$(timedatectl show -p Timezone --value 2>/dev/null)" in
        ""|GMT|UTC|Etc/*) sudo timedatectl set-timezone UTC ;;
        *) echo "   time zone already set; kept (TIMEZONE= to change it)" ;;
    esac
fi

echo "== 11. fingerprint reader (skip with X2_FINGERPRINT=0)"
# The sensor sits behind Google's fingerprint controller (/dev/cros_fp). The
# packaged libfprint has no driver for it; one exists as libfprint merge request
# 512 ("crfpmoc"), not merged as of 2026-12-16. This builds libfprint from that
# request plus four local fixes (fingerprint/crfpmoc-x2.patch next to this
# script) into /usr/local/lib and makes the packaged fprintd load it. The
# packaged files stay untouched. Tested 2026-12-16: enrol, match, wrong finger
# rejected, and the same again after a reboot.
# The patch keeps the controller's encryption seed in /var/lib/fprint/crfpmoc-seed
# (root only). A fresh install gets a new seed, so fingers are enrolled again.
FP_COMMIT=56442591a5c302a906289f30988fb50fc3d82ed6
FP_PATCH="$(cd "$(dirname "$0")" && pwd)/fingerprint/crfpmoc-x2.patch"
FP_DIR="$HOME/x2-fp-build"
if [ "${X2_FINGERPRINT:-1}" = 0 ]; then
    echo "   skipped"
elif [ ! -e "$FP_PATCH" ]; then
    echo "   fingerprint/crfpmoc-x2.patch not found next to this script: skipped"
else
    sudo apk add fprintd libfprint
    sudo apk add --virtual .x2-fp-build git build-base meson samurai glib-dev \
        libgusb-dev libgudev-dev nss-dev pixman-dev openssl-dev
    mkdir -p "$FP_DIR"
    [ -d "$FP_DIR/libfprint" ] || git clone https://gitlab.freedesktop.org/libfprint/libfprint.git "$FP_DIR/libfprint"
    (
        cd "$FP_DIR/libfprint"
        # If the merge request has been rebased since, this commit is no longer
        # in it: the checkout fails and the patch needs a fresh look.
        git fetch origin merge-requests/512/head
        git checkout -f "$FP_COMMIT"
        git apply "$FP_PATCH"
        rm -rf build
        meson setup build --prefix=/usr/local --libdir=lib --buildtype=release \
            -Ddrivers=default -Ddoc=false -Dintrospection=false \
            -Dudev_rules=disabled -Dudev_hwdb=disabled \
            -Dinstalled-tests=false -Dgtk-examples=false
        ninja -C build
        sudo install -m 755 build/libfprint/libfprint-2.so.2.0.0 /usr/local/lib/libfprint-2.so.2.0.0
        sudo ln -sf libfprint-2.so.2.0.0 /usr/local/lib/libfprint-2.so.2
    )
    # /lib is searched before /usr/local/lib, so tell fprintd where to look.
    sudo mkdir -p /etc/systemd/system/fprintd.service.d
    sudo tee /etc/systemd/system/fprintd.service.d/10-x2-crfpmoc.conf >/dev/null <<'EOF'
# x2: use the libfprint built from merge request 512 (ChromeOS driver crfpmoc)
# in /usr/local/lib instead of the packaged one. Written 2026-12-16.
[Service]
Environment=LD_LIBRARY_PATH=/usr/local/lib
EOF
    sudo systemctl daemon-reload
    sudo systemctl stop fprintd.service 2>/dev/null || true
    # The build tools (about 380 MB) are not needed afterwards.
    sudo apk del .x2-fp-build
    echo "   Enrol a finger yourself: fprintd-enroll (the first touch has no prompt),"
    echo "   then check with fprintd-verify."
fi

echo "== 12. charging light off (skip with X2_CHARGE_LED=1)"
# The light next to the USB-C ports (amber while charging, blue when full) is
# driven by the EC. Taking it out of automatic mode and setting it to 0 keeps
# it dark. The rule applies whenever the LED appears, so also at every boot.
if [ "${X2_CHARGE_LED:-0}" = 1 ]; then
    sudo rm -f /etc/udev/rules.d/50-x2-charge-led-off.rules
else
    sudo tee /etc/udev/rules.d/50-x2-charge-led-off.rules >/dev/null <<'EOF'
# x2: keep the charging light off (the owner's choice, 2026-12-16). The EC
# normally drives it: amber while charging, blue when full. Written by
# setup-hardware.sh; delete this file and reboot to get the light back.
ACTION=="add", SUBSYSTEM=="leds", KERNEL=="chromeos:multicolor:charging", ATTR{trigger}="none", ATTR{brightness}="0"
EOF
    sudo udevadm control --reload
    sudo udevadm trigger --action=add --subsystem-match=leds --sysname-match="chromeos:multicolor:charging"
fi

echo "== 13. accelerometer interrupts off (skip with X2_SENSOR_QUIET=0)"
# The EC sends the kernel an interrupt for every accelerometer reading, 12.5 a
# second, whether or not anything reads them. Off saves 5 to 7 mA when idle
# (measured 2026-12-17). Rotation does not need them. The sleep hook of step 3
# calls the same helper after every resume.
if [ "${X2_SENSOR_QUIET:-1}" = 0 ]; then
    sudo systemctl disable x2-sensor-quiet.service 2>/dev/null
    [ -x /usr/local/sbin/x2-sensor-quiet ] && sudo /usr/local/sbin/x2-sensor-quiet on
    sudo rm -f /etc/systemd/system/x2-sensor-quiet.service /usr/local/sbin/x2-sensor-quiet
    sudo systemctl daemon-reload
else
    sudo tee /usr/local/sbin/x2-sensor-quiet >/dev/null <<'EOF'
#!/bin/sh
# x2-sensor-quiet: stop the embedded controller from interrupting the kernel
# for every accelerometer reading (12.5 a second, its lowest rate). Nothing
# uses that stream: rotation (iio-sensor-proxy, x2-rotate) asks for a reading
# when it wants one. Measured 2026-12-17: 5 to 7 mA less when idle (about 3%).
# The kernel turns the interrupts on when its driver starts and again at
# every resume, so this runs at boot (x2-sensor-quiet.service, "boot" waits
# for the driver) and from the sleep hook after a resume.
#   x2-sensor-quiet [boot]   interrupts off
#   x2-sensor-quiet on       interrupts on again (until the next resume or boot)
# Written by setup-hardware.sh.
E=/usr/local/sbin/ectool
[ -x $E ] || exit 0
if [ "$1" = boot ]; then
    i=0
    while [ $i -lt 30 ] && ! grep -qs cros-ec-accel /sys/bus/iio/devices/*/name; do sleep 1; i=$((i + 1)); done
    sleep 2
fi
v=0; [ "$1" = on ] && v=1
$E motionsense fifo_int_enable $v >/dev/null 2>&1
exit 0
EOF
    sudo chmod 755 /usr/local/sbin/x2-sensor-quiet
    sudo tee /etc/systemd/system/x2-sensor-quiet.service >/dev/null <<'EOF'
[Unit]
Description=x2: accelerometer interrupts from the embedded controller off (x2-sensor-quiet)

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/x2-sensor-quiet boot

[Install]
WantedBy=multi-user.target
EOF
    sudo systemctl daemon-reload
    sudo systemctl enable x2-sensor-quiet.service
    sudo /usr/local/sbin/x2-sensor-quiet
fi

echo "== 14. dimmer screen at the passphrase prompt (skip with X2_BOOT_BRIGHTNESS=0)"
# A hook in the initramfs sets the backlight to a quarter before the prompt
# (the kernel's default is about 60%). The initramfs is rebuilt only when the
# hook changes; "mkinitfs" then also rewrites the kernel partition, as every
# kernel update does. The files it replaces are kept in /boot as
# *.x2-before-brightness.
HOOK=/etc/mkinitfs/hooks/20-x2-boot-brightness.sh
if [ "${X2_BOOT_BRIGHTNESS:-1}" = 0 ]; then
    if [ -e $HOOK ]; then sudo rm -f $HOOK; sudo mkinitfs; fi
else
    cat > /tmp/x2-boot-brightness.sh <<'EOF'
#!/bin/sh
# x2: dim the screen for the passphrase prompt. The kernel starts the
# backlight at its built-in default (951 of 1600); this sets a quarter of the
# maximum before the prompt appears. After the passphrase, systemd puts back
# the level saved at the last shutdown. The developer-mode screen before this
# is drawn by the firmware and cannot be changed from Linux.
# Written by setup-hardware.sh; part of the initramfs, so a change needs
# "sudo mkinitfs" (which also rewrites the kernel partition).
B=/sys/class/backlight/backlight
i=0
while [ ! -e $B/brightness ] && [ $i -lt 30 ]; do sleep 0.1; i=$((i + 1)); done
[ -e $B/brightness ] || exit 0
max=$(cat $B/max_brightness 2>/dev/null)
[ -n "$max" ] && echo $((max / 4)) > $B/brightness 2>/dev/null
exit 0
EOF
    if ! cmp -s /tmp/x2-boot-brightness.sh $HOOK; then
        sudo cp -p /boot/initramfs /boot/initramfs.x2-before-brightness
        sudo cp -p /boot/vmlinuz.kpart /boot/vmlinuz.kpart.x2-before-brightness
        sudo install -m 755 /tmp/x2-boot-brightness.sh $HOOK
        sudo mkinitfs
    fi
    rm -f /tmp/x2-boot-brightness.sh
fi

echo "== 15. keyboard cover unpowered while asleep (skip with X2_COVER_SLEEP_OFF=0)"
# The sleep hook of step 3 cuts the cover's power before a sleep and gives it
# back after the resume, while this file exists. Remove the file to keep the
# cover powered (a key press can then wake the tablet again).
if [ "${X2_COVER_SLEEP_OFF:-1}" = 0 ]; then
    sudo rm -f /etc/x2-cover-off-in-sleep
else
    sudo touch /etc/x2-cover-off-in-sleep
fi

echo "== 16. Bluetooth off while asleep (skip with X2_BT_SLEEP_OFF=0)"
# The sleep hook of step 3 switches Bluetooth off before a sleep, if it is on,
# and on again after the resume, while this file exists.
if [ "${X2_BT_SLEEP_OFF:-1}" = 0 ]; then
    sudo rm -f /etc/x2-bt-off-in-sleep
else
    sudo touch /etc/x2-bt-off-in-sleep
fi

echo "== 17. hibernation (skip with X2_HIBERNATE=0)"
# Hibernation writes memory to disk and powers the tablet off: nothing is
# drawn from the battery, against about 14 mA asleep. Waking is a full boot
# and the disk passphrase, after which the session is back as it was left.
# Four parts:
#  - /swapfile, 8 GB, on the encrypted root, so the saved memory is encrypted
#    too. Its priority is below zram's, so it is used for ordinary swapping
#    only when zram is full.
#  - resume= and resume_offset= on the kernel command line. systemd refuses to
#    hibernate without resume= on a machine without EFI. The kernel itself
#    cannot use them at boot (the disk is still locked then) and goes on.
#  - a hook in the initramfs: it unlocks the disk with the usual passphrase
#    prompt, then tells the kernel where the image is. With an image there
#    the kernel resumes and the hook never returns; without one the boot goes
#    on and the stock unlock step finds the disk already open. The file
#    system is not checked or mounted before this.
#  - hibernate.target and systemd-hibernate.service: this release's systemd
#    package leaves them out (it has only the suspend pair), and logind answers
#    "no" to hibernation while the target is missing. Same content as systemd's.
#  - "x2-setting hibernate" (settings/x2-setting, installed by setup-lxqt.sh)
#    refuses if the swap file has moved since the command line was written.
# An image left unused (after a boot from another disk, say) is wiped when the
# swap file is switched on at the next ordinary boot.
# The command line and the hook are part of the boot image: "mkinitfs" rebuilds
# it and rewrites the kernel partition. Tested 2026-12-18.
SWAP=/swapfile
CMDL=/etc/kernel-cmdline.d/90-x2-resume.conf
RHOOK=/etc/mkinitfs/hooks-extra/90-x2-resume.sh
# The graphics chip's firmware in the initramfs: the start-up kernel then
# brings the GPU up once (the boot splash opens the display device), as it
# does in a session. Without it the restored system finds a GPU whose power
# controller was never set up: "Unable to power on the GPU RSC", and the
# desktop dies with the GPU (18 Dec).
GFILES=/etc/mkinitfs/files/30-x2-hibernate.files
# For the same reason the drivers of the sound hardware, of the thermal
# sensors and of the Bluetooth chip are loaded by the start-up kernel (and the
# resume hook sets the sound and Bluetooth clocks): they cannot be detached for the
# hibernation and attached again (x2-hib-quiesce), so they stay attached and
# must find their hardware as a start that loaded them leaves it.
GMODS=/etc/mkinitfs/modules/30-x2-hibernate.modules
# Only on an encrypted system (the root on /dev/mapper/root, as Nura's encrypted
# install makes it): resume= above names that device, and without encryption the
# whole memory would lie readable on the disk.
if [ "${X2_HIBERNATE:-1}" != 0 ]; then
    x2_dm=/sys/dev/block/$(mountpoint -d /)/dm
    case "$(cat "$x2_dm/name" 2>/dev/null) $(cat "$x2_dm/uuid" 2>/dev/null)" in
        "root CRYPT-"*) ;;
        *) echo "note: this system is not encrypted: hibernation left out"; X2_HIBERNATE=0 ;;
    esac
fi
if [ "${X2_HIBERNATE:-1}" = 0 ]; then
    if [ -e $RHOOK ] || [ -e $CMDL ]; then
        sudo rm -f $RHOOK $CMDL $GFILES $GMODS /etc/kernel-cmdline.d/91-x2-sync-state.conf
        sudo mkinitfs
    fi
    # Not in the block above: a run that broke off half-way leaves these alone.
    sudo rm -f /etc/x2-auto-hibernate /etc/x2-auto-hibernate.off
    sudo rm -f /etc/systemd/system/hibernate.target /etc/systemd/system/systemd-hibernate.service
    sudo rm -f /usr/local/sbin/x2-hib-quiesce /usr/local/sbin/x2-hib-ready /usr/lib/systemd/system-shutdown/x2-cold-restart /etc/modprobe.d/x2-no-coresight.conf /etc/modprobe.d/x2-no-venus.conf
    sudo systemctl daemon-reload
    if [ -e $SWAP ]; then
        sudo swapoff $SWAP 2>/dev/null || true
        sudo sed -i '/^\/swapfile /d; /^# Swap file for hibernation/d' /etc/fstab
        sudo rm -f $SWAP
    fi
else
    if [ ! -e $SWAP ]; then
        sudo fallocate -l 8G $SWAP
        sudo chmod 600 $SWAP
        sudo mkswap -L x2-hibernate $SWAP >/dev/null
    fi
    if ! grep -q '^/swapfile ' /etc/fstab; then
        [ -e /etc/fstab.x2-before-swapfile ] || sudo cp -p /etc/fstab /etc/fstab.x2-before-swapfile
        printf '%s\n' '# Swap file for hibernation, used only after zram (priority 300) is full. From setup-hardware.sh.' '/swapfile none swap sw,pri=10 0 0' | sudo tee -a /etc/fstab >/dev/null
        sudo systemctl daemon-reload
    fi
    grep -q '^/swapfile ' /proc/swaps || sudo swapon -p 10 $SWAP
    if [ ! -e /usr/lib/systemd/system/hibernate.target ]; then
        sudo tee /etc/systemd/system/hibernate.target >/dev/null <<'EOF'
# From setup-hardware.sh (step 17): the systemd package here has no hibernate units.
[Unit]
Description=Hibernate
Documentation=man:systemd.special(7)
DefaultDependencies=no
Requires=systemd-hibernate.service
After=systemd-hibernate.service
StopWhenUnneeded=yes
EOF
        sudo tee /etc/systemd/system/systemd-hibernate.service >/dev/null <<'EOF'
# From setup-hardware.sh (step 17): the systemd package here has no hibernate units.
[Unit]
Description=System Hibernate
Documentation=man:systemd-hibernate.service(8)
DefaultDependencies=no
Requires=sleep.target
After=sleep.target

[Service]
Type=oneshot
# Refuse while a rewritten start-up image waits for its restart (see there).
ExecStartPre=/usr/local/sbin/x2-hib-ready
# Detach the drivers the start-up kernel does not have (see x2-hib-quiesce).
# Here, so that every way of asking for a hibernation passes through it (the
# settings window, LXQt's leave menu, systemctl), and before systemd-sleep
# freezes the session.
ExecStartPre=-/usr/local/sbin/x2-hib-quiesce down
ExecStart=/usr/lib/systemd/systemd-sleep hibernate
EOF
        sudo systemctl daemon-reload
    fi
    # Hibernation by itself: the limits the sleep hook reads (see there).
    # Remove the file to switch it off.
    # Rename the file to x2-auto-hibernate.off to switch it off.
    [ -e /etc/x2-auto-hibernate ] || [ -e /etc/x2-auto-hibernate.off ] || printf '%s\n' '# Hibernate by itself, on battery: after this many hours asleep, or at this' '# battery percentage. Read by the sleep hook (setup-hardware.sh, step 3).' '# Remove this file to switch it off.' 'hours=24' 'percent=15' | sudo tee /etc/x2-auto-hibernate >/dev/null
    x2_here="$(cd "$(dirname "$0")" && pwd)"
    sudo install -m 755 "$x2_here/hibernate/x2-hib-quiesce" /usr/local/sbin/x2-hib-quiesce
    sudo install -m 755 "$x2_here/hibernate/x2-hib-ready" /usr/local/sbin/x2-hib-ready
    # A restart done as a power-off and a power-on (see the file).
    sudo mkdir -p /usr/lib/systemd/system-shutdown
    sudo install -m 755 "$x2_here/hibernate/x2-cold-restart" /usr/lib/systemd/system-shutdown/x2-cold-restart
    # The tracing hardware is not used on this tablet; its drivers cannot be
    # detached and leave clock warnings at every resume.
    printf '%s\n' '# Hibernation (setup-hardware.sh, step 17): tracing hardware, not used here; its drivers' '# cannot be detached and leave clock warnings at every resume.' 'blacklist coresight_tmc' 'blacklist coresight_stm' 'blacklist coresight_funnel' 'blacklist coresight_replicator' 'blacklist coresight' | sudo tee /etc/modprobe.d/x2-no-coresight.conf >/dev/null
    # The hardware video codec's driver must be detached for a hibernation and
    # crashes the third time it is attached again in one session; nothing on
    # this tablet is known to use it, so it is not loaded.
    printf '%s\n' '# Hibernation (setup-hardware.sh, step 17): the video codec driver cannot be detached and' '# attached repeatedly; not loaded.' 'blacklist venus_core' 'blacklist venus_dec' 'blacklist venus_enc' | sudo tee /etc/modprobe.d/x2-no-venus.conf >/dev/null
    # Where the file starts on the device, in pages (the file system's block
    # size and the page size are both 4096).
    x2_off=$(sudo filefrag -v $SWAP | awk '$1 == "0:" { sub(/\.\./, "", $4); print $4; exit }')
    case "$x2_off" in ""|*[!0-9]*) echo "   no offset for $SWAP from filefrag: hibernation not set up" >&2; x2_off= ;; esac
    if [ -n "$x2_off" ]; then
        cat > /tmp/x2-resume.conf <<EOF
# Hibernation (setup-hardware.sh, step 17): where the image is. The offset is
# that of /swapfile and changes if the file is made again.
resume=/dev/mapper/root
resume_offset=$x2_off
EOF
        # fw_devlink.sync_state=timeout. Until every user of a bus or power
        # domain has its driver, the kernel holds them all at their maximum
        # ("sync_state() pending due to ..."). The start-up kernel has few
        # drivers, never gets there, and leaves the maximum votes behind; the
        # restored session believes those it does not use are at zero and never
        # says so again, and the chip cannot reach deep sleep (18 Dec: every
        # sleep of a resumed session ended after 12 s, "EC detected sleep
        # transition timeout"). With this option the kernel stops waiting ten
        # seconds after the last driver arrived. It is needed for ordinary
        # starts as well, now that the video codec's driver is not loaded.
        printf '%s\n' '# Hibernation (setup-hardware.sh, step 17): see there.' 'fw_devlink.sync_state=timeout' > /tmp/x2-sync-state.conf
        if ! cmp -s /tmp/x2-sync-state.conf /etc/kernel-cmdline.d/91-x2-sync-state.conf; then
            sudo mkdir -p /etc/kernel-cmdline.d     # not there on a fresh system
            sudo install -m 644 /tmp/x2-sync-state.conf /etc/kernel-cmdline.d/91-x2-sync-state.conf
            sudo rm -f $RHOOK
        fi
        rm -f /tmp/x2-sync-state.conf
        cat > /tmp/x2-resume.sh <<'EOF'
#!/bin/sh
# x2: resume from hibernation. Runs in the initramfs before the stock unlock
# and mount: unlocks the disk with the usual prompt, then tells the kernel
# where the image is (the swap file's offset, from the kernel command line).
# With an image there the kernel resumes and this never returns; without one
# the boot goes on, and the stock unlock step finds the disk already open.
# The file system must not be checked or mounted before this.
# Written by setup-hardware.sh; part of the initramfs, so a change needs
# "sudo mkinitfs" (which also rewrites the kernel partition).
off=
for x in $(cat /proc/cmdline); do
    case "$x" in resume_offset=*) off=${x#resume_offset=} ;; esac
done
case "$off" in ""|*[!0-9]*) exit 0 ;; esac
[ -e /sys/power/resume ] || exit 0
. /init_functions.sh
. /init_functions_2nd.sh
wait_root_partition
unlock_root_partition
[ -b "$PMOS_ROOT" ] || exit 0
set -- $(stat -L -c '%t %T' "$PMOS_ROOT")
[ -n "$2" ] || exit 0
dev="$((0x$1)):$((0x$2))"
# Clock rates. A kernel does not write a clock rate that it believes is set
# already, and the power-off reset them all; so the restored session never
# writes the rates of clocks it only ever runs at one rate. This start-up
# kernel sets them here instead (18 Dec: without it, no sound and no
# Bluetooth after a resume).
# Only when there is an image to resume: the kernel marks the swap file's
# first page with "S1SUSPEND" in its last ten bytes.
sig=$(dd if="$PMOS_ROOT" bs=1 skip=$((off * 4096 + 4086)) count=10 2>/dev/null | tr -d '\000')
case "$sig" in
S1SUSPEND*|S2SUSPEND*|LINHIB0001*)
    x2_note() { echo "x2: $*"; echo "x2-resume: $*" > /dev/kmsg; }
    # Sound: the speaker's device is opened with the session's format and closed
    # again without a sample sent (aplay sets the format, then finds its input
    # empty); setting the format is what sets the bit clock. Nothing may actually
    # be played or recorded here: a transfer this early is refused by the IOMMU
    # ("bus access error"), and the sound hardware then stays faulty for the whole
    # session (18 Dec). Nothing is done for the microphone (aplay cannot open
    # a recording device without starting it); it worked after a resume anyway.
    i=0
    while [ ! -e /dev/snd/pcmC0D1p ] && [ $i -lt 30 ]; do sleep 0.1; i=$((i + 1)); done
    if [ -e /dev/snd/pcmC0D1p ] && [ -x /usr/bin/aplay ]; then
        : | aplay -q -t raw -D hw:0,1 -f S16_LE -r 48000 -c 2 2>/dev/null; r1=$?
        x2_note "sound clock: speaker $r1"
    else
        x2_note "sound clock: no sound card"
    fi
    # Bluetooth: its driver sets the chip up by itself when loaded and switches it
    # off again two seconds later, which leaves the serial port's clock at the
    # rate the session expects (7372800). Wait for that to be over.
    if [ -e /sys/class/bluetooth/hci0 ]; then
        mkdir -p /sys/kernel/debug
        mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null
        i=0; rate=
        while [ $i -lt 120 ]; do
            if dmesg | grep -q "QCA setup on UART is completed"; then
                rate=$(awk '$1 == "gcc_qupv3_wrap0_s3_clk_src" { print $5; exit }' /sys/kernel/debug/clk/clk_summary 2>/dev/null)
                [ "$rate" = 7372800 ] && break
            fi
            sleep 0.1; i=$((i + 1))
        done
        umount /sys/kernel/debug 2>/dev/null
        x2_note "Bluetooth clock: ${rate:-not set up} after $i waits"
    else
        x2_note "Bluetooth clock: no hci0"
    fi
    # Buses and power domains. This kernel holds them all at their maximum
    # until it stops waiting for drivers it does not have
    # (fw_devlink.sync_state=timeout on the command line: ten seconds after
    # the last driver arrived, "Timed out. Forcing sync_state()"). The
    # restored session never lowers those it does not use itself, and with
    # them at the maximum the chip cannot reach deep sleep. So wait for that
    # moment; usually it has passed while the passphrase was typed.
    i=0
    while [ $i -lt 45 ] && ! dmesg | grep -q "Forcing sync_state"; do
        [ $i = 0 ] && echo "x2: resuming in a few seconds (waiting for the kernel to settle its power votes)"
        sleep 1; i=$((i + 1))
    done
    sleep 1
    x2_note "power votes: $(dmesg | grep -c 'Forcing sync_state') released after $i s of waiting"
    ;;
*)
    echo "x2-resume: no image mark in the swap file ($sig)" > /dev/kmsg
    ;;
esac
echo "x2: looking for a hibernation image on $PMOS_ROOT ($dev), offset $off"
echo "$off" > /sys/power/resume_offset
echo "$dev" > /sys/power/resume
echo "x2: no hibernation image, booting on"
exit 0
EOF
        # Files: the GPU's firmware; the Bluetooth chip's firmware; aplay and
        # its configuration for the resume hook's sound step.
        ls /usr/lib/firmware/qcom/a630_sqe.fw* /usr/lib/firmware/qcom/a630_gmu.bin* /usr/lib/firmware/qca/crbtfw32.tlv* /usr/lib/firmware/qca/crnv32.bin* /usr/bin/aplay /usr/share/alsa/alsa.conf 2>/dev/null > /tmp/x2-gpu-firmware.files
        printf '%s\n' qcom_tsens snd-soc-lpass-sc7180 snd-soc-lpass-cpu snd-soc-lpass-hdmi snd-soc-lpass-platform snd-soc-sc7180 snd-soc-qcom-common snd-soc-adau7002 snd-soc-max98357a hci_uart btqca bluetooth > /tmp/x2-hibernate.modules
        if ! cmp -s /tmp/x2-resume.sh $RHOOK || ! cmp -s /tmp/x2-resume.conf $CMDL || ! cmp -s /tmp/x2-gpu-firmware.files $GFILES || ! cmp -s /tmp/x2-hibernate.modules $GMODS; then
            [ -e /boot/initramfs.x2-before-hibernate ] || sudo cp -p /boot/initramfs /boot/initramfs.x2-before-hibernate
            [ -e /boot/vmlinuz.kpart.x2-before-hibernate ] || sudo cp -p /boot/vmlinuz.kpart /boot/vmlinuz.kpart.x2-before-hibernate
            sudo mkdir -p /etc/kernel-cmdline.d /etc/mkinitfs/hooks-extra /etc/mkinitfs/files
            sudo install -m 644 /tmp/x2-gpu-firmware.files $GFILES
            sudo rm -f /etc/mkinitfs/files/30-x2-gpu-firmware.files
            sudo mkdir -p /etc/mkinitfs/modules
            sudo install -m 644 /tmp/x2-hibernate.modules $GMODS
            sudo install -m 644 /tmp/x2-resume.conf $CMDL
            sudo install -m 755 /tmp/x2-resume.sh $RHOOK
            sudo mkinitfs
        fi
        rm -f /tmp/x2-resume.sh /tmp/x2-resume.conf /tmp/x2-gpu-firmware.files /tmp/x2-hibernate.modules
    fi
fi

echo "== 18. an account of its own for setup work over SSH (skip with X2_AGENT=0)"
# Setup work over SSH (an AI coding agent's, mostly) logs in as "agent", not
# as the owner: the owner's home is closed to other accounts, so without root
# that account reads none of the owner's files. Root it gets from the owner,
# by the switch in the settings window (settings/x2-sudoless), and loses the
# same way. It has no password (key only) and is in no group. The firewall
# drops every connection the account itself starts, to the home network and
# to the internet alike: it needs none (packages are installed as root), and
# the logins it receives are not touched.
# The key: put the public key that setup work uses into
# /home/agent/.ssh/authorized_keys (and take it out of the owner's).
# Off switch:  sudo deluser --remove-home agent; sudo rm /etc/nftables.d/60_x2_agent.nft
#              sudo systemctl reload nftables; chmod 755 "$HOME"
if [ "${X2_AGENT:-1}" != 0 ]; then
    if ! grep -q '^agent:' /etc/passwd; then
        sudo adduser -D -s /bin/ash agent
        # "*": no password fits, but the account is not locked (a locked one
        # is refused by the SSH service even with a key).
        echo 'agent:*' | sudo chpasswd -e
    fi
    sudo install -d -m700 -o agent -g agent /home/agent/.ssh
    sudo chmod 700 /home/agent
    chmod 700 "$HOME"
    uid=$(id -u agent)
    printf '%s\n' '# setup-hardware.sh, step 18: the setup account starts no connections.' 'table inet filter {' '	chain output {' "		meta skuid $uid oifname != \"lo\" ct state new drop comment \"x2: nothing out from the setup account\"" '	}' '}' > /tmp/x2-agent.nft
    if ! cmp -s /tmp/x2-agent.nft /etc/nftables.d/60_x2_agent.nft; then
        sudo install -m644 /tmp/x2-agent.nft /etc/nftables.d/60_x2_agent.nft
        sudo systemctl reload nftables
    fi
    rm -f /tmp/x2-agent.nft
    sudo test -s /home/agent/.ssh/authorized_keys || echo "note: /home/agent/.ssh/authorized_keys is empty; put the setup key there"
    # Logins over SSH by key only (19 Dec): the service took the password of
    # "user" too, on every network the tablet joins. Written only once the
    # setup key is in place, so that a fresh install can still be reached with
    # a password to put it there. The file sorts before the distribution's
    # (sshd keeps the first value it reads). The service here is sshd.pam.
    # Off: sudo rm /etc/ssh/sshd_config.d/40-x2-keys-only.conf; sudo systemctl reload sshd
    if sudo test -s /home/agent/.ssh/authorized_keys; then
        printf '%s\n' '# setup-hardware.sh, step 18: logins over SSH by key only, no passwords.' '# Off: remove this file and reload sshd.' 'PasswordAuthentication no' 'KbdInteractiveAuthentication no' > /tmp/x2-keys-only.conf
        if ! sudo cmp -s /tmp/x2-keys-only.conf /etc/ssh/sshd_config.d/40-x2-keys-only.conf; then
            sudo install -m600 /tmp/x2-keys-only.conf /etc/ssh/sshd_config.d/40-x2-keys-only.conf
            if sudo /usr/sbin/sshd.pam -t; then
                systemctl is-active -q sshd && sudo systemctl reload sshd
            else
                sudo rm /etc/ssh/sshd_config.d/40-x2-keys-only.conf
                echo "note: sshd refused the key-only file; removed again"
            fi
        fi
        rm -f /tmp/x2-keys-only.conf
    fi
fi

echo "== 19. Tailscale (skip with X2_TAILSCALE=0)"
# Reaches the tablet, and the home network from outside, over the owner's
# tailnet. From Alpine's community repository: Tailscale's own install script
# does not know this system's name ("nura"), and its static packages are not
# needed. tailscale-systemd (the service file) comes by itself with systemd.
# The login is the owner's and is not replayed here:
#     sudo tailscale up --accept-routes
# --accept-routes is needed: without it the subnet route to the home network
# that another machine of the tailnet advertises is ignored (on Linux it is
# off unless asked for), and the home network's addresses are out of reach.
# Not --ssh: Tailscale's daemon would then answer SSH itself, past the SSH
# switch in the settings window.
# The firewall is left as it is: port 22 is open on every interface, so the
# SSH service is reachable from the tailnet while that switch is on; the setup
# account's rule (step 18) holds on the Tailscale interface too.
# Off switch:  sudo tailscale down; sudo systemctl disable --now tailscaled
if [ "${X2_TAILSCALE:-1}" != 0 ]; then
    sudo apk add tailscale
    sudo systemctl enable --now tailscaled
    tailscale status >/dev/null 2>&1 || echo "note: Tailscale is not logged in; run: sudo tailscale up --accept-routes"
    # With --accept-routes the tablet takes the home network's subnet route
    # into Tailscale's routing table (52), which Linux asks before its own. At
    # home, on that very network, every answer to a neighbour then went into
    # the tunnel: the tablet could not be reached at its Wi-Fi address (seen
    # 18 Dec; "ip route get <router>" said tailscale0). One rule ahead of
    # Tailscale's (theirs are 5210 to 5270) asks the ordinary table first for
    # that subnet. suppress_prefixlength 0 leaves the default route out of the
    # answer, so away from home the lookup goes on to table 52 and the tunnel.
    # On a foreign network with the same numbers the local one wins.
    # The subnet is named at the call: X2_LAN_NET=10.0.0.0/24 sh setup-hardware.sh
    # Without it no rule is written (one already installed stays).
    # Check:       ip route get <router>     (wlan0 at home)
    # Off switch:  sudo systemctl disable --now x2-lan-rule
    lan="${X2_LAN_NET-}"
    [ -n "$lan" ] || echo "note: X2_LAN_NET not set; no routing rule for the home network written"
    if [ -n "$lan" ]; then
        sudo tee /etc/systemd/system/x2-lan-rule.service >/dev/null <<EOF
[Unit]
Description=x2: the home network's addresses stay on the local network, not in Tailscale's tunnel

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStartPre=-/usr/bin/ip rule del to $lan priority 2500
ExecStart=/usr/bin/ip rule add to $lan priority 2500 lookup main suppress_prefixlength 0
ExecStop=/usr/bin/ip rule del to $lan priority 2500

[Install]
WantedBy=multi-user.target
EOF
        sudo systemctl daemon-reload
        sudo systemctl enable x2-lan-rule
        sudo systemctl restart x2-lan-rule
    fi
fi

echo "== 20. cameras (skip with X2_CAMERA=0)"
# The kernel package has no driver for this chip's camera receiver, none for
# the two sensors, and no camera in the device tree. camera/build-x2-camera.sh
# builds the four modules that add them, for the running kernel, and installs
# them beside the package's own (/lib/modules/<release>/updates/x2-camera);
# x2-camera.service loads them at start. Nothing in the boot image changes.
# After a kernel update: run camera/build-x2-camera.sh again, after the restart
# into the new kernel. Until then there are no cameras, and nothing else is
# affected. State: x2-camera status. Detail: camera/README.md.
# Off switch:  sudo systemctl disable x2-camera   (and a restart)
if [ "${X2_CAMERA:-1}" != 0 ]; then
    here=$(cd "$(dirname "$0")" && pwd)
    if [ -e "$here/camera/build-x2-camera.sh" ]; then
        # A copy on the tablet, for "Rebuild" in Tablet settings after a new kernel.
        sudo rm -rf /usr/local/share/x2-camera
        sudo mkdir -p /usr/local/share/x2-camera
        sudo cp -R "$here/camera/." /usr/local/share/x2-camera/
        sudo chmod -R u=rwX,go=rX /usr/local/share/x2-camera
        if /usr/local/sbin/x2-camera status 2>/dev/null | grep -q 'built for this kernel'; then
            echo "   built for this kernel already"
        else
            sh "$here/camera/build-x2-camera.sh" || echo "   the camera modules were NOT built (see above)" >&2
        fi
    else
        echo "note: the folder camera/ is not beside this script; no cameras"
    fi
    # Colours: ov5675.yaml and ov8856.yaml, made by camera/x2-camera-colours.
    # Not in the repository (Google's and Qualcomm's numbers), so only if they
    # are named: X2_CAMERA_COLOURS=<folder>. Without them: dull, brownish colours.
    # Back: delete the two files.
    if [ -n "${X2_CAMERA_COLOURS:-}" ]; then
        sudo install -o root -g root -m 644 "$X2_CAMERA_COLOURS/ov5675.yaml" \
            "$X2_CAMERA_COLOURS/ov8856.yaml" /usr/share/libcamera/ipa/softisp/
    elif [ ! -e /usr/share/libcamera/ipa/softisp/ov5675.yaml ]; then
        echo "note: no colour files for the cameras (X2_CAMERA_COLOURS, camera/README.md)"
    fi
fi

echo
echo "Done."
