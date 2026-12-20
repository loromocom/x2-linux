# App Menus in a Title Bar Button — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Qt programs on the tablet lose their menu row; a tap on the left title bar button opens their menus as a nested labwc dropdown.

**Architecture:** A copy of LXQt's Qt theme plugin, built under its own name (`x2lxqt`) with the D-Bus menu hand-over added, makes Qt programs export their menus when `com.canonical.AppMenu.Registrar` is on the session bus. `dbus-test-tool` holds that name (no new resident code). A Python script, run by labwc as a pipe menu, reads the focused program's menu over D-Bus and prints labwc menu XML; the same script sends the click.

**Tech Stack:** labwc 0.20.3 (`rc.xml`, `menu.xml`, pipe menus), Qt 6.12.1 private API (`QDBusMenuBar`), lxqt-qtplugin 2.4.0 source, CMake, Python 3.14 with `gi` (Gio), `lswt`, `dbus-test-tool`, systemd user units.

**Spec:** `docs/superpowers/specs/2026-12-16-titlebar-app-menu-design.md`

## Global Constraints

- Read `AGENTS.md` first. Say what and why before installing packages or editing config on the tablet; back up every file before editing it.
- Tablet: `ssh -i ~/.ssh/x2 user@<tablet>`. Session bus over SSH: `export XDG_RUNTIME_DIR=/run/user/$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus`.
- Anything left running after an SSH command must be started with `systemd-run --user --unit=… --collect`; `nohup … &` dies with the connection. `pgrep -f` matches its own shell; check with `systemctl --user is-active`.
- Do not start desktop programs in the owner's session. Every on-screen check is the owner's, one clear test at a time.
- A step that fails twice: stop, report the exact error, propose options.
- Every change on the tablet also goes into `setup-lxqt.sh` (new step `8e`) so a fresh install replays it.
- Append commands, results and decisions to `log.md` as you go. Commit only when the owner asks.
- Deviation from the spec, to be confirmed by the owner: the plugin is installed as a separate file under its own name instead of a held, rebuilt `lxqt-qtplugin` package. An `apk upgrade` then cannot overwrite it, and if it stops loading the programs fall back to the stock `lxqt` theme with their menu rows.
- Not in scope: Firefox, GTK programs, a top bar, hiding title bars, the taskbar.

## Review Focus

1. Two windows of one program (two QTerminals; two PCManFM-Qt windows in one process): the menu and the click must go to the window whose button was tapped. Task 4.
2. A submenu the program fills only when opened (QTerminal "New Tab From Preset"): it must not show empty. Task 2, test `test_empty_submenu_becomes_pipemenu`.
3. Labels with `&`, `<`, `"` or mnemonic underscores: valid XML, underscores removed. Task 2, test `test_label_cleanup`.
4. No program menu found (Firefox, a program started before the name holder, the program quit): the dropdown still opens and holds `Window ▸`. Task 2, test `test_no_menu_gives_window_only`; Task 3 owner check with Firefox.
5. The `x2lxqt` plugin cannot load (after a Qt upgrade): programs start with the stock look and their own menu rows, not Qt's bare theme. Task 1, step 6.

## Files

- Create `appmenu/x2lxqt.patch` — the change to lxqt-qtplugin 2.4.0.
- Create `appmenu/build-x2lxqt.sh` — fetches the source, applies the patch, builds, installs the one `.so`. Run on the tablet.
- Create `appmenu/x2-appmenu` — Python; menu builder and click sender.
- Create `appmenu/test_x2_appmenu.py` — unit tests, run on the Mac.
- Modify `setup-lxqt.sh` — package list (step 1), session launcher (step 2), `rc.xml` and `menu.xml` templates (step 8), new step `8e`.
- Modify `PLAN.md` (Phase 7 table), `log.md`.

---

### Task 1: Theme plugin `x2lxqt`

**Files:** Create `appmenu/x2lxqt.patch`, `appmenu/build-x2lxqt.sh`. On the tablet: `/usr/lib/qt6/plugins/platformthemes/libqtx2lxqt.so`.

