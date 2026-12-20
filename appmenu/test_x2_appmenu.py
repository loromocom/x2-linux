"""Unit tests for the pure parts of x2-appmenu. Run on any machine:
    python3 -m unittest appmenu/test_x2_appmenu.py
"""
import os
import unittest
import xml.dom.minidom
import importlib.util
from importlib.machinery import SourceFileLoader

_here = os.path.dirname(os.path.abspath(__file__))
_loader = SourceFileLoader("x2_appmenu", os.path.join(_here, "x2-appmenu"))
am = importlib.util.module_from_spec(importlib.util.spec_from_loader("x2_appmenu", _loader))
_loader.exec_module(am)
clean_label, to_xml, pick = am.clean_label, am.to_xml, am.pick

SUB = {"children-display": "submenu", "enabled": True, "visible": True}
# QTerminal 2.4.0's menu as read on the tablet on 16 Dec (shortened).
SAMPLE_QTERMINAL = (0, {"children-display": "submenu"}, [
    (1, dict(SUB, label="Session"), [
        (8, {"label": "_New Tab", "shortcut": [["Control", "Shift", "T"]]}, []),
        (9, dict(SUB, label="New Tab From _Preset"), []),
        (16, {"type": "separator", "visible": True}, []),
        (17, {"label": "_Preferences..."}, []),
    ]),
    (2, dict(SUB, label="Actions"), [
        (20, {"label": "_Clear Active Terminal"}, []),
        (22, {"label": "_Next Tab", "enabled": False}, []),
    ]),
    (3, dict(SUB, label="Edit"), [(48, {"label": "Copy _Selection"}, [])]),
    (4, dict(SUB, label="View"), [
        (58, {"label": "_Show Tab Bar", "toggle-state": 1, "toggle-type": "checkmark"}, []),
        (60, {"label": "Toggle Bookmarks", "enabled": False, "visible": False}, []),
    ]),
    (5, dict(SUB, label="Help"), [(6, {"label": "_About..."}, [])]),
])


class Labels(unittest.TestCase):
    def test_label_cleanup(self):
        self.assertEqual(clean_label("_New Tab"), "New Tab")
        self.assertEqual(clean_label("Paste Clip_board"), "Paste Clipboard")
        self.assertEqual(clean_label("a__b"), "a_b")
        self.assertIn('label="Find &amp; &lt;Replace&gt; &quot;x&quot;"',
                      to_xml((0, {}, [(7, {"label": 'Find & <Replace> "x"'}, [])]), ":1.5", "/MenuBar/1"))


