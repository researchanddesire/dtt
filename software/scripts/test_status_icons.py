"""The header icons in the firmware are the drawings in fonts/status_icons.py."""
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent / "fonts"))
import status_icons


HEADER_BAR = Path(__file__).resolve().parents[1] / "firmware/src/components/HeaderBar"


class BitReader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def read(self, count):
        value = 0
        for index in range(count):
            value |= (self.data[self.at >> 3] >> (self.at & 7) & 1) << index
            self.at += 1
        return value

    def read_signed(self, count):
        return self.read(count) - (1 << (count - 1))


def decode(font):
    """Reads a font of codes above 255 the way u8g2_font.c does."""
    zero_bits, one_bits, width_bits, height_bits, x_bits, y_bits, advance_bits = font[2:9]
    at = 23 + int.from_bytes(font[21:23], "big")
    at += int.from_bytes(font[at:at + 2], "big")
    glyphs = {}
    while code := int.from_bytes(font[at:at + 2], "big"):
        size = font[at + 2]
        bits = BitReader(font[at + 3:at + size])
        width, height = bits.read(width_bits), bits.read(height_bits)
        x, y, advance = bits.read_signed(x_bits), bits.read_signed(y_bits), bits.read_signed(advance_bits)
        pixels = ""
        while len(pixels) < width * height:
            run = "." * bits.read(zero_bits) + "#" * bits.read(one_bits)
            pixels += run
            while bits.read(1):
                pixels += run
        glyphs[code] = (x, y, advance, [pixels[row:row + width] for row in range(0, len(pixels), width)])
        at += size
    return glyphs


class StatusIconTests(unittest.TestCase):
    def test_the_firmware_has_the_icons_drawn_here(self):
        source = status_icons.ICON_FONTS.read_text(encoding="utf-8")
        self.assertEqual(source, status_icons.with_icons(source),
                         "run software/scripts/fonts/status_icons.py")

    def test_the_display_library_reads_back_every_drawing(self):
        glyphs = decode(status_icons.font())
        self.assertEqual(set(glyphs), set(status_icons.ICONS))
        for code, (x, y, advance, picture) in glyphs.items():
            with self.subTest(code=hex(code)):
                self.assertEqual(picture, status_icons.rows(status_icons.ICONS[code]))
                self.assertEqual((x, y, advance),
                                 (status_icons.OFFSET_X[code], 0, status_icons.ADVANCE))

    def test_every_icon_the_header_draws_exists(self):
        header = HEADER_BAR.with_suffix(".h").read_text(encoding="utf-8")
        codes = {int(code, 16) for code in re.findall(r"GLYPH_(?:WIFI|BATTERY)_\w+ = (0x[0-9a-f]+);", header)}
        self.assertEqual(codes, set(status_icons.ICONS))

    def test_the_icons_stay_apart_and_on_the_screen(self):
        source = HEADER_BAR.with_suffix(".cpp").read_text(encoding="utf-8")
        starts = {name: 128 - int(left) for left, name in
                  re.findall(r"drawGlyph\(128 - (\d+), 8, icons\.(wifi|battery)\)", source)}
        columns = {"wifi": set(), "battery": set()}
        for code, drawing in status_icons.ICONS.items():
            picture = status_icons.rows(drawing)
            self.assertLessEqual(len(picture), 8)
            self.assertEqual({len(row) for row in picture}, {len(picture[0])})
            name = "battery" if code >= 0xE236 else "wifi"
            first = starts[name] + status_icons.OFFSET_X[code]
            columns[name] |= set(range(first, first + len(picture[0])))
        self.assertLess(max(columns["wifi"]) + 1, min(columns["battery"]))
        self.assertGreaterEqual(min(columns["wifi"]), 104)
        self.assertLess(max(columns["battery"]), 128)


if __name__ == "__main__":
    unittest.main()
