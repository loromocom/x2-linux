# Linux on HP Chromebook x2 11: install plan for Claude Code

Dec 15, 2026

## Where this stands (2 Jan 2027)

Phases 0 to 6 are finished: Nura v26.12 runs from the internal storage, encrypted, with LXQt on labwc; their boxes were ticked together on 16 Dec, and the detail of each step is in `log.md`. Phase 7 and most of the backlog are done too (status table in Phase 7). What is left:

| Open | Waiting for |
| --- | --- |
| Four fingers on the screen (together: window switcher; sideways: other desktop; up: switcher with both desktops, down closes it), and a dimmed screen around the launcher and the switcher that closes them at a tap (28 Dec; `labwc/four-fingers.patch`, `labwc/dim-outside.patch`, `x2-gestures`) | All in use since 28 Dec, up and down too. Left, your tests: the gestures over Remmina; the pen on the dimmed part. Back: `/home/agent/x2-setup/backup/20261228-four-up`, and `20261228-four-fingers` for the time before all of it |
| Long press on the panel (28 Dec; `labwc/touch-focus.patch`, `labwc/long-press.patch`, `x2-gestures`) | Your tests passed 28 Dec: the right menu for a task, also with the panel above the on-screen keyboard (finger and pen), and a menu that stays open for a window in the list over a button (finger only: with the pen, lifting it would press "Close"). Left: daily use. Back: `/home/agent/x2-setup/backup/20261228-panel-press` |
| Swipes from the screen's edges and a way out of a fullscreen window by finger (28 Dec; `labwc/edge-swipe.patch`, `x2-gestures`, a keyboard button on the panel) | Installed 28 Dec; your tests passed the same day. The long swipe is 25 mm since then, on your word (50 before; `LONG_MM` in `x2-gestures`, no new build). Left: that distance in daily use. Back: `/home/agent/x2-setup/backup/20261228-edge-swipe` |
| A tablet hibernated with the lid closed and opened for the start went back to sleep at once (22 Dec) | Seen once in three. logind still took the lid for closed and sent the tablet to sleep 0.1 s before `x2-switchd` told it otherwise. It needs a slow hibernation: Bluetooth held that one up for 44 s, and logind very likely looks away from the lid for 30 s only. Nothing lost, a touch wakes it. If it comes again: let the sleep hook wait after a hibernation until `x2-switchd` has read the lid |
| Cameras (built 25 Dec, `setup-hardware.sh` step 20, folder `camera/`) | Your tests passed 25 Dec: both cameras in the camera app, also after a restart. Sleep with the app closed passed. With the app open the light goes off in the sleep (passed), but the app shows no picture after it until it is closed and opened again: the app's own fault, the cameras deliver. Cameras after a hibernation: fixed the same day, passed. After every kernel update the modules have to be built again (`camera/build-x2-camera.sh`; run on the tablet 25 Dec, under 3 minutes); until then there are no cameras, the rest is not affected. Colours: files made from ChromeOS's calibration, installed 27 Dec, your test passed; a call in Firefox works and was measured (log). Left: the rear lens is not focused (motor very likely a GT9769, as on the Duet 5; needs a driver and an own libcamera build); the system's camera question opens behind Firefox at the first use. The light is on with either camera (your test passed 25 Dec) |
| One command for a fresh install (`install.sh`, 27 Dec; tests in `install/`) | Run from start to end on a fresh Nura on an SD card, not encrypted, 27 Dec: the first run stopped at the hibernation step, the second, without hibernation, went to the end; your tests of the result passed. The faults it showed are mended in the repository. 30 Dec: everything since then is in the two scripts (each file they write compared with the tablet), and a second run builds labwc, the panel, the menu plugin and the quick panel again when their sources have changed; before, it kept the old ones (`install/built.sh`). Left: a run of the present version on a fresh install; the encrypted install to the internal storage; the setup without Tailscale and the `agent` account; the desktop's icon labels take the font only when `setup-lxqt.sh` runs after a first login; why the file system did not grow with its partition at the first start (`install.sh` now recognises it and names `resize2fs`) |
| Updates section in Tablet settings (design 26 Dec, `docs/superpowers/specs/2026-12-26-updates-design.md`) | Built, reviewed and installed 26 Dec; the check, the refusal of an unknown list and the look of the rows are tested. Left, your tests (`docs/superpowers/plans/2026-12-26-updates.md`, task 7): Check from the window, and Software without update prompts but still installing programs, passed 26 Dec. Next: the next ordinary update; one with the lid closed; the first kernel update |
| Access for daily use | You: switch off passwordless sudo, and remote access if it is not needed (W4, part 2, below). Screen sharing only on marked networks (W4, part 1) is done since 23 Dec. The firmware (W0) is back on slot A since 23 Dec; no fingerprint wake with the lid closed (W2) and the brightness in the awake log (W3) since the same day |
| Charge cap (W1, 22 Dec; back on the controller's own limit 23 Dec, W0) | Seen 25 Dec: after a restart of the tablet `State: ec`, no restart of the service, held at 80% on the charger with 0 mA. Daily use shows the rest: charging from below stops at 80% and starts again below 75%, also asleep. Each change is in `journalctl -u x2-charge-cap`. If the firmware ever falls back to slot B, the tablet holds the cap itself while awake (`State: watcher`) |
| The panel loses its connection to the session bus and goes on running (16 Dec; 22 Dec, 12:04Z; 23 Dec, 01:17Z): the tray freezes (battery, Wi-Fi), Ctrl+Esc and the bottom-edge swipe do nothing | Both times it was fetching the battery icon after a change; cause not known. Not the hibernation and not the firmware: the first loss is older than both. No loss in 20,000 changes in a separate test session. Since 23 Dec `x2-panel-check` (`setup-lxqt.sh` step 8m) starts the panel again about 10 s after a loss; tested with a connection cut on purpose. No loss from 23 to 25 Dec. Daily use shows the rest: `journalctl --user -u x2-panel-check` has each restart |
| A second display: works over a USB-C to HDMI adapter on both ports (16 Dec), with desk mode when the cover is closed | Nothing planned. Dock tested 16 Dec: picture, USB hub and wired network work; on one of the two ports the picture depends on which way up the plug is (contact), so the dock goes on the good port and the charger on the other. With two screens the rotation helper may misread the orientation (left until it shows). To test with a second screen attached: a long-press right-click, to see on which screen the menu opens; since 17 Dec the pointer is placed as a fraction of the whole desktop, so it is expected to land wrong |
| Sleep draw with the cover unpowered (built 17 Dec, four handling tests passed) | First figure, 18 Dec: 13.8 mA over 61 min with the cover attached (`cover=off`), against 12.7 mA detached and 16 to 22 mA powered: about 10 days of standby in place of 6.4 to 8.6. One sleep each for the first two; an overnight sleep with the cover attached would firm it up (the long sleeps of 18 Dec were with the cover detached). Answered 22 Dec: five sleeps of 6 to 14.7 h with the cover attached and unpowered, 12.0 to 12.9 mA, about 10.5 days from full. Done |
| One sleep at 21.6 mA and one at 18.4 mA with the cover attached (17 Dec), against the usual 16 | More sleeps; every sleep now has a `sleep-state` line (cover, lid, Bluetooth, time since the last wake) to set beside its drain |
| Wakes with the cover closed that nobody asked for (twice on 16 Dec) | It came back on 19 and 21 Dec: the fingerprint reader (three times) and the keyboard controller (21 Dec, twice, cause not known). The reader stays off with the lid closed since 23 Dec (W2); left: a tablet that fell asleep open and was closed afterwards can be woken by it once. The keyboard controller is open |
| Pen charger: a docked pen costs about 70 mA asleep (85 mA against 13.8), and the charger cannot be switched off by ordinary means | Your decision (parked 18 Dec). The one route left, the chip's update mode, could leave the pen unable to charge until its firmware is rewritten. Findings and options in `pen-charger.md`. Measured 18 Dec: a docked pen that is full costs nothing measurable; each docking costs about 23 mAh (0.7%, some 20 min of charging), so the pen can stay docked. Docking or removing it wakes the tablet unless the lid is closed (tried). On hold by your word (18 Dec): a rule that sends the tablet straight back to sleep after a wake caused only by the pen |
| What Bluetooth off while asleep saves (built 18 Dec, your tests passed) | A clean sleep still owed: an hour or more on battery, pen off the dock throughout. The only two long `bt=off-for-sleep` sleeps so far (18 Dec, cover detached) each held a pen docking; taking the two together gives about 13.0 mA without the pen, against 12.7 mA for the one detached sleep with Bluetooth on: no saving visible, and none above about 1 mA can be hidden in it |
| Switches in Tablet settings (built 18 Dec): remote access (SSH), passwordless sudo for the setup account `agent`, microphone. All three are on now | Your tests: each switch once (SSH off and on; sudo off, then on with the password); the microphone off, a recording tried, a restart, still off, then on. For daily use: SSH and sudo off. The SSH service takes logins by key only since 19 Dec (`/etc/ssh/sshd_config.d/40-x2-keys-only.conf`); before, it took the password of `user` too |
| Screen sharing over VNC (`x2-vnc`, 22 Dec, `setup-lxqt.sh` step 8l), nano, Mousepad for text files, `x2-mdview` for formatted Markdown | Done, your tests passed 22 Dec: TigerVNC over Tailscale and the local network, `x2-vnc small` (1080x720) for a faster picture, the lock screen, a restart, .txt and .md files. Rotating the tablet: the picture turns with it, `small` too, and so does the pointer (our labwc build). `small` (720p) is the default since 23 Dec; the choice is kept over restarts, and desk mode takes the small screen away and brings it back. Your tests of all that passed 23 Dec. Added 22 Dec: sharing, 720p and password in Tablet settings, tab Setup; you: install both programs, then each once. Since 23 Dec only over Tailscale and on networks marked with "Share on this network" there (W4); your tests passed |
| Tailscale (installed 18 Dec from the Alpine repository, `setup-hardware.sh` step 19) | Measured 25 Dec: 77 MB of memory, no cost to be seen in sleep; awake and idle it wakes the processor more than any other program (68 times a second). With `--accept-routes` the tablet could not be reached at its Wi-Fi address at home (answers went into the tunnel); fixed 18 Dec with one routing rule, `x2-lan-rule.service`; your tests passed (after a restart, and from another network the home addresses are still reached through the tunnel). Check: `ip route get <router>` says `wlan0` at home. While the SSH switch is on, the SSH service can be reached from the tailnet too. `tailscale up --ssh` is not to be used: it would answer SSH past the switch |
| The panel dies when the Wi-Fi tray menu is open while the network list changes (18 Dec, at a switch of network; it restarts by itself) | Way round built 19 Dec: "Wi-Fi networks" in Tablet settings, under the Wi-Fi switch. Your tests passed 19 Dec (saved and new networks, Disconnect, Forget, the switch to another network). After a wrong password NetworkManager's own dialog asks for a new one (the tray program's; left so). A first press of Forget and Connect went nowhere once: the rows now stay in place while the list is open (changed the same day; your look). **Cause found and reproduced 23 Dec** (log): a tap on a network while the list is being read again; the side the submenu opens to makes no difference. **Fixed the same day**: our panel has its own copy of the library with upstream's fix (`panel/dbusmenu-submenu-crash.patch`) and one of our own for a second fault it uncovered (`panel/dbusmenu-empty-menu.patch`); the crash test passes. A tap at that very moment can close the menu, then open it again. Your test passed 23 Dec (a new network and a change of network from the tray). Upstream has a proposal for the second fault too (pull request 37, tested 23 Dec); when ours can go: see "Updates and maintenance". Hidden and enterprise networks: `nmtui` |
| The look (18 Dec): one style for Qt, GTK 3, GTK 4, window frames and the launcher, dark or light with "Dark look" in Tablet settings (`x2-appearance`); notifications top right. `setup-lxqt.sh` step 8k, folder `look/`. Second round 23 Dec: LXQt's own parts that were still black and navy (start menu, the panel's and the tray's menus, calendar, volume popup, tooltips, power menu) in the same greys and blue with taller rows; the start menu's rows and icons larger; the desktop's labels in the system font; the tabs of Tablet settings at the size of the rows' text with line pictures; the panel without the lone "1" and the empty quick-launch area (both back the same day, see "Panel as a shelf"); scroll bars in Qt programs as wide as GTK's (a grip of 8 px, a bar of 20 to land on) | **Second round installed 23 Dec, 08:25Z (log). Your look owed:** start menu, a tray menu, the power menu, the tabs of Tablet settings, the desktop's labels, the scroll bar in a terminal and a file manager window opened after the installation, the light look once. Back: the files in `/home/agent/x2-setup/backup/20261223-look2`. Your look after a new login: file manager, terminal, menus, a GTK 4 program, the launcher, a notification; by touch and in tablet mode; the switch to light and back (Qt programs follow at their next start). Since 19 Dec the panel, its menus, the power menu and notifications follow too (LXQt theme `x2-light`; the panel is started again at a switch): seen by you 19 Dec, applies at once. `free -m` on 19 Dec: 577 MB used against 490 before, read an hour into a session with programs open, so not a clean figure; one right after a login is still owed. Back to the old look: `style=Fusion` in `~/.config/lxqt/lxqt.conf` and the `*.x2-before-look` files |
| Microphone switch: off now keeps the sound (fixed 19 Dec; before, the sound went with it at the next start). With it off: sound plays, also after a restart (yours), and a recording is refused | Done: switched on and a recording made, passed 25 Dec (yours) |
| Night light (built 20 Dec): Tablet settings, Screen tab: a switch, Dim (0 to 80%) and Warmth (0 to 100%), both 50 to begin with. It is the display's colour matrix, through labwc's own build, which now carries wlroots 0.20.2 with `labwc/wlroots-ctm.patch`, and the helper `x2-nightlight`. Design: `docs/superpowers/specs/2026-12-19-night-light-design.md` | Your tests all passed 20 Dec: nothing changes at login; on and off and both sliders at once, without a blink; kept through sleep (the lock screen is dimmed too), a logout and login (back on by itself) and a hibernation. Left, long-term: its battery cost. The colour matrix is on all the time since 20 Dec (neutral while the night light is off; the night light only changes its numbers, so on or off should cost the same), so compare the sleep log's `awake` lines (average mA while awake) from before 20 Dec with those after, as they build up. If a difference shows: one direct comparison with `X2_NO_CTM=1` in labwc's environment and a new login. Back: `sudo rm /usr/local/bin/labwc` (packaged labwc, no night light) or the files in `/home/agent/x2-setup/backup/20261220-nightlight` |
| Lock key as Delete (built 19 Dec): the cover's top-right key is Delete, Search+Backspace too; Ctrl+Alt+Delete opens the power menu; Ctrl+Alt+Q locks | All four pass (you, 19 Dec). Left: the same after a restart. Back: the files in `/home/agent/x2-setup/backup/20261219-delete-key` and `~/.config/labwc/rc.xml.x2-before-delete-key` |
| Repository public (asked 19 Dec) | Done 19 Dec: tree checked and cleaned, the history replaced by one commit in a new repository; the old one is kept private (see the log). The tablet's deploy key is on the new repository and `/home/user/x2-linux` follows it (19 Dec). Licence: MIT. From then on nothing private goes in: no names, home paths, hardware addresses, disk IDs, key fingerprints, network addresses (home or tailnet) or network names in `log.md`; check with the search in the log's entry before each push |
| Rescue copy on the SD card: a snapshot unpacked onto it, encrypted, with its own disk IDs and kernel image (18 Dec); every file compared with the tablet. Refreshed from a newer snapshot when wanted (`rescue-card/x2-sd-refresh.sh`), not by itself; hibernation is off on the card | Done, your boot test passed 18 Dec: the firmware boots from the SD slot; desktop, fingerprint, brightness and sleep work, slower on first load. The Wi-Fi icon was missing in the tray there: cause found and fixed 25 Dec (`X-LXQt-Need-Tray`, log), your test passed the same day; the same line is on the internal system since 25 Dec, the icon seen there too |
| Firmware write protection with the tablet closed (tried 20 Dec): the security chip's CCD is open; write protection is still on, the chip refuses to switch it off from Linux | A debug cable (SuzyQ type), if you want to go on: not researched for this model. Until then CCD stays open, which lets such a cable reach the chip's console and the firmware flash without button presses; `sudo gsctool -a -k` locks it. The firmware cleared `dev_boot_usb` at the open; `firmware/x2-vbnv-write.py set-usb` set it back, and a start from the SD card passed (yours, 20 Dec). After any switch of developer mode off and on, that flag has to be set again this way before the card boots |

