"""Workflow secrets stay scoped and every action stays pinned.

RAD_VERSION_CONTROL_PRIVATE_KEY mints tokens that push past branch rules, so
only jobs that run from main and declare an environment holding it may read
it, and every token they mint asks for named permissions only. Release
secrets reach only the steps that use them and never a job that installs
packages or runs a build, and workflow inputs reach shell scripts only through
environment variables.
"""

import re
import subprocess
import unittest
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / "workflows"
APP_KEY = "secrets.RAD_VERSION_CONTROL_PRIVATE_KEY"
# version-control: main only (sync, hub notification and docs sync).
# firmware-production: main only (version bump and candidate publish).
APP_KEY_ENVIRONMENTS = {"version-control", "firmware-production"}
MAIN_ONLY = "github.ref == 'refs/heads/main'"
PINNED = re.compile(r"uses: [\w.-]+/[\w./-]+@[0-9a-f]{40}(\s|$)")
# The dashboard API credential is the only secret a release build may embed.
BUILD_SECRETS = {"secrets.RAD_PUBLIC_KEY"}
# The list every workflow installs PlatformIO from: each package, PlatformIO's
# own dependencies included, by exact version and hash.
REQUIREMENTS = WORKFLOWS.parent / "requirements"
PLATFORMIO_LIST = ".github/requirements/platformio.txt"
HASHED_INSTALL = re.compile(
    r"python -m pip install --require-hashes --only-binary :all: -r (\.\./\.\./)?" + re.escape(PLATFORMIO_LIST)
)
RUNS_PLATFORMIO = re.compile(r"\bpio (run|test|check|pkg)\b|dtt_emu\.py build")
# Fetches and runs code of others: package managers, and PlatformIO, which loads
# toolchains and libraries and runs their build scripts.
INSTALLS = re.compile(r"pip install|" + RUNS_PLATFORMIO.pattern + r"|\b(npm|pnpm|npx) |apt-get install")


def workflows() -> list[Path]:
    return sorted(WORKFLOWS.glob("*.yml"))


def jobs(text: str) -> dict[str, str]:
    body = text.split("\njobs:\n", 1)[1]
    parts = re.split(r"^  ([A-Za-z0-9_-]+):[ \t]*$", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2]))


def environment(job: str) -> str | None:
    match = re.search(
        r"^    environment:[ \t]*(\S.*)?$\n?((?:^      .*\n?)*)", job, flags=re.MULTILINE
    )
    if not match:
        return None
    if match.group(1):
        return match.group(1).strip()
    name = re.search(r"^      name:\s*(\S+)\s*$", match.group(2), flags=re.MULTILINE)
    return name.group(1) if name else None


def job_condition(job: str) -> str:
    match = re.search(r"^    if:\s*(.+)$", job, flags=re.MULTILINE)
    return match.group(1) if match else ""


def steps(job: str) -> list[str]:
    return re.split(r"^      - ", job, flags=re.MULTILINE)[1:]


def steps_using(job: str, action: str) -> list[str]:
    return [step for step in steps(job) if f"uses: {action}@" in step]


def job_header(job: str) -> str:
    return re.split(r"^    steps:", job, flags=re.MULTILINE)[0]


def top_level_env(text: str) -> str:
    match = re.search(r"^env:\n((?:^  .*\n?)*)", text, flags=re.MULTILINE)
    return match.group(1) if match else ""


def triggers(text: str) -> str:
    return text.split("\non:\n", 1)[1].split("\n\n", 1)[0]


def run_blocks(text: str) -> list[tuple[int, str]]:
    """Every run: script with the line it starts on."""
    lines = text.splitlines()
    blocks, index = [], 0
    while index < len(lines):
        match = re.match(r"^(\s*)(?:- )?run:\s*(.*)$", lines[index])
        if not match:
            index += 1
            continue
        indent, block, end = len(match.group(1)), [match.group(2)], index + 1
        if match.group(2) in ("", "|", "|-", ">", ">-"):
            while end < len(lines) and (
                not lines[end].strip()
                or len(lines[end]) - len(lines[end].lstrip()) > indent
            ):
                block.append(lines[end])
                end += 1
        blocks.append((index + 1, "\n".join(block)))
        index = end
    return blocks


def scripts(text: str) -> list[str]:
    """The run: scripts of a job or step, each on one line."""
    return [" ".join(block.lstrip(">|-").replace("\\\n", " ").split()) for _, block in run_blocks(text)]


def secrets_read(text: str) -> set[str]:
    return set(re.findall(r"\bsecrets\.[A-Z0-9_]+", text))


