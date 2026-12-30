# Quick panel — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A button in the panel opens, within about 0.3 s, nine tiles and two sliders for the tablet's most used switches; nothing is in memory while it is closed.

**Architecture:** `x2-quick` (C, GTK 4, `gtk4-layer-shell`) is only the window: it shows the lines that its child writes and sends lines for what is tapped. The child, `x2-settings panel` (Python without GTK), reads and works the switches with the functions Tablet settings has already. labwc dims the surroundings and closes the panel at a tap beside it, because the surface calls itself "launcher".

**Tech Stack:** C11, GTK 4.24, gtk4-layer-shell 1.3, Python 3 (standard library), BusyBox sh, `unittest`; build packages on the tablet only while building.

**Spec:** `docs/superpowers/specs/2026-12-29-quick-panel-design.md`

## Global Constraints

- Read `AGENTS.md` first. Before installing packages or replacing a file on the tablet, tell the owner what and why **in a message, before doing it**; back up to `/home/agent/x2-setup/backup/<date>-quick-panel`.
- **Commit only when the owner asks.** A task ends with its tests passing and the changes in the working tree.
- Every switch acts on the real tablet, from the hidden desktop too: tests and pictures run `x2-quick` with `X2_QUICK_HELPER=<stand-in>`, never with the real child. The microphone, remote access and passwordless sudo are never switched in a test.
- Not in the panel: remote access, passwordless sudo.
- Words of the tiles, exactly: Wi-Fi, Bluetooth, Microphone, Night, Dark, Sun, Rotation, Awake (while on: "58 min"), Sharing. No text smaller than the default font size.
- Drawn by cairo (`GSK_RENDERER=cairo`, set by the program itself unless set). No libadwaita in `x2-quick`: it costs 0.2 s.
- Gate: from the start of the program to its first frame, the middle one of ten starts: 0.4 s or less, or the work stops and the owner hears the figure.
- Nothing left running 1 s after closing, except a switch still at work (at most about 15 s).
- Public repository: no names, addresses, network names or home paths, in pictures too.

## Review Focus

1. The child dies, is missing or writes nonsense: the window stays usable, tiles stay as they were, Esc and a tap beside it still close it. Task 1, `test_damaged_lines`; Task 2, `test_child_that_dies`.
2. A tile tapped again while it is at work (Wi-Fi off, on, off): the last wish wins, and the tile ends at what the thing really is. Task 3, `test_last_wish_wins`.
3. The panel closed with a switch at work, the microphone above all: it is finished, sound is back. Task 3, `test_a_switch_is_finished_after_the_window`.
4. A slider dragged fast: not one `pactl` for every pixel, and the end position arrives. Task 3, `test_slider_keeps_up`.
5. Opened twice in quick succession, or the button tapped while it closes: never two panels, never a stuck lock file after a crash. Task 2, `test_second_start_closes`, `test_start_after_a_crash`.

## Files

| File | Responsibility |
| --- | --- |
| `quick/x2-quick.c` (new) | The window: layout, look, taps, holds, sliders, closing |
| `quick/x2-quick-lines.h` (new) | The lines between the two programs, parsed; no GTK |
| `quick/test-x2-quick.c`, `quick/test_x2_quick.py`, `quick/stand-in.py` (new) | Unit test of the lines; the window in the hidden desktop; a child that switches nothing and notes what it is told |
| `quick/build-x2-quick.sh`, `quick/README.md` (new) | Build and install; how it works, the lines |
| `settings/x2-settings` | `panel`, `tab NAME`, volume, "Sleep" ends "Awake" |
| `settings/test_x2_settings_panel.py` (new) | Tests of these |
| `setup-hardware.sh` (step 9), `gestures/test_x2_gestures_edges.py` | `x2-gestures` knows the panel |
| `setup-lxqt.sh` (new step 8n), `panel/x2-shelf.py` | Install; the button |
| `screenshots/ptr.py`, `desk.sh`, `take.sh`, `README.md`, `PLAN.md`, `log.md` | Hold and drag for tests; the picture; the record |

## The lines

One line each, words separated by one space, the last one may hold spaces.