**Interfaces:**
- Produces: a Qt platform theme with key `x2lxqt`. With `QT_QPA_PLATFORMTHEME=x2lxqt` and the registrar name on the bus at program start, the program exports `com.canonical.dbusmenu` at `/MenuBar/<n>` on its session bus connection and shows no menu row. Without the name: identical to `lxqt`.

- [ ] **Step 1: Tell the owner and install build packages.** `sudo apk add -t .x2lxqt-build build-base cmake samurai qt6-qtbase-dev qt6-qtbase-private-dev lxqt-build-tools libfm-qt-dev libdbusmenu-lxqt-dev` (plus whatever the upstream `CMakeLists.txt` asks for). The `-t` name lets step 7 remove them in one go.

- [ ] **Step 2: Write `appmenu/build-x2lxqt.sh`.** Downloads `lxqt-qtplugin-2.4.0.tar.xz` from the LXQt GitHub release into a build directory under `~/.cache/x2lxqt`, checks it against a SHA-256 written in the script, applies `x2lxqt.patch`, configures with CMake/Ninja, builds, and installs only the plugin library with `sudo install -m755`. No `make install`.

- [ ] **Step 3: Write `appmenu/x2lxqt.patch`.** Three changes to the upstream source:
  - `LXQtPlatformTheme::createPlatformMenuBar() const` — returns `new QDBusMenuBar()` (`<private/qdbusmenubar_p.h>`) when `QDBusConnection::sessionBus().interface()->isServiceRegistered("com.canonical.AppMenu.Registrar")`, checked once per process; otherwise `nullptr`.
  - Plugin key in the plugin's JSON metadata and the `create()` key comparison: `x2lxqt`.
  - Library output name: `qtx2lxqt`.
  If `QDBusMenuBar` does not link from the plugin (not exported by `libQt6Gui`), stop and report; do not copy Qt sources.

- [ ] **Step 4: Build on the tablet.** `scp` the two files, run the script. Expected: `/usr/lib/qt6/plugins/platformthemes/libqtx2lxqt.so` exists; `strings` on it shows `com.canonical.AppMenu.Registrar` and `x2lxqt`; `libqtlxqt.so` is untouched (same size and date as before: 200064 bytes, 8 Dec).

- [ ] **Step 5: Owner's test.** Start the name holder for the test: `systemd-run --user --unit=x2-appmenu-name --collect dbus-test-tool black-hole --session --name=com.canonical.AppMenu.Registrar`; confirm `busctl --user list | grep AppMenu`. Ask the owner to run `QT_QPA_PLATFORMTHEME=x2lxqt qterminal` and report: menu row gone, icons/colours/fonts as usual. Then confirm over SSH that the process maps `libqtx2lxqt.so` and has a `/MenuBar/<n>` object (`busctl --user tree <conn>`).

- [ ] **Step 6: Fallback check (Review Focus 5).** Ask the owner to run `QT_QPA_PLATFORMTHEME='nosuch:lxqt' qterminal`. Expected: normal LXQt look, menu row present (`libqtlxqt.so` in `/proc/<pid>/maps`). If Qt does not accept the list form, record that in `log.md` and in step `8e` as a comment naming the symptom (bare look after a Qt upgrade) and the fix (re-run `build-x2lxqt.sh`).

- [ ] **Step 7: Remove the build packages.** `sudo apk del .x2lxqt-build`. Check the plugin still loads: `ldd` on it shows no missing library.

### Task 2: `x2-appmenu` menu builder and click sender

**Files:** Create `appmenu/x2-appmenu`, `appmenu/test_x2_appmenu.py`. On the tablet: `/usr/local/bin/x2-appmenu`.