def installs_packages(job: str) -> bool:
    return any(INSTALLS.search(script) for script in scripts(job))


def step_name(step: str) -> str:
    match = re.match(r"name:[ \t]*(.+)", step)
    return match.group(1).strip() if match else step.splitlines()[0]


class VersionControlKeyTests(unittest.TestCase):
    def app_key_jobs(self):
        found = []
        for workflow in workflows():
            text = workflow.read_text()
            for name, job in jobs(text).items():
                if APP_KEY in job:
                    found.append((workflow.name, name, job, text))
        return found

    def test_the_key_is_used_where_expected(self):
        self.assertEqual(
            sorted((workflow, name) for workflow, name, _, _ in self.app_key_jobs()),
            [
                ("hotfix-sync.yml", "sync"),
                ("publish_firmware.yml", "version"),
                ("sync-user-docs.yml", "sync"),
                ("trigger-assembly-docs.yml", "notify"),
            ],
        )

    def test_only_main_jobs_in_a_protected_environment_read_the_key(self):
        for workflow, name, job, _ in self.app_key_jobs():
            with self.subTest(workflow=workflow, job=name):
                self.assertIn(environment(job), APP_KEY_ENVIRONMENTS)
                self.assertIn(MAIN_ONLY, job_condition(job))

    def test_pull_request_workflows_never_read_the_key(self):
        for workflow in workflows():
            text = workflow.read_text()
            with self.subTest(workflow=workflow.name):
                if "pull_request" in triggers(text):
                    self.assertNotIn(APP_KEY, text)

    def test_app_tokens_are_pinned_and_ask_for_named_permissions(self):
        for workflow, name, job, _ in self.app_key_jobs():
            token_steps = steps_using(job, "actions/create-github-app-token")
            with self.subTest(workflow=workflow, job=name):
                self.assertEqual(len(token_steps), 1)
                step = token_steps[0]
                self.assertRegex(step, PINNED)
                self.assertRegex(step, r"\n\s+permission-[a-z-]+: (read|write)\n")

    def test_the_hub_and_docs_tokens_ask_for_contents_only(self):
        for workflow, name in (("trigger-assembly-docs.yml", "notify"), ("sync-user-docs.yml", "sync")):
            job = jobs((WORKFLOWS / workflow).read_text())[name]
            step = steps_using(job, "actions/create-github-app-token")[0]
            with self.subTest(workflow=workflow):
                self.assertEqual(
                    re.findall(r"permission-([a-z-]+): (read|write)", step),
                    [("contents", "write")],
                )

    def test_the_docs_sync_keeps_no_credentials_on_disk(self):
        job = jobs((WORKFLOWS / "sync-user-docs.yml").read_text())["sync"]
        checkout = steps_using(job, "actions/checkout")[0]
        self.assertIn("persist-credentials: false", checkout)
        # The token is minted after the sync script has run.
        names = [step.splitlines()[0] for step in steps(job)]
        script = next(i for i, line in enumerate(names) if "sync_user_docs.py" in line)
        token = next(i for i, line in enumerate(names) if "Generate version-control token" in line)
        self.assertLess(script, token)

    def test_fix_branches_count_only_from_this_repository(self):
        policy = (WORKFLOWS / "pr-target-policy.yml").read_text()
        fix_rule = next(line for line in policy.splitlines() if "fix/.+" in line)
        self.assertIn('"$HEAD_REPOSITORY" == "$BASE_REPOSITORY"', fix_rule)


