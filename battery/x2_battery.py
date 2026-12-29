#!/usr/bin/python3
"""Where the battery went: from the sleep log to stretches, days and estimates.

Reads /var/log/x2-sleep.log, which the sleep hook, x2-awake-log, x2-charge-cap
and x2-switchd write (setup-hardware.sh, steps 3, 5 and 6). Nothing here opens a
window or keeps running: Tablet settings (settings/x2-settings, tab Power) calls
it when that tab is in view, and x2_battery_chart.py draws what it finds.
README.md beside this file says what is measured and what is not.
"""
import calendar
import datetime
import re
import sys
import time
from dataclasses import dataclass, replace

LOG = "/var/log/x2-sleep.log"
BATTERY = "/sys/class/power_supply/sbs-12-000b"

SHORT = 60          # seconds: a lid closed for less counts with what is around it
IDLE_DRAW = 40      # mA: less than this awake, before there were charger lines: it was charged
SLEEP_DRAW = 8      # mA: nor a sleep less than this (12 as a rule)
JITTER = 10         # mAh: the gauge may step up this much by itself
LIMITS = "/etc/x2-auto-hibernate"

NAMES = {"use": "In use", "closed": "Awake, lid closed", "asleep": "Asleep",
         "hibernated": "Hibernated", "charging": "On the charger",
         "mixed": "Partly on the charger", "off": "Off", "unknown": "No details"}
COUNTED = ("use", "closed", "asleep", "hibernated", "off", "unknown")   # what a day's total is made of

# What a wake-sources line names, as in "Last wake" of Tablet settings.
WAKERS = (("spi10.0", "fingerprint reader"), ("peripheral0", "pen"), ("1-1.4", "keyboard"),
          ("cros-ec-rtc", "clock"), ("keyboard-controller", "lid, power button or cover"),
          ("spi6.0", "controller"))


@dataclass(frozen=True)
class Stretch:
    """A time in which one thing was true. Kinds: use, closed (awake with the lid
    closed), asleep, hibernated, charging, mixed (partly on the charger), off,
    unknown (no details)."""
    start: float                    # epoch seconds
    end: float
    kind: str
    charge0: float | None           # mAh in the battery at both ends
    charge1: float | None
    programs: tuple = ()            # (("firefox", 26.8), ...): percent of one core, at most three
    counted: tuple | None = None    # (start, end) the programs were counted over
    backlight: int | None = None    # out of 1600
    woke: str = ""                  # what ended a sleep

    @property
    def hours(self):
        return (self.end - self.start) / 3600

    @property
    def used(self):
        """mAh taken out of the battery; None if that is not known."""
        if self.kind == "mixed" or self.charge0 is None or self.charge1 is None:
            return None
        used = self.charge0 - self.charge1
        if self.kind == "charging":
            return used
        return None if used < -JITTER else max(used, 0)

    @property
    def draw(self):
        """mA on average; None if that is not known."""
        return None if self.used is None else self.used / self.hours


# ---- the log ----------------------------------------------------------------

def read_log(path=LOG, limit=2_000_000):
    """The lines in the last LIMIT bytes (some two months)."""
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(size - limit, 0))
            data = f.read()
    except OSError:
        return []
    if size > limit:
        data = data.partition(b"\n")[2]
    return data.decode(errors="replace").splitlines()


def _time(text):
    """Epoch seconds of 2026-06-01T08:00:00Z, or None."""
    if len(text) != 20 or text[10] != "T" or text[19] != "Z":
        return None
    try:
        return calendar.timegm((int(text[:4]), int(text[5:7]), int(text[8:10]),
                                int(text[11:13]), int(text[14:16]), int(text[17:19])))
    except ValueError:
        return None


def _charge(fields):
    """mAh, or None."""
    text = fields.get("charge_now_uAh", "")
    return int(text) / 1000 if text.isdigit() else None


