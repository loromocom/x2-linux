"""Tests for "Updates" in Tablet settings (x2-settings, tab Help). Run on any machine:
    python3 -m unittest settings/test_x2_settings_updates.py

The window itself is not opened: these are the functions that its rows show, fed
with states as x2-update writes them.
"""
import datetime
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGE = {"action": "Upgrading", "name": "busybox", "old": "1.38.0-r9", "new": "1.38.0-r13"}
XKB = {"action": "Downgrading", "name": "xkeyboard-config", "old": "99992.48-r0", "new": "2.49-r0"}
IMAGE_NOTE = "A new kernel. The kernel partition is rewritten; restart soon afterwards."


def load(name):
    loader = SourceFileLoader(name.replace("-", "_"), os.path.join(REPO, "settings", name))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def ago(days):
    """That many days back, at noon here, as x2-update writes a time."""
    noon = datetime.datetime.now().replace(hour=12, minute=0, second=0, microsecond=0) - datetime.timedelta(days=days)
    return noon.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def last(**changes):
    return {"when": "2026-12-26T12:00:00Z", "count": 14, "image": False, "problems": [], "notes": [],
            "finished": True, **changes}


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-settings-"))
        self.addCleanup(shutil.rmtree, self.dir)
        self.w = load("x2-settings")
        self.w.UPDATE_STATE = self.dir + "/state.json"
        self.w.restart_waits = lambda: False
        self.w.cameras_stale = lambda: False

    def state(self, **changes):
        """A state as x2-update writes it: its own empty one, and these changes."""
        s = {**load("x2-update").EMPTY, "checked": ago(0), **changes}
        with open(self.w.UPDATE_STATE, "w") as f:
            json.dump(s, f)
        return s

    def note(self, **changes):
        self.state(**changes)
        return self.w.updates_note(self.w.updates(), time.time())


class Note(Case):
    def test_no_state(self):
        for text in (None, "", "{torn", "[]"):
            with self.subTest(text):
                if text is not None:
                    with open(self.w.UPDATE_STATE, "w") as f:
                        f.write(text)
                self.assertEqual(self.w.updates(), {})
                self.assertEqual(self.w.updates_note({}, time.time()), "Not checked yet")

    def test_available(self):
        self.assertEqual(self.note(changes=[CHANGE] * 14), "14 available, no restart needed. Checked today")
        self.assertEqual(self.note(changes=[CHANGE] * 3, kernel=True, image=True),
                         "3 available, with a new kernel: restart afterwards. Checked today")
        self.assertEqual(self.note(changes=[CHANGE], image=True, checked=ago(1)),
                         "1 available, restart afterwards. Checked yesterday")

    def test_up_to_date(self):
        self.assertEqual(self.note(checked=ago(3)), "Up to date. Checked 3 days ago")

    def test_never_checked(self):
        self.assertEqual(self.note(checked=""), "Not checked yet")

    def test_error_is_shown_as_it_is(self):
        text = "Could not check: The package servers could not be reached."
        self.assertEqual(self.note(error=text), text)

    def alive(self, yes):
        self.w.update_alive = lambda s: yes

    def test_at_work(self):
        self.alive(True)
        self.assertEqual(self.note(phase="checking", pid=7), "Looking for updates")
        self.assertEqual(self.note(phase="installing", pid=7, step="copying the start-up image"),
                         "Installing: copying the start-up image")

    def test_died_on_the_way(self):
        self.alive(False)
        words = "The last update did not finish. See the log"
        self.assertEqual(self.note(phase="installing", pid=7, step="installing 3 packages"), words)
        self.assertEqual(self.note(last=last(finished=False)), words)
        self.assertEqual(self.note(phase="checking", pid=7, checked=""), "Not checked yet")

    def test_restart_waits(self):
        self.w.restart_waits = lambda: True
        self.assertEqual(self.note(last=last(image=True)), "Restart to finish")

    def test_a_problem_goes_before_the_restart(self):
        self.w.restart_waits = lambda: True
        note = self.note(last=last(problems=["Do not restart; see the log."]))
        self.assertIn("Do not restart", note)
        self.assertNotIn("Restart to finish", note)
        self.assertFalse(self.w.WHEN["updates-restart"]())

    def test_problems_show_without_a_new_image_too(self):
        note = self.note(last=last(problems=["The service x ran before and does not run now."]))
        self.assertIn("The service x", note)

    def test_problems_leave_the_first_row_after_a_restart(self):
        self.w.restarted_since = lambda when: True
        self.assertEqual(self.note(last=last(problems=["The service x ran before."])), "Up to date. Checked today")

    def test_restarted_since(self):
        self.w.read = lambda path, default="": "cpu 1 2\nbtime 1798286400\nprocesses 3"     # 12:00:00Z
        self.assertFalse(self.w.restarted_since("2026-12-26T12:00:01Z"))
        self.assertTrue(self.w.restarted_since("2026-12-26T11:59:59Z"))
        self.w.read = lambda path, default="": default
        self.assertFalse(self.w.restarted_since("2026-12-26T11:59:59Z"))

    def test_the_reason_of_a_refusal_is_not_hidden(self):
        why = "Connect the charger: the battery is below 30%."
        for changes in ({"last": last(finished=False)}, {"last": last(problems=["x failed."])}):
            with self.subTest(changes):
                self.assertIn(why, self.note(error=why, **changes))
        self.w.restart_waits = lambda: True
        self.assertIn(why, self.note(error=why))

    def test_a_settled_one_is_no_longer_unfinished(self):
        self.assertEqual(self.note(last=last(finished=False, settled=True)), "Up to date. Checked today")

    def test_restart_recommended(self):
        self.assertEqual(self.note(changes=[CHANGE], restart=True), "1 available, restart recommended. Checked today")

    def test_only_an_empty_list_is_up_to_date(self):
        self.alive(False)
        for changes in ({"last": last(problems=["x"])}, {"error": "x"}, {"checked": ""}, {"changes": [CHANGE]}, {"phase": "installing", "pid": 7},
                        {"last": last(finished=False)}):
            with self.subTest(changes):
                self.assertNotIn("up to date", self.note(**changes).lower())


