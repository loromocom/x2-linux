"""Tests for "Battery use" and the lid's switch in Tablet settings (x2-settings,
tab Power). Run on any machine:
    python3 -m unittest settings/test_x2_settings_battery.py

The figures themselves are tested in battery/; here it is what the window makes
of them, with the made-up log battery/example.log and a scratch folder.
"""
import io
import contextlib
import importlib.util
import os
import shutil
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(REPO, "battery", "example.log")
LASTS = ("lasts-use", "lasts-mix", "lasts-asleep")
BEFORE = ("battery", "charge", "sleep", "hibernate", "awake", "idle", "resleep", "cover-sleep", "bt-sleep",
          "last-wake", "sleeps")                # the tab as it was: all of it stays


def load(**env):
    """The program as a module, with these variables set while it loads."""
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        loader = SourceFileLoader("x2_settings", os.path.join(REPO, "settings", "x2-settings"))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(module)
    finally:
        for k, v in old.items():
            os.environ.pop(k) if v is None else os.environ.update({k: v})
    return module


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-settings-"))
        self.addCleanup(shutil.rmtree, self.dir)
        self.put("battery/charge_full", "3400000")
        self.put("battery/charge_now", "2000000")
        self.put("battery/status", "Discharging")

    def put(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
        return path

    def window(self, log=EXAMPLE, **env):
        """With X2_SETTINGS_TEST=battery, unless told otherwise."""
        w = load(**{"X2_SETTINGS_TEST": "battery", "X2_SLEEP_LOG": log, "X2_BATTERY_DIR": self.dir + "/battery", **env})
        w.CONFIG = self.dir + "/config"
        w.CAPOFF = self.dir + "/x2-charge-cap.off"
        return w

    def power(self, w):
        """{ID: row} of the tab Power."""
        return {r[1]: r for name, items in w.rows() if name == "Power" for r in items if r[0] != "group"}


class BatteryUse(Case):
    def test_rows_from_the_example(self):
        w = self.window()
        rows = self.power(w)
        self.assertRegex(w.describe(rows["battery-use"]), r"^Battery use: \d+% \(\d+ mAh\) in the last 24 hours$")
        self.assertRegex(w.describe(rows["lasts-use"]), r"^In use without a pause: \d+ h now, \d+ h from 80%, \d+ h from full$")
        self.assertRegex(w.describe(rows["lasts-mix"]), r"^As in the last 7 days: .* from full\. Hibernated time is not counted$")
        self.assertRegex(w.describe(rows["lasts-asleep"]), r"^Asleep: 8% a day")

    def test_titles_are_the_ones_of_the_analysis(self):
        w = self.window()
        w.battery_use()
        self.assertEqual([self.power(w)[i][2] for i in LASTS],
                         [t for t, _ in w.battery_module().estimate_rows(None, None)])

    def test_cap_lifted(self):
        w = self.window()
        open(w.CAPOFF, "w").close()
        self.assertNotIn("80%", w.describe(self.power(w)["lasts-use"]))

    def test_rows_without_a_log(self):
        for log in (self.dir + "/none.log", self.put("empty.log", "")):
            with self.subTest(log):
                w = self.window(log)
                rows = self.power(w)
                self.assertEqual(w.describe(rows["battery-use"]), "Battery use: Nothing recorded yet")
                self.assertEqual([w.describe(rows[i]).split(": ")[1] for i in LASTS], ["Not enough use on battery yet"] * 3)

    def test_a_graph_that_cannot_be_made_leaves_the_window(self):
        """Without cairo for Python, say: the words stay, and the other tabs."""
        w = self.window()

        class Broken:
            def chart(self, _on_day):
                raise ImportError("cairo")
        w.battery_module = lambda name="x2_battery": Broken()
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(w.battery_chart(None), (None, None))
        self.assertIn("cairo", said.getvalue())
        whole = Broken()
        whole.chart = lambda on_day: ("chart", on_day)
        w.battery_module = lambda name="x2_battery": whole
        self.assertEqual(w.battery_chart(1), (whole, ("chart", 1)))

    def test_battery_that_cannot_be_read(self):
        shutil.rmtree(self.dir + "/battery")
        w = self.window()
        self.assertEqual(w.describe(self.power(w)["battery-use"]), "Battery use: The battery cannot be read")

    def test_read_once_until_the_log_changes(self):
        log = shutil.copy(EXAMPLE, self.dir + "/some.log")
        w = self.window(log)
        first = w.battery_use()
        self.assertIs(w.battery_use(), first)
        with open(log, "a") as f:
            f.write("2026-06-08T20:45:00Z post suspend charge_now_uAh=2205000 status=Discharging\n")
        self.assertIsNot(w.battery_use(), first)
        self.assertEqual(w.battery_use()["found"][-1].kind, "asleep")

    def test_running_stretch_every_30_seconds(self):
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 600))
        w = self.window(self.put("some.log", now + " post suspend charge_now_uAh=2040000 status=Discharging\n"),
                        X2_SETTINGS_TEST="")
        w.SLEEPLOG, w.BAT = self.dir + "/some.log", self.dir + "/battery"
        first = w.battery_use()
        self.assertEqual((first["found"][-1].kind, first["found"][-1].used), ("use", 40))
        self.put("battery/charge_now", "1990000")
        self.assertIs(w.battery_use(), first)
        w._use["read"] -= 31
        self.assertEqual(w.battery_use()["found"][-1].used, 50)

    def test_the_graph_is_drawn_again_only_when_it_has_moved(self):
        """24 hours are some 560 pixels: one of them is two and a half minutes."""
        log = shutil.copy(EXAMPLE, self.dir + "/some.log")
        w = self.window(log)
        first = w.battery_use()
        w._use["read"] -= 31
        again = w.battery_use()
        self.assertIsNot(again, first)
        self.assertEqual(again["mark"], first["mark"])
        with open(log, "a") as f:
            f.write("2026-06-08T20:45:00Z post suspend charge_now_uAh=2205000 status=Discharging\n")
        self.assertNotEqual(w.battery_use()["mark"], first["mark"])

    def test_without_the_modules(self):
        w = self.window()
        w.BATTERY_CODE = (self.dir + "/none",)
        self.assertEqual(set(self.power(w)), set(BEFORE) | {"lid-sleep"})

    def test_power_rows_are_all_still_there(self):
        self.assertEqual(set(self.power(self.window())), set(BEFORE) | {"battery-use", "lid-sleep", *LASTS})


