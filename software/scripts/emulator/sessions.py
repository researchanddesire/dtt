"""Stored sessions: a session page as the dashboard sends it, put into the
flash image's SPIFFS partition before the boot, so the firmware loads it from
its cache as it does offline on hardware (`/session.json`).

A scenario asks for one with `"boot": {"stored_session": {"segments": 10}}`,
and with `"hands_free": true` or `"calibrated": true` beside the count for a
session that goes on by itself or a toy that is calibrated already.
Nothing changes in the firmware: the file is one a Trainer writes itself after
`get-settings`. The image is made with ESP-IDF's own `spiffsgen.py`, which the
staging-v2 build installs with the framework; `build` makes the images of the
built-in scenarios so a machine without PlatformIO can still run them.
"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import uuid

MAX_SEGMENTS = 100            # the dashboard's page size (firmware SESSION_PAGE_SIZE)
PARTITION_TABLE = 0x8000
SPIFFS_SUBTYPE = 0x82
START_CM, END_CM = 18, 10     # what the dashboard sends for an 18 cm toy without a calibration
TIP_CM, DEEP_CM = 16, 4       # a calibrated toy: the range the other scenarios calibrate by hand
TYPES = ("repetition", "endurance", "freeform", "bounce")
NAMES = {"repetition": "Steady repetitions", "endurance": "Hold at depth", "freeform": "Free practice",
         "bounce": "Short bounces"}


class SessionError(RuntimeError):
    pass


def _id(*parts):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "dtt-emulator/" + "/".join(str(p) for p in parts)))


def document(segments, hands_free=False, calibrated=False):
    """A `get-settings` page with `segments` segments (1 to 100): the fields
    and sizes of a real page, texts made up. The first segment is the built-in
    session's own (five repetitions, window of 3 cm at 2 cm/s), so a scenario
    written for the built-in session plays it unchanged. The toy is not
    calibrated unless asked: the Trainer asks for a calibration, as it does offline. The
    segments' positions are the placeholders the dashboard sends for such a
    toy (its length, and 8 cm less), not the range a scenario calibrates: a
    page loaded again in the same run trains on the Trainer's calibration, and
    a scenario that plays a second session only passes while it does."""
    if not isinstance(segments, int) or isinstance(segments, bool) or not 1 <= segments <= MAX_SEGMENTS:
        raise SessionError(f"a stored session has 1 to {MAX_SEGMENTS} segments")
    items = []
    for i in range(segments):
        kind = TYPES[i % len(TYPES)]
        fails = i % 5 == 4
        items.append({
            "id": _id(segments, "segment", i), "idx": i, "name": NAMES[kind], "type": kind,
            "params": {"target": 5 if kind in ("repetition", "bounce") else 20, "startPosition": START_CM, "endPosition": END_CM,
                       "trainingDepthIncrease": 1, "trainingSpeed": 20, "targetWindow": 3},
            "difficulty": ("Easy", "Medium", "Hard")[i % 3],
            "passFail": {"enabled": fails, "threshold": 70,
                         "failureText": "Slow down and follow the window more closely." if fails else ""},
        })
    return {
        "id": _id(segments, "session"), "settingsId": _id(segments, "settings"), "name": "Evening practice",
        "description": "A balanced session that warms up slowly and then alternates holds with repetitions.",
        "finalText": "Well done. Rest, drink some water and come back tomorrow.", "tagline": "Warm up, hold, repeat",
        "iconId": None, "iconSetId": "588", "segmentCount": segments, "pageIdx": 0,
        "durationMinutes": max(5, 2 * segments), "segments": items, "handsFreeMode": hands_free,
        "toy": {"id": _id(segments, "toy"), "name": "Practice toy", "tagline": "Medium, 18 cm",
                "calibration": {"isCalibrated": calibrated, "minCm": DEEP_CM if calibrated else None,
                                "maxCm": TIP_CM if calibrated else None,
                                "calibratedAt": "2026-01-01T00:00:00Z" if calibrated else None}},
        "icon": {"set": "streamline", "set_id": 588},
    }


def text(segments, **options):
    return json.dumps(document(segments, **options), separators=(",", ":"))


def wanted(scenario):
    """The stored session a scenario boots with, as the arguments of document(), or None."""
    return (scenario or {}).get("boot", {}).get("stored_session")


def spiffs_partition(flash):
    """(offset, size) of the SPIFFS partition, read from the partition table of a flash image."""
    with open(flash, "rb") as f:
        f.seek(PARTITION_TABLE)
        table = f.read(0xC00)
    for at in range(0, len(table) - 31, 32):
        entry = table[at:at + 32]
        if entry[:2] != b"\xaa\x50":
            break
        kind, subtype = entry[2], entry[3]
        offset, size = struct.unpack("<II", entry[4:12])
        if kind == 1 and subtype == SPIFFS_SUBTYPE:
            return offset, size
    raise SessionError(f"{flash} has no SPIFFS partition in its partition table")


def generator():
    """ESP-IDF's spiffsgen.py, where PlatformIO installed the framework (SPIFFSGEN overrides)."""
    core = os.environ.get("PLATFORMIO_CORE_DIR") or os.path.expanduser("~/.platformio")
    for path in (os.environ.get("SPIFFSGEN"),
                 os.path.join(core, "packages/framework-espidf/components/spiffs/spiffsgen.py")):
        if path and os.path.exists(path):
            return path
    return None


