"""Tests for x2-update, the program behind "Updates" in Tablet settings. Run on any
machine:
    python3 -m unittest settings/test_x2_update.py

Nothing real is asked or changed: ROOT points into a scratch folder and run(),
through which every command goes, is replaced by a stand-in that answers as the
tablet did (samples from 26 Dec 2026) and notes what it was asked.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ElementTree
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = "/var/lib/x2-update/cache"
KERNEL = "linux-postmarketos-qcom-sc7180"

PLAN = """( 1/14) Upgrading busybox (1.38.0-r9 -> 1.38.0-r13)
( 6/16) Downgrading xkeyboard-config (99992.48-r0 -> 2.49-r0)
( 7/16) Installing newlib (1.0-r0)
(258/258) Purging plymouth (26.134.222-r1)
OK: 2242.4 MiB in 1056 packages
"""
NOTHING = "OK: 2242.4 MiB in 1056 packages\n"
REACHED = "v3.25.1-124-gbda7dadb872 [http://cdn.alpinelinux.org/v3.25/main]\nOK: 29766 distinct packages available\n"
NOT_REACHED = "4 unavailable, 0 stale; 1056 distinct packages available\n"
TRIGGERS = """postmarketos-mkinitfs-2.12.2-r0 triggers:
/lib/firmware/*
/usr/lib/systemd/boot
/usr/lib/udev
/usr/share/kernel/*
/usr/share/mkinitfs/*

"""
PATTERNS = TRIGGERS.split("\n")[1:-2]


def load():
    loader = SourceFileLoader("x2_update", os.path.join(REPO, "settings", "x2-update"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("x2_update", loader))
    loader.exec_module(module)
    return module


def plan_of(*lines):
    return "".join("(%d/%d) %s\n" % (n, len(lines), line) for n, line in enumerate(lines, 1)) + NOTHING


BUSYBOX = "Upgrading busybox (1.38.0-r9 -> 1.38.0-r13)"
XKB = "Downgrading xkeyboard-config (99992.48-r0 -> 2.49-r0)"


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-update-"))
        self.addCleanup(shutil.rmtree, self.dir)
        self.u = load()
        self.u.ROOT = self.dir
        self.u.run = self.run_
        self.asked = []
        self.update = (0, REACHED)
        self.plan = self.available = NOTHING            # what apk would do
        self.files = {}                                 # package name -> its files
        with open(os.path.join(REPO, "settings", "x2-patches")) as f:
            self.put("/usr/local/share/x2-patches", f.read())
        for folder in ("/run", "/var/log"):
            os.makedirs(self.dir + folder)

    def put(self, path, text):
        os.makedirs(os.path.dirname(self.dir + path), exist_ok=True)
        with open(self.dir + path, "w") as f:
            f.write(text)

    def get(self, path):
        with open(self.dir + path) as f:
            return f.read()

    def run_(self, *cmd, log=None):
        self.asked.append(list(cmd))
        code, text = self.answer(cmd) or self.fail("not expected: %r" % (cmd,))
        if log:
            with open(self.dir + log, "a") as f:
                f.write(text)
        return code, text

    def answer(self, cmd):
        if cmd[0] == "apk" and "update" in cmd:
            return self.update
        if cmd[0] == "apk" and "--simulate" in cmd:
            return 0, self.available if "--available" in cmd else self.plan
        if cmd[:3] == ("apk", "info", "--triggers"):
            return 0, TRIGGERS
        if cmd[:3] == ("apk", "info", "-L"):
            return 0, "".join("%s-1 contains:\n%s\n\n" % (n, "\n".join(self.files.get(n, []))) for n in cmd[3:])

    def state(self):
        return json.loads(self.get("/var/lib/x2-update/state.json"))

    def names(self, key):
        return [c["name"] for c in self.state()[key]]


class Reading(Case):
    def test_parse_plan(self):
        C = self.u.Change
        self.assertEqual(self.u.parse_plan(PLAN), [
            C("Upgrading", "busybox", "1.38.0-r9", "1.38.0-r13"),
            C("Downgrading", "xkeyboard-config", "99992.48-r0", "2.49-r0"),
            C("Installing", "newlib", "", "1.0-r0"),
            C("Purging", "plymouth", "26.134.222-r1", "")])

    def test_plan_id_ignores_order_and_sees_versions(self):
        changes = self.u.parse_plan(PLAN)
        name = self.u.plan_id(changes)
        self.assertRegex(name, "^[0-9a-f]{12}$")
        self.assertEqual(self.u.plan_id(changes[::-1]), name)
        changes[0] = changes[0]._replace(new="1.38.0-r14")
        self.assertNotEqual(self.u.plan_id(changes), name)

    def test_triggers(self):
        def hit(*folders):
            return self.u.triggers(set(folders), PATTERNS)
        self.assertTrue(hit("usr/share/kernel/postmarketos-qcom-sc7180"))
        self.assertTrue(hit("usr/lib/firmware/qcom"))           # /lib and /usr/lib count as one
        self.assertFalse(hit("usr/lib/udev/rules.d"))           # a pattern names the folder itself
        self.assertFalse(hit("usr/lib/firmware/qcom/sc7180"))   # "*" is one part of a path
        self.assertFalse(hit("usr/bin", "etc/pam.d"))

    def test_patches_file_is_well_formed(self):
        lines = [l for l in self.get("/usr/local/share/x2-patches").splitlines() if l and l[0] != "#"]
        self.assertGreaterEqual(len(lines), 11)
        for line in lines:
            fields = line.split("|")
            self.assertEqual(len(fields), 5, line)
            self.assertTrue(all(fields[:4]), line)


class Check(Case):
    def test_lists_what_would_change(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        s = self.state()
        self.assertEqual(s["changes"], [{"action": "Upgrading", "name": "busybox",
                                         "old": "1.38.0-r9", "new": "1.38.0-r13"}])
        self.assertEqual((s["phase"], s["error"], s["image"], s["kernel"]), ("idle", "", False, False))
        self.assertRegex(s["checked"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertRegex(s["plan"], "^[0-9a-f]{12}$")

    def test_the_file_can_be_read_by_all(self):
        self.u.check()
        self.assertEqual(os.stat(self.dir + "/var/lib/x2-update/state.json").st_mode & 0o777, 0o644)

    def test_nothing_is_installed(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        for cmd in self.asked:
            self.assertTrue("upgrade" not in cmd or "--simulate" in cmd, cmd)

    def test_unreachable_mirror_is_an_error(self):
        for answer in ((0, NOT_REACHED), (0, "0 unavailable, 4 stale; 29766 distinct packages available\n"),
                       (0, "WARNING: updating http://mirror/x: temporary error\n" + REACHED)):
            with self.subTest(answer):
                self.update = answer
                self.u.check()
                s = self.state()
                self.assertIn("could not be reached", s["error"])
                self.assertEqual((s["checked"], s["phase"]), ("", "idle"))

    def test_another_error_of_apk_is_not_blamed_on_the_servers(self):
        self.update = (99, "ERROR: Unable to lock database: Resource temporarily unavailable\n")
        self.u.check()
        self.assertIn("Unable to lock database", self.state()["error"])
        self.assertNotIn("servers", self.state()["error"])

    def test_an_unexpected_error_does_not_leave_the_check_running(self):
        def broken(*_, **__):
            raise OSError("disk full")
        self.u.simulate = broken
        self.u.check()
        self.assertEqual((self.state()["phase"], self.state()["error"]), ("idle", "Could not check: disk full"))

    def test_mkinitfs_itself_rebuilds_the_image(self):
        self.plan = self.available = plan_of("Upgrading postmarketos-mkinitfs (2.12.2-r0 -> 2.12.3-r0)")
        self.u.check()
        self.assertTrue(self.state()["image"])

    def test_error_of_a_check_says_that_it_was_one(self):
        self.update = (0, NOT_REACHED)
        self.u.check()
        self.assertEqual(self.state()["error"], "Could not check: The package servers could not be reached.")

    def test_a_later_success_clears_the_error(self):
        self.update = (0, NOT_REACHED)
        self.u.check()
        self.update = (0, REACHED)
        self.u.check()
        self.assertEqual(self.state()["error"], "")

    def test_lists_stale_packages_apart(self):
        self.plan = plan_of(BUSYBOX)
        self.available = plan_of(BUSYBOX, XKB)
        self.u.check()
        self.assertEqual((self.names("changes"), self.names("stale")), (["busybox"], ["xkeyboard-config"]))

    def test_kernel_and_image_are_flagged(self):
        self.plan = self.available = plan_of("Upgrading %s (6.18.54-r0 -> 6.18.60-r0)" % KERNEL)
        self.u.check()
        s = self.state()
        self.assertEqual((s["kernel"], s["image"]), (True, True))
        self.assertTrue(any("cameras" in n for n in s["notes"]), s["notes"])

    def test_image_is_flagged_by_the_files_of_a_package(self):
        self.plan = self.available = plan_of("Upgrading bootsplash (1-r0 -> 2-r0)")
        self.files = {"bootsplash": ["usr/share/mkinitfs/files/30-bootsplash.files"]}
        self.u.check()
        self.assertEqual((self.state()["kernel"], self.state()["image"]), (False, True))

    def test_a_file_further_down_counts_too(self):
        # fuse3-udev on 19 Dec: this one file, and apk rebuilt the image. The package
        # lists its folders as well, and a pattern fits usr/lib/udev itself.
        self.plan = self.available = plan_of("Upgrading fuse3-udev (3.18.3-r0 -> 3.18.4-r0)")
        self.files = {"fuse3-udev": ["usr/lib/udev/rules.d/99-fuse3.rules"]}
        self.u.check()
        self.assertTrue(self.state()["image"])

    def test_folders_of(self):
        files = {"usr", "usr/lib", "usr/lib/udev", "usr/lib/udev/rules.d"}
        self.assertEqual(self.u.folders_of(["usr/lib/udev/rules.d/99-fuse3.rules"]), files)
        # as tar lists a package: its own files first, then folders with a "/"
        self.assertEqual(self.u.folders_of([".PKGINFO", "usr/", "usr/lib/", "usr/lib/udev/", "usr/lib/udev/rules.d/",
                                            "usr/lib/udev/rules.d/99-fuse3.rules"]), files)

    def test_an_empty_folder_of_a_package_counts(self):
        self.assertEqual(self.u.folders_of(["usr/lib/udev/"]), {"usr", "usr/lib", "usr/lib/udev"})

    def test_restart_is_recommended_for_the_base(self):
        self.plan = self.available = plan_of("Upgrading musl (1.2.6-r0 -> 1.2.6-r1)")
        self.u.check()
        self.assertTrue(any("estart" in n for n in self.state()["notes"]))
        self.assertTrue(self.state()["restart"])
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        self.assertFalse(self.state()["restart"])


class Patches(Case):
    def notes(self, line):
        return self.u.patch_notes(self.u.parse_plan(plan_of(line)))

    def test_patch_note_on_a_new_version(self):
        notes = self.notes("Upgrading labwc (0.20.3-r0 -> 0.20.4-r0)")
        self.assertEqual(len(notes), 4)
        self.assertTrue(all(n.startswith("labwc 0.20.4") for n in notes), notes)
        self.assertTrue(any("night light" in n for n in notes))

    def test_no_patch_note_on_a_rebuild(self):
        self.assertEqual(self.notes("Upgrading labwc (0.20.3-r0 -> 0.20.3-r1)"), [])

    def test_no_patch_note_for_others(self):
        self.assertEqual(self.notes(BUSYBOX), [])


class Doors(Case):
    """How the window gets at it: x2-setting for a check, pkexec to install."""

    def test_policy(self):
        with open(os.path.join(REPO, "settings", "x2.update.policy")) as f:
            action = ElementTree.fromstring(f.read().encode()).find("action")
        self.assertEqual(action.get("id"), "x2.update")
        self.assertEqual([action.find("defaults/" + who).text for who in ("allow_any", "allow_inactive", "allow_active")],
                         ["no", "no", "auth_admin"])
        note, = action.findall("annotate")
        self.assertEqual((note.get("key"), note.text),
                         ("org.freedesktop.policykit.exec.path", "/usr/local/sbin/x2-update"))

    def setting(self, *words):
        with open(os.path.join(REPO, "settings", "x2-setting")) as f:
            self.put("/x2-setting", f.read().replace("/usr/local/sbin/", self.dir + "/usr/local/sbin/"))
        self.put("/usr/local/sbin/x2-update", '#!/bin/sh\necho "$*" >> %s/run/asked\n' % self.dir)
        os.chmod(self.dir + "/usr/local/sbin/x2-update", 0o755)
        done = subprocess.run(["sh", self.dir + "/x2-setting", *words], stderr=subprocess.PIPE, text=True)
        asked = self.dir + "/run/asked"
        return done, self.get("/run/asked") if os.path.exists(asked) else None

    def test_setting_takes_the_word(self):
        done, asked = self.setting("updates-check")
        self.assertEqual((done.returncode, asked), (0, "check\n"))

    def test_setting_does_not_install(self):
        for words in (("updates-check", "install"), ("updates-install",), ("install", "0123456789ab")):
            with self.subTest(words):
                done, asked = self.setting(*words)
                self.assertEqual((done.returncode, asked), (2, None))
                self.assertIn("updates-check", done.stderr)


class Running(unittest.TestCase):
    """run() itself, with harmless commands."""

    def setUp(self):
        self.u = load()
        self.u.ROOT = tempfile.mkdtemp(prefix="x2-update-")
        self.addCleanup(shutil.rmtree, self.u.ROOT)

    def test_code_and_both_outputs(self):
        self.assertEqual(self.u.run("sh", "-c", "echo out; echo err >&2; exit 3"), (3, "out\nerr\n"))

    def test_log_is_added_to_and_only_the_new_part_comes_back(self):
        for word in ("one", "two"):
            self.assertEqual(self.u.run("sh", "-c", "echo " + word, log="/log"), (0, word + "\n"))
        with open(self.u.ROOT + "/log") as f:
            self.assertEqual(f.read(), "one\ntwo\n")

    def test_missing_program(self):
        self.assertEqual(self.u.run("/no/such/program")[0], 127)


GUID = "00000000-1111-2222-3333-444444444444"
PARTITION = "/dev/disk/by-partuuid/" + GUID
HOOKS = ("/etc/mkinitfs/hooks/20-x2-boot-brightness.sh", "/etc/mkinitfs/hooks-extra/90-x2-resume.sh",
         "/etc/mkinitfs/modules/30-x2-hibernate.modules")
REBUILT = "Executing postmarketos-mkinitfs-2.12.2-r0.trigger\n" + "".join(
    "* 05:03:04.893893 -- Including script: %s\n" % h for h in HOOKS)
NEW_KERNEL = "Upgrading %s (6.18.54-r0 -> 6.18.60-r0)" % KERNEL


class Install(Case):
    def setUp(self):
        super().setUp()
        self.u.SETTLE = self.u.LOCK_WAIT = 0
        self.u.free = lambda path: 40 << 30
        self.u.release = lambda: "6.18.54"
        self.battery(80)
        self.put("/proc/version", "Linux version 6.18.54 #1\n")
        self.put("/proc/cmdline", "quiet kern_guid=%s resume_offset=1234567\n" % GUID)
        self.image("old resume_offset=1234567 kernel", 1000)
        self.put("/boot/initramfs", "old initramfs")
        self.put("/boot/vmlinuz", "old vmlinuz")
        self.put("/lib/modules/6.18.54/kernel/a.ko", "module")
        for hook in HOOKS:
            self.put(hook, "x")
        self.ready = 0
        self.package = {}                       # name -> files of the new package
        self.running = "sshd.service loaded active running x\nfprintd.service loaded active running x\n"
        self.enabled = "sshd.service enabled enabled\n"
        self.failed = ""
        self.log, self.code, self.during = "OK: 1 MiB in 1 packages\n", 0, lambda: None
        self.leaves = NOTHING                   # what apk would still do afterwards

    def battery(self, percent, charger=False):
        self.put("/sys/class/power_supply/sbs-12-000b/capacity", "%d\n" % percent)
        self.put("/sys/class/power_supply/CROS_USBPD_CHARGER0/online", "0\n")
        self.put("/sys/class/power_supply/CROS_USBPD_CHARGER1/online", "%d\n" % charger)

    def image(self, content, written, partition=True):
        self.put("/boot/vmlinuz.kpart", content)
        os.utime(self.dir + "/boot/vmlinuz.kpart", (written, written))
        if partition:
            self.put(PARTITION, content + "\0" * 100)      # the partition is larger than the image

    def answer(self, cmd):
        if cmd[0] == "apk" and "fetch" in cmd:
            for pair in cmd[cmd.index("-o") + 2:]:
                name, version = pair.split("=")
                self.put("%s/%s-%s.0123abcd.apk" % (CACHE, name, version), "")
            return 0, ""
        if cmd[0] == "tar":
            name = next(n for n in sorted(self.new_names(), key=len, reverse=True)
                        if os.path.basename(cmd[-1]).startswith(n + "-"))
            return 0, "\n".join([".PKGINFO"] + self.package.get(name, ["usr/bin/" + name])) + "\n"
        if cmd[0] == "/usr/local/sbin/x2-hib-ready":
            return self.ready, ""
        if cmd[0] == "systemctl":
            return 0, self.failed if "--failed" in cmd else self.enabled if "list-unit-files" in cmd else self.running
        if cmd[0] == "apk" and cmd[-1] == "upgrade" and "--simulate" not in cmd:
            self.during()
            self.plan = self.available = self.leaves
            return self.code, self.log
        return super().answer(cmd)

    def new_names(self):
        return [c.name for c in self.u.parse_plan(self.plan)]

    def upgraded(self):
        return [c for c in self.asked if c[0] == "apk" and c[-1] == "upgrade" and "--simulate" not in c]

    def go(self, *lines):
        """Check, then install what the check has shown."""
        self.plan = self.available = plan_of(*lines)
        self.u.check()
        self.u.carry_out(self.state()["plan"])
        return self.state()

    def refused(self, state, words):
        self.assertEqual(self.upgraded(), [])
        self.assertRegex(state["error"], words)
        self.assertEqual(state["phase"], "idle")
        self.assertIsNone(state["last"])

    # the word that comes in from the window
    def test_word_is_checked(self):
        for word in ("x; reboot", "", "0123456789ab\n", "0123456789AB", "../../../etc"):
            with self.subTest(word), self.assertRaises(SystemExit):
                self.u.install(word)
        self.assertEqual(self.asked, [])

    def test_install_starts_a_unit_that_holds_off_sleep(self):
        self.answer = lambda cmd: (0, "")
        self.u.install("0123456789ab")
        cmd, = self.asked
        self.assertEqual(cmd[:3], ["systemd-run", "--unit=x2-update-install", "--collect"])
        self.assertIn("--what=sleep:handle-lid-switch:shutdown", cmd)
        self.assertIn("--mode=block", cmd)
        self.assertEqual(cmd[-3:], ["/usr/local/sbin/x2-update", "run", "0123456789ab"])

    # what stops it before anything is changed
    def test_low_battery_without_charger(self):
        for percent, charger, stops in ((29, False, 1), (29, True, 0), (30, False, 0)):
            with self.subTest(percent=percent, charger=charger):
                self.battery(percent, charger)
                self.assertEqual(len(self.u.obstacles()), stops)

    def test_little_space(self):
        for low, limit in (("/", 1 << 30), ("/boot", 100 << 20)):
            with self.subTest(low):
                self.u.free = lambda path: limit - 1 if path == low else 40 << 30
                self.assertEqual(len(self.u.obstacles()), 1)
                self.u.free = lambda path: limit if path == low else 40 << 30
                self.assertEqual(self.u.obstacles(), [])

    def test_obstacle_is_refused(self):
        self.battery(10)
        self.refused(self.go(BUSYBOX), "30%")

    def test_other_plan_is_refused(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        shown = self.state()["plan"]
        self.plan = self.available = plan_of(BUSYBOX, "Upgrading shadow (4.20.4-r1 -> 4.20.5-r0)")
        self.u.carry_out(shown)
        self.refused(self.state(), "changed")
        self.assertEqual(self.names("changes"), ["busybox", "shadow"])

    def test_purge_is_refused(self):
        self.refused(self.go(BUSYBOX, "Purging plymouth (26.134.222-r1)"), "plymouth.*sudo apk upgrade")

    def test_unreachable_mirror_is_refused(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        self.update = (0, NOT_REACHED)
        self.u.carry_out(self.state()["plan"])
        self.refused(self.state(), "could not be reached")

    def test_unannounced_image_is_refused(self):
        self.package = {"busybox": ["usr/share/mkinitfs/files/new.files"]}
        s = self.go(BUSYBOX)
        self.refused(s, "start-up image")
        self.assertTrue(s["image"])
        self.assertTrue(any("kernel partition" in n for n in s["notes"]))

    def test_the_next_try_goes_through_once_it_was_announced(self):
        self.package = {"busybox": ["usr/share/mkinitfs/files/new.files"]}
        plan = self.go(BUSYBOX)["plan"]
        self.u.check()                                  # a new check does not forget it
        self.assertTrue(self.state()["image"])
        self.u.carry_out(plan)
        self.assertEqual(len(self.upgraded()), 1)

    def test_second_run_is_refused(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        before = self.get("/var/lib/x2-update/state.json")
        with self.u.lock():
            for again in (self.u.check, lambda: self.u.carry_out(json.loads(before)["plan"])):
                with self.assertRaises(SystemExit):
                    again()
        self.assertEqual(self.get("/var/lib/x2-update/state.json"), before)
        self.assertEqual(self.upgraded(), [])

    def test_the_lock_is_not_for_others(self):
        with self.u.lock():
            self.assertEqual(os.stat(self.dir + "/run/x2-update.lock").st_mode & 0o777, 0o600)

    def test_an_installation_waits_for_a_check_to_end(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.u.check()
        self.u.LOCK_WAIT = 5
        held = self.u.lock()
        held.__enter__()
        timer = threading.Timer(0.3, held.__exit__, (None, None, None))
        timer.start()
        self.u.carry_out(self.state()["plan"])
        timer.join()
        self.assertEqual(len(self.upgraded()), 1)

    def test_a_unit_that_does_not_start_is_told(self):
        self.answer = lambda cmd: (1, "Failed to start transient service unit: no\n")
        with self.assertRaises(SystemExit):
            self.u.install("0123456789ab")
        self.assertRegex(self.state()["error"], "could not be started.*transient")

    def test_pressed_twice_leaves_the_running_one_alone(self):
        self.put("/proc/77/cmdline", "python3\0/usr/local/sbin/x2-update\0run\0")
        self.u.write_state(phase="installing", pid=77)
        self.answer = lambda cmd: (1, "Unit x2-update-install.service was already loaded\n")
        with self.assertRaises(SystemExit):
            self.u.install("0123456789ab")
        self.assertEqual((self.state()["phase"], self.state()["error"]), ("installing", ""))

    def test_a_package_that_cannot_be_read_whole_stops(self):
        whole = self.answer
        self.answer = lambda cmd: (1, whole(cmd)[1]) if cmd[0] == "tar" else whole(cmd)
        self.refused(self.go(BUSYBOX), "could not be read")

    def test_without_x2_hib_ready_the_times_are_compared_here(self):
        self.ready = 127
        self.put("/proc/stat", "cpu 1\nbtime 1500\n")
        self.go(BUSYBOX)                                # the image is from 1000: started from
        self.assertEqual(self.get(self.BEFORE + "/vmlinuz.kpart"), "old resume_offset=1234567 kernel")
        self.image("newer resume_offset=1234567", 2000)
        self.go(BUSYBOX)
        self.assertEqual(self.get(self.BEFORE + "/vmlinuz.kpart"), "old resume_offset=1234567 kernel")

    # the copy of what the tablet starts from
    BEFORE = "/var/lib/x2-update/before"

    def test_copy_is_made_and_read_back(self):
        self.during = lambda: self.image("new resume_offset=1234567 kernel", 2000)
        self.log = REBUILT
        self.go(NEW_KERNEL)
        self.assertEqual(self.get(self.BEFORE + "/vmlinuz.kpart"), "old resume_offset=1234567 kernel")
        self.assertEqual(self.get(self.BEFORE + "/initramfs"), "old initramfs")
        self.assertEqual(self.get(self.BEFORE + "/vmlinuz"), "old vmlinuz")
        self.assertEqual(self.get(self.BEFORE + "/modules/6.18.54/kernel/a.ko"), "module")
        self.assertIn("6.18.54", self.get(self.BEFORE + "/made-for"))

    def test_untried_image_is_not_copied(self):
        self.u.keep_before()
        self.image("never started", 2000)
        self.ready = 1
        self.go(BUSYBOX)
        self.assertEqual(self.get(self.BEFORE + "/vmlinuz.kpart"), "old resume_offset=1234567 kernel")

    def test_untried_image_without_a_copy_stops_a_new_one(self):
        self.ready = 1
        self.refused(self.go(NEW_KERNEL), "Restart first")

    def test_failed_copy_stops(self):
        def spoiled(source, target):
            with open(target, "w") as f:
                f.write("torn")
        self.u.copy = spoiled
        self.refused(self.go(NEW_KERNEL), "copied")
        self.assertFalse(os.path.exists(self.dir + self.BEFORE))

    def test_partition_that_differs_beforehand_stops(self):
        self.put(PARTITION, "something else")
        self.refused(self.go(NEW_KERNEL), "partition")

    def test_an_ordinary_update_needs_no_copy(self):
        self.put(PARTITION, "something else")
        self.go(BUSYBOX)
        self.assertEqual(len(self.upgraded()), 1)

    # the installation
    def test_upgrade_command(self):
        s = self.go(BUSYBOX)
        self.assertEqual(self.upgraded(), [["apk", "--cache-dir", CACHE, "--cache-max-age", "60",
                                            "--cache-predownload", "upgrade"]])
        self.assertEqual((s["phase"], s["error"], s["changes"], s["plan"]), ("idle", "", [], ""))
        last = s["last"]
        self.assertEqual((last["count"], last["problems"], last["finished"], last["image"]), (1, [], True, False))

    def test_exactly_the_listed_packages_are_downloaded(self):
        self.go(BUSYBOX, "Installing newlib (1.0-r0)")
        fetch, = [c for c in self.asked if "fetch" in c]
        self.assertEqual(fetch[fetch.index("-o") + 2:], ["busybox=1.38.0-r13", "newlib=1.0-r0"])

    def test_no_dangerous_option_is_used(self):
        self.go(BUSYBOX)
        for cmd in self.asked:
            self.assertFalse(any(w.startswith("--network") for w in cmd), cmd)
            self.assertTrue("--available" not in cmd or "--simulate" in cmd, cmd)

    def test_missing_download_stops(self):
        whole = self.answer
        self.answer = lambda cmd: (0, "") if "fetch" in cmd else whole(cmd)
        self.refused(self.go(BUSYBOX), "download")

    def test_output_goes_to_the_log(self):
        self.log = "(1/1) " + BUSYBOX + "\nOK\n"
        self.go(BUSYBOX)
        self.assertIn(BUSYBOX, self.get("/var/log/x2-update.log"))

    def test_unfinished_until_the_end(self):
        seen = []
        self.during = lambda: seen.append(self.state()["last"]["finished"])
        self.go(BUSYBOX)
        self.assertEqual(seen, [False])

    # what is looked at afterwards
    def problems(self, *lines):
        s = self.go(*(lines or (BUSYBOX,)))
        self.assertTrue(s["last"]["finished"])
        return " ".join(s["last"]["problems"])

    def test_error_of_apk_is_a_problem(self):
        self.code, self.log = 1, "ERROR: busybox-1.38.0-r13: IO ERROR\n1 error; 2242.4 MiB\n"
        self.assertIn("IO ERROR", self.problems())

    def new_image(self, content="new resume_offset=1234567 kernel", partition=True):
        self.during = lambda: self.image(content, 2000, partition)
        self.log = REBUILT

    def test_the_image_comes_before_other_problems(self):
        self.code = 1
        self.during = lambda: (self.image("new resume_offset=1234567 kernel", 2000, partition=False),
                               setattr(self, "running", ""))
        self.go(NEW_KERNEL)
        found = self.state()["last"]["problems"]
        self.assertIn("Do not restart", found[0])
        self.assertTrue(any("apk reported" in p for p in found[1:]), found)
        self.assertIn("sshd.service", found[-1])

    def test_a_kernel_without_a_new_image_says_do_not_restart(self):
        self.assertIn("Do not restart", self.problems(NEW_KERNEL))

    def test_nothing_installed_is_not_a_missing_image(self):
        self.code, self.log = 99, "ERROR: Unable to lock database: Resource temporarily unavailable\n"
        self.leaves = plan_of(NEW_KERNEL)
        self.go(NEW_KERNEL)
        s = self.state()
        self.assertEqual(len(s["last"]["problems"]), 1)
        self.assertIn("Unable to lock database", s["last"]["problems"][0])
        self.assertEqual(self.names("changes"), [KERNEL])

    def test_a_missing_image_is_reported_if_what_was_installed_is_not_known(self):
        real = self.u.simulate
        for error in (self.u.Problem("no"), OSError("disk full")):
            def during():
                def broken(*_):
                    raise error
                self.u.simulate = broken
            with self.subTest(error):
                self.u.simulate = real
                self.code, self.during = 1, during
                self.go(NEW_KERNEL)
                self.assertIn("Do not restart", self.state()["last"]["problems"][0])

    def test_a_missing_image_is_reported(self):
        self.during = lambda: os.unlink(self.dir + "/boot/vmlinuz.kpart")
        self.log = REBUILT
        self.assertIn("Do not restart", self.problems(NEW_KERNEL))

    def test_our_parts_may_be_named_in_the_log_of_apk_only(self):
        self.put("/var/log/apk.log", "older\n")
        def during():
            self.image("new resume_offset=1234567 kernel", 2000)
            with open(self.dir + "/var/log/apk.log", "a") as f:
                f.write(REBUILT)
        self.during = during
        self.assertEqual(self.problems(NEW_KERNEL), "")

    def test_an_older_log_of_apk_does_not_count(self):
        self.put("/var/log/apk.log", REBUILT)
        self.during = lambda: self.image("new resume_offset=1234567 kernel", 2000)
        self.assertIn("90-x2-resume.sh", self.problems(NEW_KERNEL))

    def test_unexpected_error_beforehand(self):
        def broken():
            raise OSError("disk full")
        self.u.keep_before = broken
        s = self.go(BUSYBOX)
        self.refused(s, "disk full.*Nothing was installed")

    def test_unexpected_error_afterwards(self):
        def broken(changes):
            raise OSError("disk full")
        self.u.put_aside = broken
        self.during = lambda: self.image("new resume_offset=1234567 kernel", 2000, partition=False)
        self.log = REBUILT
        s = self.go(NEW_KERNEL)
        self.assertEqual((s["phase"], s["last"]["finished"]), ("idle", False))
        self.assertIn("Do not restart", s["last"]["problems"][0])
        self.assertIn("disk full", s["last"]["problems"][-1])

    def test_panel_stays_if_the_new_one_was_not_installed(self):
        self.put("/usr/local/bin/lxqt-panel", "ours")
        line = "Upgrading lxqt-panel (2.4.0-r0 -> 2.5.0-r0)"
        self.code, self.log, self.leaves = 1, "ERROR: IO\n", plan_of(line)
        self.go(line)
        self.assertEqual(self.get("/usr/local/bin/lxqt-panel"), "ours")

    # an unfinished one, looked at again by a check
    def settled(self, image, written):
        self.image("new", written)
        self.u.write_state(last={"when": "2026-12-26T12:00:00Z", "count": 1, "image": image, "problems": [],
                                 "notes": [], "finished": False})
        self.u.check()
        last = self.state()["last"]
        self.assertFalse(last["finished"])
        return last.get("settled", False)

    def test_a_check_settles_an_unfinished_one_with_nothing_left(self):
        self.assertTrue(self.settled(False, 1000))
        self.assertTrue(self.settled(True, 1798286500))         # written after it began

    def test_a_check_does_not_settle_it_without_the_new_image(self):
        self.assertFalse(self.settled(True, 1000))
        self.put(PARTITION, "half")
        self.u.partition_holds_image = lambda: False
        self.assertFalse(self.settled(True, 1798286500))

    def test_a_check_does_not_settle_an_unforeseen_image_that_is_half_written(self):
        self.u.partition_holds_image = lambda: False
        self.assertFalse(self.settled(False, 1798286500))

    def test_a_check_does_not_settle_it_with_something_left(self):
        self.plan = self.available = plan_of(BUSYBOX)
        self.assertFalse(self.settled(False, 1000))

    def test_a_good_new_image_is_no_problem(self):
        self.new_image()
        self.assertEqual(self.problems(NEW_KERNEL), "")
        self.assertTrue(self.state()["last"]["image"])

    def test_partition_differs_is_a_problem(self):
        self.new_image(partition=False)
        self.assertIn("partition", self.problems(NEW_KERNEL))

    def test_hook_missing_from_the_log_is_a_problem(self):
        self.new_image()
        self.log = REBUILT.replace(HOOKS[1], "/usr/share/other")
        self.assertIn("90-x2-resume.sh", self.problems(NEW_KERNEL))

    def test_no_resume_offset_in_the_image_is_a_problem(self):
        self.new_image("new kernel")
        self.assertIn("ibernation", self.problems(NEW_KERNEL))

    def test_an_image_that_was_not_rebuilt_is_a_problem(self):
        self.assertIn("not rebuilt", self.problems(NEW_KERNEL))

    def test_stopped_service_is_a_problem(self):
        self.during = lambda: setattr(self, "running", "")
        found = self.problems()
        self.assertIn("sshd.service", found)
        self.assertNotIn("fprintd", found)          # started on demand, stops by itself

    def test_failed_unit_is_a_problem(self):
        self.failed = "old.service loaded failed failed x\n"
        self.during = lambda: setattr(self, "failed", self.failed + "new.service loaded failed failed x\n")
        found = self.problems()
        self.assertIn("new.service", found)
        self.assertNotIn("old.service", found)

    def test_new_config_files_are_listed(self):
        self.put("/etc/fstab.apk-new", "")
        self.during = lambda: self.put("/etc/pam.d/login.apk-new", "")
        self.assertEqual(self.problems(), "")
        notes = " ".join(self.state()["last"]["notes"])
        self.assertIn("/etc/pam.d/login.apk-new", notes)
        self.assertNotIn("fstab", notes)

    def test_old_panel_is_put_aside(self):
        self.put("/usr/local/bin/lxqt-panel", "ours")
        self.go("Upgrading lxqt-panel (2.4.0-r0 -> 2.5.0-r0)")
        self.assertFalse(os.path.exists(self.dir + "/usr/local/bin/lxqt-panel"))
        self.assertEqual(self.get("/usr/local/lib/x2-panel/lxqt-panel.aside"), "ours")
        notes = " ".join(self.state()["last"]["notes"])
        self.assertIn("next login", notes)

    def test_panel_stays_on_a_rebuild(self):
        self.put("/usr/local/bin/lxqt-panel", "ours")
        self.go("Upgrading lxqt-panel (2.4.0-r0 -> 2.4.0-r1)")
        self.assertEqual(self.get("/usr/local/bin/lxqt-panel"), "ours")

    def test_notes_on_our_patches_are_kept(self):
        self.go("Upgrading labwc (0.20.3-r0 -> 0.20.4-r0)")
        self.assertEqual(sum(n.startswith("labwc") for n in self.state()["last"]["notes"]), 4)

    # an installation that died
    def test_dead_installation_is_not_done(self):
        self.put("/proc/77/cmdline", "python3\0/usr/local/sbin/x2-update\0run\0")
        self.put("/proc/78/cmdline", "sh\0")
        for phase, pid, dead in (("installing", 76, True), ("installing", 78, True), ("installing", 77, False),
                                 ("checking", 76, True), ("idle", 0, False)):
            with self.subTest(phase=phase, pid=pid):
                self.assertEqual(self.u.unfinished({"phase": phase, "pid": pid}), dead)


if __name__ == "__main__":
    unittest.main()
