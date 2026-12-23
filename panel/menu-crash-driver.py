"""Part of test-menu-crash.sh: a tray program with a nested menu, like the Wi-Fi
one, and a hand on the pointer.

Fixed cases: while the panel opens the submenu again after a change of the menu,
one thing happens: nothing, the pointer moves over other entries or away, a tap
on an entry of the submenu, or another change. "plain" is a tap with nothing
else going on.
"random": the menu is made anew again and again with new numbers for its entries,
as nm-applet does, while menus are opened, hovered over and tapped at random.
usage: menu-crash-driver.py <plain|none|move|leave|tap|again> <delay of the answer, ms> <rounds>
       menu-crash-driver.py random <seed> <seconds>
Ends with 0 if the panel stayed on the bus, 1 if it has gone, 2 if the test
itself did not work."""
import os, random, socket, struct, sys, time
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

SCEN, DELAY = sys.argv[1], int(sys.argv[2])   # random: DELAY is the seed
random.seed(DELAY)
base = [0]                                    # added to every number in the menu
ROUNDS = int(sys.argv[3])
SIDE = os.environ["SIDE"]                     # of the screen, where the tray is
W, H = 1280, 720
t0 = time.time()
loop = GLib.MainLoop()


def say(*a):
    print("%7.2f" % (time.time() - t0), *a, flush=True)


class Pointer:
    """wlr virtual pointer over the bare Wayland protocol; stays for the whole run."""
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
        self.send(1, 1, struct.pack("<I", 2))            # get_registry -> 2
        self.send(1, 0, struct.pack("<I", 3))            # sync -> 3
        buf, done, name = b"", False, None
        while not done:
            buf += self.s.recv(65536)
            while len(buf) >= 8:
                oid, so = struct.unpack_from("<II", buf)
                if len(buf) < so >> 16:
                    break
                body, buf = buf[8:so >> 16], buf[so >> 16:]
                if oid == 2 and so & 0xffff == 0:
                    n, ln = struct.unpack_from("<II", body)
                    if body[8:8 + ln - 1] == b"zwlr_virtual_pointer_manager_v1":
                        name = n
                done = done or oid == 3
        i = b"zwlr_virtual_pointer_manager_v1\0"
        self.send(2, 0, struct.pack("<II", name, len(i)) + i + b"\0" * (-len(i) % 4) + struct.pack("<II", 1, 4))
        self.send(4, 0, struct.pack("<II", 0, 5))
        self.s.setblocking(False)

    def send(self, oid, op, body):
        self.s.sendall(struct.pack("<II", oid, (8 + len(body)) << 16 | op) + body)

    def now(self):
        try:
            while self.s.recv(65536):
                pass
        except BlockingIOError:
            pass
        return int(time.monotonic() * 1000) & 0xffffffff

    def move(self, x, y):
        self.send(5, 1, struct.pack("<IIIII", self.now(), int(x), int(y), W, H))
        self.send(5, 4, b"")

    def click(self, button=0x110):
        for st in (1, 0):
            self.send(5, 2, struct.pack("<III", self.now(), button, st))
            self.send(5, 4, b"")
            if st:
                wait(40)


