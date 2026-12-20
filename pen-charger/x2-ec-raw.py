#!/usr/bin/env python3
# Sends one raw host command to the embedded controller through /dev/cros_ec.
# usage: x2-ec-raw.py <command hex> <version> <insize> [out bytes hex...]
import fcntl, struct, sys, os
cmd = int(sys.argv[1], 16); ver = int(sys.argv[2]); insize = int(sys.argv[3])
out = bytes(int(b, 16) for b in sys.argv[4:])
n = max(len(out), insize)
buf = bytearray(struct.pack("<IIIII", ver, cmd, len(out), insize, 0xff) + out + bytes(n - len(out)))
fd = os.open("/dev/cros_ec", os.O_RDWR)
try:
    r = fcntl.ioctl(fd, 0xC014EC00, buf)
except OSError as e:
    print("ioctl error:", e); sys.exit(1)
res = struct.unpack_from("<I", buf, 16)[0]
print("ret=%d result=%d data=%s" % (r, res, buf[20:20 + max(r, 0)].hex()))
