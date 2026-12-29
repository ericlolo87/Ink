"""Joy-Con 2 BLE protocol constants and pure parsing helpers.

No third-party imports; unit-testable without Bluetooth hardware.
Reference: https://github.com/ndeadly/switch2_controller_research
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Protocol constants (ndeadly/switch2_controller_research)
# ---------------------------------------------------------------------------

NINTENDO_COMPANY_ID = 0x0553
# Manufacturer-data payload (company ID stripped by the BLE stack):
#   01 00 03 7e 05 <pid_lo> <pid_hi> ...
MFG_PREFIX = bytes.fromhex("01 00 03 7e 05")
PID_JOYCON2_RIGHT = 0x2066
PID_JOYCON2_LEFT = 0x2067
PIDS = {PID_JOYCON2_RIGHT: "right", PID_JOYCON2_LEFT: "left"}

# Common input report 0x05 (READ|NOTIFY, handle 0x000A)
INPUT_REPORT_UUID = "ab7de9be-89fe-49ad-828f-118f09df7fd2"
# Output report: command (WRITE NO RESPONSE, handle 0x0014)
COMMAND_UUID = "649d4ac9-8eb7-4e6c-af44-1ea54fe5f005"

# Command 0x0C "Feature Select": set mask, then enable.
# Bit 4 (0x10) is the optical mouse sensor; 0xFF enables everything.
CMD_SET_FEATURE_MASK = bytes.fromhex("0c 91 01 02 00 04 00 00 ff 00 00 00")
CMD_ENABLE_FEATURES = bytes.fromhex("0c 91 01 04 00 04 00 00 ff 00 00 00")

# Input report 0x05 offsets
OFF_BUTTONS = 0x04          # 4 bytes
OFF_STICK_L = 0x0A          # 3 bytes, packed 12-bit X/Y
OFF_STICK_R = 0x0D          # 3 bytes, packed 12-bit X/Y
OFF_MOUSE_X = 0x10          # u16 LE, absolute position (wraps)
OFF_MOUSE_Y = 0x12          # u16 LE
OFF_BATTERY_MV = 0x1F       # u16 LE, millivolts

# Button bitfield, byte 0 (right-side buttons)
B_ZR, B_R, B_A, B_B, B_X, B_Y = 0x80, 0x40, 0x08, 0x04, 0x02, 0x01
# byte 1 (shared)
B_C, B_CAPTURE, B_HOME, B_L3, B_R3 = 0x40, 0x20, 0x10, 0x08, 0x04
B_PLUS, B_MINUS = 0x02, 0x01
# byte 2 (left-side buttons)
B_ZL, B_L = 0x80, 0x40

STICK_CENTER = 2048
STICK_SCROLL_DEADZONE = 500
MOUSE_DEADZONE = 2          # ignore tiny sensor jitter
MOUSE_MAX_STEP = 200        # clamp spikes (sensor lift / surface change)
SENSITIVITY_LEVELS = (0.5, 1.0, 2.0)
SCROLL_MAX_LINES_PER_SEC = 12.0


# ---------------------------------------------------------------------------
# Pure protocol helpers (no third-party imports; unit-testable)
# ---------------------------------------------------------------------------

def side_from_manufacturer_payload(payload: bytes) -> str | None:
    """Return 'right'/'left' for a Joy-Con 2 advertisement payload, else None."""
    if len(payload) < 7 or payload[:5] != MFG_PREFIX:
        return None
    pid = payload[5] | (payload[6] << 8)
    return PIDS.get(pid)


def decode_stick(b0: int, b1: int, b2: int) -> tuple[int, int]:
    """Nintendo 3-byte packed stick: two 12-bit values (0..4095)."""
    x = b0 | ((b1 & 0x0F) << 8)
    y = (b1 >> 4) | (b2 << 4)
    return x, y


def wrap_delta(curr: int, prev: int) -> int:
    """Signed delta of a wrapping u16 counter."""
    d = (curr - prev) & 0xFFFF
    return d - 0x10000 if d > 0x7FFF else d


@dataclass
class Report:
    counter: int
    buttons: bytes                  # 4 bytes
    stick_l: tuple[int, int]
    stick_r: tuple[int, int]
    mouse_x: int                    # absolute, wrapping u16
    mouse_y: int
    battery_mv: int | None

    def pressed(self, byte_idx: int, mask: int) -> bool:
        return bool(self.buttons[byte_idx] & mask)


def parse_report(data: bytes) -> Report | None:
    """Parse input report 0x05. Returns None if too short for mouse data."""
    if len(data) < OFF_MOUSE_Y + 2:
        return None
    counter = struct.unpack_from("<I", data, 0)[0]
    buttons = data[OFF_BUTTONS:OFF_BUTTONS + 4]
    stick_l = decode_stick(*data[OFF_STICK_L:OFF_STICK_L + 3])
    stick_r = decode_stick(*data[OFF_STICK_R:OFF_STICK_R + 3])
    mouse_x, mouse_y = struct.unpack_from("<HH", data, OFF_MOUSE_X)
    battery_mv = None
    if len(data) >= OFF_BATTERY_MV + 2:
        mv = struct.unpack_from("<H", data, OFF_BATTERY_MV)[0]
        battery_mv = mv if mv else None
    return Report(counter, buttons, stick_l, stick_r, mouse_x, mouse_y, battery_mv)


def mouse_buttons(rep: Report, side: str) -> tuple[bool, bool, bool, bool]:
    """Map controller buttons to (left, right, middle, cycle_sensitivity)."""
    if side == "right":
        left = rep.pressed(0, B_ZR | B_A)
        right = rep.pressed(0, B_R | B_B)
        middle = rep.pressed(1, B_R3)
        cycle = rep.pressed(1, B_C)
    else:
        left = rep.pressed(2, B_ZL)
        right = rep.pressed(2, B_L)
        middle = rep.pressed(1, B_L3)
        cycle = rep.pressed(1, B_CAPTURE)
    return left, right, middle, cycle
