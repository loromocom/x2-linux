#!/usr/bin/python3
"""stand-in.py: in the place of "x2-settings panel", for tests and pictures of
x2-quick. Speaks the same lines (quick/README.md) and switches nothing.
    X2_QUICK_HELPER="python3 -IS quick/stand-in.py [option ...]" x2-quick
options: --all on|off      every tile on, or off
         --mute            the speaker is muted
         --silent          says nothing at all
         --late            the first states come after 1 s
         --slow ID         answers for this tile after 1.5 s
         --refuse ID       this tile cannot be switched
         --die             ends after the first states
         --nonsense        damaged lines before the good ones
         --keys            a key sets the volume to 30, half a second after a slide
         --close           asks the window to close, after 1 s
         --log FILE        notes every line it gets, and "end" when the window is gone
"""
import sys
import threading
import time

WORDS = {"wifi": "Wi-Fi", "bluetooth": "Bluetooth", "mic": "Microphone", "night": "Night",
         "dark": "Dark", "sun": "Sun", "rotation": "Rotation", "awake": "Awake", "vnc": "Sharing"}
ON = {"wifi", "bluetooth", "dark", "awake"}


def main(args):
    def value(name, other=None):
        return args[args.index(name) + 1] if name in args else other

    def say(line):
        try:
            sys.stdout.write(line + "\n")
            sys.stdout.flush()
        except (OSError, ValueError):
            pass

    def note(line):
        if "--log" in args:
            with open(value("--log"), "a") as f:
                f.write(line + "\n")

    def tile(ident, on):
        word = "58 min" if ident == "awake" and on else WORDS[ident]
        say("tile %s %s %s" % (ident, "on" if on else "off", word))

    every, slow, refused = value("--all"), value("--slow"), value("--refuse")
    states = {i: every == "on" if every else i in ON for i in WORDS}
    if "--nonsense" in args:
        say("tile\ntile wifi maybe x\nslider volume x\n\n%s\ntile unknown on X" % ("x" * 5000))
    if "--late" in args:
        time.sleep(1)
    if "--silent" not in args:
        for ident, on in states.items():
            tile(ident, on)
        say("slider brightness 600 3 1200\nslider volume 40 0 100")
        say("mute " + ("on" if "--mute" in args else "off"))
        say("battery 79%, 11 h")
    if "--die" in args:
        return
    if "--close" in args:
        threading.Timer(1, say, ["close"]).start()
    for line in sys.stdin:
        line = line.rstrip("\n")
        note(line)
        words = line.split(" ")
        if words[0] == "set" and words[1] in WORDS:
            ident, on = words[1], words[2] == "on"
            if ident != refused:
                states[ident] = on
            if ident == slow:
                threading.Timer(1.5, lambda i=ident: tile(i, states[i])).start()
            else:
                tile(ident, states[ident])
        elif words[:2] == ["slide", "volume"] and "--keys" in args:
            args.remove("--keys")
            threading.Timer(0.5, say, ["slider volume 30 0 100"]).start()
    note("end")


if __name__ == "__main__":
    main(sys.argv[1:])
