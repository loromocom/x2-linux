#!/usr/bin/python3
"""Test: do windows stay on the screen when it is turned? Runs on the tablet, as
any account, over SSH too; the desktop in use is not touched:
    [LABWC=<program>] python3 -B labwc/test_x2_windows.py [setup-lxqt.sh [x2-vnc]]

For labwc/window-fit.patch. The arithmetic has tests of its own (test-x2-fit.c);
here real windows are opened in a hidden labwc (LABWC, or the one installed) at
the tablet's scale. x2-rotate and labwc's rc.xml are taken from setup-lxqt.sh as
they stand in it, with stand-ins for monitor-sensor (says which way up) and
wayvncctl. The test windows paint their own coordinates into every pixel, so one
picture tells where a window is, even if half of it is cut off.
Takes about five minutes. Exit status 1 if a check fails.
"""
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = "HEADLESS-1"        # the test desktop's name for the built-in screen
SCALE, VNC_SCALE = "1.625", "0.8125"
BAR = 20                    # the title bar is at least this high
# Keys for what a user does with the window in front (test desktop only).
KEYS = {
    "maximise": ("XF86Launch5", '<action name="ToggleMaximize"/>'),
    "fullscreen": ("XF86Launch6", '<action name="ToggleFullscreen"/>'),
    "drag off": ("XF86LaunchB", '<action name="MoveTo" x="700" y="350"/>'),
    "place upright": ("XF86LaunchC", '<action name="ResizeTo" width="600" height="500"/><action name="MoveTo" x="100" y="600"/>'),
    "unsnap": ("XF86LaunchD", '<action name="UnSnap"/>'),
    "screen added": ("XF86LaunchE", '<action name="VirtualOutputAdd" output_name="x2-ext"/>'),
    "screen gone": ("XF86LaunchF", '<action name="VirtualOutputRemove" output_name="x2-ext"/>'),
    "to other screen": ("XF86Launch7", '<action name="MoveToOutput" output="x2-ext"/>'),
}
# Where the windows open: 0 and 4 by labwc's own choice (in the middle).
RULES = {
    1: '<action name="MoveTo" x="828" y="458"/>',                                                # bottom right corner
    2: '<action name="ResizeTo" width="1327" height="300"/><action name="MoveTo" x="0" y="100"/>',  # full width
    3: '<action name="SnapToEdge" direction="left"/>',
}


