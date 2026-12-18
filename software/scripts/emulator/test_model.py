"""The modelled hardware's arithmetic (no QEMU, no GDB).

Run: python -m unittest discover -s software/scripts/emulator -p 'test_*.py'
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "gdbside"))

import model  # noqa: E402


class Sensor(unittest.TestCase):
    def test_a_distance_survives_the_adc_within_a_millimetre_and_a_half(self):
        for cm in (3, 4, 5, 8, 10, 14.5, 16, 21.5):
            with self.subTest(cm=cm):
                self.assertAlmostEqual(model.raw_to_cm(model.cm_to_raw(cm)), cm, delta=0.15)

    def test_nearer_reads_higher(self):
        raws = [model.cm_to_raw(cm) for cm in (3, 5, 10, 16, 22)]
        self.assertEqual(raws, sorted(raws, reverse=True))
        self.assertTrue(all(0 <= r <= model.ADC_MAX for r in raws))

    def test_readings_stay_inside_the_adc(self):
        self.assertEqual(model.cm_to_raw(0), model.ADC_MAX)
        self.assertEqual(model.cm_to_raw(500), 0)

    def test_battery_divider(self):
        raw = model.volts_to_raw(3.9)
        self.assertAlmostEqual(2 * (raw / 630.0 + 0.15), 3.9, delta=0.01)
        self.assertEqual(model.volts_to_raw(0), 0)


class Motion(unittest.TestCase):
    def test_a_ramp_ends_as_a_hold(self):
        m = ("ramp", 1000, 2000, 16.0, 4.0)
        self.assertEqual(model.position(m, 900)[0], 16.0)
        self.assertAlmostEqual(model.position(m, 1500)[0], 10.0)
        self.assertEqual(model.position(m, 2000), (4.0, ("hold", 4.0)))

    def test_strokes_go_in_hold_come_out_and_rest(self):
        m = model.strokes(0, 2, 14.5, 5, 7500, 4750, 800, 1000)
        at = lambda t: model.position(m, t)[0]
        self.assertEqual(at(0), 14.5)
        self.assertAlmostEqual(at(2375), 9.75)
        self.assertEqual(at(4750), 5.0)
        self.assertEqual(at(5500), 5.0)
        self.assertAlmostEqual(at(6050), 9.75)
        self.assertEqual(at(7000), 14.5)
        self.assertEqual(at(7500 + 4750), 5.0)
        self.assertEqual(model.position(m, 15000), (14.5, ("hold", 14.5)))

    def test_strokes_without_timings_split_the_period(self):
        m = model.strokes(0, 1, 15, 5, 1000)
        self.assertEqual(m[6:], (400, 100, 400))


class Panel(unittest.TestCase):
    def test_a_partial_update_changes_only_its_tiles(self):
        panel = bytearray(model.PANEL_BYTES)
        buffer = bytes([0xFF]) * model.PANEL_BYTES
        model.send_tiles(panel, buffer, 2, 1, 3, 2)
        lit = [i for i, b in enumerate(panel) if b]
        self.assertEqual(len(lit), 3 * 8 * 2)
        self.assertEqual(lit[0], 128 + 16)
        self.assertEqual(lit[-1], 2 * 128 + 16 + 23)

    def test_an_update_past_the_edge_is_clipped(self):
        panel = bytearray(model.PANEL_BYTES)
        model.send_tiles(panel, bytes([1]) * model.PANEL_BYTES, 14, 7, 9, 9)
        self.assertEqual(sum(panel), 16)

    def test_upright_turns_the_page_half_a_turn(self):
        page = bytearray(model.PANEL_BYTES)
        page[0] = 0x01                              # column 0, row 0
        turned = model.upright(page)
        self.assertEqual(turned[-1], 0x80)          # column 127, row 63
        self.assertEqual(model.upright(turned), bytes(page))


if __name__ == "__main__":
    unittest.main()
