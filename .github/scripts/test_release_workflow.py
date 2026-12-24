import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from release_workflow import branch_configuration, main, tag_action

PUBLISH_WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "publish_firmware.yml"
VERSION_ALLOCATOR = Path(__file__).with_name("allocate_version.sh")
FIRMWARE_ROOT = Path(__file__).resolve().parents[2] / "software" / "firmware"


class ReleaseWorkflowTests(unittest.TestCase):
    def test_branch_configuration_maps_tracks_and_projects(self):
        self.assertEqual(
            branch_configuration("main")["PIO_ENV_V1"], "production-v1"
        )
        self.assertEqual(
            branch_configuration("main")["PIO_ENV_V2"], "production-v2"
        )
        self.assertEqual(
            branch_configuration("staging")["PIO_ENV_V1"], "staging-v1"
        )
        self.assertEqual(
            branch_configuration("staging")["PIO_ENV_V2"], "staging-v2"
        )
        self.assertEqual(
            branch_configuration("main")["PIO_ENV_MIGRATION"],
            "migration-production",
        )
        self.assertEqual(
            branch_configuration("staging")["PIO_ENV_MIGRATION"],
            "migration-staging",
        )
        self.assertNotEqual(
            branch_configuration("main")["STORAGE_PROJECT_REF"],
            branch_configuration("staging")["STORAGE_PROJECT_REF"],
        )
        self.assertEqual(
            branch_configuration("main")["FIRMWARE_CONTROL_PLANE_BASE_URL"],
            "https://dashboard.researchanddesire.com",
        )
        self.assertEqual(
            branch_configuration("staging")["FIRMWARE_CONTROL_PLANE_BASE_URL"],
            "https://staging.researchanddesire.com",
        )
        with self.assertRaises(ValueError):
            branch_configuration("feature")

    def test_tag_action_is_idempotent_and_fails_on_collision(self):
        sha = "a" * 40
        self.assertEqual(tag_action("", sha), "create")
        self.assertEqual(tag_action(sha, sha), "exists")
        with self.assertRaisesRegex(ValueError, "different commit"):
            tag_action("b" * 40, sha)

    def test_configure_writes_github_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / "env"
            with patch.dict("os.environ", {"GITHUB_ENV": str(env_file)}), patch(
                "sys.argv", ["release_workflow.py", "configure", "--branch", "staging"]
            ):
                self.assertEqual(main(), 0)
            written = env_file.read_text().splitlines()
            self.assertIn("TRACK=staging", written)
            self.assertIn("FIRMWARE_RELEASE_BUILD=1", written)

    @unittest.skipUnless(PUBLISH_WORKFLOW.exists(), "publish workflow is not installed")
    def test_versions_come_from_the_production_dashboard_on_main_only(self):
        # The allocator needs no track: it refuses every branch but main and
        # names the control plane itself.
        self.assertIn(
            "bash .github/scripts/allocate_version.sh", PUBLISH_WORKFLOW.read_text()
        )
        allocator = VERSION_ALLOCATOR.read_text()
        self.assertIn('if [[ "$GITHUB_REF_NAME" != main ]]', allocator)
        self.assertIn(
            '"https://dashboard.researchanddesire.com/api/internal/firmware/v1/versions/next"',
            allocator,
        )

    @unittest.skipUnless(PUBLISH_WORKFLOW.exists(), "publish workflow is not installed")
    def test_publish_marks_release_builds_before_building(self):
        workflow = PUBLISH_WORKFLOW.read_text()
        self.assertIn("release_workflow.py configure", workflow)
        self.assertLess(
            workflow.index("- name: Select track and build environment"),
            workflow.index('pio run -e "$PIO_ENV_V1"'),
        )

    @unittest.skipUnless(PUBLISH_WORKFLOW.exists(), "publish workflow is not installed")
    def test_the_track_is_selected_before_the_first_release_is_published(self):
        # A job of its own publishes, so it configures the control plane again.
        workflow = PUBLISH_WORKFLOW.read_text()
        job = workflow[workflow.index("\n  publish:\n") :]
        self.assertLess(
            job.index("release_workflow.py configure"),
            job.index("python .github/scripts/publish_immutable_firmware.py"),
        )

    def test_insecure_lab_transport_is_isolated_from_release_environments(self):
        configuration = (FIRMWARE_ROOT / "platformio.ini").read_text().splitlines()
        sections_with_lab_transport = set()
        section = ""
        for line in configuration:
            stripped = line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                section = stripped
            if "DTT_MIGRATION_LAB_INSECURE_HTTP" in stripped:
                sections_with_lab_transport.add(section)
        self.assertEqual(
            sections_with_lab_transport,
            {"[lab_ota_application]", "[env:migration-lab]"},
        )


if __name__ == "__main__":
    unittest.main()
