"""Tests for the fingerprint reader while the display is off: x2-idle (here) and
x2-lock (written by setup-lxqt.sh). Run on any machine:
    python3 -m unittest idle/test_x2_idle.py

Both programs run as they stand in the repository, with the system's paths
pointed into a scratch folder and stand-ins for the display (wlopm), the reader
(fprintd-verify) and the lockers. The stand-in for the reader says what the real
one said when it was tried by hand (log.md, 28 Dec 2026).
"""
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WLOPM = r"""#!/bin/sh
echo "wlopm $*" >> $D/calls
case "$1" in
--off) echo off > $D/display ;;
--on)  echo on > $D/display ;;
"")    echo "eDP-1 $(cat $D/display)" ;;
esac
"""
# Waits until the test puts a finger down (the file "finger").
READER = r"""#!/bin/sh
echo "reader" >> $D/calls
echo $$ >> $D/readers
[ -e $D/broken ] && { echo "No devices available"; exit 1; }
echo "Verify started!"
echo "Verifying: right-index-finger"
while :; do
    if [ -e $D/finger ]; then
        said=$(cat $D/finger); rm -f $D/finger
        echo "Verify result: $said"
        case "$said" in *"(not done)") ;; *) exit 1 ;; esac
    fi
    sleep 0.05
done
"""
PGREP = r"""#!/bin/sh
for name; do :; done
[ -e $D/running-$name ]
"""
SWAYLOCK = r"""#!/bin/sh
echo swaylock >> $D/calls
: > $D/running-swaylock
i=0
while [ ! -e $D/unlock ] && [ $i -lt 100 ]; do sleep 0.05; i=$((i + 1)); done
rm -f $D/running-swaylock
"""
PKILL = r"""#!/bin/sh
case "$1" in
-USR1) echo unlock >> $D/calls; : > $D/unlock ;;
-P)    exec /usr/bin/pkill "$@" ;;
esac
"""
# Keeps the command it is to run when the time is up, and waits to be ended.
SWAYIDLE = r"""#!/bin/sh
printf '%s\n' "$3" > $D/after-15
exec sleep 30
"""
CONF = "[General]\nenableIdlenessWatcher=true\n" \
       "monitorIdlenessACTime=@Variant(\\0\\0\\0\\xf\\0\\x1\\xd4\\xc0)\n" \
       "monitorIdlenessBatteryTime=@Variant(\\0\\0\\0\\xf\\0\\0\\xea" + "`" + ")\n"


class Scratch(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-idle-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        for name, text in (("wlopm", WLOPM), ("fprintd-verify", READER), ("pgrep", PGREP)):
            self.program("bin/" + name, text)
        self.program("bin/timeout", "#!/bin/sh\nshift\nexec \"$@\"\n")
        self.put("display", "on")
        self.put("calls", "")
        self.put("conf", CONF)
        self.put("switches", "mode=tablet\nlid=open\n")
        self.put("power/charger/type", "USB")
        self.put("power/charger/online", "1")
        self.env = dict(os.environ, D=self.dir, HOME=self.dir, XDG_RUNTIME_DIR=self.dir,
                        XDG_CONFIG_HOME=self.dir + "/config", XDG_CACHE_HOME=self.dir + "/cache",
                        X2_IDLE_CONF=self.dir + "/conf",
                        PATH=self.dir + "/bin:/usr/bin:/bin:/usr/sbin:/sbin")
        self.ctl = None

    def put(self, name, text):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".new", "w") as f:
            f.write(text)
        os.rename(path + ".new", path)

    def get(self, name):
        try:
            with open(os.path.join(self.dir, name)) as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def program(self, name, text):
        for real, ours in (("/run/x2-gestures/ctl", "/ctl"), ("/run/x2-switchd/state", "/switches"),
                           ("/sys/class/power_supply", "/power"), ("/run/x2-fp-wake", "/fp-wake"),
                           ("/run/x2-last-resume", "/last-resume"), ("/sys/class/drm", "/drm"),
                           ("/proc/", "/proc/")):
            text = text.replace(real, self.dir + ours)
        self.put(name, text)
        os.chmod(os.path.join(self.dir, name), 0o755)

    def until(self, what, seconds=4):
        end = time.time() + seconds
        while time.time() < end:
            if what():
                return True
            time.sleep(0.03)
        return False

    def calls(self, word):
        return [c for c in self.get("calls").splitlines() if c.startswith(word)]


