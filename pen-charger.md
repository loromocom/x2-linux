# Pen charger: what it costs and how it could be switched off

18 Dec 2026. Status: **parked by the owner's decision.** Nothing has been changed on the tablet. The one route that could switch the charger off carries a risk to pen charging, described below. The pen stays detached in the meantime.

## The problem

The pen is charged wirelessly in its dock by a chip (NXP CTN730) that the embedded controller drives. The tablet's kernel can read the pen's level and status (`/sys/class/power_supply/peripheral0`) and nothing more.

| State | Draw | Source |
| --- | --- | --- |
| Asleep, pen detached, cover unpowered | 13.8 mA | sleep of 61 min, 18 Dec |
| Asleep, pen docked and charging | 85 mA (76 to 95) | sleep of 6 min, 18 Dec, 9 mAh |
| Awake, screen on, pen detached | about 180 mA | logger, SSH open |
| Awake, screen on, pen docked at 100% | about 265 mA | logger, SSH open, same state otherwise |
| Awake, idle, pen docked and charging against detached | +0.67 W (2.31 W against 1.65 W) | power audit, 16 Dec |
| Awake, pen docked and charging against detached, at eight backlight levels | +72 mA at every level (71.8 to 72.8), about 0.55 W | test of 18 Dec, 05:00Z, a minute a level each way |

So a docked pen costs about 70 mA asleep, about 0.5 W: five to six times the whole tablet's sleep draw. Standby from full would fall from about 10 days to under 2.

Measured on 18 Dec (two sleeps on battery, cover detached, 12:57Z to 19:40Z): **a docked pen that is full costs nothing that can be measured, and each docking costs about 23 mAh** (about 20 minutes of charging at 71 mA, then the chip stops by itself).