class PinningTests(unittest.TestCase):
    def test_every_action_is_pinned_to_a_commit(self):
        for workflow in workflows():
            for number, line in enumerate(workflow.read_text().splitlines(), 1):
                if re.match(r"^\s*(- )?uses:", line):
                    with self.subTest(workflow=workflow.name, line=number):
                        self.assertRegex(line.strip().removeprefix("- "), PINNED)

    def test_the_supabase_cli_is_pinned_to_an_exact_version(self):
        for workflow in workflows():
            text = workflow.read_text()
            with self.subTest(workflow=workflow.name):
                for version in re.findall(r"supabase/setup-cli@.*\n(?:\s+#.*\n)*\s+with:\n(?:\s+#.*\n)*\s+version:\s*(\S+)", text):
                    self.assertRegex(version, r"^\d+\.\d+\.\d+$")

    def test_every_platformio_package_has_an_exact_version_and_a_hash(self):
        wanted = re.findall(r"^platformio==\S+$", (REQUIREMENTS / "platformio.in").read_text(), flags=re.MULTILINE)
        self.assertEqual(len(wanted), 1)
        packages = re.split(r"^(?=[A-Za-z0-9])", (REQUIREMENTS / "platformio.txt").read_text(), flags=re.MULTILINE)[1:]
        self.assertIn(wanted[0], [package.split(" ", 1)[0] for package in packages])
        for package in packages:
            with self.subTest(package=package.split(" ", 1)[0]):
                self.assertRegex(package, r"^[A-Za-z0-9_.-]+==[^\s;]+ ")
                self.assertRegex(package, r"--hash=sha256:[0-9a-f]{64}")

    def test_every_job_installs_platformio_from_the_one_list(self):
        installing = 0
        for workflow in workflows():
            for name, job in jobs(workflow.read_text()).items():
                lines = scripts(job)
                installed = [n for n, line in enumerate(lines) if PLATFORMIO_LIST in line]
                used = [n for n, line in enumerate(lines) if RUNS_PLATFORMIO.search(line)]
                with self.subTest(workflow=workflow.name, job=name):
                    self.assertNotRegex(" ".join(lines), r"platformio==")
                    for n in installed:
                        self.assertRegex(lines[n], HASHED_INSTALL)
                    if used:
                        self.assertTrue(installed)
                        self.assertLess(installed[0], used[0])
                installing += len(installed)
        self.assertGreaterEqual(installing, 6)

    def test_a_changed_build_tool_is_built_and_run_on_the_rig(self):
        text = (WORKFLOWS / "pr-firmware.yml").read_text()
        paths = re.compile(re.search(r"^  VALIDATION_PATHS: '(.+)'$", text, flags=re.MULTILINE).group(1))
        self.assertTrue((REQUIREMENTS / "platformio.txt").is_file())
        self.assertRegex(PLATFORMIO_LIST, paths)


class SecretScopeTests(unittest.TestCase):
    def test_no_workflow_or_job_holds_a_secret_for_all_its_steps(self):
        for workflow in workflows():
            text = workflow.read_text()
            with self.subTest(workflow=workflow.name):
                self.assertFalse(secrets_read(top_level_env(text)))
            for name, job in jobs(text).items():
                with self.subTest(workflow=workflow.name, job=name):
                    self.assertFalse(secrets_read(job_header(job)))

    def test_jobs_that_install_packages_hold_only_the_build_credential(self):
        for workflow in workflows():
            for name, job in jobs(workflow.read_text()).items():
                if not installs_packages(job):
                    continue
                with self.subTest(workflow=workflow.name, job=name):
                    self.assertLessEqual(secrets_read(job), BUILD_SECRETS)
                    self.assertNotIn("steps.version_token", job)
                    # A protected environment only where the credential is read.
                    self.assertEqual(environment(job) is not None, bool(secrets_read(job)))
                for step in steps(job):
                    if secrets_read(step):
                        with self.subTest(workflow=workflow.name, job=name, step=step_name(step)):
                            self.assertRegex(step, r"\bpio run\b")

    def test_the_signing_key_reaches_only_the_publisher(self):
        for workflow in workflows():
            for name, job in jobs(workflow.read_text()).items():
                for step in steps(job):
                    if "FIRMWARE_PROVENANCE_SIGNING_KEY_PEM" in step:
                        with self.subTest(workflow=workflow.name, job=name, step=step_name(step)):
                            self.assertIn("publish_immutable_firmware.py", step)

    def test_scripts_read_inputs_only_through_the_environment(self):
        for workflow in workflows():
            for line, block in run_blocks(workflow.read_text()):
                with self.subTest(workflow=workflow.name, line=line):
                    self.assertNotIn("${{", block)

    def test_release_inputs_are_validated_before_use(self):
        expectations = {
            "release_alpha.yml": ["$RELEASE_ID\" =~ ^[0-9a-fA-F]{8}-"],
            "release_production.yml": ["$RELEASE_ID\" =~ ^[0-9a-fA-F]{8}-"],
            "finalize_release.yml": [
                "$RELEASE_ID\" =~ ^[0-9a-fA-F]{8}-",
                '"$HARDWARE_VARIANT" != v1 && "$HARDWARE_VARIANT" != v2',
            ],
            "publish_existing_migration_bridge.yml": [
                '"$RELEASE_BUILD_SHA" =~ ^[0-9a-f]{40}$',
                '"$VERSION" =~ ^[0-9]+(\\.[0-9]+)*$',
                'git merge-base --is-ancestor "$RELEASE_BUILD_SHA" origin/main',
            ],
        }
        for workflow, checks in expectations.items():
            text = (WORKFLOWS / workflow).read_text()
            for check in checks:
                with self.subTest(workflow=workflow, check=check):
                    self.assertIn(check, text)

    def test_the_bridge_checks_main_before_building(self):
        text = (WORKFLOWS / "publish_existing_migration_bridge.yml").read_text()
        self.assertLess(
            text.index("git merge-base --is-ancestor"),
            text.index("- name: Checkout exact firmware source"),
        )


