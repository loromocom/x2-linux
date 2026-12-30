"""ptr.py: a hand on the pointer of the test desktop (wlr virtual pointer over the
bare Wayland protocol, as panel/menu-crash-driver.py). Coordinates are logical.
usage: ptr.py click X Y
       ptr.py right X Y            the right button
       ptr.py hold X Y SECONDS     the left button, held down
       ptr.py drag X Y X2 Y2       with the left button down
       ptr.py move X Y             there, and no button
       ptr.py top X Y              turn the wheel up there, to the top of a page"""
import os, socket, struct, sys, time
W, H = 1329, 886

class Pointer:
    def __init__(self):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"]))
        self.send(1, 1, struct.pack("<I", 2))
        self.send(1, 0, struct.pack("<I", 3))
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
    def button(self, b, st):
        self.send(5, 2, struct.pack("<III", self.now(), b, st))
        self.send(5, 4, b"")

p = Pointer()
x, y = float(sys.argv[2]), float(sys.argv[3])
p.move(x - 3, y - 3); time.sleep(0.08); p.move(x, y); time.sleep(0.12)
if sys.argv[1] == "top":
    for i in range(20):
        p.send(5, 3, struct.pack("<IIi", p.now(), 0, -60 * 256))
        p.send(5, 4, b"")
        time.sleep(0.02)
elif sys.argv[1] == "move":
    pass
elif sys.argv[1] == "drag":
    x2, y2 = float(sys.argv[4]), float(sys.argv[5])
    p.button(0x110, 1); time.sleep(0.05)
    for i in range(1, 21):
        p.move(x + (x2 - x) * i / 20, y + (y2 - y) * i / 20); time.sleep(0.01)
    time.sleep(0.05); p.button(0x110, 0)
else:
    b = 0x111 if sys.argv[1] == "right" else 0x110
    p.button(b, 1); time.sleep(float(sys.argv[4]) if sys.argv[1] == "hold" else 0.05); p.button(b, 0)
time.sleep(0.15)
