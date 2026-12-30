# Linux on the HP Chromebook x2 11

Scripts, patches and the working log for running Nura v26.12 (the distribution
formerly named postmarketOS) on an HP Chromebook x2 11, model series
11-da0000 (`google-coachz`, through the `google-trogdor` port): installed to the internal storage with
disk encryption, with LXQt on the labwc Wayland compositor, set up for battery
life and for use as a tablet as much as a laptop.

**The guides are on the wiki: <https://loromo.com/hp-x2-11>.** It describes the
tablet as it is now: status, limitations, installation, tablet mode, battery
life, sleep, troubleshooting. This repository is the source behind it: what
the wiki explains, the files here do.

## What it looks like

Dark or light, as your own GitHub theme is; one switch on the tablet does the
same for Qt and GTK programs.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/programs-dark.jpg">
  <img src="screenshots/programs-light.jpg" alt="Files and terminal (Qt) beside a text editor (GTK)">
</picture>

<table>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/desktop-dark.jpg">
  <img src="screenshots/desktop-light.jpg" alt="Desktop with the panel">
</picture><br>Desktop</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/start-menu-dark.jpg">
  <img src="screenshots/start-menu-light.jpg" alt="Start menu">
</picture><br>Start menu, with the keyboard cover on</td>
</tr>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/windows-dark.jpg">
  <img src="screenshots/windows-light.jpg" alt="Window switcher">
</picture><br>Window switcher: three fingers up</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/windows-both-dark.jpg">
  <img src="screenshots/windows-both-light.jpg" alt="Window switcher with the windows of both desktops">
</picture><br>With the windows of both desktops: four fingers up</td>
</tr>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/desktops-dark.jpg">
  <img src="screenshots/desktops-light.jpg" alt="Change of desktop">
</picture><br>The other desktop: four fingers sideways</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/settings-dark.jpg">
  <img src="screenshots/settings-light.jpg" alt="Tablet settings, Screen tab">
</picture><br>Tablet settings</td>
</tr>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/launcher-dark.jpg">
  <img src="screenshots/launcher-light.jpg" alt="Launcher">
</picture><br>Launcher, in the menu's place without the cover</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/keyboard-dark.jpg">
  <img src="screenshots/keyboard-light.jpg" alt="On-screen keyboard">
</picture><br>On-screen keyboard</td>
</tr>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/keyboard-split-dark.jpg">
  <img src="screenshots/keyboard-split-light.jpg" alt="On-screen keyboard in two halves">
</picture><br>The keyboard in two halves, for the thumbs</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/keyboard-russian-dark.jpg">
  <img src="screenshots/keyboard-russian-light.jpg" alt="On-screen keyboard in two halves, Russian">
</picture><br>The same in Russian</td>
</tr>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/software-dark.jpg">
  <img src="screenshots/software-light.jpg" alt="GNOME Software">
</picture><br>Software manager (GNOME Software)</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/updates-dark.jpg">
  <img src="screenshots/updates-light.jpg" alt="Tablet settings, Help tab with updates (made up)">
</picture><br>System updates, in Tablet settings</td>
</tr>
<tr>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/battery-dark.jpg">
  <img src="screenshots/battery-light.jpg" alt="Tablet settings, Power tab with the battery graph (made-up days)">
</picture><br>Where the battery went, in Tablet settings (made-up days)</td>
<td width="50%"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="screenshots/quick-dark.jpg">
  <img src="screenshots/quick-light.jpg" alt="Quick panel (made-up states)">
</picture><br>Quick panel: tap to switch, hold for the settings (made-up states)</td>
</tr>
</table>

<img src="screenshots/portrait-dark.jpg" alt="Portrait, dark" width="49%"> <img src="screenshots/portrait-light.jpg" alt="Portrait, light" width="49%">

## What works

Installed and in daily use since 18 December 2026:

- Encrypted install on the internal storage; suspend at about 14 mA, around
  ten days of standby; hibernation (in testing); an 80% charge cap.
- Keyboard cover: trackpad, top-row keys, lid close and open, cover unpowered
  while asleep.
- Tablet mode: detection of the cover, on-screen keyboard, touch gestures,
  long-press right-click. Swipes from the screen's edges, also over fullscreen
  windows: up a short way for the panel, farther for the window switcher, in
  from a side for Back. Four fingers: pinched together for the window switcher,
  up for the windows of both desktops, sideways for the other desktop. Rotation
  in all four orientations with touch and pen aligned, with the keyboard cover
  on or off.
- The screen is dimmed around the launcher and the window switcher; a tap or
  click there closes them and reaches nothing else.
- Lock screen for keyboard and for touch; the fingerprint reader wakes and
  unlocks with one touch, and wakes a display that went off when idle.
- Both cameras (photos, video, calls in Firefox), with modules built for the
  running kernel; to be built again after each kernel update. True colours need
  one more step, with a ChromeOS recovery drive (`camera/README.md`).
- System updates from the settings window: the list first, then, with the
  password, the installation, with checks of the start-up image, the services
  and the parts that are our own builds. New on 26 December; the first real
  update through it is still to come.