| Child to window | |
| --- | --- |
| `tile ID on\|off WORD` | state and word of a tile; ends "at work" |
| `slider brightness\|volume VALUE MIN MAX` | |
| `mute on\|off` | |
| `battery WORDS` | "79%, 11 h"; "79%, charging" |
| `close` | something else opens; go away |

| Window to child | |
| --- | --- |
| `set ID on\|off` | a tile was tapped |
| `slide brightness\|volume VALUE` | |
| `mute on\|off` | |
| `hold ID` | open Tablet settings at its tab |
| `press battery\|lock\|sleep\|settings` | the bottom line |

The end of the child's input means: the window is gone.

---

### Task 1: The window, and how fast it is

**Files:** Create `quick/x2-quick.c`, `quick/x2-quick-lines.h`, `quick/test-x2-quick.c`, `quick/stand-in.py`, `quick/build-x2-quick.sh`, `quick/test_x2_quick.py`.

**Interfaces:** Produces:

```c
/* x2-quick-lines.h */
enum x2_what { X2_NOTHING, X2_TILE, X2_SLIDER, X2_MUTE, X2_BATTERY, X2_CLOSE };
struct x2_line { enum x2_what what; char id[16]; bool on; int value, min, max; char words[48]; };
struct x2_line x2_read_line(const char *line);   /* X2_NOTHING for anything damaged */
```

`x2-quick` environment: `X2_QUICK_HELPER` (a command, default `x2-settings panel`), `X2_QUICK_T0` (epoch seconds: prints `first frame N ms` and `states N ms` to stderr). `stand-in.py [--slow ID] [--die] [--log FILE]`: writes a full set of made-up lines, answers `set` with the new `tile` line, notes every line it gets.

- [ ] **Step 1: Test the lines.** `test-x2-quick.c`: `tile wifi on Wi-Fi`; `tile awake on 58 min` (words "58 min"); `slider volume 40 0 100`; `mute off`; `battery 79%, 11 h`; `close`. Damaged, each `X2_NOTHING`: empty, `tile`, `tile wifi maybe Wi-Fi`, `slider volume x 0 100`, `slider volume 40 100 0`, an ID of 40 letters, 300 letters without a space; words longer than 47 bytes are cut, not in the middle of a letter. Build with `-std=c11 -Wall -Wextra -Werror` (on the Mac too). Expected: does not compile, then passes.
- [ ] **Step 2: The window,** without input yet: layer overlay, namespace `launcher`, anchored bottom and right, exclusive zone -1, margin 8 right and `panelSize` + 8 below (`panelSize` from `~/.config/lxqt/panel.conf`, else 42), so that it does not jump while lxqt-panel restarts; keyboard mode exclusive. Two sliders, 3 by 3 tiles in the spec's order, bottom line. Own CSS for both looks, chosen by `org.gnome.desktop.interface color-scheme` and followed while open; blue `#3584e4`. It detaches first (fork, `setsid`), so that it outlives lxqt-panel. The child starts before `gtk_init`.
- [ ] **Step 3: `build-x2-quick.sh`:** on the model of `labwc/build-x2-labwc.sh`: `sudo apk add gtk4-layer-shell`; `apk add -t .x2-quick-build build-base gtk4.0-dev gtk4-layer-shell-dev`, taken off again by a trap however it ends; unit test; compile; install to `/usr/local/bin/x2-quick`. `X2QUICK_NO_INSTALL=1` leaves the program in `~/.cache/x2-quick/`.
- [ ] **Step 4: Tell the owner** that `gtk4-layer-shell` (137 KiB) stays and 103 build packages (about 600 MB) come and go. Then build on the tablet with `X2QUICK_NO_INSTALL=1` as `agent`. Expected: the unit test passes, `apk info | wc -l` before and after differs by one.
- [ ] **Step 5: The gate.** `test_x2_quick.py speed`: hidden desktop as `labwc/test_x2_outside.py` makes it, stand-in as child, ten starts. Expected: `first frame` 400 ms or less in the middle one, `states` within 200 ms after it. **Over it: stop, tell the owner.** The figure goes into `quick/README.md`.
- [ ] **Step 6: Look at it:** both looks, across and upright (886 by 1329), with states missing, all on, all off. Nothing cut off, no jump when lxqt-panel is stopped and started beside it, it stays above it.

### Task 2: Taps, holds, sliders, closing