**Decided against** (yours, with the reason):

- Shorter developer screen: the tablet would have to be pried open, or a debug cable used (parked 20 Dec, see the table above and the backlog entry). Nothing in Linux can shorten that screen, or dim it (the passphrase prompt after it is dimmed since 17 Dec).
- Fingerprint to unlock the disk at boot: a fingerprint gives no key; the passphrase stays.
- Work on the kernel: nothing asks for it now. The cameras needed modules only (25 Dec). What it could touch: lid events, a charge-limit driver, sleep draw. Switching cores on and off by load (asked 17 Dec) is not among them: the kernel already powers idle cores down and packs light work onto the six small ones (measured: cores powered down about 91% of the time).
- A refreshed rescue stick: the SD card in the tablet is the rescue system now (see the table above).
- Pen: no refinements needed; no control over its charging exists. It can stay docked (see the pen charger row above).
- Not possible on this hardware: telling the folded-back cover apart. (Night light was here until 20 Dec: there is no gamma table, but the display has a colour matrix, and a hardware test of it passed; being designed, see `docs/superpowers/specs/2026-12-19-night-light-design.md`.)

## Next work: brief for the agent (22 Dec 2026)

Findings and figures behind this are in `log.md`, 22 Dec, "Battery figures, the charge cap and the firmware slot". W1 to W4 are approved by the owner (22 Dec). W0 got its own yes on 23 Dec. W0 to W3 and part 1 of W4 are done; part 2 of W4 is the owner's.

For all of them: the rules in `AGENTS.md` hold (say what and why first, back up each file to `/home/agent/x2-setup/backup/<date>-<name>` before editing it, stop after a step has failed twice). Change the setup scripts in the repository and the tablet together, so a replay gives the same result. One item at a time, each with its log entry. Start with `sudo -n true`; if it fails, ask the owner to switch passwordless sudo on.

### W0. Firmware: back from slot B to slot A (done 23 Dec)

Known:

| | Slot A | Slot B |
| --- | --- | --- |
| Firmware | `Google_Coachz.13577.1184.0` | `Google_Coachz.13577.702.0` |
| State | the boot before record 226 was in A and is marked failed | in use (`firmware_index` 1 in `vboot-shared-data`) |

The embedded controller (EC) runs `coachz_v2.0.6581` (2022) now; on 15 Dec it was `6642` (2024). The firmware writes the EC image that belongs to the slot it starts, so 6642 is expected to come with A (inferred, not checked). Nothing has to be flashed by us. Why A failed (23 Dec): the CCD open of 20 Dec had switched developer mode off, and without it the firmware refused this system from both slots in turn, A 15 times and B 14 times, until developer mode was on again. The loop ended on B. Slot A itself is unchanged.

Done 23 Dec (see the log): `try-a`, a restart into A, the checks of step 7, `stay-a`, and a restart that stayed in A. What follows is the plan as it was, for another time; the table shows the state before.

1. Read only. Print all records of `RW_NVRAM` from slot 153 on with byte 7 decoded (bits 0-1 result: 0 unknown, 1 trying, 2 success, 3 failure; bit 2 slot tried; bit 3 slot to try next; bits 4-5 and 6 the same two for the boot before; slot 0 = A, 1 = B). Field names: vboot `firmware/2lib/include/2nvstorage_fields.h`. Find the record where A failed and what came just before it.
2. Read only. Compare `RW_SECTION_A` (offset `0x412000`, size `0x140000`) in the flash with the same range in the backup of 20 Dec, which was taken before the CCD open (`/home/agent/x2-setup/backup/20261220-firmware`). Read in 4 KB pieces. If they differ, slot A is damaged: stop and report.
3. Take a new backup with `x2-vbnv-write.py backup`.
4. Add two modes to `firmware/x2-vbnv-write.py` (tests: `firmware/test_x2_vbnv_write.py`), with the same checks and read-back as `set-usb`, tested first against a copy of the area in a file:
   - `try-a`: a trial. Byte 1: low four bits = 5 (try count), high bits kept. Byte 7: bit 3 cleared (next = A).
   - `stay-a`: byte 1 low four bits = 0; byte 7 bit 3 cleared and bits 0-1 set to 0. The result must not stay at "trying": with no tries left the firmware would then go back to B. Do not write "success": that could let the firmware raise the version stored in the security chip and shut slot B out.
5. **Stop. Show the owner steps 1 to 4 and the exact 16 bytes, and ask for a yes.** It is a firmware setting, so the rule in `AGENTS.md` applies. The bytes (dry run, 23 Dec), slot 229 at `0x408e50`: `60 15 00 00 01 02 00 44 00 fe ff 00 00 ff ff 87`. Run `try-a --dry-run` again just before: they change if the firmware has written a record since.
6. Battery above 50% and charger in, SD card in the slot, no hibernated session. `try-a`, then the owner restarts. The EC update may add a restart of its own; let it finish.
7. Check: `/sys/firmware/devicetree/base/firmware/chromeos/firmware-version` says 1184, `/sys/class/chromeos/cros_ec/version` says 6642 and `Firmware copy: RW`, `ectool cmdversions 0x96` gives `0x6`, `x2-charge-cap status` shows the sustainer on. Then sleep, lid, touch, sound, Wi-Fi (owner).
8. All good: `stay-a` before the five tries are used up, two restarts, step 7 again. Every start counts, also the one after a hibernation; the EC update probably takes one of its own, so plan for three restarts.

If A fails its check, the firmware goes to B by itself. If it hangs, forced power-offs use up the tries and it goes back to B. Failure of both slots ends at the recovery screen; that is why the backup and the card come first. If A fails twice, stay on B: W1 covers the cap.

### W1. Charge cap that fails safely (built 22 Dec; checks in daily use left)

Fault: from 20 Dec, 18:25Z, `x2-charge-cap` failed at every start and systemd started it again, over and over, so there was no cap at all, while Tablet settings showed the limit as on. Cause: the EC firmware of slot B (6581) has version 1 of the charge command only (`ectool cmdversions 0x96` gives `0x2`; `0x6` on 15 Dec), without the sustainer.

Built (`setup-hardware.sh` steps 3 and 5, `settings/x2-settings`; tests in `charge-cap/`):

1. The watcher tries the EC's own limit once at each start of the service. If there is none, it holds the cap itself: on the charger `idle` at `UPPER` or above, `normal` below `LOWER`, in between as it was; off the charger `normal`. A refused command is reported as `failed` and tried again at every poll; the service goes on.
2. Asleep the watcher does not run. Before a sleep or a hibernation on the charger the sleep hook sends `idle` if the battery is at `LOWER` or above, and so does the service when it stops. Below that the battery charges on, past 80%, until the next wake; the settings window says so.
3. `/run/x2-charge-cap.state` says who holds the cap: `ec`, `watcher` or `failed`; no file, nobody. `x2-charge-cap status` prints it, and the note of the "Charge limit" row follows it.

