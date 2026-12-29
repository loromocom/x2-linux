"""Tests for the lines that the battery graphs need in the sleep log: the lid
(x2-switchd), the charger (x2-charge-cap watch), start and shutdown (x2-awake-log),
all written by setup-hardware.sh. Run on any machine:
    python3 -m unittest battery/test_x2_battery_lines.py

The programs run as they stand in the repository, with their system paths
pointed into a scratch folder that holds a made-up battery.
"""
import importlib.util
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(REPO, "charge-cap"), os.path.join(REPO, "awake-log")]
import x2_battery                                        # noqa: E402
import test_x2_awake_log as awake                        # noqa: E402
import test_x2_charge_cap as cap                         # noqa: E402

LOG = "/var/log/x2-sleep.log"
SWITCHD = "/usr/local/sbin/x2-switchd"
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ "
BATTERY = "/sys/class/power_supply/sbs-12-000b"


class Tablet(awake.ScreenFields):
    """The scratch tablet of the awake log's tests, without their tests."""
    def setUp(self):
        super().setUp()
        self.put(BATTERY + "/charge_now", "2880000")

    def lines(self):
        return self.get(LOG).splitlines()

    def assertLine(self, line, words):
        self.assertRegex(line, "^" + STAMP + re.escape(words) + "$")


for name in [n for n in dir(Tablet) if n.startswith("test_")]:
    setattr(Tablet, name, None)


class Lid(Tablet):
    def setUp(self):
        super().setUp()
        self.program(SWITCHD, awake.written_by_setup(SWITCHD))
        spec = importlib.util.spec_from_loader("x2_switchd", loader=None)
        self.switchd = importlib.util.module_from_spec(spec)
        with open(self.dir + SWITCHD) as f:
            exec(compile(f.read(), SWITCHD, "exec"), self.switchd.__dict__)
        self.lid = self.switchd.LidLog()

    def display(self, name, state):
        self.put("/sys/class/drm/%s/status" % name, state)

    def test_lid_line(self):
        self.lid.note(True)
        self.put(BATTERY + "/charge_now", "2820000")
        self.lid.note(False)
        first, second = self.lines()
        self.assertLine(first, "lid closed display=no charge_now_uAh=2880000 status=Discharging")
        self.assertLine(second, "lid open display=no charge_now_uAh=2820000 status=Discharging")

    def test_the_same_again_writes_nothing(self):
        for closed in (False, False, True, True, True):
            self.lid.note(closed)
        self.assertEqual(len(self.lines()), 2)

    def test_lid_line_with_a_display(self):
        self.display("card0-eDP-1", "connected")
        self.display("card0-DP-1", "disconnected")
        self.assertFalse(self.switchd.external_display())
        self.display("card0-DP-1", "connected")
        self.assertTrue(self.switchd.external_display())
        self.lid.note(True)
        self.assertLine(self.lines()[0], "lid closed display=yes charge_now_uAh=2880000 status=Discharging")

    def test_display_goes_while_closed(self):
        self.display("card0-DP-1", "connected")
        self.lid.note(True)
        self.display("card0-DP-1", "disconnected")
        self.lid.note(True)
        self.assertEqual([re.search("lid.*display=[a-z]+", x).group() for x in self.lines()],
                         ["lid closed display=yes", "lid closed display=no"])

    def test_display_comes_while_open(self):
        self.lid.note(False)
        self.display("card0-DP-1", "connected")
        self.lid.note(False)
        self.assertEqual(len(self.lines()), 1)

    def test_lid_log_that_cannot_be_written(self):
        os.makedirs(self.dir + LOG)
        self.lid.note(True)

    def test_battery_that_cannot_be_read(self):
        os.unlink(self.dir + BATTERY + "/charge_now")
        self.lid.note(True)
        self.assertLine(self.lines()[0], "lid closed display=no charge_now_uAh= status=Discharging")

    def test_written_before_the_lid_is_passed_on(self):
        """logind may put the tablet to sleep at once: the line has to be first."""
        source = awake.written_by_setup(SWITCHD)
        main = source[source.index("def main():"):]
        self.assertLess(main.index(".note(closed)"), main.index("emit(ui, SW_LID, closed)"))


