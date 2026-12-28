"""Tests for the edge swipes of the touchscreen in x2-gestures (written by
setup-hardware.sh). Run on any machine:
    python3 -m unittest gestures/test_x2_gestures_edges.py

The program runs as it stands in the repository, without its devices: a made-up
finger on a screen of 233 x 155 mm, and a keyboard that notes what it is told.
labwc's part, which finger is a swipe at all, is tested by labwc/test-x2-edge.c.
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
        self.ours, self.hidden, self.osk, self.launcher = True, True, False, []
        g.log = lambda msg: None
        g.time.sleep, self.sleep = (lambda s: None), g.time.sleep
        g.orientation = lambda: "normal"
        g.labwc_swipes = lambda: self.ours
        g.osk_visible = lambda: self.osk
        g.osk_hide = lambda: self.calls.append("keyboard away")
        g.panel_reveal = self.reveal
        g.launcher_pids = lambda: self.launcher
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


if __name__ == "__main__":
    unittest.main()
