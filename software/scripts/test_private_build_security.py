"""Exercise the real pre-build guard with synthetic build settings only."""
import contextlib
import io
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1] / "firmware"
sys.path.insert(0, str(ROOT.parent / "dev"))


class Environment(dict):
    def ParseFlags(self, flags):
        return {"CPPDEFINES": self["defines"]}

    def GetProjectOption(self, option, default=None):
        if option == "board_build.partitions":
            return "partition-v1.csv"
        return self.get("options", {}).get(option, default)

    def Append(self, CPPDEFINES):
        self["defines"] = self["defines"] + CPPDEFINES

    def StringifyMacro(self, value):
        return '"%s"' % value

    def subst(self, value):
        return (value.replace("$PROJECT_DIR", str(ROOT))
                .replace("$BUILD_DIR", str(self.get("build_dir", ROOT / ".pio/build/test")))
                .replace("${PROGNAME}", self.get("program", "firmware")))

    def BoardConfig(self):
        return {"upload.flash_size": self.get("flash", "4MB")}

    def AddPostAction(self, target, callback):
        self.setdefault("post_actions", []).append((target, callback))


def run_guard(environment):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        runpy.run_path(str(ROOT / "pre_build_script.py"), init_globals={
            "Import": lambda name: None, "env": environment,
        })
    return output.getvalue()