- A quick panel behind a button in the bar: brightness, volume, and tiles for
  Wi-Fi, Bluetooth, microphone, night light and the like.
- A consistent dark or light look, a night light, a settings window for the
  tablet's own switches, external displays and docks.

Not working or not possible: telling the folded-back cover apart, switching
the pen charger off, a shorter developer screen at boot. The rear camera's
lens is not focused. The current state is the table at the top of `PLAN.md`;
the wiki's status and limitations pages say the same for readers, and can be a
few days behind.

## What is here

| Path | Purpose |
| --- | --- |
| `install.sh` | The whole setup on a fresh Nura: checks the tablet, asks about the optional parts, runs the two scripts below, lists what did not work. Run again from a newer copy, it brings the tablet up to date. In `install/`: its tests, and `built.sh`, which tells whether one of our own builds has to be made again. |
| `setup-hardware.sh` | System side: packages, trackpad fix, charge cap, lid and tablet-mode service, sleep hooks, power saving. Run on the tablet. |
| `setup-lxqt.sh` | Desktop side: the LXQt on labwc session, display, keys, rotation, on-screen keyboard, lock screen, look. Run on the tablet as the normal user. |
| `PLAN.md` | The plan, phase by phase, with ground rules, backlog and what is open. |
| `log.md` | The technical record: commands, output that mattered, findings, test results, decisions. |
| `labwc/` | Own build of labwc: patches for cancelled touches, dragging by touch, windows that stay on the screen when it turns, swipes from the screen's edges, four fingers on the screen, a dimmed screen around the launcher and the window switcher, long presses on the panel, the pointer of a VNC viewer, and a display colour matrix in wlroots. |
| `panel/`, `appmenu/`, `look/`, `launch-notify/` | The panel as a shelf (own build with fixes, and a check that restarts it), program menus in the title bar, the Qt and GTK look, a sign that a program is starting. |
| `settings/` | "Tablet settings": the window for the tablet's own switches and the helpers behind them; system updates (`x2-update`), with tests. |
| `battery/` | Where the battery goes: the analysis and the graphs in Tablet settings, how it is measured, and this tablet's reference figures; with tests. |
| `quick/` | The quick panel: the window in C, how it speaks with Tablet settings, the time it takes to open; with tests. |
| `gestures/` | Tests for the edge swipes and the four-finger gestures in `x2-gestures`; the program itself is in `setup-hardware.sh`, step 9. |
| `charge-cap/`, `awake-log/` | Tests for the battery charge cap and for the screen fields of the awake log; the programs themselves are in `setup-hardware.sh`, steps 5 and 3. |
| `camera/` | The two cameras: build script for the kernel modules, the module that adds the camera nodes, the loader. |
| `nightlight/`, `idle/`, `squeekboard/` | Night light helper, display-off when idle, on-screen keyboard layouts. |
| `fingerprint/` | Patch for libfprint's ChromeOS fingerprint driver; tests for the reader's part of the sleep hook. |
| `hibernate/` | Helpers for hibernation, among them the one that refuses it between an update of the start-up image and the restart; with tests. |
| `pen-charger.md`, `pen-charger/` | What the pen charger costs, the routes tried to switch it off, and a raw command tool for the embedded controller. |
| `firmware/` | Read the firmware's boot settings and GBB flags from Linux, back up the flash, set `dev_boot_usb` and choose the firmware slot without ChromeOS; with tests. |
| `rescue-card/` | Refresh a bootable, encrypted rescue copy on the microSD card from a snapshot. |
| `mdview/` | Show Markdown files formatted, in Firefox. |
| `vnc/` | Share the tablet's screen over VNC, over Tailscale and on the networks the owner has marked; with tests. |
| `screenshots/` | The pictures above and `take.sh`, which takes them all anew in a hidden test desktop on the tablet. |
| `snapshot-tablet.sh` | Run on another machine: copies the tablet's files into `snapshots/` with a checksum. |
| `snapshot-image.sh` | Makes a local Docker image of the tablet's system from a snapshot, without the private files, for builds and tests. |
| `docs/` | Design notes and plans for single features. |
| `AGENTS.md`, `CLAUDE.md` | Briefing and ground rules for an AI coding agent; `CLAUDE.md` points at `AGENTS.md`. |

## Installing

For this model series (11-da0000) and Nura v26.12 only; on anything else, read
the scripts as notes, not as an installer.

**1. Nura itself, by hand.** This erases ChromeOS and everything on the tablet:
make a backup and a ChromeOS recovery drive first. The steps (developer mode,
the image on a USB stick, the encrypted install to the internal storage) are in
the wiki's guide, <https://loromo.com/hp-x2-11/install/>. Take the newest
console image, see "Not in this repository" below.

**2. Everything else.** On the tablet, started from its internal storage, as the
normal user, with Wi-Fi connected (`nmtui`) and the charger on:

```sh
sudo apk add git
git clone https://github.com/loromocom/x2-linux.git
cd x2-linux
sh install.sh check     # looks only: is this tablet ready?
sh install.sh
```

