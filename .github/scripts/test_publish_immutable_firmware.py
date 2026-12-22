import argparse
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import publish_immutable_firmware as publisher
from publish_immutable_firmware import (
    Artifact,
    ControlPlaneHttpError,
    complete_release_artifacts,
    compatibility_rules,
    control_plane_urls,
    is_missing_required_provenance_role,
    parse_artifact,
    positive_int,
    read_version,
    validate_artifacts,
    validate_release_artifacts,
)


class PublisherTests(unittest.TestCase):
    def test_dtt_hardware_variants_are_explicit(self):
        parser = argparse.ArgumentParser()
        parser.add_argument("--hardware-variant", required=True, choices=("v1", "v2"))
        self.assertEqual(
            parser.parse_args(["--hardware-variant", "v1"]).hardware_variant,
            "v1",
        )
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(
            SystemExit
        ):
            parser.parse_args(["--hardware-variant", "default"])

    def test_reads_numeric_semantic_version(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Version.h"
            path.write_text('#define VERSION "1.2.3"\n')
            self.assertEqual(read_version(path), "1.2.3")

    def test_rejects_missing_artifact(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_artifact("application:missing.bin:1:true")

    def test_parses_installable_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "firmware.bin"
            path.write_bytes(b"firmware")
            artifact = parse_artifact(f"application:{path}:2:true")
            self.assertTrue(artifact.installable)
            self.assertEqual(artifact.install_order, 2)
            self.assertEqual(artifact.sha256, "c3bf47ea1f4a4a605470313cacb3a44f4a461f68c6faeab07e737610cb5ac835")

    def test_preserves_windows_drive_and_space_in_artifact_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "firmware.bin"
            path.write_bytes(b"firmware")
            windows_path = r"C:\local builds\firmware.bin"
            with mock.patch("publish_immutable_firmware.Path", return_value=path) as parse_path:
                artifact = parse_artifact(f"application:{windows_path}:2:true")
            parse_path.assert_called_once_with(windows_path)
            self.assertEqual(artifact.install_order, 2)
            self.assertTrue(artifact.installable)

    def test_rejects_non_numeric_artifact_install_order(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_artifact("application:firmware.bin:invalid:true")

    def test_adds_physical_flash_compatibility_rule(self):
        self.assertEqual(
            compatibility_rules(positive_int("16777216")),
            [{"minFlashSizeBytes": 16_777_216}],
        )
        self.assertEqual(compatibility_rules(None), [])
        self.assertEqual(
            compatibility_rules(positive_int("16777216"), "legacy-v1"),
            [
                {
                    "minFlashSizeBytes": 16_777_216,
                    "partitionLayout": "legacy-v1",
                }
            ],
        )

    def test_rejects_non_positive_flash_size(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            positive_int("0")

    def test_accepts_filesystem_before_application(self):
        artifacts = [
            Artifact("filesystem", Path("filesystem.bin"), 1, True),
            Artifact("application", Path("firmware.bin"), 2, True),
            Artifact("partitions", Path("partitions.bin"), 0, False),
        ]
        self.assertEqual(
            [artifact.role for artifact in validate_artifacts(artifacts)],
            ["filesystem", "application"],
        )

    def test_rejects_duplicate_installable_roles(self):
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            validate_artifacts(
                [
                    Artifact("application", Path("first.bin"), 1, True),
                    Artifact("application", Path("second.bin"), 2, True),
                ]
            )
        with self.assertRaisesRegex(RuntimeError, "at most one"):
            validate_artifacts(
                [
                    Artifact("filesystem", Path("first-spiffs.bin"), 0, True),
                    Artifact("filesystem", Path("second-spiffs.bin"), 1, True),
                    Artifact("application", Path("firmware.bin"), 2, True),
                ]
            )

    def test_rejects_filesystem_after_application(self):
        with self.assertRaisesRegex(RuntimeError, "before application"):
            validate_artifacts(
                [
                    Artifact("application", Path("firmware.bin"), 1, True),
                    Artifact("filesystem", Path("filesystem.bin"), 2, True),
                ]
            )

    def test_rejects_out_of_range_install_order(self):
        with self.assertRaisesRegex(RuntimeError, "between 0 and 7"):
            validate_artifacts(
                [Artifact("application", Path("firmware.bin"), 8, True)]
            )

    def test_firmware_requires_one_non_installable_web_installer(self):
        application = Artifact("application", Path("firmware.bin"), 2, True)
        web_installer = Artifact(
            "web-installer", Path("web-installer.bin"), 4, False
        )
        validate_release_artifacts("firmware", [application, web_installer])
        with self.assertRaisesRegex(RuntimeError, "exactly one"):
            validate_release_artifacts("firmware", [application])

    def test_migration_forbids_web_installer(self):
        with self.assertRaisesRegex(RuntimeError, "must not include"):
            validate_release_artifacts(
                "migration",
                [
                    Artifact("application", Path("firmware.bin"), 2, True),
                    Artifact(
                        "web-installer", Path("web-installer.bin"), 4, False
                    ),
                ],
            )

    def test_release_includes_manifest_and_provenance(self):
        application = Artifact("application", Path("firmware.bin"), 2, True)
        manifest = Artifact("manifest", Path("manifest.json"), 5, False)
        provenance = Artifact("provenance", Path("provenance.json"), 7, False)
        self.assertEqual(
            [
                artifact.role
                for artifact in complete_release_artifacts(
                    [application], manifest, provenance
                )
            ],
            ["application", "manifest", "provenance"],
        )

    def test_outdated_production_schema_is_detected_without_fallback(self):
        old_schema = ControlPlaneHttpError(
            400,
            '{"issues":[{"code":"invalid_value","values":'
            '["application","manifest","release"],"path":'
            '["artifacts",6,"role"]}]}',
        )
        self.assertTrue(
            is_missing_required_provenance_role("main", old_schema)
        )
        self.assertFalse(
            is_missing_required_provenance_role("staging", old_schema)
        )
        self.assertFalse(
            is_missing_required_provenance_role(
                "main",
                ControlPlaneHttpError(
                    400,
                    '{"issues":[{"code":"invalid_value","values":'
                    '["application","provenance"],"path":'
                    '["artifacts",6,"role"]}]}',
                ),
            )
        )

    def test_control_plane_hosts_are_fixed(self):
        with mock.patch.dict(
            os.environ,
            {
                "FIRMWARE_CONTROL_PLANE_BASE_URL": "https://elsewhere.test",
                "FIRMWARE_UPLOAD_BASE_URL": "https://elsewhere.test",
            },
        ):
            self.assertEqual(
                control_plane_urls("main"),
                (
                    "https://dashboard.researchanddesire.com",
                    "https://dashboard.researchanddesire.com",
                ),
            )
            self.assertEqual(
                control_plane_urls("staging"),
                (
                    "https://staging.researchanddesire.com",
                    "https://staging.researchanddesire.com",
                ),
            )
        with self.assertRaises(RuntimeError):
            control_plane_urls("development")

    def test_publish_fails_when_the_control_plane_refuses_provenance(self):
        """A release is never published without its signed provenance."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            version_file = root / "Version.h"
            version_file.write_text('#define VERSION "1.2.3"\n', encoding="utf-8")
            artifacts = []
            for role, filename, order, installable in (
                ("application", "firmware.bin", 2, True),
                ("web-installer", "web-installer.bin", 4, False),
            ):
                path = root / filename
                path.write_bytes(filename.encode())
                artifacts.append(
                    parse_artifact(f"{role}:{path}:{order}:{str(installable).lower()}")
                )
            requests = []

            def create_provenance(_args, _version, _manifest, _application, path, order):
                path.write_text('{"provenance":"test.token.value"}\n')
                return Artifact("provenance", path, order, False), "test.token.value"

            def request_json(url, _token, payload):
                requests.append((url, payload))
                raise ControlPlaneHttpError(
                    400,
                    '{"issues":[{"code":"invalid_value","values":'
                    '["application","manifest","release"],"path":'
                    '["artifacts",6,"role"]}]}',
                )

            args = argparse.Namespace(
                device_type="dtt",
                hardware_variant="v1",
                track="main",
                build_sha="abcdef1",
                version_file=version_file,
                kind="firmware",
                min_flash_size_bytes=None,
                partition_layout=None,
                artifact=artifacts,
            )
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "FIRMWARE_PUBLISH_TOKEN": "test-token",
                        "FIRMWARE_CONTROL_PLANE_BASE_URL": "https://elsewhere.test",
                        "RUNNER_TEMP": str(root / "runner"),
                    },
                ),
                mock.patch.object(publisher, "request_json", side_effect=request_json),
                mock.patch.object(publisher, "upload_file") as upload_file,
                mock.patch.object(
                    publisher, "create_provenance", side_effect=create_provenance
                ),
            ):
                with self.assertRaises(RuntimeError):
                    publisher.publish(args)

            self.assertEqual(len(requests), 1)
            url, payload = requests[0]
            self.assertEqual(
                url,
                "https://dashboard.researchanddesire.com/api/internal/firmware/v1/uploads",
            )
            self.assertIn("provenance", {item["role"] for item in payload["artifacts"]})
            upload_file.assert_not_called()

if __name__ == "__main__":
    unittest.main()
