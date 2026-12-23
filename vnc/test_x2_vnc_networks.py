"""Tests for where screen sharing can be reached: x2-vnc-networks (the root
helper and what NetworkManager calls), the row "Share on this network" in
x2-settings, x2-setting's part, and the address list of x2-vnc. Run on any
machine:
    python3 -m unittest vnc/test_x2_vnc_networks.py

The programs run as they stand in the repository, with their system paths
pointed into a scratch folder, and stand-ins for nft (keeps the set in a file)
and nmcli (reads a made-up table of connections). The firewall rules
themselves are not tested here; see the log, 23 Dec 2026.
"""
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = "11111111-1111-4111-8111-111111111111"
CAFE = "22222222-2222-4222-8222-222222222222"
DOCK = "33333333-3333-4333-8333-333333333333"
TAIL = "44444444-4444-4444-8444-444444444444"
WIFI, CABLE = "802-11-wireless", "802-3-ethernet"

NFT = r"""#!/bin/sh
[ "$*" = "-f -" ] || exit 2
cat > /run/nft.in
[ -e /run/nft-refuses ] && { echo "Error: No such file or directory" >&2; exit 1; }
grep -qx 'flush set inet filter x2_vnc_networks' /run/nft.in && : > /run/set
sed -n 's/^add element inet filter x2_vnc_networks { \(.*\) }$/\1/p' /run/nft.in | tr -d '" ' | tr ',' '\n' >> /run/set
"""
NMCLI = r"""#!/bin/sh
[ -e /run/nm-down ] && { echo "Error: NetworkManager is not running." >&2; exit 8; }
case "$*" in
"-t -f UUID,TYPE,DEVICE,STATE connection show --active") cut -d: -f1-4 /run/nm ;;
"-t -f UUID,TYPE,DEVICE,NAME connection show --active") cut -d: -f1-3,5- /run/nm ;;
"-g GENERAL.CON-UUID device show "*) for d; do :; done; awk -F: -v d="$d" '$3 == d { print $1 }' /run/nm ;;
*) echo "nmcli stand-in: $*" >&2; exit 2 ;;
esac
"""


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp(prefix="x2-vnc-net-"))
        self.addCleanup(shutil.rmtree, self.dir)
        for d in ("/etc", "/run"):
            os.makedirs(self.dir + d)
        self.program("/bin/nft", NFT)
        self.program("/bin/nmcli", NMCLI)
        self.program("/bin/flock", "#!/bin/sh\nexit 0\n")
        self.program("/usr/local/sbin/x2-vnc-networks", self.source("vnc/x2-vnc-networks"))
        self.program("/usr/local/sbin/x2-setting", self.source("settings/x2-setting"))
        self.connections()
        self.put("/run/set", "")

    def source(self, name):
        with open(os.path.join(REPO, name)) as f:
            return f.read()

    def put(self, path, text):
        os.makedirs(os.path.dirname(self.dir + path), exist_ok=True)
        with open(self.dir + path, "w") as f:
            f.write(text)

    def get(self, path):
        try:
            with open(self.dir + path) as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def program(self, path, text):
        text = re.sub(r"(?<![\w./-])/(?=(etc/x2|run|usr/local/sbin)\b)", lambda _: self.dir + "/", text)
        text = text.replace("PATH=/usr/sbin:", "PATH=%s/bin:/usr/sbin:" % self.dir)
        self.put(path, text)
        os.chmod(self.dir + path, 0o755)

    def connections(self, *rows):
        """What NetworkManager has active: (uuid, type, device[, state[, name]])."""
        full = [(r + ("activated", "a name")[len(r) - 3:]) for r in rows] + [(TAIL, "tun", "tailscale0", "activated", "tailscale0")]
        self.put("/run/nm", "".join(":".join(r) + "\n" for r in full))

    def marks(self, *uuids):
        self.put("/etc/x2-vnc-networks", "".join(u + "\n" for u in uuids))

    def marked(self):
        return self.get("/etc/x2-vnc-networks").split()

    def run_program(self, path, *words, **env):
        env = dict(os.environ, PATH=self.dir + "/bin:" + os.environ["PATH"], **env)
        env.pop("CONNECTION_UUID", None) if "CONNECTION_UUID" not in env else None
        return subprocess.run([self.dir + path, *words], env=env, timeout=30, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def networks(self, *words, **env):
        return self.run_program("/usr/local/sbin/x2-vnc-networks", *words, **env)

    def event(self, device, action, uuid=None):
        return self.networks("event", device, action, **({"CONNECTION_UUID": uuid} if uuid else {}))

    def open(self):
        """The interfaces the firewall lets screen sharing in from."""
        return sorted(self.get("/run/set").split())


class Marking(Case):
    def test_marking_the_network_in_use_opens_it(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.assertEqual(self.networks("mark", HOME).returncode, 0)
        self.assertEqual((self.marked(), self.open()), ([HOME], ["wlan0"]))

    def test_marking_twice_is_one_mark(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.networks("mark", HOME)
        self.networks("mark", HOME)
        self.assertEqual(self.marked(), [HOME])

    def test_unmarking_closes_it_and_keeps_the_others(self):
        self.connections((HOME, WIFI, "wlan0"), (DOCK, CABLE, "eth0"))
        self.marks(HOME, DOCK)
        self.networks("sync")
        self.assertEqual(self.open(), ["eth0", "wlan0"])
        self.networks("unmark", HOME)
        self.assertEqual((self.marked(), self.open()), ([DOCK], ["eth0"]))

    def test_the_list_can_be_read_by_all_and_written_by_root_only(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.networks("mark", HOME)
        self.assertEqual(os.stat(self.dir + "/etc/x2-vnc-networks").st_mode & 0o777, 0o644)

    def test_only_a_wifi_or_cable_network_in_use_can_be_marked(self):
        self.connections((HOME, WIFI, "wlan0"))
        for uuid in (CAFE, TAIL, "", "wlan0", "11111111", HOME + "\n" + CAFE, HOME.replace("1", ".", 1), "-" * 36):
            self.assertNotEqual(self.networks("mark", uuid).returncode, 0, repr(uuid))
        self.assertEqual((self.marked(), self.open()), ([], []))

    def test_a_firewall_that_refuses_is_reported(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.put("/run/nft-refuses", "")
        done = self.networks("mark", HOME)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("firewall", done.stderr)

    def test_an_unknown_word_changes_nothing(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.marks(HOME)
        self.assertEqual(self.networks("open").returncode, 2)
        self.assertEqual(self.networks().returncode, 2)
        self.assertEqual(self.open(), [])


class NetworkEvents(Case):
    def test_a_marked_network_is_open_before_it_is_announced(self):
        self.marks(HOME)
        self.connections((HOME, WIFI, "wlan0", "activating"))
        self.event("wlan0", "pre-up", HOME)
        self.assertEqual(self.open(), ["wlan0"])

    def test_an_unmarked_network_stays_closed(self):
        self.marks(HOME)
        self.connections((CAFE, WIFI, "wlan0"))
        for action in ("pre-up", "up"):
            self.event("wlan0", action, CAFE)
            self.assertEqual(self.open(), [])

    def test_change_from_marked_to_unmarked_without_a_word_of_the_old_one(self):
        self.put("/run/set", "wlan0\n")
        self.marks(HOME)
        self.connections((CAFE, WIFI, "wlan0", "activating"))
        self.event("wlan0", "pre-up", CAFE)
        self.assertEqual(self.open(), [])

    def test_going_down_closes_at_once(self):
        self.put("/run/set", "wlan0\n")
        self.marks(HOME)
        self.connections((HOME, WIFI, "wlan0"))         # still listed at "pre-down"
        self.event("wlan0", "pre-down", HOME)
        self.assertEqual(self.open(), [])

    def test_down_of_the_old_network_after_the_new_one_came(self):
        self.marks(HOME)
        for state in ("activating", "activated"):
            self.connections((HOME, WIFI, "wlan0", state))
            self.event("wlan0", "pre-up", HOME)
            self.event("wlan0", "down", CAFE)
            self.assertEqual(self.open(), ["wlan0"], state)

    def test_down_with_nothing_after_it(self):
        self.put("/run/set", "wlan0\n")
        self.marks(HOME)
        self.connections((HOME, WIFI, "wlan0", "deactivating"))
        self.event("wlan0", "down", HOME)
        self.assertEqual(self.open(), [])

    def test_wifi_and_cable_each_by_its_own_mark(self):
        self.marks(DOCK)
        self.connections((HOME, WIFI, "wlan0"), (DOCK, CABLE, "eth0"))
        self.event("eth0", "up", DOCK)
        self.assertEqual(self.open(), ["eth0"])
        self.connections((HOME, WIFI, "wlan0"))
        self.event("eth0", "down", DOCK)
        self.assertEqual(self.open(), [])

    def test_an_event_without_a_connection_is_closed(self):
        self.put("/run/set", "wlan0\n")
        self.marks(HOME)
        self.event("wlan0", "up")
        self.assertEqual(self.open(), [])

    def test_other_events_change_nothing(self):
        self.put("/run/set", "wlan0\n")
        for device, action in (("", "hostname"), ("", "connectivity-change"), ("none", "connectivity-change"),
                               ("wlan0", "dhcp4-change"), ("tun0", "vpn-up")):
            self.assertEqual(self.event(device, action, CAFE).returncode, 0)
        self.assertEqual((self.open(), self.get("/run/nft.in")), (["wlan0"], ""))

    def test_no_networkmanager_no_list(self):
        self.put("/run/set", "wlan0\n")
        self.networks("sync")                           # no list of marks at all
        self.assertEqual(self.open(), [])
        self.put("/run/set", "wlan0\n")
        self.marks(HOME)
        self.connections((HOME, WIFI, "wlan0"))
        self.put("/run/nm-down", "")
        self.networks("sync")
        self.assertEqual(self.open(), [])

    def test_a_strange_interface_name_never_reaches_the_firewall(self):
        self.marks(HOME)
        for name in ('wlan0" } ; flush ruleset ; { "', "wlan0*", "a" * 16):
            self.event(name, "up", HOME)
            self.assertEqual(self.open(), [], name)
            self.assertNotIn("flush ruleset", self.get("/run/nft.in"))

    def test_the_mark_must_be_the_whole_line(self):
        self.marks("#" + HOME, HOME + " ", HOME[:35])
        self.connections((HOME, WIFI, "wlan0"))
        self.event("wlan0", "up", HOME)
        self.assertEqual(self.open(), [])


class RootSwitch(Case):
    def test_share_network_on_and_off(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.assertEqual(self.run_program("/usr/local/sbin/x2-setting", "share-network", "on", HOME).returncode, 0)
        self.assertEqual((self.marked(), self.open()), ([HOME], ["wlan0"]))
        self.assertEqual(self.run_program("/usr/local/sbin/x2-setting", "share-network", "off", HOME).returncode, 0)
        self.assertEqual((self.marked(), self.open()), ([], []))

    def test_without_a_network_it_is_refused(self):
        self.assertNotEqual(self.run_program("/usr/local/sbin/x2-setting", "share-network", "on").returncode, 0)


class SettingsRow(Case):
    def setUp(self):
        super().setUp()
        loader = SourceFileLoader("x2_settings_vnc", os.path.join(REPO, "settings/x2-settings"))
        self.s = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(self.s)
        self.s.VNC_NETWORKS = self.dir + "/etc/x2-vnc-networks"
        self.route, self.asked = "default via 192.0.2.1 dev wlan0 proto dhcp metric 600\n", []
        self.addresses = ("2: wlan0    inet 192.0.2.7/24 brd x scope global wlan0\n"
                          "3: eth0    inet 198.51.100.7/24 brd x scope global eth0\n"
                          "5: tailscale0    inet 203.0.113.7/32 scope global tailscale0\n")
        self.s.out = self.out
        self.s.root = lambda *words: self.asked.append(words) or True
        self.s.vnc_on = lambda: True

    def out(self, *cmd):
        if cmd[0] == "nmcli":
            return self.run_program("/bin/nmcli", *cmd[1:]).stdout
        return self.route if "route" in cmd else self.addresses if cmd[0] == "ip" else ""

    def row(self):
        rows = {r[1]: r for name, items in self.s.rows() if name == "Setup" for r in items}
        return rows["vnc-network"]

    def test_row_follows_the_network_in_use(self):
        self.connections((HOME, WIFI, "wlan0", "activated", "Upstairs"))
        kind, _, title, note, get, _ = self.row()
        self.assertEqual((kind, title), ("switch", "Share on this network"))
        self.assertFalse(get())
        self.assertIn("Upstairs", note())
        self.marks(HOME)
        self.assertTrue(get())
        self.assertIn("Upstairs", note())

    def test_switch_names_the_network_to_the_root_helper(self):
        self.connections((HOME, WIFI, "wlan0"))
        self.row()[5](True)
        self.row()[5](False)
        self.assertEqual(self.asked, [("share-network", "on", HOME), ("share-network", "off", HOME)])

    def test_wifi_and_cable_the_one_with_the_default_route(self):
        self.connections((HOME, WIFI, "wlan0"), (DOCK, CABLE, "eth0"))
        self.assertEqual(self.s.network_here()[0], HOME)
        self.route = "default via 198.51.100.1 dev eth0 metric 100\n" + self.route
        self.assertEqual(self.s.network_here()[0], DOCK)

    def test_a_name_with_a_colon(self):
        self.connections((HOME, WIFI, "wlan0", "activated", r"Up\:stairs"))
        self.assertEqual(self.s.network_here()[1], "Up:stairs")

    def test_without_a_network_the_switch_does_nothing(self):
        self.route = ""
        self.assertFalse(self.row()[4]())
        self.row()[5](True)
        self.assertEqual(self.asked, [])
        self.assertIn("Tailscale", self.row()[3]())

    def test_addresses_are_those_that_answer(self):
        self.connections((HOME, WIFI, "wlan0"), (CAFE, CABLE, "eth0"))
        self.assertIn("203.0.113.7", self.s.vnc_note())
        self.assertNotIn("192.0.2.7", self.s.vnc_note())
        self.marks(HOME)
        self.assertIn("192.0.2.7", self.s.vnc_note())
        self.assertNotIn("198.51.100.7", self.s.vnc_note())

    def test_show_names_no_network(self):
        self.connections((HOME, WIFI, "wlan0", "activated", "Upstairs"))
        self.assertNotIn("Upstairs", self.s.describe(self.row()))


class CommandLine(Case):
    def status(self):
        self.program("/bin/systemctl", "#!/bin/sh\nexit 0\n")
        self.program("/bin/ip", "#!/bin/sh\ncat <<'E'\n2: wlan0    inet 192.0.2.7/24 brd 192.0.2.255 scope global wlan0\n"
                                "5: tailscale0    inet 203.0.113.7/32 scope global tailscale0\nE\n")
        self.program("/x2-vnc", self.source("vnc/x2-vnc"))
        return {l.split()[0]: l for l in self.run_program("/x2-vnc", "status").stdout.splitlines() if l.startswith("  ")}

    def test_status_says_which_addresses_are_closed(self):
        self.connections((HOME, WIFI, "wlan0"))
        lines = self.status()
        self.assertIn("not shared", lines["192.0.2.7"])
        self.assertNotIn("not shared", lines["203.0.113.7"])
        self.marks(HOME)
        self.assertNotIn("not shared", self.status()["192.0.2.7"])


if __name__ == "__main__":
    unittest.main()
