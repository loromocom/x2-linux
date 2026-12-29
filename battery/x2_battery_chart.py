"""The battery graph of Tablet settings: where everything goes, and the widget.

layout() turns the stretches of x2_battery.py into rectangles, a line, ticks and
a title; it knows nothing of GTK and is tested on any machine. chart() makes the
widget that draws them and says what is under the pointer.
"""
import datetime
import math
import time
from dataclasses import dataclass

import x2_battery

LEFT, RIGHT, TOP, BOTTOM = 58, 10, 10, 22       # around the plot: the ticks' words
COLUMN = 24         # the widest a day's column gets
THIN = 3            # the height of a part that has no figure, or next to none
STRIP = 12          # the band of colour under the level
FINGER = 12         # how near a finger has to come

# Checked with the dataviz validator, each against the others and for three kinds
# of colour blindness: in use, lid closed and charging pass in both looks, asleep
# is a grey well away from them in lightness. The rest is hatched (HATCH).
COLOURS = {
    "light": {"use": "#257de0", "closed": "#f47230", "asleep": "#c4c4cc", "hibernated": "#a3a3ad",
              "charging": "#00b894", "mixed": "#00b894", "off": "#c4c4cc", "unknown": "#8f8f99"},
    "dark": {"use": "#338ced", "closed": "#e76624", "asleep": "#64646e", "hibernated": "#7b7b85",
             "charging": "#00a888", "mixed": "#00a888", "off": "#64646e", "unknown": "#8f8f99"}}
HATCH = {"hibernated": -1, "mixed": 1, "off": 0, "unknown": 1}      # leaning which way; 0: an outline only


@dataclass(frozen=True)
class Part:
    x: float
    y: float
    w: float
    h: float
    kind: str
    short: tuple                            # what it says when it is pointed at
    lines: tuple = ()                       # and at a click; a day's column has none, it is opened
    day: datetime.date | None = None        # of a column
    hit: tuple | None = None                # (x, y, w, h) that answers to the pointer, if not itself


def days_back(day, now):
    return (datetime.date.fromtimestamp(now) - day).days


def _span(first, last):
    """"1 to 7 June", "29 May to 4 June"."""
    month = "" if first.month == last.month else first.strftime(" %B")
    return "%d%s to %d %s" % (first.day, month, last.day, last.strftime("%B"))


def _scale(top):
    """(end of the axis, step) in round figures, for a largest value."""
    for step in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000):
        if top <= step * 5:
            break
    return max(math.ceil(top / step - 1e-9), 1) * step, step


def layout(view, measure, found, now, full, width, height, back=0):
    """Where everything goes in WIDTH by HEIGHT. VIEW is "24h" (BACK 0: the last 24
    hours; more: that many days ago, midnight to midnight) or "7d" (BACK in weeks);
    MEASURE is "battery" or "draw"."""
    plot = (LEFT, TOP, max(width - LEFT - RIGHT, 1), max(height - TOP - BOTTOM, 1))
    today = datetime.date.fromtimestamp(now)
    out = (_day if view == "24h" else _week)(measure, found, now, full, plot, today, back)
    out.update(plot=plot, newer=back > 0, older=bool(found) and found[0].start < out.pop("start"),
               kinds=[k for k in x2_battery.NAMES if any(p.kind == k for p in out["parts"])])
    return out


def _yticks(plot, top, step, words):
    left, y, width, height = plot
    return [(y + height * (1 - i * step / top), words % (i * step)) for i in range(int(top / step + 0.5) + 1)]


