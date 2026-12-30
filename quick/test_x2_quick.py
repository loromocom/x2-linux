#!/usr/bin/python3
"""Test of x2-quick, the window of the quick panel. Runs on the tablet, as any
account, over SSH too; the desktop in use is not touched, and nothing is switched:
its child is quick/stand-in.py.
    [X2_QUICK=<program>] python3 -B quick/test_x2_quick.py [taps | closing | child | speed | looks FOLDER]

Without a word: taps (what a tap, a hold and a slider do) and closing, side by side,
each in a hidden desktop of its own. About half a minute.
child: with the real child, as installed, which only reads here: nothing is tapped.
speed: ten starts; the middle one's first frame has to be there within 0.4 s.
looks: pictures of it, to be looked at.
A hidden labwc (LABWC, or the one installed) at the tablet's scale, with rc.xml from
setup-lxqt.sh, and a mouse that does not exist (screenshots/ptr.py). Exit status 1
if a check fails.
"""
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PTR = os.path.join(HERE, "..", "screenshots", "ptr.py")
OUTSIDE = os.path.join(HERE, "..", "labwc", "test_x2_outside.py")       # has a window that counts clicks
BLUE, GREY, WHITE = (0x35, 0x84, 0xe4), (0x45, 0x45, 0x4b), (0xff, 0xff, 0xff)
BESIDE = (120, 300)
SCREEN, SCALE = "HEADLESS-1", 1.625
GATE = 400                      # ms from the start to the first frame


def alive(pid):
    try:
        with open("/proc/%d/stat" % pid) as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def wait(what, seconds=3.0):
    """True as soon as what() is; False if it is not in time"""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.02)
    return bool(what())


class Panel:
    """One start of x2-quick, with the stand-in as its child"""
    count = 0

    def __init__(self, *options, program=None, wait_for=True, idle=None):
        Panel.count += 1
        base = "%s/quick%d" % (os.environ["XDG_RUNTIME_DIR"], Panel.count)
        self.said, self.log = base + ".err", base + ".log"
        helper = "exec python3 -IS %s/stand-in.py --log %s %s" % (HERE, self.log, " ".join(options))
        with open(self.said, "w") as err:
            self.started = time.time()
            subprocess.run([program or os.environ["X2_QUICK"]], stderr=err, timeout=10, env=dict(
                os.environ, X2_QUICK_HELPER=helper, X2_QUICK_T0="%.6f" % self.started,
                **{"X2_QUICK_IDLE": str(idle)} if idle else {}))
        self.ready = wait_for and wait(lambda: "at card" in self.text(), 6)

    def text(self):
        with open(self.said) as f:
            return f.read()

    def number(self, what):
        found = re.search(r"^%s (\d+)" % what, self.text(), re.M)
        return int(found.group(1)) if found else None

    @property
    def pid(self):
        return self.number("pid")

    def open(self):
        return self.pid is not None and alive(self.pid)

    def at(self, part):
        """Middle and width of a part on the screen"""
        x, y, width = re.search(r"^at %s (-?\d+) (-?\d+) (\d+)$" % part, self.text(), re.M).groups()
        return int(x), int(y), int(width)

    def got(self):
        """What the child was told"""
        try:
            with open(self.log) as f:
                return f.read().splitlines()
        except OSError:
            return []

    def told(self, line, seconds=1.0):
        return wait(lambda: line in self.got(), seconds)

    def gone(self, seconds=0.6):
        """The window and its child, both"""
        return wait(lambda: not self.open(), seconds) and self.told("end")

    def kill(self, sig=signal.SIGKILL):
        if self.open():
            os.kill(self.pid, sig)
            wait(lambda: not self.open())


