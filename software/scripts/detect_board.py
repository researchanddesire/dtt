"""Select and run the build for the Trainer that is connected over USB (V1 or V2).

The script of the detecting profile in platformio.ini. `pio run -e community -t
upload` reads the size of the connected Trainer's flash and hands over to the
build made for it: V1 has 4 MB of flash, V2 has 16 MB.
"""

from __future__ import annotations

import fnmatch
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence


# A detecting profile, and the build it starts for each Trainer.
DETECTING_PROFILES = {
    "community": {
        "v1": "community-v1",
        "v2": "community-v2",
    },
}
V1_FLASH_MB = 4
V2_FLASH_MB = 16
INTROSPECTION_TARGETS = frozenset({"idedata", "__idedata", "envdump"})
CLEAN_TARGETS = frozenset({"clean", "cleanall", "fullclean"})


class BoardDetectionError(RuntimeError):
    """Raised when it is not certain which Trainer is connected."""


def select_upload_port(
    configured_port: str | None, serial_ports: Iterable[dict[str, Any]]
) -> str:
    """Honor an explicit port or require exactly one USB serial port.

    The Trainer talks through an ordinary USB serial chip, which a DIY board may
    replace with another one, so its USB id does not tell it from other devices.
    """
    configured = (configured_port or "").strip()
    is_pattern = any(character in configured for character in "*?[]")
    if configured and not is_pattern:
        return configured

    ports = sorted(
        {
            str(item.get("port", "")).strip()
            for item in serial_ports
            if "VID:PID" in str(item.get("hwid", "")).upper()
        }
        - {""}
    )
    if is_pattern:
        ports = [port for port in ports if fnmatch.fnmatch(port, configured)]
    if len(ports) == 1:
        return ports[0]
    if not ports:
        raise BoardDetectionError(
            f"no USB serial port matches {configured!r}"
            if is_pattern
            else "no USB serial port found; connect the Trainer with a USB cable that carries data"
        )
    raise BoardDetectionError(
        "several USB serial ports found; unplug the other devices or add --upload-port "
        "with one of: " + ", ".join(ports)
    )


def flash_megabytes(esptool_output: str) -> int:
    """The flash size esptool's flash_id command reports."""
    match = re.search(r"Detected flash size: (\d+)MB\b", esptool_output)
    if not match:
        raise BoardDetectionError("the flash size could not be read")
    return int(match[1])


def classify_flash(megabytes: int) -> str:
    """The Trainer a flash size belongs to. V1 firmware fits any flash from 4 MB."""
    if megabytes >= V2_FLASH_MB:
        return "v2"
    if megabytes >= V1_FLASH_MB:
        return "v1"
    raise BoardDetectionError(
        f"the board has {megabytes} MB of flash; the Trainer firmware needs {V1_FLASH_MB} MB"
    )


def read_flash_size(
    python_executable: str, esptool: Path, port: str, *, runner: Any = subprocess.run
) -> int:
    """Ask the connected chip for its flash size and restart it. Writes nothing."""
    command = [
        python_executable,
        str(esptool),
        "--chip",
        "esp32",
        "--port",
        port,
        "--after",
        "hard_reset",
        "flash_id",
    ]
    try:
        completed = runner(
            command,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise BoardDetectionError(f"could not run esptool on {port}: {error}") from error
    if completed.returncode != 0:
        detail = (completed.stdout or "esptool failed without output").strip()
        raise BoardDetectionError(f"could not read the ESP32 on {port}:\n{detail}")
    return flash_megabytes(completed.stdout)


def dispatch_action(
    environment: str, targets: Sequence[str], *, is_clean: bool = False
) -> str:
    """Return detect, clean, or skip for a PlatformIO/SCons invocation."""
    if environment not in DETECTING_PROFILES:
        return "skip"
    if is_clean:
        return "clean"
    target_set = {str(target) for target in targets}
    if target_set and target_set <= INTROSPECTION_TARGETS:
        return "skip"
    if target_set and target_set <= CLEAN_TARGETS:
        return "clean"
    return "detect"


def platformio_command(
    python_executable: str,
    project_dir: Path,
    environments: Sequence[str],
    targets: Sequence[str],
    *,
    upload_port: str | None = None,
    verbose: bool = False,
) -> list[str]:
    """Build a shell-free child PlatformIO command."""
    command = [
        python_executable,
        "-m",
        "platformio",
        "run",
        "--project-dir",
        str(project_dir),
    ]
    for environment in environments:
        command.extend(("-e", environment))
    if upload_port:
        command.extend(("--upload-port", upload_port))
    for target in targets:
        command.extend(("-t", str(target)))
    if verbose:
        command.append("--verbose")
    return command


def available_serial_ports() -> list[dict[str, Any]]:
    from platformio.device.list.util import list_serial_ports

    return list_serial_ports()


def run_platformio_hook(
    scons_env: Any,
    targets: Sequence[str],
    *,
    is_clean: bool = False,
    fullclean: bool = False,
    verbose: bool = False,
    runner: Any = subprocess.run,
    ports: Any = available_serial_ports,
) -> None:
    profile = scons_env.subst("$PIOENV")
    action = dispatch_action(profile, targets, is_clean=is_clean)
    if action == "skip":
        return

    builds = DETECTING_PROFILES[profile]
    project_dir = Path(scons_env.subst("$PROJECT_DIR"))
    python_executable = scons_env.subst("$PYTHONEXE") or sys.executable
    if action == "clean":
        command = platformio_command(
            python_executable,
            project_dir,
            tuple(builds.values()),
            ("fullclean" if fullclean else "clean",),
            verbose=verbose,
        )
    else:
        try:
            port = select_upload_port(scons_env.subst("$UPLOAD_PORT"), ports())
            tool_dir = scons_env.PioPlatform().get_package_dir("tool-esptoolpy")
            if not tool_dir:
                raise BoardDetectionError("PlatformIO's bundled esptool is not installed")
            megabytes = read_flash_size(
                python_executable, Path(tool_dir) / "esptool.py", port, runner=runner
            )
            variant = classify_flash(megabytes)
        except BoardDetectionError as error:
            sys.stderr.write(
                f"Error: could not tell which Trainer to build for: {error}\n"
                f"To build without a connected Trainer, use one of: "
                f"{', '.join(builds.values())}\n"
            )
            scons_env.Exit(1)
            return

        print(f"Detected Trainer {variant.upper()} on {port} ({megabytes} MB of flash)")
        print(f"Switching from {profile} to {builds[variant]}")
        command = platformio_command(
            python_executable,
            project_dir,
            (builds[variant],),
            targets,
            upload_port=port,
            verbose=verbose,
        )

    try:
        completed = runner(command, cwd=project_dir, check=False)
    except OSError as error:
        sys.stderr.write(f"Error: could not start the selected build: {error}\n")
        scons_env.Exit(1)
        return
    if action == "clean" and completed.returncode == 0:
        # Let PlatformIO finish cleaning the detecting profile itself.
        return
    scons_env.Exit(completed.returncode)


# PlatformIO runs extra scripts through SCons, which supplies Import as a global.
# Ordinary imports (the unit tests) stop before this hook.
if "Import" in globals():
    globals()["Import"]("env")
    from SCons.Script import ARGUMENTS, COMMAND_LINE_TARGETS

    run_platformio_hook(
        globals()["env"],
        [str(target) for target in COMMAND_LINE_TARGETS],
        is_clean=bool(globals()["env"].GetOption("clean")),
        fullclean=bool(int(ARGUMENTS.get("FULLCLEAN", 0))),
        verbose=bool(int(ARGUMENTS.get("PIOVERBOSE", 0))),
    )
