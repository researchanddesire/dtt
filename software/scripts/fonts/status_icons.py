"""The Wi-Fi and battery icons of the top row, drawn here as text.

Change a drawing, then run this script. It writes the icons as a U8g2 font into
wifiFont in software/firmware/src/constants/iconFonts.cpp.
software/scripts/test_status_icons.py fails when the two differ.
"""

from pathlib import Path
import re


ICON_FONTS = Path(__file__).resolve().parents[2] / "firmware/src/constants/iconFonts.cpp"

# The codes are GLYPH_WIFI_* and GLYPH_BATTERY_* in components/HeaderBar.h.
ICONS = {
    # Not connected
    0xE218: """
        ..#####....
        .#.....#...
        #..###..#..
        ..#...#.#.#
        .........#.
        ....#...#.#
        ....#......
    """,
    # Connected
    0xE21A: """
        ..#####..
        .#.....#.
        #..###..#
        ..#...#..
        .........
        ....#....
        ....#....
    """,
    # Battery low
    0xE236: """
        .#######..
        #.......#.
        #.#.....##
        #.#.....##
        #.#.....##
        #.......#.
        .#######..
    """,
    # Battery half full
    0xE237: """
        .#######..
        #.......#.
        #.#.#...##
        #.#.#...##
        #.#.#...##
        #.......#.
        .#######..
    """,
    # Battery full
    0xE238: """
        .#######..
        #.......#.
        #.#.#.#.##
        #.#.#.#.##
        #.#.#.#.##
        #.......#.
        .#######..
    """,
    # Charging
    0xE239: """
        .#######..
        #....#..#.
        #...#...##
        #..####.##
        #....#..##
        #...#...#.
        .#######..
    """,
}

# Where HeaderBar.cpp draws: the Wi-Fi icon starts two columns right of its
# drawing position and the battery icon one, both stand on the baseline.
OFFSET_X = {code: 1 if code >= 0xE236 else 2 for code in ICONS}
ADVANCE = 12


def rows(drawing):
    return drawing.split()


def signed(value, bits):
    return value + (1 << (bits - 1))


def signed_width(values):
    """The fewest bits U8g2 needs for these signed numbers."""
    return next(bits for bits in range(1, 9)
                if all(0 <= signed(value, bits) < 1 << bits for value in values))


class BitWriter:
    """U8g2 reads its glyphs bit by bit, the lowest bit of a byte first."""

    def __init__(self):
        self.bits = []

    def write(self, value, count):
        self.bits += [value >> index & 1 for index in range(count)]

    def bytes(self):
        padded = self.bits + [0] * (-len(self.bits) % 8)
        return bytes(sum(bit << index for index, bit in enumerate(padded[at:at + 8]))
                     for at in range(0, len(padded), 8))


def run_lengths(pixels, zero_limit, one_limit):
    """Pairs of unlit and lit pixels, each short enough for its field."""
    pairs = []
    at = 0
    while at < len(pixels):
        zeros = ones = 0
        while at < len(pixels) and pixels[at] == 0 and zeros < zero_limit:
            zeros, at = zeros + 1, at + 1
        while at < len(pixels) and pixels[at] == 1 and ones < one_limit:
            ones, at = ones + 1, at + 1
        pairs.append((zeros, ones))
    return pairs


def glyph(code, drawing, fields):
    zero_bits, one_bits, width_bits, height_bits, x_bits, y_bits, advance_bits = fields
    picture = rows(drawing)
    writer = BitWriter()
    writer.write(len(picture[0]), width_bits)
    writer.write(len(picture), height_bits)
    writer.write(signed(OFFSET_X[code], x_bits), x_bits)
    writer.write(signed(0, y_bits), y_bits)
    writer.write(signed(ADVANCE, advance_bits), advance_bits)
    pixels = [int(pixel == "#") for row in picture for pixel in row]
    pairs = run_lengths(pixels, (1 << zero_bits) - 1, (1 << one_bits) - 1)
    for index, pair in enumerate(pairs):
        # A pair equal to the one before it costs a single bit.
        if index and pair == pairs[index - 1]:
            writer.write(1, 1)
            continue
        if index:
            writer.write(0, 1)
        writer.write(pair[0], zero_bits)
        writer.write(pair[1], one_bits)
    writer.write(0, 1)
    data = writer.bytes()
    return code.to_bytes(2, "big") + bytes([len(data) + 3]) + data


def font(icons=None):
    """The icons in U8g2's font format, with the shortest run-length fields."""
    icons = ICONS if icons is None else icons
    pictures = [rows(drawing) for drawing in icons.values()]
    width = max(len(picture[0]) for picture in pictures)
    height = max(len(picture) for picture in pictures)
    x_bits = signed_width(OFFSET_X.values())
    advance_bits = signed_width([ADVANCE])

    def glyphs(zero_bits, one_bits):
        fields = (zero_bits, one_bits, width.bit_length(), height.bit_length(),
                  x_bits, 1, advance_bits)
        return fields, b"".join(glyph(code, drawing, fields) for code, drawing in sorted(icons.items()))

    fields, body = min((glyphs(zeros, ones) for zeros in range(1, 6) for ones in range(1, 6)),
                       key=lambda candidate: len(candidate[1]))
    header = bytes([len(icons), 0, *fields, width, height, min(OFFSET_X.values()), 0])
    # No ascents, no letters; the codes above 255 start behind the empty table.
    header += bytes(4) + bytes(4) + (2).to_bytes(2, "big")
    empty_table = bytes(2)
    lookup_table = (4).to_bytes(2, "big") + b"\xff\xff"
    return header + empty_table + lookup_table + body + bytes(2)


def c_array(data):
    lines = [", ".join(f"0x{byte:02x}" for byte in data[at:at + 12]) for at in range(0, len(data), 12)]
    return "{\n    " + ",\n    ".join(lines) + ",\n}"


def with_icons(source):
    """iconFonts.cpp with the drawings above as wifiFont."""
    pattern = re.compile(r'(const uint8_t wifiFont\[\] U8G2_FONT_SECTION\("wifiFont"\) =\s*)\{[^}]*\}')
    updated, count = pattern.subn(lambda match: match[1] + c_array(font()), source)
    if count != 1:
        raise ValueError("wifiFont was not found in iconFonts.cpp")
    return updated


if __name__ == "__main__":
    ICON_FONTS.write_text(with_icons(ICON_FONTS.read_text(encoding="utf-8")), encoding="utf-8")
