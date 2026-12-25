import argparse
import contextlib
import hashlib
import io
import json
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


class StandInDashboard:
    """Keeps what it is sent, like the control plane and its file storage.

    From call number `down_from` on it can't be reached. With `lost="answer"`
    that first call still takes effect, but its answer never arrives.
    """

    def __init__(self):
        self.files = {}
        self.sent = []
        self.release = None
        self.lifecycle = None
        self.validations = {}
        self.reach()

    def reach(self, down_from=None, back_at=None, lost="request"):
        self.calls = 0
        self.down_from = down_from
        self.back_at = back_at
        self.lost = lost

    def answer(self, action):
        self.calls += 1
        down = (
            self.down_from is not None
            and self.calls >= self.down_from
            and (self.back_at is None or self.calls < self.back_at)
        )
        if down and not (self.lost == "answer" and self.calls == self.down_from):
            raise OSError("connection lost")
        result = action()
        if down:
            raise OSError("connection lost")
        return result

    def request_json(self, url, _token, payload):
        action = {
            "uploads": self.uploads,
            "releases": self.releases,
            "validations": self.validation,
        }[url.rsplit("/", 1)[1]]
        return self.answer(lambda: action(payload))

    def upload_file(self, url, content, _content_type):
        def store():
            name = url.rsplit("/", 1)[1]
            self.sent.append(name)
            self.files[name] = content

        self.answer(store)

    def verify_public_object(self, url, sha256, size_bytes):
        def read():
            content = self.files[url.rsplit("/", 1)[1]]
            if (hashlib.sha256(content).hexdigest(), len(content)) != (
                sha256,
                size_bytes,
            ):
                raise RuntimeError(f"SHA-256 mismatch for {url}")
            return content

        return self.answer(read)

    def uploads(self, payload):
        uploads = []
        for artifact in payload["artifacts"]:
            name = artifact["filename"]
            stored = self.files.get(name)
            described = artifact
            if stored is not None:
                described = {
                    "sha256": hashlib.sha256(stored).hexdigest(),
                    "sizeBytes": len(stored),
                }
                signed_anew = name == "provenance.json" and "provenance" in payload
                if described["sha256"] != artifact["sha256"] and not signed_anew:
                    raise publisher.ControlPlaneHttpError(409, "Immutable object")
            uploads.append(
                {
                    "filename": name,
                    "sha256": described["sha256"],
                    "sizeBytes": described["sizeBytes"],
                    "objectPath": f"releases/1.2.3/abcdef0/{name}",
                    "publicUrl": f"https://public.invalid/{name}",
                    "signedUrl": None
                    if stored is not None
                    else f"https://upload.invalid/{name}",
                    "alreadyExists": stored is not None,
                }
            )
        return {"objectPrefix": "releases/1.2.3/abcdef0", "uploads": uploads}

    def releases(self, payload):
        if self.release is None:
            self.release = payload
            self.lifecycle = "validating"
        elif self.release != payload:
            raise publisher.ControlPlaneHttpError(409, "Immutable release conflict")
        return {"releaseId": "release-id", "lifecycle": self.lifecycle}

    def validation(self, payload):
        self.validations[payload["layer"]] = payload["status"]
        if payload["status"] == "failed":
            self.lifecycle = "failed"
        return {}


