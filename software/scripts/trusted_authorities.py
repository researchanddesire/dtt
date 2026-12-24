"""Pack the certificate authorities the Trainer trusts into its firmware.

They are in software/firmware/certs/trusted-authorities.pem, which also says how
to change them. The firmware needs only the name and the public key of each,
sorted by name: the format that WiFiClientSecure::setCACertBundle() reads
(ESP-IDF's x509_crt_bundle).

The SDK has a list of its own, as old as the SDK. It takes 64 KB, a twentieth of
the 4 MB Trainer's update slot, so no firmware may link it.
"""
import base64
from pathlib import Path
import re

SOURCE = "certs/trusted-authorities.pem"
GENERATED = "TrustedAuthorityList.inc"

_CERTIFICATE = re.compile("-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", re.S)
_SDK_LIST = re.compile(r"^[ \t]+\.rodata\S*\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)[ \t]+"
                       r"[^\r\n]*\bx509_crt_bundle\.S\.o", re.M)


def certificates(text):
    """The certificates of a PEM file, as DER, in the order of the file."""
    return [base64.b64decode(body) for body in _CERTIFICATE.findall(text)]


def elements(der):
    """The elements inside a DER element, each with its own header."""
    def content(start):
        length, begin = der[start + 1], start + 2
        if length & 0x80:
            begin += length & 0x7F
            length = int.from_bytes(der[start + 2:begin], "big")
        return begin, begin + length
    position, end = content(0)
    if end != len(der):
        raise ValueError("A trusted authority's certificate is cut off or has bytes too many")
    found = []
    while position < end:
        following = content(position)[1]
        found.append(der[position:following])
        position = following
    return found


def fields(certificate):
    """version, serial number, signature, issuer, validity, subject, key, ..."""
    found = elements(elements(certificate)[0])
    if found[0][0] != 0xA0:
        raise ValueError("A trusted authority's certificate is not an X.509 v3 one")
    return found


def pack(text):
    """The list for the firmware: how many, then the name and the key of each."""
    entries = sorted((found[5], found[6]) for found in map(fields, certificates(text)))
    if not entries:
        raise ValueError(f"{SOURCE} has no certificate")
    if len({name for name, _ in entries}) != len(entries):
        # The device looks an authority up by its name and tries only one key.
        raise ValueError(f"{SOURCE} has two certificates with the same name")
    return len(entries).to_bytes(2, "big") + b"".join(
        len(name).to_bytes(2, "big") + len(key).to_bytes(2, "big") + name + key
        for name, key in entries)


def array_rows(data):
    """Bytes as the rows of a C array."""
    return "".join(", ".join(f"0x{byte:02x}" for byte in data[start:start + 16]) + ",\n"
                   for start in range(0, len(data), 16))


def install(env):
    """Write the packed list where TrustedAuthorities.cpp includes it."""
    if "arduino" not in env.get("PIOFRAMEWORK", []):
        return
    source = Path(env.subst("$PROJECT_DIR")) / SOURCE
    rows = array_rows(pack(source.read_text(encoding="utf-8")))
    directory = Path(env.subst("$BUILD_DIR")) / "generated"
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / GENERATED
    if not destination.exists() or destination.read_text(encoding="utf-8") != rows:
        destination.write_text(rows, encoding="utf-8", newline="\n")
    env.Append(CPPPATH=[str(directory)])


def verify_link_map(path):
    """Fail if the firmware contains the SDK's own list."""
    try:
        content = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise ValueError("Link map is missing or unreadable") from error
    marker = "Linker script and memory map"
    if content.count(marker) != 1:
        raise ValueError("Link map has no unique retained-section boundary")
    for address, size in _SDK_LIST.findall(content.split(marker, 1)[1]):
        if int(address, 16) and int(size, 16):
            raise ValueError("The SDK's list of certificate authorities is linked; "
                             "use firmware::TRUSTED_AUTHORITIES")