**Files:** Modify `quick/x2-quick.c`, `quick/test_x2_quick.py`, `screenshots/ptr.py`.

**Interfaces:** `ptr.py hold X Y SECONDS`, `ptr.py drag X1 Y1 X2 Y2`, `ptr.py right X Y`. The window's positions for tests: with `X2_QUICK_T0` set it prints `at ID X Y` for the middle of every part.

- [ ] **Step 1: Tests in the hidden desktop** (each looks at the stand-in's notes and at whether the process is there):
  - `test_tap`: tile Wi-Fi, on: `set wifi off`, once; the panel stays. The bottom line: `press lock` and so on.
  - `test_hold`: 0.6 s on Night: `hold night`, and no `set`. `test_right_click`: the same.
  - `test_slider`: a drag over brightness ends with `slide brightness N`, N within 3% of the place; at the far left N is the slider's minimum, not 0.
  - `test_speaker`: a tap on it: `mute on`; a slide of the volume while muted: `mute off` first.
  - `test_at_work`: with `--slow wifi` the tile is pale until the line comes; a second tap sends the opposite wish.
  - `test_tap_beside`, `test_escape`, `test_second_start_closes`, `test_turned` (`wlr-randr --transform 90`): gone within 0.5 s, child too; the window underneath got no click.
  - `test_child_that_dies`: tiles stay, Esc closes. `test_close_line`: `close` from the child closes it.
  - `test_start_after_a_crash`: `kill -9`, then a start opens it.
- [ ] **Step 2: Run them.** Expected: all fail but `test_child_that_dies`.
- [ ] **Step 3: Implement.** Hold: `GtkGestureLongPress` at 0.5 s, which also stops the click. One instance: `flock` on `$XDG_RUNTIME_DIR/x2-quick.lock` with the process number in it; a second start sends SIGTERM and ends. Closing: `gtk_layer_set_respect_close`, Esc, SIGTERM, a change of the monitor's geometry, loss of the keyboard focus after it was there. On closing: hide, close the child's input, end without waiting for the child.
- [ ] **Step 4: Run them.** Expected: all pass, three times in a row.

### Task 3: `x2-settings panel`

**Files:** Modify `settings/x2-settings`. Create `settings/test_x2_settings_panel.py`.

**Interfaces:**
- Consumes: the lines above; `wifi_on`, `bt_on`, `night_on`, `sun`, `rotation_locked`, `awake_left`, `vnc_on`, `battery_use` and the rows' setters.
- Produces: `panel(lines, write)` (iterable of lines, function for one line), `volume() -> int`, `set_volume(int)`, `muted() -> bool`, `set_muted(bool)` (all `pactl`, `@DEFAULT_SINK@`), `sleep_now()`, `PANEL` = `((id, word, tab), …)` in the spec's order.

- [ ] **Step 1: Tests** with stand-ins for the getters and setters:
  - `test_all_states_come_first`: nine `tile` lines, two `slider`, `mute`, `battery`; read side by side (four getters of 0.2 s each take under 0.4 s together).
  - `test_order_and_words`: IDs and words of `PANEL` are those of the spec; every ID is a switch in `rows()`, every tab exists; `ssh` and `sudoless` are not there.
  - `test_set_reports_what_is`: a setter that does nothing: `set wifi on` ends with `tile wifi off Wi-Fi`.
  - `test_last_wish_wins`: `off`, `on`, `off` during a slow setter: the setter runs at most twice, the last time with off.
  - `test_slider_keeps_up`: 50 `slide volume` lines in 0.2 s: at most 10 calls, the last value among them. `test_slide_unmutes`.
  - `test_changes_from_elsewhere`: the brightness changes: a `slider` line within 0.4 s; Wi-Fi changes: within 6 s; nothing written while nothing changes.
  - `test_a_switch_is_finished_after_the_window`: input ends while the setter of `mic` runs: `panel` returns after it is done; if it failed, `notify` was called once.
  - `test_sharing_without_a_password`: opens the tab Setup, `close`, `set_vnc` not called.
  - `test_hold_and_press`: the right tab or program, then `close`. `test_sleep_ends_awake`: `set_awake(False)` before `systemctl suspend`, only if it was on.
  - `test_battery_words`: "79%, 11 h"; on the charger "79%, charging"; too little to go by: "79%".
  - `test_damaged_lines`: `set`, `set ssh on`, `slide volume x`, 10 kB without an end: ignored.
- [ ] **Step 2: Run them.** Expected: fail, `panel` is missing.
- [ ] **Step 3: Implement.** One worker thread for each ID, holding the last wish; output under a lock, a line only when it differs from the last for that ID. The on-screen keyboard is hidden at the start (`x2-osk hide`). `sleep` in `rows()` uses `sleep_now` too. Brightness runs from 3 (the lowest lit step) to `brightness_top()`.
- [ ] **Step 4: Run them and the other tests of `settings/`.** Expected: all pass.

### Task 4: Tablet settings opens at a tab, also when it is open

**Files:** Modify `settings/x2-settings`, `settings/test_x2_settings_panel.py`.

**Interfaces:** Produces `x2-settings tab NAME` (screen, power, lock, devices, setup, help).

- [ ] **Step 1: Test** `test_tab_word`: an unknown name ends with the usage; a known one calls `window(NAME)`. Expected: fails.
- [ ] **Step 2: Implement.** An action `tab` with a string on the application; a start that finds another instance activates the action there and brings the window to the front. `X2_SETTINGS_TAB` goes on working.
- [ ] **Step 3: In the hidden desktop:** open at Screen, then `x2-settings tab power`: one window, at Power (picture). No click in that window.

### Task 5: `x2-gestures` knows the panel

**Files:** Modify `setup-hardware.sh` (step 9), `gestures/test_x2_gestures_edges.py`.

**Interfaces:** Produces `quick_pids()` (programs called `x2-quick`, no minimum age).

- [ ] **Step 1: Tests:** a swipe in from a side ends the panel and sends no Back key; the switcher and four fingers end it first; a finger or pen held while it is open sends no right click; a tap while it is open is left alone (a tap on a tile does not end it); with only the launcher open everything is as before.
- [ ] **Step 2: Run.** Expected: fail. **Step 3: Implement** in `back()`, `make_room()`, `hand()` and where a hold fires. `tapped()` stays with the launcher only. **Step 4: Run** all of `gestures/`. Expected: pass.

### Task 6: On the tablet

**Files:** Modify `setup-lxqt.sh`, `panel/x2-shelf.py`, `screenshots/desk.sh`, `screenshots/take.sh`.

- [ ] **Step 1: The button:** `x2-shelf.py` adds a part `x2quick` (type `customcommand`, right of `volume`, `click` = `x2-quick`, icon `preferences-system-symbolic` or a better one after a look, tooltip "Quick panel"), only if it is not there. Test on a copy of a `panel.conf`: added once, a second run changes nothing, one without `volume` gets it at the end.
- [ ] **Step 2: Step 8k in `setup-lxqt.sh`** (skip with `X2_QUICK=0`): builds if `/usr/local/bin/x2-quick` is missing or `X2_QUICK_REBUILD=1`. Its comment says how to take it out again.
- [ ] **Step 3: Tell the owner what will be replaced,** then back up and install `x2-quick`, `x2-settings`, `x2-gestures` (restart) and the button (the panel restarts once).
- [ ] **Step 4: With the real child, reading only:** in the hidden desktop open it, compare every tile with `x2-settings show`, close it. Expected: equal; nothing running 1 s later; `states` within 500 ms of the start. If later: run the compiled file (`python3 …/x2-settings.pyc`), which saves 0.1 s.
- [ ] **Step 5: Picture `quick`** in `desk.sh` with the stand-in (16 pictures for each look, 32 in `take.sh`), `quick` in the list of folders; run `take.sh`; look at every changed picture.
- [ ] **Step 6: The owner's tests, one at a time:** the button, and does it feel quick; each tile by finger; both sliders by finger and by pen; hold a tile, with Tablet settings closed and open; a tap beside it, the button again, a swipe from a side; Dark with the panel open; tablet mode upright with the keyboard showing; Sleep while Awake is on; after a restart, the first opening.

### Task 7: The record

- [ ] `quick/README.md`: what it is, the lines, how to test it, the times measured. A row in `README.md` with the picture, the item in `PLAN.md`, the entry in `log.md`, the spec's status.
- [ ] `sh screenshots/take.sh check`; every test; the diff for private details. Then ask the owner about the commit.
