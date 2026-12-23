"""Tests for the battery charge cap: x2-charge-cap and the sleep hook (both
written by setup-hardware.sh) and the cap's row in x2-settings. Run on any
machine:
    python3 -m unittest charge-cap/test_x2_charge_cap.py

The programs run as they stand in the repository, with their system paths
pointed into a scratch folder: made-up battery and charger files, and a
stand-in for ectool that answers as the tablet's embedded controller did when
it was tried by hand (log.md, 16 and 22 Dec 2026). Version 6642 has a limit
of its own (the "sustainer"), version 6581 has not.
"""
import importlib.util
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ECTOOL = r"""#!/bin/sh
D=/run/ec
AC=/sys/class/power_supply/CROS_USBPD_CHARGER0/online
echo "$*" >> $D/calls
[ -e $D/absent ] && { echo "Unable to establish host communication" >&2; exit 1; }
version=$(cat $D/version); mode=$(cat $D/mode); limit=$(cat $D/limit 2>/dev/null)
case "$*" in
"cmdversions 0x96")
    [ $version = 6642 ] && mask=6 || mask=2
    echo "Command 0x96 supports version mask 0x0000000$mask" ;;
"chargecontrol")
    [ $version = 6642 ] || { echo "ERROR: Old EC doesn't support GET." >&2; exit 1; }
    echo "Charge mode = $mode"
    echo "Battery sustainer = $limit" ;;
"chargecontrol normal")
    echo normal > $D/mode; echo "off (-1% ~ -1%)" > $D/limit ;;
"chargecontrol normal "*)
    [ $version = 6642 ] || { echo "ERROR: Old EC doesn't support sustainer." >&2; exit 1; }
    # From any other mode this only goes back to normal and drops the limit.
    if [ $mode = normal ]; then echo "on ($3% ~ $4%)" > $D/limit
    else echo normal > $D/mode; echo "off (-1% ~ -1%)" > $D/limit; fi ;;
"chargecontrol idle")
    [ -e $D/charger-pulled-now ] && echo 0 > $AC
    if [ -e $D/refuses-idle ] || [ "$(cat $AC)" = 0 ]; then echo "Is AC connected?" >&2; exit 1; fi
    echo idle > $D/mode; echo "off (-1% ~ -1%)" > $D/limit ;;
*)  echo "unknown command" >&2; exit 1 ;;
esac
"""


def written_by_setup(path):
    """The file that setup-hardware.sh writes to this path."""
    with open(os.path.join(REPO, "setup-hardware.sh")) as f:
        text = f.read()
    start = text.index("\n", text.index("sudo tee %s >/dev/null <<'EOF'" % path)) + 1
    return text[start:text.index("\nEOF\n", start) + 1]


