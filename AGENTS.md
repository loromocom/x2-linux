# HP Chromebook x2 11 (google-coachz) — Nura v26.12, LXQt on labwc

Briefing for an AI coding agent working in this repository, whether on the
tablet itself or on another machine that reaches it over SSH.

Read first: `PLAN.md` (plan, backlog, Phase 7 status table) and the end of
`log.md` (what was done last and what is open). Keep appending to `log.md`:
commands run, output that mattered, decisions made.

## Ground rules (the owner's)
- Say what and why before installing packages or editing config on the
  tablet; back up any file before editing it.
- The owner types all passwords and passcodes. Never ask for, read or store
  them (this includes `~/.config/x2-lock/passcode` on the tablet).
- Never write to a disk or partition without showing `lsblk` or
  `diskutil list` and getting a yes.
- No firmware flags, write-protect changes or custom firmware.
- If a step fails twice, stop, report the exact error and propose options.
- Over SSH you are the account `agent` (`ssh -i ~/.ssh/x2 agent@<tablet>`),
  not the owner's `user`. Without root it cannot read `/home/user`, record,
  or start a network connection of its own; that is intended. Three switches
  in the settings window are the owner's: remote access (the SSH service),
  passwordless sudo for `agent` (`/etc/sudoers.d/99-x2-setup`), and the
  microphone. Never write, restore or work around any of them; if you cannot
  log in or `sudo -n` fails, say so and ask the owner.
- With sudo you are root and nothing is closed, so the limits are these rules.
  The tablet is in daily use and holds personal data. In `/home/user`, touch
  only what the task needs: the desktop configuration this repository installs
  (`~/.config`, `~/.local`), `~/x2-setup`, `~/x2-linux`. Never read or list
  `Documents`, `Downloads`, `Desktop`, `Pictures`, `Videos`, `Music`,
  `Projects`, `Public`, browser profiles and caches (`~/.mozilla`,
  `~/.cache`), `~/.ssh`, `~/.claude*`, shell history, mail or chat data; no
  `grep -r`, `find` or `du` across `/home/user` or `/` that would walk into
  them. Never read saved network passwords
  (`/etc/NetworkManager/system-connections`).
- To act as the owner's account (desktop configuration, `x2-settings show`):
  `sudo -u user -H …`. A whole replay of `setup-lxqt.sh` or
  `setup-hardware.sh` is run by the owner as `user`, who types the password.
- Your working folder on the tablet is `/home/agent/x2-setup` (staging,
  backups). The repository is exchanged through its git remote, not through a
  shared folder; `/home/user/x2-linux` is the owner's copy.
- The microphone is the owner's switch too. While
  `/etc/udev/rules.d/72-x2-mic-off.rules` exists, never record and never undo
  it, as root either. Never record at all without the owner asking for it.
- wiki.nura.eco blocks automated fetches; do not work around it. Saved pages
  are in this folder on the Mac as HTML (kept out of the repository); ask the
  owner to save any other page needed.
- Never commit `snapshots/` or anything holding secrets. The repository is
  public: no names, home paths, network or hardware addresses, disk IDs, key
  fingerprints or network names in `log.md` or anywhere else; write
  `<tablet>`, `<router>`, `<home network>` instead.
- `log.md` is the public technical record (rule set 20 Dec 2026): what was
  changed on the tablet or in the repository and why, commands and output that
  mattered, findings, test results, decisions, open items. Leave out:
  - the owner as a person: what they forgot, could not recall or could not
    find, slips, tiredness, where or how they use the tablet;
  - help that changed nothing on the tablet or in the repository: reminders,
    explanations, how-to answers, looking something up for the owner;
  - the owner's own devices by brand or model, unless it matters technically
    ("a Bluetooth mouse");
  - quotes of the owner, except a decision in a few words;
  - routine snapshots and refreshes of the rescue card: their record is
    `snapshots/record.md`, outside the repository. What one shows that matters
    to others (a fault, a changed script) stays in the log;
  - the owner's other machines and accounts, and how this repository is kept
    private or published: the rules and files that result are the record
    (explaining why something was removed can give away what it hides).
  A problem that came from how something was used is written as the system's
  behaviour ("pairing in blueman does not trust a device"), never as the
  owner's error. When unsure, leave it out or ask.
- Commits carry the repository's own identity (in this repository's git
  config: the hosting account's GitHub no-reply address) and UTC times:
  `TZ=UTC git commit …`, and no co-author line (no `Co-Authored-By`
  trailer naming an AI agent). Commit and push only when the owner asks.

## Working with the tablet
- Every change made on the tablet also goes into `setup-hardware.sh` (system
  side) or `setup-lxqt.sh` (desktop side), so a fresh install can replay it.
- Helpers the scripts install: `/usr/local/bin/x2-*`, `/usr/local/sbin/x2-*`,
  systemd units `x2-*.service`.
- Over SSH: do not start desktop programs in the owner's session; the owner
  tests on the device. An open SSH connection blocks suspend, so sleep and lid
  tests need the connection closed.
- Touch, pen, rotation, lid and keyboard-cover behaviour can only be checked
  by the owner's hands; ask for one clear test at a time.
- Never read files under `/sys/kernel/debug/dri` while the desktop is running:
  a root `grep` across them on 16 Dec caused a GPU fault that killed labwc and
  the whole session.
- Never read a `registers` file of a memory-mapped block under
  `/sys/kernel/debug/regmap` (clock controllers and the like): a `grep` over
  the main clock controller's on 18 Dec hung the tablet at once. The PMIC ones
  (`0-00`, `0-01`, `0-04`, `0-05`) are safe.
- Tablet settings (`x2-settings`) acts on the real tablet from whichever
  desktop shows its window, a headless test desktop included: never click or
  type in that window in a test (stray clicks reached the Brightness slider on
  23 Dec). To photograph a tab, start it with `X2_SETTINGS_TAB=<name>`.
- Pictures in `screenshots/`: when `sh screenshots/take.sh check` says they are
  out of date (run it before every commit), install the change on the tablet,
  then `X2_HOST=agent@<tablet> sh screenshots/take.sh`, look at each changed
  picture and commit them with the change. Never by hand, never from the owner's
  desktop. A new visible part of the desktop gets a line in `desk.sh`.
- Battery figures (draw, capacity) go to `battery/README.md` with their date and
  how they were measured; `log.md` keeps what was changed and why. Never the
  days of real use, in text or in a picture: `battery/example.log` is made up.
- BusyBox userland: `pgrep -c` is unsupported, `command -v a b` prints only
  the first, and `top` counts page cache as used memory (use `free -m`).

## Open items
See the Phase 7 status table and the Backlog in `PLAN.md`.
