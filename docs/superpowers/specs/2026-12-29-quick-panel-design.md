# Quick panel — design

Date: 29 Dec 2026. Status: approved by the owner 29 Dec, built and installed the same day
(`quick/README.md`). What changed since is marked in the text.

## Intent

The switches used most often are in Tablet settings, a window of six tabs that takes 2 to
3 s to open. A phone or a Mac has them one tap away. The owner asked for the same: a
button in the panel, and quick on/off tiles and sliders behind it.

## Goals

- One tap opens it, one tap switches, a tap beside it closes it. Finger, pen and mouse.
- On the screen within about 0.3 s of the tap. The owner notices waits of that size
  (log.md, 17 Dec: launcher and power menu).
- Few words, in letters no smaller than the rows' text of Tablet settings (the owner on
  the battery graph, 29 Dec: "too wordy with small text on 11" screen").
- Nothing in memory while it is closed (decided by the owner).

## Non-goals

- Lists of networks or Bluetooth devices: holding a tile opens the page that has them.
- Choosing which tiles there are. Notifications. A swipe that opens it (may come later).
- Replacing the tray icons: they stay.

## Anti-goals

- Remote access and passwordless sudo in it: one stray tap would open the tablet to others.
- A second copy of the code behind the switches.
- A tile that shows "on" when the thing is not on.

## What it shows

At the bottom right, above the panel, about 400 wide. The rest of the screen stays as it is
(the owner, 29 Dec, after the first test; the launcher and the window switcher go on dimming).

    +------------------------------------------+
    |  (sun)      ------------o-----------     |
    |  (speaker)  -------o----------------     |
    |                                          |
    |  [  Wi-Fi  ]  [Bluetooth ] [Microphone]  |
    |  [ Night   ]  [  Dark    ] [   Sun    ]  |
    |  [Rotation ]  [  Awake   ] [ Sharing  ]  |
    |                                          |
    |  79%, 11 h          Lock  Sleep  Settings|
    +------------------------------------------+

**Tiles:** a picture over one word, about 120 by 76. On: filled in blue. Off: grey. At
work: pale, until the thing has answered. What is missing or fails reads "off"; a tap
tries again (that is how the night light is brought back today).

| Tile | Switches (ID in `x2-settings`) | Held: opens the tab |
| --- | --- | --- |
| Wi-Fi | `wifi` | Devices |
| Bluetooth | `bluetooth` | Devices |
| Microphone | `mic` | Devices |
| Night | night light, `night` | Screen |
| Dark | dark look, `dark` | Screen |
| Sun | sun mode, `sun` | Screen |
| Rotation | the lock, `rotation`: blue means locked; the picture is a lock | Screen |
| Awake | no idle sleep for an hour, `awake`; while on, its word is the time left: "58 min" | Power |
| Sharing | screen sharing, `vnc` | Setup |

- A tap switches, and the panel stays open. The tile changes at once and is pale while at
  work; if it did not work, the tile goes back.
- A switch begun is finished even if the panel is closed meanwhile (the microphone takes
  1 s, sharing up to 12 s). A failure after that comes as a notification.
- Held for half a second, or a right click: Tablet settings opens at that tab, and the
  panel closes.
- Sharing without a password set: opens Tablet settings at Setup, where one is set.

**Sliders:** brightness, up to the same limit as in Tablet settings (higher in sun mode),
never fully dark; volume, 0 to 100%. A tap on the speaker mutes and unmutes; moving the
slider unmutes. If the keys change either one while the panel is open, the slider follows.

**Bottom line:** the charge, and the hours it lasts in use (from `battery/`; left out on
the charger and while there is too little to go by). A tap on it opens the tab Power.
Lock, Sleep and Settings are pictures with their word; each closes the panel. Sleep ends
"Awake" first, which could hold the sleep back; "Sleep now" in Tablet settings does the
same from then on. The power button stays as it is.

**Closing:** a tap or click beside it (which reaches nothing else), the button again, Esc,
a swipe in from a side, or turning the tablet. The button shows in both modes, beside the
volume icon. The on-screen keyboard goes away when the panel opens. A click on an
external display closes the panel too.

## Approaches

"A small program that a panel button starts, nothing in memory once closed" was picked by
the owner on 29 Dec, over a part built into the panel. How to write it was measured
afterwards, on the tablet, with nine tiles and two sliders:

1. **The window in C, the switches in `x2-settings`. Recommended.** About 0.3 s: opening
   the window took 0.2 s, and starting GTK from C should add less than 0.1 s (an estimate;
   there is no compiler on the tablet). The repository has small C programs already
   (`nightlight/`). More work, and GTK's development files are needed while it is built.
