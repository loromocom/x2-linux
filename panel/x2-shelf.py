#!/usr/bin/env python3
"""x2-shelf.py: make the LXQt panel a shelf. Run by setup-lxqt.sh (step 8g)
with the panel stopped, because the panel rewrites panel.conf itself.

- Theme ~/.local/share/lxqt/themes/x2-dark: a copy of the packaged "Leech"
  theme with the panel part of lxqt-panel.qss rewritten: the greys of the
  labwc title bars, flat buttons, a wider menu button, a line under running
  programs (bright under the one in front), the same mark on the desktop
  switcher for the desktop in view. The icons at the right end (tray, removable
  media, volume, keyboard button, quick panel) have room between them for a
  finger: 37 pixels from one to the next at 26-pixel icons, where the theme has
  29. Quick launch has 45, which took too much of the bar there (owner, 30 Dec).
  Colours with transparency must be written rgba(r, g, b, a): Qt style
  sheets read #ffffff20 as #AARRGGBB, which is opaque yellow.
- panel.conf [taskbar]: icons only, 44 wide, grouped by program.
- panel.conf [panel1]: hidable=false (no auto-hide), where nothing is chosen yet;
  a button for the on-screen keyboard, seen in tablet mode only (x2-osk), and one
  for the quick panel (quick/README.md; not with X2_QUICK=0).
- lxqt.conf: theme=x2-dark.
"""
import os, re, shutil
home = os.path.expanduser("~")
src = "/usr/share/lxqt/themes/Leech"
dst = home + "/.local/share/lxqt/themes/x2-dark"
if not os.path.exists(dst):
    shutil.copytree(src, dst)       # the other parts (notifications, ...) stay Leech's
q = open(src + "/lxqt-panel.qss").read()
a = q.index("/* Panel */"); b = q.index("/* Tooltips */")
c = q.index("/* Start Menus */"); d = q.index("/* Menu theming */")
panel = '''/* Panel: same greys as the labwc title bars (themerc-override). */
LXQtPanel, LXQtPanel #BackgroundWidget {
    color: #e1e6e6;
    background: #232323;
}
LXQtPanel[position="Top"] #BackgroundWidget { border-bottom: 1px solid #3c3c3c; }
LXQtPanel[position="Bottom"] #BackgroundWidget { border-top: 1px solid #3c3c3c; }
LXQtPanel[position="Left"] #BackgroundWidget { border-left: 1px solid #3c3c3c; }
LXQtPanel[position="Right"] #BackgroundWidget { border-right: 1px solid #3c3c3c; }

Plugin, Plugin > QToolButton, Plugin > QWidget > QToolButton,
Plugin > QWidget > QToolButton > QWidget > QToolButton {
    color: #e1e6e6;
    background: transparent;
    margin: 0px;
    padding: 0px;
    border: 0px solid transparent;
}

'''
shelf = '''/* Start menu button: as wide as a shelf icon, not a sliver. */
#MainMenu,
#FancyMenu {
    color: #e1e6e6;
    background: transparent;
    border: none;
    border-radius: 6px;
    margin: 3px 4px 3px 4px;
    padding: 0px 8px;
    min-width: 30px;
    qproperty-icon: url(assets/menus/mainmenu.svg);
}
#MainMenu:hover, #FancyMenu:hover { background: rgba(255, 255, 255, 32); }
#MainMenu:pressed, #FancyMenu:pressed { background: rgba(255, 255, 255, 53); }

#QuickLaunchPlaceHolder {
    color: #808080;
    background: transparent;
    padding: 2px;
    margin: 2px;
}

/* Shelf: quick launch and running programs look alike; a line under a
   button marks a running program, brighter for the one in front. The icons at
   the right are the same with half the room at their sides. (#Custom: a "custom
   command", so the keyboard button and the quick panel's. The panel names each
   part after its kind; #CustomButton, the name in its source, is gone by then.) */
#QuickLaunch QToolButton,
#TaskBar QToolButton,
#DesktopSwitch QToolButton,
#StatusNotifier QToolButton,
#LXQtMount, #Volume, #Custom {
    color: #e1e6e6;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 6px;
    margin: 3px 2px 2px 2px;
    padding: 2px 6px;
}
#StatusNotifier QToolButton,
#LXQtMount, #Volume, #Custom {
    margin: 3px 1px 2px 1px;
    padding: 2px 3px;
}
#TaskBar QToolButton { border-bottom: 2px solid #707070; }

#QuickLaunch QToolButton:hover,
#TaskBar QToolButton:hover,
#DesktopSwitch QToolButton:hover,
#StatusNotifier QToolButton:hover,
#LXQtMount:hover, #Volume:hover, #Custom:hover { background: rgba(255, 255, 255, 32); }

#QuickLaunch QToolButton:pressed,
#StatusNotifier QToolButton:pressed,
#LXQtMount:pressed, #Volume:pressed, #Custom:pressed { background: rgba(255, 255, 255, 53); }

#TaskBar QToolButton:on,
#TaskBar QToolButton:pressed,
#TaskBar QToolButton:on:pressed {
    background: rgba(255, 255, 255, 38);
    border-bottom: 2px solid #e1e6e6;
}

/* The desktop switcher: the desktop in view, marked as the program in front. */
#DesktopSwitch QToolButton:on {
    background: rgba(255, 255, 255, 38);
    border-bottom: 2px solid #e1e6e6;
}

#TaskBar QToolButton[urgent="true"],
#DesktopSwitch QToolButton[urgent="true"] {
    background: #c0392b;
    border-bottom: 2px solid #ffffff;
}

#ShowDesktop { padding: 2px; }

'''
head = "/*\n    x2-dark: the Leech theme with a flat panel (shelf), written by setup-lxqt.sh.\n*/\n\n"
rest = q[d:]
# The clock's hover: the same grey as the buttons, not Leech's blue gradient.
e = rest.index("#WorldClock:hover {"); f = rest.index("#WorldClockContent {")
rest = rest[:e] + """#WorldClock:hover {
    color: #e1e6e6;
    background: rgba(255, 255, 255, 32);
    border: none;
    border-radius: 6px;
}

""" + rest[f:]
# Leech's own rule for the tray's icons, without room at their sides, comes later in
# the file and would win over the one above.
rest = re.sub(r"#StatusNotifierPlugin QToolButton \{[^}]*\}\n?", "", rest)
open(dst + "/lxqt-panel.qss", "w").write(head + panel + q[b:c] + shelf + rest)

