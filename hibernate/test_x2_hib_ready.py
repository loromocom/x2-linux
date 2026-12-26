"""Tests for x2-hib-ready (no hibernation between a rewritten start-up image and
the restart) and for those who ask it: systemd-hibernate.service, the sleep hook
and "x2-setting hibernate". Run on any machine:
    python3 -m unittest hibernate/test_x2_hib_ready.py

The programs run as they stand in the repository, with their system paths pointed
into a scratch folder.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = 1798208681          # when this session began, as in "btime" of /proc/stat
IMAGE = "/boot/vmlinuz.kpart"


def source(*path):
    with open(os.path.join(REPO, *path)) as f:
        return f.read()


def written_by_setup(path):
    """The file that setup-hardware.sh writes to this path."""
    text = source("setup-hardware.sh")
    start = text.index("\n", text.index("sudo tee %s >/dev/null <<'EOF'" % path)) + 1
    return text[start:text.index("\nEOF\n", start) + 1]


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-hib-ready-"))
        self.addCleanup(shutil.rmtree, self.dir)
        self.put("/proc/stat", "cpu  1 2 3\nbtime %d\nprocesses 5" % START)

    def put(self, path, text):
        os.makedirs(os.path.dirname(self.dir + path), exist_ok=True)
        with open(self.dir + path, "w") as f:
            f.write(text + "\n")

    def get(self, path):
        try:
            with open(self.dir + path) as f:
                return f.read().strip()
        except FileNotFoundError:
            return None

    def program(self, path, text):
        here = r"(?<![\w./-])/(?=(etc|run|sys|proc|boot|var/log|usr/local/sbin)/)"
        self.put(path, re.sub(here, lambda _: self.dir + "/", text))
        os.chmod(self.dir + path, 0o755)

    def image(self, written):
        self.put(IMAGE, "kernel")
        os.utime(self.dir + IMAGE, (written, written))

    def start(self, path, *words):
        env = dict(os.environ, PATH=self.dir + "/bin:" + os.environ["PATH"])
        return subprocess.run([self.dir + path, *words], env=env, text=True, timeout=60,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class Ready(Case):
    def setUp(self):
        super().setUp()
        self.program("/usr/local/sbin/x2-hib-ready", source("hibernate", "x2-hib-ready"))

    def asked(self):
        return self.start("/usr/local/sbin/x2-hib-ready")

    def test_image_older_than_the_start_is_ready(self):
        self.image(START - 100)
        done = self.asked()
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))

    def test_image_newer_than_the_start_is_refused(self):
        self.image(START + 100)
        done = self.asked()
        self.assertEqual((done.returncode, done.stdout), (1, ""))
        self.assertIn("Restart first.", done.stderr)

    def test_no_image_file_is_ready(self):
        self.assertEqual(self.asked().returncode, 0)


class Callers(Case):
    def test_unit_asks_before_detaching(self):
        unit = written_by_setup("/etc/systemd/system/systemd-hibernate.service")
        self.assertIn("\nExecStartPre=/usr/local/sbin/x2-hib-ready\n", unit)      # no "-": a refusal stops it
        self.assertLess(unit.index("x2-hib-ready\n"), unit.index("ExecStartPre=-/usr/local/sbin/x2-hib-quiesce"))

    def setting(self, ready):
        self.program("/usr/local/sbin/x2-setting", source("settings", "x2-setting"))
        self.put("/proc/cmdline", "quiet resume_offset=4096")
        self.put("/proc/swaps", "/swapfile file 8388604 0 10")
        self.program("/usr/local/sbin/x2-hib-ready", "#!/bin/sh\n" + ready)
        self.program("/bin/filefrag", "#!/bin/sh\necho '   0:        0..    2047:       4096..     6143:   2048:'\n")
        self.program("/bin/dmesg", "#!/bin/sh\nexit 0\n")
        self.program("/bin/systemctl", '#!/bin/sh\necho "$*" >> /run/asked\n')
        os.makedirs(self.dir + "/run", exist_ok=True)
        return self.start("/usr/local/sbin/x2-setting", "hibernate")

    def test_setting_passes_the_reason_on(self):
        done = self.setting("echo 'the reason' >&2; exit 1\n")
        self.assertEqual((done.returncode, done.stderr), (1, "the reason\n"))
        self.assertIsNone(self.get("/run/asked"))

    def test_setting_hibernates_when_ready(self):
        self.assertEqual(self.setting("exit 0\n").returncode, 0)
        self.assertEqual(self.get("/run/asked"), "hibernate")

    def sleep(self, ready):
        """The hook before a sleep on battery, with hibernation by itself on."""
        self.program("/hook", written_by_setup("/usr/lib/systemd/system-sleep/x2-battery-log"))
        for name in ("pgrep", "pkill", "systemctl", "systemd-run", "rfkill", "iw", "dmesg"):
            self.program("/bin/" + name, "#!/bin/sh\nexit 1\n")
        for name, value in (("status", "Discharging"), ("charge_now", "2000000"), ("charge_full", "3325000")):
            self.put("/sys/class/power_supply/sbs-12-000b/" + name, value)
        self.put("/etc/x2-auto-hibernate", "hours=24\npercent=15")
        self.put("/sys/class/rtc/rtc0/wakealarm", "")
        for folder in ("/var/log", "/run"):
            os.makedirs(self.dir + folder, exist_ok=True)
        if ready is not None:
            self.program("/usr/local/sbin/x2-hib-ready", "#!/bin/sh\nexit %d\n" % ready)
        self.start("/hook", "pre", "suspend")

    def test_hook_sets_no_alarm_when_refused(self):
        self.sleep(ready=1)
        self.assertEqual(self.get("/sys/class/rtc/rtc0/wakealarm"), "0")
        self.assertIsNone(self.get("/run/x2-ah-alarm"))

    def test_hook_sets_the_alarm_when_ready(self):
        for ready in (0, None):             # None: the program is not installed
            with self.subTest(ready):
                self.sleep(ready)
                self.assertRegex(self.get("/sys/class/rtc/rtc0/wakealarm"), r"^\+\d+$")
                self.assertIsNotNone(self.get("/run/x2-ah-alarm"))


if __name__ == "__main__":
    unittest.main()
