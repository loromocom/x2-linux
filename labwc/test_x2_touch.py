#!/usr/bin/python3
"""Test: fingers on the screen, from labwc to the programs. Runs on the tablet, as
any account, over SSH too; the desktop in use is not touched:
    LABWC=<program> python3 -B labwc/test_x2_touch.py [setup-lxqt.sh]

LABWC is a build with a touchscreen for tests, build/labwc-test-touch of
build-x2-labwc.sh with X2LABWC_TEST_TOUCH=1 (labwc/test-touch.patch); its fingers
come out of a pipe. The desktop is a hidden one, with labwc's rc.xml from
setup-lxqt.sh, the installed lxqt-panel and two windows that note what they hear.

  - A long press on a task in the panel, the right-click sent as x2-gestures does
    it, brings up the same menu as a click with the right button of a mouse
    (labwc/touch-focus.patch).
  - Four fingers are told to x2-gestures by the right word, once, and the window
    under them hears nothing (labwc/four-fingers.patch).
  - labwc tells x2-gestures what a finger or the pen came down on, also with the
    panel above the on-screen keyboard (squeekboard), and a long press on a task
    up there brings up its menu, also one in the list of windows over a button;
    lifting the finger afterwards does nothing (labwc/long-press.patch).
Takes about a minute. Exit status 1 if a check fails.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PTR = os.path.join(HERE, "..", "screenshots", "ptr.py")
SCREEN, SCALE, W, H = "HEADLESS-1", 1.625, 1329, 886
PLACE = {"one": (40, 60), "two": (720, 60)}     # 560 x 500 each
MIDDLE = {"one": (320, 360), "two": (1000, 360)}
BAR = 865                                       # the middle of the panel
PANEL_CONF = """[General]
__userfile__=true
[panel1]
hidable=%s
hide-on-overlap=true
reserve-space=true
show-delay=0
iconSize=26
lineCount=1
panelSize=42
plugins=taskbar
position=Bottom
screen-name=HEADLESS-1
width=100
width-percent=true
[taskbar]
buttonStyle=Icon
buttonWidth=44
groupingEnabled=true
showGroupOnHover=false
type=taskbar
"""


def heard_file(name):
    return os.environ["XDG_RUNTIME_DIR"] + "/heard-" + name


def window(name):
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    GLib.set_prgname("x2test-" + name)
    win = Gtk.Window(title=name)
    win.set_default_size(560, 500)
    area = Gtk.DrawingArea()
    mask = Gdk.EventMask
    area.add_events(mask.TOUCH_MASK | mask.BUTTON_PRESS_MASK | mask.BUTTON_RELEASE_MASK)

    def heard(_, event):
        kind = event.type.value_nick
        if kind != "touch-update":
            with open(heard_file(name), "a") as f:
                f.write(kind + "\n")
        return True

    for signal in "touch-event", "button-press-event", "button-release-event":
        area.connect(signal, heard)
    win.add(area)
    win.show_all()
    Gtk.main()


class Scene:
    failed = 0

    def check(self, what, ok, seen=""):
        self.failed += not ok
        print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "  [%s]" % (seen,) if not ok else ""), flush=True)

    def run(self, *cmd):
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout

    def fingers(self, *events):
        """("d", 0, x, y): finger 0 lands there. One frame."""
        out = ""
        for what, finger, *at in events:
            out += "%s %d" % (what, finger)
            if at:
                out += " %.5f %.5f" % (at[0] / W, at[1] / H)
            out += "\n"
        self.screen.write(out + "f\n")
        self.screen.flush()

    def tap(self, x, y):
        self.fingers(("d", 0, x, y))
        time.sleep(0.08)
        self.fingers(("u", 0))
        time.sleep(0.5)

    def right_click(self, x, y):
        """As x2-gestures does it: there, a nudge and back, the button"""
        self.mouse.move(x, y)
        time.sleep(0.03)
        self.mouse.move(x + 1, y)
        self.mouse.move(x, y)
        time.sleep(0.03)
        self.mouse.button(0x111, 1)
        time.sleep(0.03)
        self.mouse.button(0x111, 0)

    def menu(self, x, held, y=BAR):
        """The size of the menu that the panel puts up for a right-click there"""
        with open(self.log) as f:
            f.seek(0, 2)
            if held:
                self.fingers(("d", 0, x, y))
                time.sleep(0.7)
            self.right_click(x, y)
            time.sleep(0.4)
            if held:
                self.fingers(("u", 0))
            time.sleep(0.4)
            sizes = re.findall(r"xdg_positioner[#@]\d+\.set_size\((\d+), (\d+)\)", f.read())
        return sizes[-1] if sizes else None

    def close_menu(self):
        """By a click on the empty desktop, between the windows"""
        self.mouse.move(660, 300)
        time.sleep(0.05)
        self.mouse.button(0x110, 1)
        time.sleep(0.05)
        self.mouse.button(0x110, 0)
        time.sleep(0.4)

    def heard(self, name):
        try:
            with open(heard_file(name)) as f:
                return f.read().split()
        except OSError:
            return []

    def front(self):
        out = self.run("wlrctl", "toplevel", "list", "state:active")
        return next((n for n in PLACE if "x2test-" + n in out), out)

    def words(self, places=False):
        """What labwc told x2-gestures since the last time: the gestures, or what
        was pressed"""
        try:
            said = os.read(self.ctl, 4096).decode().split()
        except BlockingIOError:
            said = []
        return [w for w in said if w.startswith("on-") == places]

    def pen(self, x, y):
        for what in "pq":
            self.screen.write("%s 0 %.5f %.5f\n" % (what, x / W, y / H))
            self.screen.flush()
            time.sleep(0.08)
        time.sleep(0.2)

    def panel(self, hidable):
        with open(os.environ["HOME"] + "/.config/lxqt/panel.conf", "w") as f:
            f.write(PANEL_CONF % hidable)
        with open(self.log, "w") as log:
            return subprocess.Popen(["lxqt-panel"], stdout=log, stderr=log,
                                    env=dict(os.environ, WAYLAND_DEBUG="client"))

    def column(self, press):
        """What is pressed at x = 1100, from the bottom edge up: [[place, lowest y,
        highest y]]. No button of the panel is there, and no letter key matters."""
        self.words()
        found = []
        for y in range(H - 6, 400, -20):
            press(1100, y)
            said = self.words(places=True)
            if len(said) != 1:
                return "%s at %d" % (said, y)
            if found and found[-1][0] == said[0]:
                found[-1][2] = y
            else:
                found.append([said[0], y, y])
        return found

    def with_keyboard(self, want):
        """The panel as on the tablet: it hides itself, and has no room of its own"""
        self.run("busctl", "--user", "call", "sm.puri.OSK0", "/sm/puri/OSK0", "sm.puri.OSK0", "SetVisible", "b", "true")
        time.sleep(1.5)
        for name, press in ("finger", self.tap), ("pen", self.pen):
            found = self.column(press)
            self.check("the %s is on the keyboard, on the panel above it, on neither" % name,
                       [f[0] for f in found] == ["on-keyboard", "on-panel", "on-other"], found)
        bar = next((f for f in found if f[0] == "on-panel"), None)
        if not bar:
            return
        y = (bar[1] + bar[2]) // 2
        self.tap(*MIDDLE["two"])
        self.words()
        got = self.menu(22, held=True, y=y)
        self.check("long press on a task above the keyboard", got == want, (got, want))
        self.check("told as one on the panel", self.words(places=True) == ["on-panel"])
        self.close_menu()
        for what, x, seen in (("a tap", 1100, ["down", "up"]), ("a drag", 1160, ["down", "motion", "up"])):
            with open(self.log) as f:
                f.seek(0, 2)
                self.fingers(("d", 0, 1100, y))
                time.sleep(0.45)
                if x != 1100:
                    self.fingers(("m", 0, x, y))
                    time.sleep(0.05)
                self.fingers(("u", 0))
                time.sleep(0.4)
                heard = re.findall(r"wl_touch[#@]\d+\.(down|motion|up)", f.read())
            self.check("the panel hears of %s" % what, heard == seen, heard)

        # A second window of one program: its button now opens a list of them
        more = subprocess.Popen([sys.executable, "-B", __file__, "window", "one"])
        time.sleep(1.8)
        self.words()
        self.tap(22, y)
        with open(self.log) as f:
            f.seek(0, 2)
            got = self.menu(30, held=True, y=y - 41)
            heard = re.findall(r"wl_touch[#@]\d+\.(\w+)", f.read())
        self.check("long press in the list over a button of several windows", got == want, (got, want))
        said = self.words(places=True)
        self.check("which labwc tells apart from the panel", said == ["on-panel", "on-list"], said)
        self.check("and which hears nothing of the finger", not heard, heard)
        there = self.run("wlrctl", "toplevel", "list").count("x2test-one")
        self.check("lifting it closes no window", there == 2, there)
        # The other entry, beside the menu that is still open
        got = self.menu(12, held=True, y=y - 88)
        there = self.run("wlrctl", "toplevel", "list").count("x2test-one")
        self.check("the same on the next entry, with that menu still open", (got, there) == (want, 2), (got, there))
        self.close_menu()
        more.kill()
        more.wait()
        time.sleep(0.5)

        # Last, as it does whatever the entry says
        got = self.menu(22, held=True, y=y)
        self.words()
        if got:
            self.tap(22 + int(got[0]) // 2, y - int(got[1]) // 2)
        said = self.words(places=True)
        self.check("an entry of a menu is not the panel", got == want and said == ["on-other"], (got, said))

    def hand(self, count, to):
        """Fingers land one after the other on window one, go and leave. to: where
        one at (x, y) is after this part (0 to 1) of the way."""
        base = [(200, 380), (270, 340), (350, 340), (430, 380)][:count]
        for i, at in enumerate(base):
            self.fingers(("d", i, *at))
            time.sleep(0.015)
        for n in range(1, 16):
            self.fingers(*[("m", i, *to(x, y, n / 15)) for i, (x, y) in enumerate(base)])
            time.sleep(0.012)
        for i in range(count):
            self.fingers(("u", i))
        time.sleep(0.4)

    def all(self):
        self.run("wlr-randr", "--output", SCREEN, "--custom-mode", "2160x1440", "--scale", str(SCALE))
        self.ctl = os.open(os.environ["X2_TEST_CTL"], os.O_RDWR | os.O_NONBLOCK)
        self.screen = open(os.environ["X2_TEST_TOUCH"], "w")
        with open(PTR) as f:
            hand = {}
            exec(f.read().split("\np = Pointer()")[0], hand)
        self.mouse = hand["Pointer"]()
        self.log = os.environ["XDG_RUNTIME_DIR"] + "/panel.log"
        started = []
        panel = self.panel("false")
        time.sleep(3)
        for name in PLACE:
            started.append(subprocess.Popen([sys.executable, "-B", __file__, "window", name]))
            time.sleep(1.8)

        self.tap(*MIDDLE["one"])
        self.check("a tap is heard by the window", self.heard("one") == ["touch-begin", "touch-end"], self.heard("one"))
        self.check("and brings it to the front", self.front() == "one", self.front())

        # Two tasks in the panel, a button of 44 for each
        first, second = 22, 66
        want = self.menu(first, held=False)
        self.close_menu()
        other = self.menu(second, held=False)
        self.check("a mouse gets the task's menu", want is not None and want == other, (want, other))
        self.close_menu()
        empty = self.menu(600, held=False)
        self.check("which is not the panel's own", empty is not None and empty != want, (want, empty))
        self.close_menu()

        self.tap(*MIDDLE["one"])
        got = self.menu(second, held=True)
        self.check("long press after a tap in a window", got == want, (got, want))
        got = self.menu(first, held=True)
        self.check("long press with the last menu still open", got == want, (got, want))
        got = self.menu(second, held=True)
        self.check("and once more", got == want, (got, want))
        self.close_menu()
        self.tap(*MIDDLE["one"])
        self.mouse.move(*MIDDLE["two"])
        time.sleep(0.3)
        got = self.menu(first, held=True)
        self.check("long press with the pointer over another window", got == want, (got, want))
        self.check("which does not bring that window to the front", self.front() == "one", self.front())
        self.close_menu()

        self.tap(*MIDDLE["one"])
        self.words()
        before = self.heard("one")
        for word, to in (("up", lambda x, y, p: (x, y - 200 * p)),
                         ("down", lambda x, y, p: (x, y + 200 * p)),
                         ("left", lambda x, y, p: (x - 180 * p, y)),
                         ("right", lambda x, y, p: (x + 180 * p, y)),
                         ("together", lambda x, y, p: (x + (315 - x) * .7 * p, y + (360 - y) * .7 * p))):
            self.hand(4, to)
            said = self.words()
            self.check("four fingers: " + word, said == ["fingers-" + word], said)
        self.check("the window heard nothing of them", self.heard("one") == before, self.heard("one")[len(before):])
        self.hand(3, lambda x, y, p: (x, y - 200 * p))
        said, heard = self.words(), self.heard("one")[len(before):]
        self.check("three fingers are the window's",
                   not said and heard == ["touch-begin"] * 3 + ["touch-end"] * 3, (said, heard))
        self.tap(*MIDDLE["one"])
        self.check("and so is the next tap", self.heard("one")[-2:] == ["touch-begin", "touch-end"])

        found = self.column(self.tap)
        self.check("without a keyboard: the panel, then the desktop",
                   [f[0] for f in found] == ["on-panel", "on-other"], found)
        panel.kill()
        panel.wait()
        started.append(self.panel("true"))
        with open(os.environ["XDG_RUNTIME_DIR"] + "/osk.log", "w") as log:
            started.append(subprocess.Popen(["squeekboard"], stdout=log, stderr=log))
        time.sleep(3)
        self.with_keyboard(want)

        for p in started:
            p.kill()
        print("%d checks failed" % self.failed if self.failed else "all checks passed")


def main(setup):
    labwc = os.environ.get("LABWC", "")
    if not labwc or b"X2_TEST_TOUCH" not in open(labwc, "rb").read():
        sys.exit("LABWC must name a build with the test touchscreen (see the top of this file)")
    with open(setup) as f:
        text = f.read()
    at = text.index('cat > "$HOME/.config/labwc/rc.xml"')
    rc = text[text.index("\n", at) + 1:text.index("\nEOF\n", at) + 1].replace("eDP-1", SCREEN)
    rules = "".join('<windowRule identifier="x2test-%s"><action name="MoveTo" x="%d" y="%d"/></windowRule>' % (n, *p)
                    for n, p in PLACE.items())
    rc = re.sub(r"(</(?:labwc|openbox)_config>)", lambda m: "<windowRules>%s</windowRules>\n%s" % (rules, m[1]), rc)
    top = tempfile.mkdtemp(prefix="x2-touch-")
    try:
        for d in "run", "home/.config/labwc", "home/.config/lxqt":
            os.makedirs("%s/%s" % (top, d), 0o700)
        with open(top + "/home/.config/labwc/rc.xml", "w") as f:
            f.write(rc)
        with open(top + "/run/state", "w") as f:
            f.write("mode=tablet\n")
        for pipe in "touch", "ctl":
            os.mkfifo(top + "/run/" + pipe, 0o600)
        env = {"PATH": "/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin", "LANG": "C.UTF-8",
               "HOME": top + "/home", "XDG_RUNTIME_DIR": top + "/run",
               "XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "LXQt:labwc:wlroots",
               "QT_QPA_PLATFORM": "wayland", "NO_AT_BRIDGE": "1", "PYTHONDONTWRITEBYTECODE": "1", "GTK_THEME": "Adwaita",
               "X2_TEST_TOUCH": top + "/run/touch", "X2_TEST_CTL": top + "/run/ctl", "X2_TEST_STATE": top + "/run/state",
               "WLR_BACKENDS": "headless", "WLR_HEADLESS_OUTPUTS": "1", "WLR_RENDERER": "pixman",
               "WLR_LIBINPUT_NO_DEVICES": "1"}
        with open(top + "/labwc.log", "w") as out:
            subprocess.run(["timeout", "-k", "5", "120", "dbus-run-session", "--", labwc,
                            "-C", top + "/home/.config/labwc",
                            "-s", "sh -c 'python3 -B %s scene >%s/scene.log 2>&1; labwc --exit'" % (os.path.abspath(__file__), top)],
                           env=env, stdout=out, stderr=out)
        with open(top + "/scene.log") as f:
            result = f.read()
        print(result, end="")
        return 0 if result.endswith("all checks passed\n") else 1
    finally:
        # For a moment longer the document portal's folder is a mount, and a
        # sound client makes its own anew
        for _ in range(8):
            shutil.rmtree(top, ignore_errors=True)
            time.sleep(0.25)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["window"]:
        window(args[1])
    elif args == ["scene"]:
        Scene().all()
    else:
        sys.exit(main(*(args or [HERE + "/../setup-lxqt.sh"])))