**Interfaces:**
- Consumes: `/MenuBar/<n>` objects from Task 1.
- Produces, command line:
  - `x2-appmenu menu` — prints an `<openbox_pipe_menu>` for the focused window.
  - `x2-appmenu menu --conn CONN --path PATH --id N` — prints the children of one submenu (used for lazily filled submenus).
  - `x2-appmenu click CONN PATH ID` — sends `Event(ID, "clicked", <variant 0>, 0)`.
- Produces, pure functions (no `gi` import at module top, so the tests run on the Mac):
  - `clean_label(s: str) -> str`
  - `to_xml(root: tuple, conn: str, path: str) -> str` — `root` is a dbusmenu layout node `(id, props: dict, children: list)`.
  - `window_menu_xml() -> str`

- [ ] **Step 1: Write the failing tests** in `appmenu/test_x2_appmenu.py` (load the script with `importlib.machinery.SourceFileLoader`; run with `python3 -m unittest appmenu/test_x2_appmenu.py`):

```python
def test_label_cleanup(self):
    self.assertEqual(clean_label("_New Tab"), "New Tab")
    self.assertEqual(clean_label("Paste Clip_board"), "Paste Clipboard")
    self.assertEqual(clean_label("a__b"), "a_b")
    self.assertIn('label="Find &amp; &lt;Replace&gt; &quot;x&quot;"',
                  to_xml((0, {}, [(7, {"label": 'Find & <Replace> "x"'}, [])]), ":1.5", "/MenuBar/1"))

def test_item_runs_click(self):
    xml = to_xml((0, {}, [(48, {"label": "Copy"}, [])]), ":1.5", "/MenuBar/1")
    self.assertIn('command="x2-appmenu click :1.5 /MenuBar/1 48"', xml)

def test_hidden_separator_disabled_toggle(self):
    kids = [(1, {"label": "Hidden", "visible": False}, []),
            (2, {"type": "separator"}, []),
            (3, {"label": "Next Tab", "enabled": False}, []),
            (4, {"label": "Show Tab Bar", "toggle-type": "checkmark", "toggle-state": 1}, []),
            (5, {"label": "Fullscreen", "toggle-type": "checkmark", "toggle-state": 0}, []),
            (6, {"label": "Left", "toggle-type": "radio", "toggle-state": 1}, [])]
    xml = to_xml((0, {}, kids), ":1.5", "/MenuBar/1")
    self.assertNotIn("Hidden", xml)
    self.assertIn("<separator", xml)
    self.assertIn('label="(Next Tab)"', xml)
    self.assertNotIn("click :1.5 /MenuBar/1 3", xml)      # disabled: no action
    self.assertIn('label="☑ Show Tab Bar"', xml)
    self.assertIn('label="☐ Fullscreen"', xml)
    self.assertIn('label="◉ Left"', xml)

def test_submenu_nests(self):
    root = (0, {}, [(3, {"label": "Edit", "children-display": "submenu"}, [(48, {"label": "Copy"}, [])])])
    xml = to_xml(root, ":1.5", "/MenuBar/1")
    self.assertRegex(xml, r'<menu id="x2am-3" label="Edit">\s*<item label="Copy">')

def test_empty_submenu_becomes_pipemenu(self):
    root = (0, {}, [(9, {"label": "Presets", "children-display": "submenu"}, [])])
    self.assertIn('execute="x2-appmenu menu --conn :1.5 --path /MenuBar/1 --id 9"',
                  to_xml(root, ":1.5", "/MenuBar/1"))

def test_no_menu_gives_window_only(self):
    xml = to_xml(None, "", "")
    self.assertIn("<openbox_pipe_menu>", xml)
    self.assertIn('label="Window"', xml)
    self.assertEqual(xml.count("x2-appmenu click"), 0)

def test_output_is_wellformed(self):
    import xml.dom.minidom
    xml.dom.minidom.parseString(to_xml(SAMPLE_QTERMINAL, ":1.52", "/MenuBar/2"))
```

`SAMPLE_QTERMINAL`: the QTerminal layout from `log.md` (16 Dec 15:55), typed in as a literal with its five top-level menus.

