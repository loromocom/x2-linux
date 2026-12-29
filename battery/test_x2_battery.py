"""Tests for the battery graphs' figures (x2_battery.py, x2_battery_chart.py). Run
on any machine:
    python3 -m unittest battery/test_x2_battery.py

The logs are made up, in the form that the sleep hook and its neighbours write
(setup-hardware.sh, steps 3, 5 and 6): 1 June 2026 and after, in UTC.
"""
import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import x2_battery as b            # noqa: E402
import x2_battery_chart as c      # noqa: E402

SUSPENDED = ("pre suspend", "post suspend")


def at(text):
    """Epoch seconds of "08:00", "08:00:30" or "2 08:00" (the 2nd of June)."""
    day, _, clock = text.rpartition(" ")
    h, m, s = (clock.split(":") + ["0"])[:3]
    return datetime(2026, 6, int(day or 1), int(h), int(m), int(s), tzinfo=timezone.utc).timestamp()


def log(*rows):
    """Lines from (time, words[, mAh[, status]])."""
    lines = []
    for when, words, *rest in rows:
        line = datetime.fromtimestamp(at(when), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ ") + words
        if rest:
            line += " charge_now_uAh=%d voltage_now_uV=8000000 status=%s" % (
                rest[0] * 1000, rest[1] if len(rest) > 1 else "Discharging")
        lines.append(line)
    return lines


def kinds(found):
    return [s.kind for s in found]


class Stretches(unittest.TestCase):
    """The use of an hour, 08:00 to 09:00, is 240 mAh throughout."""
    WAKE, SLEEP = ("08:00", "post suspend", 3000), ("09:00", "pre suspend", 2760)

    def hour(self, *between, wake=None, sleep=None):
        return b.stretches(log(wake or self.WAKE, *between, sleep or self.SLEEP))

    def test_use_and_sleep(self):
        found = b.stretches(log(self.WAKE, self.SLEEP, ("19:00", "post suspend", 2640)))
        self.assertEqual(kinds(found), ["use", "asleep"])
        self.assertEqual([s.used for s in found], [240, 120])
        self.assertEqual([s.draw for s in found], [240, 12])
        self.assertEqual([(s.start, s.end) for s in found],
                         [(at("08:00"), at("09:00")), (at("09:00"), at("19:00"))])

    def test_lid_closed_is_cut_out(self):
        found = self.hour(("08:30", "lid closed display=no", 2880), ("08:50", "lid open display=no", 2820))
        self.assertEqual(kinds(found), ["use", "closed", "use"])
        self.assertEqual([s.used for s in found], [120, 60, 60])

    def test_lid_line_without_a_charge(self):
        found = self.hour(("08:30", "lid closed display=unknown"), ("08:50", "lid open display=unknown"))
        self.assertEqual(kinds(found), ["use", "closed", "use"])
        self.assertAlmostEqual(found[1].used, 80)

    def test_lid_with_a_display_is_use(self):
        found = self.hour(("08:30", "lid closed display=yes", 2880))
        self.assertEqual(kinds(found), ["use"])
        self.assertEqual(found[0].used, 240)

    def test_display_taken_away_while_closed(self):
        found = self.hour(("08:20", "lid closed display=yes", 2920), ("08:40", "lid closed display=no", 2840))
        self.assertEqual(kinds(found), ["use", "closed"])
        self.assertEqual(found[1].used, 80)

    def test_short_closing_joins(self):
        found = self.hour(("08:30", "lid closed display=no", 2880), ("08:30:40", "lid open display=no", 2877))
        self.assertEqual(kinds(found), ["use"])
        self.assertEqual(found[0].used, 240)

    def test_closed_just_before_the_sleep_joins(self):
        self.assertEqual(kinds(self.hour(("08:59:59", "lid closed display=no", 2760))), ["use"])

    def test_lid_stays_closed_over_a_sleep(self):
        """Woken with the lid closed (by the pen, say) and not opened."""
        found = b.stretches(log(self.WAKE, ("08:59:59", "lid closed display=no", 2760), self.SLEEP,
                                ("10:00", "post suspend", 2748), ("11:00", "pre suspend", 2600)))
        self.assertEqual(kinds(found), ["use", "asleep", "closed"])

    def test_opened_at_the_wake(self):
        """The lid's line comes a moment after the wake that the opening caused."""
        found = b.stretches(log(self.WAKE, ("08:59:59", "lid closed display=no", 2760), self.SLEEP,
                                ("10:00", "post suspend", 2748), ("10:00:02", "lid open display=no", 2748),
                                ("11:00", "pre suspend", 2508)))
        self.assertEqual(kinds(found), ["use", "asleep", "use"])
        self.assertEqual(found[2].used, 240)

    def test_charger_cuts(self):
        found = self.hour(("08:30", "charger on", 2880, "Charging"), sleep=("09:00", "pre suspend", 3400, "Charging"))
        self.assertEqual(kinds(found), ["use", "charging"])
        self.assertEqual([s.used for s in found], [120, -520])

    def test_charger_taken_away(self):
        found = self.hour(("08:30", "charger off", 3240), wake=("08:00", "post suspend", 3000, "Charging"),
                          sleep=("09:00", "pre suspend", 3120))
        self.assertEqual(kinds(found), ["charging", "use"])

    def test_on_the_charger_throughout(self):
        found = self.hour(wake=("08:00", "post suspend", 2700, "Not charging"),
                          sleep=("09:00", "pre suspend", 2700, "Not charging"))
        self.assertEqual(kinds(found), ["charging"])

    def test_old_stretch_with_charger_is_mixed(self):
        found = self.hour(wake=("08:00", "post suspend", 2700, "Charging"))
        self.assertEqual(kinds(found), ["mixed"])
        self.assertIsNone(found[0].used)
        self.assertIsNone(found[0].draw)

    def test_a_low_draw_counts_once_the_charger_is_logged(self):
        """Awake with the lid closed and the display off, 38 mA: since the charger's
        lines there is no charging unseen, and this is what the graph is for."""
        night = (("08:00", "post suspend", 3000), ("08:00:03", "lid closed display=no", 3000),
                 ("12:30", "pre suspend", 2830))
        self.assertEqual(kinds(b.stretches(log(*night))), ["mixed"])
        found = b.stretches(log(("07:00", "charger off", 3010), *night))
        self.assertEqual(kinds(found), ["use", "closed"])
        self.assertEqual(found[1].used, 170)
        rose = b.stretches(log(("07:00", "charger off", 3010), night[0], ("12:30", "pre suspend", 3050)))
        self.assertEqual(kinds(rose), ["mixed"])        # but it cannot rise by itself

    def test_a_short_wake_with_the_lid_closed_is_no_fault(self):
        """The clock wakes it for the hibernation, or nobody answers: 20 s."""
        found = b.stretches(log(("08:00", "pre suspend", 3000), ("08:00:01", "lid closed display=no", 3000),
                                ("12:00", "post suspend", 2952), ("12:00:20", "pre suspend", 2951),
                                ("14:00", "post suspend", 2927)))
        self.assertEqual(kinds(found), ["asleep", "use", "asleep"])
        found = b.stretches(log(("08:00", "pre suspend", 3000), ("08:00:01", "lid closed display=no", 3000),
                                ("12:00", "post suspend", 2952), ("12:01", "pre suspend", 2950)))
        self.assertEqual(kinds(found), ["asleep", "closed"])

    def test_old_stretch_too_low_is_mixed(self):
        """5 mAh in 11 hours awake: it was on the charger in between."""
        found = b.stretches(log(self.WAKE, ("19:00", "pre suspend", 2995)))
        self.assertEqual(kinds(found), ["mixed"])

    def test_short_stretch_without_a_step_of_the_gauge_is_use(self):
        found = b.stretches(log(self.WAKE, ("08:00:12", "pre suspend", 3000)))
        self.assertEqual(kinds(found), ["use"])

    def test_charged_while_asleep(self):
        found = b.stretches(log(self.SLEEP, ("19:00", "post suspend", 3300)))
        self.assertEqual(kinds(found), ["mixed"])

    def test_sleep_ended_by_the_charger(self):
        """Connecting it wakes the tablet: the night before was on battery."""
        found = b.stretches(log(self.SLEEP, ("19:00", "post suspend", 2640, "Charging")))
        self.assertEqual(kinds(found), ["asleep"])
        self.assertEqual(found[0].used, 120)

    def test_sleep_with_the_charger_for_a_time(self):
        """10 mAh in 10 hours: some of it was charged again."""
        found = b.stretches(log(self.SLEEP, ("19:00", "post suspend", 2750, "Charging")))
        self.assertEqual(kinds(found), ["charging"])

    def test_hibernated(self):
        found = b.stretches(log(("08:00", "pre hibernate", 3000), ("20:00", "post hibernate", 2998)))
        self.assertEqual(kinds(found), ["hibernated"])
        self.assertEqual(found[0].used, 2)

    def test_off_between_stop_and_start(self):
        found = b.stretches(log(self.WAKE, ("09:00", "stop", 2760), ("12:00", "start", 2758),
                                ("13:00", "pre suspend", 2518)))
        self.assertEqual(kinds(found), ["use", "off", "use"])

    def test_charged_while_off(self):
        found = b.stretches(log(("09:00", "stop", 2000), ("12:00", "start", 2600)))
        self.assertEqual(kinds(found), ["off"])
        self.assertIsNone(found[0].used)

    def test_crash(self):
        found = b.stretches(log(self.WAKE, ("10:00", "start", 2500), ("11:00", "pre suspend", 2260)))
        self.assertEqual(kinds(found), ["unknown", "use"])
        self.assertEqual(found[0].used, 500)

    def test_lid_is_open_after_a_start(self):
        found = b.stretches(log(("08:00", "lid closed display=no", 3000), ("08:01", "stop", 3000),
                                ("10:00", "start", 3000), ("11:00", "pre suspend", 2760)))
        self.assertEqual(kinds(found), ["off", "use"])

    def test_past_restart_is_unknown(self):
        found = b.stretches(log(("08:00", "pre suspend", 3000), ("12:00", "pre suspend", 2400)))
        self.assertEqual(kinds(found), ["unknown"])
        self.assertEqual(found[0].used, 600)

    def test_past_restart_while_awake(self):
        """The hook's own word for it: no wake since the start."""
        found = self.hour(sleep=("12:00", "pre suspend", 2400)) + b.stretches(
            log(self.WAKE, ("12:00", "pre suspend", 2400), ("12:00:01", "sleep-state lid=open since_resume=boot")))
        self.assertEqual(kinds(found), ["use", "unknown"])

    def test_programs_and_their_time(self):
        found = self.hour(("08:30", "lid closed display=no", 2880), ("09:00", "awake secs=3600 backlight=1>579 vnc=on"),
                          ("09:00", "awake-cpu firefox=9.5% labwc=5.0% x2-switchd=2.0% napi=1.0%"))
        self.assertEqual(kinds(found), ["use", "closed"])
        for s in found:
            self.assertEqual(s.programs, (("firefox", 9.5), ("labwc", 5.0), ("x2-switchd", 2.0)))
            self.assertEqual(s.counted, (at("08:00"), at("09:00")))
            self.assertEqual(s.backlight, 579)

    def test_programs_of_the_stretch_before_a_stop(self):
        """There the awake lines stand before the stop's own line."""
        found = b.stretches(log(self.WAKE, ("08:59:59", "awake secs=3599"), ("08:59:59", "awake-cpu firefox=9.5%"),
                                ("09:00", "stop", 2760)))
        self.assertEqual(found[0].programs, (("firefox", 9.5),))

    def test_no_programs(self):
        found = self.hour(("09:00", "awake secs=3600"), ("09:00", "awake-cpu none"))
        self.assertEqual(found[0].programs, ())

    def test_what_woke_it(self):
        def woken(words):
            return b.stretches(log(self.SLEEP, ("10:00", "post suspend", 2748), ("10:00", "wake-sources " + words)))[0].woke
        self.assertEqual(woken("spi10.0+2"), "fingerprint reader")
        self.assertEqual(woken("spi6.0+2 a80000.spi:ec@0:keyboard-controller+2"), "lid, power button or cover")
        self.assertEqual(woken("something+1"), "something+1")
        self.assertEqual(woken("none"), "")

    def test_running_stretch(self):
        found = b.stretches(log(self.WAKE), {"charge": 2900, "status": "Discharging"}, at("08:20"))
        self.assertEqual(kinds(found), ["use"])
        self.assertEqual((found[0].end, found[0].used, found[0].draw), (at("08:20"), 100, 300))

    def test_running_on_the_charger_since_a_while(self):
        found = b.stretches(log(self.WAKE, ("08:10", "charger on", 2960, "Charging")),
                            {"charge": 3300, "status": "Charging"}, at("08:20"))
        self.assertEqual(kinds(found), ["use", "charging"])

    def test_nothing(self):
        self.assertEqual(b.stretches([]), [])
        self.assertEqual(b.stretches([], {"charge": 2900, "status": "Discharging"}, at("08:20")), [])
        self.assertEqual(b.stretches(log(self.WAKE)), [])

    def test_damaged_lines_are_skipped(self):
        broken = ["", "2026-06-01T08:1", "2026-06-01T08:10:00Z", "x post suspend charge_now_uAh=1",
                  "2026-06-01T08:20:00Z pre suspend charge_now_uAh= status=", "\0\0\0\0",
                  "2026-06-01T08:20:00Z awake secs=", "2026-06-01T08:20:00Z awake-cpu firefox=9.5% labw",
                  "2026-06-01T08:20:00Z lid", "2026-06-01T08:20:00Z charger"]
        whole = log(self.WAKE, self.SLEEP)
        found = b.stretches(whole[:1] + broken + whole[1:])
        self.assertEqual(kinds(found), ["use"])
        self.assertEqual(found[0].used, 240)

    def test_lines_out_of_order(self):
        """Lid lines taken from the journal stand at the end of the log; the clock
        went back once."""
        found = b.stretches(log(self.WAKE, self.SLEEP, ("12:00", "post suspend", 2750), ("11:30", "pre suspend", 2700),
                                ("08:30", "lid closed display=unknown"), ("08:40", "lid open display=unknown")))
        self.assertEqual(kinds(found), ["use", "closed", "use", "unknown", "mixed"])   # it "rose" by 50
        for s, after in zip(found, found[1:]):
            self.assertEqual(s.end, after.start)
        self.assertTrue(all(s.end > s.start for s in found))

    def test_reads_the_end_of_a_long_log(self):
        with tempfile.NamedTemporaryFile("w", suffix=".log") as f:
            lines = log(*[("%d %02d:00" % (d, h), "post suspend", 3000) for d in range(1, 9) for h in range(24)])
            f.write("\n".join(lines) + "\n")
            f.flush()
            self.assertEqual(b.read_log(f.name), lines)
            self.assertEqual(b.read_log(f.name, limit=150), lines[-1:])
        self.assertEqual(b.read_log("/no/such/file"), [])

    def test_lid_lines_from_the_journal(self):
        t = int(at("24 08:00"))
        journal = ["%d.123456 x2 x2-switchd[707]: switches %s, tablet mode off, base attached" % (t + s, what)
                   for s, what in ((0, "0x4: lid CLOSED"), (5, "0xc: lid CLOSED"), (60, "0x5: lid open"))]
        self.assertEqual(b.lid_lines(["-- Boot 1 --"] + journal), [
            "2026-06-24T08:00:00Z lid closed display=unknown", "2026-06-24T08:01:00Z lid open display=unknown"])


def zone(test, name):
    """Local time of a test, whatever the machine's."""
    before = os.environ.get("TZ")

    def back():
        os.environ.pop("TZ", None)
        if before is not None:
            os.environ["TZ"] = before
        time.tzset()
    test.addCleanup(back)
    os.environ["TZ"] = name
    time.tzset()


def stretch(kind, start, end, charge0, charge1, **more):
    return b.Stretch(at(start), at(end), kind, charge0, charge1, **more)


class Days(unittest.TestCase):
    def setUp(self):
        zone(self, "UTC")

    def test_clip(self):
        s = stretch("asleep", "22:00", "2 08:00", 2000, 1880)
        self.assertEqual(b.clip([s], at("23:00"), at("2 03:00")),
                         [stretch("asleep", "23:00", "2 03:00", 1988, 1940)])
        self.assertEqual(b.clip([s], at("2 08:00"), at("2 09:00")), [])
        self.assertEqual(b.clip([s], at("20:00"), at("2 09:00")), [s])

    def test_clip_without_a_charge(self):
        s = b.Stretch(0, 7200, "off", None, None)
        self.assertEqual(b.clip([s], 3600, 9000), [b.Stretch(3600, 7200, "off", None, None)])

    def test_sleep_over_midnight_is_split(self):
        found = b.days([stretch("asleep", "22:00", "2 08:00", 2000, 1880)], at("2 12:00"))
        self.assertEqual([d.date for d in found][-2:], [date(2026, 6, 1), date(2026, 6, 2)])
        self.assertEqual(len(found), 7)
        self.assertEqual([round(d.used.get("asleep", 0), 6) for d in found], [0, 0, 0, 0, 0, 24, 96])
        self.assertEqual([round(d.total, 6) for d in found][-2:], [24, 96])

    def test_day_of_25_hours(self):
        zone(self, "America/Los_Angeles")
        start = datetime(2026, 10, 31, 12).timestamp()
        end = datetime(2026, 11, 2, 12).timestamp()
        found = b.days([b.Stretch(start, end, "asleep", 3000, 3000 - (end - start) / 3600 * 12)], end)
        self.assertEqual([round(d.hours.get("asleep", 0), 6) for d in found][-3:], [12, 25, 12])
        self.assertEqual(round(found[-2].total, 6), 300)

    def test_a_day_leaves_the_charger_out(self):
        found = b.days([stretch("use", "08:00", "09:00", 3000, 2760), stretch("charging", "09:00", "10:00", 2760, 3300),
                        stretch("mixed", "10:00", "11:00", 3300, 3000)], at("12:00"))[-1]
        self.assertEqual((found.used, found.total), ({"use": 240}, 240))
        self.assertEqual(found.hours, {"use": 1, "charging": 1, "mixed": 1})

    def test_a_day_counts_hibernation_and_off(self):
        """Saving the session and the start afterwards take a little; so a day's total
        is what the gauge went down by."""
        found = b.days([stretch("use", "08:00", "09:00", 3000, 2760), stretch("hibernated", "09:00", "10:00", 2760, 2753),
                        stretch("off", "10:00", "11:00", 2753, 2740), stretch("off", "11:00", "11:30", 2740, 3000)],
                       at("12:00"))[-1]
        self.assertEqual((found.used, found.total), ({"use": 240, "hibernated": 7, "off": 13}, 260))

    def test_nothing_recorded(self):
        found = b.days([], at("12:00"))
        self.assertEqual([d.total for d in found], [0] * 7)
        self.assertIsNone(b.estimates([], at("12:00"), 2000, 3400, 80, (24, 15)))


class Estimates(unittest.TestCase):
    """10 h of use at 240 mA and 90 h asleep at 12 mA, up to noon on the 8th."""
    NOW = at("8 12:00")
    FOUND = [stretch("use", "4 00:00", "4 10:00", 3000, 600), stretch("asleep", "4 10:00", "8 04:00", 3000, 1920)]

    def figures(self, found=None, cap=80, limit=(24, 15)):
        e = b.estimates(self.FOUND if found is None else found, self.NOW, 2000, 3400, cap, limit)
        return {k: [(w, round(v, 1)) for w, v in e[k]] for k in ("use", "mix")} | {"asleep": round(e["asleep"], 1)}

    def test_estimates(self):
        self.assertEqual(self.figures(), {"use": [("here", 8.3), ("80%", 11.3), ("full", 14.2)],
                                          "mix": [("here", 1.8), ("80%", 2.6), ("full", 3.5)], "asleep": 8.5})

    def test_estimates_without_a_cap(self):
        self.assertEqual(self.figures(cap=None)["use"], [("here", 8.3), ("full", 14.2)])

    def test_estimates_without_hibernation(self):
        self.assertEqual(self.figures(limit=None)["mix"], [("here", 2.4), ("80%", 3.3), ("full", 4.1)])

    def test_below_the_hibernation_limit(self):
        e = b.estimates(self.FOUND, self.NOW, 400, 3400, 80, (24, 15))
        self.assertEqual(e["mix"][0], ("here", 0))

    def test_fault_hibernated_and_unknown_do_not_count(self):
        more = [stretch(kind, "8 04:00", "8 09:00", 2000, 1000)
                for kind in ("closed", "hibernated", "unknown", "mixed", "charging", "off")]
        self.assertEqual(self.figures(self.FOUND + more), self.figures())

    def test_older_than_seven_days_does_not_count(self):
        self.assertEqual(self.figures([stretch("use", "1 00:00", "1 11:00", 3400, 0)] + self.FOUND), self.figures())

    def test_too_little(self):
        sleep = self.FOUND[1:]
        self.assertIsNone(b.estimates(sleep + [stretch("use", "8 05:00", "8 05:50", 2000, 1800)], self.NOW,
                                      1800, 3400, 80, (24, 15)))
        self.assertIsNone(b.estimates(self.FOUND[:1] + [stretch("asleep", "8 05:00", "8 10:50", 2000, 1930)],
                                      self.NOW, 1800, 3400, 80, (24, 15)))

    def test_limits(self):
        with tempfile.TemporaryDirectory() as d:
            path = d + "/x2-auto-hibernate"
            self.assertIsNone(b.limits(path))
            with open(path, "w") as f:
                f.write("# made by setup\nhours=24\npercent=15\n")
            self.assertEqual(b.limits(path), (24, 15))
            with open(path, "w") as f:
                f.write("hours=soon\n")
            self.assertIsNone(b.limits(path))

    def test_estimate_rows(self):
        e = b.estimates(self.FOUND, self.NOW, 2000, 3400, 80, (24, 15))
        self.assertEqual(b.estimate_rows(e, (24, 15)), [
            ("In use without a pause", "8 h now, 11 h from 80%, 14 h from full"),
            ("As in the last 7 days", "1.8 days now, 2.6 days from 80%, 3.5 days from full"),
            ("Asleep", "8% a day; hibernates after 24 h or at 15%")])
        self.assertEqual(b.estimate_rows(e, None)[2][1], "8% a day")

    def test_estimate_rows_under_a_day(self):
        e = {"use": [("here", 0.6), ("full", 14)], "mix": [("here", 0.5), ("full", 1.02)], "asleep": 8.5}
        self.assertEqual([r[1] for r in b.estimate_rows(e, None)][:2],
                         ["36 min now, 14 h from full", "12 h now, 1.0 days from full"])

    def test_estimate_rows_with_too_little(self):
        rows = b.estimate_rows(None, (24, 15))
        self.assertEqual([r[0] for r in rows], ["In use without a pause", "As in the last 7 days", "Asleep"])
        self.assertEqual({r[1] for r in rows}, {"Not enough use on battery yet"})


class Words(unittest.TestCase):
    RAN = {"programs": (("firefox", 3.1), ("Isolated_Web_Co", 1.4), ("labwc", 0.3)),
           "counted": (at("13:05"), at("15:05")), "backlight": 560}

    def setUp(self):
        zone(self, "UTC")

    def test_readout_of_use(self):
        self.assertEqual(b.readout(stretch("use", "13:05", "14:05", 2000, 1760, **self.RAN), 3400), [
            "In use", "13:05 to 14:05, 1 h", "7% used (240 mAh), 240 mA on average", "Brightness 560",
            "Busiest from 13:05 to 15:05: firefox 3%, Isolated Web Co 1%, labwc under 1% of one processor core"])

    def test_readout_of_a_closed_part(self):
        self.assertEqual(b.readout(stretch("closed", "14:05", "15:05", 1760, 1570, **self.RAN), 3400), [
            "Awake, lid closed", "14:05 to 15:05, 1 h", "6% used (190 mAh), 190 mA on average",
            "Busiest from 13:05 to 15:05: firefox 3%, Isolated Web Co 1%, labwc under 1% of one processor core"])

    def test_readout_of_a_sleep(self):
        s = stretch("asleep", "13:00", "15:30", 2000, 1970, woke="fingerprint reader")
        self.assertEqual(b.readout(s, 3400), ["Asleep", "13:00 to 15:30, 2 h 30 min", "1% used (30 mAh), 12 mA on average",
                                              "Woken by the fingerprint reader"])

    def test_readout_over_midnight(self):
        s = stretch("asleep", "23:10", "2 07:40", 2000, 1898)
        self.assertEqual(b.readout(s, 3400)[1], "1 Jun 23:10 to 2 Jun 07:40, 8 h 30 min")

    def test_readout_on_the_charger(self):
        self.assertEqual(b.readout(stretch("charging", "13:00", "13:20", 2000, 2340), 3400),
                         ["On the charger", "13:00 to 13:20, 20 min", "10% added (340 mAh)"])
        self.assertEqual(b.readout(stretch("charging", "13:00", "13:20", 2340, 2338), 3400)[2:], ["Nothing added"])

    def test_readout_without_a_figure(self):
        text = b.readout(stretch("mixed", "13:00", "15:00", 2000, 2300), 3400)
        self.assertEqual(text[0], "Partly on the charger")
        self.assertNotIn("used", " ".join(text))
        self.assertEqual(b.readout(b.Stretch(at("13:00"), at("14:00"), "off", None, None), 3400),
                         ["Off", "13:00 to 14:00, 1 h"])

    def test_readout_of_a_short_part(self):
        """An average over a minute is one step of the gauge, or none."""
        self.assertEqual(b.readout(stretch("use", "13:00", "13:00:40", 2000, 1999), 3400),
                         ["In use", "13:00 to 13:00, under a minute", "Under 1% used (1 mAh)"])

    def test_readout_with_an_unknown_capacity(self):
        self.assertEqual(b.readout(stretch("use", "13:00", "14:00", 2000, 1760), None)[2],
                         "240 mAh used, 240 mA on average")

    def test_short_words_of_a_stretch(self):
        """What the pointer reads: three lines, in the measure the graph shows."""
        s = stretch("closed", "14:05", "15:05", 1760, 1570, **self.RAN)
        self.assertEqual(b.short(s, 3400, "battery"), ["Awake, lid closed", "6% in 1 h", "14:05 to 15:05"])
        self.assertEqual(b.short(s, 3400, "draw"), ["Awake, lid closed", "190 mA for 1 h", "14:05 to 15:05"])

    def test_short_words_over_midnight_have_no_dates(self):
        s = stretch("asleep", "23:10", "2 07:40", 2000, 1898)
        self.assertEqual(b.short(s, 3400, "battery"), ["Asleep", "3% in 8 h 30 min", "23:10 to 07:40"])
        s = stretch("asleep", "23:10", "3 07:40", 2000, 1600)       # but over a day they have
        self.assertEqual(b.short(s, 3400, "battery")[2], "1 Jun 23:10 to 3 Jun 07:40")

    def test_short_words_on_the_charger(self):
        for measure in ("battery", "draw"):
            self.assertEqual(b.short(stretch("charging", "13:00", "13:20", 2000, 2340), 3400, measure),
                             ["On the charger", "10% added in 20 min", "13:00 to 13:20"])
        self.assertEqual(b.short(stretch("charging", "13:00", "13:20", 2340, 2338), 3400, "battery")[1],
                         "Nothing added in 20 min")

    def test_short_words_without_a_figure(self):
        for s in (stretch("mixed", "13:00", "15:00", 2000, 2300), b.Stretch(at("13:00"), at("15:00"), "off", None, None)):
            self.assertEqual(b.short(s, 3400, "battery")[1:], ["2 h", "13:00 to 15:00"])

    def test_short_words_of_a_short_part(self):
        s = stretch("use", "13:00", "13:04", 2000, 1984)
        self.assertEqual(b.short(s, 3400, "draw")[1], "Under 1% in 4 min")      # no average over 4 min
        self.assertEqual(b.short(s, None, "battery")[1], "16 mAh in 4 min")

    def test_short_words_of_a_day(self):
        d = b.Day(date(2026, 6, 1), {"use": 960, "asleep": 200}, {"use": 4, "asleep": 16.5, "charging": 3.5})
        self.assertEqual(b.day_short(d, "use", 3400, "battery"), ["In use", "28% in 4 h", "Mon 1 June, 34% in all"])
        self.assertEqual(b.day_short(d, "use", 3400, "draw"), ["In use", "240 mA for 4 h", "Mon 1 June, 34% in all"])
        self.assertEqual(b.day_short(d, "use", None, "battery")[1:], ["960 mAh in 4 h", "Mon 1 June, 1160 mAh in all"])

    def test_short_words_of_a_day_with_a_part_left_out(self):
        d = b.Day(date(2026, 6, 1), {"use": 960}, {"use": 4, "mixed": 2.5})
        self.assertEqual(b.day_short(d, "use", 3400, "battery")[-1], "Mon 1 June, 28% or more in all")

    def test_every_kind_has_a_name(self):
        lines = b.read_log(os.path.join(HERE, "example.log"))
        found = b.stretches(lines)
        self.assertEqual({s.kind for s in found}, set(b.NAMES))
        self.assertTrue(all(b.readout(s, 3400)[0] == b.NAMES[s.kind] for s in found))
        now = found[-1].end
        self.assertTrue(all(d.total for d in b.days(found, now)))
        self.assertIsNotNone(b.estimates(found, now, 2000, 3400, 80, (24, 15)))


class Layout(unittest.TestCase):
    """A graph of 680 by 240 for a battery of 3400 mAh, at noon on the 2nd."""
    NOW = at("2 12:00")
    FOUND = [stretch("use", "08:00", "13:00", 3400, 2200), stretch("asleep", "13:00", "2 10:00", 2200, 1948),
             stretch("closed", "2 10:00", "2 11:00", 1948, 1750), stretch("use", "2 11:00", "2 12:00", 1750, 1510)]

    def setUp(self):
        zone(self, "UTC")

    def layout(self, view="24h", measure="battery", found=None, **more):
        return c.layout(view, measure, self.FOUND if found is None else found, self.NOW, 3400, 680, 240, **more)

    def test_24_hours_fill_the_width(self):
        found = self.layout()
        parts, (left, top, width, height) = found["parts"], found["plot"]
        self.assertEqual([p.kind for p in parts], ["use", "asleep", "closed", "use"])
        self.assertAlmostEqual(parts[0].x, left)
        self.assertAlmostEqual(parts[-1].x + parts[-1].w, left + width)
        for p, after in zip(parts, parts[1:]):
            self.assertAlmostEqual(p.x + p.w, after.x)
        self.assertEqual({(p.y, p.h) for p in parts}, {(top, height)})
        self.assertAlmostEqual(parts[1].w, width * 21 / 24)

    def test_level(self):
        found = self.layout()
        left, top, width, height = found["plot"]
        self.assertAlmostEqual(found["line"][-1][0], left + width)
        self.assertAlmostEqual(found["line"][-1][1], top + height * (1 - 1510 / 3400))
        self.assertEqual([t for _, t in found["yticks"]], ["0%", "25%", "50%", "75%", "100%"])
        self.assertEqual([t for _, t in found["xticks"]], ["12:00", "16:00", "20:00", "00:00", "04:00", "08:00", "12:00"])

    def test_draw_is_the_height(self):
        parts = self.layout(measure="draw")["parts"]
        self.assertAlmostEqual(parts[0].h / parts[1].h, 20)
        self.assertAlmostEqual(parts[0].y + parts[0].h, parts[1].y + parts[1].h)
        self.assertEqual(self.layout(measure="draw")["line"], [])

    def test_draw_without_a_figure_can_still_be_pointed_at(self):
        found = self.layout(measure="draw", found=self.FOUND[:3] + [stretch("charging", "2 11:00", "2 12:00", 1750, 2700)])
        left, top, width, height = found["plot"]
        last = found["parts"][-1]
        self.assertEqual((last.kind, last.h), ("charging", c.THIN))
        self.assertIs(c.part_at(found["parts"], left + width - 3, top + 5), last)

    def test_a_step_of_the_gauge_does_not_set_the_scale(self):
        """1 mAh in 10 seconds would be 360 mA."""
        found = self.layout(measure="draw", found=[stretch("use", "2 11:00", "2 12:00", 1750, 1510),
                                                   stretch("use", "2 10:59:50", "2 11:00", 1751, 1746)])
        self.assertEqual(found["yticks"][-1][1], "250 mA")
        self.assertTrue(all(p.h <= found["plot"][3] for p in found["parts"]))

    def test_columns_stack(self):
        found = self.layout("7d")
        parts, (left, top, width, height) = found["parts"], found["plot"]
        self.assertEqual([(p.day.day, p.kind) for p in parts],
                         [(1, "use"), (1, "asleep"), (2, "use"), (2, "closed"), (2, "asleep")])
        bottom = top + height
        for day in (1, 2):
            column = [p for p in parts if p.day.day == day]
            self.assertAlmostEqual(column[0].y + column[0].h, bottom)
            for p, above in zip(column, column[1:]):
                self.assertAlmostEqual(above.y + above.h, p.y)
        first = [p for p in parts if p.day.day == 1]
        scale = height / 40                                  # percent, up to a tick of 40
        self.assertEqual(found["yticks"][-1][1], "40%")
        self.assertAlmostEqual(sum(p.h for p in first), (1200 + 132) / 34 * scale)
        self.assertEqual([t for _, t in found["xticks"]],
                         ["Wed 27", "Thu 28", "Fri 29", "Sat 30", "Sun 31", "Mon 1", "Tue 2"])

    def test_draw_of_a_day_is_its_use(self):
        parts = self.layout("7d", "draw")["parts"]
        self.assertEqual([(p.day.day, p.kind) for p in parts], [(1, "use"), (2, "use")])
        self.assertAlmostEqual(parts[0].h, parts[1].h)

    def test_empty_day_has_no_part(self):
        self.assertEqual({p.day.day for p in self.layout("7d")["parts"]}, {1, 2})

    def test_part_at(self):
        wide, thin = c.Part(0, 0, 100, 50, "asleep", ()), c.Part(100, 0, 1, 50, "use", ())
        self.assertIs(c.part_at([wide, thin], 50, 10), wide)
        self.assertIs(c.part_at([wide, thin], 100.5, 10), thin)
        self.assertIsNone(c.part_at([wide, thin], 110, 10))
        self.assertIs(c.part_at([wide, thin], 111, 10, slack=12), thin)
        self.assertIs(c.part_at([wide, thin], 96, 10, slack=12), thin)
        self.assertIs(c.part_at([wide, thin], 96, 10), wide)
        self.assertIs(c.part_at([wide, thin], 80, 10, slack=12), wide)
        self.assertIsNone(c.part_at([], 5, 5, slack=12))

    def test_back_a_day(self):
        now = self.layout()
        self.assertEqual((now["title"], now["newer"], now["older"]), ("Last 24 hours", False, True))
        day = self.layout(back=1)
        self.assertEqual((day["title"], day["newer"], day["older"]), ("Yesterday, 1 June", True, False))
        self.assertEqual([p.kind for p in day["parts"]], ["use", "asleep"])
        self.assertEqual([t for _, t in day["xticks"]], ["00:00", "04:00", "08:00", "12:00", "16:00", "20:00", "00:00"])
        self.assertEqual(self.layout(back=2)["title"], "Sunday 31 May")

    def test_back_a_week(self):
        now = self.layout("7d")
        self.assertEqual((now["title"], now["newer"], now["older"]), ("Last 7 days", False, False))
        self.assertEqual(self.layout("7d", back=1)["title"], "20 to 26 May")
        self.assertEqual(self.layout("7d", back=2)["title"], "13 to 19 May")
        self.assertEqual(self.layout("7d", back=4)["title"], "29 April to 5 May")
        before = b.Stretch(at("1 00:00") - 20 * 86400, at("1 00:00"), "asleep", 2000, 1900)
        self.assertTrue(self.layout("7d", found=[before] + self.FOUND)["older"])

    def test_the_day_that_is_opened_has_the_columns_total(self):
        parts = [p for p in self.layout("7d")["parts"] if p.day.day == 1]
        self.assertEqual(c.days_back(parts[0].day, self.NOW), 1)
        self.assertEqual(c.days_back(date(2026, 6, 2), self.NOW), 0)

    def test_readouts_are_the_ones_of_the_analysis(self):
        parts = self.layout()["parts"]
        self.assertEqual(parts[0].lines, tuple(b.readout(self.FOUND[0], 3400)))     # whole, not cut at noon
        self.assertEqual(parts[0].short, tuple(b.short(self.FOUND[0], 3400, "battery")))
        self.assertEqual(self.layout(measure="draw")["parts"][0].short, tuple(b.short(self.FOUND[0], 3400, "draw")))
        d = b.days(self.FOUND, self.NOW)[-1]
        self.assertEqual(self.layout("7d")["parts"][3].short, tuple(b.day_short(d, "closed", 3400, "battery")))

    def test_a_click_and_a_tap(self):
        """The pointer reads by itself; a click tells more, and less again. A finger
        reads with the first tap. A day's column is opened."""
        part, other = self.layout()["parts"][:2]
        self.assertEqual(c.answer(part, part, False, False), "more")
        self.assertEqual(c.answer(part, part, True, False), "less")
        self.assertEqual(c.answer(part, None, False, True), "show")
        self.assertEqual(c.answer(part, other, True, True), "show")
        self.assertEqual(c.answer(part, part, False, True), "more")
        self.assertEqual(c.answer(part, part, True, True), "close")
        self.assertEqual(c.answer(None, part, False, True), "close")
        self.assertEqual(c.answer(None, None, False, False), "close")
        day = self.layout("7d")["parts"][0]
        self.assertEqual(c.answer(day, day, False, False), "open")
        self.assertEqual(c.answer(day, None, False, True), "show")
        self.assertEqual(c.answer(day, day, False, True), "open")

    def test_kinds_for_the_legend(self):
        self.assertEqual(self.layout()["kinds"], ["use", "closed", "asleep"])
        self.assertEqual(self.layout("7d", "draw")["kinds"], ["use"])

    def test_flat_or_no_data(self):
        for view in ("24h", "7d"):
            for measure in ("battery", "draw"):
                self.assertEqual(self.layout(view, measure, found=[])["parts"], [])
                flat = [stretch("charging", "1 00:00", "2 12:00", 3400, 3400)]
                self.assertEqual(len(self.layout(view, measure, found=flat)["parts"]), 1 if view == "24h" else 0)
                flat = [b.Stretch(at("1 00:00"), at("2 12:00"), "off", None, None)]
                self.assertEqual(self.layout(view, measure, found=flat)["line"], [])

    def test_a_colour_for_every_kind_in_both_looks(self):
        for look in ("light", "dark"):
            self.assertEqual(set(c.COLOURS[look]), set(b.NAMES))


if __name__ == "__main__":
    unittest.main()