class Question(Case):
    def question(self, **changes):
        return self.w.updates_question(self.state(changes=[CHANGE] * 2, **changes))

    def test_ordinary(self):
        heading, text = self.question()
        self.assertEqual(heading, "Install 2 updates?")
        self.assertNotIn("kernel partition", text)
        self.assertNotIn("Restart afterwards", text)

    def test_one(self):
        self.assertEqual(self.w.updates_question(self.state(changes=[CHANGE]))[0], "Install 1 update?")

    def test_image(self):
        _, text = self.question(image=True, kernel=True, notes=[IMAGE_NOTE, "labwc 0.20.4, may be lost: night light."])
        self.assertIn("rewrites the kernel partition", text)
        self.assertIn("Restart afterwards", text)
        self.assertIn("night light", text)
        self.assertNotIn(IMAGE_NOTE, text)          # said once


class LastUpdate(Case):
    def test_texts(self):
        for given, words in ((None, "None from here yet"),
                             (last(), "26 Dec, 14 packages, all checks passed"),
                             (last(count=1), "26 Dec, 1 package, all checks passed"),
                             (last(problems=["x.service has failed.", "y"]), "26 Dec, 14 packages. x.service has failed."),
                             (last(finished=False), "26 Dec, 14 packages. It did not finish"),
                             (last(finished=False, problems=["Do not restart."]),
                              "26 Dec, 14 packages. It did not finish. Do not restart."),
                             (last(finished=False, settled=True),
                              "26 Dec, 14 packages. It was interrupted, but nothing is left to install")):
            with self.subTest(words):
                self.assertEqual(self.w.last_update_note(self.state(last=given)), words)

    def test_while_it_runs(self):
        self.w.update_alive = lambda s: True
        s = self.state(phase="installing", pid=7, last=last(finished=False))
        self.assertEqual(self.w.last_update_note(s), "26 Dec, 14 packages, under way")