2. **All of it in Python,** as Tablet settings is. Least work, but 0.56 s, and 1.1 s the
   first time after a start: loading GTK into Python alone takes 0.3 s.
3. **Python that stays in memory, hidden.** At once, for some 50 MB all the time. Against
   the owner's decision.

The first step of the build is this window with made-up tiles. Measured: from the start of
the program to its first frame, tiles pale or not, the middle one of ten starts; the first
start after a restart is reported beside it. The states follow within 0.2 s more. Over
0.4 s the work stops and the owner hears the figure.

## How it works

- **`x2-quick`** (C, GTK 4, `gtk4-layer-shell`): the window. It knows nothing of how a
  switch works.
- **`x2-settings panel`** (Python, without GTK): started by `x2-quick` at the same moment
  as a child. It writes one line for each tile and slider (ID, state, word) and again when
  one changes; it reads lines such as `set wifi on` and `set brightness 600`. It uses the
  rows and functions that are there, plus two new ones for the volume. It ends with the
  window, or as soon as a switch still at work is done. So there is one copy of the code, and a tap does not have to start Python.
- The window appears at once with pale tiles if the states are not there yet. Slow states
  (Wi-Fi 54 ms, Bluetooth 28 ms) are read side by side.
- **The tap beside it:** the window covers the whole screen and is seen through but for the
  panel itself, so the tap reaches it and nothing else. It costs about 25 ms at the start.
  (Until the first test it called itself "launcher", and our labwc dimmed the screen and
  closed it at the tap, `labwc/dim-outside.patch`.) On another screen a click takes the
  keyboard focus away, and that closes it.
- **`x2-gestures`** knows the launcher by its program's name; `x2-quick` is put beside it
  (`setup-hardware.sh`, step 9). Otherwise a held finger would also send its right click to
  what lies underneath, and a swipe from a side would go to the window there.
- **Holding a tile while Tablet settings is open:** a second start only brings its window
  to the front today. It will also go to the tab asked for.
- **The tile "Dark"** restarts lxqt-panel, which started `x2-quick`: it has to be started
  so that it outlives that, and stay above the new panel. Checked in the first step.
- **The button** is a second "custom command" of lxqt-panel, as the keyboard button is
  (`panel/x2-shelf.py`). A second start while it is open closes it.
- While it is open, brightness and volume are read four times a second, the rest every
  5 s.

## In the repository

`quick/`: `x2-quick.c`, its build script, tests, `README.md`. The word `panel` in
`settings/x2-settings` with tests beside the present ones. Installed by `setup-lxqt.sh`,
with a switch to leave it out, as the other parts have. New on the tablet:
`gtk4-layer-shell` (137 KiB). A picture of it, dark and light, in `screenshots/`, where the
number of pictures and the list of folders in `take.sh` and `desk.sh` change with it.

## Constraints

- Drawn by the processor (`GSK_RENDERER=cairo`), as Tablet settings: GTK's OpenGL crashed.
- Every switch acts on the real tablet, from a test desktop too. Tests and pictures use a
  stand-in for `x2-settings panel`, chosen by an environment variable.
- The microphone is the owner's switch: the tile is worked by the owner's hand only, never
  in a test.
- Dark and light follow the desktop, and the tile "Dark" changes the open panel too.

## Settled while writing (the owner can strike any of them)

1. Words of the tiles: Night, Dark, Sun, Rotation, Awake, Sharing, to stay short and large.
2. A tap on a tile leaves the panel open; Lock, Sleep and Settings close it.
3. The surroundings are dimmed, as with the launcher. (Struck by the owner, 29 Dec.)
4. The brightness slider stops at the lowest lit step.

After a second reader compared the design with the code: Sleep ends "Awake"; a switch begun
is finished, so the Python part can outlive the window by some seconds; no tile is ever
dead; how the 0.4 s are measured; the changes to `x2-gestures` and to Tablet settings.

## Left to the builder

Exact sizes and spacing, pictures, the form of the lines between the two programs, how the
hours are worked out without holding up the window.

## Tests

- `x2-settings panel`: states, changes, a switch that fails, a slow one, damaged input,
  the end of the window; with stand-ins, on any machine.
- `x2-quick` in the hidden desktop with a stand-in: both looks, upright and across, tap,
  hold, tap beside it, Esc, a second start; time from start to first frame, ten times;
  nothing left running afterwards.
- The owner's: speed by feel, each tile by finger, the sliders by finger and pen, hold,
  tap beside it, both modes.
