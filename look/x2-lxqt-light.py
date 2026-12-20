#!/usr/bin/env python3
"""x2-lxqt-light.py: writes the LXQt theme x2-light from x2-dark.

LXQt's own parts (the panel with its menus, the power menu, notifications,
the runner) take their colours from an LXQt theme, not from the Qt style.
x2-dark (panel/x2-shelf.py) is dark only, so in the light look these parts
stayed dark and got the light look's dark icons on top (seen 19 Dec).
This makes the light twin: every colour in the style sheets and pictures of
x2-dark turned round in lightness, greys to the light look's greys.
x2-appearance picks x2-dark or x2-light in lxqt.conf.
Run by look/install-look.sh; python3 with its standard library only.
"""
import colorsys, os, re, shutil, struct, sys, zlib

home = os.path.expanduser("~")
src = home + "/.local/share/lxqt/themes/x2-dark"
dst = home + "/.local/share/lxqt/themes/x2-light"
if not os.path.isdir(src):
    sys.exit("x2-lxqt-light: no " + src)

# The look's own colours first (dark -> light), the rest by rule.
FIXED = {"2e2e32": "ffffff", "46464b": "d2d2d7", "55555b": "c4c4c9", "f2f2f2": "1e1e21",
         "232323": "ebebed", "3c3c3c": "c4c4c9", "e1e6e6": "1e1e21"}   # the panel: as the light title bars


def turn(r, g, b):
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if s > 0.5 and 0.25 < l < 0.75:        # a real colour (red close mark, accent): keep
        return r, g, b
    l2 = 0.96 - 0.84 * l                   # black -> near white, white -> near black
    r2, g2, b2 = colorsys.hls_to_rgb(h, l2, s * 0.35)
    return round(r2 * 255), round(g2 * 255), round(b2 * 255)


def turn_hex(m):
    x = m.group(1).lower()
    if x in FIXED:
        return "#" + FIXED[x]
    return "#%02x%02x%02x" % turn(int(x[0:2], 16), int(x[2:4], 16), int(x[4:6], 16))


def text(s):
    s = re.sub(r"#([0-9a-fA-F]{6})\b", turn_hex, s)
    # white veils (hover, pressed) become black ones
    return re.sub(r"rgba\(\s*255\s*,\s*255\s*,\s*255\s*,", "rgba(0, 0, 0,", s)


def png(data):
    """8-bit RGB or RGBA, not interlaced: the same picture with turned colours."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return data
    pos, chunks = 8, []
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunks.append((kind, data[pos + 8:pos + 8 + n]))
        pos += 12 + n
    w, h, depth, ctype, _, _, lace = struct.unpack(">IIBBBBB", chunks[0][1])
    if depth != 8 or ctype not in (2, 6) or lace:
        return data
    bpp = 3 if ctype == 2 else 4
    raw = zlib.decompress(b"".join(c for k, c in chunks if k == b"IDAT"))
    stride, prev, out = w * bpp, bytearray(w * bpp), bytearray()
    for y in range(h):
        f = raw[y * (stride + 1)]
        row = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = row[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                row[i] = (row[i] + a) & 255
            elif f == 2:
                row[i] = (row[i] + b) & 255
            elif f == 3:
                row[i] = (row[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = bytearray(row)
        for x in range(0, stride, bpp):
            row[x:x + 3] = bytes(turn(row[x], row[x + 1], row[x + 2]))
        out += b"\x00" + row

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    keep = [(k, c) for k, c in chunks if k in (b"IHDR", b"tRNS")]
    return (data[:8] + b"".join(chunk(k, c) for k, c in keep)
            + chunk(b"IDAT", zlib.compress(bytes(out), 9)) + chunk(b"IEND", b""))


shutil.rmtree(dst, ignore_errors=True)
n = 0
for folder, _, names in os.walk(src):
    to = dst + folder[len(src):]
    os.makedirs(to, exist_ok=True)
    for name in names:
        a, b = folder + "/" + name, to + "/" + name
        if name.endswith(".x2-before-look"):
            continue
        if name.endswith((".qss", ".svg")):
            open(b, "w").write(text(open(a).read()).replace("x2-dark", "x2-light"))
        elif name.endswith(".png") and name != "preview.png":
            open(b, "wb").write(png(open(a, "rb").read()))
        else:
            shutil.copyfile(a, b)
        n += 1
print("x2-light: %d files in %s" % (n, dst))
