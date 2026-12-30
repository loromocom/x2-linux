# Quick panel

A button beside the volume icon opens a small panel above the bar: sliders for
brightness and volume, nine tiles that switch on and off, and a line with the charge,
Lock, Sleep and Settings. A tap switches; a tile held for half a second (or a right
click) opens its page in Tablet settings; a tap beside the panel, the button again, Esc
or a swipe in from a side closes it. Nothing of it runs while it is closed.

Remote access and passwordless sudo are not in it, on purpose: one stray tap would open
the tablet to others. They stay in Tablet settings.

| File | Purpose |
| --- | --- |
| `x2-quick.c` | The window: C, GTK 4, gtk4-layer-shell. It knows nothing of how a switch works. |
| `x2-quick-lines.h` | Reads the lines from its child; `test-x2-quick.c` is the test for it. |
| `build-x2-quick.sh` | Builds and installs it. The build packages are taken off again. |
| `stand-in.py` | Takes the child's place in tests and pictures: made-up states, nothing is switched. |
| `test_x2_quick.py` | The window in a hidden desktop on the tablet: taps, holding, sliders, closing, time to open. |

The switches are those of Tablet settings: the window starts `x2-settings panel` (the
part "the quick panel" in `settings/x2-settings`, tests in
`settings/test_x2_settings_panel.py`). It is installed for that once more as
`/usr/local/libexec/x2-quick-child`: at a start of `/usr/local/bin/x2-settings` the notice
"Opening Tablet settings…" would come up (`launch-notify/`). A changed `x2-settings` has to
be put in both places. The button is a part of lxqt-panel
(`panel/x2-shelf.py`). `x2-gestures` knows the panel by its program's name
(`setup-hardware.sh`, step 9): a held finger in it is left to the tile, and a swipe from
a side closes it.

Installed by `setup-lxqt.sh`, step 8n; `X2_QUICK=0` leaves it out. A later run builds it
again when its source has changed (`install/built.sh`), or with `X2_QUICK_REBUILD=1`.
To take it out: the comment at that step.

## The window

It covers the whole screen, the bar too, and is seen through but for the panel at the
bottom right. That way a tap beside the panel comes to it, closes it and reaches nothing
else, with any window manager. Its surface is called `x2-quick`; a surface called
"launcher" would be dimmed around by our labwc (`labwc/dim-outside.patch`), which the
owner did not want here.

Its words have the system's font size, as in the bar and in Tablet settings, and the
pictures go with them: 20 pixels in the tiles and beside the sliders, 16 in the bottom
line (`TILE_ICON` and the two after it). The size of the tiles and buttons is set apart
from that, for fingers. The pictures are outlines from the package
`adwaita-icon-theme`; without it the words stand alone.

## The lines between the two programs

One line for each message, plain text. A line that cannot be read is passed over.

| From the child | Meaning |
| --- | --- |
| `tile ID on\|off WORD` | state and word of a tile (`tile awake on 58 min`) |
| `slider brightness\|volume VALUE MIN MAX` | a slider's place |
| `mute on\|off` | the speaker |
| `battery WORDS` | the charge line (`79%, 11 h`) |
| `close` | the window is to close (sharing without a password: Tablet settings opens) |

| To the child | Meaning |
| --- | --- |
| `set ID on\|off` | a tile was tapped; the last wish wins |
| `slide brightness\|volume VALUE` | a slider was moved |
| `mute on\|off` | the speaker was tapped |
| `hold ID` | a tile was held: open its tab |
| `press battery\|lock\|sleep\|settings` | the bottom line |

The end of the input tells the child that the window has gone. It then finishes a switch
that is still at work (the microphone's takes 1 s, sharing's up to 12 s) and ends. Until
the child has spoken the tiles are pale; if it dies they stay as they were. The panel
closes as usual in both cases.

While the panel is open the child reads brightness and volume four times a second and the
rest every 5 s. That is why a panel left open closes by itself after two minutes without
a touch.

## Time to open

From the start of the program to its first frame, the middle one of ten starts, measured
on the tablet on 29 Dec 2026 with `test_x2_quick.py speed` (hidden desktop, tablet in use
otherwise). The limit set before the work began was 400 ms.

| | First frame |
| --- | --- |
| Plain GTK window with these tiles | 374 to 449 ms |
| + pictures drawn as outlines, not loaded as icons; own styles, GTK's own style sheet left out | 292 ms |
| + GTK told not to load the graphics driver (`GDK_DISABLE`) | 203 to 246 ms |
| + the window as large as the screen, to hear a tap beside the panel | 266 to 271 ms |

The figures of one row differ by some 40 ms from one run to the next; the last two rows
were measured by turns, twice. The states come at about the same time (230 ms with the
stand-in, 304 ms with the real child). The first of the ten, in a desktop that has just started, took 0.6 to 0.9 s. The
same window in Python took 0.56 s, and 1.1 s the first time.

It is drawn by the processor (`GSK_RENDERER=cairo`, set by the program itself), as Tablet
settings is: GTK's OpenGL crashed in the driver on this tablet. Open, it takes
about 30 MB of memory (PSS), without the child; 11 of them are the picture of a whole
screen. Closed, nothing.

## Tests

    cc -std=c11 -Wall -Wextra -Werror -o /tmp/t quick/test-x2-quick.c && /tmp/t     # any machine
    python3 -m unittest settings/test_x2_settings_panel.py                  # any machine
    python3 -m unittest panel/test_x2_shelf.py                              # any machine
    python3 -B quick/test_x2_quick.py [taps | closing | child | speed | looks FOLDER]   # on the tablet

The real child switches the real tablet from a hidden desktop too: tests that tap use the
stand-in (`X2_QUICK_HELPER`), and the microphone is never switched in a test.