| Sleep | Length | Used | Mean | Pen |
| --- | --- | --- | --- | --- |
| 12:57:52Z to 17:02:36Z | 4 h 05 | 79 mAh | 19.4 mA | docked seconds before, `Charging`; docked throughout |
| 17:03:13Z to 19:40:29Z | 2 h 37 | 60 mAh | 22.9 mA | off for about an hour, docked for the last 98 min (owner's times) |

Above the 13.8 mA of a sleep without the pen: 22.7 mAh in the first, 23.8 mAh in the second, though the pen was docked 4.1 h in one and 1.6 h in the other. So the cost goes with the docking, not with the hours docked; solving the two for the draw of a full pen gives 0 mA, within about 1 mA (the gauge counts whole mAh; the 13.8 mA was measured with the cover attached and unpowered). No second charge started in four hours docked. The second docking did not wake the tablet (one unbroken suspend 17:03Z to 19:40Z); the removal at 17:02Z did. Pen `FULL`, 100% afterwards.

What is not measured:

- Whether a pen left docked for days tops itself up again, and how often.
- What the charger costs while it only searches for a pen (pen detached). It searches every 500 ms whenever the tablet is on or asleep. This cost is inside the 13.8 mA and cannot be separated without a switch.

Seen in the test of 18 Dec (04:56Z to 05:20Z): the pen had read `Full` at 100% at 04:33Z, was taken off, and 22 minutes later read 96% and `Charging` when docked again. It reached 100% within two minutes and was still `Charging`, at the same 72 mA, ten minutes after that, when it was removed. So every docking starts a charge that runs at full draw for a quarter of an hour or more, also from 96%, and a pen left off the dock loses a few percent in twenty minutes. A pen that is docked, full and no longer charging has still not been measured.

## How the controller behaves

From the controller's source (ChromiumOS EC, `common/peripheral_charger.c`, `driver/nfc/ctn730.c`, branch `firmware-trogdor-13577.B-master`; the tablet runs `coachz_v2.0.6642`, which was not confirmed to be exactly that branch) and from what the tablet showed:

- The charger is started when the system starts and is never stopped while the system is on or asleep. Sleep only arms the wake event.
- While the tablet sleeps, a pen docked or removed wakes it, unless the lid is closed. Seen on 18 Dec: docking woke the tablet, wake sources `spi6.0` and `peripheral0`.
- "Enable" and "disable" exist, but only as commands of the controller's own console, which the tablet cannot type into.
- The commands the tablet can send (`EC_CMD_PCHG_UPDATE`, 0x0136) are: reset to normal, open an update session, write, close. Newer firmware also has "reset" and "pass-through"; this build answers "invalid parameter" to both.

## Routes tried

| Route | Result |
| --- | --- |
| `/sys/class/power_supply/peripheral0` | Read-only: level, status, charge type |
| `ectool gpioset WLC_NRST_CONN 0` (hold the chip in reset) | `ACCESS_DENIED`: the firmware is locked (write protect on). Not pursued, by the ground rules |
| `ectool i2cxfer` to the chip (address 0x28) | `ACCESS_DENIED` on every bus but the battery's |
| `ectool pchg 0 reset` | Restarts the charger; it searches again at once. Not a switch |
| Pass-through and plain reset sub-commands (4, 5) | Invalid on this firmware |
| Wake event mask | The controller re-arms the pen's wake event at every sleep; and it would stop the wake only, not the draw |

## The one route left: update mode

`EC_PCHG_UPDATE_CMD_OPEN` (sub-command 1). By the source:

1. The controller pulses the chip's reset line. The chip starts in its loader and waits; it does not search and does not charge.
2. The controller sends the chip "open update session" with the firmware version the tablet named in the command.
3. If the chip accepts, the controller waits for data. If the chip refuses (the error is named "firmware version"), nothing was opened and the chip stays in its loader.
4. "Reset to normal" (`ectool pchg 0 reset`) pulses the reset line again, and the controller starts the chip's normal firmware.

Only "write" and "close" (commit) put anything into the chip's flash, and they would not be sent.

**The risk.** It is not known whether the chip marks its firmware as incomplete at the moment a session is opened. If it does, the chip stays in its loader after every reset and the pen cannot be charged until the chip's firmware is written back. The pen itself is never touched by any of this: the worst case is a charger that no longer charges, not a pen that drains or is damaged.

**How the risk could be reduced.**

- Name version 0 in the command. A loader that refuses older firmware refuses the session, so nothing is opened, and the chip is left idle in its loader, which is all that is wanted. That the loader refuses is a reading of the error's name, not something seen.
- Have the chip's firmware file at hand first, so a stuck chip can be repaired with `ectool pchg 0 update <version> <address> <file> ...`. The file would come from a ChromeOS recovery image for this model; where it sits in the image and which addresses it is written to have not been looked up.

**What is unknown even if it works.** How much the chip draws sitting in its loader (it may not be less than searching), and whether the controller's state machine comes back cleanly every time.

## What would be built on a working switch

- **Off in sleep, always.** The sleep hook switches the charger off before a sleep and on after the resume, as it does for the keyboard cover. A docked pen then costs nothing asleep and docking cannot wake the tablet.
- **20 to 80%.** The level can be read only while the charger is on, so: charger off by default; on briefly after each unlock and every few hours awake to read the level; charging starts below 20% and stops at 80%.

## Without a switch

- Keep the pen detached (the present workaround), or dock it only to charge, on the charger.
- Docking or removing the pen with the lid closed does not wake the tablet (tried 18 Dec: one unbroken sleep of 2 min, ended by opening the lid). The charge still runs.
- Possible, not built, **on hold by the owner (18 Dec)**: after a wake whose only source is the pen (`peripheral0`), go straight back to sleep after a few seconds, on battery and on the charger. Today: back to sleep after 30 s on battery, stays awake on the charger.

## Files

- `pen-charger/x2-ec-raw.py`: sends one raw command to the controller through `/dev/cros_ec` (run as root). Tested with the two status commands, `0x134` (port count) and `0x135` (status).
- The temporary files on the tablet (the logger, its log, the script) were removed on 18 Dec.
- `log.md`, 18 Dec, has the commands and their output.