class Xml(unittest.TestCase):
    def test_item_runs_click(self):
        xml_ = to_xml((0, {}, [(48, {"label": "Copy"}, [])]), ":1.5", "/MenuBar/1")
        self.assertIn('command="x2-appmenu click :1.5 /MenuBar/1 48"', xml_)

    def test_hidden_separator_disabled_toggle(self):
        kids = [(1, {"label": "Hidden", "visible": False}, []),
                (7, {"type": "separator"}, []),      # leading: dropped
                (8, {"label": "First"}, []),
                (2, {"type": "separator"}, []),
                (3, {"label": "Next Tab", "enabled": False}, []),
                (4, {"label": "Show Tab Bar", "toggle-type": "checkmark", "toggle-state": 1}, []),
                (5, {"label": "Fullscreen", "toggle-type": "checkmark", "toggle-state": 0}, []),
                (6, {"label": "Left", "toggle-type": "radio", "toggle-state": 1}, [])]
        xml_ = to_xml((0, {}, kids), ":1.5", "/MenuBar/1")
        self.assertNotIn("Hidden", xml_)
        self.assertEqual(xml_.count("<separator"), 1)
        self.assertIn('label="(Next Tab)"', xml_)
        self.assertNotIn("click :1.5 /MenuBar/1 3", xml_)      # disabled: no action
        self.assertIn('label="☑ Show Tab Bar"', xml_)
        self.assertIn('label="☐ Fullscreen"', xml_)
        self.assertIn('label="◉ Left"', xml_)

    def test_submenu_nests(self):
        root = (0, {}, [(3, {"label": "Edit", "children-display": "submenu"}, [(48, {"label": "Copy"}, [])])])
        self.assertRegex(to_xml(root, ":1.5", "/MenuBar/1"),
                         r'<menu id="x2am-3" label="Edit">\s*<item label="Copy">')

    def test_empty_submenu_becomes_pipemenu(self):
        root = (0, {}, [(9, {"label": "Presets", "children-display": "submenu"}, [])])
        self.assertIn('execute="x2-appmenu menu --conn :1.5 --path /MenuBar/1 --id 9"',
                      to_xml(root, ":1.5", "/MenuBar/1"))

    def test_no_menu_says_so(self):
        # Firefox, GTK programs: one line without an action, so the dropdown
        # is never empty.
        for root in (None, (0, {}, [])):
            xml_ = to_xml(root, "", "")
            xml.dom.minidom.parseString(xml_)
            self.assertIn('<item label="(No menus)" />', xml_)
            self.assertNotIn("<action", xml_)

    def test_no_window_menu(self):
        # The window menu belongs to the application icon, not to this button.
        xml_ = to_xml(SAMPLE_QTERMINAL, ":1.52", "/MenuBar/2")
        self.assertNotIn("Window", xml_)
        self.assertNotIn("Iconify", xml_)

    def test_empty_submenu_listing(self):
        # --id N on a submenu the program left empty.
        xml_ = to_xml((9, {"label": "Presets"}, []), ":1.5", "/MenuBar/1", top=False)
        xml.dom.minidom.parseString(xml_)
        self.assertIn('<item label="(Empty)" />', xml_)

    def test_output_is_wellformed(self):
        doc = xml.dom.minidom.parseString(to_xml(SAMPLE_QTERMINAL, ":1.52", "/MenuBar/2"))
        tops = [n.getAttribute("label") for n in doc.documentElement.childNodes
                if n.nodeType == n.ELEMENT_NODE and n.tagName == "menu"]
        self.assertEqual(tops, ["Session", "Actions", "Edit", "View", "Help"])

    def test_menu_ids_unique(self):
        doc = xml.dom.minidom.parseString(to_xml(SAMPLE_QTERMINAL, ":1.52", "/MenuBar/2"))
        ids = [m.getAttribute("id") for m in doc.getElementsByTagName("menu")]
        self.assertEqual(len(ids), len(set(ids)))


class Match(unittest.TestCase):
    def test_app_matches_by_process_name(self):
        self.assertTrue(am.app_matches("qterminal", "qterminal", "qterminal", ""))
        self.assertTrue(am.app_matches("org.lxqt.QTerminal", "qterminal", "qterminal", ""))
        self.assertFalse(am.app_matches("firefox", "qterminal", "qterminal", "qterminal"))

    def test_app_matches_by_plugin_app_id(self):
        # app-id unlike the executable name: the plugin's AppId settles it.
        self.assertTrue(am.app_matches("com.obsproject.Studio", "obs", "obs", "com.obsproject.Studio"))
        self.assertTrue(am.app_matches("myapp", "python3", "python3.14", "MyApp"))
        self.assertFalse(am.app_matches("other", "python3", "python3.14", "myapp"))

    def test_control_characters_in_label(self):
        xml_ = to_xml((0, {}, [(7, {"label": "Open\x01 \x1bfile\ttab"}, [])]), ":1.5", "/MenuBar/1")
        xml.dom.minidom.parseString(xml_)
        self.assertIn('label="Open file tab"', xml_)


class Pick(unittest.TestCase):
    def test_pick_most_recently_active(self):
        c = [(":1.5", "/MenuBar/1", 1000), (":1.9", "/MenuBar/1", 3000), (":1.5", "/MenuBar/2", 2000)]
        self.assertEqual(pick(c), (":1.9", "/MenuBar/1"))

    def test_pick_all_zero_uses_newest(self):
        c = [(":1.5", "/MenuBar/1", 0), (":1.9", "/MenuBar/1", 0)]
        self.assertEqual(pick(c), (":1.9", "/MenuBar/1"))

    def test_pick_newest_is_numeric_not_text(self):
        c = [(":1.9", "/MenuBar/1", 0), (":1.10", "/MenuBar/1", 0)]
        self.assertEqual(pick(c), (":1.10", "/MenuBar/1"))

    def test_pick_none(self):
        self.assertIsNone(pick([]))


if __name__ == "__main__":
    unittest.main()
