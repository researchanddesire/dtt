"""Stored sessions: the page that is written, where it goes in a flash image.

    python3 -m unittest discover -s software/scripts/emulator -p 'test_*.py'
"""
import json
import os
import struct
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "gdbside"))

import scenario  # noqa: E402
import sessions  # noqa: E402

SPIFFS_AT, SPIFFS_SIZE = 0x11000, 0x8000


def entry(kind, subtype, offset, size, label):
    return b"\xaa\x50" + bytes([kind, subtype]) + struct.pack("<II", offset, size) + label.ljust(16, b"\0") + bytes(4)


def flash_image(path, spiffs=True):
    """A small flash image with the Trainer's kinds of partitions."""
    table = entry(1, 0x02, 0x9000, 0x5000, b"nvs") + entry(1, 0x00, 0xe000, 0x2000, b"otadata") + \
        entry(0, 0x10, 0x10000, 0x1000, b"app0")
    if spiffs:
        table += entry(1, 0x82, SPIFFS_AT, SPIFFS_SIZE, b"spiffs")
    image = bytearray(b"\xff" * (SPIFFS_AT + SPIFFS_SIZE + 0x1000))
    image[0x8000:0x8000 + len(table)] = table
    with open(path, "wb") as f:
        f.write(image)
    return path


# Stands in for ESP-IDF's spiffsgen.py: an image of the asked size that names what it was given.
FAKE_GENERATOR = """import os, sys
size, folder, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
if os.environ.get("FAKE_SPIFFSGEN_FAILS"):
    sys.exit("no room")
body = open(os.path.join(folder, "session.json"), "rb").read()
open(out, "wb").write((b"SPIFFS " + " ".join(sys.argv[4:]).encode() + b" " + body).ljust(size, b"\\xff"))
"""


class Document(unittest.TestCase):
    def test_a_page_has_the_fields_the_firmware_reads(self):
        doc = sessions.document(10)
        self.assertEqual((doc["segmentCount"], doc["pageIdx"], len(doc["segments"])), (10, 0, 10))
        self.assertEqual([s["idx"] for s in doc["segments"]], list(range(10)))
        self.assertEqual({s["type"] for s in doc["segments"]}, set(sessions.TYPES))
        for key in ("id", "settingsId", "name", "description", "finalText", "toy", "handsFreeMode"):
            self.assertIn(key, doc)
        self.assertFalse(doc["toy"]["calibration"]["isCalibrated"])      # the Trainer asks for a calibration

    def test_the_first_segment_is_the_built_in_sessions(self):
        first = sessions.document(1)["segments"][0]
        self.assertEqual(first["type"], "repetition")
        self.assertEqual(first["params"], {"target": 5, "startPosition": 18, "endPosition": 10,
                                           "trainingDepthIncrease": 1, "trainingSpeed": 20, "targetWindow": 3})

    def test_every_segment_has_the_placeholder_positions_of_the_toy(self):
        # The dashboard's positions for a toy without a calibration: its length, and 8 cm less.
        for segment in sessions.document(12)["segments"]:
            self.assertEqual((segment["params"]["startPosition"], segment["params"]["endPosition"]),
                             (sessions.START_CM, sessions.END_CM))

    def test_the_same_count_gives_the_same_text(self):
        self.assertEqual(sessions.text(3), sessions.text(3))
        self.assertEqual(json.loads(sessions.text(3)), sessions.document(3))
        self.assertLess(len(sessions.text(1)), len(sessions.text(10)))
        self.assertLess(len(sessions.text(100)), 40000)                   # a page fits the file system many times

    def test_a_page_has_1_to_100_segments(self):
        self.assertEqual(sessions.MAX_SEGMENTS, scenario.STORED_SESSION_MAX)
        for bad in (0, 101, -1, 2.0, True, "3", None):
            with self.subTest(bad=bad), self.assertRaises(sessions.SessionError):
                sessions.document(bad)

    def test_a_scenario_names_its_stored_session(self):
        self.assertIsNone(sessions.wanted({"boot": {"primed": True}}))
        self.assertIsNone(sessions.wanted(None))
        self.assertEqual(sessions.wanted({"boot": {"stored_session": {"segments": 12}}}), {"segments": 12})

    def test_a_page_can_be_hands_free_with_a_calibrated_toy(self):
        doc = sessions.document(1, hands_free=True, calibrated=True)
        self.assertIs(doc["handsFreeMode"], True)
        calibration = doc["toy"]["calibration"]
        self.assertIs(calibration["isCalibrated"], True)
        # The firmware takes a stored range only when it is at least 2 cm long (lib/TrainingTypes/src/Calibration.h).
        self.assertGreater(calibration["maxCm"] - calibration["minCm"], 2)
        self.assertNotEqual(sessions.image_path("x", 1), sessions.image_path("x", 1, hands_free=True, calibrated=True))


