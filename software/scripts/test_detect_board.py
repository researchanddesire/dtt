"""Unit tests for the build that picks itself for the connected Trainer."""
import contextlib
import io
from pathlib import Path
import re
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detect_board as detect


CP2102 = {"port": "/dev/ttyUSB0", "hwid": "USB VID:PID=10C4:EA60 SER=0001 LOCATION=1-1"}
CH340 = {"port": "/dev/ttyUSB1", "hwid": "USB VID:PID=1A86:7523 LOCATION=1-2"}
BLUETOOTH = {"port": "/dev/cu.Bluetooth-Incoming-Port", "hwid": "n/a"}

FLASH_ID = """esptool.py v4.11.0
Serial port /dev/ttyUSB0
Chip is ESP32-D0WD-V3 (revision v3.1)
Manufacturer: 68
Device: 4016
Detected flash size: {size}
Hard resetting via RTS pin...
"""


class Environment:
    def __init__(self, profile="community", port="", tool_dir="/tools/esptool"):
        self.values = {"$PIOENV": profile, "$PROJECT_DIR": "/work/firmware",
                       "$PYTHONEXE": "/python", "$UPLOAD_PORT": port}
        self.tool_dir = tool_dir
        self.exits = []

    def subst(self, name):
        return self.values[name]

    def PioPlatform(self):
        return SimpleNamespace(get_package_dir=lambda name: self.tool_dir)

    def Exit(self, code):
        self.exits.append(code)


class Runner:
    """Answers esptool with a flash size and records every command."""

    def __init__(self, size="4MB", esptool_code=0, build_code=0):
        self.size, self.esptool_code, self.build_code = size, esptool_code, build_code
        self.commands = []

    def __call__(self, command, **options):
        self.commands.append(command)
        if "flash_id" in command:
            return SimpleNamespace(returncode=self.esptool_code, stdout=FLASH_ID.format(size=self.size))
        return SimpleNamespace(returncode=self.build_code)


def run_hook(environment, targets, runner, ports=(CP2102,), **options):
    output, errors = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
        detect.run_platformio_hook(environment, targets, runner=runner, ports=lambda: list(ports), **options)
    return output.getvalue(), errors.getvalue()


class PortTests(unittest.TestCase):
    def test_the_only_usb_serial_port_is_used_whatever_its_chip(self):
        self.assertEqual(detect.select_upload_port("", [BLUETOOTH, CP2102]), "/dev/ttyUSB0")
        self.assertEqual(detect.select_upload_port(None, [CH340]), "/dev/ttyUSB1")

    def test_a_named_port_is_used_as_given(self):
        self.assertEqual(detect.select_upload_port("COM7", []), "COM7")

    def test_two_devices_are_never_guessed_between(self):
        with self.assertRaisesRegex(detect.BoardDetectionError, "--upload-port with one of: /dev/ttyUSB0, /dev/ttyUSB1"):
            detect.select_upload_port("", [CH340, CP2102])

    def test_a_pattern_has_to_match_one_port(self):
        self.assertEqual(detect.select_upload_port("/dev/ttyUSB*", [CP2102]), "/dev/ttyUSB0")
        for ports in ([], [CP2102, CH340]):
            with self.subTest(ports=ports), self.assertRaises(detect.BoardDetectionError):
                detect.select_upload_port("/dev/ttyUSB*", ports)

    def test_no_port_says_what_to_check(self):
        with self.assertRaisesRegex(detect.BoardDetectionError, "cable that carries data"):
            detect.select_upload_port("", [BLUETOOTH])