class Case(unittest.TestCase):
    ec = "6581"

    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-charge-cap-"))
        self.watcher = None
        self.addCleanup(shutil.rmtree, self.dir)
        self.addCleanup(self.stop)
        self.program("/usr/local/sbin/ectool", ECTOOL)
        self.program("/usr/local/sbin/x2-charge-cap", written_by_setup("/usr/local/sbin/x2-charge-cap"))
        self.program("/bin/systemctl", "#!/bin/sh\necho active\n")
        self.put("/etc/x2-charge-cap.conf", "POLL=0.1")      # the range is left at the program's own
        self.put("/run/ec/version", self.ec)
        self.put("/run/ec/mode", "normal")
        self.put("/run/ec/limit", "off (-1% ~ -1%)")
        self.put("/sys/class/power_supply/CROS_USBPD_CHARGER1/online", "0")
        self.charger(True)
        self.battery(60)

    # the scratch tablet
    def path(self, path):
        return self.dir + path

    def put(self, path, text):
        os.makedirs(os.path.dirname(self.path(path)), exist_ok=True)
        with open(self.path(path) + ".new", "w") as f:
            f.write(text + "\n")
        os.rename(self.path(path) + ".new", self.path(path))

    def get(self, path):
        try:
            with open(self.path(path)) as f:
                return f.read().strip()
        except FileNotFoundError:
            return None

    def remove(self, path):
        os.unlink(self.path(path))

    def program(self, path, text):
        here = r"(?<![\w./-])/(?=(etc|run|sys|var/log|usr/local/sbin)/)"
        self.put(path, re.sub(here, lambda _: self.dir + "/", text))
        os.chmod(self.path(path), 0o755)

    def battery(self, percent, status="Charging"):
        self.put("/sys/class/power_supply/sbs-12-000b/status", status)
        self.put("/sys/class/power_supply/sbs-12-000b/capacity", str(percent))

    def charger(self, plugged):
        self.put("/sys/class/power_supply/CROS_USBPD_CHARGER0/online", "1" if plugged else "0")
        if not plugged:
            self.put("/run/ec/mode", "normal")               # the controller does this by itself

    # what came of it
    def mode(self):
        return self.get("/run/ec/mode")

    def limit(self):
        return self.get("/run/ec/limit")

    def state(self):
        return self.get("/run/x2-charge-cap.state")

    # the program under test
    def env(self):
        return dict(os.environ, PATH=self.path("/bin") + ":" + os.environ["PATH"])

    def run_cap(self, *words):
        return subprocess.run([self.path("/usr/local/sbin/x2-charge-cap"), *words], env=self.env(), text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)

    def watch(self):
        self.output = open(self.path("/output"), "w+")
        self.watcher = subprocess.Popen([self.path("/usr/local/sbin/x2-charge-cap"), "watch"], env=self.env(),
                                        stdout=self.output, stderr=subprocess.STDOUT, start_new_session=True)

    def stop(self):
        if self.watcher:
            # Together with the stand-in it may be running, which would go on
            # writing into the folder that is being cleared away.
            os.killpg(self.watcher.pid, signal.SIGKILL)
            self.watcher.wait()
            self.output.close()
            self.watcher = None

    def some_polls(self):
        time.sleep(0.6)

    def eventually(self, true, what, seconds=5):
        end = time.time() + seconds
        while time.time() < end:
            if true():
                return
            time.sleep(0.02)
        self.fail("%s: not within %d s (mode %s, limit %s, state %s, watcher %s)" % (
            what, seconds, self.mode(), self.limit(), self.state(),
            "ended with %s" % self.watcher.returncode if self.watcher and self.watcher.poll() is not None else "running"))


class ControllerWithoutLimit(Case):
    def test_watcher_takes_the_limit_over_and_stays(self):
        self.watch()
        self.eventually(lambda: self.state() == "watcher", "state")
        self.some_polls()
        self.assertIsNone(self.watcher.poll())

    def test_charges_to_80_holds_and_charges_again_below_75(self):
        self.battery(70)
        self.watch()
        self.eventually(lambda: self.state() == "watcher", "state")
        for percent, mode in ((70, "normal"), (79, "normal"), (80, "idle"), (78, "idle"), (75, "idle"),
                              (74, "normal"), (79, "normal"), (80, "idle")):
            self.battery(percent, "Charging" if mode == "normal" else "Not charging")
            self.some_polls()
            self.assertEqual(self.mode(), mode, "at %d%%" % percent)

    def test_weak_charger_inside_the_band_goes_on_charging(self):
        # Draining on the charger means something else here than with 6642.
        self.battery(76, "Discharging")
        self.watch()
        self.eventually(lambda: self.state() == "watcher", "state")
        self.some_polls()
        self.assertEqual(self.mode(), "normal")

    def test_full_battery_is_held_from_the_start(self):
        self.battery(100, "Full")
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 100%")

    def test_charges_again_after_a_time_on_battery(self):
        self.battery(85)
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 85%")
        self.charger(False)
        self.battery(78, "Discharging")
        self.some_polls()
        self.battery(78, "Charging")
        self.charger(True)
        self.some_polls()
        self.assertEqual(self.mode(), "normal")

    def test_hold_that_the_controller_dropped_is_set_again(self):
        self.battery(85)
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 85%")
        self.put("/run/ec/mode", "normal")
        self.battery(86, "Charging")
        self.eventually(lambda: self.mode() == "idle", "hold set again", 1.5)

    def test_refused_hold_is_reported_and_tried_again(self):
        self.put("/run/ec/refuses-idle", "")
        self.battery(90)
        self.watch()
        self.eventually(lambda: self.state() == "failed", "state while refused")
        self.some_polls()
        self.assertIsNone(self.watcher.poll())
        self.remove("/run/ec/refuses-idle")
        self.eventually(lambda: self.mode() == "idle" and self.state() == "watcher", "hold once accepted")

    def test_refused_repeat_of_the_hold_is_tried_again_at_once(self):
        # The hold is repeated now and then (every 20 polls); a refusal there
        # must not wait for the next round while the window says "not working".
        self.battery(85, "Not charging")
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 85%")
        self.put("/run/ec/refuses-idle", "")
        self.eventually(lambda: self.state() == "failed", "state once refused", 15)
        self.remove("/run/ec/refuses-idle")
        self.eventually(lambda: self.state() == "watcher", "state once accepted", 1.5)

    def test_charger_pulled_at_that_moment_is_no_failure(self):
        self.put("/run/ec/charger-pulled-now", "")
        self.battery(90)
        self.watch()
        self.eventually(lambda: "chargecontrol idle" in (self.get("/run/ec/calls") or ""), "hold tried")
        self.some_polls()
        self.assertEqual(self.state(), "watcher")
        self.assertNotIn("failed", self.get("/output"))

    def test_lifted_limit_charges_on_until_it_is_back(self):
        self.battery(90)
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 90%")
        self.run_cap("off")
        self.eventually(lambda: self.mode() == "normal", "charging once lifted")
        self.run_cap("on")
        self.eventually(lambda: self.mode() == "idle", "hold once back")

    def test_controller_that_answers_late_at_boot(self):
        self.put("/run/ec/absent", "")
        self.battery(90)
        self.watch()
        self.some_polls()
        self.remove("/run/ec/absent")
        self.eventually(lambda: self.mode() == "idle" and self.state() == "watcher", "hold", 8)

    def test_status_succeeds_and_names_the_state(self):
        # setup-hardware.sh ends its step with it, under "set -e".
        self.put("/run/x2-charge-cap.state", "watcher")
        status = self.run_cap("status")
        self.assertEqual(status.returncode, 0, status.stdout)
        self.assertIn("watcher", status.stdout)

    def test_status_gives_the_controllers_own_reason(self):
        self.assertIn("Old EC doesn't support GET", self.run_cap("status").stdout)
        self.put("/run/ec/absent", "")
        self.assertIn("Unable to establish host communication", self.run_cap("status").stdout)