def image_path(build_dir, segments, **options):
    """Named after the session's text too, so a changed document is never served from an older image."""
    digest = hashlib.sha256(text(segments, **options).encode()).hexdigest()[:8]
    return os.path.join(build_dir, f"stored-session-{segments}-{digest}.spiffs.bin")


def image(build_dir, segments, flash, **options):
    """The SPIFFS image holding the session, kept in the build folder. Made on
    first use; the settings are the firmware's (sdkconfig: 256 B pages, 4096 B
    blocks, 32 B names, 4 B of metadata, magic with length)."""
    out = image_path(build_dir, segments, **options)
    if os.path.exists(out):
        return out
    tool = generator()
    if not tool:
        raise SessionError(f"{out} is not there and ESP-IDF's spiffsgen.py was not found: run `build` where "
                           "PlatformIO has installed framework-espidf, or set SPIFFSGEN")
    _, size = spiffs_partition(flash)
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "session.json"), "w", encoding="utf-8") as f:
            f.write(text(segments, **options))
        done = subprocess.run([sys.executable, tool, str(size), folder, out + ".tmp", "--page-size", "256",
                               "--block-size", "4096", "--obj-name-len", "32", "--meta-len", "4",
                               "--use-magic", "--use-magic-len"], capture_output=True, text=True)
    if done.returncode != 0 or not os.path.exists(out + ".tmp") or os.path.getsize(out + ".tmp") != size:
        if os.path.exists(out + ".tmp"):
            os.remove(out + ".tmp")
        raise SessionError(f"spiffsgen.py failed: {(done.stderr or done.stdout).strip()[-300:]}")
    os.replace(out + ".tmp", out)
    return out


def flash_with(flash, spiffs_image, dest):
    """A copy of a flash image whose SPIFFS partition is the given image."""
    offset, size = spiffs_partition(flash)
    if os.path.getsize(spiffs_image) != size:
        raise SessionError(f"{spiffs_image} is not the size of the SPIFFS partition ({size} B)")
    shutil.copyfile(flash, dest)
    with open(spiffs_image, "rb") as src, open(dest, "r+b") as out:
        out.seek(offset)
        out.write(src.read())
    return dest


def builtin(folder):
    """The stored sessions the scenarios in a folder boot with, each once."""
    found = []
    for name in sorted(os.listdir(folder)):
        if name.endswith(".scenario.json"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                stored = wanted(json.load(f))
            if stored and stored not in found:
                found.append(stored)
    return found