def _day(measure, found, now, full, plot, today, back):
    left, y, width, height = plot
    if back:
        day = today - datetime.timedelta(days=back)
        start, end = x2_battery.midnight(day), x2_battery.midnight(day + datetime.timedelta(days=1))
        title = "Yesterday, %d %s" % (day.day, day.strftime("%B")) if back == 1 else \
            "%s %d %s" % (day.strftime("%A"), day.day, day.strftime("%B"))
    else:
        start, end, title = now - 86400, now, "Last 24 hours"

    def at(t):
        return left + width * (t - start) / (end - start)
    seen = [(s, x2_battery.clip([s], start, end)) for s in found]
    seen = [(s, cut[0]) for s, cut in seen if cut]
    parts, line = [], []
    if measure == "battery":
        top, step, words = 100, 25, "%d%%"
        for _, cut in seen:
            if cut.charge0 is not None and cut.charge1 is not None:
                for t, charge in ((cut.start, cut.charge0), (cut.end, cut.charge1)):
                    point = (at(t), y + height * (1 - min(charge / full, 1)))
                    if not line or line[-1] != point:
                        line.append(point)
    else:
        # A minute's average is a step of the gauge or two: it does not set the scale.
        draws = [s.draw for s, _ in seen if s.kind != "charging" and s.draw is not None and s.hours >= 0.1]
        top, step = _scale(max(draws, default=0) or 100)
        words = "%d mA"
    for s, cut in seen:
        x, w = at(cut.start), at(cut.end) - at(cut.start)
        whole = (x, y, w, height)
        box = whole
        if measure == "draw":
            draw = 0 if s.kind == "charging" or s.draw is None else s.draw
            h = min(max(height * draw / top, THIN), height)
            box = (x, y + height - h, w, h)
        parts.append(Part(*box, s.kind, tuple(x2_battery.short(s, full, measure)),
                          tuple(x2_battery.readout(s, full)), hit=whole))
    ticks, t = [], math.ceil(start / 900) * 900
    while t <= end:
        clock = time.localtime(t)
        if clock.tm_hour % 4 == 0 and clock.tm_min == 0:
            ticks.append((at(t), "%02d:00" % clock.tm_hour))
        t += 900
    return {"parts": parts, "line": line, "yticks": _yticks(plot, top, step, words), "xticks": ticks,
            "title": title, "start": start}


def _week(measure, found, now, full, plot, today, back):
    left, y, width, height = plot
    last = today - datetime.timedelta(days=7 * back)
    days = x2_battery.days(found, x2_battery.midnight(last) + 43200)
    slot = width / len(days)
    column = min(COLUMN, slot * 0.6)
    if measure == "battery":
        stacks = [[(k, d.used[k]) for k in x2_battery.COUNTED if d.used.get(k)] for d in days]
        unit, words = full / 100, "%d%%"
    else:
        stacks = [[("use", d.used["use"] / d.hours["use"])] if d.used.get("use") and d.hours["use"] >= 0.1 else []
                  for d in days]
        unit, words = 1, "%d mA"
    top, step = _scale(max(sum(v for _, v in stack) for stack in stacks) / unit or (20 if unit != 1 else 100))
    parts, ticks = [], []
    for i, (d, stack) in enumerate(zip(days, stacks)):
        middle, floor = left + slot * (i + 0.5), y + height
        ticks.append((middle, "%s %d" % (d.date.strftime("%a"), d.date.day)))
        for kind, value in stack:
            h = height * value / unit / top
            floor -= h
            parts.append(Part(middle - column / 2, floor, column, h, kind,
                              tuple(x2_battery.day_short(d, kind, full, measure)),
                              day=d.date, hit=(left + slot * i, floor, slot, h)))
    return {"parts": parts, "line": [], "yticks": _yticks(plot, top, step, words), "xticks": ticks,
            "title": "Last 7 days" if not back else _span(days[0].date, days[-1].date),
            "start": x2_battery.midnight(days[0].date)}


def part_at(parts, x, y, slack=0):
    """The part under a pointer, or the nearest within SLACK pixels. One too small
    for a finger is found beside a large one."""
    def box(p):
        return p.hit or (p.x, p.y, p.w, p.h)

    def away(p):
        bx, by, bw, bh = box(p)
        return math.hypot(max(bx - x, 0, x - bx - bw), max(by - y, 0, y - by - bh))
    small = [p for p in parts if min(box(p)[2:]) < slack and away(p) <= slack / 2]
    return min(small or [p for p in parts if away(p) <= slack], key=away, default=None)