class ControllerWithLimit(Case):
    ec = "6642"

    def test_its_own_limit_is_set(self):
        self.watch()
        self.eventually(lambda: self.state() == "ec", "state")
        self.assertEqual(self.limit(), "on (75% ~ 80%)")

    def test_its_own_limit_is_set_when_it_answers_late(self):
        self.put("/run/ec/absent", "")
        self.watch()
        self.some_polls()
        self.remove("/run/ec/absent")
        self.eventually(lambda: self.state() == "ec" and self.limit() == "on (75% ~ 80%)", "limit", 8)

    def test_held_at_80_and_given_its_limit_back_below_75(self):
        self.battery(80)
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 80%")
        self.battery(74, "Not charging")
        self.eventually(lambda: self.mode() == "normal" and self.limit() == "on (75% ~ 80%)", "limit below 75%", 8)
        self.assertEqual(self.state(), "ec")

    def test_draining_on_the_charger_is_stopped(self):
        # Left alone, 6642 runs the tablet from the battery from 80% down to 75%.
        self.battery(78, "Discharging")
        self.watch()
        self.eventually(lambda: self.mode() == "idle", "hold at 78%")


class BeforeASleep(Case):
    """x2-charge-cap sleep: nobody watches during a sleep."""

    def before_sleep(self, percent, state="watcher"):
        self.battery(percent)
        if state:
            self.put("/run/x2-charge-cap.state", state)
        self.assertEqual(self.run_cap("sleep").returncode, 0)

    def test_held_from_75_on(self):
        self.before_sleep(75)
        self.assertEqual(self.mode(), "idle")

    def test_charges_on_below_75(self):
        self.before_sleep(74)
        self.assertEqual(self.mode(), "normal")

    def test_lifted_limit_charges_on(self):
        self.run_cap("off")
        self.before_sleep(90)
        self.assertEqual(self.mode(), "normal")

    def test_controllers_own_limit_is_left_alone(self):
        self.put("/run/ec/version", "6642")
        self.put("/run/ec/limit", "on (75% ~ 80%)")
        self.before_sleep(78, state="ec")
        self.assertEqual((self.mode(), self.limit()), ("normal", "on (75% ~ 80%)"))

    def test_no_watcher_no_hold(self):
        self.before_sleep(90, state=None)
        self.assertEqual(self.mode(), "normal")

    def test_on_battery_the_controller_is_not_asked(self):
        self.charger(False)
        self.before_sleep(90)
        self.assertIsNone(self.get("/run/ec/calls"))


