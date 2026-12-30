"""Tests for the edge swipes and the four fingers of the touchscreen in x2-gestures
(written by setup-hardware.sh). Run on any machine:
    python3 -m unittest gestures/test_x2_gestures_edges.py

The program runs as it stands in the repository, without its devices: a made-up
finger on a screen of 233 x 155 mm, and a keyboard that notes what it is told.
labwc's part, which fingers are a gesture at all, is tested by labwc/test-x2-edge.c
and labwc/test-x2-hand.c.
"""
import importlib.util
import os
import re
import tempfile
import unittest
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    with open(os.path.join(REPO, "setup-hardware.sh")) as f:
        text = f.read()
    code = re.search(r"tee /usr/local/sbin/x2-gestures >/dev/null <<'EOF'\n(.*?)\nEOF\n",
                     text, re.S).group(1)
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
    try:
        loader = SourceFileLoader("x2_gestures", f.name)
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader("x2_gestures", loader))
        loader.exec_module(module)
    finally:
        os.unlink(f.name)
    return module


class Keys:
    def __init__(self, names):
        self.names, self.down = names, []

    def key(self, code, value, pause=0):
        if value:
            self.down.append(self.names[code])


class Edges(unittest.TestCase):
    def setUp(self):
        self.g = g = load()
        self.calls = []
        self.ours, self.hidden, self.osk, self.launcher, self.quick = True, True, False, [], []
        self.closes = True
        g.log = lambda msg: None
        g.time.sleep, self.sleep = (lambda s: None), g.time.sleep
        g.orientation = lambda: "normal"
        g.labwc_swipes = lambda: self.ours
        g.labwc_closes_launcher = lambda: self.closes
        g.osk_visible = lambda: self.osk
        g.osk_hide = lambda: self.calls.append("keyboard away")
        g.panel_reveal = self.reveal
        g.launcher_pids = lambda: self.launcher
        g.quick_pids = lambda: self.quick
        g.pids_of = lambda *a: []
        g.os.kill, self.kill = (lambda pid, sig: self.calls.append(f"kill {pid}")), g.os.kill
        self.keys = Keys(g.NAMES)
        self.engine = g.Engine(self.keys)
        self.touch = g.Touch.__new__(g.Touch)
        self.touch.reset(self.engine, [(0, 2330, 233.0), (0, 1550, 155.0)])

    def tearDown(self):
        self.g.time.sleep = self.sleep
        self.g.os.kill = self.kill

    def reveal(self):
        self.calls.append("panel")
        was, self.hidden = self.hidden, False
        return was

    def at(self, x, y):
        g = self.g
        self.touch.handle(g.EV_ABS, g.ABS_MT_TRACKING_ID, 7)
        self.touch.handle(g.EV_ABS, g.ABS_MT_POSITION_X, x * 10)
        self.touch.handle(g.EV_ABS, g.ABS_MT_POSITION_Y, y * 10)
        self.touch.handle(g.EV_SYN, 0, 0)

    def lift(self):
        g = self.g
        self.touch.handle(g.EV_ABS, g.ABS_MT_TRACKING_ID, -1)
        self.touch.handle(g.EV_SYN, 0, 0)

    def up(self, *heights):
        for h in heights:
            self.at(100, 153 - h)

    def test_wake_presses_a_key_that_does_nothing(self):
        self.engine.command("wake")
        self.assertEqual(self.keys.down, ["WakeUp"])
        self.assertEqual(self.calls, [])

    def test_short_swipe_shows_the_panel(self):
        self.up(0, 8, 16)
        self.touch.swiped_up()
        self.up(24)
        self.lift()
        self.assertEqual(self.calls, ["panel"])
        self.assertEqual(self.keys.down, [])

    def test_going_on_opens_the_switcher_once(self):
        self.up(0, 8, 16)
        self.touch.swiped_up()
        self.up(24)
        self.assertFalse(self.engine.alt)
        self.up(26)
        self.assertTrue(self.engine.alt)
        self.up(50, 70, 90)
        self.lift()
        self.assertEqual(self.calls, ["panel"])
        self.assertEqual(self.keys.down, ["Alt", "Tab", "Shift", "Tab"])
        self.assertTrue(self.engine.alt)

    def test_a_flick_that_is_over_before_the_word_comes(self):
        self.up(0, 30, 80)
        self.lift()
        self.touch.swiped_up()
        self.assertEqual(self.calls, [])
        self.assertTrue(self.engine.alt)

    def test_a_second_short_swipe_is_the_panel_again(self):
        for _ in range(2):
            self.up(0, 16)
            self.touch.swiped_up()
            self.lift()
        self.assertEqual(self.calls, ["panel", "panel"])
        self.assertFalse(self.engine.alt)

    def test_a_short_swipe_does_not_count_on_into_the_next_touch(self):
        self.up(0, 16)
        self.touch.swiped_up()
        self.lift()
        self.at(50, 100)
        self.at(50, 20)       # a finger scrolling in the program
        self.lift()
        self.assertFalse(self.engine.alt)

    def test_swipe_up_closes_an_open_switcher(self):
        self.engine.overview(False)
        self.up(0, 16)
        self.touch.swiped_up()
        self.up(70)
        self.lift()
        self.assertFalse(self.engine.alt)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.keys.down[-1], "Esc")

    def test_the_keyboard_goes_before_the_switcher_comes(self):
        self.osk = True
        self.up(0, 16)
        self.touch.swiped_up()
        self.assertEqual(self.calls, ["panel"])
        self.up(60)
        self.assertEqual(self.calls, ["panel", "keyboard away"])

    def test_back(self):
        self.engine.back()
        self.assertEqual(self.keys.down, ["Back"])

    def test_back_closes_the_switcher_instead(self):
        self.engine.overview(False)
        self.engine.back()
        self.assertFalse(self.engine.alt)
        self.assertNotIn("Back", self.keys.down)

    def test_back_closes_the_launcher_instead(self):
        self.launcher = [42]
        self.engine.back()
        self.assertEqual(self.calls, ["kill 42"])
        self.assertEqual(self.keys.down, [])

    def test_back_closes_the_quick_panel_instead(self):
        self.quick = [43]
        self.engine.back()
        self.assertEqual(self.calls, ["kill 43"])
        self.assertEqual(self.keys.down, [])

    def test_with_the_packaged_labwc_as_before(self):
        self.ours = False
        self.up(0, 16, 70)
        self.lift()
        self.assertEqual(self.calls, ["panel"])
        self.assertFalse(self.engine.alt)
        self.up(0, 16)            # the panel is showing now
        self.lift()
        self.assertTrue(self.engine.alt)

    def test_no_double_swipe_with_our_labwc(self):
        self.up(0, 16, 70)        # and no word from labwc: over the keys, say
        self.lift()
        self.assertEqual(self.calls, [])
        self.assertFalse(self.engine.alt)

    def test_four_fingers_together(self):
        self.engine.command("fingers-together")
        self.assertTrue(self.engine.alt)
        self.assertEqual(self.keys.down, ["Alt", "Tab", "Shift", "Tab"])
        self.engine.command("fingers-together")
        self.assertFalse(self.engine.alt)
        self.assertEqual(self.keys.down[-1], "Esc")

    def test_the_keyboard_and_the_launcher_go_before_the_switcher_comes(self):
        self.osk, self.launcher = True, [42]
        self.engine.command("fingers-together")
        self.assertEqual(self.calls, ["kill 42", "keyboard away"])
        self.assertTrue(self.engine.alt)

    def test_the_quick_panel_goes_before_the_switcher_comes(self):
        for swipe in "fingers-together", "fingers-up":
            with self.subTest(swipe):
                self.calls.clear()
                self.quick = [43]
                self.engine.command(swipe)
                self.assertEqual(self.calls, ["kill 43"])
                self.assertTrue(self.engine.alt)
                self.engine.close(False)

    def test_a_tap_in_the_quick_panel_is_its_own_business(self):
        self.quick = [43]
        for closes in True, False:              # our labwc and the packaged one
            self.closes = closes
            self.engine.tapped("touch", 80)
            self.assertEqual(self.calls, [])

    def test_four_fingers_up_shows_both_desktops(self):
        self.osk = True
        self.engine.command("fingers-up")
        self.assertEqual(self.calls, ["keyboard away"])
        self.assertTrue(self.engine.alt and self.engine.wide)
        self.assertEqual(self.keys.down, ["Alt", "Ctrl", "Tab", "Shift", "Tab"])
        self.keys.down.clear()
        self.engine.command("fingers-up")         # it is open already
        self.assertTrue(self.engine.alt)
        self.assertEqual(self.keys.down, [])
        self.engine.command("fingers-down")
        self.assertFalse(self.engine.alt)
        self.assertEqual(self.keys.down, ["Esc"])

    def test_four_fingers_up_with_this_desktops_switcher_open(self):
        self.engine.overview(False)
        self.keys.down.clear()
        self.engine.command("fingers-up")
        self.assertEqual(self.keys.down, ["Esc", "Alt", "Ctrl", "Tab", "Shift", "Tab"])
        self.assertTrue(self.engine.wide)

    def test_four_fingers_up_again_after_every_way_it_can_end(self):
        for end in ("switcher-closed", "cancel", "fingers-down", "fingers-together"):
            self.engine.command("fingers-up")
            self.assertTrue(self.engine.alt, end)
            self.engine.command(end)
            self.assertFalse(self.engine.alt, end)
            self.keys.down.clear()
            self.engine.command("fingers-up")
            self.assertEqual(self.keys.down, ["Alt", "Ctrl", "Tab", "Shift", "Tab"], end)
            self.engine.command("cancel")

    def test_four_fingers_down_with_nothing_open(self):
        self.engine.command("fingers-down")
        self.assertEqual((self.calls, self.keys.down), ([], []))
        self.assertFalse(self.engine.alt)

    def test_four_fingers_to_a_side(self):
        self.engine.command("fingers-left")
        self.assertEqual(self.keys.down, ["Ctrl", "Alt", "Right"])
        self.keys.down.clear()
        self.engine.command("fingers-right")
        self.assertEqual(self.keys.down, ["Ctrl", "Alt", "Left"])
        self.assertFalse(self.engine.alt)

    def test_four_fingers_to_a_side_with_the_switcher_open(self):
        self.engine.overview(False)
        self.keys.down.clear()
        self.engine.command("fingers-left")
        self.assertEqual(self.keys.down, ["Esc", "Ctrl", "Alt", "Right"])
        self.assertFalse(self.engine.alt)

    def test_labwc_has_closed_the_switcher(self):
        self.engine.overview(False)
        self.keys.down.clear()
        self.engine.command("switcher-closed")
        self.assertFalse(self.engine.alt)
        self.assertIsNone(self.engine.deadline)
        self.assertEqual(self.keys.down, [])      # no Esc for the program
        self.engine.tapped("touch", 80)           # the same tap, seen here too
        self.assertEqual(self.keys.down, [])

    def test_a_tap_in_the_launcher_is_labwcs_business(self):
        self.launcher = [42]
        self.engine.tapped("touch", 80)
        self.assertEqual(self.calls, [])
        self.closes = False                       # the packaged one
        self.engine.tapped("touch", 80)
        self.assertEqual(self.calls, ["kill 42"])

    def test_a_long_press_while_the_quick_panel_is_open(self):
        """It has a long press of its own: no right-click, to nothing underneath either"""
        class Held:
            since = 100.0
            kind = "touch"

            def from_bottom(self):
                return 80
        self.quick = [43]
        for told in ("panel", 100.0), ("other", 100.0), ("", 0.0):
            self.assertEqual(self.g.pressed_on(Held(), told), "quick")
        self.quick = []
        self.assertEqual(self.g.pressed_on(Held(), ("other", 100.0)), "other")

    def test_what_a_long_press_is_on(self):
        g = self.g
        h = g.Hold.__new__(g.Hold)
        h.since = 100.0
        up = [0.0]
        h.from_bottom = lambda: up[0]
        g.panel_hidden = lambda: self.hidden

        def on(mm, *told):
            up[0] = mm
            return g.pressed_on(h, told or ("", 0.0))

        # labwc says it, wherever that is: here the panel above the keyboard
        self.osk, self.hidden = True, False
        for place in "panel", "list", "keyboard", "other":
            for mm in 3, 20, 47, 80:
                self.assertEqual(on(mm, place, 100.01), place)
        self.assertEqual(on(47, "panel", 99.9), "panel")      # its word came first
        self.hidden = True                                    # the strip it leaves
        self.assertEqual(on(0.5, "panel", 100.01), "other")
        # No word about this press: by the distance
        for osk, hidden, want in ((False, False, ["panel", "other", "other", "other"]),
                                  (False, True, ["other"] * 4),
                                  (True, True, ["keyboard", "keyboard", "other", "other"]),
                                  (True, False, ["panel", "keyboard", "keyboard", "other"])):
            self.osk, self.hidden = osk, hidden
            self.assertEqual([on(mm) for mm in (3, 20, 47, 80)], want)
            self.assertEqual([on(mm, "other", 90.0) for mm in (3, 20, 47, 80)], want)

    def test_what_labwc_says(self):
        g = load()
        with tempfile.TemporaryDirectory() as d:
            mark = os.path.join(d, "mark")
            real, g.glob.glob = g.glob.glob, lambda p: [mark]
            g.open = lambda p, *a: open(mark + ".comm" if p == "/proc/7/comm" else p, *a)
            try:
                with open(mark + ".comm", "w") as f:
                    f.write("labwc\n")
                for text, swipes, closes in (("7 closes-launcher\n", True, True),
                                             ("7 closes-launcher tells-place\n", True, True),
                                             ("7\n", True, False), ("", False, False),
                                             ("x\n", False, False)):
                    with open(mark, "w") as f:
                        f.write(text)
                    self.assertEqual((g.labwc_swipes(), g.labwc_closes_launcher()),
                                     (swipes, closes), text)
                with open(mark + ".comm", "w") as f:
                    f.write("sway\n")
                self.assertFalse(g.labwc_swipes())
            finally:
                g.glob.glob = real


if __name__ == "__main__":
    unittest.main()
