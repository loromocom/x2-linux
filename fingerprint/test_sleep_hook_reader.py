"""Tests for the fingerprint reader's part of the sleep hook (x2-battery-log,
written by setup-hardware.sh). Run on any machine:
    python3 -m unittest fingerprint/test_sleep_hook_reader.py

The hook runs as it stands in the repository, with its system paths pointed
into a scratch folder and a stand-in for ectool that answers as the reader's
controller did when it was tried by hand (log.md, 17 and 23 Dec 2026).
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = "/usr/lib/systemd/system-sleep/x2-battery-log"

ECTOOL = r"""#!/bin/sh
D=/run/fp
echo "$*" >> $D/calls
[ "$1" = --name=cros_fp ] || exit 1
[ -e $D/absent ] && { echo "Unable to establish host communication" >&2; exit 1; }
case "$2 $3" in
"fpmode match") echo 0x40 > $D/mode ;;
"fpmode reset") echo 0x0 > $D/mode ;;
"fpmode ") ;;
"fpstats ")
    echo "FP stats (t0=$(cat $D/t0) us):"
    echo "Last capture time:  0 us"
    echo "Last matching time: 0 us (finger: $(cat $D/finger))"
    exit 0 ;;
*)  exit 1 ;;
esac
[ "$(cat $D/mode)" = 0x40 ] && echo "FP mode: (0x40) match " || echo "FP mode: (0x0) "
"""


def hook_text():
    with open(os.path.join(REPO, "setup-hardware.sh")) as f:
        text = f.read()
    start = text.index("\n", text.index("sudo tee %s >/dev/null <<'EOF'" % HOOK)) + 1
    return text[start:text.index("\nEOF\n", start) + 1]


class ReaderInSleep(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-fp-hook-"))
        self.addCleanup(shutil.rmtree, self.dir)
        self.program("/usr/local/sbin/ectool", ECTOOL)
        self.program("/hook", hook_text())
        # Nothing of the machine the test runs on may be looked at or stopped.
        for name in ("pkill", "systemctl", "systemd-run", "rfkill", "iw"):
            self.program("/bin/" + name, "#!/bin/sh\nexit 0\n")
        self.program("/bin/pgrep", "#!/bin/sh\nexit 1\n")
        os.makedirs(self.dir + "/var/log")
        self.put("/run/fp/mode", "0x0")
        self.put("/run/fp/t0", "0")
        self.put("/run/fp/finger", "-1")
        self.locked(True)
        self.lid("open")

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
        here = r"(?<![\w./-])/(?=(etc|run|sys|var/log|usr/local/sbin)/)"
        self.put(path, re.sub(here, lambda _: self.dir + "/", text))
        os.chmod(self.dir + path, 0o755)

    def lid(self, state):
        self.put("/run/x2-switchd/state", "mode=laptop\nlid=%s\ntablet_mode=off\nbase=attached" % state)

    def locked(self, wants_touch):
        """The lock screen's mark: a touch may wake and unlock."""
        mark = "/run/user/10000/x2-lock-fpwake"
        if wants_touch:
            self.put(mark, "1")
        else:
            os.unlink(self.dir + mark)

    def finger(self, number):
        """A read by the controller during the sleep; it ends the wait."""
        self.put("/run/fp/t0", "123456")
        self.put("/run/fp/finger", str(number))
        self.put("/run/fp/mode", "0x0")

    def hook(self, when, what="suspend"):
        """Runs the hook and returns its line in the sleep log as a dict."""
        env = dict(os.environ, PATH=self.dir + "/bin:" + os.environ["PATH"])
        subprocess.run([self.dir + "/hook", when, what], env=env, timeout=60,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        lines = [l for l in self.get("/var/log/x2-sleep.log").splitlines() if " %s %s " % (when, what) in l]
        return dict(w.split("=", 1) for w in lines[-1].split() if "=" in w)

    def mode(self):
        return self.get("/run/fp/mode")

    # lid open: as before
    def test_open_and_locked_the_reader_is_armed(self):
        line = self.hook("pre")
        self.assertEqual((self.mode(), line["fp_wake"], line["fp_mode"]), ("0x40", "armed", "0x40"))

    def test_open_the_wake_touch_is_told_to_the_lock_screen(self):
        for finger, word in ((0, "match"), (-1, "nomatch")):
            self.put("/run/fp/t0", "0")
            self.hook("pre")
            self.finger(finger)
            self.assertEqual(self.hook("post")["fp_wake"], word)
            self.assertEqual(self.get("/run/x2-fp-wake").split()[0], word)

    def test_open_without_a_lock_that_wants_it_the_reader_is_left_alone(self):
        self.locked(False)
        self.put("/run/fp/mode", "0x40")
        self.assertEqual(self.hook("pre")["fp_wake"], "-")
        self.assertEqual(self.mode(), "0x40")

    # lid closed
    def test_closed_the_reader_is_not_armed(self):
        self.lid("closed")
        line = self.hook("pre")
        self.assertEqual((self.mode(), line["fp_wake"], line["fp_mode"]), ("0x0", "lid", "0x0"))
        self.assertNotIn("--name=cros_fp fpmode match", self.get("/run/fp/calls"))

    def test_closed_the_lock_screens_own_wait_is_ended(self):
        self.lid("closed")
        self.put("/run/fp/mode", "0x40")
        self.assertEqual(self.hook("pre")["fp_mode"], "0x0")

    def test_closed_also_without_a_lock_that_wants_the_touch(self):
        self.lid("closed")
        self.locked(False)
        self.put("/run/fp/mode", "0x40")
        line = self.hook("pre")
        self.assertEqual((self.mode(), line["fp_wake"]), ("0x0", "lid"))

    def test_after_a_closed_sleep_the_lock_screen_is_told_nothing(self):
        self.put("/run/x2-fp-wake", "match 1")               # left from the sleep before
        self.lid("closed")
        self.hook("pre")
        self.finger(0)
        self.assertEqual(self.hook("post")["fp_wake"], "-")
        self.assertIsNone(self.get("/run/x2-fp-wake"))

    def test_open_again_after_a_closed_sleep_it_is_armed_again(self):
        self.lid("closed")
        self.hook("pre")
        self.hook("post")
        self.lid("open")
        self.assertEqual(self.hook("pre")["fp_wake"], "armed")
        self.assertEqual(self.mode(), "0x40")

    # what may be missing
    def test_without_a_lid_state_it_is_armed_as_with_an_open_lid(self):
        os.unlink(self.dir + "/run/x2-switchd/state")
        self.assertEqual(self.hook("pre")["fp_wake"], "armed")

    def test_a_reader_that_does_not_answer_does_not_stop_the_hook(self):
        self.put("/run/fp/absent", "")
        for state in ("open", "closed"):
            self.lid(state)
            self.assertEqual(self.hook("pre")["fp_wake"], "-")

    def test_before_a_hibernation_the_reader_is_left_alone(self):
        for state in ("open", "closed"):
            self.lid(state)
            self.assertEqual(self.hook("pre", "hibernate")["fp_wake"], "-")
        self.assertNotRegex(self.get("/run/fp/calls"), "fpmode (match|reset)")


if __name__ == "__main__":
    unittest.main()