def answer(part, lit, more, finger):
    """What a click, or a tap with a FINGER, on PART does while LIT is read, with MORE
    words or without: "show", "more", "less", "open" (its day) or "close"."""
    if part is None:
        return "close"
    if finger and part is not lit:
        return "show"
    if part.day:
        return "open"
    return "more" if not more else "close" if finger else "less"


# ---- drawing ----------------------------------------------------------------

LEGEND = 22         # the height of one row of it


def _ink(dark):
    return (1, 1, 1) if dark else (0, 0, 0)


def _colour(kind, dark):
    text = COLOURS["dark" if dark else "light"][kind]
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _text(cr, font, text, markup=False, width=None):
    from gi.repository import Pango, PangoCairo
    words = PangoCairo.create_layout(cr)
    if font:
        words.set_font_description(font)
    if markup:
        words.set_markup(text, -1)
    else:
        words.set_text(text, -1)
    if width:
        words.set_width(int(width * Pango.SCALE))
        words.set_wrap(Pango.WrapMode.WORD_CHAR)
    return words


def _small(font):
    if not font:
        return None
    font, size = font.copy(), font.get_size() * 0.85
    if font.get_size_is_absolute():     # pixels, as GTK gives it
        font.set_absolute_size(size)
    else:
        font.set_size(int(size))
    return font


def _fill(cr, x, y, w, h, kind, dark, alpha=1.0, round_top=0):
    """A box in the colour of a kind; hatched for those that only fill a gap."""
    if w <= 0 or h <= 0:
        return
    colour = _colour(kind, dark)
    cr.save()
    r = min(round_top, w / 2, h)
    cr.new_path()
    if r > 0.5:
        cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
        cr.arc(x + w - r, y + r, r, 1.5 * math.pi, 2 * math.pi)
        cr.line_to(x + w, y + h)
        cr.line_to(x, y + h)
        cr.close_path()
    else:
        cr.rectangle(x, y, w, h)
    if kind not in HATCH:
        cr.set_source_rgba(*colour, alpha)
        cr.fill()
    else:
        cr.clip()
        cr.set_source_rgba(*colour, 0.18 * alpha)
        cr.paint()
        cr.set_source_rgba(*colour, alpha)
        cr.set_line_width(1.4)
        lean = HATCH[kind]
        if lean:
            for i in range(int((w + h) / 6) + 2):
                a = x - h + i * 6
                cr.move_to(a, y + h if lean > 0 else y)
                cr.line_to(a + h, y if lean > 0 else y + h)
        else:
            cr.rectangle(x + 0.5, y + 0.5, w - 1, h - 1)
        cr.stroke()
    cr.restore()


def _gap(x, w):
    """A box with half the space to its neighbours taken off on each side."""
    return (x + 1, w - 2) if w > 4 else (x, max(w, 1))


def legend_rows(cr, font, kinds, width):
    """[[(kind, words, width)]]: as many rows as it takes."""
    rows, used = [[]], 0
    for kind in kinds:
        words = _text(cr, _small(font), x2_battery.NAMES[kind])
        w = 12 + 6 + words.get_pixel_size()[0] + 16
        if rows[-1] and used + w > width:
            rows.append([])
            used = 0
        rows[-1].append((kind, words, w))
        used += w
    return rows