class WhenTheWatcherStops(Case):
    """x2-charge-cap stopped: run by systemd however the watcher ended."""

    def test_held_from_75_on_and_no_longer_claimed(self):
        self.battery(77)
        self.put("/run/x2-charge-cap.state", "watcher")
        self.assertEqual(self.run_cap("stopped").returncode, 0)
        self.assertEqual(self.mode(), "idle")
        self.assertIsNone(self.state())

    def test_below_75_it_charges_on(self):
        self.battery(74)
        self.put("/run/ec/mode", "idle")
        self.assertEqual(self.run_cap("stopped").returncode, 0)
        self.assertEqual(self.mode(), "normal")

    def test_controllers_own_limit_goes_on_without_it(self):
        self.put("/run/ec/version", "6642")
        self.put("/run/ec/mode", "idle")
        self.put("/run/x2-charge-cap.state", "ec")
        self.assertEqual(self.run_cap("stopped").returncode, 0)
        self.assertEqual((self.limit(), self.state()), ("on (75% ~ 80%)", "ec"))

    def test_lifted_limit_stays_lifted(self):
        for version in ("6581", "6642"):
            with self.subTest(version):
                self.put("/run/ec/version", version)
                self.put("/run/ec/mode", "idle")
                self.battery(90)
                self.put("/run/x2-charge-cap.off", "")
                self.assertEqual(self.run_cap("stopped").returncode, 0)
                self.assertEqual((self.mode(), self.limit()), ("normal", "off (-1% ~ -1%)"))


class SleepHook(Case):
    """The hook in /usr/lib/systemd/system-sleep, with stand-ins around it."""

    def setUp(self):
        super().setUp()
        self.program("/hook", written_by_setup("/usr/lib/systemd/system-sleep/x2-battery-log"))
        self.program("/usr/local/sbin/x2-charge-cap", '#!/bin/sh\necho "$*" >> /run/asked\n')
        for name in ("pgrep", "pkill", "systemctl", "systemd-run", "rfkill", "iw", "dmesg"):
            self.program("/bin/" + name, "#!/bin/sh\nexit 1\n")
        os.makedirs(self.path("/var/log"))

    def hook(self, *words):
        subprocess.run([self.path("/hook"), *words], env=self.env(), check=True, timeout=30,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def test_cap_is_told_before_a_sleep_only(self):
        self.hook("pre", "suspend")
        self.assertEqual(self.get("/run/asked"), "sleep")
        self.hook("post", "suspend")
        self.assertEqual(self.get("/run/asked"), "sleep")

    def test_cap_is_told_before_a_hibernation(self):
        self.hook("pre", "hibernate")
        self.assertEqual(self.get("/run/asked"), "sleep")


class SettingsRow(Case):
    """The "Charge limit" row of Tablet settings: its switch and its note."""

    def row(self, state=None, lifted=False):
        loader = SourceFileLoader("x2_settings", os.path.join(REPO, "settings", "x2-settings"))
        window = importlib.util.module_from_spec(importlib.util.spec_from_loader("x2_settings", loader))
        loader.exec_module(window)
        window.CAPSTATE = self.path("/run/x2-charge-cap.state")
        window.CAPOFF = self.path("/run/x2-charge-cap.off")
        if state:
            self.put("/run/x2-charge-cap.state", state)
        if lifted:
            self.put("/run/x2-charge-cap.off", "")
        row, = (r for _, group in window.rows() for r in group if r[1] == "charge")
        return row[4](), window.text(row[3])

    def test_failed_says_not_working(self):
        on, note = self.row("failed")
        self.assertTrue(on)
        self.assertRegex(note, "^Not working.*100%")

    def test_no_watcher_says_not_working(self):
        self.assertRegex(self.row()[1], "^Not working.*100%")

    def test_watcher_says_what_it_cannot_do(self):
        on, note = self.row("watcher")
        self.assertTrue(on)
        self.assertRegex(note, "(?i)asleep.*100%")
        self.assertNotIn("Not working", note)

    def test_controllers_own_limit_has_no_reservation(self):
        note = self.row("ec")[1]
        self.assertNotRegex(note, "(?i)not working|asleep")

    def test_lifted_limit_shows_off_whatever_the_state(self):
        for state in ("ec", "watcher", "failed", None):
            with self.subTest(state):
                on, note = self.row(state, lifted=True)
                self.assertFalse(on)
                self.assertNotIn("Not working", note)


if __name__ == "__main__":
    unittest.main()