Checked 23 Dec on the tablet: at 94%, with the battery asking for 2.09 A, a hold gives `Not charging` and 0 mA, the limit lifted about 1 A; the switch; `failed` with a stand-in for `ectool`; the sleep hook in two sleeps.

Seen 25 Dec: `NRestarts` is 0 after a restart of the tablet; held at 80% with 0 mA. Left, in daily use: on the charger the battery stops at 80% (`Not charging`, 0 mA) and starts again below 75%.

### W2. No fingerprint wake with the lid closed (done 23 Dec)

Fault: on 21 Dec at 08:33Z and 08:42Z the reader woke the tablet with the lid closed (`spi10.0`, `fp_wake=nomatch`), as on 19 Dec.

In the sleep hook (`setup-hardware.sh` step 3, the `fpmode match` line): if `/run/x2-switchd/state` has `lid=closed`, do not arm; send `fpmode reset` instead, because the lock screen's own wait can leave the reader in match mode (0x40). Log `fp_wake=lid`. The wait after the resume stays as it is, so opening the lid and touching still unlocks. Two things to know: a touch no longer wakes a closed tablet (the lid does), and a tablet that goes to sleep open and is closed afterwards stays armed. To watch: one wake with the lid closed and the reader not armed still named only the reader (23 Dec, 20:19:56Z; log of 25 Dec).

