#!/usr/bin/python3
"""Test: is the screen dimmed around the launcher and the window switcher, and does
a click there close them, with the window underneath none the wiser? Runs on the
tablet, as any account, over SSH too; the desktop in use is not touched:
    [LABWC=<program>] python3 -B labwc/test_x2_outside.py [setup-lxqt.sh]

For labwc/dim-outside.patch. A hidden labwc (LABWC, or the one installed) at the
tablet's scale, with labwc's rc.xml from setup-lxqt.sh, the real launcher (fuzzel)
and on-screen keyboard, windows that count the clicks they get, and a mouse that
does not exist (screenshots/ptr.py). A finger and the pen come to labwc by the same
way as this mouse does, but have not been tried here: there is no touchscreen.
Takes about a minute. Exit status 1 if a check fails.
"""
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PTR = os.path.join(HERE, "..", "screenshots", "ptr.py")
PANEL, SCALE = "HEADLESS-1", 1.625
OUT = (120, 300)                # beside the launcher and the switcher
GREY = {"one": 200, "two": 160}


def window(name):
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    GLib.set_prgname("x2test-" + name)
    win = Gtk.Window(title=name)
    win.maximize()
    area = Gtk.DrawingArea()
    area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK)

    def draw(_, cr):
        cr.set_source_rgb(*[GREY[name] / 255] * 3)
        cr.paint()

    def heard(_, event):
        with open(clicks_file(name), "a") as f:
            f.write("x")

    area.connect("draw", draw)
    area.connect("button-press-event", heard)
    area.connect("button-release-event", heard)
    win.add(area)
    win.show_all()
    Gtk.main()


def clicks_file(name):
    return os.environ["XDG_RUNTIME_DIR"] + "/clicks-" + name


