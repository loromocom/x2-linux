"""Tests for x2-brightness, the brightness keys and sun mode. Run on any machine:
    python3 -m unittest settings/test_x2_brightness.py

The program is taken out of setup-lxqt.sh (step 8) and works on a made-up backlight.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Brightness(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="x2-brightness-")
        self.addCleanup(shutil.rmtree, self.dir)
        with open(REPO + "/setup-lxqt.sh") as f:
            script = re.search(r"tee /usr/local/bin/x2-brightness >/dev/null <<'EOF'\n(.*?\n)EOF\n", f.read(), re.S).group(1)
        self.assertIn("D=/sys/class/backlight/backlight\n", script)
        self.program = self.dir + "/x2-brightness"
        with open(self.program, "w") as f:
            f.write(script.replace("D=/sys/class/backlight/backlight\n", "D=%s\n" % self.dir))
        self.put("max_brightness", 1600)
        with open(self.dir + "/x2-osd", "w") as f:
            f.write("#!/bin/sh\n")          # the bar on the screen
        os.chmod(self.dir + "/x2-osd", 0o755)

    def put(self, name, value):
        with open("%s/%s" % (self.dir, name), "w") as f:
            f.write("%s\n" % value)

    def level(self):
        with open(self.dir + "/brightness") as f:
            return int(f.read())

    def run_with(self, *words):
        return subprocess.run(["sh", self.program, *words], check=True, text=True, stdout=subprocess.PIPE,
                              env={"PATH": self.dir + ":/usr/bin:/bin", "XDG_RUNTIME_DIR": self.dir}).stdout.strip()

    def test_sun_mode_goes_back_to_where_it_was(self):
        for before in 1, 64, 700, 1200:
            self.put("brightness", before)
            self.run_with("sun", "on")
            self.assertEqual((self.level(), self.run_with("sun")), (1600, "on"))
            self.run_with("sun", "off")
            self.assertEqual((self.level(), self.run_with("sun")), (before, "off"))

    def test_a_level_chosen_in_sun_mode_stays(self):
        self.put("brightness", 100)
        self.run_with("sun", "on")
        self.put("brightness", 500)
        self.run_with("sun", "off")
        self.assertEqual(self.level(), 500)

    def test_a_level_above_the_limit_does_not_stay(self):
        self.put("brightness", 100)
        self.run_with("sun", "on")
        self.run_with("down")
        self.assertEqual(self.level(), 1400)
        self.run_with("sun", "off")
        self.assertEqual(self.level(), 100)

    def test_on_twice(self):
        self.put("brightness", 100)
        self.run_with("sun", "on")
        self.run_with("sun", "on")
        self.run_with("sun", "off")
        self.assertEqual(self.level(), 100)

    def test_never_back_to_dark(self):
        self.put("brightness", 0)
        self.run_with("sun", "on")
        self.run_with("sun", "off")
        self.assertEqual(self.level(), 1)

    def test_nothing_or_nonsense_noted(self):
        """Switched on by the program before this one, which left an empty file"""
        for noted in "", "x", "5000":
            self.put("brightness", 1600)
            self.put("x2-sun", noted)
            self.run_with("sun", "off")
            self.assertEqual(self.level(), 1200)

    def test_off_when_it_was_not_on(self):
        self.put("brightness", 300)
        self.run_with("sun", "off")
        self.assertEqual(self.level(), 300)

    def test_keys(self):
        self.put("brightness", 400)
        self.run_with("up")
        self.assertEqual(self.level(), 500)
        self.run_with("down")
        self.run_with("down")
        self.assertEqual(self.level(), 300)
        self.put("brightness", 1200)
        self.run_with("up")
        self.assertEqual(self.level(), 1200)
        self.run_with("sun", "on")
        self.put("brightness", 1200)
        self.run_with("up")
        self.assertEqual(self.level(), 1400)


if __name__ == "__main__":
    unittest.main()
