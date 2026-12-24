"""Hold the Trainer's certificate authorities to their list and to the device's lookup."""
import contextlib
import hashlib
from pathlib import Path
import re
import tempfile
import unittest

import trusted_authorities
from trusted_authorities import (array_rows, certificates, elements, fields, install, pack,
                                 verify_link_map)


FIRMWARE = Path(__file__).resolve().parents[1] / "firmware"
TEXT = (FIRMWARE / trusted_authorities.SOURCE).read_text(encoding="utf-8")
ENTRY = re.compile(r"# ([^\n]+), until (\d{4}-\d\d-\d\d)\n# SHA-256 ([0-9a-f]{64})\n"
                   r"(-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----)\n", re.S)
RSA, ELLIPTIC_CURVE = bytes.fromhex("2a864886f70d010101"), bytes.fromhex("2a8648ce3d0201")
CURVES = {bytes.fromhex("2a8648ce3d030107"): "P-256", bytes.fromhex("2b81040022"): "P-384"}


def content(element):
    """What is inside a DER element."""
    return element[2 + (element[1] & 0x7F if element[1] & 0x80 else 0):]


def last_day(certificate):
    until = elements(fields(certificate)[4])[1]
    text = content(until).decode("ascii")
    if until[0] == 0x17:  # UTCTime: two digits for the year, 1950 to 2049
        text = ("19" if text[:2] >= "50" else "20") + text
    return f"{text[:4]}-{text[4:6]}-{text[6:8]}"


def subject_texts(certificate):
    return [content(elements(attribute)[1]).decode("utf-8")
            for part in elements(fields(certificate)[5]) for attribute in elements(part)]


def look_up(data, issuer):
    """The key arduino-esp32's esp_crt_verify_callback() finds for an issuer."""
    entries, position = [], 2
    for _ in range(int.from_bytes(data[:2], "big")):
        entries.append(position)
        position += 4 + int.from_bytes(data[position:position + 2], "big") \
            + int.from_bytes(data[position + 2:position + 4], "big")
    if position != len(data):
        raise AssertionError("The list has bytes after its last authority")
    start, end = 0, len(entries) - 1
    while start <= end:
        middle = (start + end) // 2
        at = entries[middle]
        length = int.from_bytes(data[at:at + 2], "big")
        name, asked = data[at + 4:at + 4 + length], issuer[:length]
        if asked == name:
            key = at + 4 + length
            return data[key:key + int.from_bytes(data[at + 2:at + 4], "big")]
        start, end = (start, middle - 1) if asked < name else (middle + 1, end)
    return None


class ListTests(unittest.TestCase):
    def setUp(self):
        self.entries = [(name, day, digest, certificates(pem)[0])
                        for name, day, digest, pem in ENTRY.findall(TEXT)]
        self.names = [name for name, *_ in self.entries]

    def test_every_certificate_is_the_one_written_above_it(self):
        self.assertEqual(len(self.entries), len(certificates(TEXT)))
        for name, day, digest, certificate in self.entries:
            with self.subTest(name=name):
                self.assertIn(name, subject_texts(certificate))
                self.assertEqual(day, last_day(certificate))
                self.assertEqual(digest, hashlib.sha256(certificate).hexdigest())
        self.assertNotIn("PRIVATE KEY", TEXT)

    def test_every_certificate_is_a_root_with_a_key_the_device_can_use(self):
        for name, _, _, certificate in self.entries:
            with self.subTest(name=name):
                found = fields(certificate)
                self.assertEqual(found[3], found[5], "signed by another authority")
                algorithm, key = elements(found[6])
                kind = [content(part) for part in elements(algorithm)]
                if kind[0] == RSA:
                    modulus = content(elements(content(key)[1:])[0]).lstrip(b"\0")
                    self.assertIn(len(modulus) * 8, (2048, 4096))
                else:
                    self.assertEqual(kind[0], ELLIPTIC_CURVE)
                    self.assertIn(kind[1], CURVES)

    def test_every_authority_our_providers_use_is_there(self):
        # They change from one to another without notice. Each line: the roots
        # that sign today, then the older ones whose signature servers send along.
        for authority, roots in {
            "Let's Encrypt": ("ISRG Root X1", "ISRG Root X2", "Root YE", "Root YR"),
            "Google": ("GTS Root R1", "GTS Root R4", "GlobalSign Root CA"),
            "Sectigo": ("Sectigo Public Server Authentication Root E46",
                        "Sectigo Public Server Authentication Root R46",
                        "USERTrust ECC Certification Authority",
                        "USERTrust RSA Certification Authority", "AAA Certificate Services"),
            "SSL.com": ("SSL.com TLS ECC Root CA 2022", "SSL.com TLS RSA Root CA 2022",
                        "SSL.com Root Certification Authority ECC",
                        "SSL.com Root Certification Authority RSA",
                        "AAA Certificate Services", "Certum Trusted Network CA"),
        }.items():
            with self.subTest(authority=authority):
                self.assertEqual([root for root in roots if root not in self.names], [])