class Scene:
    failed = 0

    def check(self, what, ok, seen=""):
        self.failed += not ok
        print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "  [%s]" % (seen,) if not ok else ""), flush=True)

    def run(self, *cmd):
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout

    def look(self):
        import cairo
        png = os.environ["XDG_RUNTIME_DIR"] + "/shot.png"
        self.run("grim", "-o", PANEL, png)
        self.pic = cairo.ImageSurface.create_from_png(png)
        self.data = bytes(self.pic.get_data())

    def at(self, x, y):
        """The green of the picture at a place (logical)"""
        return self.data[int(y * SCALE) * self.pic.get_stride() + 4 * int(x * SCALE) + 1]

    def click(self, x, y):
        self.run(sys.executable, "-B", PTR, "click", str(x), str(y))
        time.sleep(0.5)

    def clicks(self, name):
        try:
            return os.path.getsize(clicks_file(name))
        except OSError:
            return 0

    def front(self):
        out = self.run("wlrctl", "toplevel", "list", "state:active")
        return next((n for n in GREY if "x2test-" + n in out), out)

    def launcher(self):
        # With nothing in its list, so that no click here can start a program
        self.fuzzel = subprocess.Popen(["fuzzel", "--background-color=202020ff"],
                                       env=dict(os.environ, XDG_DATA_DIRS="/nonexistent"))
        time.sleep(1.5)
        self.look()

    def switcher(self, then=2500):
        """Alt+Tab with Alt held on for a while, as x2-gestures does it"""
        keys = subprocess.Popen(["wtype", "-M", "alt", "-k", "Tab", "-s", str(then), "-m", "alt"])
        time.sleep(0.9)
        self.look()
        return keys

    def all(self):
        self.run("wlr-randr", "--output", PANEL, "--custom-mode", "2160x1440", "--scale", str(SCALE))
        windows = []
        for name in GREY:
            windows.append(subprocess.Popen([sys.executable, "-B", __file__, "window", name]))
            time.sleep(1.8)
        bright, dark = GREY["two"], GREY["two"] // 2

        self.look()
        self.check("the window in front is seen", abs(self.at(*OUT) - bright) < 3, self.at(*OUT))
        self.click(*OUT)
        self.check("and hears a click", self.clicks("two") == 2, self.clicks("two"))
        heard = self.clicks("two")

        self.launcher()
        self.check("launcher: the rest is dimmed", abs(self.at(*OUT) - dark) < 4, self.at(*OUT))
        self.check("launcher: so is the far corner", self.at(1325, 880) < 130, self.at(1325, 880))
        self.check("launcher: itself is not", 25 < self.at(664, 440) < 60, self.at(664, 440))
        self.click(664, 440)
        self.check("launcher: a click on it leaves it open", self.fuzzel.poll() is None)
        if self.fuzzel.poll() is not None:
            self.launcher()
        self.click(*OUT)
        self.check("launcher: a click outside closes it", self.fuzzel.poll() is not None)
        self.check("launcher: the window heard nothing of it", self.clicks("two") == heard, self.clicks("two") - heard)
        self.look()
        self.check("launcher: bright again", abs(self.at(*OUT) - bright) < 3, self.at(*OUT))
        self.check("launcher: the window has the keyboard again", self.front() == "two", self.front())
        self.click(*OUT)
        self.check("the next click is the window's", self.clicks("two") == heard + 2, self.clicks("two") - heard)
        heard = self.clicks("two")

        # The on-screen keyboard: comes after the launcher, as x2-launcher does it
        self.run("gsettings", "set", "org.gnome.desktop.a11y.applications", "screen-keyboard-enabled", "true")
        osk = subprocess.Popen(["squeekboard"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)

        def keyboard(show):
            self.run("busctl", "--user", "call", "sm.puri.OSK0", "/sm/puri/OSK0", "sm.puri.OSK0", "SetVisible", "b", show)
            time.sleep(1.5)

        keyboard("true")
        self.look()
        keys = [self.at(x, y) for x in range(300, 1000, 50) for y in range(660, 880, 20)]
        self.launcher()
        with_launcher = [self.at(x, y) for x in range(300, 1000, 50) for y in range(660, 880, 20)]
        self.check("the on-screen keyboard stays as bright as it was", keys == with_launcher,
                   "%d of %d places differ" % (sum(a != b for a, b in zip(keys, with_launcher)), len(keys)))
        self.check("above it, dimmed", abs(self.at(*OUT) - dark) < 4, self.at(*OUT))
        self.click(664, 700)
        self.check("a click on it leaves the launcher open", self.fuzzel.poll() is None)
        keyboard("false")
        self.look()
        self.check("without it, dimmed down to the edge", self.at(664, 880) < 130 and self.at(664, 700) < 130,
                   (self.at(664, 700), self.at(664, 880)))
        self.click(*OUT)
        self.check("a click outside closes the launcher here too", self.fuzzel.poll() is not None)
        osk.kill()

        # Turned upright and back with the launcher open
        self.launcher()
        self.run("wlr-randr", "--output", PANEL, "--transform", "90")
        time.sleep(1)
        self.look()
        self.check("upright: dimmed to the edges", self.at(5, 1300) < 130 and self.at(880, 60) < 130,
                   (self.at(5, 1300), self.at(880, 60)))
        self.run("wlr-randr", "--output", PANEL, "--transform", "normal")
        time.sleep(1)
        self.fuzzel.kill()
        time.sleep(0.5)

        heard = {n: self.clicks(n) for n in GREY}
        held = self.switcher()
        self.check("switcher: the rest is dimmed", self.at(*OUT) < 110, self.at(*OUT))
        self.click(*OUT)
        self.look()
        self.check("switcher: a click outside closes it, with Alt still down",
                   held.poll() is None and abs(self.at(*OUT) - bright) < 3, (held.poll(), self.at(*OUT)))
        held.wait()
        time.sleep(0.3)
        self.check("switcher: the same window is in front", self.front() == "two", self.front())
        self.check("switcher: no window heard of it", {n: self.clicks(n) for n in GREY} == heard)

        held = self.switcher()
        # Thumbnails in the middle: the marked one is the other window's
        left = [x for x in range(200, 1130, 5) if abs(self.at(x, 430) - GREY["one"]) < 3]
        self.check("switcher: the thumbnails are not dimmed", bool(left))
        if left:
            self.click(left[len(left) // 2], 430)
            self.check("switcher: a click on a thumbnail picks its window", self.front() == "one", self.front())
        held.wait()
        time.sleep(0.3)
        self.check("switcher: and it stays in front", self.front() == "one", self.front())
        self.check("switcher: neither window heard of that", {n: self.clicks(n) for n in GREY} == heard)
        self.click(*OUT)
        self.check("the next click is the window's again", self.clicks("one") == heard["one"] + 2)

        for w in windows:
            w.send_signal(signal.SIGKILL)
        print("%d checks failed" % self.failed if self.failed else "all checks passed")


def main(setup):
    with open(setup) as f:
        text = f.read()
    at = text.index('cat > "$HOME/.config/labwc/rc.xml"')
    rc = text[text.index("\n", at) + 1:text.index("\nEOF\n", at) + 1].replace("eDP-1", PANEL)
    top = tempfile.mkdtemp(prefix="x2-outside-")
    try:
        for d in "run", "home/.config/labwc":
            os.makedirs("%s/%s" % (top, d), 0o700)
        with open(top + "/home/.config/labwc/rc.xml", "w") as f:
            f.write(rc)
        env = {"PATH": "/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin", "LANG": "C.UTF-8",
               "HOME": top + "/home", "XDG_RUNTIME_DIR": top + "/run",
               "XDG_SESSION_TYPE": "wayland", "NO_AT_BRIDGE": "1", "PYTHONDONTWRITEBYTECODE": "1", "GTK_THEME": "Adwaita",
               "WLR_BACKENDS": "headless", "WLR_HEADLESS_OUTPUTS": "1", "WLR_RENDERER": "pixman",
               "WLR_LIBINPUT_NO_DEVICES": "1"}
        labwc = os.environ.get("LABWC") or shutil.which("labwc", path="/usr/local/bin:/usr/bin")
        with open(top + "/labwc.log", "w") as out:
            subprocess.run(["timeout", "-k", "5", "150", "dbus-run-session", "--", labwc,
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