class StartAndStop(Tablet):
    def run_log(self, word):
        done = self.run_program(awake.AWAKE, word)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_start_takes_the_snapshot(self):
        self.run_log("start")
        self.assertEqual(len(self.lines()), 1)
        self.assertLine(self.lines()[0], "start charge_now_uAh=2880000 status=Discharging")
        self.assertIn(" 2880000 Discharging", self.get("/run/x2-awake.snap"))

    def test_stop_writes_the_awake_lines(self):
        self.run_log("start")
        self.time_passes(3600)
        self.put(BATTERY + "/charge_now", "2640000")
        self.run_log("stop")
        self.assertEqual([x.split()[1] for x in self.lines()],
                         ["start", "awake", "awake-cpu", "awake-wake", "awake-irq", "stop"])
        self.assertIn("charge_used_uAh=240000 ", self.lines()[1])
        self.assertLine(self.lines()[-1], "stop charge_now_uAh=2640000 status=Discharging")

    def test_stop_without_a_snapshot(self):
        self.run_log("stop")
        self.assertEqual([x.split()[1] for x in self.lines()], ["stop"])

    def test_the_unit_leaves_no_process(self):
        unit = awake.written_by_setup("/etc/systemd/system/x2-awake-log.service")
        for line in ("Type=oneshot", "RemainAfterExit=yes", "ExecStart=/usr/local/sbin/x2-awake-log start",
                     "ExecStop=/usr/local/sbin/x2-awake-log stop", "WantedBy=multi-user.target"):
            self.assertIn(line + "\n", unit)
        with open(os.path.join(REPO, "setup-hardware.sh")) as f:
            setup = f.read()
        self.assertIn("systemctl enable x2-awake-log.service\n", setup)
        self.assertNotRegex(setup, r"systemctl (re)?start x2-awake-log|enable --now x2-awake-log")


class Charger(cap.Case):
    def setUp(self):
        super().setUp()
        os.makedirs(self.path("/var/log"))
        self.put(BATTERY + "/charge_now", "2760000")

    def lines(self):
        return [x for x in (self.get(LOG) or "").splitlines() if " charger " in x]

    def wait_for(self, count):
        self.eventually(lambda: len(self.lines()) >= count, "%d lines" % count)

    def test_charger_lines(self):
        self.watch()
        for n, on in ((2, False), (3, True), (4, False)):
            self.wait_for(n - 1)
            self.charger(on)
        self.wait_for(4)
        self.assertEqual([x.split()[2] for x in self.lines()], ["on", "off", "on", "off"])
        self.assertRegex(self.lines()[0], "^" + STAMP + "charger on charge_now_uAh=2760000 status=Charging$")

    def test_charger_unchanged_writes_nothing(self):
        self.watch()
        self.wait_for(1)
        self.some_polls()
        self.assertEqual(len(self.lines()), 1)


class Read(Tablet):
    def test_the_lines_are_read(self):
        """All five, in the form the tests above ask for."""
        found = x2_battery.stretches([
            "2026-06-01T08:00:00Z start charge_now_uAh=3000000 status=Discharging",
            "2026-06-01T08:30:00Z lid closed display=no charge_now_uAh=2880000 status=Discharging",
            "2026-06-01T08:50:00Z lid open display=no charge_now_uAh=2820000 status=Discharging",
            "2026-06-01T09:00:00Z charger on charge_now_uAh=2760000 status=Charging",
            "2026-06-01T09:30:00Z charger off charge_now_uAh=3060000 status=Charging",
            "2026-06-01T10:00:00Z stop charge_now_uAh=2940000 status=Discharging",
            "2026-06-01T12:00:00Z start charge_now_uAh=2940000 status=Discharging"])
        self.assertEqual([(s.kind, s.used) for s in found], [
            ("use", 120), ("closed", 60), ("use", 60), ("charging", -300), ("use", 120), ("off", 0)])


if __name__ == "__main__":
    unittest.main()
