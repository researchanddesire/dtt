Import("env")
import csv
import os
import sys
from pathlib import Path


def parse_size(value):
    normalized = value.strip().lower()
    multiplier = 1
    if normalized.endswith("kb"):
        multiplier = 1024
        normalized = normalized[:-2]
    elif normalized.endswith("mb"):
        multiplier = 1024 * 1024
        normalized = normalized[:-2]
    elif normalized.endswith("k"):
        multiplier = 1024
        normalized = normalized[:-1]
    elif normalized.endswith("m"):
        multiplier = 1024 * 1024
        normalized = normalized[:-1]
    return int(normalized, 0) * multiplier


def has_build_define(flag_name):
    build_flags = env.ParseFlags(env.get("BUILD_FLAGS", []))
    for define in build_flags.get("CPPDEFINES", []):
        if isinstance(define, (list, tuple)):
            if define and define[0] == flag_name:
                return True
        elif define == flag_name:
            return True
    return False


def validate_partition_table_fits_flash():
    partition_name = env.GetProjectOption("board_build.partitions")
    partition_path = Path(env.subst("$PROJECT_DIR")) / partition_name
    flash_size = env.BoardConfig().get("upload.flash_size")

    highest_address = 0
    with partition_path.open(newline="", encoding="utf-8") as handle:
        for row in csv.reader(handle):
            if not row or row[0].lstrip().startswith("#"):
                continue
            if len(row) < 5 or not row[3].strip():
                raise ValueError(
                    f"Partition table {partition_name} must use explicit offsets"
                )
            highest_address = max(
                highest_address,
                parse_size(row[3]) + parse_size(row[4]),
            )

    configured_flash_size = parse_size(flash_size)
    if (
        has_build_define("PROVISION")
        and configured_flash_size != 16 * 1024 * 1024
    ):
        raise ValueError(
            "Provisioning builds require exactly 16 MiB flash; "
            f"configured value is {flash_size}."
        )
    if highest_address > configured_flash_size:
        raise ValueError(
            f"Partition table {partition_name} ends at 0x{highest_address:x}, "
            f"beyond the configured {flash_size} flash. Set "
            "board_upload.flash_size to match the physical device."
        )


validate_partition_table_fits_flash()


PROFILE = str(env.get("PIOENV", ""))
# Published images: the application and migration bridge on both tracks. A
# community build is the production firmware someone builds for their own
# Trainer, so the same rules hold for it.
RELEASE_PROFILE = PROFILE.startswith(("production", "staging", "community")) or PROFILE in (
    "migration-production",
    "migration-staging",
)
# Factory provisioning images. They define PROVISION by design.
PROVISIONING_PROFILES = ("provision", "provision-repair", "provision-staging")
# Provisioning images that talk to the production dashboard.
PRODUCTION_PROVISIONING_PROFILES = ("provision", "provision-repair")


def release_build_requested():
    # .github/scripts/release_workflow.py configure sets this for every later
    # step of a publishing job. Pull request and local builds never set it.
    return os.environ.get("FIRMWARE_RELEASE_BUILD", "").strip() == "1"


def api_credential_required():
    if PROFILE in PRODUCTION_PROVISIONING_PROFILES:
        return True
    return PROFILE.startswith("production") and release_build_requested()


# The dashboard API credential is supplied at build time (a CI secret) and is
# never committed. Environments opt in with custom_rad_public_key = environment;
# others keep src/wifiSettings.cpp's DEV_KEY_123 default. Published production
# images and production provisioning images must carry the real credential.
def apply_api_credential():
    if has_build_define("RAD_PUBLIC_KEY"):
        return
    if env.GetProjectOption("custom_rad_public_key", "") != "environment":
        return
    credential = os.environ.get("RAD_PUBLIC_KEY", "").strip()
    if credential:
        env.Append(CPPDEFINES=[("RAD_PUBLIC_KEY", env.StringifyMacro(credential))])
        print("RAD_PUBLIC_KEY supplied from the build environment")
    elif api_credential_required():
        raise ValueError(f"{PROFILE} requires RAD_PUBLIC_KEY in the build environment")
    elif not has_build_define("VERSIONDEV"):
        print("WARNING: RAD_PUBLIC_KEY is not set; this release build uses DEV_KEY_123")


apply_api_credential()


DEVELOPMENT_IDENTITY_DEFINES = ("BYPASS_EEPROM", "FORCE_TRAINER_ID", "WIFI_SSID", "WIFI_PASSWORD")
# Each of these permits plain HTTP to the configured dashboard origin.
PLAINTEXT_TRANSPORT_DEFINES = ("DTT_ALLOW_LOCAL_HTTP", "DTT_MIGRATION_LAB_INSECURE_HTTP", "VERSIONDEV")