It asks for the password, about three optional parts and for the time zone, then
downloads several GB and builds some programs on the tablet. It wants 10 GB
free, 18 with hibernation (an estimate). On an SD card in a USB reader the
installer ran for about half an hour; allow two hours for everything around it.

If it says that there is no space on a fresh system: Nura makes its partition as
large as the disk at the first start, but on one card the file system in it
stayed small. `install.sh check` recognises that and names the one command
that puts it right.

| Optional part | Default | Without asking |
| --- | --- | --- |
| Hibernation (in testing; an 8 GB file, changes the start-up image; only on an encrypted system) | no | `X2_HIBERNATE=1` or `0` |
| Tailscale | no | `X2_TAILSCALE=1` or `0` |
| An account `agent` for work over SSH | no | `X2_AGENT=1` or `0` |
| Fingerprint reader, cameras | yes, not asked | `X2_FINGERPRINT=0`, `X2_CAMERA=0` |

Most other steps have such a switch too: `grep "skip with" setup-*.sh`.

**3. Restart** (`sudo reboot`), then in a terminal on the desktop: `x2-lock set`
for the touch passcode, `fprintd-enroll` for a finger, and `camera/README.md` for
the cameras' colours.

If a step fails, the installer stops, names it and says where the full output
is; run it again once that is mended. If one of the builds (panel, window
manager, program menus, quick panel, cameras) fails, it goes on, the packaged
program stays in use, and the end of the output lists it. That happens when Nura
has moved to a newer version than the one a patch was made for.

**Tested once from start to end** (27 December 2026), on a fresh, unencrypted Nura
started from an SD card: desktop, Wi-Fi, touch, trackpad, turning the screen,
both cameras and sound work. It stopped once on the way and showed some smaller
faults; the mends are in the scripts but have not been through a fresh install
themselves. Not tried there: the encrypted install to the internal storage, sleep,
hibernation and the fingerprint reader; those are in daily use or testing on the
tablet this was made on. What came after that day (swipes from the edges and four
fingers, the battery graphs, the quick panel) has not been through a fresh install
either; on 30 December the files the scripts write were compared with those on that
tablet, and nothing of these parts is missing from the scripts. Reports are welcome.

Running it again is safe but brings the desktop's settings back to the ones here.
It is also the way to a newer state: `git pull`, then `sh install.sh`. Our own builds
(panel, window manager, program menus, quick panel) are made again only if their
sources have changed, or once if they were made before 30 December 2026.
To run the two scripts by themselves: `sudo mkdir -p /usr/local/sbin`,
`sh setup-lxqt.sh`, then `sh setup-hardware.sh`. Without `install.sh` in front,
hibernation (on an encrypted system), Tailscale and the `agent` account are on
unless switched off as above.

The second machine in the plan and the log (writing the install image, SSH,
snapshots) is a Mac. Its steps use macOS tools such as `diskutil` and were
not tried from Windows or Linux; from another system the commands for
writing the image and for the snapshot will differ.

## Firmware and the developer screen

The developer warning screen stays at every boot (Ctrl + D, or wait about 30
seconds). Never choose "Return to secure mode" on it: the Linux install no
longer boots until developer mode is switched on again from the recovery
screen.

Shortening that screen needs GBB flags, and those need firmware write
protection off. Tried on 20 December 2026 with the tablet closed and no debug
cable: the security chip (Cr50) lets Linux open CCD with `gsctool`, but it
refuses to switch write protection off from the running system. What is left
is a debug cable or the battery connector. Opening CCD switches developer
mode off once and makes the firmware clear `dev_boot_usb`;
`firmware/x2-vbnv-write.py` sets it again from Linux. The whole run is in
`log.md` under that date.

## How this was made

The setup was done over SSH with Claude Code running most of the commands and
keeping the log; every change was tested by hand on the tablet before it
stayed. `AGENTS.md` holds the rules that work followed.

## Not in this repository

- **Install image** (560 MB): the newest one in
  <https://images.nura.eco/bpo/v26.12/google-trogdor/console/>, with its
  checksum beside it. Nura keeps only the last few; the one used here
  (20261213-0641) is gone from there.
- **Snapshots** (`snapshots/`): they contain the Wi-Fi password and other
  secrets in readable form and stay on the Mac.
- **Saved wiki pages** (`* - Nura Wiki.html`): the plan and the log refer to
  three pages of wiki.nura.eco saved by hand (the wiki blocks automated
  fetches); save them again from the wiki if needed.
- SSH keys and passwords, network addresses.

## Licence

MIT (see `LICENSE`), with these parts under the licences of the projects they
change or derive from:

- `labwc/touch-cancel.patch`: GPL-2.0-only, as labwc.
- `look/kvantum/`: GPL-3.0-or-later, derived from KvMojave and KvMojaveLight
  by Tsu Jan (Kvantum).
- `appmenu/x2lxqt/x2menubar.cpp` and `.h`: LGPL-2.1-or-later, as
  lxqt-qtplugin.
- `screenshots/*.jpg`: CC BY-SA 3.0, for the wallpaper in them ("butterfly" by
  stefonarch, LXQt Project).
- `fingerprint/crfpmoc-x2.patch`: the licence of libfprint (LGPL-2.1-or-later).