class Rows(Case):
    def row(self, name):
        found, = (r for tab, items in self.w.rows() if tab == "Help" for r in items if r[1] == name)
        return found

    def shown(self, **changes):
        self.state(**changes)
        return {name for name, when in self.w.WHEN.items() if when()}

    def test_nothing_to_do_shows_no_extra_rows(self):
        self.assertEqual(self.shown(), set())

    def test_list_and_install_with_changes(self):
        self.assertEqual(self.shown(changes=[CHANGE], plan="0123456789ab"), {"updates-list", "updates-install"})

    def test_list_without_install_for_stale_packages(self):
        self.assertEqual(self.shown(stale=[XKB]), {"updates-list"})

    def test_no_install_while_at_work(self):
        self.w.update_alive = lambda s: True
        self.assertNotIn("updates-install", self.shown(changes=[CHANGE], phase="installing", pid=7))

    def test_log_before_there_is_one(self):
        self.w.UPDATE_LOG = self.dir + "/none.log"
        asked = []
        self.w.terminal = asked.append
        self.row("updates-log")[5]()
        said = subprocess.run(["sh", "-c", asked[0]], input="\n", stdout=subprocess.PIPE, text=True).stdout
        self.assertIn("No update has been installed from here yet", said)

    def test_restart_and_cameras(self):
        self.w.restart_waits = self.w.cameras_stale = lambda: True
        self.assertEqual(self.shown(), {"updates-restart", "updates-cameras"})

    def test_no_restart_while_at_work_or_unfinished(self):
        self.w.restart_waits = lambda: True
        self.assertNotIn("updates-restart", self.shown(last=last(finished=False)))
        self.assertIn("updates-restart", self.shown(last=last(finished=False, settled=True)))
        self.w.update_alive = lambda s: True
        self.assertNotIn("updates-restart", self.shown(phase="installing", pid=7))

    def test_what_the_last_update_left_is_shown(self):
        self.assertEqual(self.shown(last=last(notes=["labwc 0.20.4, may be lost: night light."])), {"updates-after"})
        self.assertEqual(self.row("updates-after")[4](), [("labwc 0.20.4, may be lost: night light.", "")])

    def test_the_list(self):
        self.state(changes=[CHANGE], stale=[XKB], notes=[IMAGE_NOTE])
        found = self.row("updates-list")[4]()
        self.assertEqual(found[0], (IMAGE_NOTE, ""))
        self.assertEqual(found[1], ("busybox", "1.38.0-r9 → 1.38.0-r13"))
        self.assertEqual(found[2][0], "xkeyboard-config")
        self.assertIn("left as it is", found[2][1])

    def test_install_hands_over_the_plan_that_was_shown(self):
        self.state(changes=[CHANGE], plan="0123456789ab")
        started = []
        self.w.spawn = lambda *cmd: started.append(cmd)
        heading, text, action = self.row("updates-install")[5]()
        self.state(changes=[CHANGE, XKB], plan="ffffffffffff")      # a new list while the question is open
        action()
        self.assertEqual(started, [("pkexec", "/usr/local/sbin/x2-update", "install", "0123456789ab")])


class Remind(Case):
    arrives = True

    def test_a_notification_that_did_not_arrive_is_tried_again(self):
        self.arrives = False
        self.assertFalse(self.remind(changes=[CHANGE]))

    def test_notify_waits_for_the_answer(self):
        # The timer's service ends with this program, and takes what it started along.
        asked = []
        for answer in (True, False):
            self.w.call = lambda *cmd: asked.append(cmd) or answer
            self.w.spawn = lambda *cmd: self.fail("not waited for")
            self.assertEqual(self.w.notify("A", "b"), answer)
        self.assertIn("Notify", asked[0])

    def remind(self, worked=True, **changes):
        self.state(**changes)
        self.said = []
        self.w.look_for_updates = lambda: worked
        self.w.notify = lambda title, text: self.said.append(title + ": " + text) or self.arrives
        return self.w.remind()

    def test_changes(self):
        self.assertTrue(self.remind(changes=[CHANGE] * 2))
        self.assertEqual(len(self.said), 1)
        self.assertIn("2 updates", self.said[0])

    def test_nothing_new(self):
        self.assertTrue(self.remind(stale=[XKB]))
        self.assertEqual(self.said, [])

    def test_a_failed_check_is_tried_again_and_says_nothing(self):
        self.assertFalse(self.remind(worked=False, changes=[CHANGE]))
        self.assertEqual(self.said, [])


class Outside(unittest.TestCase):
    """The two questions to the system."""

    def setUp(self):
        self.w = load("x2-settings")
        self.w.read = lambda path, default="": self.files.get(path, default)
        self.files = {"/proc/version": "Linux version 6.18.60"}
        self.there = {"/usr/local/sbin/x2-camera", "/etc/systemd/system/multi-user.target.wants/x2-camera.service",
                      "/usr/local/sbin/x2-hib-ready"}
        self.w.exists = self.there.__contains__
        self.built = "/lib/modules/%s/updates/x2-camera/built-for" % os.uname().release

    def test_cameras(self):
        self.assertTrue(self.w.cameras_stale())
        self.files[self.built] = "Linux version 6.18.54"
        self.assertTrue(self.w.cameras_stale())
        self.files[self.built] = "Linux version 6.18.60"
        self.assertFalse(self.w.cameras_stale())

    def test_cameras_that_are_not_set_up(self):
        for path in ("/usr/local/sbin/x2-camera", "/etc/systemd/system/multi-user.target.wants/x2-camera.service"):
            with self.subTest(path):
                self.there.discard(path)
                self.assertFalse(self.w.cameras_stale())
                self.there.add(path)

    def test_restart(self):
        for answer in (True, False):
            self.w.call = lambda *cmd: answer
            self.assertEqual(self.w.restart_waits(), not answer)
        self.there.clear()
        self.assertFalse(self.w.restart_waits())


if __name__ == "__main__":
    unittest.main()