bus = Gio.DBusConnection.new_for_address_sync(os.environ["DBUS_SESSION_BUS_ADDRESS"],
    Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
V = GLib.Variant
SNI = "org.kde.StatusNotifierItem"
sx = "<node><interface name='%s'>" % SNI + "".join("<property name='%s' type='%s' access='read'/>" % p for p in
     [("Category", "s"), ("Id", "s"), ("Title", "s"), ("Status", "s"), ("Menu", "o"), ("ItemIsMenu", "b"), ("IconName", "s")]) + "</interface></node>"
mx = """<node><interface name='com.canonical.dbusmenu'><property name='Version' type='u' access='read'/><property name='Status' type='s' access='read'/>
<method name='GetLayout'><arg type='i' direction='in'/><arg type='i' direction='in'/><arg type='as' direction='in'/><arg type='u' direction='out'/><arg type='(ia{sv}av)' direction='out'/></method>
<method name='GetGroupProperties'><arg type='ai' direction='in'/><arg type='as' direction='in'/><arg type='a(ia{sv})' direction='out'/></method>
<method name='Event'><arg type='i' direction='in'/><arg type='s' direction='in'/><arg type='v' direction='in'/><arg type='u' direction='in'/></method>
<method name='AboutToShow'><arg type='i' direction='in'/><arg type='b' direction='out'/></method>
<signal name='LayoutUpdated'><arg type='u'/><arg type='i'/></signal></interface></node>"""
rev, about, clicked, opened = [1], [], [], []



def item(i, label, sub=False, enabled=True):
    p = {"label": V("s", label), "enabled": V("b", enabled), "visible": V("b", True)}
    if sub:
        p["children-display"] = V("s", "submenu")
    return V("(ia{sv}av)", (i, p, []))


def layout(parent):
    b = base[0]
    if parent == 0:
        kids = [item(b + 1, "Wi-Fi networks", enabled=False), item(b + 2, "Connected one"), item(b + 3, "Disconnect"),
                item(b + 10, "Available networks", sub=True), item(b + 11, "VPN connections", sub=True),
                item(b + 5, "Enable networking"), item(b + 6, "Connection information"), item(b + 7, "About")]
    elif parent == b + 10:
        kids = [item(b + 20 + k, "Network %d" % k) for k in range(9)]
    elif parent == b + 11:
        kids = [item(b + 40 + k, "VPN %d" % k) for k in range(3)]
    else:
        return None
    return V("(u(ia{sv}av))", (rev[0], (parent, {"children-display": V("s", "submenu")}, kids)))


def changed(parent=0):
    rev[0] += 1
    bus.emit_signal(None, "/Menu", "com.canonical.dbusmenu", "LayoutUpdated", V("(ui)", (rev[0], parent)))


def bad(inv, i):
    inv.return_dbus_error("com.canonical.dbusmenu.Error", "The ID supplied %d does not refer to a menu item we have" % i)


def mcall(conn, sender, path, iface, method, args, inv):
    a = args.unpack()
    known = a and (a[0] == 0 or isinstance(a[0], list) or base[0] < a[0] < base[0] + 100)
    if method == "GetLayout":
        l = layout(a[0])
        inv.return_value(l) if l else bad(inv, a[0])
    elif method == "AboutToShow":
        about.append((time.time(), a[0]))
        if not known:
            bad(inv, a[0])
        else:
            d = 0 if a[0] == 0 else random.choice([0, 0, 5, 30, 120, 300]) if SCEN == "random" else DELAY
            GLib.timeout_add(d, lambda: inv.return_value(V("(b)", (False,))) and False)
    elif method == "Event":
        if a[1] == "opened":
            opened.append(a[0])
        if a[1] == "opened" and a[0] == 0 and SCEN == "random":
            GLib.timeout_add(random.randint(5, 150), rebuild)
        if a[1] == "clicked":
            clicked.append(a[0] if known else -a[0])   # minus: an entry that is no more
        inv.return_value(None)
    else:
        inv.return_value(V("(a(ia{sv}))", ([],)))


def rebuild():
    base[0] += 100
    changed()
    return False


def mget(conn, sender, path, iface, prop):
    return V("u", 3) if prop == "Version" else V("s", "normal")


def sget(conn, sender, path, iface, prop):
    return {"Category": V("s", "SystemServices"), "Id": V("s", "x2-menu-test"), "Title": V("s", "test"), "Status": V("s", "Active"),
            "Menu": V("o", "/Menu"), "ItemIsMenu": V("b", False), "IconName": V("s", "network-wireless")}[prop]


bus.register_object("/StatusNotifierItem", Gio.DBusNodeInfo.new_for_xml(sx).interfaces[0], None, sget, None)
bus.register_object("/Menu", Gio.DBusNodeInfo.new_for_xml(mx).interfaces[0], mcall, mget, None)
WATCHER = "org.kde.StatusNotifierWatcher"
lost, seen = [False], [False]


def wait(ms):
    """Let time pass with the bus being answered; False when the panel has gone."""
    end = time.time() + ms / 1000
    GLib.timeout_add(ms, lambda: False)
    ctx = GLib.MainContext.default()
    while time.time() < end and not lost[0]:
        GLib.timeout_add(5, lambda: False)
        ctx.iteration(True)
    return not lost[0]


Gio.bus_watch_name_on_connection(bus, WATCHER, 0, lambda c, n, o: seen.__setitem__(0, True), lambda c, n: seen[0] and lost.__setitem__(0, True))
for _ in range(100):
    if seen[0]:
        break
    wait(100)
bus.call(WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem", V("(s)", (bus.get_unique_name(),)), None, 0, -1, None, None)
wait(1500)
p = Pointer()
# Places on the 1280x720 screen of the test, with Qt's own style.
ICON, MENUX, SUBX = ((1255, 699), 1180, 960) if SIDE == "Right" else ((22, 699), 150, 340)
ROW0, ROW = 518, 27


def row(n):
    p.move(MENUX, ROW0 + ROW * n)


def until(n, ms):
    """Until the panel has asked for the submenu n times."""
    end = time.time() + ms / 1000
    while time.time() < end and sum(a == 10 for t, a in about) < n and not lost[0]:
        wait(10)
    return sum(a == 10 for t, a in about) >= n


def end(code, text):
    say(text, "| opened", opened, "clicked", clicked)
    sys.exit(code)


def at_random(seconds):
    def scan():
        rebuild()
        GLib.timeout_add(random.randint(150, 2500), scan)
        return False

    def at(x, y):
        p.move(x, y); wait(8); p.move(x + 2, y + 2); wait(8)

    def tap(x, y, button=0x110):
        at(x, y); p.click(button)

    scan()
    done, stop = [], time.time() + seconds
    while time.time() < stop:
        done.append("icon"); tap(*ICON, 0x111)
        wait(random.choice([60, 200, 500]))
        for _ in range(random.randint(1, 6)):
            name, act = random.choices([
                ("over networks", lambda: at(MENUX, ROW0 + ROW * 3)), ("over vpn", lambda: at(MENUX, ROW0 + ROW * 4)),
                ("tap networks", lambda: tap(MENUX, ROW0 + ROW * 3)), ("over one", lambda: at(SUBX, ROW0 + ROW * random.randint(0, 7))),
                ("tap one", lambda: tap(SUBX, ROW0 + ROW * random.randint(0, 7))), ("tap outside", lambda: tap(640, 200)),
                ("icon", lambda: tap(*ICON, 0x111))], [35, 10, 15, 15, 15, 5, 5])[0]
            done.append(name); act()
            wait(random.choice([0, 20, 80, 250, 600]))
        done.append("tap outside"); tap(640, 200)
        if not wait(random.choice([50, 300])):
            say("THE PANEL HAS GONE after", len(done), "steps, the last:", ", ".join(done[-8:]))
            sys.exit(1)
    say(len(done), "steps in", seconds, "s, submenus opened", len([i for i in opened if i]))
    sys.exit(0)


if SCEN == "random":
    at_random(ROUNDS)
p.move(*ICON); wait(300); p.click(0x111); wait(1200)
p.move(MENUX, ROW0 + ROW * 3 - 4); wait(50); row(3)
if not until(1, 3000):
    end(2, "the submenu never opened")
wait(DELAY + 700)
if SCEN == "plain":
    p.move(SUBX, ROW0 + ROW * 3); wait(300); p.move(SUBX, ROW0 + ROW * 3 + 5); wait(300); p.click(); wait(600)
    end(1 if lost[0] else 0 if clicked == [24] else 2, "a tap on a network, nothing else going on")
for r in range(ROUNDS):
    n = sum(a == 10 for t, a in about)
    changed()                                  # the networks change: the panel reads the menu again
    if not until(n + 1, 4000):
        end(1 if lost[0] else 0 if r else 2, "round %d: the submenu was not opened again" % r)
    wait(min(60, DELAY // 3))                  # Qt is inside popup() now, waiting for the answer
    if SCEN == "move":
        for k in range(6):
            row(4 + k % 2); wait(20)
    elif SCEN == "leave":
        p.move(640, 200); wait(20); p.move(645, 205)
    elif SCEN == "tap":
        p.move(SUBX, ROW0 + ROW * 3); wait(20); p.move(SUBX, ROW0 + ROW * 3 + 4); wait(20); p.click()
    elif SCEN == "again":
        for k in range(3):
            changed(); wait(20)
    if not wait(DELAY + 900):
        end(1, "THE PANEL HAS GONE, round %d" % r)
    row(3); wait(400)
end(0, "%d rounds" % ROUNDS)