class _Span:
    """From one reading of the battery to the next that ends it."""
    ENDS = {"awake": ("pre", "stop"), "asleep": ("post",), "off": ("start",)}

    def __init__(self, t, word, charge, on, lid, hibernated, watched):
        self.start, self.charge0, self.on0, self.lid = t, charge, on, lid
        self.state = {"pre": "asleep", "stop": "off"}.get(word, "awake")
        self.woken = word == "post"
        self.hibernated = hibernated
        self.watched = watched      # the log tells of the charger by now
        self.marks = []             # (time, "lid" or "charger", closed or on, mAh or None)
        self.programs, self.backlight, self.woke = (), None, ""
        self.whole, self.running = False, False

    def close(self, t, word, charge, on):
        self.end, self.charge1, self.on1 = t, charge, on
        self.whole = word in self.ENDS[self.state]

    def stretches(self):
        if not self.whole:
            return [self.part("unknown")]
        if self.state == "off":
            return [self.part("off")]
        if self.state == "awake":
            return self.awake()
        used = self.charge0 - self.charge1
        # Connecting the charger ends a sleep: one that drew what a sleep draws
        # was on battery until then.
        if (self.on0 and self.on1) or (self.on0 != self.on1 and used * 3600 < SLEEP_DRAW * (self.end - self.start)):
            return [self.part("charging")]
        if used < -JITTER:
            return [self.part("mixed")]
        return [self.part("hibernated" if self.hibernated else "asleep")]

    def part(self, kind):
        return Stretch(self.start, self.end, kind, self.charge0, self.charge1, woke=self.woke)

    def charged_unseen(self):
        """Was it on the charger for a time that no line tells?"""
        if any(m[1] == "charger" for m in self.marks):
            return False
        if self.on0 or self.on1:
            return self.on0 != self.on1 and not self.running
        least = 0 if self.watched else IDLE_DRAW * (self.end - self.start) / 3600
        used = self.charge0 - self.charge1
        return used < -JITTER or (least >= 5 and used < least)

    def awake(self):
        if self.charged_unseen():
            return [self.part("mixed")]
        # Cut at each mark; a cut without a reading shares the charge by time.
        points = [[self.start, self.charge0]] + [[m[0], m[3]] for m in self.marks] + [[self.end, self.charge1]]
        known = [p for p in points if p[1] is not None]
        for p in points:
            if p[1] is None:
                a = [k for k in known if k[0] <= p[0]][-1]
                b = [k for k in known if k[0] >= p[0]][0]
                p[1] = a[1] + (b[1] - a[1]) * (p[0] - a[0]) / ((b[0] - a[0]) or 1)
        lid, on, parts = self.lid, self.on0, []
        for i, (a, b) in enumerate(zip(points, points[1:])):
            if i:
                if self.marks[i - 1][1] == "lid":
                    lid = self.marks[i - 1][2]
                else:
                    on = self.marks[i - 1][2]
            if b[0] > a[0]:
                parts.append(Stretch(a[0], b[0], "charging" if on else "closed" if lid else "use", a[1], b[1],
                                     self.programs, (self.start, self.end) if self.programs else None, self.backlight))
        parts = _joined(parts)
        for i, p in enumerate(parts):
            if p.kind == "closed" and p.end - p.start < SHORT:
                # Alone: the clock woke it, or nobody answered. No fault to show.
                parts[i] = replace(p, kind=parts[i - 1 if i else 1].kind if len(parts) > 1 else "use")
        return _joined(parts)


def _joined(parts):
    """Neighbours of one kind as one stretch."""
    out = []
    for p in parts:
        if out and out[-1].kind == p.kind:
            out[-1] = replace(out[-1], end=p.end, charge1=p.charge1)
        else:
            out.append(p)
    return out


def _programs(words):
    found = []
    for w in words:
        m = re.fullmatch(r"(.+)=(\d+(?:\.\d+)?)%", w)
        if m:
            found.append((m.group(1), float(m.group(2))))
    return tuple(found[:3])


def _woke(words):
    names = [n for key, n in WAKERS if any(key in w for w in words)]
    if "controller" in names and len(names) > 1:
        names.remove("controller")
    return " and ".join(names) or " ".join(w for w in words if w != "none")


def _brightness(text):
    """Of "after the wake>at the sleep" the larger: an idle screen is dimmed."""
    values = [int(v) for v in text.split(">") if v.isdigit()]
    return max(values) if values else None