def paint(cr, found, rows, width, height, dark, font=None, lit=None, spot=None, more=False):
    """Draw a layout() with its legend ROWS; LIT is the part pointed at, at SPOT."""
    from gi.repository import PangoCairo
    left, top, w, h = found["plot"]
    ink, small = _ink(dark), _small(font)
    level = bool(found["line"]) or found["yticks"][-1][1] == "100%" and not found["parts"]

    def write(words, x, y, alpha=0.65):
        cr.set_source_rgba(*ink, alpha)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, words)

    for i, (y, text) in enumerate(found["yticks"]):
        cr.set_source_rgba(*ink, 0.28 if i == 0 else 0.10)
        cr.rectangle(left, round(y) - (0 if i else 1), w, 1)
        cr.fill()
        words = _text(cr, small, text)
        tw, th = words.get_pixel_size()
        write(words, left - 6 - tw, y - th / 2)
    room = left - 30
    for x, text in found["xticks"]:
        words = _text(cr, small, text)
        tw, th = words.get_pixel_size()
        x = min(max(x - tw / 2, left - 12), width - tw)
        if x > room:
            write(words, x, top + h + 4)
            room = x + tw + 6

    topmost = {p.day: p for p in found["parts"] if p.day}
    for p in found["parts"]:
        x, pw = _gap(p.x, p.w) if not p.day else (p.x, p.w)
        if p.day:
            last = topmost[p.day] is p
            space = 0 if last or p.h <= 4 else 2
            _fill(cr, x, p.y + space, pw, p.h - space, p.kind, dark, round_top=4 if last else 0)
        elif found["line"] or level:
            _fill(cr, x, p.y, pw, p.h - STRIP - 2, p.kind, dark, 0.42 if p is lit else 0.13)
            _fill(cr, x, p.y + p.h - STRIP, pw, STRIP, p.kind, dark)
        else:
            _fill(cr, x, p.y, pw, p.h, p.kind, dark, round_top=min(4, pw / 4))
    if lit and not (found["line"] or level):
        x, y, pw, ph = (lit.x, lit.y, lit.w, lit.h) if lit.day else lit.hit
        cr.set_source_rgba(*ink, 0.16)
        cr.rectangle(x, y, max(pw, 1), ph)
        cr.fill()
    if found["line"]:
        cr.set_source_rgba(*ink, 0.85)
        cr.set_line_width(2)
        cr.set_line_join(1)         # round
        cr.new_path()
        for x, y in found["line"]:
            cr.line_to(x, y)
        cr.stroke()

    y = top + h + BOTTOM + 4
    for row in rows:
        x = left
        for kind, words, step in row:
            _fill(cr, x, y + 3, 12, 12, kind, dark)
            write(words, x + 18, y + 9 - words.get_pixel_size()[1] / 2, 0.8)
            x += step
        y += LEGEND
    if lit and spot:
        _say(cr, lit, spot, width, height, dark, font, more)


def _say(cr, part, spot, width, height, dark, font, more):
    """The readout beside the pointer, inside the graph, as large as the rows' text."""
    from gi.repository import GLib, PangoCairo
    name, figure, *rest = [GLib.markup_escape_text(x) for x in (part.lines if more else part.short)]
    text = "%s\n%s" % (name, "\n".join([figure] + rest)) if more else \
        "%s\n<b><big>%s</big></b>\n%s" % (name, figure, "\n".join(rest))
    words = _text(cr, font, text, True, min(400, width - 48))
    tw, th = words.get_pixel_size()
    w, h = tw + 34, th + 16
    x = spot[0] + 16 if spot[0] + 16 + w <= width - 2 else spot[0] - 16 - w
    x = min(max(x, 2), max(width - w - 2, 2))
    y = min(max(spot[1] - h / 2, 2), max(height - h - 2, 2))
    cr.new_path()
    for cx, cy, a in ((x + w - 8, y + 8, -0.5), (x + w - 8, y + h - 8, 0), (x + 8, y + h - 8, 0.5), (x + 8, y + 8, 1)):
        cr.arc(cx, cy, 8, a * math.pi, (a + 0.5) * math.pi)
    cr.close_path()
    cr.set_source_rgba(*((0.16, 0.16, 0.18) if dark else (1, 1, 1)), 0.97)
    cr.fill_preserve()
    cr.set_source_rgba(*_ink(dark), 0.25)
    cr.set_line_width(1)
    cr.stroke()
    _fill(cr, x + 10, y + 11, 10, 10, part.kind, dark)
    cr.set_source_rgba(*_ink(dark), 0.95)
    cr.move_to(x + 26, y + 8)
    PangoCairo.show_layout(cr, words)


