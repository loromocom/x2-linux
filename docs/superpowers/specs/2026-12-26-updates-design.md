# Updates in Tablet settings — design

Date: 26 Dec 2026. Status: approved by the owner 26 Dec ("the design looks
good"); "Our patches after an update" was added after that, from the owner's question.
Nothing is built.

## Intent

System updates should be safe to install from the tablet itself. GNOME Software says
only that "system updates" are available, and it knows nothing of the parts this
repository adds: an update can leave them behind without a word. Tablet settings gets
an Updates section that shows what would change, says what that means for this tablet,
installs it, and checks the result.

It cannot promise that nothing breaks: a faulty package still gets through. It catches
the ways that are known, and keeps what is needed to go back after a kernel update.

## Goals

- The list before anything is installed: each package with its old and new version, and
  in plain words what needs attention.
- An installation that a closed window or a crashed program cannot interrupt.
- A check afterwards, with one clear result: done, restart needed, or what failed.
- No hibernation between a rewritten start-up image and the restart.
- One place for system updates. GNOME Software stays for finding and installing programs.

## Non-goals

- Release upgrades (June and December): a supervised job of their own.
- Automatic installation.
- Undoing an ordinary package update. Alpine's repositories offer the newest version
  only; the way back is the snapshot.
- Choosing single packages: an Alpine release is meant to be updated as a whole.
- Firmware.

## Anti-goals (a failure even if it works)

- A tablet that does not start, with no copy of the start-up image that did.
- Rewriting the kernel partition without having said so.
- "Everything is fine" when a check was skipped or failed.
- A process that stays running to watch for updates.

## What is known (26 Dec 2026)

- **Software** talks to `apk-polkit-server`, which runs as root and lets the owner's
  account update without a password. The app crashed eight times from 16 to 18 Dec and
  the service once (18 Dec); none recorded since.
- **Two different lists.** Software's list had 16 packages where `apk upgrade` had 14. It
  equals `apk upgrade --available`, which also replaces packages whose version is no
  longer in any repository: `xkeyboard-config` and its translations, 99992.48 (Nura's
  own build) to 2.49 (Alpine's).
- **Start-up image.** `postmarketos-mkinitfs` has a trigger on a list of folders
  (`/lib/apk/db/triggers`). A package with files in one of them rebuilds the image and
  rewrites the kernel partition. The downloaded packages' file lists show beforehand
  whether that will happen (done by hand for the 14 packages of 26 Dec: no match, and
  the partition was indeed not touched).
- **Kernel update:** the camera modules fit one kernel only; `x2-camera` then leaves them
  out until `camera/build-x2-camera.sh` has run after the restart (2 min 39 s on the
  tablet, with the download).
- **Hibernation:** arm64 refuses an image made by another kernel, so the session would be
  lost (from the kernel's source, not tried here). `x2-setting hibernate` does not check
  for it, and hibernation by itself (`x2-battery-log`) starts it with
  `--check-inhibitors=no`.
- **labwc:** the launcher takes the packaged one when the versions differ. **Panel:** no
  such guard; ours stays in use whatever the package does. **Fingerprint:** `fprintd`
  loads our `libfprint` from `/usr/local/lib`, whatever the package does.
- Sizes: `vmlinuz.kpart` 32 MB, `initramfs` 16 MB, `vmlinuz` 15 MB, the kernel's modules
  27 MB; 40 GB free on the disk.

## Approaches

1. **A helper of our own around `apk upgrade`, shown in Tablet settings** (picked by the
   owner). Knows our own parts, and the same steps work from a terminal. It has to be kept
   up as the parts change.
2. **Keep Software, and add apk commit hooks** (`/etc/apk/commit_hooks.d`) for the checks.
   Covers every route, but the list stays hidden, and a hook has no good way to tell or ask
   anything.
3. **The terminal only, with a list of steps in `PLAN.md`.** Nothing to build; it depends
   on every step being remembered each time.

## What the owner sees

In the Help tab, under the System row. The window has six tabs in one narrow row, and a
seventh would crowd it.

    Updates
    ┌──────────────────────────────────────────────────────────┐
    │ System updates                                           │
    │ 14 available, no restart needed. Checked today  [Check]  │
    ├──────────────────────────────────────────────────────────┤
    │ What would change                                     ▾  │
    │   busybox                   1.38.0-r9 → 1.38.0-r13       │
    │   linux-postmarketos-…      6.18.54 → 6.18.60            │
    │   Kernel: restart afterwards, then rebuild the cameras   │
    ├──────────────────────────────────────────────────────────┤
    │ Install updates                               [Install]  │
    ├──────────────────────────────────────────────────────────┤
    │ Last update                                              │
    │ 26 Dec, 14 packages, all checks passed            [Log]  │
    └──────────────────────────────────────────────────────────┘

- **Install** asks once, naming what is special about this update: "This replaces the
  kernel and rewrites the kernel partition (/dev/mmcblk1p1). Restart afterwards." Then the
  desktop asks for the password.
- While it runs, the first row says what it is doing. The window can be closed.
- Afterwards the first row says "Done", "Restart to finish" (with a Restart button), or
  names what failed.
- After a kernel update and the restart, a row "Cameras: built for the old kernel
  [Rebuild]" is there until they are rebuilt. It opens a terminal, because the build
  script asks for the password itself.

## How it works

**`/usr/local/sbin/x2-update`** (new, `settings/x2-update`), a Python program with fixed
words only (`install` also takes the checksum of the list that was shown):

| Word | Does |
| --- | --- |
| `check` | Fetches the package lists, simulates the upgrade, writes the result to `/var/lib/x2-update/` |
| `install` | The steps below, in a transient systemd unit of its own |
| `status` | Prints the state; needs no root |

`check` goes through `x2-setting` (no password). `install` goes through `pkexec` with a
policy like `x2.sudoless.policy`: with the password, at the tablet's own screen only.

**Before installing.** Any failure stops here with nothing changed:

1. On the charger, or battery at 30% or more. At least 1 GB free on `/`, 100 MB on `/boot`.
2. The simulation again: it must equal the list that was shown. If it differs, or would
   remove a package, it stops and shows the new list.
3. All packages are downloaded first, and their files compared with the start-up image's
   trigger folders.
4. If the image will be rebuilt: the present `vmlinuz.kpart`, `initramfs`, `vmlinuz` and
   `/lib/modules/<release>` are copied to `/var/lib/x2-update/before/` and read back. One
   copy is kept, of an image that has started successfully.

**Installing:** `apk upgrade`, output to a log, with sleep, the lid switch and shutdown held
off by an inhibitor lock. To be tested with the lid. Never with `--network=no` and
`--available`: together they planned the removal of 258 packages (simulated, 26 Dec).

**Afterwards:**

- The kernel partition equals `/boot/vmlinuz.kpart`, and our hooks
  are named in the log of the rebuild.
- No failed units, and the services that ran before run again.
- `lxqt-panel` changed version: our build is put aside, the packaged one starts at the next
  login, and the result says that ours has to be built again.
- `labwc`, `libfprint`, `fprintd` or `libdbusmenu-lxqt` changed: the result says what to
  rebuild or test, as `PLAN.md` has it.
- New `*.apk-new` files are listed.

**Our patches after an update.** Nothing is rebuilt by itself, and nothing decides by itself
that a patch is no longer needed: a fix made upstream can look quite different from ours, so
"the patch still applies" does not prove that it is needed, nor "it does not apply" that it
is not. What `x2-update` does is say that the question is open:

- A list, `settings/x2-patches`, one line for each patch: package, version it was made for,
  what is lost without it, how to see on the tablet whether it is still needed.
- When a package on the list changes version, the result shows its lines: "labwc is now
  0.20.4. Until ours is built again: no night light, …". For labwc the packaged version runs
  from the next login, so the tests show what upstream has fixed.
- Then, patch by patch, with the new version's source: fixed upstream, drop it; not fixed,
  carry it over. The build script takes one version only (`VER`) and stops at any other, so
  an old patch cannot end up on new source unnoticed.
- labwc on 26 Dec: 0.20.3 is still the newest release, and the main branch's `touch.c` has no
  handler for a cancelled touch. The night light patch is for this tablet's display and is
  not expected upstream: while it is wanted, there is a build of our own, with fewer patches
  if some are fixed.

**Hibernation** is refused while `/boot/vmlinuz.kpart` is newer than the present start. This
also covers an upgrade from a terminal. The check stands in `systemd-hibernate.service`
itself, so every route meets it; `x2-setting hibernate` says why. Hibernation by itself
must go back to sleep when refused, never stay awake on a low battery.

**Going back after a kernel that does not start:** start from the rescue card, then put the
copy back by hand, with `lsblk` shown first. The steps go into `PLAN.md`; no button.

**Software:** `allow-updates` off (`setup-lxqt.sh`): by its own description this hides the
updates panel and stops the prompts. To be tested: installing programs must still work.

**Reminder:** with that switch off nothing says that updates are there. A weekly systemd
timer runs `check` and shows one notification if there are any. Nothing runs in between.

## Calls made here, for the owner to correct

- Installing asks for the password. Software does not today.
- Plain `apk upgrade`, not `--available`. If Nura's mirror were incomplete for a moment,
  `--available` could swap NetworkManager, polkit or D-Bus for Alpine's builds. Packages
  that are no longer in any repository are listed on their own line, and changed only by
  hand.
- The Help tab, not a tab of its own.
- A weekly reminder.

## Tests

- In the test desktop: the rows, with made-up results (`X2_SETTINGS_TEST=updates`), never
  clicked, since the window acts on the real tablet.
- On the tablet without installing: `check`; every reason to stop, with made-up values; the
  recognition of a kernel update from a made-up package list.
- The hibernation block with a touched copy of the file, before it is relied on.
- By the owner: one ordinary update from the window; the lid closed during one; the first
  kernel update, with the rescue card in the slot (its start: passed 26 Dec).

## Files

`settings/x2-update`, `settings/x2.update.policy`, `settings/x2-patches` (new); `settings/x2-settings`,
`settings/x2-setting`, `setup-lxqt.sh` (step 8j), `setup-hardware.sh` (steps 3, 17 and 20;
the last also keeps `camera/` on the tablet for the Rebuild button), `PLAN.md`,
`screenshots/desk.sh` (the Help tab), `README.md`.
