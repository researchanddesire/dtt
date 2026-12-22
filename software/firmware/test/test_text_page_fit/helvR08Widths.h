#ifndef DTT_TEST_HELVR08_WIDTHS_H
#define DTT_TEST_HELVR08_WIDTHS_H

#include <string>

// Glyph metrics of u8g2_font_helvR08_tr (olikraus/U8g2 2.36.12; the font and
// u8g2_font.c are unchanged in 2.36.18, the version platformio.ini pins),
// read with u8g2_GetGlyphWidth, and the string width u8g2_GetStrWidth
// computes from them: the advance of every character except
// the last, which counts its drawn width and x offset instead, plus the first
// character's x offset when it is positive (U8G2_BALANCED_STR_WIDTH_CALCULATION,
// on by default).
namespace helvR08 {

struct Glyph {
    int advance;
    int width;
    int xOffset;
};

constexpr Glyph GLYPHS[] = {
    {3, 0, 0},  // ' '
    {3, 1, 1},  // '!'
    {4, 3, 1},  // '"'
    {6, 6, 0},  // '#'
    {6, 5, 0},  // '$'
    {9, 8, 0},  // '%'
    {8, 6, 1},  // '&'
    {2, 1, 0},  // '\''
    {4, 3, 0},  // '('
    {4, 3, 1},  // ')'
    {4, 3, 0},  // '*'
    {6, 5, 0},  // '+'
    {3, 2, 0},  // ','
    {4, 3, 0},  // '-'
    {3, 1, 1},  // '.'
    {3, 3, 0},  // '/'
    {6, 5, 0},  // '0'
    {6, 2, 1},  // '1'
    {6, 5, 0},  // '2'
    {6, 5, 0},  // '3'
    {6, 5, 0},  // '4'
    {6, 5, 0},  // '5'
    {6, 5, 0},  // '6'
    {6, 5, 0},  // '7'
    {6, 5, 0},  // '8'
    {6, 5, 0},  // '9'
    {3, 1, 1},  // ':'
    {3, 2, 0},  // ';'
    {6, 3, 1},  // '<'
    {5, 4, 0},  // '='
    {6, 3, 1},  // '>'
    {6, 4, 1},  // '?'
    {11, 10, 0},  // '@'
    {7, 7, 0},  // 'A'
    {7, 5, 1},  // 'B'
    {8, 6, 1},  // 'C'
    {8, 6, 1},  // 'D'
    {7, 5, 1},  // 'E'
    {6, 5, 1},  // 'F'
    {8, 6, 1},  // 'G'
    {8, 6, 1},  // 'H'
    {3, 1, 1},  // 'I'
    {5, 4, 0},  // 'J'
    {7, 5, 1},  // 'K'
    {6, 4, 1},  // 'L'
    {9, 7, 1},  // 'M'
    {8, 6, 1},  // 'N'
    {8, 6, 1},  // 'O'
    {7, 5, 1},  // 'P'
    {8, 7, 1},  // 'Q'
    {7, 5, 1},  // 'R'
    {7, 5, 1},  // 'S'
    {5, 5, 0},  // 'T'
    {8, 6, 1},  // 'U'
    {7, 7, 0},  // 'V'
    {9, 9, 0},  // 'W'
    {7, 5, 1},  // 'X'
    {7, 7, 0},  // 'Y'
    {7, 5, 1},  // 'Z'
    {3, 2, 1},  // '['
    {3, 3, 0},  // '\\'
    {3, 2, 0},  // ']'
    {6, 5, 0},  // '^'
    {6, 6, 0},  // '_'
    {3, 2, 0},  // '`'
    {5, 5, 0},  // 'a'
    {6, 5, 0},  // 'b'
    {5, 4, 0},  // 'c'
    {6, 5, 0},  // 'd'
    {5, 4, 0},  // 'e'
    {4, 4, 0},  // 'f'
    {6, 5, 0},  // 'g'
    {6, 5, 0},  // 'h'
    {2, 1, 0},  // 'i'
    {2, 2, -1},  // 'j'
    {5, 4, 0},  // 'k'
    {2, 1, 0},  // 'l'
    {8, 7, 0},  // 'm'
    {6, 5, 0},  // 'n'
    {6, 5, 0},  // 'o'
    {6, 5, 0},  // 'p'
    {6, 5, 0},  // 'q'
    {4, 3, 0},  // 'r'
    {5, 4, 0},  // 's'
    {4, 3, 0},  // 't'
    {5, 4, 0},  // 'u'
    {6, 5, 0},  // 'v'
    {8, 7, 0},  // 'w'
    {6, 5, 0},  // 'x'
    {5, 5, -1},  // 'y'
    {5, 4, 0},  // 'z'
    {3, 3, 0},  // '{'
    {3, 1, 1},  // '|'
    {3, 3, 0},  // '}'
    {7, 6, 0},  // '~'
};

// The width of `text` in the font whose glyphs (' ' to '~') are `glyphs`.
inline int strWidthIn(const Glyph* glyphs, const std::string& text) {
    int width = 0;
    const Glyph* first = nullptr;
    const Glyph* last = nullptr;
    for (const char c : text) {
        if (c < ' ' || c > '~') continue;
        last = &glyphs[c - ' '];
        if (first == nullptr) first = last;
        width += last->advance;
    }
    if (last != nullptr && last->width != 0) {
        width += last->width + last->xOffset - last->advance;
        if (first->xOffset > 0) width += first->xOffset;
    }
    return width;
}

inline int strWidth(const std::string& text) { return strWidthIn(GLYPHS, text); }

}  // namespace helvR08

#endif  // DTT_TEST_HELVR08_WIDTHS_H