class RepeatedReleaseTests(unittest.TestCase):
    """A publish job that broke off can be started again.

    One job publishes the V1 release, the V2 release and the migration bridge,
    so a second attempt also meets releases that are already complete.
    """

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        version_file = self.root / "Version.h"
        version_file.write_text('#define VERSION "1.2.3"\n', encoding="utf-8")
        artifacts = []
        for role, filename, order, installable in (
            ("partitions", "partitions.bin", 1, False),
            ("application", "firmware.bin", 2, True),
            ("bootloader", "bootloader.bin", 3, False),
            ("web-installer", "web-installer.bin", 4, False),
        ):
            path = self.root / filename
            path.write_bytes(filename.encode())
            artifacts.append(Artifact(role, path, order, installable))
        self.args = argparse.Namespace(
            device_type="dtt",
            hardware_variant="v2",
            track="main",
            build_sha="abcdef0",
            version_file=version_file,
            kind="firmware",
            min_flash_size_bytes=16777216,
            partition_layout=None,
            artifact=artifacts,
        )
        self.attempts = 0

    def publish(self, dashboard):
        self.attempts += 1

        def create_provenance(*arguments):
            path, order = arguments[-2:]
            token = f"token.of.attempt-{self.attempts}"
            path.write_bytes(publisher.json_bytes({"provenance": token}))
            return Artifact("provenance", path, order, False), token

        with (
            mock.patch.dict(
                os.environ,
                {
                    "FIRMWARE_PUBLISH_TOKEN": "test-token",
                    "RUNNER_TEMP": str(self.root / f"runner-{self.attempts}"),
                },
                clear=True,
            ),
            mock.patch.multiple(
                publisher,
                request_json=dashboard.request_json,
                upload_file=dashboard.upload_file,
                verify_public_object=dashboard.verify_public_object,
                create_provenance=create_provenance,
            ),
        ):
            return publisher.publish(self.args)

    def assert_complete(self, dashboard, whole):
        """Every file was sent once, and the release names what is stored."""
        self.assertEqual(sorted(dashboard.sent), sorted(whole.files))
        self.assertEqual(
            dashboard.validations,
            {"build": "success", "unit": "success", "integration": "success"},
        )
        stored = json.loads(dashboard.files["provenance.json"])
        self.assertEqual(dashboard.release["provenance"], stored["provenance"])
        for artifact in dashboard.release["artifacts"]:
            content = dashboard.files[artifact["objectPath"].split("/")[-1]]
            self.assertEqual(
                (artifact["sha256"], artifact["sizeBytes"]),
                (hashlib.sha256(content).hexdigest(), len(content)),
            )

    def test_a_release_that_broke_off_can_be_published_again(self):
        whole = StandInDashboard()
        self.publish(whole)
        # 1 upload request, 7 files sent and checked, the release, 3 results.
        self.assertEqual(whole.calls, 19)
        for lost in ("request", "answer"):
            for down_from in range(1, whole.calls + 1):
                with self.subTest(lost=lost, down_from=down_from):
                    dashboard = StandInDashboard()
                    dashboard.reach(down_from=down_from, lost=lost)
                    with self.assertRaises(OSError):
                        self.publish(dashboard)
                    dashboard.reach()
                    self.assertEqual(self.publish(dashboard), "release-id")
                    self.assert_complete(dashboard, whole)

    def test_a_complete_release_can_be_published_again(self):
        """The first of the three, when a later one broke off."""
        dashboard = StandInDashboard()
        self.publish(dashboard)
        release, files = dashboard.release, dict(dashboard.files)
        dashboard.lifecycle = "active"
        self.assertEqual(self.publish(dashboard), "release-id")
        self.assertEqual(dashboard.release, release)
        self.assertEqual(dashboard.files, files)
        self.assert_complete(dashboard, dashboard)

    def test_a_release_marked_as_failed_is_not_published_again(self):
        """The dashboard never offers it, so the job must not end green."""
        dashboard = StandInDashboard()
        dashboard.reach(down_from=18, back_at=19)
        with self.assertRaises(OSError):
            self.publish(dashboard)
        self.assertEqual(dashboard.lifecycle, "failed")
        dashboard.reach()
        with self.assertRaisesRegex(RuntimeError, "under a new version"):
            self.publish(dashboard)

    def test_a_stored_image_is_checked_against_the_built_one(self):
        """Only the provenance may differ from the file of this attempt."""
        application = self.args.artifact[1]
        other = b"another image"
        upload = {
            "filename": application.filename,
            "sha256": hashlib.sha256(other).hexdigest(),
            "sizeBytes": len(other),
            "publicUrl": f"https://public.invalid/{application.filename}",
            "signedUrl": None,
            "alreadyExists": True,
        }
        dashboard = StandInDashboard()
        dashboard.files[application.filename] = other
        with (
            mock.patch.object(
                publisher, "verify_public_object", dashboard.verify_public_object
            ),
            self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"),
        ):
            publisher.store_artifacts({"uploads": [upload]}, [application])


class ValidationLogLinkTests(unittest.TestCase):
    """The links come from the job that runs the build tools."""

    def test_only_links_into_this_run_are_reported(self):
        run = "https://github.com/researchanddesire/dtt/actions/runs/42/job/7"
        links = {
            "build": f"{run}#step:9:1",
            "unit": "https://example.com/researchanddesire/dtt/actions/runs/42/job/7",
            "integration": "https://github.com/researchanddesire/dtt/actions/runs/41/job/7",
        }
        args = argparse.Namespace(device_type="dtt", build_sha="abcdef1")
        environment = {
            "GITHUB_REPOSITORY": "researchanddesire/dtt",
            "GITHUB_RUN_ID": "42",
            "GITHUB_RUN_ATTEMPT": "1",
            "FIRMWARE_VALIDATION_LOG_LINKS": json.dumps(links),
        }
        fallback = "https://github.com/researchanddesire/dtt/actions/runs/42/attempts/1"
        with mock.patch.dict(os.environ, environment):
            self.assertEqual(
                publisher.validation_payload("r", "build", "success", args)["workflowRunUrl"],
                links["build"],
            )
            for layer in ("unit", "integration"):
                self.assertEqual(
                    publisher.validation_payload("r", layer, "success", args)["workflowRunUrl"],
                    fallback,
                )
        for value in ("not json", "[]", ""):
            with mock.patch.dict(
                os.environ, {**environment, "FIRMWARE_VALIDATION_LOG_LINKS": value}
            ):
                self.assertEqual(
                    publisher.validation_payload("r", "build", "success", args)["workflowRunUrl"],
                    fallback,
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
            self.assertEqual(payload["provenance"], "test.token.value")
            upload_file.assert_not_called()


if __name__ == "__main__":
    unittest.main()