class Lid(Case):
    FILE = "config/lxqt/lxqt-powermanagement.conf"

    def setUp(self):
        super().setUp()
        self.w = self.window()
        self.asked = 0
        self.logind("handle-power-key")

    def logind(self, held):
        """What the programs hold, from now on."""
        def out(*cmd):
            self.asked += 1
            return 's "%s"\n' % held if held and cmd[-1] == "BlockInhibited" else ""
        self.w.out = out
        self.w._lid["read"] = 0

    def test_lid_switch_reads_logind(self):
        self.assertTrue(self.w.lid_sleeps())
        self.logind("handle-power-key:handle-lid-switch")
        self.assertFalse(self.w.lid_sleeps())

    def test_logind_is_asked_once_for_the_switch_and_its_note(self):
        self.w.lid_sleeps()
        self.w.lid_note()
        self.assertEqual(self.asked, 1)
        self.w._lid["read"] -= 2
        self.w.lid_sleeps()
        self.assertEqual(self.asked, 2)

    def test_logind_does_not_answer(self):
        self.logind("")
        self.put(self.FILE, "[General]\nenableLidWatcher=true\n")
        self.assertFalse(self.w.lid_sleeps())
        self.logind("")
        self.put(self.FILE, "[General]\nenableLidWatcher=false\n")
        self.assertTrue(self.w.lid_sleeps())

    def written(self, before, on):
        path = self.put(self.FILE, before)
        self.w.set_lid_sleeps(on)
        with open(path) as f:
            return f.read()

    def test_lid_switch_writes_the_file(self):
        full = "[General]\nenableIdlenessWatcher=true\nenableLidWatcher=%s\nidlenessTime=@Variant(\\0)\n\n[Other]\na=b\n"
        self.assertEqual(self.written(full % "true", True), full % "false")
        self.assertEqual(self.written(full % "false", False), full % "true")
        self.assertEqual(self.written("[General]\na=b\n", True), "[General]\nenableLidWatcher=false\na=b\n")
        self.assertEqual(self.written("[Other]\na=b\n", True), "[Other]\na=b\n[General]\nenableLidWatcher=false\n")

    def test_lid_switch_without_a_file(self):
        self.w.set_lid_sleeps(True)
        with open(os.path.join(self.dir, self.FILE)) as f:
            self.assertEqual(f.read(), "[General]\nenableLidWatcher=false\n")
        self.assertEqual(os.listdir(os.path.join(self.dir, "config/lxqt")), ["lxqt-powermanagement.conf"])

    def test_lid_switch_shows_what_was_asked(self):
        """LXQt takes a few seconds to let go of the lid, or to take it."""
        self.logind("handle-lid-switch")
        self.w.set_lid_sleeps(True)
        self.assertTrue(self.w.lid_sleeps())
        self.w._lid["until"] -= 9
        self.assertFalse(self.w.lid_sleeps())

    def test_note_says_what_off_means(self):
        row = self.power(self.w)["lid-sleep"]
        self.assertEqual(self.w.text(row[3]), "Not while an external display is connected")
        self.logind("handle-lid-switch")
        self.assertEqual(self.w.text(row[3]), "Closing the lid does nothing; the idle time still applies")


if __name__ == "__main__":
    unittest.main()
