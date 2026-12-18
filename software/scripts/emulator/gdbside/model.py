"""The arithmetic of the modelled hardware: the distance sensor's curve, the
battery divider, the toy's movement and the panel. Pure Python (no gdb
import), so it is unit-tested on the host (test_model.py).
"""
ADC_BITS = 11                 # board.hpp ADC_RESOLUTION
ADC_MAX = (1 << ADC_BITS) - 1
SENSOR_SLOPE, SENSOR_EXP, SENSOR_OFFSET_V = 5.022, -1.229, 0.145     # input.cpp getDistance
BATTERY_INVERSE_SLOPE, BATTERY_OFFSET_V = 630.0, 0.15               # input.cpp getBatteryVoltage
EMPTY_CM = 22.0               # what the sensor reads with nothing in front of it
PANEL_W, PANEL_H = 128, 64
PANEL_BYTES = PANEL_W * PANEL_H // 8

_BITREV = bytes(int(f"{i:08b}"[::-1], 2) for i in range(256))


def cm_to_raw(cm):
    """The ADC reading getDistance() turns back into `cm`."""
    volts = (max(cm, 0.1) / SENSOR_SLOPE) ** (1.0 / SENSOR_EXP)
    return int(round(min(max((volts - SENSOR_OFFSET_V) * (1 << ADC_BITS) / 3.3, 0), ADC_MAX)))


def raw_to_cm(raw):
    """input.cpp getDistance(), for one reading."""
    volts = min(max(raw * 3.3 / (1 << ADC_BITS) + SENSOR_OFFSET_V, 0.3), 2.3)
    return SENSOR_SLOPE * volts ** SENSOR_EXP


def volts_to_raw(volts):
    """The ADC reading getBatteryVoltage() turns back into `volts`."""
    return int(round(min(max((volts / 2.0 - BATTERY_OFFSET_V) * BATTERY_INVERSE_SLOPE, 0), ADC_MAX)))


def position(motion, now):
    """-> (distance in cm at `now`, the motion to keep).

    motion: ("hold", cm) | ("ramp", t0, t1, cm0, cm1) |
            ("strokes", t0, period, tip, deep, count, in_ms, hold_ms, out_ms)
    """
    if motion[0] == "hold":
        return motion[1], motion
    if motion[0] == "ramp":
        _, t0, t1, c0, c1 = motion
        if now >= t1:
            return c1, ("hold", c1)
        return c0 + (c1 - c0) * max(now - t0, 0) / (t1 - t0), motion
    _, t0, period, tip, deep, count, in_ms, hold_ms, out_ms = motion
    if now - t0 >= count * period:
        return tip, ("hold", tip)
    at = max(now - t0, 0) % period
    if at < in_ms:
        return tip + (deep - tip) * at / in_ms, motion
    if at < in_ms + hold_ms:
        return deep, motion
    if at < in_ms + hold_ms + out_ms:
        return deep + (tip - deep) * (at - in_ms - hold_ms) / out_ms, motion
    return tip, motion


def strokes(now, count, tip_cm, deep_cm, period_ms, in_ms=None, hold_ms=None, out_ms=None):
    """`count` strokes: in from the tip to the deepest point over in_ms, held
    there for hold_ms, out again over out_ms, at rest for what is left of period_ms."""
    period = max(int(period_ms), 100)
    in_ms = int(period * 0.4 if in_ms is None else in_ms)
    hold_ms = int(period * 0.1 if hold_ms is None else hold_ms)
    out_ms = int(period * 0.4 if out_ms is None else out_ms)
    return ("strokes", now, period, float(tip_cm), float(deep_cm), int(count),
            max(in_ms, 1), max(hold_ms, 0), max(out_ms, 1))


def send_tiles(panel, buffer, tx, ty, tw, th):
    """u8g2_UpdateDisplayArea: copy tw x th tiles (8x8 pixels) at tile (tx, ty)
    from U8g2's buffer to the panel. Both are 8 rows of 128 column bytes."""
    for row in range(ty, min(ty + th, PANEL_H // 8)):
        lo = row * PANEL_W + tx * 8
        hi = min(lo + tw * 8, (row + 1) * PANEL_W)
        if lo < hi:
            panel[lo:hi] = buffer[lo:hi]


def upright(page):
    """The panel is mounted upside down and the firmware draws turned by 180
    degrees: turn the page back, so a frame reads as the user sees it."""
    return bytes(page[::-1]).translate(_BITREV)