def stretches(lines, running=None, now=None):
    """The log as stretches, oldest first, without gaps or overlaps. RUNNING (see
    running()) closes the one that has not ended, at NOW."""
    events = []
    for line in lines:
        words = line.split()
        t = _time(words[0]) if len(words) > 1 else None
        if t is not None:
            events.append((t, words[1], words[2:]))
    events.sort(key=lambda e: e[0])

    spans, span, lid, watched = [], None, False, False
    for t, word, rest in events:
        fields = dict(w.split("=", 1) for w in rest if "=" in w)
        if word in ("pre", "post", "start", "stop"):
            charge, on = _charge(fields), fields.get("status") != "Discharging"
            if charge is None:
                continue
            if span:
                span.close(t, word, charge, on)
                spans.append(span)
            if word == "start":
                lid = False         # x2-switchd says so at once if it is closed
            span = _Span(t, word, charge, on, lid, rest[:1] == ["hibernate"], watched)
        elif word == "lid" and rest and rest[0] in ("open", "closed"):
            lid = rest[0] == "closed" and fields.get("display") != "yes"
            if span and span.state == "awake":
                span.marks.append((t, "lid", lid, _charge(fields)))
        elif word == "charger" and rest and rest[0] in ("on", "off"):
            watched = True
            if span and span.state == "awake":
                span.marks.append((t, "charger", rest[0] == "on", _charge(fields)))
        elif word in ("awake", "awake-cpu"):
            # Written after the sleep's own line, but before that of a shutdown.
            of = span if span and span.state == "awake" else spans[-1] if spans else None
            if of and of.state == "awake":
                if word == "awake-cpu":
                    of.programs = _programs(rest)
                else:
                    of.backlight = _brightness(fields.get("backlight", ""))
        elif word == "wake-sources" and spans and spans[-1].state == "asleep":
            spans[-1].woke = _woke(rest)
        elif word == "sleep-state" and fields.get("since_resume") == "boot":
            # No wake since the start: a restart before there were start lines.
            if spans and spans[-1].woken:
                spans[-1].whole = False
    if span and running and now is not None:
        span.running = True
        span.close(now, "pre" if span.state == "awake" else "", running["charge"], running["status"] != "Discharging")
        spans.append(span)
    return [p for s in spans if s.end > s.start for p in s.stretches()]


def running(battery=BATTERY):
    """What the battery says now, for the stretch that has not ended."""
    try:
        with open(battery + "/charge_now") as c, open(battery + "/status") as s:
            return {"charge": int(c.read()) / 1000, "status": s.read().strip()}
    except (OSError, ValueError):
        return None


def lid_lines(journal):
    """Lid lines for the log out of the journal of x2-switchd, for the time before
    it wrote them itself (journalctl -u x2-switchd -o short-unix)."""
    lines, last = [], None
    for line in journal:
        m = re.match(r"(\d+)\S* .*: switches 0x[0-9a-f]+: lid (open|CLOSED),", line)
        if m and m.group(2).lower() != last:
            last = m.group(2).lower()
            lines.append(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(m.group(1))))
                         + " lid %s display=unknown" % last)
    return lines


# ---- days and estimates -----------------------------------------------------

@dataclass(frozen=True)
class Day:
    date: datetime.date
    used: dict          # kind -> mAh, for the kinds in COUNTED
    hours: dict         # kind -> hours, for all of them

    @property
    def total(self):
        return sum(self.used.values())


def clip(found, start, end):
    """The part from START to END. A stretch that is cut shares its charge by time."""
    out = []
    for s in found:
        if s.end <= start or s.start >= end:
            continue
        a, z = max(s.start, start), min(s.end, end)
        if (a, z) != (s.start, s.end):
            c0, c1 = s.charge0, s.charge1
            if c0 is not None and c1 is not None:
                rate = (c1 - c0) / (s.end - s.start)
                c0, c1 = c0 + rate * (a - s.start), c0 + rate * (z - s.start)
            s = replace(s, start=a, end=z, charge0=c0, charge1=c1)
        out.append(s)
    return out


def midnight(day):
    """Epoch seconds of the local midnight that a day begins with."""
    return datetime.datetime(day.year, day.month, day.day).timestamp()


