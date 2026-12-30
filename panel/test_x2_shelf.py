"""Tests for the buttons that x2-shelf.py adds to the panel, and for the room its
theme gives the icons. Run on any machine:
    python3 -m unittest panel/test_x2_shelf.py

The script runs as it is, in a made-up home folder and with a made-up theme.
"""
import configparser
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = "fancymenu, desktopswitch, quicklaunch, taskbar, statusnotifier, tray, mount, volume, worldclock, showdesktop"


class Shelf(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="x2-shelf-")
        self.addCleanup(shutil.rmtree, self.dir)
        os.makedirs(self.dir + "/home/.config/lxqt")
        os.makedirs(self.dir + "/Leech")
        with open(self.dir + "/Leech/lxqt-panel.qss", "w") as f:
            f.write("/* Panel */\n/* Tooltips */\n/* Start Menus */\n/* Menu theming */\n"
                    "#WorldClock:hover {\n}\n#WorldClockContent {\n}\n"
                    "#StatusNotifierPlugin QToolButton {\n    padding: 2px 0px;\n}\n#After {\n}\n")
        with open(HERE + "/x2-shelf.py") as f:
            text = f.read().replace("/usr/share/lxqt/themes/Leech", self.dir + "/Leech") \
                .replace("/etc/xdg/lxqt", self.dir + "/none").replace("/usr/share/lxqt/panel.conf", self.dir + "/none")
        self.script = self.dir + "/x2-shelf.py"
        with open(self.script, "w") as f:
            f.write(text)

    def run_with(self, plugins, **env):
        """{"plugins": [...], section: {key: value}} after a run"""
        path = self.dir + "/home/.config/lxqt/panel.conf"
        if plugins is not None:
            with open(path, "w") as f:
                f.write("[General]\npanels=panel1\n\n[panel1]\npanelSize=42\nplugins=%s\n\n[volume]\ntype=volume\n" % plugins)
        subprocess.run([sys.executable, self.script], check=True, stdout=subprocess.DEVNULL,
                       env=dict({"PATH": os.environ["PATH"], "HOME": self.dir + "/home"}, **env))
        conf = configparser.RawConfigParser(strict=True)
        conf.optionxform = str
        with open(path) as f:
            self.text = f.read()
        conf.read_string(self.text)
        return dict({s: dict(conf[s]) for s in conf.sections()},
                    plugins=[p.strip() for p in conf["panel1"]["plugins"].split(",")])

    def test_quick_panel_beside_the_volume(self):
        got = self.run_with(PARTS)
        self.assertEqual(got["plugins"][-4:], ["volume", "x2quick", "worldclock", "showdesktop"])
        button = got["x2quick"]
        self.assertEqual((button["type"], button["alignment"], button["click"], button["icon"], button["command"]),
                         ("customcommand", "Right", "/usr/local/bin/x2-quick", "view-media-equalizer", ""))
        self.assertIn("x2keyboard", got["plugins"])

    def test_no_shell_between_the_button_and_the_quick_panel(self):
        """The panel's own default is bash, which a fresh system may not have"""
        self.assertEqual(self.run_with(PARTS)["x2quick"].get("runWithBash"), "false")

    def test_a_second_run_changes_nothing(self):
        self.run_with(PARTS)
        first = self.text
        self.run_with(None)
        self.assertEqual(self.text, first)

    def test_a_button_that_was_moved_stays_there(self):
        self.assertEqual(self.run_with("x2quick, taskbar, volume")["plugins"][0], "x2quick")

    def test_without_a_volume_part(self):
        self.assertEqual(self.run_with("fancymenu, taskbar")["plugins"][-1], "x2quick")

    def rules(self):
        """The theme's rules in order: [({selectors}, text)]"""
        self.run_with(PARTS)
        with open(self.dir + "/home/.local/share/lxqt/themes/x2-dark/lxqt-panel.qss") as f:
            text = re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)
        return [({x.strip() for x in names.split(",")}, body) for names, body in re.findall(r"([^{}]+)\{([^}]*)\}", text)]

    def test_icons_at_the_right_have_half_the_room_of_quick_launch(self):
        def sides(selector):
            """margin and padding at the sides, of the last rule that names it"""
            found = [body for names, body in self.rules() if selector in names and "padding:" in body][-1]
            return [int(re.search(r"%s: \d+px (\d+)px" % what, found)[1]) for what in ("margin", "padding")]
        for part in ("#StatusNotifier QToolButton", "#LXQtMount", "#Volume", "#Custom"):
            self.assertEqual([2 * x for x in sides(part)], sides("#QuickLaunch QToolButton"))

    def test_icons_at_the_right_look_like_quick_launch(self):
        for state in ("", ":hover", ":pressed"):
            rule = [names for names, body in self.rules() if "#QuickLaunch QToolButton" + state in names]
            self.assertEqual(len(rule), 1)
            # The names lxqt-panel gives its parts: theme ids, for a "custom command" too
            for part in ("#StatusNotifier QToolButton", "#LXQtMount", "#Volume", "#Custom"):
                self.assertIn(part + state, rule[0])

    def test_the_themes_own_rule_for_the_tray_is_gone(self):
        names = set().union(*(names for names, body in self.rules()))
        self.assertNotIn("#StatusNotifierPlugin QToolButton", names)
        self.assertIn("#After", names)

    def test_left_out(self):
        got = self.run_with(PARTS, X2_QUICK="0")
        self.assertNotIn("x2quick", got["plugins"])
        self.assertNotIn("x2quick", got)
        self.assertIn("x2keyboard", got["plugins"])


if __name__ == "__main__":
    unittest.main()
