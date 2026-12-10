"""Workflow secrets stay scoped and every action stays pinned.

RAD_VERSION_CONTROL_PRIVATE_KEY mints tokens that push past branch rules, so
only jobs that run from main and declare an environment holding it may read
it, and every token they mint asks for named permissions only. Release
secrets reach only the steps that use them, never a PlatformIO build, and
workflow inputs reach shell scripts only through environment variables.
"""

import re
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


def runs_platformio(step: str) -> bool:
    return bool(re.search(r"\bpio (run|test|check)\b|install[^\n]*platformio", step))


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
                ("publish_firmware.yml", "publish"),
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

    def test_publishing_runs_only_from_main_in_production(self):
        job = jobs((WORKFLOWS / "publish_firmware.yml").read_text())["publish"]
        self.assertEqual(environment(job), "firmware-production")
        self.assertIn(MAIN_ONLY, job_condition(job))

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

    def test_tools_are_pinned_to_exact_versions(self):
        for workflow in workflows():
            text = workflow.read_text()
            with self.subTest(workflow=workflow.name):
                for install in re.findall(r"pip install[^\n]*platformio[^\n]*", text):
                    self.assertRegex(install, r"platformio==\d+(\.\d+)+")
                self.assertNotRegex(text, r"--upgrade platformio")
                for version in re.findall(r"supabase/setup-cli@.*\n(?:\s+#.*\n)*\s+with:\n(?:\s+#.*\n)*\s+version:\s*(\S+)", text):
                    self.assertRegex(version, r"^\d+\.\d+\.\d+$")

    def test_platformio_matches_the_pull_request_build(self):
        versions = {
            workflow.name: set(re.findall(r"platformio==(\S+)", workflow.read_text()))
            for workflow in workflows()
        }
        expected = versions["pr-firmware.yml"]
        self.assertEqual(len(expected), 1)
        for workflow, found in versions.items():
            if found:
                with self.subTest(workflow=workflow):
                    self.assertEqual(found, expected)


class SecretScopeTests(unittest.TestCase):
    def test_platformio_jobs_hold_no_secrets_outside_their_steps(self):
        for workflow in workflows():
            text = workflow.read_text()
            for name, job in jobs(text).items():
                if not any(runs_platformio(step) for step in steps(job)):
                    continue
                with self.subTest(workflow=workflow.name, job=name):
                    self.assertNotIn("secrets.", top_level_env(text))
                    self.assertNotIn("secrets.", job_header(job))

    def test_platformio_steps_see_only_the_build_credential(self):
        for workflow in workflows():
            for name, job in jobs(workflow.read_text()).items():
                for step in steps(job):
                    if not runs_platformio(step):
                        continue
                    with self.subTest(workflow=workflow.name, job=name, step=step.splitlines()[0]):
                        secrets = set(re.findall(r"secrets\.[A-Z0-9_]+", step))
                        self.assertLessEqual(secrets, BUILD_SECRETS)
                        self.assertNotIn("steps.version_token", step)

    def test_signing_steps_do_not_build(self):
        for workflow in workflows():
            for name, job in jobs(workflow.read_text()).items():
                for step in steps(job):
                    if "FIRMWARE_PROVENANCE_SIGNING_KEY_PEM" not in step:
                        continue
                    with self.subTest(workflow=workflow.name, job=name, step=step.splitlines()[0]):
                        self.assertIn("publish_immutable_firmware.py", step)
                        self.assertFalse(runs_platformio(step))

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


if __name__ == "__main__":
    unittest.main()