class PrivateBuildSecurityTests(unittest.TestCase):
    def test_variant_development_uses_explicit_local_server_only(self):
        for profile in ("development-v1", "development-v2"):
            env = Environment(PIOENV=profile, defines=["VERSIONDEV"])
            with mock.patch("development_server.development_server", return_value="http://192.168.2.59:3000") as load:
                self.assertEqual(run_guard(env), "")
            load.assert_called_once_with(ROOT.parent / "dev", lan_ip=mock.ANY)
            self.assertIn(("RAD_SERVER", '"http://192.168.2.59:3000"'), env["defines"])
            with self.assertRaises(ValueError):
                run_guard(Environment(PIOENV=profile, defines=["VERSIONDEV", "RAD_SERVER"]))

    def test_release_does_not_read_local_development_settings(self):
        for profile in ("staging-v1", "staging-v2", "production-v1", "production-v2",
                        "community-v1", "community-v2"):
            with mock.patch("development_server.development_server", side_effect=AssertionError("Release read local settings")):
                self.assertEqual(run_guard(Environment(PIOENV=profile, defines=[])), "")

    def test_development_flags_are_neither_logged_nor_rewritten(self):
        env = Environment(PIOENV="development", defines=[
            ("WIFI_PASSWORD", "synthetic-do-not-log"),
            ("RAD_SERVER", "http://localhost:3000"), "VERSIONDEV",
        ], BUILD_FLAGS=["synthetic-do-not-log"])
        self.assertEqual(run_guard(env), "")
        self.assertEqual(env["BUILD_FLAGS"], ["synthetic-do-not-log"])

    def test_release_rejects_embedded_local_identity_and_network(self):
        for track in ("production-v1", "production-v2", "staging-v1", "staging-v2",
                      "community-v1", "community-v2"):
            for flag in ("WIFI_SSID", "WIFI_PASSWORD", "BYPASS_EEPROM", "FORCE_TRAINER_ID"):
                with self.subTest(track=track, flag=flag), self.assertRaises(ValueError):
                    run_guard(Environment(PIOENV=track, defines=[flag]))

    def test_release_bluetooth_refuses_development_only_flags(self):
        release = (("production-v2", "main"), ("production", "main"), ("community-v2", "main"),
                   ("staging-v2", "staging"), ("lab-ota-v2", "main"))
        weakening = (["VERSIONDEV"], [("RADBLE_ALLOW_UNSIGNED_OTA", "1")],
                     ["RADBLE_ALLOW_UNSIGNED_OTA"], ["RADBLE_LOG_PASSKEY"],
                     ["DTT_BLE_PAIRING_BENCH_HOOK"], [("DTT_RAD_BLE_REQUIRES_PAIRING", "0")])
        for profile, track in release:
            for extra in weakening:
                with self.subTest(profile=profile, extra=extra), self.assertRaises(ValueError):
                    run_guard(Environment(PIOENV=profile, defines=[
                        ("FIRMWARE_TRACK", '\\"%s\\"' % track), ("DTT_ENABLE_RAD_BLE", "1")] + extra))

    def test_release_bluetooth_flag_added_after_the_profile_flag_is_checked(self):
        with self.assertRaises(ValueError):
            run_guard(Environment(PIOENV="production-v2", defines=[
                ("FIRMWARE_TRACK", '\\"main\\"'), ("DTT_ENABLE_RAD_BLE", "0"),
                ("DTT_ENABLE_RAD_BLE", "1"), "RADBLE_LOG_PASSKEY"]))

    def test_release_may_enable_paired_bluetooth(self):
        for profile, track in (("production-v2", "main"), ("staging-v2", "staging")):
            for extra in ([], [("DTT_RAD_BLE_REQUIRES_PAIRING", "1")],
                          [("RADBLE_ALLOW_UNSIGNED_OTA", "0")]):
                with self.subTest(profile=profile, extra=extra):
                    run_guard(Environment(PIOENV=profile, defines=[
                        ("FIRMWARE_TRACK", '\\"%s\\"' % track), ("DTT_ENABLE_RAD_BLE", "1")] + extra))

    def test_release_without_bluetooth_ignores_bluetooth_flags(self):
        run_guard(Environment(PIOENV="production-v1", defines=[
            ("FIRMWARE_TRACK", '\\"main\\"'), ("DTT_ENABLE_RAD_BLE", "0"), "RADBLE_LOG_PASSKEY"]))

    def test_development_may_open_bluetooth(self):
        with mock.patch("development_server.development_server",
                        return_value="http://192.168.2.59:3000"):
            run_guard(Environment(PIOENV="development-v2", defines=[
                "VERSIONDEV", ("RADBLE_ALLOW_UNSIGNED_OTA", "1"), "RADBLE_LOG_PASSKEY",
                ("FIRMWARE_TRACK", '\\"development\\"'), ("DTT_ENABLE_RAD_BLE", "1")]))

    def test_release_credential_comes_from_the_environment_unprinted(self):
        credential = "synthetic-credential-do-not-log"
        env = Environment(PIOENV="staging-v1", defines=[],
                          options={"custom_rad_public_key": "environment"})
        with mock.patch.dict(os.environ, {"RAD_PUBLIC_KEY": credential}):
            output = run_guard(env)
        self.assertNotIn(credential, output)
        self.assertIn(("RAD_PUBLIC_KEY", '"%s"' % credential), env["defines"])

    def test_community_build_neither_takes_nor_asks_for_the_credential(self):
        credential = "synthetic-credential-do-not-log"
        for profile in ("community-v1", "community-v2"):
            for value in (credential, ""):
                env = Environment(PIOENV=profile, defines=[],
                                  options={"custom_rad_public_key": "none"})
                with self.subTest(profile=profile, value=bool(value)), \
                        mock.patch.dict(os.environ, {"RAD_PUBLIC_KEY": value}):
                    self.assertEqual(run_guard(env), "")
                    self.assertEqual(env["defines"], [])

    def test_partition_flash_limit_still_applies(self):
        with self.assertRaises(ValueError):
            run_guard(Environment(PIOENV="development", defines=[], flash="1MB"))

    def test_elf_post_action_rejects_a_missing_dhcp_patch(self):
        with tempfile.TemporaryDirectory(prefix="dtt-build-hook-") as directory:
            env = Environment(PIOENV="production-v1", defines=[], build_dir=directory)
            run_guard(env)
            self.assertEqual(len(env["post_actions"]), 1)
            target, callback = env["post_actions"][0]
            self.assertEqual(target, "$BUILD_DIR/${PROGNAME}.elf")
            with self.assertRaises(ValueError):
                callback([], [], env)

    def test_elf_post_action_reads_the_selected_program_map(self):
        with tempfile.TemporaryDirectory(prefix="dtt-build-hook-") as directory:
            env = Environment(PIOENV="production-v1", defines=[],
                              build_dir=directory, program="fixture")
            run_guard(env)
            names = ("handle_dhcp", "dhcps_start", "dhcps_stop")
            body = "Linker script and memory map\n" + "".join(
                f" .text.{name} 0x400d0000 0x10 src/services/dhcp_server_patch.c.o\n"
                for name in names
            )
            (Path(directory) / "fixture.map").write_text(body)
            env["post_actions"][0][1]([], [], env)

    def test_elf_post_action_follows_the_linker_map_option(self):
        with tempfile.TemporaryDirectory(prefix="dtt-build-hook-") as directory:
            env = Environment(PIOENV="staging-v2", defines=[], build_dir=directory)
            run_guard(env)
            # ESP-IDF profiles name the map after the CMake project.
            env["LINKFLAGS"] = [
                '-Wl,-Map="$BUILD_DIR/${PROGNAME}.map"',
                ["-Wl,--gc-sections", f'-Wl,--Map="{directory}/DT_Trainer.map"'],
            ]
            names = ("handle_dhcp", "dhcps_start", "dhcps_stop")
            body = "Linker script and memory map\n" + "".join(
                f" .text.{name} 0x400d0000 0x10 src/services/dhcp_server_patch.c.o\n"
                for name in names
            )
            (Path(directory) / "firmware.map").write_text(body)
            with self.assertRaises(ValueError):
                env["post_actions"][0][1]([], [], env)
            (Path(directory) / "DT_Trainer.map").write_text(body)
            env["post_actions"][0][1]([], [], env)


    def test_release_rejects_plaintext_transport_and_provisioning_defines(self):
        profiles = ("production-v1", "production-v2", "production", "staging-v1",
                    "staging-v2", "staging", "migration-production", "migration-staging",
                    "community-v1", "community-v2")
        flags = ("DTT_ALLOW_LOCAL_HTTP", "DTT_MIGRATION_LAB_INSECURE_HTTP", "VERSIONDEV", "PROVISION")
        for profile in profiles:
            for flag in flags + ("WIFI_SSID", "BYPASS_EEPROM"):
                with self.subTest(profile=profile, flag=flag), self.assertRaises(ValueError):
                    run_guard(Environment(PIOENV=profile, defines=[(flag, "1")]))

    def test_provisioning_keeps_provision_but_rejects_plaintext_transport(self):
        for profile in ("provision", "provision-repair", "provision-staging"):
            env = Environment(PIOENV=profile, defines=["PROVISION"], flash="16MB")
            with mock.patch.dict(os.environ, {"RAD_PUBLIC_KEY": "synthetic"}):
                run_guard(env)
                for flag in ("DTT_ALLOW_LOCAL_HTTP", "DTT_MIGRATION_LAB_INSECURE_HTTP", "VERSIONDEV"):
                    with self.subTest(profile=profile, flag=flag), self.assertRaises(ValueError):
                        run_guard(Environment(PIOENV=profile, defines=["PROVISION", flag], flash="16MB"))

    def test_lab_and_development_profiles_keep_their_defines(self):
        cases = (
            ("lab-ota-v1", ["DTT_MIGRATION_LAB_INSECURE_HTTP"], "4MB"),
            ("migration-lab", ["DTT_MIGRATION_LAB_INSECURE_HTTP"], "16MB"),
            ("provision-development", ["PROVISION", "VERSIONDEV"], "16MB"),
            ("development", ["VERSIONDEV", "BYPASS_EEPROM"], "4MB"),
        )
        for profile, defines, flash in cases:
            with self.subTest(profile=profile):
                run_guard(Environment(PIOENV=profile, defines=defines, flash=flash))

    def test_published_production_build_requires_the_credential(self):
        for profile in ("production-v1", "production-v2", "production"):
            env = Environment(PIOENV=profile, defines=[],
                              options={"custom_rad_public_key": "environment"})
            environment = {"FIRMWARE_RELEASE_BUILD": "1", "RAD_PUBLIC_KEY": ""}
            with self.subTest(profile=profile), mock.patch.dict(os.environ, environment), \
                    self.assertRaisesRegex(ValueError, "RAD_PUBLIC_KEY"):
                run_guard(env)

    def test_unpublished_and_staging_builds_keep_the_placeholder_warning(self):
        cases = (("production-v1", {}), ("production-v2", {}),
                 ("staging-v1", {"FIRMWARE_RELEASE_BUILD": "1"}),
                 ("staging-v2", {"FIRMWARE_RELEASE_BUILD": "1"}))
        for profile, extra in cases:
            env = Environment(PIOENV=profile, defines=[],
                              options={"custom_rad_public_key": "environment"})
            environment = {"RAD_PUBLIC_KEY": "", "FIRMWARE_RELEASE_BUILD": "", **extra}
            with self.subTest(profile=profile), mock.patch.dict(os.environ, environment):
                self.assertIn("DEV_KEY_123", run_guard(env))

    def test_production_provisioning_always_requires_the_credential(self):
        for profile in ("provision", "provision-repair"):
            env = Environment(PIOENV=profile, defines=["PROVISION"], flash="16MB",
                              options={"custom_rad_public_key": "environment"})
            with self.subTest(profile=profile), \
                    mock.patch.dict(os.environ, {"RAD_PUBLIC_KEY": "", "FIRMWARE_RELEASE_BUILD": ""}), \
                    self.assertRaisesRegex(ValueError, "RAD_PUBLIC_KEY"):
                run_guard(env)
        env = Environment(PIOENV="provision-staging", defines=["PROVISION"], flash="16MB",
                          options={"custom_rad_public_key": "environment"})
        with mock.patch.dict(os.environ, {"RAD_PUBLIC_KEY": ""}):
            self.assertIn("DEV_KEY_123", run_guard(env))

    def test_elf_post_action_requires_the_web_server_boundary_check(self):
        with tempfile.TemporaryDirectory(prefix="dtt-build-hook-") as directory:
            env = Environment(PIOENV="production-v1", defines=[], build_dir=directory)
            run_guard(env)
            dhcp = "".join(
                f" .text.{name} 0x400d0000 0x10 src/services/dhcp_server_patch.c.o\n"
                for name in ("handle_dhcp", "dhcps_start", "dhcps_stop"))
            parser = (" .text._ZN9WebServer13_parseRequestER10WiFiClient\n"
                      "                0x400d1000 0x9b6 lib5f9/libWebServer.a(Parsing.cpp.o)\n")
            check = (" .text.webserver_multipart_boundary_valid\n"
                     "                0x400d2000 0x10 lib5f9/libWebServer.a(Parsing.cpp.o)\n")
            link_map = Path(directory) / "firmware.map"
            link_map.write_text("Linker script and memory map\n" + dhcp + parser)
            with self.assertRaisesRegex(ValueError, "boundary check"):
                env["post_actions"][0][1]([], [], env)
            link_map.write_text("Linker script and memory map\n" + dhcp + parser + check)
            env["post_actions"][0][1]([], [], env)

if __name__ == "__main__":
    unittest.main()
