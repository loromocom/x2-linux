# Battery graphs in Tablet settings — design

Date: 29 Dec 2026. Status: approved by the owner 29 Dec, built and installed the same day.
The quick panel (tiles and sliders behind a panel button) is a separate design, after this one.

## Intent

When the battery went down more than expected, the Power tab should show why, without
anyone reading a log. Today it lists only what each sleep drew. The fault of 29 Dec
(log.md: the lid no longer put the tablet to sleep) cost a third of one day's use and
went unseen for four days, although the figures were in the log all the time.

## Goals

- See at a glance where the battery went: in use, awake with the lid closed, asleep.
- Point at any part of a graph and read what it is, without looking at the legend (the
  owner's wish).
- Percent of what the battery holds today, and how long a charge lasts from here, from
  the charge limit and from full.
- No cost while it is not looked at.
- One place in the repository for battery figures and the code that makes them.

## Non-goals

- Battery use per program: the hardware does not measure it. Programs are shown by their
  share of the processor, and the window says so.
- A recorder that samples while the tablet is awake.
- Advice, warnings or notifications.

## Anti-goals

- The owner's own days in the public repository, in pictures too.
- A new process, timer or wake-up that is there when the Power tab is not on the screen.
- Taking away what the tab has: "Battery", "Last wake", "Sleeps and what each drew" stay.

## Approaches

1. **In the Power tab, worked out from the existing logs when it is opened. Picked by the
   owner.** Reading the whole log takes 16 ms on the tablet (2288 lines, 14 days).
   Limit: programs are known per awake stretch only, once the tablet has slept again.
2. A battery window of its own, opened from Power: more room, one more window.
3. A recorder that samples while the tablet is awake: programs hour by hour, at a constant
   cost and with no history at the start.

## What it shows

A group "Battery use" in the Power tab, under the rows "Battery" and "Charge limit":

    [ 24 hours | 7 days ]                    [ Battery | Draw ]
    <                      1 to 2 June                        >

    80% |--.
        |   '--..___
        |           ''''--.______________.--/
    40% |  in use | lid closed | asleep  | charging
        +------------------------------------------------
        20:00        00:00        04:00        08:00

- **24 hours, Battery:** the level in percent over time, straight between readings, over
  bands coloured by state. Opens on the last 24 hours; the arrows go back a day at a time.
- **24 hours, Draw:** the same bands as steps, as high as the average draw in mA.
- **7 days, Battery:** one column a calendar day, in percent used, stacked: in use, awake
  with the lid closed, asleep. Charging is not counted.
- **7 days, Draw:** one column a day, the average draw in use.
- The states: in use; awake, lid closed; asleep; hibernated; on the charger; off; no
  details (awake or off, not recorded: around the restarts of the past). "Awake, lid
  closed" has a warning colour.
- With an external display attached, a closed lid is desk mode (`x2-dock`), awake on
  purpose: that counts as in use.
- A small legend stays under the graph.

**Changed after the owner's first test, 29 Dec:** the readout under the pointer has three
short lines in the size of the rows' text (state; percent or draw, with the length; the
times). What follows is what a click or a second tap shows.

**Reading a part (owner's wish).** With the mouse, the trackpad or the pen held above the
screen, the part under the pointer is lit and a readout beside it says:

    Awake, lid closed
    14:05 to 15:05, 1 h
    6% used (190 mAh), 190 mA on average
    Busiest from 13:05 to 15:05: firefox 3%, labwc 1% of one processor core

- Every readout begins with the state's name and its colour, then time, use and draw.
  In use adds the busiest three programs and the brightness; asleep adds what woke the
  tablet; charging says how much was added.
- Programs are counted from a wake to the next sleep. Where the lid or the charger cuts
  that time, the readout names the time the programs were counted over, as above, so that
  a closed lid is not blamed for what ran before it.
- In "7 days" the readout is of the part of the column under the pointer, and gives the
  day's total in its last line.
- A finger cannot hover: a tap shows the same readout, a tap elsewhere closes it.
- A click on a day's column, or a second tap on it, opens that day in "24 hours".

**How long it lasts.** Three rows under the graph:

| Row | Example, made up |
| --- | --- |
| In use without a pause | 8 h from here, 10 h from 80%, 12 h from full |
| As in the last 7 days | 2.5 days from here, 3.5 from 80%, 4.5 from full |
| Asleep | 8% a day; hibernates after 24 h or at 15%, then nothing |

- Percent is of `charge_full`, what the battery holds today, not of the design capacity.
- "In use" is the average draw with the lid open over the last 7 days, down to empty.
- "As in the last 7 days" is use and sleep together on battery, down to the percentage at
  which a sleeping tablet hibernates (`/etc/x2-auto-hibernate`; without that file, to
  empty).
- Time awake with the lid closed (and no external display) is left out of both: it is a
  fault, not a habit. The graph shows it. Time without details is left out as well.
- Hibernated and switched-off time is left out too: only hours in use or asleep count. With
  it, a tablet that lay hibernated for days would seem to last for weeks in use. The row's
  note says so.
- "From 80%" is the upper limit of the charge cap (`cap_range()`). With the cap off, the
  row gives only "from here" and "from full".
- With less than one hour of use or six hours of sleep on battery in the 7 days: "Not
  enough use on battery yet".

**Sleep when the lid closes.** A switch in the group "Sleep". It shows what logind says at
that moment (whether LXQt holds `handle-lid-switch`), not what the file says. Switching
writes `enableLidWatcher` in `~/.config/lxqt/lxqt-powermanagement.conf`, which LXQt follows
within seconds. Its note when off: "Closing the lid does nothing; the idle time still
applies".

## Where the figures come from

Only `/var/log/x2-sleep.log`, `/run/x2-awake.snap` (the stretch that is running) and the
battery's own files. The log has readings at each sleep and wake. Three kinds of line are
added, each only when something changes. The first two come from services that see it
already:

| Line | Written by |
| --- | --- |
| `<time> lid closed display=no charge_now_uAh=… status=…` (and `lid open`) | `x2-switchd`; again if a display comes or goes while the lid is closed |
| `<time> charger on charge_now_uAh=… status=…` (and `charger off`) | `x2-charge-cap watch`, up to 30 s late |
| `<time> start charge_now_uAh=… status=…` (and `stop`) | `x2-awake-log`, from a new unit `x2-awake-log.service` that runs at the start and at the shutdown and leaves no process |

At the start the unit also takes the snapshot (`x2-awake-log snap`), and at the shutdown it
writes the awake lines (`report`), as the sleep hook does around a sleep. Until now the
time from a start to the first sleep, and from the last wake to a shutdown, was in no line,
though a comment in `x2-awake-log` says "and at boot".

- A stretch is cut at these lines. Closed for less than a minute counts with what is
  around it.
- Older stretches have no such lines. One that began or ended on the charger is shown as
  "partly on the charger", without a figure. The lid's past times are taken from the
  journal once, on this tablet, without a charge reading; the use is then divided by time.
- Between `stop` and `start` the tablet was off. After a crash there is no `stop`: the time
  from the last line to the start is "no details".
- The restarts of the past (8 in the log so far) have neither line. The time between the
  readings around one is "no details"; what the battery lost in it is known and counts in
  the day's column as a part of its own.

## When it reads

- When the Power tab comes into view, and while it is in view and the window is in front:
  the log again only if it has changed, the running stretch every 30 seconds.
- Nothing on the other tabs or with the window closed.

## In the repository

| `battery/` | |
| --- | --- |
| `x2_battery.py` | Log to stretches, days and estimates. No window; run by itself it prints them |
| `x2_battery_chart.py` | The graph for GTK 4, drawn with cairo as the rest of the window is |
| `test_x2_battery.py`, `example.log` | Tests, and a made-up log for them and for the pictures |
| `README.md` | What is measured and how, and the reference figures: asleep, idle with the display on and off, capacity over time |

- `log.md` keeps what was changed and why; battery figures go to `battery/README.md` from
  now on, and the older ones are gathered there. `PLAN.md` points to it.
- Installed by `setup-lxqt.sh` with the other parts of Tablet settings; the new lines and
  their unit come with `setup-hardware.sh`.
- `X2_SETTINGS_TEST=battery` shows the made-up log, for the pictures.

## Constraints

- GTK 4 with libadwaita in the present window (680 wide), dark and light, by finger too.
- The window is drawn by the processor on purpose (GTK's OpenGL crashed it): the graph is
  drawn again only when the part under the pointer changes.
- Checked on the tablet, 29 Dec: Python can draw with cairo there, and logind's
  `BlockInhibited` tells who has the lid switch. To check first: that LXQt takes it back
  when the file says so.
- Nothing new to install.

## Settled while writing (the owner can strike any of them)

After a second reader compared the design with the code:

1. Starts and shutdowns are logged from now on, by one small unit.
2. A closed lid with an external display counts as use.
3. Programs are named for the whole stretch from wake to sleep, and the readout says so.
4. Hibernated and switched-off time does not count in "As in the last 7 days".
5. The system's own battery history (UPower) is not used: straight lines between readings.

## Left to the builder

Colours (checked for both looks and for colour blindness), sizes, axis steps, how much of
a long log is read, the wording of the readouts beyond the examples.

## Tests

- `test_x2_battery.py` on any machine: stretches from made-up logs (plain, lid closed,
  charger in between, hibernation, a restart, old lines, damaged lines), days that a sleep
  crosses, desk mode, a crash, a restart of the past, the estimates with and without the
  cap, with hibernation and with too little data.
- The new lines: in the present tests of the charge cap and of the awake log, and a new
  one for the lid.
- On the tablet: the figures for one day against the log by hand; the processor time of
  the window with Power in view and with another tab in view.
- The owner's: hover by trackpad and pen, tap by finger, both looks, the lid switch.