def days(found, now, count=7):
    """The last COUNT calendar days in local time, oldest first, today last."""
    today, out = datetime.date.fromtimestamp(now), []
    for back in range(count - 1, -1, -1):
        day = today - datetime.timedelta(days=back)
        used, hours = {}, {}
        for s in clip(found, midnight(day), midnight(day + datetime.timedelta(days=1))):
            hours[s.kind] = hours.get(s.kind, 0) + s.hours
            if s.kind in COUNTED and s.used is not None:
                used[s.kind] = used.get(s.kind, 0) + s.used
        out.append(Day(day, used, hours))
    return out


def limits(path=LIMITS):
    """(hours asleep, percent) at which the tablet hibernates by itself, or None."""
    try:
        with open(path) as f:
            text = f.read()
    except OSError:
        return None
    found = dict(re.findall(r"^(hours|percent)=(\d+)\s*$", text, re.M))
    return (int(found["hours"]), int(found["percent"])) if len(found) == 2 else None


def estimates(found, now, charge, full, cap, limit):
    """How long the battery lasts, from the 7 days before NOW: hours of use, days of
    use and sleep as they were (down to the percentage of LIMIT, where it
    hibernates), percent a day asleep. Each from here, from the charge cap (CAP
    percent, or None) and from full. None with too little to go by."""
    hours, used = {"use": 0, "asleep": 0}, {"use": 0, "asleep": 0}
    for s in clip(found, now - 7 * 86400, now):
        if s.kind in hours and s.used is not None:
            hours[s.kind] += s.hours
            used[s.kind] += s.used
    if hours["use"] < 1 or hours["asleep"] < 6 or not used["use"]:
        return None
    from_ = [("here", charge)] + ([("%d%%" % cap, full * cap / 100)] if cap else []) + [("full", full)]
    draw, mix = used["use"] / hours["use"], sum(used.values()) / sum(hours.values())
    floor = full * limit[1] / 100 if limit else 0
    return {"use": [(w, c / draw) for w, c in from_],
            "mix": [(w, max(c - floor, 0) / mix / 24) for w, c in from_],
            "asleep": used["asleep"] / hours["asleep"] * 24 / full * 100}


# ---- words ------------------------------------------------------------------

def _length(hours):
    if hours * 3600 < 60:
        return "under a minute"
    h, m = divmod(int(hours * 60 + 0.5), 60)
    return " ".join(["%d h" % h] * (h > 0) + ["%d min" % m] * (m > 0))


def _clock(t):
    return time.strftime("%H:%M", time.localtime(t))


def _day(t):
    d = datetime.date.fromtimestamp(t)
    return "%d %s" % (d.day, d.strftime("%b"))


def _percent(value):
    return "under 1%" if value < 0.5 else "%.0f%%" % value


def _amount(mah, full, word):
    if not full:
        return "%.0f mAh %s" % (mah, word)
    text = "%s %s (%.0f mAh)" % (_percent(mah / full * 100), word, mah)
    return text[0].upper() + text[1:]


def readout(s, full):
    """All that is known of a stretch, line by line; the first is its name. FULL is
    what the battery holds today, in mAh."""
    same = _day(s.start) == _day(s.end)
    lines = [NAMES[s.kind], "%s to %s, %s" % (_clock(s.start) if same else _day(s.start) + " " + _clock(s.start),
                                              _clock(s.end) if same else _day(s.end) + " " + _clock(s.end),
                                              _length(s.hours))]
    if s.kind == "charging" and s.used is not None:
        lines.append(_amount(-s.used, full, "added") if s.used < -JITTER else
                     _amount(s.used, full, "used") if s.used > JITTER else "Nothing added")
    elif s.kind == "mixed":
        lines.append("No figure: it was charged for a part of this time")
    elif s.used is not None:
        lines.append(_amount(s.used, full, "used") + (", %.0f mA on average" % s.draw if s.hours >= 0.1 else ""))
    if s.kind == "unknown":
        lines.append("There was a restart in this time")
    if s.kind == "use" and s.backlight is not None:
        lines.append("Brightness %d" % s.backlight)     # as the tab Screen counts it
    if s.programs:
        lines.append("Busiest from %s to %s: %s of one processor core" % (
            _clock(s.counted[0]), _clock(s.counted[1]),
            ", ".join("%s %s" % (n.replace("_", " "), _percent(p)) for n, p in s.programs)))
    if s.woke:
        lines.append("Woken by the " + s.woke)
    return lines


