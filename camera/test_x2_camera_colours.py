"""Tests for x2-camera-colours, with made-up calibration files."""
import importlib.machinery
import importlib.util
import os
import struct
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("colours", os.path.join(HERE, "x2-camera-colours"))
colours = importlib.util.module_from_spec(importlib.util.spec_from_loader("colours", loader))
loader.exec_module(colours)

SAME = (1, 0, 0, 0, 1, 0, 0, 0, 1)
WARM = (2, -1, 0, -.5, 2, -.5, 0, -1, 2)
COLD = (1.5, -.5, 0, -.25, 1.5, -.25, 0, -.5, 1.5)


def calibration(*tabs):
    head, body = bytearray(b"QTI Chromatix Header".ljust(0x100, b"\0")), b""
    for t in tabs:
        rows = b"".join(struct.pack("<18f", lo, 0, hi, 0, *m, 0, 0, 0, 0, 0) for lo, hi, m in t)
        head += b"mod_cc13_cct_data\0".ljust(0x28, b"\0")
        head += struct.pack("<6I", 0xFFFFFFFF, 0, len(body), 0, len(rows), 0)
        body += rows
    struct.pack_into("<I", head, 0xC0, len(head))
    return bytes(head) + body


BRIGHT = [(1, 3400, COLD), (3600, 10000, COLD)]
NORMAL = [(1, 3400, WARM), (3600, 4400, COLD), (4800, 10000, WARM)]
NOTHING = [(1, 10000, SAME)]


class Colours(unittest.TestCase):
    def test_reads_every_table(self):
        self.assertEqual(colours.tables(calibration(BRIGHT, NOTHING))[0][1][:2], (3600, 10000))

    def test_refuses_another_file(self):
        with self.assertRaises(ValueError):
            colours.tables(b"something else" * 100)

    def test_refuses_a_table_past_the_end(self):
        with self.assertRaises(ValueError):
            colours.tables(calibration(BRIGHT)[:-10])

    def test_takes_the_table_for_ordinary_light_wherever_the_placeholders_are(self):
        for order in ([BRIGHT, NORMAL, NOTHING], [NOTHING, BRIGHT, NORMAL]):
            self.assertEqual(len(colours.pick(colours.tables(calibration(*order)))), 3)

    def test_both_ends_of_a_range_without_the_open_ones(self):
        pts = colours.points(colours.pick(colours.tables(calibration(BRIGHT, NORMAL))))
        self.assertEqual([k for k, _ in pts], [3400, 3600, 4400, 4800])

    def test_rows_add_up_to_one(self):
        off = (2.1, -1, 0, -.5, 2, -.5, 0, -1, 2)
        for _, m in colours.points([(3000, 4000, off)]):
            self.assertAlmostEqual(sum(m[:3]), 1)

    def test_refuses_implausible_numbers(self):
        for m in ((9, -8, 0) + WARM[3:], (2, 2, 2) + WARM[3:]):
            with self.assertRaises(ValueError):
                colours.points([(3000, 4000, m)])
        with self.assertRaises(ValueError):
            colours.points([(5000, 6000, WARM), (3000, 4000, WARM)])

    def test_writes_both_files_or_none(self):
        with tempfile.TemporaryDirectory() as d:
            src, out = d + "/in", d + "/out"
            os.mkdir(src)
            with open(src + "/com.qti.tuned.kc_ov5675.bin", "wb") as f:
                f.write(calibration(BRIGHT, NORMAL))
            with self.assertRaises(FileNotFoundError):
                colours.main([src, out])
            self.assertFalse(os.path.exists(out))
            with open(src + "/com.qti.tuned.kc_ov8856.bin", "wb") as f:
                f.write(calibration(BRIGHT, NORMAL))
            colours.main([src, out])
            self.assertEqual(sorted(os.listdir(out)), ["ov5675.yaml", "ov8856.yaml"])


if __name__ == "__main__":
    unittest.main()
