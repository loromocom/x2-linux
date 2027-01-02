# Battery: where it goes

The graphs in Tablet settings (tab Power), the program behind them, and the reference
figures of this tablet in one place. `log.md` says what was changed and when; figures
measured from now on go here.

| File | Purpose |
| --- | --- |
| `x2_battery.py` | From the sleep log to stretches of time, days and estimates. No window; run by itself it prints them. |
| `x2_battery_chart.py` | The graph, for GTK 4, drawn with cairo. |
| `example.log` | A made-up log, for the tests and the pictures. No day in it is a real one. |
| `test_x2_battery.py`, `test_x2_battery_lines.py` | Tests: the analysis and the graph's layout; the lines that the services write. |

Installed to `/usr/local/share/x2-battery/` by `setup-lxqt.sh`, step 8j. Without the
files Tablet settings works as before, without the graphs.

## What is measured, and by what

The battery's own gauge (`/sys/class/power_supply/sbs-12-000b`) counts whole mAh. It is
read only when something changes, by services that run anyway, and each reading is a line
in `/var/log/x2-sleep.log`:

| Line | Written by | When |
| --- | --- | --- |
| `pre suspend`, `post suspend` (and hibernate) with `charge_now_uAh`, `status` | sleep hook | at each sleep and wake |
| `awake`, `awake-cpu` | `x2-awake-log` | at a sleep or a shutdown, for the time since the wake: brightness, busiest programs |
| `wake-sources` | sleep hook | after a wake: what caused it |
| `lid closed`, `lid open`, with `display=yes\|no\|unknown` | `x2-switchd` | when the lid moves; again if a display comes or goes while it is closed |
| `charger on`, `charger off` | `x2-charge-cap watch` | up to 30 s late |
| `start`, `stop` | `x2-awake-log.service` | at the start and at the shutdown; no process stays |

The last three kinds are new since 29 Dec 2026 (`setup-hardware.sh`, steps 3, 5 and 6).

Between two readings the time is one stretch, of one kind:

| Kind | Meaning |
| --- | --- |
| In use | Awake with the lid open, or closed with an external display (desk mode) |
| Awake, lid closed | Awake for a minute or more with the lid closed and no display. Not meant to happen: the lid should put the tablet to sleep |
| Asleep, Hibernated, Off | As they say |
| On the charger | What was added is shown, not what was used |
| Partly on the charger | Mostly from before the charger lines: no figure |
| No details | Awake or off, not recorded: around restarts before 29 Dec, and after a crash |

A day's total is what the gauge went down by in it, the time on the charger left out.
Percent is of `charge_full`, what the battery holds today, not of the 4180 mAh of its design.

Pointed at, a part of the graph says its state, percent (or draw) and length, and its
times. A click, or a second tap with a finger, tells the rest: mAh, average draw,
brightness, the busiest programs, what ended a sleep. A click on a day opens it.

**How long it lasts** is worked out from the last 7 days on battery. "In use without a
pause" is the average draw in use, down to empty. "As in the last 7 days" is use and
sleep together, down to the level at which a sleeping tablet hibernates. Left out of both:
awake with the lid closed (a fault, not a habit), no details, hibernated and off. "From
80%" is there while the charge limit is on.

## Run it

    python3 /usr/local/share/x2-battery/x2_battery.py            # the tablet's own log
    python3 battery/x2_battery.py battery/example.log            # the made-up one
    X2_SETTINGS_TEST=battery X2_SLEEP_LOG=battery/example.log X2_SETTINGS_TAB=power x2-settings
    python3 -m unittest battery/test_x2_battery.py battery/test_x2_battery_lines.py

A tablet that had `x2-switchd` before 29 Dec 2026 has the lid's past in the journal. Once,
after a look at what comes out:

    sudo journalctl -u x2-switchd -o short-unix --no-pager |
        python3 /usr/local/share/x2-battery/x2_battery.py lid-lines > lid.txt
    sudo tee -a /var/log/x2-sleep.log < lid.txt >/dev/null

## What it costs

