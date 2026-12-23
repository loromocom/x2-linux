"""Tests for x2-vbnv-write.py, against a copy of the flash in a file. Run on
any machine:
    python3 -B -m unittest firmware/test_x2_vbnv_write.py
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "x2-vbnv-write.py")
OFF, SIZE, FLASH = 0x408000, 0x4000, 0x800000
# Record 228, read on the tablet on 23 Dec 2026: slot B in use, next B.
NOW = bytes.fromhex("601000000102004c00feff0000ffff67")
A, B = 0, 1
UNKNOWN, TRYING, SUCCESS, FAILURE = range(4)


def crc8(data):
    c = 0
    for x in data:
        c ^= x << 8
        for _ in range(8):
            if c & 0x8000:
                c ^= 0x1070 << 3
            c <<= 1
    return (c >> 8) & 0xFF


def record(**change):
    b = bytearray(NOW[:15])
    for k, v in change.items():
        b[int(k[1:])] = v
    return bytes(b) + bytes([crc8(b)])


class Firmware:
    """The slot rules of vboot (2misc.c: vb2_select_fw_slot, vb2api_fail)."""

    def __init__(self, rec):
        self.b = bytearray(rec)

    tries = property(lambda s: s.b[1] & 15, lambda s, v: s.put(1, 15, 0, v))
    result = property(lambda s: s.b[7] & 3, lambda s, v: s.put(7, 3, 0, v))
    tried = property(lambda s: s.b[7] >> 2 & 1, lambda s, v: s.put(7, 4, 2, v))
    next = property(lambda s: s.b[7] >> 3 & 1, lambda s, v: s.put(7, 8, 3, v))

    def put(self, i, mask, shift, v):
        self.b[i] = self.b[i] & ~mask & 0xFF | v << shift

    def start(self, broken=()):
        """One start: the slot that runs, or None if it failed its check."""
        last, result = self.tried, self.result
        self.put(7, 0x40, 6, last)
        self.put(7, 0x30, 4, result)
        self.result = UNKNOWN
        slot = self.next
        if result == TRYING and last == slot and self.tries == 0:
            slot = self.next = 1 - slot
        if self.tries:
            self.result = TRYING
            self.tries -= 1
        self.tried = slot
        if slot in broken:
            self.result, self.tries, self.next = FAILURE, 0, 1 - slot
            return None
        return slot


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.flash = os.path.join(d.name, "flash.bin")
        self.fill([NOW])

    def fill(self, records):
        with open(self.flash, "wb") as f:
            f.truncate(FLASH)
            f.seek(OFF)
            f.write(b"".join(records).ljust(SIZE, b"\xff"))

    def read(self):
        with open(self.flash, "rb") as f:
            return f.read()

    def run_mode(self, *args):
        return subprocess.run([sys.executable, "-B", SCRIPT, *args], capture_output=True, text=True,
                              env=dict(os.environ, X2_FLASH=self.flash))

    def written(self, mode, start=NOW):
        """Run a mode; the new record. Nothing else may change."""
        self.fill([NOW, start])
        before = self.read()
        r = self.run_mode(mode)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("READBACK OK", r.stdout)
        after = self.read()
        at = OFF + 32
        self.assertEqual(after[:at] + after[at + 16:], before[:at] + before[at + 16:])
        rec = after[at:at + 16]
        self.assertEqual(crc8(rec[:15]), rec[15])
        return rec

    def refused(self, mode, why):
        before = self.read()
        r = self.run_mode(mode)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(why, r.stdout + r.stderr)
        self.assertEqual(self.read(), before)


class TryA(Base):
    def test_record(self):
        self.assertEqual(self.written("try-a"), record(b1=0x15, b7=0x44))

    def test_other_fields_kept(self):
        rec = self.written("try-a", record(b1=0xF3, b2=0x11, b4=0x07, b7=0x7F))
        self.assertEqual(rec, record(b1=0xF5, b2=0x11, b4=0x07, b7=0x77))

    def test_firmware_runs_a_five_times_then_b(self):
        fw = Firmware(self.written("try-a"))
        self.assertEqual([fw.start() for _ in range(8)], [A] * 5 + [B] * 3)

    def test_a_that_fails_its_check_goes_to_b(self):
        fw = Firmware(self.written("try-a"))
        self.assertEqual([fw.start(broken=[A]) for _ in range(4)], [None, B, B, B])

    def test_refused_while_a_is_in_use(self):
        self.fill([record(b7=0x00)])
        self.refused("try-a", "slot A is in use already")


class StayA(Base):
    def test_record_after_two_starts_in_a(self):
        fw = Firmware(record(b1=0x15, b7=0x44))
        fw.start(), fw.start()
        self.assertEqual(fw.b[7], 0x11)          # A trying, the boot before too
        self.assertEqual(self.written("stay-a", record(b1=fw.b[1], b7=fw.b[7])), record(b1=0x10, b7=0x10))

    def test_firmware_stays_in_a(self):
        fw = Firmware(record(b1=0x15, b7=0x44))
        fw.start(), fw.start()
        fw = Firmware(self.written("stay-a", record(b1=fw.b[1], b7=fw.b[7])))
        self.assertEqual([fw.start() for _ in range(9)], [A] * 9)

    def test_after_the_last_try(self):
        fw = Firmware(record(b1=0x15, b7=0x44))
        for _ in range(5):
            fw.start()
        self.assertEqual(fw.tries, 0)
        fw = Firmware(self.written("stay-a", record(b1=fw.b[1], b7=fw.b[7])))
        self.assertEqual([fw.start() for _ in range(3)], [A] * 3)

    def test_never_success(self):
        for b7 in (0x00, 0x01, 0x02, 0x43, 0x7B):
            with self.subTest(b7=b7):
                self.assertEqual(self.written("stay-a", record(b7=b7))[7] & 3, UNKNOWN)

    def test_refused_while_b_is_in_use(self):
        self.refused("stay-a", "slot A is not in use")


class Checks(Base):
    def test_dry_run_writes_nothing(self):
        before = self.read()
        r = self.run_mode("try-a", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(record(b1=0x15, b7=0x44).hex(), r.stdout)
        self.assertIn("nothing written", r.stdout)
        self.assertEqual(self.read(), before)

    def test_older_modes(self):
        self.assertEqual(self.written("rehearse"), NOW)
        self.assertEqual(self.written("set-usb", record(b4=0)), NOW)

    def test_unknown_mode(self):
        self.refused("try-b", "usage")

    def test_unknown_option(self):
        before = self.read()
        r = self.run_mode("try-a", "--dryrun")
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.read(), before)

    def test_bad_checksum(self):
        self.fill([NOW, NOW[:15] + b"\x00"])
        self.refused("try-a", "crc bad")

    def test_gap(self):
        self.fill([NOW, b"\xff" * 16, NOW])
        self.refused("try-a", "not contiguous")

    def test_full(self):
        self.fill([NOW] * (SIZE // 16))
        self.refused("try-a", "not blank")


if __name__ == "__main__":
    unittest.main()