def getkey(path, section, key):
    if not os.path.exists(path):
        return None
    insec = False
    for line in open(path).read().split("\n"):
        if line.startswith("["):
            insec = (line == "[%s]" % section)
        elif insec and line.startswith(key + "="):
            return line[len(key) + 1:]
    return None

def setkey(path, section, key, value):
    # On a fresh system neither file is there before the first login. A file with
    # only these keys is enough: LXQt takes the others from /etc/xdg/lxqt.
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").close()
    L = open(path).read().split("\n"); out = []; insec = False; done = False
    for line in L:
        if line.startswith("["):
            if insec and not done: out.append("%s=%s" % (key, value)); done = True
            insec = (line == "[%s]" % section)
        if insec and line.startswith(key + "="):
            line = "%s=%s" % (key, value); done = True
        out.append(line)
    if not done:
        if not insec: out.append("[%s]" % section)
        out.append("%s=%s" % (key, value))
    open(path, "w").write("\n".join(out))
p = home + "/.config/lxqt/panel.conf"
for path in (p, home + "/.config/lxqt/lxqt.conf"):
    if os.path.exists(path) and not os.path.exists(path + ".x2-before-shelf"):
        shutil.copy2(path, path + ".x2-before-shelf")
for k, v in (("buttonStyle", "Icon"), ("buttonWidth", "44"), ("groupingEnabled", "true"),
             ("iconByClass", "true"), ("showGroupOnHover", "false")):
    setkey(p, "taskbar", k, v)
# Auto-hide is off (owner, 25 Dec 2026; it was on here since 16 Dec). To switch
# it on: "Configure Panel". The panel then leaves a thin line at the bottom and
# windows get its height. It comes back when the pointer touches the bottom edge
# or, by finger, on a swipe up from that edge (x2-gestures and our panel build).
# Since 28 Dec 2026 only where nothing is chosen yet: a later run of this script
# leaves it as it was set there.
if getkey(p, "panel1", "hidable") is None:
    setkey(p, "panel1", "hidable", "false")
# A button for the on-screen keyboard, for programs that never ask for it: the
# panel's own "custom command", fed by x2-osk (setup-lxqt.sh), which gives it an
# icon in tablet mode only. outputFormat 1 is an icon; the command goes on running
# and writes a line at every change.
plugins = getkey(p, "panel1", "plugins")
for path in ("/etc/xdg/lxqt/panel.conf", "/usr/share/lxqt/panel.conf"):
    plugins = plugins or getkey(path, "panel1", "plugins")
plugins = [x.strip() for x in (plugins or "").split(",") if x.strip()]
if not plugins:
    print("   no list of the panel's parts found: no keyboard button")
else:
    if "x2keyboard" not in plugins:
        right = [plugins.index(x) for x in ("statusnotifier", "tray", "mount", "volume", "worldclock")
                 if x in plugins]
        plugins.insert(min(right, default=len(plugins)), "x2keyboard")
        setkey(p, "panel1", "plugins", ", ".join(plugins))
    for k, v in (("type", "customcommand"), ("alignment", "Right"),
                 ("command", "/usr/local/bin/x2-osk button"), ("runWithBash", "false"),
                 ("outputFormat", "1"), ("continuousOutput", "true"),
                 ("repeat", "true"), ("repeatTimer", "30"),
                 ("click", "/usr/local/bin/x2-osk toggle"), ("tooltip", "On-screen keyboard")):
        setkey(p, "x2keyboard", k, v)
    # The button of the quick panel, right of the volume: a "custom command" with a
    # picture of its own and nothing to run for it, so nothing of it is in memory.
    # Once it is there it stays where it is moved to. (runWithBash is on if it is not
    # named: a needless start, of a program that a fresh system may not have.)
    if os.environ.get("X2_QUICK", "1") != "0":
        if "x2quick" not in plugins:
            plugins.insert(plugins.index("volume") + 1 if "volume" in plugins else len(plugins), "x2quick")
            setkey(p, "panel1", "plugins", ", ".join(plugins))
        for k, v in (("type", "customcommand"), ("alignment", "Right"), ("command", ""),
                     ("runWithBash", "false"), ("repeat", "false"), ("icon", "view-media-equalizer"), ("text", ""),
                     ("click", "/usr/local/bin/x2-quick"), ("tooltip", "Quick panel")):
            setkey(p, "x2quick", k, v)
setkey(home + "/.config/lxqt/lxqt.conf", "General", "theme", "x2-dark")
print("ok")