Nothing while the tab Power is not in view: no process, no timer, no wake-up. In view, the
log is read again only when it has changed, the running stretch every 30 s, and the graph
is drawn again only when a pixel of it would move. Measured 29 Dec 2026: reading 14 days
(some 2300 lines) about 30 ms; the window left open at Power 1% of one processor core.

## Limits

- The gauge gives its own error as 3%, and steps of 1 mAh: a sleep of an hour is known to
  about 8%, one of a few minutes not at all.
- Nothing measures the use per program. The readout names the programs that kept the
  processor busiest, from a wake to the next sleep; before a shutdown, only those
  that had not ended yet. The screen, which often takes more
  than any program, is only there as its brightness.
- Within a stretch the use is taken as even.
- Lid times from the journal have no reading of the battery: the use of the time awake is
  divided by the length of its parts.
- About the last two months are read (2 MB of log).

## Reference figures

This tablet: HP Chromebook x2 11, battery made in June 2021. Power is current times the
voltage then (7.6 to 8.3 V); asleep the power is constant, not the current.

### Awake

| State | Draw | Date | How |
| --- | --- | --- | --- |
| Idle, display on at the minimum (40 Hz) | 1.4 W | 16 Dec | measured |
| Idle, display off | 0.36 W | 16 Dec | measured |
| Idle, display at 20%, 50%, 100% | 1.7, 2.2, 3.7 W | 16 Dec | measured at 60 Hz, less 0.17 W for 40 Hz and the keyboard's sleep |
| The controller reporting its motion sensor to the kernel (always on) | 5 to 7 mA of the idle draw | 17 Dec | six periods off, five on, 20 s each |
| Pen docked and charging | +72 mA, 0.55 W | 18 Dec | the same at eight levels of brightness |
| Tailscale | 0.74% of one core | 25 Dec | average of 50 h awake |

Brightness, idle desktop, pen off the dock, a minute a level, 18 Dec (value out of 1600):

| 0 | 16 | 100 | 200 | 400 | 800 | 1200 | 1600 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 167 mA | 185 | 190 | 199 | 219 | 277 | 362 | 477 |

The night light's cost is not measured: the periods before and after it was built differ
in how busy the processor was.

### Asleep

| State | Draw | Date | How |
| --- | --- | --- | --- |
| Cover attached and unpowered in sleep (as it is now) | 12.1 mA, 95 to 101 mW, 8.6% a day | 23 to 26 Dec | 7 sleeps of 3 h or more, 56.9 h |
| Cover detached | 12.7 mA | 17 Dec | one sleep, 90 min |
| Cover detached at the start, attached and unpowered at the end | 12.7 mA, 97 mW, 8.9% a day | 31 Dec | one sleep of 24 h, 305 mAh |
| Cover attached and powered (before 18 Dec) | 13 to 17 mA; twice 18 and 22 | 16 to 18 Dec | eight sleeps |
| Pen docked and charging | about 85 mA | 18 Dec | one sleep, 6 min |
| One docking of the pen | about 23 mAh in all | 18 Dec | two sleeps; a full pen then costs nothing to be seen |
| Fingerprint reader armed against not | no difference | 16 Dec | two sleeps of 1 h 26 min, 24 mAh each |
| Tailscale connected | no difference | 25 Dec | long sleeps with it and without |
| Hibernated | 9 mAh in all, with writing and start | 1 to 2 Jan 2027 | one of 32 h 37 min; 7 mAh for one of 17 min (22 Dec), 6 for one of 3 min (2 Jan), so next to nothing while off |

### What the battery holds

| Date | `charge_full` | Of 4180 mAh | Cycles |
| --- | --- | --- | --- |
| 16 Dec 2026 | 3368 mAh | 80.6% | 167 |
| 22 Dec 2026 | 3322 mAh | 79.5% | 169 |
| 23 Dec 2026 | 3390 mAh | 81.1% | 169 |
| 26 Dec 2026 | 3382 mAh | 80.9% | 170 |
| 2 Jan 2027 | 3437 mAh | 82.2% | 171 |

The gauge moves by up to 2% either way by itself: no loss can be seen in this time.
