# App menus in a title bar button — design

16 Dec 2026. Status: approved and built.

**Changed after the first use (owner's decision, 16 Dec):** the program's menus
sit on their own three-line button next to the application icon. The icon
keeps labwc's standard window menu, and the dropdown has no `Window ▸` entry;
a program without menus shows one line, "(No menus)". Where the text below
says otherwise, this paragraph wins.

## Intent

The screen is wider than tall, so every horizontal strip costs. A Qt window
today spends two strips on chrome: labwc's title bar and the program's menu
row. Move the menus into a button in the title bar, so the menu row goes away
in every Qt window, maximised or not.

## Goals

- QTerminal and PCManFM-Qt (and other Qt 6 programs) show no menu row.
- A tap on the button at the left of the title bar opens the program's menus
  as a nested dropdown: `File ▸`, `Edit ▸` …, then `Window ▸` (minimise,
  maximise, close and labwc's other window actions).
- Disabled items look disabled; tick-box items show their state; hidden items
  are left out.
- Programs keep their LXQt look (icons, colours, fonts, file dialogs).
- One switch turns it all off again; windows opened afterwards have their
  menu rows back.
- Everything is replayed by `setup-hardware.sh` / `setup-lxqt.sh`.

## Non-goals

- A global top bar; menus drawn in place of the title.
- Firefox and GTK programs (Firefox has its own menu button). Their button
  shows only `Window ▸`.
- Hiding the title bar of maximised windows (it now holds the menu button).
- Taskbar changes (next task).

## Anti-goals

- A Qt program left with no reachable menu (for example because the helper is
  not running when the menu is opened).
- A noticeable resident memory cost.

## Approaches considered

1. **Global top bar, macOS style.** Needs compositor support labwc lacks and a
   panel plugin LXQt lacks. Dropped: days of work, fragile.
2. **Hide the menu rows per program** (☰ button in PCManFM-Qt, right-click
   toggle in QTerminal). Cheap, but each program is different and QTerminal's
   menu is awkward to reach by touch.
3. **Switch the compositor to KWin**, which has this button built in.
   Dropped: rotation, touch mapping, gestures and locking are built on labwc.
4. **Menu button on labwc's title bar, filled from the program's D-Bus menu.**
   Chosen by the owner. Uses the same program-side mechanism as KDE.

## What the trial showed (see `log.md`, 16 Dec 15:55)

- With a process owning `com.canonical.AppMenu.Registrar` on the session bus,
  a QTerminal on Qt's built-in theme drops its menu row and exports the whole
  menu at `/MenuBar/<n>` on its own bus connection (`com.canonical.dbusmenu`).
  It does not call the registrar.
- LXQt's theme plugin (`lxqt-qtplugin` 2.4.0) lacks this hand-over, so with the
  normal theme nothing happens.
- Not yet tried: triggering an item; matching the focused window to its
  program.

## Design

Three parts.

**1. Patched `lxqt-qtplugin`.** One addition: `createPlatformMenuBar()` returns
Qt's `QDBusMenuBar` when the registrar name is on the bus, as Qt's built-in
themes do. Built on the tablet from the distribution's own package recipe plus
the patch, installed as a local package and held against upgrades. The patch
and the build steps live in this repository; build-only packages are removed
afterwards.

**2. Helper `x2-appmenu`.**
- *Name holder:* a small always-running process that owns the registrar name
  and answers its three methods. Started with the session, as a user unit.
  Stopping it is the off switch.
- *Menu builder* (run by labwc each time the menu opens): finds the focused
  window's program, finds that program's `/MenuBar/<n>` on the bus, calls
  `AboutToShow` and `GetLayout`, and prints labwc menu XML. Each item runs
  `x2-appmenu click …`, which sends the `clicked` event. Always appends
  `Window ▸`. On any failure it prints `Window ▸` alone.

**3. labwc.** In `rc.xml`, a tap or click on the title bar's left button opens
the builder's menu instead of the plain window menu. Menu sizes follow the
existing `x2-dark` theme, sized for fingers.

## Left to the builder (my calls unless the owner objects)

- Language of the name holder: whatever stays under about 5 MB resident
  (a few lines of C with sd-bus if Python does not).
- How the focused window is found (`wlrctl` or `lswt`, one small package).
- How two windows of one program are told apart. PCManFM-Qt runs all its
  windows in one process, so this may be imperfect; report what was achieved.
- Whether `QDBusMenuBar` can be used from the plugin as packaged; if not, stop
  and report before trying anything larger.

## Checks by the owner

One at a time: menu row gone in a new QTerminal and file manager window with
the normal look; each top-level menu opens by finger; an item acts (New Tab);
a tick-box item shows and changes state; Firefox shows `Window ▸` only; with
the helper stopped, a new window has its menu row again.