class Flash(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.flash = flash_image(os.path.join(self.dir.name, "flash.bin"))
        self.generator = os.path.join(self.dir.name, "fake_spiffsgen.py")
        with open(self.generator, "w") as f:
            f.write(FAKE_GENERATOR)
        patch = mock.patch.dict(os.environ, {"SPIFFSGEN": self.generator})
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_partition_is_read_from_the_table(self):
        self.assertEqual(sessions.spiffs_partition(self.flash), (SPIFFS_AT, SPIFFS_SIZE))
        bare = flash_image(os.path.join(self.dir.name, "bare.bin"), spiffs=False)
        with self.assertRaises(sessions.SessionError):
            sessions.spiffs_partition(bare)

    def test_the_image_is_made_once_with_the_firmwares_settings(self):
        path = sessions.image(self.dir.name, 3, self.flash)
        self.assertEqual(path, sessions.image_path(self.dir.name, 3))
        self.assertRegex(os.path.basename(path), r"^stored-session-3-[0-9a-f]{8}\.spiffs\.bin$")
        self.assertNotEqual(path, sessions.image_path(self.dir.name, 4))
        with open(path, "rb") as f:
            data = f.read()
        self.assertEqual(len(data), SPIFFS_SIZE)
        self.assertIn(b"--page-size 256 --block-size 4096 --obj-name-len 32 --meta-len 4 --use-magic", data)
        self.assertIn(sessions.text(3).encode(), data)
        stamp = os.path.getmtime(path)
        with mock.patch.dict(os.environ, {"FAKE_SPIFFSGEN_FAILS": "1"}):      # not asked again: the file is there
            self.assertEqual(sessions.image(self.dir.name, 3, self.flash), path)
        self.assertEqual(os.path.getmtime(path), stamp)

    def test_a_failed_or_missing_generator_is_said_and_leaves_no_file(self):
        with mock.patch.dict(os.environ, {"FAKE_SPIFFSGEN_FAILS": "1"}), self.assertRaises(sessions.SessionError):
            sessions.image(self.dir.name, 5, self.flash)
        self.assertEqual([n for n in os.listdir(self.dir.name) if n.startswith("stored-session")], [])
        with mock.patch.object(sessions, "generator", return_value=None), \
                self.assertRaises(sessions.SessionError) as raised:
            sessions.image(self.dir.name, 5, self.flash)
        self.assertIn("spiffsgen.py", str(raised.exception))

    def test_the_copy_holds_the_image_and_the_original_is_untouched(self):
        with open(self.flash, "rb") as f:
            before = f.read()
        image = sessions.image(self.dir.name, 1, self.flash)
        copy = sessions.flash_with(self.flash, image, os.path.join(self.dir.name, "copy.bin"))
        with open(copy, "rb") as f:
            after = f.read()
        with open(image, "rb") as f:
            self.assertEqual(after[SPIFFS_AT:SPIFFS_AT + SPIFFS_SIZE], f.read())
        self.assertEqual(after[:SPIFFS_AT], before[:SPIFFS_AT])
        self.assertEqual(after[SPIFFS_AT + SPIFFS_SIZE:], before[SPIFFS_AT + SPIFFS_SIZE:])
        with open(self.flash, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_an_image_of_another_size_is_refused(self):
        short = os.path.join(self.dir.name, "short.bin")
        with open(short, "wb") as f:
            f.write(b"\xff" * 4096)
        with self.assertRaises(sessions.SessionError):
            sessions.flash_with(self.flash, short, os.path.join(self.dir.name, "copy.bin"))

    def test_the_built_in_scenarios_name_their_sessions(self):
        stored = sessions.builtin(os.path.join(HERE, "scenarios"))
        self.assertTrue(stored)
        for index, session in enumerate(stored):
            self.assertNotIn(session, stored[:index])
            self.assertEqual(sessions.document(**session)["segmentCount"], session["segments"])


@unittest.skipUnless(sessions.generator(),
                     "ESP-IDF's spiffsgen.py is not installed here")
class RealGenerator(unittest.TestCase):
    def test_the_real_tool_writes_an_image_with_the_session_in_it(self):
        with tempfile.TemporaryDirectory() as folder:
            flash = flash_image(os.path.join(folder, "flash.bin"))
            with open(sessions.image(folder, 2, flash), "rb") as f:
                data = f.read()
        self.assertEqual(len(data), SPIFFS_SIZE)
        self.assertIn(b"/session.json", data)
        self.assertIn(b'"segmentCount":2', data)


if __name__ == "__main__":
    unittest.main()