Done when (owner's hands, SSH closed): asleep with the lid closed, touching the reader does nothing, and opening the lid then one touch unlocks; asleep with the lid open, one touch wakes and unlocks as before.

### W3. Brightness in the awake log (done 23 Dec)

Built with one difference from the text below: the first value is read 8 s after the wake, by the check that runs then anyway, because LXQt's idle dimming (to 16) is often still on at the wake itself. A sleep that LXQt's idle timer began ends in 16 for the same reason; the power button lights a dimmed screen again before the sleep, so there the value is the one in use.

In `x2-awake-log` (`setup-hardware.sh` step 3): the `awake` line gets `backlight=<at the wake>><at the sleep>` (raw, out of 1600), from `/sys/class/backlight/*/brightness`, plus `vnc=on|off` (is `wayvnc` running) and `nightlight=on|off` if it can be read without starting anything. Two readings only, no polling: a change in between is not seen. Add the fields at the end of the line and check that the list of sleeps in `settings/x2-settings` still reads it. The snapshot in `/run` from before the change has no such value: leave the field out then.

Done when: two awake periods at different brightness show the right values. It also serves the open question of the night light's battery cost.

### W4. Access for daily use

1. **Done 23 Dec** (log). Screen sharing only over Tailscale and on networks the owner has marked. Before, `vnc/60_x2_vnc.nft` accepted port 5900 from every `wlan*` and `eth*`.
   - Replace those two rules by one that accepts from an nftables set of interface names, empty at the start; the `tailscale0` rule stays.
   - A NetworkManager dispatcher script adds the interface to the set when a marked connection comes up and takes it out when it goes down or changes. Marked connections are listed by UUID in `/etc/x2-vnc-networks`, on the tablet only: never in the repository or the log.
   - "Share on this network" in Tablet settings, tab Setup, marks or unmarks the current one (through `x2-setting`). The notes in `x2-vnc` and its address list are brought in line.
   - Do not reload the nftables service (it flushes Tailscale's rules). The old rules stay loaded after the new file is loaded: delete them by handle, or restart. If that service is ever reloaded or restarted by hand, the set is empty until the next change of network: `sudo x2-vnc-networks sync` fills it.
   - Done when: port 5900 answers on a marked network and over Tailscale, not on an unmarked one, and all three hold after a restart and after a sleep with a change of network.
2. Last of all, when the work above is finished: **the owner** switches off "Passwordless sudo for the setup account", and "Remote access" if it is not needed. The agent never touches these switches.

## Goal and assumptions

Install Nura (the project formerly named postmarketOS) with the LXQt desktop on the labwc Wayland compositor on the HP Chromebook x2 11, booting from microSD first, and confirm Wi-Fi, keyboard, trackpad and pen before anything touches internal storage.

- **Device:** HP Chromebook x2 11, Snapdragon 7c (SC7180). Codename `google-coachz`, installed through the generic `google-trogdor` port.
- **Host:** a Mac running Claude Code in the terminal, on the same Wi-Fi network as the tablet.
- **Media:** a microSD card of 16 GB or more with a reader (a USB-C stick also works). It will be erased.
- **Interface:** LXQt on the labwc Wayland compositor, a light desktop suited to docked use with the keyboard cover. On-screen keyboard, rotation and other tablet behavior are added later, in Phase 7.
- **Release:** the newest stable release offered for `google-trogdor`; use `edge` only if stable has a blocking bug.
- **Keyboard cover attached** throughout, so the firmware keyboard shortcuts work.

Expected hardware status, from the [device wiki page](<https://wiki.postmarketos.org/wiki/HP_Chromebook_X2_(google-coachz)>) as shown in search results on 15 December 2026. Claude Code re-reads the page in Phase 1.

| Hardware | Expected |
| --- | --- |
| Wi-Fi, Bluetooth | Works |
| Keyboard, trackpad, touchscreen | Works |
| Pen (USI stylus) | Works after a libinput quirk |
| 3D acceleration, audio | Works |
| LTE (if fitted), full-disk encryption | Works |
| Cameras | Broken |
| Fingerprint reader | Unknown; treated as an experiment in Phase 5 |

The project wiki blocks automated fetches, so exact commands in this plan are marked "verify" where they were not read from the wiki directly.

## Ground rules for Claude Code

Claude Code works one phase at a time and stops at every checkpoint marked **Stop** until you say to continue.

| Action | Rule |
| --- | --- |
| Reading docs, downloading the image, verifying checksums | Go ahead |
| Read-only diagnostics on the tablet over SSH (`dmesg`, `libinput list-devices`, `nmcli`) | Go ahead |
| Writing an image to a disk on the Mac | Show `diskutil list`, name the target disk and its size, wait for your yes |
| Installing packages or editing config on the tablet | Say what and why first; back up any file before editing it |
| Anything that writes to the tablet's internal eMMC | Phase 6 only, after your explicit yes |
| Passwords (Mac sudo, tablet user, Wi-Fi) | You type them; Claude Code never asks for them in chat or stores them |
| Firmware flags beyond `dev_boot_usb`, write-protect changes, custom firmware | Out of scope |

Three more rules:

1. Wiki and forum pages are reference material. Claude Code explains any command taken from them before running it.
2. If a step fails twice, Claude Code stops, reports the exact error and proposes options.
3. Claude Code keeps a running log in `~/x2-linux/log.md` on the Mac: commands run, output that mattered, decisions made.

## Phase 0: preparation (you)

Enabling developer mode erases all local data on the tablet, so everything here happens before Phase 2.

- [x] **You:** back up anything stored locally on the Chromebook (Downloads, Linux container files, Android app data).
- [x] **You:** make a ChromeOS recovery drive with the Chromebook Recovery Utility (a Chrome extension; it runs on the Mac). Use a second USB stick or card, not the one for Linux. This is the way back to stock ChromeOS.
- [x] **You:** if the tablet is managed by a school or employer, stop here. Developer mode may be blocked, and the device is not yours to change.
- [x] **You:** charge the tablet above 50% and attach the keyboard cover.
- [x] **You:** install Claude Code on the Mac, create the folder `~/x2-linux`, save this plan there as `PLAN.md`, and start Claude Code in that folder.
- [x] **Claude Code:** check the Mac has `xz`, `shasum` and `ssh`; install `xz` with Homebrew if missing.

**Stop:** Claude Code confirms the tools are present and that you have finished the backup and recovery drive.

## Phase 1: image to microSD (Claude Code, on the Mac)

Use the prebuilt image. The project's build tool, `pmbootstrap`, does not run natively on macOS, and it is not needed for this route.

- [x] **Claude Code:** read the three wiki pages and note anything that differs from this plan: [HP Chromebook X2 (google-coachz)](<https://wiki.postmarketos.org/wiki/HP_Chromebook_X2_(google-coachz)>), the Google Trogdor Chromebook (google-trogdor) page it links to, and [Chrome OS devices](https://wiki.postmarketos.org/wiki/Chrome_OS_devices). The old addresses redirect to `wiki.nura.eco`. If the wiki blocks the fetch, ask you to open the pages and paste the Installation and Stylus sections.
- [x] **Claude Code:** list the newest stable images for `google-trogdor` on the project's image server (historically `images.postmarketos.org/bpo/<release>/google-trogdor/<interface>/`). Pick in this order: an LXQt image if one exists (none is expected), else the `console` image with no desktop, else the smallest desktop image offered. LXQt is installed on top in Phase 3. Download the `.img.xz` and its `.sha256` file into `~/x2-linux`.
- [x] **Claude Code:** verify the checksum with `shasum -a 256`. A mismatch means delete and download again.
- [x] **You:** insert the microSD card into the Mac.
- [x] **Claude Code:** run `diskutil list`, identify the card by size and name, and show you the line.

**Stop:** you confirm the disk identifier (for example `/dev/disk4`). Writing to the wrong disk destroys its contents.

- [x] **Claude Code:** unmount and write. You type the Mac password when `sudo` asks.

```
diskutil unmountDisk /dev/diskN
xz -dc <image>.img.xz | sudo dd of=/dev/rdiskN bs=4m
sync
diskutil eject /dev/diskN
```

- [x] **Claude Code:** record the image name, release and checksum in the log.

## Phase 2: developer mode and first boot (you, on the tablet)

These steps are physical key presses, so they are yours; Claude Code stays on call for anything unexpected on screen. Key combinations are from the [ChromeOS debug button reference](https://chromium.googlesource.com/chromiumos/docs/+/master/debug_buttons.md); menu wording varies by firmware version.

1. **Enter recovery mode.** With the keyboard attached, hold Esc + Refresh and press Power. Without it, hold Power + Volume Up + Volume Down for about 10 seconds, then release.
2. **Enable developer mode.** Press Ctrl + D and confirm, or choose Advanced options, then Enable developer mode. The tablet reboots and wipes itself, which takes several minutes.
3. **Boot ChromeOS once.** At the developer warning screen press Ctrl + D. Do not choose "Return to secure mode" on that screen, now or later.
4. **Open a root shell.** At the welcome screen, without signing in, press Ctrl + Alt + Forward (the F2 position). Log in as `root`.
5. **Allow booting from external media.** Run `crossystem dev_boot_usb=1`, then `poweroff`.
6. **Boot Linux.** Insert the microSD card, power on, and at the developer warning screen press Ctrl + U. On the bare tablet, hold Volume Up for three seconds and release.

**Stop:** tell Claude Code what you see. A console login prompt means success (a graphical login screen, if a desktop image was used). If the screen stays black or returns to the warning screen, Claude Code troubleshoots in this order: card re-seated, image re-written, a USB-C stick instead of microSD, then the `edge` image.

## Phase 3: first-boot setup, SSH and LXQt

The aim is a working SSH session from the Mac, then LXQt running on labwc, installed by Claude Code over that session.

- [x] **You:** log in. Prebuilt images have historically used the user `user` with password `147147`; verify on the wiki if that fails.
- [x] **You:** connect to Wi-Fi. On the console image, run nmtui and pick your network; on a desktop image, use its network settings. If no networks appear, skip to the Wi-Fi row in Phase 4 and relay output by hand.
- [x] **You:** open a terminal and set a new password with `passwd`.
- [x] **You:** enable SSH and read out the address. Claude Code gives you the exact commands for the image's init system; on a systemd image they are:

```
sudo apk add openssh
sudo systemctl enable --now sshd
ip -4 addr show wlan0
```

- [x] **Claude Code:** create a dedicated key on the Mac (`ssh-keygen -t ed25519 -f ~/.ssh/x2`) and copy it with `ssh-copy-id`. You type the tablet password once.
- [x] **Claude Code:** confirm `ssh -i ~/.ssh/x2 user@<address>` works, then record `uname -a`, the release in `/etc/os-release`, and `df -h` in the log. The root filesystem should fill the card.
- [x] **You:** decide how root commands run. Either Claude Code hands you each `sudo` command to run in the tablet's terminal, or you add a temporary passwordless-sudo rule for this session and Claude Code removes it at the end of Phase 4.

Then the desktop, over SSH with the agreed root-command method:

- [x] **Claude Code:** confirm package names with `apk search`, then install the LXQt interface package (expected `postmarketos-ui-lxqt`), `lxqt-wayland-session`, `labwc` and `swaylock`.
- [x] **Claude Code:** check which display manager the interface package installed and that it offers the "LXQt (Wayland)" session. With no display manager, the session starts from the console with `startlxqtwayland`.
- [x] **You:** log in to LXQt (Wayland). In Session Settings, under Wayland Settings, choose labwc as the compositor and swaylock as the lock command.
- [x] **Claude Code:** set the display scale for the 2160x1440 panel in the compositor (`wlr-randr --scale`, starting at 1.5, made persistent in labwc's autostart). LXQt's own global scaling setting applies to X11 only.
- [x] **Claude Code:** save every command from this block to `~/x2-linux/setup-lxqt.sh` so the setup can be replayed in Phase 6.

**Stop:** SSH works, the root-command method is agreed, and LXQt starts on labwc with a readable scale.

## Phase 4: hardware checklist and fixes

Claude Code runs each check over SSH while you do the physical part, and records pass or fail in the log. Wi-Fi, keyboard, trackpad and pen must pass before Phase 6.

| Hardware | Claude Code checks | You do | First fix if it fails |
| --- | --- | --- | --- |
| Wi-Fi | `nmcli device status`, `dmesg` for `ath10k` | Load a web page | Confirm `device-google-trogdor-nonfree-firmware` is installed |
| Bluetooth | `bluetoothctl show` | Pair one device | Same firmware package |
| Keyboard | `libinput list-devices` | Type; detach and reattach the cover | Check `dmesg` for the cover's USB/HID device |
| Trackpad | `libinput list-devices` | Tap, two-finger scroll, click | Compare quirks with the wiki |
| Touchscreen | `libinput debug-events` | Touch all four corners | Compare quirks with the wiki |
| Pen | `libinput debug-events` shows tablet-tool events | Hover, press, draw in Xournal++ with your palm resting | Apply the stylus quirk below |
| 3D acceleration | `eglinfo -B` or `glxinfo -B` reports Adreno/freedreno, not llvmpipe | Check animations are smooth | Same firmware package |
| Audio | `wpctl status` | Play sound, record the mic | Check ALSA UCM profile packages |
| Rotation | `monitor-sensor` | Rotate the tablet; only the sensor reading is checked here, auto-rotation is Phase 7 | Check `iio-sensor-proxy` is running |
| Battery and suspend | `upower -d` before and after | Close the cover for 30 minutes | Note the drain; status is unknown |
| Cameras | None | None | Expected broken; skip |

Pen quirk. The wiki's stylus section adds this block to `/etc/libinput/local-overrides.quirks`; it also lists a second setting (shown as `Stylus=true`, `Touch=false`) whose file Claude Code must read from the wiki, not guess.

```
[Google Chromebook Coachz Stylus Digitizer]
MatchUdevType=tablet
MatchDeviceTree=*coachz*
MatchBus=i2c
ModelChromebook=1
```

- [x] **Claude Code:** apply the pen configuration, restart the session, and re-test with you.
- [x] **Claude Code:** write a pass/fail summary table to the log and show it to you.

**Stop:** you decide whether to continue to Phase 5, Phase 6, or stay on the microSD card.

## Phase 5: fingerprint experiment (optional, two hours at most)

Fingerprint login is not expected to work out of the box, and no report of it working on this model was found. The sensor sits behind Google's fingerprint microcontroller (FPMCU), which the kernel can talk to, but the standard Linux fingerprint stack may have no driver for it.

- [x] **Claude Code (16 Dec):** check the kernel side: `dmesg` for `cros-ec` and `cros_fp`, and whether a `cros_fp` device exists under `/dev` or `/sys/class/chromeos`.
- [x] **Claude Code (16 Dec):** check the userspace side: whether `fprintd` and `libfprint` are packaged, and whether any libfprint driver, upstream or as an open merge request, supports the ChromeOS FPMCU.
- [x] **Claude Code (16 Dec):** report one of three outcomes before changing anything. Result: kernel device present and the controller answers; the driver exists only as unmerged source (libfprint `crfpmoc`). Your decision is pending.
- [x] **Fingerprint works (16 Dec):** libfprint built from merge request 512 with four local fixes (`fingerprint/crfpmoc-x2.patch`), installed beside the packages; enrol, match and wrong-finger rejection confirmed by you, also after a reboot. `setup-hardware.sh` step 11.
- [x] **Lock screen (16 Dec):** `x2-lock` listens for the finger while locked. You confirmed unlock in laptop mode, in tablet mode, and after a suspend with the cover closed. Password and passcode still work. Build tools removed.
- [x] **Upstream (16 Dec):** a hardware test report was posted on libfprint merge request 512. All our fixes were already reported there by others. Watch that merge request: when it is merged or a combined branch appears, rebuild from it and enrol again.
- [x] **One touch wakes and unlocks (17 Dec):** the reader's controller matches a finger while the tablet sleeps, and a read wakes it. The sleep hook arms the reader before every locked sleep and hands `x2-lock` the result after the resume, so the touch (or the power button pressed with the enrolled finger) unlocks without a second one: about 3 s in tablet mode, 1 s with the cover; before, 6 to 14 s and a lift. A wrong finger also wakes the tablet; it stays locked and the next touch is read as before. Tested by you in both modes. Off and on: `x2-lock fingerprint wake-off`, `wake-on`. After a resume the reader also listens again after about 1 s instead of 3.
- [x] **Battery draw while locked with the sensor listening (measured 16 Dec):** no cost the battery gauge can show. Two sleeps of 1 h 26 min, one with the sensor armed and one idle, used 24 mAh each (table in `log.md`). Still applies: after a package upgrade of `libfprint` or `fprintd`, check that the fingerprint still works; if the driver is merged upstream, drop the local build.

| Finding | Next step |
| --- | --- |
| Kernel device present and a packaged driver exists | Install `fprintd`, and you enroll a finger with `fprintd-enroll` |
| Kernel device present, driver exists only as unmerged source | Claude Code describes the build and its risks; you decide |
| No kernel device, or no driver anywhere | Stop; record the finding in the log |

Limits: no flashing of FPMCU firmware, no changes to PAM login configuration without a second terminal already logged in as root, and stop at the two-hour mark whatever the state.

## Phase 6: install to internal storage (optional)

This phase erases ChromeOS from the tablet's internal eMMC and is the only step that is hard to undo. Skip it to keep running from the microSD card with ChromeOS intact.

Before starting, all of these are true:

- Wi-Fi, keyboard, trackpad and pen passed in Phase 4.
- The ChromeOS recovery drive from Phase 0 exists and is labelled.
- The tablet is on its charger.

The wiki's method is to boot from the microSD card, install `pmbootstrap` on the tablet itself (`sudo apk add pmbootstrap`), and use it to install onto the internal disk. The remaining commands are on the [Chrome OS devices](https://wiki.postmarketos.org/wiki/Chrome_OS_devices) page under "Installation to eMMC".

- [x] **Claude Code:** read that section and write out the exact command sequence for this device, including the choices for interface (the same base as the Phase 1 image), release, and full-disk encryption.
- [x] **You:** decide on full-disk encryption. It is reported working; the passphrase is typed at every boot.
- [x] **Claude Code:** run `lsblk` and identify the internal eMMC and the microSD card by size. Show you both lines.

**Stop:** you confirm the target device name and say yes to erasing ChromeOS.

- [x] **Claude Code:** run the install, with you typing any passwords and passphrases on the tablet.
- [x] **You:** power off, remove the microSD card, power on, and press Ctrl + D at the developer warning screen.
- [x] **Claude Code:** repeat the Phase 3 SSH setup, replay the saved LXQt setup script, and re-run the Phase 4 checklist on the internal install.

Afterwards the developer warning screen appears at every boot; press Ctrl + D or wait about 30 seconds. Choosing "Return to secure mode" on that screen makes the Linux install unbootable, so tell anyone else who uses the tablet.

## Phase 7: tablet features (later)

LXQt on labwc is a docked desktop out of the box; the tablet behavior below is added one item at a time, after the base system is stable. The approaches are starting points, and Claude Code confirms current package names and tools before each one.

| Feature | Starting approach | Done when |
| --- | --- | --- |
| Pen refinements | Pressure and side-button mapping in the drawing app; palm rejection through libinput | Xournal++ shows pressure-sensitive strokes with your palm resting on the screen |
| On-screen keyboard | Squeekboard or wvkbd started from labwc's autostart, plus a panel button to toggle it | Text can be entered with the cover detached |
| Lock screen by touch | A locker that works with the on-screen keyboard, since swaylock expects a physical one | The tablet can be unlocked with the cover detached |
| Auto-rotation | `iio-sensor-proxy` plus a small script that calls `wlr-randr --transform`; touch and pen mapped to the panel output in labwc's `rc.xml` so they rotate with it | All four orientations work and the pen stays aligned in each |
| Tablet-mode switching | Detect the cover detaching, then turn the on-screen keyboard and rotation on or off | Detaching and reattaching the cover needs no manual step |
| Touch gestures | Long-press right-click: done 16 Dec, tested with finger and pen, enabled at boot; since the memory trim it is part of `x2-gestures` (tested again 17 Dec on the tablet's own screen; open: with a second screen attached, on which screen the menu opens, see "Where this stands"). Trackpad and touchscreen gestures (`x2-gestures`): done, see "Desktop look and extras". Title bar buttons and window dragging by touch going deaf: cause found 17 Dec (libinput cancels finger touches when the pen comes into range or the screen reports a palm; labwc 0.20.3 does not handle a cancelled touch). Fixed 17 Dec: own build of labwc with a cancel handler as `/usr/local/bin/labwc` (`labwc/build-x2-labwc.sh`, `setup-lxqt.sh` step 8i); owner's test with pen and finger passed. Pinned to 0.20.3: after a labwc upgrade the launcher starts the packaged one again and the fault can return. Palm rejection is on again (the quirks file that ignored the palm signal is removed); owner's test 17 Dec: works as it should, title bars still good. Closed. |

For each item: Claude Code proposes the change, backs up any config it edits, appends the commands to `~/x2-linux/setup-tablet.sh`, and you test on the tablet before the next item starts.

**Status, 16 Dec** (started at your request, with lid close added):

| Feature | Status |
| --- | --- |
| Lid close | Done. `x2-switchd` republishes the controller's lid switch; closing the cover suspends, opening it wakes. |
| Tablet-mode switching | Done. `x2-switchd` writes `/run/x2-switchd/state`; the session helper `x2-tabletmode` reacts to it. |
| On-screen keyboard | Done. Squeekboard runs only while the cover is detached or folded back, and appears on text fields. Tested in Firefox and the file manager. No panel toggle button was needed. |
| Auto-rotation | Done. Since 25 Dec with the keyboard cover on as well (your test passed); `x2-rotate` stops while the cover is closed or the rotation lock is on. All four orientations tested; touch and pen stay aligned; maximised windows re-fit. With "Share at 720p" on, its virtual screen now turns too (23 Dec, your test passed): before, a window opened in portrait could stay in landscape shape. Mapping touch to the output in `rc.xml` did not work on labwc 0.20.3, so the helper sets the touchscreen's calibration matrix and the pen angle per orientation. |
| Lock screen by touch | Done, tested 16 Dec (menu lock and power-button sleep, portrait and landscape). Peanutbutter crashes on every wake from sleep; `x2-lock` restarts it, so the screen stays locked and unlock by taps works. `x2-lock` uses swaylock when the keyboard is attached and Peanutbutter (a tap sequence on an unmarked 3x3 grid) when detached. You set the tap passcode with `x2-lock set`; until then swaylock is used always. |
| Cover folded back | Not fixable reliably. A hall sensor changes on folding but does not change back on unfolding, so using it could kill the keys in normal use. Left unhandled; detaching removes the keyboard. |
| Pen refinements | Not needed (your check, 16 Dec). Xournal++ already shows pressure levels and rejects the palm; the pen has no buttons or eraser. The wiki's libwacom and libinput fix stays unapplied unless a problem shows up. |
| Touch gestures | **28 Dec: swipes from the edges by our own labwc (short up: panel; long up: switcher; in from a side without the cover: Back), your tests passed. The same day four fingers on the screen (together: switcher; up: both desktops; sideways: the other desktop) and long presses that reach the right thing on the panel.** Before that: done, tested 16 Dec: long-press right-click by finger and pen (also on the panel), trackpad gestures, bottom-edge swipe (shows a hidden panel first, then the window switcher). All in `x2-gestures`. Since 23 Dec four fingers sideways on the trackpad go to the other desktop, once per swipe (fingers to the left: the desktop on the right); the three-finger gestures and the four-finger pinch are as they were. Confirmed by you 23 Dec: it worked on every attempt, with its own distance (120 units instead of the three-finger 300). By the service's record the three-finger gestures and the pinch keep apart from it. Since 09:44Z four fingers down close the window switcher as three do, and with the launcher open a small four-finger pinch or spread closes it (to open it the pinch is as before). Since 09:52Z four fingers up open the switcher with the windows of both desktops; three fingers up and Alt+Tab keep to the desktop in view. Since 10:08Z, with the switcher open, four fingers sideways step through its windows as three do (lifting picks); with it closed they change desktop. Since 10:22Z a switcher opened to stay open (three or four fingers up, the bottom-edge swipe, the tasks key) starts with the window in front highlighted, not the next one, so a sideways swipe after it goes to the next window; Alt+Tab and three fingers sideways alone go to the next window at once, as before. labwc 0.20.3 has no overview of the desktops: this is its switcher with `NextWindow workspace="all"`, bound to Ctrl+Alt+Tab, which works from the keyboard too. Your test passed 25 Dec: three or four fingers up, the window in front highlighted, then sideways and lift. Not reported one by one: four fingers down; pinch, lift the hand away, lay it down again and spread. Back: `/home/agent/x2-setup/backup/20261223-gesture-desktops/x2-gestures`. |
| Program menus in the title bar | Done, tested 16 Dec. Qt programs (terminal, file manager) have no menu row; a three-line button in the title bar opens their menus; the application icon beside it keeps the window menu. Own Qt theme plugin `x2lxqt`, helper `x2-appmenu`, unit `x2-appmenu-name` (`setup-lxqt.sh` step 8e, folder `appmenu/`). Firefox and GTK programs are unchanged. After a Qt or LXQt upgrade, re-run `appmenu/build-x2lxqt.sh`. |
| Sign that a program is starting | Done, tested 16 Dec. A notification "Opening <program>…" appears when a program with a menu entry starts and goes when its window shows (or after 10 s). Watcher `x2-launch-notify` (user unit, 1.5 MB; `setup-lxqt.sh` step 8f, folder `launch-notify/`). A busy pointer is not possible: on Wayland each program sets its own pointer, and labwc has no launch feedback. |
| Panel as a shelf | Done, tested 16 Dec. lxqt-panel kept and restyled: task buttons are icons only, grouped by program, with a line under running programs; own LXQt theme `x2-dark` (`panel/x2-shelf.py`, `setup-lxqt.sh` step 8g). Own build of the panel with one fix, the menu of a window in a group's list (`panel/build-x2-panel.sh`, step 8h; installed as `/usr/local/bin/lxqt-panel`, for 2.4.0 only: delete it after a panel upgrade). A long press on the panel right-clicks (`x2-gestures`). The desktop switcher and the quick-launch area are in the panel (taken out on 23 Dec, 08:25Z, and put back the same day, 08:55Z, on your word). Two desktops since then (`<desktops number="2" />` in labwc's `rc.xml`): the switcher marks the one in view; Ctrl+Alt+Left or Right goes to the other, and so do four fingers sideways on the trackpad (`x2-gestures`); with Shift the window in front goes along; Ctrl+Alt+Tab is the window switcher over both desktops (Alt+Tab: the desktop in view); a window's menu (the icon in its title bar) has "Workspace". A program gets onto quick launch by a drag with the pointer from the start menu; its icon's menu takes it off. Your tests passed 25 Dec: a window sent over, a program dragged onto quick launch. By finger there is no way: labwc does not take a drag by finger. An entry "Add to quick launch" in the start menu's long-press menu would need a new build of the panel (`panel/edit.sh`; last time a build folder of 4.2 GB for the time of the build): left out for now, your word of 23 Dec. Auto-hide is off in `panel/x2-shelf.py` (your decision, 25 Dec; it was in trial from 16 Dec). It can be switched on in "Configure Panel"; since 28 Dec a run of `setup-lxqt.sh` leaves it as chosen there. On the tablet it is on (28 Dec). Since 28 Dec also a button for the on-screen keyboard, seen without the cover only (`x2-osk`). With it on, the pointer at the bottom edge shows the panel; by finger the first swipe up from the bottom edge shows it for 10 s, a swipe while it shows opens the window switcher (the panel build answers on the session bus as `eco.x2.Panel`). |
| Unlock by one touch | Done, tested 17 Dec. A touch on the fingerprint reader wakes the tablet and unlocks it (Phase 5). In tablet mode the lock still passes from Peanutbutter to swaylock to unlock, which takes about 3 s. |
| Dimmer passphrase prompt | Done, seen 17 Dec. A hook in the initramfs sets the backlight to a quarter before the prompt (the kernel starts it at about 60%); `setup-hardware.sh` step 14. It is part of the boot image, so a change needs `sudo mkinitfs`, which rewrites the kernel partition; the files from before are in `/boot` as `*.x2-before-brightness`. |
| Lock screen look, Software, SD cards | Done, tested 16 Dec. Lock with the cover attached: `swaylock-effects` in place of swaylock, dark, with time and date (`~/.config/swaylock/config`); fingerprint, password and tap passcode as before. GNOME Software with the apk plugin installs and updates the system's packages; it needs the list of programs (`sudo alpine-appstream-downloader`, rerun to refresh), the service `apk-polkit-server`, and `GSK_RENDERER=ngl` (GTK 4 crashes with Vulkan on this chip). SD cards and USB sticks mount from the file manager (`udisks2`, `gvfs`). All in `setup-lxqt.sh`. |

The commands went into `setup-hardware.sh` (system side) and `setup-lxqt.sh` (session side), not a separate `setup-tablet.sh`, because the pieces depend on files those two scripts already write.

## Backlog (added during the install)

Items raised along the way that wait until the current work is done.

Agreed order: suspend test on internal storage, power button set to suspend, keyboard top-row keys (brightness first), then the power audit. The other items follow in no fixed order.

### Keyboard top-row keys

Make the top-row keys on the keyboard cover work under labwc, starting with screen brightness so the backlight can be kept low to save battery.

- **Known so far:** the backlight is `/sys/class/backlight/backlight` (maximum 1600) and `brightnessctl` is installed. The brightness file is writable by group `video`, and `user` is not in it. `keyd` already turns the top row into brightness and volume key codes; LXQt's own global shortcuts are X11 only, so the keys need bindings in labwc's `rc.xml`.

- [x] **Claude Code:** check which top-row keys already do something, then add what is missing. Done 16 Dec: labwc already binds the brightness and volume keys; the only gap was group `video` for the backlight (`sudo adduser user video`). No `rc.xml` needed.
- [x] **You:** test brightness and volume keys. Both work.
- [x] **Power button and lock key (added 16 Dec):** bound in `~/.config/labwc/rc.xml`, because LXQt leaves these keys to the compositor under Wayland. Power button suspends; the cover's lock key runs swaylock. Both tested.
- [x] **Top row and search key (16 Dec, all tested by you):** by position after Esc: refresh (2nd) sends F5; fullscreen (3rd) and camera (5th) take a screenshot of an area you drag (into `Pictures/Screenshots` and the clipboard; the key again cancels); tasks (4th) opens and closes the window switcher. With search or Ctrl+Alt held, the ten keys between Esc and lock are F1 to F10 by position (Ctrl+Alt no longer switches to a text console: coming back from one broke the desktop until a reboot). A tap on search is Caps Lock, shown on the charging light (white). Detail in `log.md`.
- [x] **Claude Code:** append the changes to `setup-lxqt.sh`.

### Power audit

Measure what the tablet draws when idle and apply efficiency settings one at a time, each with a before-and-after number. None of this needs the tablet opened.

- [x] **Claude Code:** record the baseline idle draw on battery with the screen at a fixed brightness (`upower`, and `powertop` if packaged).
- [x] **Claude Code:** check which controls this hardware exposes: Wi-Fi power saving, Bluetooth off when unused, a charge limit for the main battery (about lifespan, not runtime), and any control over stylus charging through the peripheral charger (possibly none).
- [x] **Claude Code:** propose idle behavior: when the screen blanks, when the tablet suspends, and what closing the cover does. This depends on the suspend test passing.
- [x] **Claude Code:** 40 Hz test (added 16 Dec). Result: 2.26 W at 40 Hz against 2.31 to 2.32 W at 60 Hz, a saving of about 0.06 W (3%). Made permanent at your request: `~/.config/labwc/autostart` sets the 40 Hz mode at login. The panel offers 2160x1440 at 60 Hz and at 40 Hz and no lower resolution. Measure idle draw in each mode at the same brightness (`wlr-randr --output eDP-1 --mode 2160x1440@39.992001Hz`), and keep 40 Hz only if the saving is worth the less smooth scrolling.
- **Dropped:** stylus test (added 16 Dec). Part done: with the pen attached and charging, idle draw was 2.31 W against 1.65 W detached, about 0.67 W extra. Still to measure: the draw once the pen is full. The first audit run on 16 Dec was taken with the stylus detached. Reattach it and repeat the idle measurement, once while it is charging and once when it is full, to see what the pen charger costs. Run this in the same session as the 40 Hz test. Dropped with your decision to keep the pen detached.
- [x] **Keyboard cover (added 16 Dec):** the cover cost 0.11 W because its USB device never idled. Fixed with a udev rule, `/etc/udev/rules.d/50-x2-hammer-autosuspend.rules`, written by `setup-hardware.sh`. You confirmed typing and the trackpad feel the same.
- [x] **Idle display-off (added 16 Dec):** LXQt's "turn monitor off" does nothing in this session, so `swayidle` and `wlopm` switch the display off after 60 seconds idle (`~/.config/labwc/autostart`). Idle draw falls from about 1.4 W to about 0.36 W. Since the evening of 16 Dec the time is no longer fixed: `x2-idle` (`idle/x2-idle`) takes it from LXQt's Power Management window, Idle tab, "Turn off monitor(s) after" for battery and for the charger; the lowest value there, "Disabled" (stored as 01:00), means the display is not switched off. LXQt's own dimming and idle suspend work and are set in the same tab (tested on battery and on the charger). Wake causes are named in `/var/log/x2-sleep.log` (`wake-sources`; `1-1.4` is the keyboard cover). Since 28 Dec a touch on the fingerprint reader switches the display back on too, with any finger, as nothing is locked then; with the lid closed it does not.
- [x] **Sleep draw, first result (16 Dec):** about 0.06 W over an 8.5-minute suspend with the pen detached. The 1 W seen earlier was the docked pen charging. Longer sleeps will refine the figure; the log is automatic.
- [x] **Lid close (16 Dec):** the kernel never receives the controller's lid events, so `x2-switchd.service` reads the lid state from the controller once a second and republishes it as a virtual lid sensor. LXQt's own lid watcher is turned off (`enableLidWatcher=false`) so the system's standard rule applies. Tested: closing the cover suspends, opening it wakes to the lock screen.
- [x] **Sleep draw over longer sleeps (16 Dec):** four sleeps of 46 minutes to 1 h 42 min, pen detached, cover attached and closed: about 16 mA, which is about 0.12 W, 11% of the battery a day, 8.7 days from full. This replaces the 0.06 W of the first short sleep. Not measured and not planned: pen attached, cover detached.
- [x] **Battery charge cap (added 16 Dec):** 75 to 80%, through the embedded controller with `ectool` (built from source; this kernel has no charge-control driver). `x2-charge-cap.service` runs a watcher: on the charger it holds the battery in the controller's idle mode once the level reaches the cap, so the charger powers the tablet and the battery is neither charged nor drained. The controller's own 75 to 80% limit is the fallback at boot and whenever the watcher stops; the firmware of slot B, in use since 20 Dec, has no such limit, and there the watcher alone holds the cap while the tablet is awake (W1 in "Next work"). `sudo x2-charge-cap off` charges to 100% until `on` or the next boot; `sudo x2-charge-cap status` shows the state. To change the range, put `LOWER=` and `UPPER=` in `/etc/x2-charge-cap.conf` and restart the service.
- [x] **Charge cap confirmed (you, 16 Dec):** charged from 20% and held at 79%, across several reboots, sleeps on the charger and replugging.
- [x] **Pen charging (16 Dec):** no software control exists. Your decision: keep the pen detached. The pen-docked measurements are dropped.
- [x] **What software does while awake (17 Dec):** `x2-awake-log` adds four lines to `/var/log/x2-sleep.log` for every awake period between two sleeps: length, battery used and average current; programs by CPU time; programs by wakeups; interrupts. It runs only at a sleep and at a resume. Programs that have ended by then are not counted (`listed=` shows the share explained), and the stretch from boot to the first sleep is not covered.
- [x] **Accelerometer interrupts off (17 Dec):** the controller interrupted the kernel for every accelerometer reading, 12.5 a second, with nothing reading them. Off saves 5 to 7 mA when idle (about 3%; 187.0 against 180.7 mA in a test that switched every 20 s): `x2-sensor-quiet` at boot and after every resume, `setup-hardware.sh` step 13. Rotation is unchanged (your test).
- [x] **Is the sleep as deep as it gets (17 Dec)?** For the chip, yes: its own counters show the deepest state for the whole of every suspend. The 16 mA is the rest of the board. Wi-Fi is down in sleep already.
- [x] **Keyboard cover unpowered while asleep (17 Dec):** attached, the cover costs about 3.5 to 6 mA asleep (12.7 mA without it in one sleep of 90 min; 16.2, 18.4 and 21.6 mA with it), about 2.5% of the battery a day or more, and it keeps its power even when it is not allowed to wake the tablet. The sleep hook now has the embedded controller switch the cover off before a sleep and on again after the resume (`setup-hardware.sh` step 15; off switch: `sudo rm /etc/x2-cover-off-in-sleep`). A key press no longer wakes the tablet: the lid, the power button and the fingerprint reader do. The keys answer 1 to 2 s after a wake. Your tests: sleep and wake by touch, lid, cover detached while asleep, cover attached while asleep (attaching wakes the tablet; it stays locked). The saving, first figure (18 Dec): 13.8 mA in a sleep of 61 min with the cover attached and unpowered, about 10 days of standby from full against 6.4 to 8.6 with it powered.
- [x] **Backlight draw curve (18 Dec):** idle desktop on battery, pen detached, a minute a level, backlight value out of 1600: off 167 mA, 16: 185, 100: 190, 200: 199, 400 (the usual setting): 219, 800: 277, 1200: 362, 1600: 477. From full that is about 15 h at 400, 12 h at 800 and 7 h at 1600. Below 400 there is little to gain (down to 100 saves 30 mA, 14%); above it each step costs more than the last. With the backlight off the screen being on still costs about 120 mA against the screen switched off: the panel and its link, not the light, are the larger part.
- [x] **Brightness ladder and the settings window `x2-settings` (18 Dec, all tested by you):** the keys stop at 1200 of 1600; sun mode (in the window, until logout) goes straight to 1600 and lets the keys reach it, and off returns to the level before (since 29 Dec; to 1200 until then). The slider follows the keys within a quarter of a second. The window is drawn by the processor (`GSK_RENDERER=cairo`, for this window only): with OpenGL it died three times in Mesa's driver, on brightness key presses and on opening the list of sleeps. GNOME Software and Shortwave have died in the same driver and are unchanged.
- [ ] **Hibernation (18 Dec), experimental:** the session is saved to an 8 GB swap file on the encrypted disk and the tablet powers off; waking is a full start with the passphrase. Built in `setup-hardware.sh` step 17 (skip with `X2_HIBERNATE=0`): swap file, `resume=` on the kernel command line, a resume hook and the GPU's firmware in the start-up image, the missing systemd units, `x2-hib-quiesce` (detaches the drivers the start-up kernel lacks, before; attaches them after), `x2-cold-restart` (a restart as a full power cycle through the controller, because a session from an ordinary restart has 32 MB less memory and cannot be resumed). "Hibernate now" in the settings window and LXQt's leave menu both work. **Works after a resume (you, 18 Dec):** windows, display, touch, keyboard, fingerprint, Wi-Fi, thermal sensors. Sound and Bluetooth were dead after a resume until the start-up system was made to set their clocks (a kernel does not write a clock rate it believes is set, and the power-off resets them): Bluetooth's driver and firmware in the start-up image, and the speaker's device opened once by the resume hook. **All of it works after a resume (you, 18 Dec, eleventh try):** sound, microphone and Bluetooth included. A resumed session at first could not reach deep sleep (every sleep ended after 12 s): the start-up kernel left every bus and power domain at its boot-time maximum; fixed with `fw_devlink.sync_state=timeout` on the kernel command line and a wait for it in the resume hook (sleep test on a resumed session, 18 Dec: deep sleep reached, woken by the clock chip's alarm). The video codec's driver is no longer loaded (it crashed at its third re-attach in one session). **In daily use since:** eight more hibernations from 19 Dec to 2 Jan, every one came back; only the cameras, newer than all this, were missing after one (fixed 25 Dec). The longest: 32 h 37 min off (1 to 2 Jan), 9 mAh in all. After hibernating by itself the tablet went back to sleep some 7 s after the start, the lock screen's old 15 s watch running out: fixed in `x2-lock` 2 Jan, your test passed the same day. **Open:** the same from the lid, seen once (table at the top); three hibernations in one session not tried since the codec's driver was taken out; hardware video decoding is off as a side effect, and checked on 18 Dec to be no loss for now (in mpv, software decoding plays 1080p60 smoothly at under two cores of eight, and the hardware path with its frame copy stuttered; at 1080p30 it would free about 0.85 of a core); deep sleep is only available about a minute after a start (the kernel waits that long before it releases its boot-time votes), so a sleep in the first minute is a shallow one; no switch for hibernating by itself in the settings window. **Hibernating by itself** is on: after 24 h asleep or at 15% battery, on battery only; the clock chip wakes the tablet to do it (`/etc/x2-auto-hibernate`; rename to `.off` to switch off). Tested by you on 18 Dec with a one-minute limit: woke by itself, powered off, windows back at the next start. The 24 h limit was met twice in daily use, 22 Dec and 1 Jan, both times to the minute. The 15% limit met a really low battery on 22 Dec: it hibernated at 11% (the limit counts only while asleep). The record of the ten tries is in `log.md`.
- [x] **Sleep draw with the fingerprint reader armed (17 Dec, closed 18 Dec):** no difference the gauge can show. Sleeps of 25 min or more to 18 Dec: 15.9 mA not armed (five sleeps, 6.5 h), 16.2 mA armed in the one ordinary sleep with the cover powered (4.8 h), 12.7 to 13.8 mA armed with the cover detached or unpowered. The reader stays armed in every locked sleep; the sleep log keeps recording `fp_wake`. Off switch: `x2-lock fingerprint wake-off`.
- [ ] **Setup work has its own account and two switches (18 Dec):** work over SSH logs in as `agent`, not as you. Your home is closed to other accounts; without root, `agent` reads none of your files, cannot record, cannot read saved network passwords and can start no network connection (all checked). The "Setup" tab of Tablet settings holds the switches: **Remote access (SSH)** and **Passwordless sudo for the setup account** (off needs no password; on asks for yours and is refused over SSH). With that sudo on, `agent` is root and only the rules in `AGENTS.md` limit it. For daily use: both off. Built by `setup-hardware.sh` step 18 and `setup-lxqt.sh`. **You:** try each switch once (SSH off and on; sudo off, then on with the password). Since 19 Dec the SSH service takes logins by key only.
- [x] **Microphone switch (18 Dec, reworked 19 Dec, closed 25 Dec):** "Microphone" on the "Devices" tab. Off takes the recording device away from every user and holds over restarts; switching on is refused over SSH. Off used to take the sound away too from the next start (PulseAudio found no working profile for the card); since 19 Dec PulseAudio is started through `x2-pulseaudio` with a copy of the card's description that leaves the microphone out. Tested with it off: sound plays, also after a restart (you), a recording is refused (checked over SSH with your leave). Switched on again and a recording made: passed 25 Dec (you).
- [x] **You:** approve each change before it is applied.
- [x] **Claude Code:** write the results as a table in `log.md` and add the kept settings to `setup-hardware.sh`.

### Browser

Install a daily browser chosen for battery life and low memory use. Hardware video decoding does not drive the choice.

- **Choice:** Firefox with uBlock Origin. On this chip, blocking ads and trackers saves more battery than switching engines, and Firefox has the strongest blocker. It runs natively on Wayland; `startlxqt-labwc` already sets `MOZ_ENABLE_WAYLAND=1`.
- **Alternatives:** Chromium if heavy web apps dominate (faster scripting, more memory per tab). Falkon or GNOME Web are lighter shells on the same Chromium and WebKit engines, with weaker blocking.
- **Not available:** Google Chrome and Widevine target glibc, and this system uses musl, so expect DRM streaming (Netflix and similar) not to work in any browser.
- **Hardware decoding in mpv, tried 18 Dec:** `mpv --hwdec=v4l2m2m-copy` does use the decoder once its driver is loaded (it is not, see Hibernation), but on screen it stuttered at 1080p60 (859 of 1,200 frames dropped with the screen at 60 Hz) where software decoding was smooth (2 to 5 dropped); a few decode errors with VP9 and HEVC. Software decoding is the setting to use, and it is mpv's default; mpv is installed by `setup-lxqt.sh`. Figures in `log.md`. Bringing the driver back (in the start-up image, kept attached through a hibernation) is not planned unless 4K or the battery draw during video becomes a concern; neither was measured.

- [x] **Claude Code:** confirm the package name with `apk search firefox`. Done 16 Dec: installed `firefox` 161.0.1 (regular, not ESR 153.8) with `sudo apk add firefox ublock-origin`.
- [x] **uBlock Origin:** packaged as `ublock-origin` 1.76.6, so it was installed with Firefox and updates through `apk`. No add-ons site needed.
- [x] **Claude Code:** append the install command to `setup-lxqt.sh`.
- [x] **You (done 16 Dec, all fine; trackpad scrolling then set to natural direction in `rc.xml`):** start Firefox from the menu, accept the prompt to enable uBlock Origin, and check that pages load, touch scrolling works and the window is sharp at scale 1.75.
- **Not installed:** `mobile-config-firefox`, a set of phone-style interface tweaks. It suits small touch-only screens and would change the normal desktop layout.

### Shorter developer screen (GBB flags)

**Parked, 20 Dec.** Dropped on 16 Dec (your decision): reaching the battery connector means prying the screen off, so the tablet stays closed and the developer screen stays as it is (Ctrl + D, or wait about 30 seconds). Nothing in Linux can shorten it: the firmware shows that screen before it loads the kernel. Tried 20 Dec with the tablet closed and no cable: the security chip's CCD was opened from Linux (`gsctool -a -o`, built from source), but this chip (Cr50) refuses to switch write protection off from the running system, and factory mode is refused too. What is left with the tablet closed is a debug cable (SuzyQ type): with CCD open, the chip's console command `wp false` is allowed; port and orientation for this model are not researched. CCD stays open for that (yours). Detail in `log.md`, 20 Dec. The steps below are kept for reference; where they say "open the tablet", the cable would take that place.

Cut the developer screen's wait from about 30 seconds to about 2, silence the beep, and lock developer mode on so "Return to secure mode" can no longer make Linux unbootable. The screen cannot be removed entirely: that would need replacement firmware, and none is known for ARM Chromebooks.

This overrides the ground rule that puts write-protect changes and firmware flags out of scope. It needs your explicit go-ahead on the day, and it is the one job here where a mistake can leave the tablet hard to recover.

- **Requires:** firmware write protection turned off. On this generation that means opening the tablet and disconnecting the battery, then running on the charger, or using a debug cable (SuzyQ).
- **Source:** the "GBB flags" section of the saved wiki page `Category_ChromeOS - Nura Wiki.html`, subsection "Setting GBB flags in Nura (or another Linux OS)". Its example value `0x19` means short delay, no beep, external boot always allowed, developer mode forced on.
- **Before starting:** the ChromeOS recovery drive is at hand, the USB rescue stick boots, and the tablet is charged.

- **Claude Code:** re-read the wiki section and the GBB flag reference, confirm what each bit of the chosen value does, and write out the exact command sequence for this install. Explain every command before it runs.
- **You:** find a teardown guide for the HP Chromebook x2 11 and decide whether opening it is acceptable.
- **You:** open the tablet, disconnect the battery, and boot on the charger.
- **Claude Code:** confirm write protection is off (`crossystem wpsw_cur`, `flashrom --wp-status`) before anything is written.
- **Claude Code:** read the firmware to a backup file with `flashrom`, copy the backup to the Mac, and verify the copy's checksum.

**Stop:** you confirm the flag value and say yes before the firmware is written.

- **Claude Code:** set the flags on the backup image, write it back, and read it again to verify.
- **You:** reconnect the battery, close the tablet, and check the boot screen now passes in about 2 seconds.

### Snapshots and Claude Code on the tablet (added 16 Dec)

- [x] `snapshot-tablet.sh` on the Mac copies the tablet's files (system, `/boot`, home) into `snapshots/` as a dated archive with a checksum and a text file of partition and package facts. First one taken 16 Dec, 1.1 GB, checksum verified.
- [x] `snapshot-image.sh` (25 Dec) makes a Docker image of the system from a snapshot, for builds against the tablet's own library versions and tests without a screen. The private files stay out of it; no tablet kernel, hardware or systemd in it.
- The archive is not encrypted and holds your Wi-Fi password and other secrets. It stays on the Mac and out of the repository; keep it out of unencrypted backups too.
- [x] **Restore tested 18 Dec** (the trial was decided against on 16 Dec, then done): the snapshot of 17 Dec was unpacked onto the SD card that stays in the tablet, every file compared with the running system, and the card booted ("Boot from external disk"). The card is encrypted with its own passphrase and has its own disk IDs. To restore the internal disk: boot the card, unlock and mount the internal install, unpack an archive over it; if the internal disk IDs have changed, also correct `fstab`, `crypttab` and rebuild the kernel image as the log of 18 Dec shows for the card. The card holds the state of the snapshot last unpacked onto it with `rescue-card/x2-sd-refresh.sh`.
- [x] USB rescue stick brought up to date 16 Dec: packages upgraded, both setup scripts run on it without errors. Suspend stays blocked on the stick. Your checks after a re-login are still open (see log).
- [x] Claude Code 2.1.348 installed on the tablet (`claude` in a terminal). **You:** log in on first run.

### Desktop look and extras (added 16 Dec)

Make LXQt on labwc pleasant without adding background programs. One change at a time, `free -m` before and after.

- [x] **Icons, title bars, pointer, dark GTK (16 Dec):** `breeze-icons` with `breeze-dark` selected; dark labwc title bars with larger SVG buttons (`themerc-override`, theme `x2-dark`); pointer size 32; GTK programs prefer dark. No extra memory. In `setup-lxqt.sh` step 8b.
- [x] **You (16 Dec, all fine without logging out):** check panel and menu icons, pointer size in Qt and GTK windows, and title bar buttons by touch. To change the pointer size, edit `XCURSOR_SIZE` in `~/.config/labwc/environment`, `cursor_size` in `~/.config/lxqt/session.conf` and `gtk-cursor-theme-size` in `~/.config/gtk-3.0/settings.ini`.
- [x] **Mixer and key bar (16 Dec):** `pavucontrol-qt`; `wob` behind `x2-osd`, shown by `x2-volume` (volume keys) and `x2-brightness`. Under 1 MB.
- [x] **You (16 Dec):** volume and brightness keys show the bar, also after a new login.
- [x] **Trackpad gestures, built 16 Dec:** `x2-gestures.service` (root). 3 fingers left/right step through windows, 3 up opens the switcher, 3 down closes it, 4-finger pinch opens the launcher (`fuzzel` through `x2-launcher`). About 10 MB.
- [x] **You (16 Dec):** all four trackpad gestures confirmed, including a short swipe up and picking a window by tap. If one misbehaves: `sudo journalctl -u x2-gestures -n 20`. To switch it off: `sudo systemctl disable --now x2-gestures`.
- [x] **Touchscreen, built 16 Dec (no `lisgd`):** one finger up from the bottom edge opens the window switcher; a tap or click outside the switcher or the launcher closes it. Part of `x2-gestures`.
- [x] **You (16 Dec):** bottom-edge swipe, tap on a thumbnail, tap outside the switcher and the launcher, and trackpad gestures after a keyboard reattach all confirmed.
- [x] **Wi-Fi tray and Bluetooth manager (16 Dec):** `nm-applet --indicator` at login (about 40 MB); `blueman` only while its manager window is open (`x2-bluetooth`; 63 MB while open). In `setup-lxqt.sh` step 8c.
- [x] **You (16 Dec):** Bluetooth Manager opens from the menu; the Wi-Fi icon's own menu opens on a right click.
- [x] **Wi-Fi icon, left click and tap (16 Dec):** `x2-tray-click` opened `x2-wifi-menu`, a network list in the launcher's style. **Removed the same day** at your request: nm-applet's own menu (right click or long press) does more and opens faster.
- [x] **You (16 Dec):** left click and tap open the Wi-Fi list; switching networks works; tap, click or Esc closes it.
- [x] **You (16 Dec, after a reboot):** joining a new network from the list works; long-press works; the taller on-screen keyboard is fine (no number row wanted for now).
- [x] **Time zone (16 Dec):** set at install (`TIMEZONE=`, `setup-hardware.sh` step 10).
- **Night light: not possible for now** (superseded 20 Dec: the colour matrix works, see the design under `docs/superpowers/specs/`). `wlsunset` fails with "gamma control of output eDP-1 failed"; the display driver offers no gamma table. Removed again. Firefox's own dark mode and the brightness ladder are what is left.
- **Do not read `/sys/kernel/debug/dri` while the desktop runs:** doing so on 16 Dec caused a GPU fault that killed the session (see log).
- [x] **On-screen keyboard keys (16 Dec):** Squeekboard's terminal layout (Esc, Tab, Ctrl, Alt, arrows) made the normal layout for every program; files in `squeekboard/`.
- [x] **You (16 Dec):** the new top row works.
- [x] **Memory trim (16 Dec):** LXQt runner, file-manager desktop and Xwayland no longer start at login; long-press merged into `x2-gestures`. 407 MB used after a logout (your reading), against 534 MB before. The file-manager desktop is back since 18 Dec, tested by you: a wallpaper, set with "Desktop Preferences" on a right-click or long press; 27 MB (486 MB used against 459).
- [x] **You (16 Dec):** after the trim, long-press works with finger and pen, the desktop is black and its tap menu works. A "Settings" entry (LXQt Configuration Center) was added to the menu afterwards.
- [x] **On-screen keyboard rearranged (16 Dec):** Backspace after "p", Enter after "l", punctuation after "m".
- [x] **Charging light off (16 Dec):** udev rule; `setup-hardware.sh` step 12.
- [x] **On-screen keyboard, later the same day:** narrower and centred in both orientations (side margin in `squeekboard/us_wide.yaml`), same key widths with Shift, 1px key gaps (`~/.config/gtk-3.0/gtk.css`, effect not confirmed), no right-click when a key is held (`x2-gestures`). You confirmed the layout, Shift and Backspace.
- [x] **Fingerprint unlock in tablet mode crashed labwc twice** right after a resume; `x2-lock` now waits before it swaps lockers. One pass by you in portrait. If it recurs: fingerprint for the keyboard-attached lock only.
- [x] **Fingerprint after a resume (16 Dec):** the sleep hook stops fprintd and ends the stale wait after every wake; one pass by you. Still to see: a multi-hour sleep, and a wake that goes straight back to sleep.
- [x] **White lock screen (16 Dec noon, closed 18 Dec, yours):** after a 2.5 h sleep swaylock showed its white screen and took no input. The white screen was swaylock's own plain look; the lock is `swaylock-effects` with a dark style since later that day. Why it took no input was not found. The `resume-check` line is still written to `/var/log/x2-sleep.log` 8 s after each wake. If a lock screen takes no input again: detach and reattach the cover, try typing and touch, before restarting.
- [x] **Charging light (you, 16 Dec):** it stayed dark all day, through suspends and reboots with the charger in.
- [x] **You (16 Dec):** long press on the on-screen keyboard's top row (Backspace, Tab) gives no right-click, in landscape and in portrait.
- [x] **You (16 Dec):** long press just above the keyboard right-clicks, both orientations (after the no-right-click zone was cut down to the keyboard's own height).
- [ ] **Backlog:** `kanshi` display profiles, for when an external monitor is used.
- [x] **Start button by mode, built 17 Dec** (settles the two 16 Dec backlog items: keyboard for the start menu's search, opening the launcher in tablet mode). The panel's start button and Ctrl+Esc open the LXQt start menu with the cover attached and `x2-launcher` (fuzzel) in tablet mode, where the on-screen keyboard comes up with it and goes away when it closes. Our panel build does this (`panel/edit.sh`: `eco.x2.Menu` `Toggle` on `/X2Menu`). `nwg-menu` and `nwggrid` were tried and dropped. You confirmed both modes and Ctrl+Esc.
- [x] **Power button, built 17 Dec:** `x2-gestures` times the press: short press suspends (the press that wakes the tablet is ignored), held 0.8 s opens LXQt's leave dialog, a tap outside closes it. Without `x2-gestures` running the button does nothing (the firmware's very long press still forces power off). You confirmed all of it.
- [x] **Desktop menu, 17 Dec:** no longer opens on a plain click or tap; right-click or long press only (`rc.xml`: `Root` left press bound to nothing, `ignoreButtonReleasePeriod` 1500). A long press right-clicks where the finger is (second virtual device "x2 long-press pointer"); with a second screen attached that place will be off. You confirmed in tablet mode.
- [x] **GTK 4 windows dragged by a finger (19 Dec):** windows that draw their own title bar (Software, Shortwave, Tablet settings) can be dragged and resized by touch; a second change in our labwc build (`labwc/touch-move.patch`). All your tests passed, the earlier touch behaviour included. The build before it: `/home/agent/x2-setup/backup/20261219-labwc-touch-move/labwc`.
- [x] **Tablet settings in tabs (19 Dec):** Screen, Power, Lock, Devices, Setup, Help, in a row under the title bar, in place of one long page; the Wi-Fi networks are on Devices. `X2_SETTINGS_TAB=devices x2-settings` opens at a tab.
- [x] **Tablet settings, headings in the tabs (23 Dec, your look passed 25 Dec):** rows that belong together stand under a heading, and sleep is in one place. Screen: Night light, Display. Power: Sleep (sleep and hibernate now, no idle sleep, idle times, sleep again after a wake nobody answers), While asleep, Past sleeps (last wake and the list of sleeps, both from Help). Lock: Unlocking. Devices: Wi-Fi, Bluetooth. Setup: Screen sharing. Help: Restart, Logs. "Idle times" moved from Screen to Power. No row is new or gone; `x2-settings do ID` as before.
- [x] **Lock key as Delete (asked and built 19 Dec):** the keyboard cover's top-right key (lock) is Delete, and so is Search+Backspace (which typed `@` in the terminal before); Ctrl+Alt+Delete brings up the power menu (`lxqt-leave`, which also has the lock); the quick lock is Ctrl+Alt+Q. keyd's generated map is changed by `x2-keyd-exclude-trackpad` (`setup-hardware.sh` step 2), the bindings are in labwc's `rc.xml` (`setup-lxqt.sh` step 8). Alt+Backspace and Ctrl+Alt+Backspace gave Delete and Ctrl+Alt+Delete already (stock map). Your tests are in the table at the top.
- [ ] **Split on-screen keyboard, trial (23 Dec, in use; the fourth version is what you practise on):** a second layout in two halves, `squeekboard/us+split_wide.yaml`, with "b" on the right; keys 9.6 mm wide, side gaps of 20 mm on the left and 15 mm on the right; the normal layout is unchanged. For now it is switched in the menu of the keyboard's layout key ("us+split" and "English (US)"). In portrait `x2-rotate` puts `us+split-tall_wide.yaml` in its place ("us+split-tall"): keys 8.4 mm wide, 20 mm free on the left and 10 mm on the right, 27 mm between the halves (third version, your test passed 23 Dec). The bottom swipe beside the keys starts within 13 mm of the sides in landscape, within 14 mm (left) and 9 mm (right) in portrait. After installing, restart the keyboard once (Tablet settings, Help).
- [ ] **Backlog, the split is kept (yours, 25 Dec):** our own Squeekboard build: a split file for each orientation chosen by the keyboard itself (now `x2-rotate` does it), layouts taken from the system's input languages, split files for the languages in use, "Keyboard Settings" opens a page for input languages in Tablet settings (to be made), hold (0.7 s) opens the menu before the finger is lifted. Dropped (yours, 25 Dec): a tap on the layout key to switch the split on and off. Upstream is unmaintained (log of 25 Dec), so changes would live in our build.
- [x] **Battery graphs in Tablet settings (29 Dec, your tests passed):** tab Power, "Battery use": 24 hours or 7 days, as level or as draw, each part read out under the pointer or at a tap; "How long it lasts"; a switch "Sleep when the lid closes", which also shows when LXQt has taken the lid again. The sleep log has new lines for the lid, the charger, starts and shutdowns. Method and reference figures: `battery/README.md`; design: `docs/superpowers/specs/2026-12-29-battery-design.md`.
- [x] **Quick panel (29 Dec), after the battery graphs:** a button beside the volume icon opens sliders for brightness and volume and tiles for Wi-Fi, Bluetooth, microphone, night light, rotation lock, dark look, no idle sleep, sun mode and screen sharing; hold a tile for its page in Tablet settings; a tap outside closes it. A program that starts at the tap and ends when closed, or after two minutes without a touch; the window in C, for speed, the switches in `x2-settings`; the tray icons stay; remote access and passwordless sudo are left out on purpose. Built and installed 29 Dec: `quick/README.md`, `setup-lxqt.sh` step 8n (design and plan in `docs/superpowers/`). Your tests passed 29 Dec: button, tiles, sliders by finger and pen, holding a tile, swipe from a side, upright with the on-screen keyboard, sleep while "Awake" is on, the first opening after a restart. Second look 30 Dec, on your word: words in the system's font size and smaller pictures, panel and tiles as large as before; the icons at the right end of the bar (tray, removable media, volume, keyboard, quick panel) have more room between them, 37 pixels from one to the next in place of 29 (45, as in quick launch, took too much of the bar). Your test by finger passed (30 Dec). Back: `/home/agent/x2-setup/backup/20261230-tray-room`. Known and left as it is: `x2-update` does not name it when GTK changes; with an external display it may open on the screen under the pointer (not tested).
- [ ] **Backlog (25 Dec):** our panel build: claim the tray's name on the bus only when the tray answers (`statusnotifierwatcher.cpp`; log of 25 Dec), and report it to LXQt.
- [ ] **Backlog (30 Dec), after your install test:** ready-made files for our four builds (quick panel, labwc, panel, menu plugin; about 5 MB in all), so that a fresh install need not build them (some minutes, about 600 MB of temporary packages). Attached to a release on GitHub, their checksums in the repository. `setup-lxqt.sh` takes one only if its checksum is right, it was made from the present sources (`install/built.sh`) and the tablet has the library versions it was built with; in any other case it builds as now. Why building stays: labwc uses some 45 system libraries, and a file that does not fit them means no desktop; our panel must fit the plugins of Nura's package; and anyone can build from the sources what they run. The quick panel first: our own code, few libraries, all stable. To settle: how a new set is made and uploaded after a change, so that none is out of date.
- [x] **Russian on the on-screen keyboard (25 Dec):** normal and in halves, for both orientations (`squeekboard/ru*.yaml`), in the menu of the layout key; `x2-rotate` turns every split layout in the list. Second version of the halves the same day: one key width on both sides (8.1 mm, 7.1 in portrait), six letters on the left, Enter two keys wide. Every key tested in a hidden desktop. Ctrl shortcuts need the English layout. Installed 25 Dec, accepted by you the same day.
- [x] **Screen scale 1.625, and windows that stay on the screen when it turns (27 Dec):** 1.625 in place of 1.75, so that darktable fits across; a change to our labwc build (`labwc/window-fit.patch`): full width stays full width, other windows keep their size and place or shrink to fit, turning back restores them. Your tests passed. darktable maximised and upright stays wider than the screen: accepted, to be set in its own preferences. Not yet tried by hand: a turn with a VNC viewer connected, with the touch locker, with an external display.
- [x] **`x2-launch-notify` (25 Dec):** waits for the Wayland socket before calling `wlrctl`, which left a core dump at each try without one. Installed 25 Dec; no core dump at the start after it.

## Updates and maintenance

Routine updates are one command, and a release upgrade is due about twice a year.

- **Routine:** Tablet settings, Help, "Updates": Check, look at the list, Install (since 26 Dec). It looks by itself once a week and shows a notification if there is something. After a new kernel: Restart, then Rebuild for the cameras, then restart again. What it did is in `/var/log/x2-update.log`; `x2-update status` says it in a terminal.
- **If the tablet does not start after an update:** the start-up image, kernel and modules it last started with are in `/var/lib/x2-update/before` (with `made-for`: which kernel). From the rescue card, with the internal disk unlocked and mounted: `vmlinuz.kpart` goes back onto the internal kernel partition (look at `lsblk` first: the card has one of its own), `vmlinuz.kpart`, `initramfs` and `vmlinuz` into its `/boot`, `modules/<release>` into its `/lib/modules`. Not tried yet.
- **By hand:** `sudo apk update && sudo apk upgrade`. Run it weekly if the window is not used; reboot after kernel or firmware updates. `apk update` only fetches the package lists; what is new: `apk list --upgradable`; to see what an upgrade would do without doing it: `sudo apk --no-cache --simulate upgrade`. Not from GNOME Software: it does not name the packages and knows nothing of our own parts (26 Dec, `log.md`). An upgrade of the base packages rebuilds the start-up image and rewrites the kernel partition by itself (seen 18 Dec); our hooks and kernel options are carried along. Tailscale comes from Alpine (1.104.7 on 18 Dec, behind the 1.106.7 on the Mac).
- **Release upgrades:** stable releases arrive every June and December, and each old release reaches end of life one month after its successor ([release schedule](https://docs.postmarketos.org/pmaports/main/releases.html)). v26.06 is supported until 31 January 2027.
- **Naming:** the project was renamed Nura on 27 September 2026. Package names, commands and docs still say postmarketOS in many places.

* [ ] **Claude Code:** after the install, read the wiki's "Upgrade to a newer postmarketOS release" article and add the exact upgrade command for this release to the log.
* [ ] **Claude Code:** before any release upgrade, copy `/etc/libinput/local-overrides.quirks` and any other file changed in Phase 4 to `~/x2-linux/backup/` on the Mac, then re-run the Phase 4 checklist afterwards.
* [ ] **Claude Code:** after every upgrade, look at `apk list -I libdbusmenu-lxqt lxqt-panel`. Nothing warns by itself: our panel in `/usr/local/bin` and its own copy of the tray-menu library in `/usr/local/lib/x2-panel` stay in use when the packages change.
  - Library newer than 0.4.0: does it have both upstream fixes, pull requests [36](https://github.com/lxqt/libdbusmenu-lxqt/pull/36) (merged, not in 0.5.0) and [37](https://github.com/lxqt/libdbusmenu-lxqt/pull/37) (in review on 23 Dec 2026)? The closed state of a pull request is not enough; look at the release's own source.
  - Both in: run `panel/test-menu-crash.sh` with the packaged library. If it passes, remove `panel/dbusmenu-submenu-crash.patch`, `panel/dbusmenu-empty-menu.patch`, the library part of `panel/build-x2-panel.sh` and of `setup-lxqt.sh` step 8h, `/usr/local/lib/x2-panel` on the tablet, and then the crash test itself. The other changes of our panel stay.
  - One missing: keep our copy.
  - Panel newer than 2.4.0: build ours again for that version, or remove it; an old program with new plugins may not work.
* [ ] **You:** keep the microSD card with the working image as a rescue system.

## Rollback to ChromeOS

The recovery drive from Phase 0 restores stock ChromeOS at any point, including after Phase 6.

1. Enter recovery mode as in Phase 2, step 1.
2. Insert the recovery drive and follow the prompts. This erases the internal storage and reinstalls ChromeOS.
3. At the next boot, choose "Return to secure mode" to turn developer mode off.

If Phase 6 was skipped, removing the microSD card and pressing Ctrl + D boots ChromeOS as before; step 3 alone turns developer mode off.

## Kickoff prompt for Claude Code

Paste this as the first message after starting Claude Code in `~/x2-linux`.

```
Read PLAN.md in this folder. We are installing Nura (formerly postmarketOS)
with LXQt on labwc on my HP Chromebook x2 11 (google-coachz, google-trogdor port),
booting from microSD first.

Follow the plan one phase at a time and obey its ground rules:
- stop at every checkpoint marked Stop and wait for me
- show me diskutil list / lsblk and get my yes before writing to any disk
- never write to the tablet's internal storage before Phase 6 and my explicit yes
- I type all passwords myself
- keep a running log in log.md

Where the plan says "verify", check the project wiki before acting and tell
me if it differs from the plan. If the wiki blocks you, ask me to paste the
section you need.

Phase 7 (tablet features) waits until I ask for it.

Start with the Claude Code item in Phase 0, then tell me what you need
from me before Phase 1.
```
