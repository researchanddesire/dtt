#ifndef DTT_TEST_HELVB10_HEX_WIDTHS_H
#define DTT_TEST_HELVB10_HEX_WIDTHS_H

#include <string>

// Glyph metrics of the capital hex digits in u8g2_font_helvB10_tr, the pairing
// page's font for the Trainer ID (olikraus/U8g2 2.36.12, the version
// platformio.ini pins), and the string width u8g2_GetStrWidth computes from
// them. test/test_text_page_fit/helvR08Widths.h explains the rule.
namespace helvB10 {

struct Glyph {
    int advance;
    int width;
    int xOffset;
};

constexpr char HEX_DIGITS[] = "0123456789ABCDEF";

constexpr Glyph GLYPHS[] = {
    {8, 7, 0},    // '0'
    {8, 4, 1},    // '1'
    {8, 7, 0},    // '2'
    {8, 7, 0},    // '3'
    {8, 8, 0},    // '4'
    {8, 7, 0},    // '5'
    {8, 7, 0},    // '6'
    {8, 7, 0},    // '7'
    {8, 7, 0},    // '8'
    {8, 7, 0},    // '9'
    {10, 10, 0},  // 'A'
    {10, 8, 1},   // 'B'
    {11, 9, 1},   // 'C'
    {11, 9, 1},   // 'D'
    {9, 7, 1},    // 'E'
    {9, 7, 1},    // 'F'
};

inline int strWidth(const std::string& hex) {
    if (hex.empty()) return 0;
    const auto glyph = [](char digit) {
        return GLYPHS[std::string(HEX_DIGITS).find(digit)];
    };
    int width = glyph(hex.front()).xOffset;
    for (const char digit : hex) width += glyph(digit).advance;
    const Glyph last = glyph(hex.back());
    return width - last.advance + last.width + last.xOffset;
}

}  // namespace helvB10

#endif  // DTT_TEST_HELVB10_HEX_WIDTHS_H
