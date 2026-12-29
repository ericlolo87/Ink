"""Unit tests for the pure protocol helpers in ns2mouse.py (no BLE needed)."""

import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ns2mouse import (
    MFG_PREFIX,
    Report,
    decode_stick,
    mouse_buttons,
    parse_report,
    side_from_manufacturer_payload,
    wrap_delta,
)


def build_report(counter=0, buttons=b"\x00\x00\x00\x00",
                 stick_l=(2048, 2048), stick_r=(2048, 2048),
                 mouse_x=0, mouse_y=0, battery_mv=4000):
    def pack_stick(x, y):
        return bytes((x & 0xFF, ((y & 0x0F) << 4) | ((x >> 8) & 0x0F), (y >> 4) & 0xFF))

    data = bytearray(0x40)
    struct.pack_into("<I", data, 0, counter)
    data[4:8] = buttons
    data[0x0A:0x0D] = pack_stick(*stick_l)
    data[0x0D:0x10] = pack_stick(*stick_r)
    struct.pack_into("<HH", data, 0x10, mouse_x, mouse_y)
    struct.pack_into("<H", data, 0x1F, battery_mv)
    return bytes(data)


class TestAdvertisement(unittest.TestCase):
    def test_right(self):
        payload = MFG_PREFIX + bytes([0x66, 0x20]) + bytes(16)
        self.assertEqual(side_from_manufacturer_payload(payload), "right")

    def test_left(self):
        payload = MFG_PREFIX + bytes([0x67, 0x20]) + bytes(16)
        self.assertEqual(side_from_manufacturer_payload(payload), "left")

    def test_pro_controller_ignored(self):
        payload = MFG_PREFIX + bytes([0x69, 0x20]) + bytes(16)
        self.assertIsNone(side_from_manufacturer_payload(payload))

    def test_garbage(self):
        self.assertIsNone(side_from_manufacturer_payload(b""))
        self.assertIsNone(side_from_manufacturer_payload(b"\x00" * 24))


class TestStick(unittest.TestCase):
    def test_center(self):
        self.assertEqual(decode_stick(0x00, 0x08, 0x80), (2048, 2048))

    def test_extremes(self):
        self.assertEqual(decode_stick(0xFF, 0xFF, 0xFF), (4095, 4095))
        self.assertEqual(decode_stick(0, 0, 0), (0, 0))

    def test_roundtrip(self):
        for x, y in ((123, 3456), (4000, 17), (0, 4095)):
            b0 = x & 0xFF
            b1 = ((y & 0x0F) << 4) | ((x >> 8) & 0x0F)
            b2 = (y >> 4) & 0xFF
            self.assertEqual(decode_stick(b0, b1, b2), (x, y))


class TestWrapDelta(unittest.TestCase):
    def test_forward(self):
        self.assertEqual(wrap_delta(100, 90), 10)

    def test_backward(self):
        self.assertEqual(wrap_delta(90, 100), -10)

    def test_wrap_forward(self):
        self.assertEqual(wrap_delta(5, 65530), 11)

    def test_wrap_backward(self):
        self.assertEqual(wrap_delta(65530, 5), -11)


class TestParseReport(unittest.TestCase):
    def test_short(self):
        self.assertIsNone(parse_report(b"\x00" * 0x10))

    def test_fields(self):
        rep = parse_report(build_report(counter=42, mouse_x=65535, mouse_y=3,
                                        stick_r=(100, 4000), battery_mv=3900))
        self.assertEqual(rep.counter, 42)
        self.assertEqual(rep.mouse_x, 65535)
        self.assertEqual(rep.mouse_y, 3)
        self.assertEqual(rep.stick_r, (100, 4000))
        self.assertEqual(rep.battery_mv, 3900)

    def test_battery_zero_is_none(self):
        rep = parse_report(build_report(battery_mv=0))
        self.assertIsNone(rep.battery_mv)


class TestButtons(unittest.TestCase):
    def test_right_zr_a_left_click(self):
        for mask in (0x80, 0x08):  # ZR, A
            rep = parse_report(build_report(buttons=bytes((mask, 0, 0, 0))))
            left, right, middle, cycle = mouse_buttons(rep, "right")
            self.assertTrue(left)
            self.assertFalse(right or middle or cycle)

    def test_right_r_b_right_click(self):
        for mask in (0x40, 0x04):  # R, B
            rep = parse_report(build_report(buttons=bytes((mask, 0, 0, 0))))
            self.assertTrue(mouse_buttons(rep, "right")[1])

    def test_right_c_cycles(self):
        rep = parse_report(build_report(buttons=bytes((0, 0x40, 0, 0))))
        self.assertTrue(mouse_buttons(rep, "right")[3])

    def test_right_stick_press_middle(self):
        rep = parse_report(build_report(buttons=bytes((0, 0x04, 0, 0))))
        self.assertTrue(mouse_buttons(rep, "right")[2])

    def test_left_zl_l(self):
        rep = parse_report(build_report(buttons=bytes((0, 0, 0x80, 0))))
        left, right, _, _ = mouse_buttons(rep, "left")
        self.assertTrue(left)
        self.assertFalse(right)
        rep = parse_report(build_report(buttons=bytes((0, 0, 0x40, 0))))
        self.assertTrue(mouse_buttons(rep, "left")[1])

    def test_left_capture_cycles(self):
        rep = parse_report(build_report(buttons=bytes((0, 0x20, 0, 0))))
        self.assertTrue(mouse_buttons(rep, "left")[3])

    def test_idle(self):
        rep = parse_report(build_report())
        self.assertEqual(mouse_buttons(rep, "right"), (False,) * 4)
        self.assertEqual(mouse_buttons(rep, "left"), (False,) * 4)


if __name__ == "__main__":
    unittest.main()
