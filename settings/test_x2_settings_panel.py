"""Tests for "x2-settings panel", which works the switches of the quick panel, and
for "x2-settings tab". Run on any machine:
    python3 -m unittest settings/test_x2_settings_panel.py

Nothing is switched: every switch, program and message is a stand-in. The window
itself is tested by quick/test_x2_quick.py.
"""
import importlib.util
import os
import queue
import re
import subprocess
import sys
import threading
import time
import unittest
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES = [("wifi", "Wi-Fi", "devices"), ("bluetooth", "Bluetooth", "devices"), ("mic", "Microphone", "devices"),
         ("night", "Night", "screen"), ("dark", "Dark", "screen"), ("sun", "Sun", "screen"),
         ("rotation", "Rotation", "screen"), ("awake", "Awake", "power"), ("vnc", "Sharing", "setup")]


def load():
    loader = SourceFileLoader("x2_settings", os.path.join(REPO, "settings", "x2-settings"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def soon(what, seconds=2.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.005)
    return bool(what())


class Case(unittest.TestCase):
    def setUp(self):
        self.w = w = load()
        self.on = dict.fromkeys((i for i, _, _ in TILES), False)
        self.did = []               # everything done to the tablet, in order
        self.takes, self.refused, self.reading = {}, set(), 0
        self.level = {"brightness": 600, "volume": 40}
        self.silent = False
        self.lines, self.said, self.worker = queue.Queue(), [], None

        def get(ident):
            def getter():
                time.sleep(self.reading)
                return self.on[ident]
            return getter

        def put(ident):
            def setter(on):
                self.did.append((ident, on))
                time.sleep(self.takes.get(ident, 0))
                if ident not in self.refused:
                    self.on[ident] = on
            return setter

        def level(ident):
            def setter(value):
                self.did.append((ident, value))
                self.level[ident] = value
            return setter
        w.switches = lambda: {i: (get(i), put(i)) for i in self.on}
        w.brightness, w.brightness_top = (lambda: self.level["brightness"]), lambda: 1200
        w.volume, w.muted = (lambda: self.level["volume"]), lambda: self.silent
        w.set_brightness, w.set_volume = level("brightness"), level("volume")
        w.set_muted = lambda on: (self.did.append(("mute", on)), setattr(self, "silent", on))
        w.awake_left = lambda: 57 * 60 + 5 if self.on["awake"] else 0
        w.battery_words = lambda hours=True: "79%, 11 h" if hours else "79%"
        w.vnc_password_set = lambda: True
        w.spawn = lambda *cmd: self.did.append(cmd)
        w.call = lambda *cmd, **_: self.did.append(cmd) or True
        w.notify = lambda title, words: self.did.append(("notify", title, words)) or True

    def start(self):
        def run():
            self.w.panel(iter(self.lines.get, None), self.said.append)
        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()
        self.assertTrue(soon(lambda: len(self.said) >= 13), self.said)
        self.did.clear()
        self.addCleanup(self.end)

    def tell(self, *lines):
        for line in lines:
            self.lines.put(line + "\n")

    def end(self, seconds=3):
        """The window is gone"""
        self.lines.put(None)
        self.worker.join(seconds)
        return not self.worker.is_alive()

    def last(self, start):
        return next((s for s in reversed(self.said) if s.startswith(start + " ")), None)


class States(Case):
    def test_all_states_come_first(self):
        self.reading = 0.2
        self.on["wifi"] = self.on["awake"] = True
        began = time.monotonic()
        self.start()
        self.assertLess(time.monotonic() - began, 0.4)
        self.assertEqual(self.last("tile wifi"), "tile wifi on Wi-Fi")
        self.assertEqual(self.last("tile mic"), "tile mic off Microphone")
        self.assertEqual(self.last("tile awake"), "tile awake on 58 min")
        self.assertEqual(self.last("slider brightness"), "slider brightness 600 1 1200")
        self.assertEqual(self.last("slider volume"), "slider volume 40 0 100")
        self.assertIn("mute off", self.said)
        self.assertTrue(soon(lambda: self.last("battery") == "battery 79%, 11 h"))
        self.assertEqual(sum(s.startswith("tile ") for s in self.said), 9)

    def test_the_keyboard_on_the_screen_goes(self):
        w, did = self.w, []
        w.call = lambda *cmd, **_: did.append(cmd) or True
        self.start()
        self.assertTrue(soon(lambda: ("x2-osk", "hide") in did))

    def test_a_state_that_cannot_be_read(self):
        """One broken switch leaves the others"""
        whole = self.w.switches()

        def broken():
            raise OSError("no")
        self.w.switches = lambda: dict(whole, bluetooth=(broken, whole["bluetooth"][1]))
        self.start()
        self.assertEqual(self.last("tile bluetooth"), "tile bluetooth off Bluetooth")

    def test_order_and_words(self):
        w = load()
        self.assertEqual([tuple(t) for t in w.PANEL], TILES)
        rows = {r[1]: (name.lower(), r[0]) for name, items in w.rows() for r in items}
        for ident, _, tab in TILES:
            self.assertEqual(rows[ident], (tab, "switch"), ident)
        self.assertEqual(set(w.switches()), {i for i, _, _ in TILES})

    def test_changes_from_elsewhere(self):
        self.w.PANEL_TILES = 0.2
        self.start()
        before = len(self.said)
        time.sleep(0.7)
        self.assertEqual(self.said[before:], [s for s in self.said[before:] if s.startswith("battery")])
        self.level["brightness"], self.silent = 700, True
        self.assertTrue(soon(lambda: self.last("slider brightness") == "slider brightness 700 1 1200", 0.5))
        self.assertTrue(soon(lambda: self.last("mute") == "mute on", 0.8))
        self.on["wifi"] = True
        self.assertTrue(soon(lambda: self.last("tile wifi") == "tile wifi on Wi-Fi", 1))


class Switching(Case):
    def test_set(self):
        self.start()
        self.tell("set night on")
        self.assertTrue(soon(lambda: self.last("tile night") == "tile night on Night"))
        self.assertEqual(self.did, [("night", True)])

    def test_set_reports_what_is(self):
        self.refused.add("wifi")
        self.start()
        before = len(self.said)
        self.tell("set wifi on")
        self.assertTrue(soon(lambda: "tile wifi off Wi-Fi" in self.said[before:]), self.said[before:])
        self.assertEqual(self.did, [("wifi", True)])        # the panel is open: no message

    def test_a_switch_that_breaks(self):
        table = self.w.switches()

        def broken(_on):
            raise OSError("no")
        self.w.switches = lambda: dict(table, sun=(table["sun"][0], broken))
        self.start()
        before = len(self.said)
        self.tell("set sun on")
        self.assertTrue(soon(lambda: "tile sun off Sun" in self.said[before:]))
        self.tell("set sun on")
        self.assertTrue(soon(lambda: self.said[before:].count("tile sun off Sun") == 2))

    def test_last_wish_wins(self):
        self.on["wifi"], self.takes["wifi"] = True, 0.2
        self.start()
        self.tell("set wifi off")
        time.sleep(0.05)
        self.tell("set wifi on", "set wifi off", "set wifi on")
        before = len(self.said)
        self.assertTrue(soon(lambda: "tile wifi on Wi-Fi" in self.said[before:]), self.said[before:])
        self.assertEqual(self.did, [("wifi", False), ("wifi", True)])
        self.assertNotIn("tile wifi off Wi-Fi", self.said)

    def test_not_read_while_at_work(self):
        """An old state must not make the tile look done"""
        self.w.PANEL_TILES, self.takes["bluetooth"] = 0.05, 0.4
        self.start()
        self.tell("set bluetooth on")
        before = len(self.said)
        time.sleep(0.3)
        self.assertEqual([s for s in self.said[before:] if s.startswith("tile bluetooth")], [])
        self.assertTrue(soon(lambda: self.last("tile bluetooth") == "tile bluetooth on Bluetooth"))

    def test_a_look_older_than_the_answer(self):
        """A look that began before the switch was done, and is slow, is not said
        after the answer"""
        go, began, answer = threading.Event(), threading.Event(), threading.Event()

        def get():
            seen = self.on["wifi"]
            if ("wifi", True) in self.did and "(work)" not in threading.current_thread().name and not began.is_set():
                began.set()
                answer.wait(5)
            return seen

        def put(on):
            self.did.append(("wifi", on))
            go.wait(5)
            self.on["wifi"] = on
        others = self.w.switches()
        self.w.switches = lambda: dict(others, wifi=(get, put))
        self.w.PANEL_TILES = 0.05
        self.start()
        self.tell("set wifi on")
        self.assertTrue(began.wait(2))
        go.set()
        self.assertTrue(soon(lambda: self.last("tile wifi") == "tile wifi on Wi-Fi"))
        before = len(self.said)
        answer.set()
        time.sleep(0.2)
        self.assertNotIn("tile wifi off Wi-Fi", self.said[before:])

    def test_no_message_for_a_wish_that_was_replaced(self):
        """Off, and on again while the answer to "off" is being read, then closed"""
        self.on["wifi"] = True
        reading, go = threading.Event(), threading.Event()

        def get():
            if self.did == [("wifi", False)] and "(work)" in threading.current_thread().name:
                reading.set()
                go.wait(5)
            return self.on["wifi"]

        def put(on):
            self.did.append(("wifi", on))
            self.on["wifi"] = on
        others = self.w.switches()
        self.w.switches = lambda: dict(others, wifi=(get, put))
        self.start()
        self.tell("set wifi off")
        self.assertTrue(reading.wait(2))
        self.tell("set wifi on")
        self.assertTrue(soon(lambda: self.did == [("wifi", False), ("wifi", True)]))
        self.lines.put(None)
        time.sleep(0.1)
        go.set()
        self.worker.join(3)
        self.assertEqual([d for d in self.did if d[0] == "notify"], [])

    def test_side_by_side(self):
        """A slow switch does not hold up the next"""
        self.takes["vnc"] = 0.6
        self.start()
        self.tell("set vnc on", "set night on")
        self.assertTrue(soon(lambda: self.last("tile night") == "tile night on Night", 0.3))
        self.assertEqual(self.last("tile vnc"), "tile vnc off Sharing")

    def test_a_switch_is_finished_after_the_window(self):
        self.takes["mic"] = 0.4
        self.start()
        self.tell("set mic on")
        self.assertTrue(soon(lambda: self.did))
        self.assertTrue(self.end())
        self.assertTrue(self.on["mic"])
        self.assertEqual(self.did, [("mic", True)])

    def test_a_failure_after_the_window(self):
        self.takes["mic"] = 0.2
        self.refused.add("mic")
        self.start()
        self.tell("set mic on")
        self.assertTrue(soon(lambda: self.did))
        self.assertTrue(self.end())
        self.assertEqual([d for d in self.did if d[0] == "notify"],
                         [("notify", "Microphone", "It could not be switched on")])

    def test_a_program_does_not_read_the_taps(self):
        """What a switch starts has an input of its own, not the lines of the window"""
        code = ("import sys; sys.path.insert(0, %r); import test_x2_settings_panel as t; w = t.load();"
                "lines = w.panel_lines(); w.out('cat'); w.call('cat'); print(next(lines), end='')")
        got = subprocess.run([sys.executable, "-B", "-c", code % os.path.join(REPO, "settings")],
                             input="set wifi on\nset wifi off\n", stdout=subprocess.PIPE, text=True, timeout=20)
        self.assertEqual(got.stdout, "set wifi on\n")

    def test_ends_at_once_with_nothing_to_do(self):
        self.start()
        began = time.monotonic()
        self.assertTrue(self.end())
        self.assertLess(time.monotonic() - began, 0.3)

    def test_the_window_has_crashed(self):
        """Nobody reads what is written: the switch is finished all the same"""
        def broken(_line):
            raise BrokenPipeError()
        self.takes["mic"] = 0.2
        self.lines.put("set mic on\n")
        self.lines.put(None)
        self.w.panel(iter(self.lines.get, None), broken)
        self.assertTrue(self.on["mic"])

    def test_sharing_without_a_password(self):
        self.w.vnc_password_set = lambda: False
        self.start()
        self.tell("set vnc on")
        self.assertTrue(soon(lambda: "close" in self.said))
        self.assertEqual(self.did, [("x2-settings", "tab", "setup")])

    def test_damaged_lines(self):
        self.start()
        self.tell("", "set", "set ssh on", "set sudoless on", "set wifi", "set wifi maybe", "slide volume x",
                  "slide volume", "slide contrast 5", "mute", "mute maybe", "hold", "hold ssh", "press", "press ssh",
                  "x" * 10000, "set night on")
        self.assertTrue(soon(lambda: self.on["night"]))
        self.assertEqual(self.did, [("night", True)])


class Sliders(Case):
    def test_slider_keeps_up(self):
        self.start()
        for value in range(1, 51):
            self.tell("slide volume %d" % value)
            time.sleep(0.004)
        self.assertTrue(soon(lambda: self.level["volume"] == 50))
        time.sleep(0.1)
        self.assertLessEqual(len(self.did), 10)
        self.assertEqual(self.did[-1], ("volume", 50))

    def test_ends(self):
        self.start()
        self.tell("slide brightness 0", "slide volume 150")
        self.assertTrue(soon(lambda: self.level == {"brightness": 1, "volume": 100}), self.level)

    def test_not_under_the_finger(self):
        """What the slider was set to is said again only once it is let go"""
        self.start()
        before = len(self.said)
        self.tell("slide brightness 900")
        time.sleep(0.6)
        self.assertEqual([s for s in self.said[before:] if s.startswith("slider")], [])
        self.assertTrue(soon(lambda: "slider brightness 900 1 1200" in self.said[before:]))

    def test_mute(self):
        self.start()
        self.tell("mute on")
        self.assertTrue(soon(lambda: self.silent))
        self.tell("mute off", "slide volume 30")
        self.assertTrue(soon(lambda: not self.silent and self.level["volume"] == 30))

    def test_the_sound_server_is_left_alone_while_the_microphone_is_switched(self):
        """It is stopped and started again for that"""
        asked = []
        self.takes["mic"] = 0.5
        self.w.volume = lambda: asked.append("volume") or 40
        self.w.muted = lambda: asked.append("mute") or False
        self.start()
        self.tell("set mic on")
        self.assertTrue(soon(lambda: self.did))
        time.sleep(0.05)
        asked.clear()
        self.tell("slide volume 20")
        time.sleep(0.35)
        self.assertEqual((asked, self.did), ([], [("mic", True)]))
        self.assertTrue(soon(lambda: self.level["volume"] == 20))

    def test_volume_that_cannot_be_read(self):
        self.start()
        self.w.volume = lambda: None
        before = len(self.said)
        time.sleep(0.4)
        self.assertEqual([s for s in self.said[before:] if s.startswith("slider")], [])

    def test_volume_commands(self):
        w = load()
        did = []
        w.call = lambda *cmd, **_: did.append(cmd) or True
        w.out = lambda *cmd: {"get-sink-volume": "Volume: front-left: 26214 /  40% / -23.88 dB,   front-right: 65536 / 100% / 0 dB\n",
                              "get-sink-mute": "Mute: yes\n"}[cmd[1]]
        self.assertEqual((w.volume(), w.muted()), (40, True))
        w.set_volume(130)
        w.set_muted(False)
        self.assertEqual(did, [("pactl", "set-sink-volume", "@DEFAULT_SINK@", "100%"),
                               ("pactl", "set-sink-mute", "@DEFAULT_SINK@", "0")])
        w.out = lambda *cmd: ""             # the sound server is just starting again
        self.assertEqual((w.volume(), w.muted()), (None, False))


class Leaving(Case):
    def test_hold_and_press(self):
        for line, does in (("hold night", ("x2-settings", "tab", "screen")), ("hold vnc", ("x2-settings", "tab", "setup")),
                           ("press battery", ("x2-settings", "tab", "power")), ("press lock", ("x2-lock",)),
                           ("press sleep", ("systemctl", "suspend")), ("press settings", ("x2-settings",))):
            with self.subTest(line):
                self.lines, self.said = queue.Queue(), []
                self.start()
                self.tell(line)
                self.assertTrue(self.end())
                self.assertEqual(self.did, [does])

    def test_sleep_ends_awake(self):
        w = load()
        did = []
        w.set_awake = lambda on: did.append(("awake", on))
        w.spawn = lambda *cmd: did.append(cmd)
        w.awake_left = lambda: 100
        w.sleep_now()
        self.assertEqual(did, [("awake", False), ("systemctl", "suspend")])
        did.clear()
        w.awake_left = lambda: 0
        w.sleep_now()
        self.assertEqual(did, [("systemctl", "suspend")])
        row = next(r for _, items in w.rows() for r in items if r[1] == "sleep")
        self.assertIs(row[5], w.sleep_now)

    def test_battery_words(self):
        w = load()
        now = {"capacity": "79", "status": "Discharging"}
        w.read = lambda path, default="": now.get(os.path.basename(path), default)
        w.battery_use = lambda: {"lasts": ["11 h now, 12 h from full", "", ""]}
        self.assertEqual(w.battery_words(), "79%, 11 h")
        self.assertEqual(w.battery_words(hours=False), "79%")
        w.battery_use = lambda: {"lasts": ["40 min now, 12 h from full", "", ""]}
        self.assertEqual(w.battery_words(), "79%, 40 min")
        w.battery_use = lambda: {"lasts": ["Not enough use on battery yet", "", ""]}
        self.assertEqual(w.battery_words(), "79%")

        def broken():
            raise ImportError("x2_battery")
        w.battery_use = broken
        self.assertEqual(w.battery_words(), "79%")
        now["status"] = "Charging"
        self.assertEqual(w.battery_words(), "79%, charging")
        now["status"] = "Not charging"
        self.assertEqual(w.battery_words(), "79%")
        now.clear()
        self.assertEqual(w.battery_words(), "Battery")


class Tab(Case):
    def test_tab_word(self):
        w = load()
        opened = []
        w.window = lambda tab="": opened.append(tab)
        for name in "screen", "power", "lock", "devices", "setup", "help":
            w.sys.argv = ["x2-settings", "tab", name]
            with self.assertRaises(SystemExit):
                w.main()
        self.assertEqual(opened, ["screen", "power", "lock", "devices", "setup", "help"])
        for wrong in (["tab", "nowhere"], ["tab"], ["tab", "power", "x"]):
            w.sys.argv = ["x2-settings", *wrong]
            with self.assertRaises(SystemExit) as end:
                w.main()
            self.assertRegex(str(end.exception), re.compile("x2-settings tab"))
        self.assertEqual(len(opened), 6)


if __name__ == "__main__":
    unittest.main()
