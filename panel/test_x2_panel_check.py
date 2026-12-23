"""Tests for x2-panel-check with stand-ins for the panel, the session bus and
LXQt's session. Run on any machine:
    python3 -B -m unittest panel/test_x2_panel_check.py
"""
import os
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.path.join(HERE, "x2-panel-check")
NAME = "org.kde.StatusNotifierWatcher"
OWNED = "The name %s is owned by :1.7" % NAME
GONE = "The name %s does not have an owner" % NAME

# The stand-ins keep their state in files: panels (process numbers), bus (the
# clients), calls (what was asked of the session, with the time), slept.
TOOLS = {
    "gdbus": """
        [ "$*" = "monitor --session --dest %s --object-path /x2" ] || exit 64
        cat events""" % NAME,
    "pgrep": """
        [ "$*" = "-u $(id -u) -x lxqt-panel" ] || exit 64
        cat panels; [ -s panels ]""",
    "busctl": """
        case "$*" in
            "--user list --no-legend") [ -e bus-fails ] && exit 1; cat bus ;;
            "--user call org.lxqt.session /LXQtSession org.lxqt.session "*"Module s lxqt-panel.desktop")
                [ -e no-session ] && exit 1
                echo "$6 $(cat slept)" >> calls; sh ./$6 ;;
            *) exit 64 ;;
        esac""",
    "sleep": """
        echo $(($(cat slept) + $1)) > slept
        if [ -e hook ]; then sh ./hook "$(cat slept)"; fi""",
}
STOP = ": > panels"
START = "echo 101 > panels; echo ':1.9 101 lxqt-panel user' >> bus"


class PanelCheck(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        os.mkdir(os.path.join(self.dir, "bin"))
        for name, body in TOOLS.items():
            p = os.path.join(self.dir, "bin", name)
            with open(p, "w") as f:
                f.write('#!/bin/sh\ncd "$X2_TEST" || exit 70\n' + body + "\n")
            os.chmod(p, 0o755)
        self.put(panels="100\n", bus=":1.1 9 lxqt-session user\n", slept="0\n", calls="",
                 stopModule=STOP, startModule=START)

    def put(self, **files):
        for name, text in files.items():
            with open(os.path.join(self.dir, name.replace("_", "-")), "w") as f:
                f.write(text)

    def get(self, name):
        with open(os.path.join(self.dir, name)) as f:
            return f.read()

    def run_check(self, *lines):
        self.put(events="".join(x + "\n" for x in lines))
        r = subprocess.run(["/bin/sh", PROGRAM], capture_output=True, text=True, timeout=20,
                           env={"PATH": os.path.join(self.dir, "bin") + ":/usr/bin:/bin", "X2_TEST": self.dir})
        self.assertEqual(r.stderr.replace("x2-panel-check: the session bus is gone\n", ""), "")
        self.out, self.code = r.stdout, r.returncode
        return [(c.split()[0], int(c.split()[1])) for c in self.get("calls").splitlines()]

    def test_panel_that_lost_the_bus_is_started_again(self):
        calls = self.run_check(OWNED, GONE)
        self.assertEqual([c for c, _ in calls], ["stopModule", "startModule"])
        self.assertIn("panel 100 lost the session bus", self.out)
        self.assertIn("started again as 101", self.out)

    def test_waits_before_it_acts(self):
        self.assertEqual(self.run_check(OWNED, GONE)[0], ("stopModule", 10))

    def test_connected_panel_is_left_alone(self):
        self.put(bus=":1.7 100 lxqt-panel user\n")
        self.assertEqual(self.run_check(OWNED), [])

    def test_tray_switched_off_but_panel_still_connected(self):
        self.put(bus=":1.1 9 lxqt-session user\n:1.7 100 lxqt-panel user\n")
        self.assertEqual(self.run_check(OWNED, GONE), [])

    def test_number_of_another_client_is_not_taken_for_the_panel(self):
        self.put(bus=":1.100 1000 lxqt-session user\n:1.2 9 100 user\n")
        self.assertEqual(len(self.run_check(OWNED, GONE)), 2)

    def test_panel_that_ended(self):
        self.put(hook=": > panels")
        self.assertEqual(self.run_check(OWNED, GONE), [])

    def test_no_panel_at_all(self):
        self.put(panels="")
        self.assertEqual(self.run_check(GONE), [])

    def test_panel_started_again_by_someone_else(self):
        self.put(hook="echo 102 > panels")       # not on the bus yet
        self.assertEqual(self.run_check(OWNED, GONE), [])

    def test_check_that_starts_late(self):
        self.assertEqual(len(self.run_check(GONE)), 2)

    def test_bus_does_not_answer(self):
        self.put(bus_fails="")
        self.assertEqual(self.run_check(OWNED, GONE), [])

    def test_bus_list_empty(self):
        self.put(bus="")
        self.assertEqual(self.run_check(OWNED, GONE), [])

    def test_session_does_not_answer(self):
        self.put(no_session="")
        self.assertEqual(self.run_check(OWNED, GONE), [])
        self.assertIn("session does not answer", self.out)
        self.assertNotIn("started again", self.out)

    def test_panel_that_does_not_end_gets_no_second_one(self):
        self.put(stopModule=":")
        self.assertEqual([c for c, _ in self.run_check(OWNED, GONE)], ["stopModule"])
        self.assertIn("did not end", self.out)

    def test_panel_that_ends_slowly(self):
        self.put(stopModule=":", hook='[ "$1" -lt 14 ] || grep -q 101 panels || : > panels')
        self.assertEqual([c for c, _ in self.run_check(OWNED, GONE)], ["stopModule", "startModule"])
        self.assertIn("started again as 101", self.out)

    def test_new_panel_that_does_not_reach_the_bus(self):
        self.put(startModule="echo 101 > panels")
        self.run_check(OWNED, GONE)
        self.assertIn("not on the session bus", self.out)
        self.assertNotIn("started again as", self.out)

    def test_at_most_once_a_minute(self):
        self.put(startModule="echo 101 > panels")  # lost again at once
        starts = [t for c, t in self.run_check(OWNED, GONE, OWNED, GONE, OWNED, GONE) if c == "startModule"]
        self.assertEqual(len(starts), 3)
        self.assertTrue(all(b - a >= 60 for a, b in zip(starts, starts[1:])), starts)

    def test_goes_on_after_a_panel_that_ended(self):
        # First the panel ends and another starts, then that one is cut off.
        self.put(hook='[ "$1" -gt 20 ] || echo 102 > panels')
        self.assertEqual(self.run_check(OWNED, GONE, OWNED, GONE)[0], ("stopModule", 20))
        self.assertIn("panel 102 lost the session bus", self.out)

    def test_end_of_the_bus_is_a_failure_so_systemd_starts_it_again(self):
        self.run_check(OWNED)
        self.assertNotEqual(self.code, 0)


if __name__ == "__main__":
    unittest.main()