def _figure(used, hours, full, measure, word=""):
    """"6% in 1 h", or in the graph of the draw "190 mA for 1 h"."""
    if measure == "draw" and hours >= 0.1 and not word:
        return "%.0f mA for %s" % (used / hours, _length(hours))
    share = _percent(used / full * 100) if full else "%.0f mAh" % used
    return "%s%s in %s" % (share[0].upper() + share[1:], word, _length(hours))


def short(s, full, measure):
    """readout() in three short lines, for reading at a glance."""
    days = s.hours >= 24
    if s.used is None:
        figure = _length(s.hours)
    elif s.kind == "charging" and s.used <= JITTER:
        figure = _figure(-s.used, s.hours, full, measure, " added") if s.used < -JITTER else \
            "Nothing added in " + _length(s.hours)
    else:
        figure = _figure(s.used, s.hours, full, measure)
    return [NAMES[s.kind], figure, " to ".join((_day(t) + " " if days else "") + _clock(t) for t in (s.start, s.end))]


def day_short(d, kind, full, measure):
    """The same of one kind on one day, with the day as a whole."""
    total = _percent(d.total / full * 100) if full else "%.0f mAh" % d.total
    return [NAMES[kind], _figure(d.used.get(kind, 0), d.hours.get(kind, 0), full, measure),
            "%s %d %s, %s%s in all" % (d.date.strftime("%a"), d.date.day, d.date.strftime("%B"), total,
                                       " or more" if d.hours.get("mixed") else "")]


def estimate_rows(e, limit):
    """[(title, value)] of the three rows under the graph."""
    titles = ("In use without a pause", "As in the last 7 days", "Asleep")
    if not e:
        return [(t, "Not enough use on battery yet") for t in titles]

    def hours(h):
        return "%.0f h" % h if h >= 1 else "%.0f min" % (h * 60)

    def in_days(d):
        return "%.1f days" % d if d >= 1 else hours(d * 24)

    def row(values, words):
        return ", ".join("%s %s" % (words(v), "now" if w == "here" else "from " + w) for w, v in values)
    asleep = "%.0f%% a day" % e["asleep"]
    if limit:
        asleep += "; hibernates after %d h or at %d%%" % limit
    return list(zip(titles, (row(e["use"], hours), row(e["mix"], in_days), asleep)))


# ---- by hand ----------------------------------------------------------------

def main(argv):
    """x2_battery.py [LOG]: the last 24 hours, the last days and the estimates.
    x2_battery.py lid-lines: the journal on standard input to lines for the log."""
    if argv[1:] == ["lid-lines"]:
        print("\n".join(lid_lines(sys.stdin)))
        return 0
    path = argv[1] if len(argv) > 1 else LOG
    lines = read_log(path)
    here = running() if path == LOG else None
    found = stretches(lines, here, time.time())
    if not found:
        print("Nothing recorded yet")
        return 1
    now, charge = found[-1].end, found[-1].charge1
    full = None
    try:
        with open(BATTERY + "/charge_full") as f:
            full = int(f.read()) / 1000
    except (OSError, ValueError):       # another machine: near enough, from the log
        for m in re.finditer(r"charge_now_uAh=(\d+) .*capacity=(\d+)", "\n".join(lines[-200:])):
            full = int(m.group(1)) / 10 / max(int(m.group(2)), 1)
    for s in clip(found, now - 86400, now):
        print(" | ".join(readout(s, full)))
    print()
    for d in days(found, now):
        print("%s  %4.0f mAh  %s" % (d.date, d.total, ", ".join(
            "%s %.0f mAh in %s" % (NAMES[k].lower(), v, _length(d.hours[k])) for k, v in d.used.items())))
    print()
    if full:
        limit = limits()
        for title, value in estimate_rows(estimates(found, now, charge, full, None, limit), limit):
            print("%s: %s" % (title, value))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