def refuse_defines(names):
    for name in names:
        if has_build_define(name):
            raise ValueError(f"{PROFILE} cannot define {name}")


# Build flags may contain local credentials. Never print or rewrite them.
if RELEASE_PROFILE:
    for forbidden in DEVELOPMENT_IDENTITY_DEFINES:
        if has_build_define(forbidden):
            raise ValueError("Release builds cannot embed development identity or Wi-Fi settings")
    refuse_defines(PLAINTEXT_TRANSPORT_DEFINES + ("PROVISION",))
elif PROFILE in PROVISIONING_PROFILES:
    refuse_defines(PLAINTEXT_TRANSPORT_DEFINES)


def build_define_values(flag_name):
    """Every value given for a define, in order; a define without one is ""."""
    values = []
    build_flags = env.ParseFlags(env.get("BUILD_FLAGS", []))
    for define in build_flags.get("CPPDEFINES", []):
        if isinstance(define, (list, tuple)):
            if define and define[0] == flag_name:
                value = define[1] if len(define) > 1 else ""
                values.append(str(value).replace("\\", "").strip('"'))
        elif define == flag_name:
            values.append("")
    return values


# Release firmware (staging, production or the main track) with Bluetooth
# requires passkey pairing: src/services/rad_ble.cpp selects Security::Paired
# outside development builds and asserts it. These defines would open the
# development bench surface, unsigned direct updates, pairing codes on serial,
# a serial command that opens the pairing window, or an unpaired link, so
# release builds refuse them.
BLUETOOTH_DEVELOPMENT_ONLY = (
    "VERSIONDEV",
    "RADBLE_ALLOW_UNSIGNED_OTA",
    "RADBLE_LOG_PASSKEY",
    "DTT_BLE_PAIRING_BENCH_HOOK",
    "DTT_RAD_BLE_REQUIRES_PAIRING",
)


def refuse_weakened_release_bluetooth():
    tracks = build_define_values("FIRMWARE_TRACK")
    release = (str(env.get("PIOENV", "")).startswith(("production", "staging"))
               or any(track in ("main", "staging") for track in tracks))
    bluetooth = any(value != "0" for value in build_define_values("DTT_ENABLE_RAD_BLE"))
    if not (release and bluetooth):
        return
    for flag in BLUETOOTH_DEVELOPMENT_ONLY:
        values = build_define_values(flag)
        # Pairing may only be asked for; turning it off is development only.
        if flag == "DTT_RAD_BLE_REQUIRES_PAIRING":
            values = [value for value in values if value != "1"]
        elif flag == "RADBLE_ALLOW_UNSIGNED_OTA":
            values = [value for value in values if value != "0"]
        if values:
            raise ValueError(
                "Release firmware with Bluetooth requires pairing and signed updates; "
                f"{flag} is for development builds only")


refuse_weakened_release_bluetooth()


sys.path.insert(0, str(Path(env.subst("$PROJECT_DIR")).parent / "scripts"))
sys.path.insert(0, str(Path(env.subst("$PROJECT_DIR")).parent / "dev"))
if str(env.get("PIOENV", "")) in ("development-v1", "development-v2"):
    from development_server import detect_lan_ip, development_server

    if has_build_define("RAD_SERVER"):
        raise ValueError("Configure Development through ignored software/dev/local.settings.json")
    # Like the other firmware repos, replace localhost with this machine's
    # current LAN address so the device can reach the local dashboard.
    lan_ip = None if os.environ.get("CI") else detect_lan_ip()
    server = development_server(Path(env.subst("$PROJECT_DIR")).parent / "dev", lan_ip=lan_ip)
    env.Append(CPPDEFINES=[("RAD_SERVER", env.StringifyMacro(server))])

from check_dhcp_patch import verify_link_map
from webserver_boundary import verify_link_map as verify_webserver_link_map


def _flat(values):
    if isinstance(values, str) or not hasattr(values, "__iter__"):
        yield str(values)
        return
    for value in values:
        yield from _flat(value)


def linker_map_path(env):
    # Arduino links with -Map=$BUILD_DIR/$PROGNAME.map. ESP-IDF profiles use
    # CMake's link flags, which name the map after the CMake project. The
    # linker writes the last map option it receives.
    path = "$BUILD_DIR/${PROGNAME}.map"
    for flag in _flat(env.get("LINKFLAGS", [])):
        for prefix in ("-Wl,--Map=", "-Wl,-Map="):
            if flag.startswith(prefix):
                path = flag[len(prefix):].strip('"')
    return Path(env.subst(path))


def verify_patched_link(source, target, env):
    link_map = linker_map_path(env)
    verify_link_map(link_map)
    # firmware_build_metadata.py installs the WebServer boundary patch.
    verify_webserver_link_map(link_map)


env.AddPostAction("$BUILD_DIR/${PROGNAME}.elf", verify_patched_link)