class Scene:
    failed = 0

    def check(self, what, ok, seen=""):
        self.failed += not ok
        print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "  [%s]" % (seen,) if not ok else ""), flush=True)

    def run(self, *cmd):
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout

    def hand(self, what, x, y, *more):
        self.run(sys.executable, "-B", PTR, what, *map(str, (x, y, *more)))

    def tap(self, panel, part):
        self.hand("click", *panel.at(part)[:2])

    def colour(self, x, y):
        import cairo
        png = os.environ["XDG_RUNTIME_DIR"] + "/shot.png"
        self.run("grim", "-o", SCREEN, png)
        pic = cairo.ImageSurface.create_from_png(png)
        at = int(y * SCALE) * pic.get_stride() + 4 * int(x * SCALE)
        blue, green, red = bytes(pic.get_data())[at:at + 3]
        return red, green, blue

    def looks_like(self, panel, part, colour, seconds=1.0):
        """Is the tile's left side of that colour, soon?"""
        x, y, width = panel.at(part)
        return wait(lambda: all(abs(a - b) < 6 for a, b in zip(self.colour(x - width / 2 + 10, y), colour)), seconds)

    def slid(self, panel, slider):
        """The last value the child was told for a slider"""
        values = [g.split()[2] for g in panel.got() if g.startswith("slide %s " % slider)]
        return int(values[-1]) if values else None

    def taps(self):
        p = Panel()
        self.check("drawn by the processor, whatever the session asks for", "renderer GskCairoRenderer\n" in p.text(),
                   p.text())
        self.check("tap: an 'on' tile is blue, an 'off' one grey",
                   self.looks_like(p, "wifi", BLUE) and self.looks_like(p, "mic", GREY))
        self.tap(p, "wifi")
        self.check("tap: on goes off", p.told("set wifi off"), p.got())
        self.check("tap: the tile is grey", self.looks_like(p, "wifi", GREY))
        self.tap(p, "night")
        self.check("tap: off goes on", p.told("set night on"), p.got())
        self.check("tap: once each, and the panel stays", p.got() == ["set wifi off", "set night on"] and p.open(), p.got())
        x, y, width = p.at("brightness")
        left, across = x - width / 2 + 12, width - 24
        self.hand("drag", left + across * 0.5, y, left + across * 0.75, y)
        wait(lambda: self.slid(p, "brightness"))
        time.sleep(0.2)
        value = self.slid(p, "brightness")
        self.check("slider: ends where the finger does", value is not None and abs(value - 900) < 36, value)
        self.hand("drag", left + across * 0.7, y, left - 60, y)
        time.sleep(0.2)
        self.check("slider: at the left end its least, not 0", self.slid(p, "brightness") == 3, self.slid(p, "brightness"))
        self.tap(p, "speaker")
        self.check("speaker: a tap mutes", p.told("mute on"), p.got())
        x, y, width = p.at("volume")
        self.hand("click", x + width / 4, y)
        self.check("speaker: a slide of the volume unmutes first", p.told("mute off")
                   and "slide volume" in " ".join(p.got()[p.got().index("mute off"):]), p.got())
        time.sleep(0.2)
        self.check("speaker: and sets it", abs((self.slid(p, "volume") or 0) - 77) < 5, self.slid(p, "volume"))
        self.tap(p, "speaker")
        self.tap(p, "speaker")
        self.check("speaker: a second tap unmutes", p.told("mute on") and p.got()[-1] == "mute off", p.got()[-3:])
        p.kill()

        p = Panel("--keys")
        x, y, width = p.at("volume")
        end = x - width / 2 + 12
        self.hand("click", end, y)
        time.sleep(0.9)
        self.hand("click", end, y)
        time.sleep(0.2)
        slides = [g for g in p.got() if g.startswith("slide")]
        self.check("slider: to the same place again, after a key has moved it, is said", slides == ["slide volume 0"] * 2, slides)
        p.kill()

        p = Panel("--slow", "wifi")
        self.tap(p, "wifi")
        self.check("at work: the tile is pale", not self.looks_like(p, "wifi", GREY, 0.3) and not self.looks_like(p, "wifi", BLUE, 0.1))
        self.tap(p, "wifi")
        self.check("at work: another tap is the opposite wish", p.told("set wifi on"), p.got())
        self.check("at work: full again after the answer", self.looks_like(p, "wifi", BLUE, 3))
        p.kill()

        p = Panel("--refuse", "bluetooth", "--nonsense")
        self.tap(p, "bluetooth")
        p.told("set bluetooth off")
        self.check("refused: the tile goes back, damaged lines or not", self.looks_like(p, "bluetooth", BLUE))
        p.kill()

        p = Panel("--late")
        self.tap(p, "wifi")
        self.check("a tap before the states are there is kept", p.told("set wifi off", 3), p.got())
        p.kill()

        p = Panel()
        x, y, _ = p.at("night")
        self.hand("hold", x, y, 0.8)
        self.check("hold: opens its page, switches nothing", p.told("hold night") and p.gone() and p.got() == ["hold night", "end"], p.got())
        p = Panel()
        self.hand("right", *p.at("vnc")[:2])
        self.check("right click: the same", p.told("hold vnc") and p.gone() and p.got() == ["hold vnc", "end"], p.got())
        for part in "lock", "sleep", "settings", "battery":
            p = Panel()
            self.tap(p, part)
            self.check("%s: said, and the panel goes" % part, p.told("press " + part) and p.gone() and p.got() == ["press " + part, "end"], p.got())
            p.kill()

    def clicks(self):
        try:
            return os.path.getsize(os.environ["XDG_RUNTIME_DIR"] + "/clicks-one")
        except OSError:
            return 0

    def closing(self):
        under = subprocess.Popen([sys.executable, "-B", OUTSIDE, "window", "one"])
        time.sleep(1.8)
        self.hand("click", *BESIDE)
        time.sleep(0.3)
        heard = self.clicks()
        self.check("the window underneath hears clicks", heard == 2, heard)

        before = self.colour(*BESIDE)
        p = Panel()
        after = self.colour(*BESIDE)
        self.check("the rest of the screen stays as it is, not dimmed", after == before, (before, after))
        self.hand("click", *BESIDE)
        self.check("a tap beside it closes it", p.gone(), p.text())
        self.check("and reaches nothing else", self.clicks() == heard, self.clicks() - heard)
        p.kill()

        p = Panel()
        self.hand("drag", *BESIDE, BESIDE[0] + 200, BESIDE[1] + 40)
        self.check("a finger that slides there closes it too, and reaches nothing",
                   p.gone() and self.clicks() == heard, self.clicks() - heard)
        p.kill()

        p = Panel()
        young = time.time() + 0.6           # as if it had only just started
        os.utime(os.environ["XDG_RUNTIME_DIR"] + "/x2-quick.lock", (young, young))
        self.hand("click", *BESIDE)
        self.check("the second half of a double tap on the button does not close it",
                   not p.gone(0.3) and p.open() and self.clicks() == heard)
        time.sleep(max(0, young + 0.6 - time.time()))
        self.hand("click", *BESIDE)
        self.check("a tap after that does", p.gone(), p.text())
        p.kill()

        p = Panel()
        x, y, width = p.at("card")
        self.hand("click", x, 875)
        self.check("so does a tap on the bar below it", p.gone(), p.text())
        p.kill()

        p = Panel()
        x, y, width = p.at("brightness")
        self.hand("drag", x, y, *BESIDE)
        self.check("a slider pulled out of it does not close it", not p.gone(0.3) and p.open())
        p.kill()

        p = Panel()
        self.run("wtype", "-k", "Escape")
        self.check("Esc closes it", p.gone())
        p.kill()

        p = Panel()
        time.sleep(0.3)
        again = Panel(wait_for=False)
        self.check("a second start closes it", p.gone())
        time.sleep(0.5)
        self.check("and opens none", not again.open() and "first frame" not in again.text(), again.text())
        p.kill()
        again.kill()

        p = Panel()
        p.kill()
        again = Panel()
        self.check("after a crash it opens again", again.open() and again.ready)
        again.kill()

        pair = [Panel(wait_for=False), Panel(wait_for=False)]
        time.sleep(1)
        self.check("two starts at once, a double tap: one of them stays", sum(q.open() for q in pair) == 1)
        for q in pair:
            q.kill()

        p = Panel(idle=1.2)
        time.sleep(0.5)
        self.hand("move", *BESIDE)
        time.sleep(0.9)
        self.check("it stays while it is used", p.open())
        self.check("and goes by itself when nobody does", p.gone(2))
        p.kill()

        p = Panel()
        with open("/proc/%d/status" % p.pid) as f:
            caught = int(re.search(r"^SigCgt:\s*(\w+)", f.read(), re.M).group(1), 16)
        self.check("SIGTERM ends it even if it no longer answers", not caught >> (signal.SIGTERM - 1) & 1)
        p.kill(signal.SIGTERM)
        self.check("SIGTERM (x2-gestures) closes it, and the child", p.gone())

        p = Panel("--close")
        self.check("the child can close it", wait(lambda: not p.open(), 2))
        p.kill()

        p = Panel("--die")
        time.sleep(0.3)
        self.check("it stays if the child dies", p.open() and self.looks_like(p, "wifi", BLUE))
        self.tap(p, "wifi")
        time.sleep(0.3)
        self.check("a tap is then left without effect", p.open() and self.looks_like(p, "wifi", BLUE))
        self.run("wtype", "-k", "Escape")
        self.check("and Esc still closes it", wait(lambda: not p.open()))
        p.kill()

        p = Panel()
        self.run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-dark")
        dark = self.looks_like(p, "mic", GREY)
        self.run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-light")
        self.check("it follows the look while it is open", dark and self.looks_like(p, "mic", (0xe4, 0xe4, 0xe8)) and p.open())
        shelf = subprocess.Popen(["lxqt-panel"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2.5)
        self.check("it stays, and stays on top, when lxqt-panel starts", p.open() and self.looks_like(p, "mic", (0xe4, 0xe4, 0xe8)))
        shelf.terminate()
        shelf.wait()
        time.sleep(0.5)
        self.check("and when it ends", p.open() and self.looks_like(p, "mic", (0xe4, 0xe4, 0xe8)))
        other = subprocess.Popen([sys.executable, "-B", OUTSIDE, "window", "two"])
        self.check("it goes when another window takes the keyboard", p.gone(4))
        p.kill()
        other.kill()

        p = Panel()
        self.screen("--transform", "90")
        self.check("it goes when the screen is turned", p.gone())
        p.kill()
        under.kill()

    def screen(self, *more):
        self.run("wlr-randr", "--output", SCREEN, "--custom-mode", "2160x1440", "--scale", str(SCALE), *more)
        time.sleep(0.5)

    def child(self):
        """Nothing is tapped: the real child works the real switches"""
        run = os.environ["XDG_RUNTIME_DIR"]
        with open(run + "/pactl", "w") as f:        # the real one would start a sound server for this account
            f.write('#!/bin/sh\ncase $1 in get-sink-volume) echo "Volume: 40%";; *) echo "Mute: no";; esac\n')
        os.chmod(run + "/pactl", 0o755)
        # x2-launch-notify says "Opening Tablet settings..." when that file is opened
        with open(run + "/opened", "w") as out:
            watch = subprocess.Popen(["inotifywait", "-m", "-q", "-e", "open", "--format", "%f", "/usr/local/bin"], stdout=out)
        time.sleep(0.5)

        def said(what):
            with open(run + "/child.err") as f:
                return re.search(r"^%s (\d+)" % what, f.read(), re.M)
        for start in "first", "second":             # the first in a new desktop is slower
            with open(run + "/child.err", "w") as err:
                subprocess.run([os.environ["X2_QUICK"]], stderr=err, timeout=10, env=dict(
                    os.environ, PATH=run + ":" + os.environ["PATH"], X2_QUICK_T0="%.6f" % time.time()))
            there = wait(lambda: said("states"), 5)
            if start == "first":
                os.kill(int(said("pid").group(1)), signal.SIGTERM)
                time.sleep(1)
        self.check("every tile and slider has its state within half a second", there and int(said("states").group(1)) <= 500,
                   there and said("states").group(1))
        pid = int(said("pid").group(1))
        children = [int(c) for c in self.run("pgrep", "-P", str(pid)).split()]
        self.check("it has one child", len(children) == 1, children)
        os.kill(pid, signal.SIGTERM)
        self.check("a second after it has closed neither is there", wait(lambda: not any(map(alive, [pid] + children)), 1))
        watch.terminate()
        watch.wait()
        with open(run + "/opened") as f:
            opened = f.read().split()
        self.check("the watcher heard of the window's own start", "x2-quick" in opened or not os.environ["X2_QUICK"].startswith("/usr/local/bin/"), opened)
        self.check("no notice that Tablet settings opens", "x2-settings" not in opened, opened)

    def speed(self):
        first, states = [], []
        for _ in range(10):
            p = Panel()
            first.append(p.number("first frame"))
            states.append(p.number("states"))
            p.kill()
            time.sleep(0.3)
        print("first frame, ms:", *first)
        print("states, ms:     ", *states)
        middle = statistics.median(first)
        print("middle: first frame %d ms, states %d ms" % (middle, statistics.median(states)))
        self.check("the first frame is there within %d ms" % GATE, middle <= GATE, middle)
        self.check("the states within 200 ms after it", statistics.median(states) <= middle + 200)

    def looks(self, folder):
        os.makedirs(folder, exist_ok=True)

        def scheme(name):
            self.run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", name)

        def shot(name, *options):
            p = Panel(*options)
            time.sleep(0.4)
            self.run("grim", "-o", SCREEN, "%s/%s.png" % (folder, name))
            self.check(name, p.open(), p.text())
            p.kill()

        scheme("prefer-dark")
        shot("dark")
        shot("dark-silent", "--silent")
        shot("dark-all-on-muted", "--all", "on", "--mute")
        scheme("prefer-light")
        shot("light")
        shot("light-all-off", "--all", "off")
        self.screen("--transform", "90")
        shot("light-upright")

    def finish(self):
        print("%d checks failed" % self.failed if self.failed else "all checks passed")


def scene(args):
    s = Scene()
    s.screen()
    # A keyboard that stays, as the tablet has: without one nothing gets the focus
    subprocess.Popen(["wtype", "-k", "Shift_L", "-s", "140000"])
    time.sleep(0.3)
    if args[:1] == ["speed"]:
        s.speed()
    elif args[:1] == ["looks"]:
        s.looks(args[1])
    elif args[:1] == ["taps"]:
        s.run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-dark")
        s.taps()
    elif args[:1] == ["closing"]:
        s.closing()
    elif args[:1] == ["child"]:
        s.child()
    s.finish()


def main(args):
    with open(os.path.join(HERE, "..", "setup-lxqt.sh")) as f:
        text = f.read()
    at = text.index('cat > "$HOME/.config/labwc/rc.xml"')
    rc = text[text.index("\n", at) + 1:text.index("\nEOF\n", at) + 1].replace("eDP-1", SCREEN)
    top = tempfile.mkdtemp(prefix="x2-quick-")
    try:
        for d in "run", "home/.config/labwc":
            os.makedirs("%s/%s" % (top, d), 0o700)
        with open(top + "/home/.config/labwc/rc.xml", "w") as f:
            f.write(rc)
        built = os.path.expanduser("~/.cache/x2-quick/x2-quick")
        program = os.environ.get("X2_QUICK") or (built if os.path.exists(built) else "/usr/local/bin/x2-quick")
        env = {"PATH": "/usr/local/bin:/usr/bin:/usr/sbin:/bin:/sbin", "LANG": "C.UTF-8",
               "HOME": top + "/home", "XDG_RUNTIME_DIR": top + "/run", "X2_QUICK": program,
               "XDG_SESSION_TYPE": "wayland", "PYTHONDONTWRITEBYTECODE": "1",
               "GSK_RENDERER": "ngl",           # as the session has it, for other programs
               "WLR_BACKENDS": "headless", "WLR_HEADLESS_OUTPUTS": "1", "WLR_RENDERER": "pixman",
               "WLR_LIBINPUT_NO_DEVICES": "1"}
        for name in "GTK_A11Y", "GDK_DEBUG", "GDK_DISABLE", "GTK_DEBUG":     # to try something out
            if name in os.environ:
                env[name] = os.environ[name]
        labwc = os.environ.get("LABWC") or shutil.which("labwc", path="/usr/local/bin:/usr/bin")
        with open(top + "/labwc.log", "w") as out:
            subprocess.run(["timeout", "-k", "5", "150", "dbus-run-session", "--", labwc,
                            "-C", top + "/home/.config/labwc",
                            "-s", "sh -c 'python3 -B %s scene %s >%s/scene.log 2>&1; labwc --exit'"
                            % (os.path.abspath(__file__), " ".join(args), top)],
                           env=env, stdout=out, stderr=out)
        with open(top + "/scene.log") as f:
            result = f.read()
        print(result, end="")
        return 0 if result.endswith("all checks passed\n") else 1
    finally:
        # For a moment longer the document portal's folder is a mount
        for _ in range(8):
            shutil.rmtree(top, ignore_errors=True)
            time.sleep(0.25)


if __name__ == "__main__":
    if sys.argv[1:2] == ["scene"]:
        scene(sys.argv[2:])
    elif len(sys.argv) == 1:
        both = [subprocess.Popen([sys.executable, "-B", __file__, part]) for part in ("taps", "closing")]
        sys.exit(any([one.wait() for one in both]))
    else:
        sys.exit(main(sys.argv[1:]))