class ReleaseJobTests(unittest.TestCase):
    """The release builds without the signing key and signs without a build."""

    # What each workflow's build hands on, and its last job checks and publishes.
    FILES = {
        "publish_firmware.yml": [
            "migration/bootloader.bin",
            "migration/firmware.bin",
            "migration/partitions.bin",
            "v1/bootloader.bin",
            "v1/firmware.bin",
            "v1/partitions.bin",
            "v1/web-installer.bin",
            "v2/bootloader.bin",
            "v2/firmware.bin",
            "v2/partitions.bin",
            "v2/web-installer.bin",
        ],
        "publish_existing_migration_bridge.yml": ["bootloader.bin", "firmware.bin", "partitions.bin"],
    }

    def setUp(self):
        self.jobs = {name: jobs((WORKFLOWS / name).read_text()) for name in self.FILES}

    def test_the_version_the_build_and_the_publishing_are_separate_jobs(self):
        release, bridge = self.jobs.values()
        self.assertEqual(list(release), ["detect_auto_version", "version", "build", "publish"])
        self.assertEqual(list(bridge), ["build", "publish"])
        self.assertIn("\n    needs: version\n", release["build"])
        self.assertIn("\n    needs: [version, build]\n", release["publish"])
        self.assertIn("\n    needs: build\n", bridge["publish"])
        for workflow, found in self.jobs.items():
            for name in ("version", "build", "publish"):
                if name in found:
                    with self.subTest(workflow=workflow, job=name):
                        self.assertIn(MAIN_ONLY, job_condition(found[name]))
                        self.assertNotIn(": write", job_header(found[name]))

    def test_the_jobs_that_sign_publish_or_push_install_nothing(self):
        for workflow, found in self.jobs.items():
            for name in ("version", "publish"):
                if name in found:
                    with self.subTest(workflow=workflow, job=name):
                        self.assertEqual(environment(found[name]), "firmware-production")
                        self.assertFalse(installs_packages(found[name]))
            self.assertTrue(installs_packages(found["build"]))

    def test_the_build_and_the_publisher_use_the_version_commit(self):
        commit = "${{ needs.version.outputs.release_build_sha }}"
        release = self.jobs["publish_firmware.yml"]
        for name in ("build", "publish"):
            with self.subTest(job=name):
                self.assertIn(f"RELEASE_BUILD_SHA: {commit}", job_header(release[name]))
                (checkout,) = steps_using(release[name], "actions/checkout")
                self.assertIn(f"ref: {commit}", checkout)
        self.assertIn('test "$(git rev-parse HEAD)" = "$RELEASE_BUILD_SHA"', release["build"])

    def test_only_files_with_the_recorded_hashes_are_published(self):
        for workflow, files in self.FILES.items():
            build, publish = self.jobs[workflow]["build"], self.jobs[workflow]["publish"]
            with self.subTest(workflow=workflow):
                (check,) = [step for step in steps(publish) if "sha256sum --check" in step]
                self.assertIn("SUMS_SHA256: ${{ needs.build.outputs.sums_sha256 }}", check)
                self.assertLess(
                    check.index('echo "$SUMS_SHA256  SHA256SUMS" | sha256sum --check --strict'),
                    check.index("sha256sum --check --strict SHA256SUMS"),
                )
                self.assertLess(publish.index(check), publish.index("publish_immutable_firmware.py"))
                # The names as the shell expands them.
                listed = re.search(r"printf '%s\\n' ([\w{},./ -]+)\)", check).group(1)
                expanded = subprocess.run(
                    ["bash", "-c", f"printf '%s\n' {listed}"], check=True, capture_output=True, text=True
                ).stdout.split()
                self.assertEqual(expanded, sorted(files))
                published = re.findall(r'--artifact "[a-z-]+:release-firmware/(\S+?):\d:(?:true|false)"', publish)
                self.assertEqual(sorted(published), sorted(files))
                self.assertNotIn(".pio/", publish)
                (record,) = [step for step in steps(build) if "> SHA256SUMS" in step]
                for name in {Path(file).name for file in files}:
                    self.assertIn(name, record)


if __name__ == "__main__":
    unittest.main()