class FlashTests(unittest.TestCase):
    def test_the_flash_size_picks_the_trainer(self):
        for megabytes, variant in ((4, "v1"), (8, "v1"), (16, "v2"), (32, "v2")):
            with self.subTest(megabytes=megabytes):
                self.assertEqual(detect.classify_flash(megabytes), variant)

    def test_a_board_with_too_little_flash_is_refused(self):
        with self.assertRaisesRegex(detect.BoardDetectionError, "2 MB of flash"):
            detect.classify_flash(2)

    def test_reading_the_flash_size_only_reads(self):
        runner = Runner("16MB")
        self.assertEqual(detect.read_flash_size("/python", Path("/esptool.py"), "COM7", runner=runner), 16)
        self.assertEqual(runner.commands, [["/python", "/esptool.py", "--chip", "esp32", "--port", "COM7",
                                            "--after", "hard_reset", "flash_id"]])

    def test_an_unreadable_size_or_a_failing_esptool_is_an_error(self):
        for runner in (Runner("Unknown"), Runner(esptool_code=2)):
            with self.subTest(size=runner.size), self.assertRaises(detect.BoardDetectionError):
                detect.read_flash_size("/python", Path("/esptool.py"), "COM7", runner=runner)

    def test_a_missing_esptool_is_an_error(self):
        def missing(command, **options):
            raise FileNotFoundError("no python")
        with self.assertRaises(detect.BoardDetectionError):
            detect.read_flash_size("/python", Path("/esptool.py"), "COM7", runner=missing)


class ProfileTests(unittest.TestCase):
    def test_every_build_it_can_start_exists(self):
        project = Path(__file__).resolve().parents[1] / "firmware/platformio.ini"
        profiles = re.findall(r"^\[env:([^\]]+)\]", project.read_text(encoding="utf-8"), re.MULTILINE)
        for profile, builds in detect.DETECTING_PROFILES.items():
            self.assertIn(profile, profiles)
            self.assertLessEqual(set(builds.values()), set(profiles))


class DispatchTests(unittest.TestCase):
    def test_only_a_detecting_profile_is_dispatched(self):
        for profile in ("community-v1", "community-v2", "production", "development"):
            self.assertEqual(detect.dispatch_action(profile, ["upload"]), "skip")
        self.assertEqual(detect.dispatch_action("community", []), "detect")
        self.assertEqual(detect.dispatch_action("community", ["upload", "monitor"]), "detect")

    def test_editor_queries_and_cleaning_need_no_trainer(self):
        self.assertEqual(detect.dispatch_action("community", ["idedata"]), "skip")
        self.assertEqual(detect.dispatch_action("community", ["fullclean"]), "clean")
        self.assertEqual(detect.dispatch_action("community", [], is_clean=True), "clean")

    def test_upload_goes_to_the_detected_trainer_on_the_same_port(self):
        for size, build in (("4MB", "community-v1"), ("16MB", "community-v2")):
            environment, runner = Environment(), Runner(size)
            output, _ = run_hook(environment, ["upload"], runner)
            with self.subTest(size=size):
                self.assertIn(f"Switching from community to {build}", output)
                self.assertEqual(runner.commands[-1], [
                    "/python", "-m", "platformio", "run", "--project-dir", "/work/firmware",
                    "-e", build, "--upload-port", "/dev/ttyUSB0", "-t", "upload"])
                self.assertEqual(environment.exits, [0])

    def test_a_failed_build_fails_the_detecting_build(self):
        environment = Environment()
        run_hook(environment, ["upload"], Runner(build_code=3))
        self.assertEqual(environment.exits, [3])

    def test_without_a_trainer_nothing_is_built_and_the_two_builds_are_named(self):
        environment, runner = Environment(), Runner()
        _, errors = run_hook(environment, ["upload"], runner, ports=())
        self.assertEqual(runner.commands, [])
        self.assertEqual(environment.exits, [1])
        self.assertIn("community-v1, community-v2", errors)

    def test_an_uninstalled_esptool_is_named(self):
        environment, runner = Environment(tool_dir=None), Runner()
        _, errors = run_hook(environment, ["upload"], runner)
        self.assertEqual((runner.commands, environment.exits), ([], [1]))
        self.assertIn("esptool is not installed", errors)

    def test_clean_covers_both_builds(self):
        environment, runner = Environment(), Runner()
        run_hook(environment, [], runner, ports=(), is_clean=True)
        self.assertEqual(runner.commands, [["/python", "-m", "platformio", "run", "--project-dir", "/work/firmware",
                                            "-e", "community-v1", "-e", "community-v2", "-t", "clean"]])
        self.assertEqual(environment.exits, [])


if __name__ == "__main__":
    unittest.main()