class DisplayOff(Scratch):
    def setUp(self):
        super().setUp()
        with open(os.path.join(REPO, "idle/x2-idle")) as f:
            self.program("bin/x2-idle", f.read())
        self.service(True)
        self.addCleanup(self.away)

    def service(self, there):
        """The gestures' service, which presses a key when it is told "wake"."""
        path = self.dir + "/ctl"
        if self.ctl is not None:
            os.close(self.ctl)
            self.ctl = None
        if os.path.exists(path):
            os.unlink(path)
        if there:
            os.mkfifo(path)
            self.ctl = os.open(path, os.O_RDWR | os.O_NONBLOCK)

    def told(self):
        """What the service has been told; a key press switches the display on."""
        try:
            words = os.read(self.ctl, 100).decode().split()
        except BlockingIOError:
            return []
        if "wake" in words:
            self.idle("on")
        return words

    def idle(self, *args):
        return subprocess.run([self.dir + "/bin/x2-idle", *args], env=self.env, timeout=10,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode

    def off(self, seconds="120"):
        self.idle("off", seconds)
        pid = self.get("x2-idle-reader.pid").strip()
        if pid:
            self.put("proc/%s/comm" % pid, "x2-idle\n")

    def alive(self):
        n = 0
        for pid in self.get("readers").split():
            try:
                os.kill(int(pid), 0)
                n += 1
            except ProcessLookupError:
                pass
        return n

    def away(self):
        self.idle("leave-reader")
        for pid in self.get("readers").split():
            try:
                os.kill(int(pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
        self.service(False)

    def listening(self):
        return self.until(lambda: self.alive() == 1)

    def touched(self, said):
        self.put("finger", said)
        words = []
        self.until(lambda: words.extend(self.told()) or words, 2)
        return words

    def test_reader_listens_when_the_display_goes_off(self):
        self.off()
        self.assertEqual(self.get("display").strip(), "off")
        self.assertTrue(self.listening())

    def test_enrolled_finger_wakes_the_display(self):
        self.off()
        self.assertTrue(self.listening())
        self.assertEqual(self.touched("verify-match (done)"), ["wake"])
        self.assertEqual(self.get("display").strip(), "on")

    def test_any_finger_wakes_it_nothing_is_locked(self):
        for said in ("verify-no-match (done)", "verify-retry-scan (not done)"):
            with self.subTest(said):
                self.off()
                self.assertTrue(self.listening())
                self.assertEqual(self.touched(said), ["wake"])

    def test_reader_is_left_when_the_display_comes_on(self):
        self.off()
        self.assertTrue(self.listening())
        self.idle("on")
        self.assertTrue(self.until(lambda: self.alive() == 0))
        time.sleep(2.5)                       # and no new wait is begun
        self.assertEqual(self.alive(), 0)
        self.assertEqual(self.get("x2-idle-reader.pid"), "")

    def test_only_one_wait_when_both_times_pass(self):
        self.off()
        self.assertTrue(self.listening())
        self.off("300")
        self.assertTrue(self.until(lambda: len(self.get("readers").split()) == 2))
        self.assertTrue(self.until(lambda: self.alive() == 1))

    def test_time_of_the_other_power_source_does_nothing(self):
        self.off("60")
        time.sleep(0.3)
        self.assertEqual(self.get("display").strip(), "on")
        self.assertEqual(self.get("readers"), "")

    def test_lock_screen_has_the_reader_itself(self):
        for locker in ("swaylock", "peanutbutter"):
            with self.subTest(locker):
                self.put("running-" + locker, "")
                self.off()
                time.sleep(0.3)
                self.assertEqual(self.get("display").strip(), "off")
                self.assertEqual(self.get("readers"), "")
                os.unlink(self.dir + "/running-" + locker)

    def test_switches_in_the_settings_window(self):
        for flag in ("no-fingerprint", "no-fingerprint-wake"):
            with self.subTest(flag):
                self.put("config/x2-lock/" + flag, "")
                self.off()
                time.sleep(0.3)
                self.assertEqual(self.get("display").strip(), "off")
                self.assertEqual(self.get("readers"), "")
                os.unlink(self.dir + "/config/x2-lock/" + flag)

    def test_closed_lid_keeps_the_display_off_and_the_reader_ready(self):
        self.off()
        self.assertTrue(self.listening())
        self.put("switches", "mode=laptop\nlid=closed\n")
        self.assertEqual(self.touched("verify-no-match (done)"), [])
        self.assertEqual(self.get("display").strip(), "off")
        self.assertTrue(self.listening())
        self.put("switches", "mode=laptop\nlid=open\n")
        self.assertEqual(self.touched("verify-match (done)"), ["wake"])

    def test_broken_reader_is_given_up(self):
        self.put("broken", "")
        self.off()
        self.assertTrue(self.until(lambda: len(self.get("readers").split()) == 3, 9))
        time.sleep(2.5)
        self.assertEqual(len(self.get("readers").split()), 3)
        self.assertEqual(self.get("display").strip(), "off")

    def test_without_the_service_the_display_still_comes_on(self):
        self.off()
        self.assertTrue(self.listening())
        self.service(False)
        self.put("finger", "verify-match (done)")
        self.assertTrue(self.until(lambda: self.get("display").strip() == "on"))
        self.assertTrue(self.until(lambda: self.alive() == 0))

    def test_service_that_does_not_know_the_word(self):
        self.off()
        self.assertTrue(self.listening())
        self.put("finger", "verify-match (done)")   # the word is never acted on
        self.assertTrue(self.until(lambda: self.get("display").strip() == "on"))

    def test_wake_with_the_display_on_presses_nothing(self):
        self.idle("wake")
        self.assertEqual(self.told(), [])

    def test_number_taken_by_another_program_is_left_alone(self):
        other = subprocess.Popen(["sleep", "30"])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        self.put("x2-idle-reader.pid", "%d\n" % other.pid)
        self.put("proc/%d/comm" % other.pid, "firefox\n")
        self.idle("on")
        self.assertIsNone(other.poll())


def lock_program():
    with open(os.path.join(REPO, "setup-lxqt.sh")) as f:
        text = f.read()
    start = text.index("\n", text.index("sudo tee /usr/local/bin/x2-lock >/dev/null <<'EOF'")) + 1
    return text[start:text.index("\nEOF\n", start) + 1]


class UnansweredWake(Scratch):
    """Back to sleep when nothing was touched for 15 s after a wake. The time
    stands still with the session, so one begun before a hibernation can end in
    the second after it (log.md, 2 Jan 2027)."""

    def setUp(self):
        super().setUp()
        self.program("bin/x2-lock", lock_program())
        self.program("bin/systemctl", "#!/bin/sh\necho \"systemctl $*\" >> $D/calls\n")
        self.program("bin/swayidle", SWAYIDLE)
        self.put("power/charger/online", "0")
        self.addCleanup(self.end)

    def end(self):
        os.kill(int(self.get("x2-lock-resleep.pid")), signal.SIGKILL)

    def resumed(self, seconds):
        """What the sleep hook notes at a resume, so many seconds from now."""
        self.put("last-resume", "%d\n" % (time.time() + seconds))

    def run_(self, *command):
        subprocess.run(command, env=self.env, timeout=10, check=True, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def wake(self):
        """A watch begins; returns what it will run when the time is up."""
        self.put("after-15", "")
        self.run_(self.dir + "/bin/x2-lock", "wake-idle")
        self.assertTrue(self.until(lambda: self.get("after-15").endswith("\n")))
        return self.get("after-15")

    def time_is_up(self, command):
        self.run_("sh", "-c", command)
        return self.calls("systemctl")

    def test_sleeps_again_after_the_wake(self):
        self.resumed(-1)
        self.assertEqual(self.time_is_up(self.wake()), ["systemctl suspend"])

    def test_sleeps_again_when_it_began_in_the_second_of_the_resume(self):
        watch = self.wake()
        self.put("last-resume", watch.split()[-1] + "\n")
        self.assertEqual(self.time_is_up(watch), ["systemctl suspend"])

    def test_sleeps_again_without_a_record_of_the_resume(self):
        self.assertEqual(self.time_is_up(self.wake()), ["systemctl suspend"])

    def test_time_from_before_a_hibernation_does_nothing(self):
        watch = self.wake()
        self.resumed(5)
        self.assertEqual(self.time_is_up(watch), [])

    def test_time_from_before_it_does_nothing_beside_a_new_one(self):
        old = self.wake()
        time.sleep(1.1)
        self.resumed(0)
        new = self.wake()
        self.assertEqual(self.time_is_up(old), [])
        self.assertEqual(self.time_is_up(new), ["systemctl suspend"])


class Locked(Scratch):
    """The lock screen has the reader; its display may be off as well."""

    def setUp(self):
        super().setUp()
        self.program("bin/x2-lock", lock_program())
        self.program("bin/swaylock", SWAYLOCK)
        self.program("bin/pkill", PKILL)
        self.program("bin/x2-idle", "#!/bin/sh\necho \"x2-idle $*\" >> $D/calls\n")
        self.lock = subprocess.Popen([self.dir + "/bin/x2-lock"], env=self.env,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        self.addCleanup(self.end)
        self.assertTrue(self.until(lambda: self.get("readers") and self.calls("swaylock")))

    def end(self):
        self.put("unlock", "")
        self.lock.wait(10)

    def order(self):
        return [c for c in self.get("calls").splitlines() if c != "swaylock"]

    def test_takes_the_reader_over_first(self):
        self.assertEqual(self.order()[:2], ["x2-idle leave-reader", "reader"])

    def test_match_switches_the_display_on_and_unlocks(self):
        self.put("finger", "verify-match (done)")
        self.assertEqual(self.lock.wait(10), 0)
        self.assertEqual(self.order()[2:], ["x2-idle wake", "unlock"])

    def test_wrong_finger_shows_the_lock_screen(self):
        self.put("finger", "verify-no-match (done)")
        self.assertTrue(self.until(lambda: len(self.calls("reader")) == 2))
        self.assertEqual(self.order()[2:], ["x2-idle wake", "reader"])
        self.assertIsNone(self.lock.poll())


if __name__ == "__main__":
    unittest.main()
