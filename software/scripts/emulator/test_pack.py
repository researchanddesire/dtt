"""Raw records to run file keys (no QEMU, no GDB).

Run: python -m unittest discover -s software/scripts/emulator -p 'test_*.py'
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pack  # noqa: E402

SERIAL = """rst:0x1 (POWERON_RESET),boot:0x12 (SPI_FAST_FLASH_BOOT)
\x1b[0;32mI (603) boot: ESP-IDF 4.4.7 2nd stage bootloader\x1b[0m
RAD_HEALTH {"event":"boot","uptime_ms":480}
\x1b[0;32mI (6100) BUTTON: Button clicked\x1b[0m
\x1b[0;33mW (6200) WIFI: no usable cached session; using recovery\x1b[0m
I (6300) wifi:Init dynamic rx buffer num: 32
RAD_STATE play.loadSettings
RAD_HEALTH {"event":"heartbeat","uptime_ms":5480,"ready":true}
RAD_DIAG observer_stack_free=2760 heap=115428 max_alloc=90112
"""


class Serial(unittest.TestCase):
    def parse(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "serial.log")
            with open(path, "w") as f:
                f.write(text)
            return pack.parse_serial(path)

    def test_health_diag_and_the_firmwares_own_lines(self):
        out = self.parse(SERIAL)
        self.assertEqual(out["boots"], 1)
        self.assertEqual([h["uptime_ms"] for h in out["health"]], [480, 5480])
        self.assertEqual(out["diag"], [[5480, 115428, 90112]])
        texts = [l[3] for l in out["lines"]]
        self.assertIn("BUTTON: Button clicked", texts)
        self.assertIn("RAD_STATE play.loadSettings", texts)
        self.assertFalse([t for t in texts if "bootloader" in t or "rx buffer" in t])
        warn = next(l for l in out["lines"] if l[3].startswith("WIFI:"))
        self.assertEqual((warn[1], warn[4]), ("W", 6200))
        self.assertEqual(sum(out["findings"].values()), 0)

    def test_findings_are_counted(self):
        cases = {
            "panic": "Guru Meditation Error: Core  1 panic'ed (LoadProhibited). Exception was unhandled.",
            "assert": "assert failed: xQueueSemaphoreTake queue.c:1545 (( pxQueue ))",
            "watchdog": "E (10000) task_wdt: Task watchdog got triggered. The following tasks did not reset",
            "brownout": "Brownout detector was triggered",
            "heap corruption": "CORRUPT HEAP: Bad head at 0x3ffb0000",
        }
        for kind, line in cases.items():
            with self.subTest(kind=kind):
                out = self.parse(SERIAL + line + "\n")
                self.assertEqual(out["findings"][kind], 1)
        out = self.parse(SERIAL + "rst:0xc (SW_CPU_RESET),boot:0x12 (SPI_FAST_FLASH_BOOT)\n")
        self.assertEqual(out["boots"], 2)


class Frames(unittest.TestCase):
    def test_frames_are_thinned_to_five_a_second_and_the_last_of_a_burst_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "world.jsonl"), "w") as f:
                for t, b in [(0, "a"), (30, "b"), (60, "c"), (90, "d"), (1000, "e"), (1050, "f"), (1250, "g"),
                             (1300, "h")]:
                    f.write(json.dumps({"k": "f", "t": t, "b": b}) + "\n")
            run = pack.pack_run(d)
        run = run[0] if isinstance(run, tuple) else run
        shown = [(t, run["screen"]["uniq"][i]) for t, i in run["screen"]["frames"]]
        self.assertEqual(shown, [(0, "a"), (90, "d"), (1000, "e"), (1050, "f"), (1250, "g"), (1300, "h")])
        self.assertEqual(run["frames"], run["screen"]["frames"])


if __name__ == "__main__":
    unittest.main()