- [ ] **Step 2: Run them; expect failures** (`No such file` / `ImportError`).

- [ ] **Step 3: Implement the pure functions.** `to_xml` always ends with the `Window` submenu from `window_menu_xml()` (labwc actions `Iconify`, `ToggleMaximize`, `ToggleFullscreen`, `ToggleAlwaysOnTop`, `Close`), after a separator when program menus precede it. Shortcuts are not shown. Menu ids are `x2am-<dbusmenu id>`.

- [ ] **Step 4: Run the tests; expect all pass.**

- [ ] **Step 5: Implement the D-Bus side** (imports `gi` inside the functions):
  - Focused program: `lswt -j`, the toplevel whose state is activated → its `app-id`.
  - Candidates: every unique bus name whose process (`GetConnectionUnixProcessID`, `/proc/<pid>/comm` and the basename of `/proc/<pid>/exe`) matches the app-id, and which has children under `/MenuBar`.
  - Several candidates: take the highest `<n>` of the newest connection. (Task 4 replaces this rule.)
  - Before `GetLayout(0, -1, [])`, call `AboutToShow` on each top-level id. With `--id N`: `AboutToShow(N)`, then `GetLayout(N, -1, [])`.
  - Any exception or a 1-second D-Bus timeout: print `to_xml(None, "", "")`. Never exit non-zero from `menu`.
  - `click` errors are ignored (the program may have quit).

- [ ] **Step 6: Install and test read-only on the tablet.** Tell the owner; `sudo apk add lswt py3-gobject3`; `sudo install -m755 x2-appmenu /usr/local/bin/`. With the owner's `x2lxqt` QTerminal from Task 1 focused, run `x2-appmenu menu` over SSH. Expected: well-formed XML (`python3 -c 'import sys,xml.dom.minidom as m; m.parse(sys.stdin)'`) holding Session, Actions, Edit, View, Help, Window. `time x2-appmenu menu`: under 0.3 s; if slower, report the figure and go on.

- [ ] **Step 7: Click test, with the owner watching.** Ask first, then run `x2-appmenu click <conn> <path> <id of "New Tab">`. Expected (owner): a new tab appears in that QTerminal.

### Task 3: Wire it into the session

**Files:** Modify `setup-lxqt.sh` (steps 1, 2, 8, new 8e). On the tablet: `~/.config/labwc/rc.xml`, `~/.config/labwc/menu.xml`, `/usr/local/bin/startlxqt-labwc`, `~/.config/systemd/user/x2-appmenu-name.service`.

**Interfaces:**
- Consumes: theme key `x2lxqt` (Task 1); `x2-appmenu menu` (Task 2).
- Produces: user unit `x2-appmenu-name.service` (the off switch: `systemctl --user disable --now x2-appmenu-name`); labwc menu id `x2-appmenu`.

- [ ] **Step 1: Name holder unit.** `~/.config/systemd/user/x2-appmenu-name.service`: `ExecStart=/usr/bin/dbus-test-tool black-hole --session --name=com.canonical.AppMenu.Registrar`, `Restart=on-failure`, `WantedBy=default.target`. Stop the transient unit from Task 1, then `systemctl --user enable --now`. Check `busctl --user list | grep AppMenu` and its memory (`systemctl --user status`): expect well under 5 MB; record the figure.

- [ ] **Step 2: labwc menu and binding.** Back up `rc.xml` and `menu.xml` (`.x2-before-appmenu`). In `menu.xml` add `<menu id="x2-appmenu" label="" execute="x2-appmenu menu" />`. In `rc.xml`, inside `<mouse>` after `<default />`, bind left `Click` in contexts `Icon` and `WindowMenu` to `<action name="ShowMenu" menu="x2-appmenu" />`. Validate both files with an XML parser before `labwc --reconfigure`.