class PackTests(unittest.TestCase):
    def test_the_device_finds_every_authority_and_no_other(self):
        data = pack(TEXT)
        for certificate in certificates(TEXT):
            found = fields(certificate)
            self.assertEqual(look_up(data, found[5]), found[6])
            self.assertIsNone(look_up(data, found[5][:-1] + b"\0"))

    def test_order_in_the_file_does_not_matter(self):
        blocks = re.findall("-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", TEXT, re.S)
        self.assertEqual(pack("\n".join(reversed(blocks))), pack(TEXT))

    def test_refuses_what_the_device_could_not_use(self):
        first = re.search("-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", TEXT, re.S)
        broken = {
            "empty": "", "twice": TEXT + first.group(0) + "\n",
            "cut off": TEXT.replace(first.group(1), first.group(1)[:-65] + "\n", 1),
        }
        for name, text in broken.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                pack(text)


class BuildTests(unittest.TestCase):
    def environment(self, directory, frameworks=("arduino",)):
        class Environment(dict):
            def subst(self, value):
                return value.replace("$PROJECT_DIR", str(FIRMWARE)).replace("$BUILD_DIR", directory)

            def Append(self, CPPPATH):
                self["paths"] = CPPPATH
        return Environment(PIOFRAMEWORK=list(frameworks))

    def test_build_writes_the_list_once(self):
        with tempfile.TemporaryDirectory(prefix="dtt-authorities-") as directory:
            env = self.environment(directory)
            install(env)
            written = Path(env["paths"][0]) / trusted_authorities.GENERATED
            values = [int(value, 16) for value in written.read_text().replace("\n", " ").split(",")
                      if value.strip()]
            self.assertEqual(bytes(values), pack(TEXT))
            before = written.stat().st_mtime_ns
            install(env)
            self.assertEqual(written.stat().st_mtime_ns, before)

    def test_native_tests_need_no_list(self):
        with tempfile.TemporaryDirectory(prefix="dtt-authorities-") as directory:
            env = self.environment(directory, ())
            install(env)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_array_rows(self):
        self.assertEqual(array_rows(bytes(range(17))),
                         ", ".join(f"0x{value:02x}" for value in range(16)) + ",\n0x10,\n")

    def test_source_includes_the_generated_file(self):
        source = FIRMWARE / "lib/FirmwareUpdateProtocol/src/TrustedAuthorities.cpp"
        self.assertIn(f"#include <{trusted_authorities.GENERATED}>\n",
                      source.read_text(encoding="utf-8"))


class LinkMapTests(unittest.TestCase):
    ARDUINO = "/sdk/esp32/lib/libmbedtls.a(x509_crt_bundle.S.obj)"
    ESP_IDF = ".pio/build/staging-v2/esp-idf/mbedtls/libmbedtls.a(x509_crt_bundle.S.o)"

    @contextlib.contextmanager
    def link_map(self, retained="", discarded="", marker="Linker script and memory map\n"):
        with tempfile.TemporaryDirectory(prefix="dtt-authorities-map-") as directory:
            path = Path(directory) / "firmware.map"
            path.write_text("Discarded input sections\n\n" + discarded + marker + retained)
            yield path

    @staticmethod
    def entry(member, address="0x000000003f40e3f2", size="0xf8ff", section=".rodata.embedded"):
        return f" {section}\n                {address}     {size} {member}\n"

    def test_refuses_the_sdk_list(self):
        for member in (self.ARDUINO, self.ESP_IDF):
            one_line = f" .rodata.embedded 0x3f40e3f2 0xf8ff {member}\n"
            for retained in (self.entry(member), one_line):
                with self.subTest(retained=retained), self.link_map(retained) as path:
                    with self.assertRaises(ValueError):
                        verify_link_map(path)

    def test_accepts_firmware_without_it(self):
        dropped = self.entry(self.ESP_IDF, address="0x0000000000000000")
        other = self.entry("/sdk/esp32/lib/libmbedtls.a(esp_crt_bundle.c.obj)", section=".rodata.str")
        debug = f" .debug_line    0x0000000000001000 0x40 {self.ESP_IDF}\n"
        with self.link_map(other + debug + dropped, discarded=dropped) as path:
            verify_link_map(path)

    def test_refuses_a_missing_or_malformed_map(self):
        with self.assertRaises(ValueError):
            verify_link_map(Path(tempfile.gettempdir()) / "dtt-authorities-missing.map")
        with self.link_map(marker="") as path, self.assertRaises(ValueError):
            verify_link_map(path)


if __name__ == "__main__":
    unittest.main()