def window(n, w, h, state=""):
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    import cairo
    colour = n & 3
    GLib.set_prgname("x2test%d" % n)
    win = Gtk.Window(title="win%d" % n)
    win.set_default_size(w, h)
    area = Gtk.DrawingArea()
    if state == "min":
        area.set_size_request(w, 200)

    def draw(_, cr):
        w, h = area.get_allocated_width(), area.get_allocated_height()
        pic = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        data, stride = pic.get_data(), pic.get_stride()
        row = bytearray(4 * w)
        row[2::4] = bytes(x & 255 for x in range(w))
        for y in range(h):
            row[1::4] = bytes([y & 255]) * w
            row[0::4] = bytes(colour << 6 | (x >> 8) << 3 | y >> 8 for x in range(w))
            data[y * stride:y * stride + 4 * w] = row
        pic.mark_dirty()
        cr.set_source_surface(pic, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        with open(size_file(n), "w") as f:
            f.write("%d %d" % (w, h))

    area.connect("draw", draw)
    win.add(area)
    {"max": win.maximize, "full": win.fullscreen}.get(state, lambda: None)()
    win.show_all()
    Gtk.main()


def size_file(n):
    return "%s/win%d.size" % (os.environ["XDG_RUNTIME_DIR"], n)


def near(a, b, slack=1):
    return all(abs(p - q) <= slack for p, q in zip(a, b))


class Scene:
    def __init__(self):
        self.failed, self.windows = 0, {}
        self.run("wlr-randr", "--output", PANEL, "--custom-mode", "2160x1440", "--scale", SCALE)
        self.sensor = os.open(os.environ["XDG_RUNTIME_DIR"] + "/sensor", os.O_RDWR)
        self.rotate = subprocess.Popen(["x2-rotate"])
        time.sleep(1)

    def run(self, *cmd):
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def open(self, n, w, h, state=""):
        self.windows[n] = subprocess.Popen([sys.executable, "-B", __file__, "window", str(n), str(w), str(h), state])
        time.sleep(1.8)

    def close(self):
        for n in self.windows:
            self.windows[n].kill()
            os.unlink(size_file(n))
        self.windows = {}
        time.sleep(0.4)

    def turn(self, way):
        os.write(self.sensor, b"    Accelerometer orientation changed: %s\n" % way.encode())
        time.sleep(2.2)

    def key(self, what, n=None):
        if n is not None:
            self.run("wlrctl", "toplevel", "focus", "title:win%d" % n)
            time.sleep(0.2)
        self.run("wtype", "-k", KEYS[what][0])
        time.sleep(0.8)

    def place(self, n, output=PANEL, scale=float(SCALE)):
        """x, y, width, height of a window's inside, and the screen's size."""
        import cairo
        self.run("wlrctl", "toplevel", "focus", "title:win%d" % n)
        time.sleep(0.4)
        png = os.environ["XDG_RUNTIME_DIR"] + "/shot.png"
        self.run("grim", "-o", output, png)
        pic = cairo.ImageSurface.create_from_png(png)
        w, h, stride, data = pic.get_width(), pic.get_height(), pic.get_stride(), bytes(pic.get_data())
        votes = {}
        for y in range(3, h, 11):
            for x in range(3, w, 11):
                b, g, r = data[y * stride + 4 * x:y * stride + 4 * x + 3]
                if b >> 6 == n & 3:
                    at = round(x / scale - (r | (b >> 3 & 7) << 8)), round(y / scale - (g | (b & 7) << 8))
                    votes[at] = votes.get(at, 0) + 1
        at = max(votes, key=votes.get, default=(9999, 9999))
        with open(size_file(n)) as f:
            return at + tuple(map(int, f.read().split())), (int(w / scale), int(h / scale))

    def places(self):
        return {n: self.place(n)[0] for n in sorted(self.windows)}

    def check(self, what, ok, seen=""):
        self.failed += not ok
        print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "  [%s]" % (seen,) if seen else ""), flush=True)

    def inside(self, when):
        """Every window lies on the screen, title bar included."""
        for n in sorted(self.windows):
            (x, y, w, h), (sw, sh) = self.place(n)
            over = [("left", -x), ("top", BAR - y), ("right", x + w - sw - 1), ("bottom", y + h - sh - 1)]
            over = ", ".join("%d over the %s edge" % (v, side) for side, v in over if v > 0)
            self.check("%s: win%d inside" % (when, n), not over,
                       "%dx%d at %d,%d on %dx%d%s" % (w, h, x, y, sw, sh, over and ": " + over))

    def same(self, what, before, slack=1):
        after = self.places()
        self.check(what, after.keys() == before.keys() and all(near(after[n], before[n], slack) for n in before),
                   "" if after == before else "%s, was %s" % (after, before))

    def turns(self, when):
        """Upright and back, with a window in the middle, one in the corner and one of full width."""
        wide = self.places()
        self.turn("left-up")
        self.inside(when + ", upright")
        upright = self.places()
        self.check(when + ": sizes kept", upright[0][2:] == (800, 600) and upright[1][2:] == (500, 400))
        self.check(when + ": the one in the middle still is", near(upright[0], (43, 0, 800, 0)[:1], 2), upright[0])
        self.check(when + ": the one in the corner still is", near((upright[1][0] + 500, upright[1][1] + 400), (885, 1328), 2), upright[1])
        self.check(when + ": full width again", near((upright[2][0], upright[2][2]), (1, 884), 2) and upright[2][3] == 300, upright[2])
        self.turn("right-up")
        self.same(when + ": upright the other way, nothing moves", upright)
        self.turn("normal")
        self.same(when + ": back to wide, every window as it was", wide)
        return wide, upright

    def all(self):
        self.open(0, 800, 600)
        self.open(1, 500, 400)
        self.open(2, 1000, 300)
        self.inside("opened, wide")
        wide, upright = self.turns("turn")
        for _ in range(4):
            self.turn("left-up")
            self.turn("normal")
        self.same("four more turns: as at first", wide)
        self.turn("bottom-up")
        self.same("upside down: nothing moves", wide)
        self.turn("left-up")
        self.same("upright as the first time", upright)
        self.key("place upright", 0)
        put = self.places()
        self.turn("normal")
        self.inside("one moved and resized upright, wide")
        self.check("its new size kept", self.place(0)[0][2:] == (600, 500))
        self.turn("left-up")
        self.same("and upright where it was put", put)
        self.close()

        self.open(4, 700, 1000)
        tall = self.places()
        self.turn("normal")
        self.inside("a tall one opened upright, wide")
        self.turn("left-up")
        self.same("and upright its own height again", tall)
        self.close()

        self.turn("normal")
        self.open(0, 800, 600)
        self.key("drag off", 0)
        off = self.places()
        self.check("dragged partly off by hand: stays", near(off[0], (701, 377), 3), off[0])
        self.turn("left-up")
        self.inside("dragged off, then turned upright")
        self.turn("normal")
        self.inside("and back to wide")
        self.close()

        for what, undo in ("maximise", "maximise"), ("fullscreen", "fullscreen"):
            self.open(0, 1100, 600)
            wide = self.places()
            self.key(what, 0)
            self.turn("left-up")
            (x, y, w, h), _ = self.place(0)
            self.check("%s, upright: fills the screen" % what, near((x, w), (0, 886), 2) and h > 1280, "%dx%d at %d,%d" % (w, h, x, y))
            self.key(undo, 0)
            self.inside("%s ended upright" % what)
            self.turn("normal")
            self.same("%s ended upright, back to wide: as it was" % what, wide)
            self.key(what, 0)
            self.turn("left-up")
            self.turn("normal")
            self.key(undo, 0)
            self.same("%s, there and back, then ended: as it was" % what, wide)
            self.close()

        self.open(3, 500, 400)       # snapped to the left half by a rule
        self.turn("left-up")
        (x, y, w, h), _ = self.place(3)
        self.check("snapped to the left: still, in half the width", x < 3 and near((w,), (441,), 3) and h > 1280, "%dx%d at %d,%d" % (w, h, x, y))
        self.key("unsnap", 3)
        self.inside("snapping ended upright")
        self.close()

        self.turn("normal")
        self.open(4, 1000, 300, "min")
        self.turn("left-up")
        (x, y, w, h), (sw, _) = self.place(4)
        self.check("cannot be as narrow as the screen: right end and title bar in view",
                   w == 1000 and near((x + w,), (sw,), 2) and y >= BAR, "%dx%d at %d,%d" % (w, h, x, y))
        self.close()

        self.turn("normal")
        self.open(0, 800, 600)
        self.open(1, 500, 400)
        self.open(2, 1000, 300)
        lock = subprocess.Popen(["swaylock", "-c", "000000"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.5)
        self.check("locked", lock.poll() is None)
        self.turn("left-up")
        lock.send_signal(signal.SIGUSR1)
        time.sleep(1)
        self.inside("turned while locked")
        self.turn("normal")

        wide = self.places()
        self.run("wlr-randr", "--output", PANEL, "--scale", "2")
        time.sleep(1)
        (x, y, w, h), _ = self.place(2, scale=2.0)
        self.check("scale 1.625 to 2: full width again", near((x, w), (1, 1078), 2), "%dx%d at %d,%d" % (w, h, x, y))
        self.run("wlr-randr", "--output", PANEL, "--scale", SCALE)
        time.sleep(1)
        self.same("back to scale 1.625: as it was", wide)

        # The on-screen keyboard takes its part of the screen, like a panel.
        keyboard = subprocess.Popen(["squeekboard"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        show = ["gdbus", "call", "--session", "--dest", "sm.puri.OSK0", "--object-path", "/sm/puri/OSK0",
                "--method", "sm.puri.OSK0.SetVisible"]
        self.run(*show, "true")
        time.sleep(2)
        above = self.places()
        self.check("keyboard shown: the one in the corner moves up", above[1][1] < wide[1][1] - 50 and near(above[1][:1], wide[1][:1], 2), above[1])
        self.check("keyboard shown: full width stays", near((above[2][0], above[2][2]), (wide[2][0], wide[2][2]), 2), above[2])
        self.run(*show, "false")
        time.sleep(2)
        self.same("keyboard gone: as it was", wide)
        self.key("drag off", 0)
        off = self.places()
        self.run(*show, "true")
        time.sleep(2)
        self.run(*show, "false")
        time.sleep(2)
        self.same("dragged off by hand, keyboard shown and gone: still there", off)
        keyboard.kill()
        self.close()
        self.open(0, 800, 600)
        self.open(1, 500, 400)
        self.open(2, 1000, 300)
        wide = self.places()

        self.run("x2-vnc", "small")
        self.check("small sharing screen on", "x2-vnc" in self.run("wlr-randr").stdout)
        self.same("nothing moves", wide, 2)     # the picture is read less exactly here, also without the patch
        self.turns("small sharing screen")
        self.close()
        self.open(0, 800, 600)
        self.open(1, 500, 400)
        self.open(2, 1000, 300)
        self.turns("opened on the small sharing screen")
        self.turn("left-up")
        self.run("x2-vnc", "full")
        self.inside("small sharing screen gone, upright")
        self.turn("normal")
        self.inside("the same, back to wide")
        self.close()

        self.key("screen added")
        self.run("wlr-randr", "--output", "x2-ext", "--custom-mode", "1920x1080", "--pos", "1329,0")
        time.sleep(1)
        self.open(0, 800, 600)
        self.key("to other screen", 0)
        there = self.place(0, "x2-ext", 1.0)[0]
        self.check("on the other screen", there[0] < 1920, there)
        self.key("screen gone")
        here = self.place(0)[0]
        self.check("other screen gone: seen on this one", here[0] < 1329, here)
        self.key("screen added")
        self.run("wlr-randr", "--output", "x2-ext", "--custom-mode", "1920x1080", "--pos", "1329,0")
        time.sleep(1)
        again = self.place(0, "x2-ext", 1.0)[0]
        self.check("there again: the window goes back to its place", near(again, there), again)
        self.close()
        self.rotate.kill()
        print("%d checks failed" % self.failed if self.failed else "all checks passed")


def from_setup(text, start):
    """What setup-lxqt.sh writes with the line that begins like this."""
    at = text.index(start)
    return text[text.index("\n", at) + 1:text.index("\nEOF\n", at) + 1]


def main(setup, vnc):
    with open(setup) as f:
        text = f.read()
    top = tempfile.mkdtemp(prefix="x2-windows-")
    try:
        for d in "bin", "run", "home/.config/labwc":
            os.makedirs("%s/%s" % (top, d), 0o700)
        rc = from_setup(text, 'cat > "$HOME/.config/labwc/rc.xml"').replace("eDP-1", PANEL)
        rules = "".join('<windowRule title="win%d">%s</windowRule>' % r for r in RULES.items())
        keys = "".join('<keybind key="%s">%s</keybind>' % k for k in KEYS.values())
        rc = rc.replace("</keyboard>", keys + "</keyboard>")
        files = {"home/.config/labwc/rc.xml": rc.replace("</labwc_config>", "<windowRules>%s</windowRules></labwc_config>" % rules),
                 "bin/x2-rotate": from_setup(text, "sudo tee /usr/local/bin/x2-rotate "),
                 "bin/monitor-sensor": '#!/bin/sh\nexec cat "$XDG_RUNTIME_DIR/sensor"\n',
                 "bin/wayvncctl": "#!/bin/sh\nexit 0\n"}
        for name, content in files.items():
            with open("%s/%s" % (top, name), "w") as f:
                f.write(content)
        with open(vnc) as f, open(top + "/bin/x2-vnc", "w") as out:
            out.write(re.sub(r"--scale 0\.[0-9]+", "--scale " + VNC_SCALE, f.read()))
        for f in glob.glob(top + "/bin/*"):
            os.chmod(f, 0o755)
        os.mkfifo(top + "/run/sensor")
        env = {"PATH": top + "/bin:/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin", "LANG": "C.UTF-8",
               "HOME": top + "/home", "XDG_RUNTIME_DIR": top + "/run", "X2_OUTPUT": PANEL,
               "XDG_SESSION_TYPE": "wayland", "NO_AT_BRIDGE": "1", "PYTHONDONTWRITEBYTECODE": "1", "GTK_THEME": "Adwaita",
               "WLR_BACKENDS": "headless", "WLR_HEADLESS_OUTPUTS": "1", "WLR_RENDERER": "pixman",
               "WLR_LIBINPUT_NO_DEVICES": "1"}
        labwc = os.environ.get("LABWC") or shutil.which("labwc", path="/usr/local/bin:/usr/bin")
        with open(top + "/labwc.log", "w") as out:
            subprocess.run(["timeout", "-k", "5", "500", "dbus-run-session", "--", labwc,
                            "-C", top + "/home/.config/labwc",
                            "-s", "sh -c 'python3 -B %s scene >%s/scene.log 2>&1; labwc --exit'" % (os.path.abspath(__file__), top)],
                           env=env, stdout=out, stderr=out)
        with open(top + "/scene.log") as f:
            result = f.read()
        print(result, end="")
        return 0 if result.endswith("all checks passed\n") else 1
    finally:
        shutil.rmtree(top, ignore_errors=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["window"]:
        window(*map(int, args[1:4]), *args[4:])
    elif args == ["scene"]:
        Scene().all()
    else:
        sys.exit(main(*(args + [HERE + "/../setup-lxqt.sh", HERE + "/../vnc/x2-vnc"][len(args):])))
