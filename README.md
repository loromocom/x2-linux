# HP Chromebook x2 11 on Nura (postmarketOS) with LXQt on labwc

Notes and scripts for running Nura v26.12 on an HP Chromebook x2 11
(`google-coachz`, `google-trogdor` port): installed to internal storage with
disk encryption, tuned for battery life and tablet use.

## What is here

| File | Purpose |
| --- | --- |
| `PLAN.md` | The plan, phase by phase, with ground rules, backlog and current status. |
| `log.md` | Running log: commands, results, decisions, what failed and why. |
| `setup-hardware.sh` | System side: packages, trackpad fix, charge cap, lid and tablet-mode service, power saving. Run on the tablet. |
| `setup-lxqt.sh` | Desktop side: LXQt on labwc session, display mode, keys, brightness, rotation, on-screen keyboard, lock screen. Run on the tablet as the normal user. |
| `snapshot-tablet.sh` | Run on the Mac: copies the tablet's files into `snapshots/` with a checksum. |
| `AGENTS.md`, `CLAUDE.md` | Briefing and ground rules for an AI coding agent; `CLAUDE.md` just points at `AGENTS.md`. |

## Rebuilding from scratch

1. Follow `PLAN.md` phases 0 to 3 to boot the tablet from a USB stick, and
   phase 6 to install to internal storage.
2. On the tablet, as the normal user with sudo:
   `sh setup-hardware.sh`, then `sh setup-lxqt.sh`, then reboot.
3. Optional: `x2-lock set` to choose the touch passcode.

Both scripts are safe to run again; they back up files before changing them.

## Not in this repository

- **Install image** (560 MB), a public download:
  `https://images.nura.eco/bpo/v26.12/google-trogdor/console/20261213-0641/20261213-0641-nura-v26.12-console-google-trogdor.img.xz`
  SHA-256 `83a97e59232643eccf063b446905bd6fd3d4595a675ed6ae8a34f303c30c9e26`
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
- `fingerprint/crfpmoc-x2.patch`: the licence of libfprint (LGPL-2.1-or-later).