- [ ] **Step 3: Owner's test of the dropdown** (the `x2lxqt` QTerminal from Task 1 still open): tap the title bar's left button. Expected: Session ▸ … Help ▸, Window ▸; submenus open by finger; New Tab works; View ▸ shows ☑/☐ and the state flips after a tap and reopening; Window ▸ Minimise acts on that window.
  - If the dropdown is empty or does not open: labwc does not run a pipe menu given directly to `ShowMenu`. Change `x2-appmenu` to a static menu holding one pipe-menu entry `Menu ▸` plus the window actions, and retest.
  - If Window ▸ actions hit the wrong window or none: reference labwc's built-in `client-menu` instead and retest.

- [ ] **Step 4: Make it the default theme.** Back up `/usr/local/bin/startlxqt-labwc`; set `QT_QPA_PLATFORMTHEME` to `x2lxqt:lxqt` if Task 1 step 6 showed the list form works, else `x2lxqt`. Leave `QT_PLATFORM_PLUGIN=lxqt`. Takes effect at the next login.

- [ ] **Step 5: `setup-lxqt.sh`.** Step 1: add `lswt py3-gobject3`. Step 2 and step 8 templates: equal to the installed files. New step `8e` (skippable with `X2_APPMENU=0`): runs `appmenu/build-x2lxqt.sh` including installing and removing the build packages, installs `x2-appmenu`, writes and enables the unit. Check: `sh -n setup-lxqt.sh`; `diff` each template against the installed file.

- [ ] **Step 6: Owner's checks after a logout and login**, one at a time: (a) new QTerminal: no menu row, usual look; (b) file manager: the same, and its menus work from the button; (c) Firefox: button shows Window ▸ only; (d) `systemctl --user stop x2-appmenu-name`, new QTerminal has its menu row; start the unit again.

- [ ] **Step 7: Records.** `log.md` entry with results and memory figures; a Phase 7 row in `PLAN.md`; `free -m` before and after for the record.

### Task 4: The right window when a program has several

**Files:** Modify `appmenu/x2lxqt.patch`, `appmenu/x2-appmenu`, `appmenu/test_x2_appmenu.py`.

**Interfaces:**
- Produces (plugin): for each menu bar, an object at `/X2AppMenu/<n>` (same `<n>` as `/MenuBar/<n>`), interface `eco.x2.AppMenu`, read-only property `LastActive` (type `x`: milliseconds since the epoch when the menu bar's window last became active, 0 if never).
- Produces (script): `pick(candidates: list[tuple[str, str, int]]) -> tuple[str, str]` — from `(conn, path, last_active)` returns the `(conn, path)` with the greatest `last_active`; ties and all-zero fall back to the Task 2 rule.

- [ ] **Step 1: Failing test.**

```python
def test_pick_most_recently_active(self):
    c = [(":1.5", "/MenuBar/1", 1000), (":1.9", "/MenuBar/1", 3000), (":1.5", "/MenuBar/2", 2000)]
    self.assertEqual(pick(c), (":1.9", "/MenuBar/1"))
def test_pick_all_zero_uses_newest(self):
    c = [(":1.5", "/MenuBar/1", 0), (":1.9", "/MenuBar/1", 0)]
    self.assertEqual(pick(c), (":1.9", "/MenuBar/1"))
```

- [ ] **Step 2: Run; expect `NameError: pick`.** **Step 3: Implement `pick` and use it** in the candidate search (read `LastActive` with `org.freedesktop.DBus.Properties.Get`; a missing object counts as 0). **Step 4: Tests pass.**

- [ ] **Step 5: Plugin.** In the patch, a `QDBusMenuBar` subclass overriding `handleReparent(QWindow *)`: calls the base, then tracks that window's `activeChanged` and exports the object above. Rebuild with `build-x2lxqt.sh` (build packages in, out again).

- [ ] **Step 6: Owner's test after a logout and login:** two QTerminal windows; from each one's button choose Session ▸ New Tab; the tab must appear in the window that was tapped, three times alternating. The same with two file manager windows and View ▸ a tick item. Record the result in `log.md`; if PCManFM-Qt still goes wrong, report exactly how.
