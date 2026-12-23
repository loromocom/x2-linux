"""Tests for the screen fields of the awake log: x2-awake-log and the check of
the sleep hook (both written by setup-hardware.sh). Run on any machine:
    python3 -m unittest awake-log/test_x2_awake_log.py

The programs run as they stand in the repository, with their system paths
pointed into a scratch folder that holds made-up counters and a backlight.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AWAKE = "/usr/local/sbin/x2-awake-log"
HOOK = "/usr/lib/systemd/system-sleep/x2-battery-log"
BACKLIGHT = "/sys/class/backlight/backlight/brightness"


def written_by_setup(path):
    """The file that setup-hardware.sh writes to this path."""
    with open(os.path.join(REPO, "setup-hardware.sh")) as f:
        text = f.read()
    head = re.search(r"sudo tee %s >/dev/null <<'(\w+)'\n" % re.escape(path), text)
    return text[head.end():text.index("\n%s\n" % head.group(1), head.end()) + 1]


class ScreenFields(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-awake-"))
        self.addCleanup(shutil.rmtree, self.dir)
        self.program(AWAKE, written_by_setup(AWAKE))
        for name in ("pkill", "systemctl", "systemd-run", "rfkill", "iw"):
            self.program("/bin/" + name, "#!/bin/sh\nexit 0\n")
        self.program("/bin/pgrep", '#!/bin/sh\nfor n; do :; done\ngrep -qsx -- "$n" /run/processes\n')
        os.makedirs(self.dir + "/var/log")
        self.running()
        self.put("/sys/class/power_supply/sbs-12-000b/charge_now", "2000000")
        self.put("/sys/class/power_supply/sbs-12-000b/status", "Discharging")
        self.put("/proc/interrupts", "           CPU0\n 13:  5  GICv3 arch_timer")
        self.cpu(1000)
        self.backlight(400)

    def put(self, path, text):
        os.makedirs(os.path.dirname(self.dir + path), exist_ok=True)
        with open(self.dir + path, "w") as f:
            f.write(text + "\n")

    def get(self, path):
        try:
            with open(self.dir + path) as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def program(self, path, text):
        here = r"(?<![\w./-])/(?=(etc|run|sys|var/log|usr/local/sbin)/|proc/(stat|interrupts)\b)"
        self.put(path, re.sub(here, lambda _: self.dir + "/", text))
        os.chmod(self.dir + path, 0o755)

    def cpu(self, ticks):
        self.put("/proc/stat", "cpu  %d 0 0 %d 0 0 0 0 0 0" % (ticks, ticks * 9))

    def backlight(self, value):
        self.put(BACKLIGHT, str(value))

    def running(self, *names):
        self.put("/run/processes", "\n".join(names))

    def run_program(self, path, *words):
        env = dict(os.environ, PATH=self.dir + "/bin:" + os.environ["PATH"],
                   X2_AWAKE_STATE=self.dir + "/run/x2-awake.snap", X2_AWAKE_LOG=self.dir + "/var/log/x2-sleep.log")
        return subprocess.run([self.dir + path, *words], env=env, timeout=60, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def wake(self):
        self.run_program(AWAKE, "snap")

    def settle(self):
        """The check that the sleep hook makes 8 s after a wake."""
        self.run_program(AWAKE, "light")

    def time_passes(self, seconds=100):
        snap = self.get("/run/x2-awake.snap")
        self.put("/run/x2-awake.snap", re.sub(r"(?m)^T (\d+)", lambda m: "T %d" % (int(m[1]) - seconds), snap).rstrip("\n"))
        self.cpu(2000)

    def sleep(self):
        """Returns the awake line that the sleep writes."""
        self.run_program(AWAKE, "report")
        lines = [l for l in self.get("/var/log/x2-sleep.log").splitlines() if " awake " in l]
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    # brightness
    def test_brightness_at_the_wake_and_at_the_sleep(self):
        self.wake()
        self.time_passes()
        self.backlight(800)
        self.assertRegex(self.sleep(), r" backlight=400>800 ")

    def test_dimmed_at_the_wake_and_lit_again_a_moment_later(self):
        self.backlight(16)
        self.wake()
        self.backlight(400)
        self.settle()
        self.time_passes()
        self.backlight(16)
        line = self.sleep()
        self.assertRegex(line, r" backlight=400>16 ")
        self.assertRegex(line, r" awake secs=10[0-2] .* busy=10\.0% ")   # the other counters are still there

    def test_darkest_step_and_off_are_values_too(self):
        self.backlight(0)
        self.wake()
        self.time_passes()
        self.backlight(1)
        self.assertRegex(self.sleep(), r" backlight=0>1 ")

    def test_snapshot_from_before_the_change_has_no_brightness(self):
        self.wake()
        self.put("/run/x2-awake.snap", re.sub(r"(?m)^L .*\n", "", self.get("/run/x2-awake.snap")).rstrip("\n"))
        self.time_passes()
        line = self.sleep()
        self.assertNotIn("backlight", line)
        self.assertIn(" vnc=off", line)

    def test_no_backlight_at_all(self):
        os.unlink(self.dir + BACKLIGHT)
        self.wake()
        self.settle()
        self.time_passes()
        self.assertNotIn("backlight", self.sleep())

    def test_the_later_reading_needs_a_snapshot(self):
        self.settle()
        self.assertEqual(self.get("/run/x2-awake.snap"), "")

    # screen sharing and night light
    def test_screen_sharing_and_night_light(self):
        for names, words in (((), "vnc=off nightlight=off"), (("wayvnc",), "vnc=on nightlight=off"),
                             (("x2-nightlight",), "vnc=off nightlight=on"),
                             (("wayvnc", "x2-nightlight"), "vnc=on nightlight=on")):
            self.put("/var/log/x2-sleep.log", "")
            self.cpu(1000)
            self.wake()
            self.time_passes()
            self.running(*names)
            self.assertTrue(self.sleep().endswith(" " + words), words)

    def test_what_the_line_had_before_is_unchanged(self):
        self.wake()
        self.time_passes()
        self.put("/sys/class/power_supply/sbs-12-000b/charge_now", "1990000")
        self.assertRegex(self.sleep(), r"^\S+Z awake secs=10[0-2] charge_used_uAh=10000 avg_mA=3\d\d "
                                       r"status=Discharging>Discharging busy=10\.0% listed=\d+% idle:")

    # the hook
    def test_the_check_after_a_wake_takes_the_later_reading(self):
        self.program(HOOK, written_by_setup(HOOK))
        self.program(AWAKE, '#!/bin/sh\necho "$*" >> /run/asked\n')
        self.run_program(HOOK, "check")
        self.assertEqual(self.get("/run/asked").split(), ["light"])
        self.assertIn(" resume-check ", self.get("/var/log/x2-sleep.log"))


if __name__ == "__main__":
    unittest.main()