def chart(on_day):
    """The widget. plot() gives it something to draw; ON_DAY(date) is called when a
    day's column is opened (a click, or a second tap with a finger)."""
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    gi.require_version("PangoCairo", "1.0")
    gi.require_foreign("cairo")
    from gi.repository import Adw, Gdk, Gtk

    class Chart(Gtk.DrawingArea):
        def __init__(self):
            super().__init__(hexpand=True, content_height=250)
            self.what, self.found = None, None      # what to draw, and where it was drawn last
            self.lit, self.spot = None, None        # the part that says something, and from where
            self.tapped = False                     # by a finger, which does not hover
            self.more = False                       # all of it, after a click
            self.fixed = None
            self.set_draw_func(self.draw)
            move = Gtk.EventControllerMotion()
            move.connect("motion", self.moved)
            move.connect("leave", self.left)
            self.add_controller(move)
            click = Gtk.GestureClick()
            click.connect("released", self.clicked)
            self.add_controller(click)
            style = Adw.StyleManager.get_default()
            style.connect("notify::dark", lambda *_: self.queue_draw())

        def plot(self, view, measure, found, now, full, back=0):
            """Draw this. Returns the title, and whether there is older and newer."""
            if self.what and self.what[:2] + self.what[5:] != (view, measure, back):
                self.light(None)
            self.what = (view, measure, found, now, full, back)
            self.queue_draw()
            about = layout(*self.what[:5], 640, 200, back)
            return {k: about[k] for k in ("title", "older", "newer", "kinds")}

        def point(self, fx, fy):
            """Light the part at this fraction of the plot: for pictures."""
            self.fixed = (fx, fy)

        def draw(self, _area, cr, width, height):
            if not self.what:
                return
            font = self.get_pango_context().get_font_description()
            kinds = layout(*self.what[:5], width, height, self.what[5])["kinds"]
            rows = legend_rows(cr, font, kinds, width - LEFT)
            self.found = layout(*self.what[:5], width, height - len(rows) * LEGEND - 4, self.what[5])
            if self.fixed:
                x, y, w, h = self.found["plot"]
                self.spot = (x + w * self.fixed[0], y + h * self.fixed[1])
            if self.spot:
                self.lit = part_at(self.found["parts"], *self.spot, FINGER if self.tapped else 1)
            paint(cr, self.found, rows, width, height, Adw.StyleManager.get_default().get_dark(), font,
                  self.lit, self.spot, self.more)

        def light(self, part, spot=None, tapped=False, more=False):
            if part is not self.lit or more != self.more:
                self.lit, self.spot, self.tapped, self.more = part, spot if part else None, tapped, more
                self.queue_draw()

        def moved(self, _controller, x, y):
            part = part_at(self.found["parts"], x, y, 1) if self.found else None
            if part is not self.lit:
                self.light(part, (x, y))

        def left(self, *_):
            if not self.tapped:
                self.light(None)

        def clicked(self, gesture, _count, x, y):
            if not self.found:
                return
            device = gesture.get_current_event_device()
            finger = device is not None and device.get_source() == Gdk.InputSource.TOUCHSCREEN
            part = part_at(self.found["parts"], x, y, FINGER if finger else 1)
            does = answer(part, self.lit, self.more, finger)
            if does == "open":
                self.light(None)
                on_day(part.day)
            elif does == "close":
                self.light(None)
            else:
                self.light(part, (x, y), finger, does == "more")

    return Chart()
