#ifndef DTT_TEXT_WRAP_H
#define DTT_TEXT_WRAP_H

// How the text pages break text into lines, and how many lines of the page
// font fit under an icon. drawWrappedText and calculateWrappedTextLines
// (services/display.cpp) use the same rule, and test/test_text_page_fit checks
// the page text against it with the page font's glyph widths.
//
// No Arduino types here, so the native tests can include this header.
namespace textWrap {

// Calls onLine for each line `text` breaks into at `maxWidth` pixels. Words
// are split at spaces; '\n', and a literal backslash followed by 'n', end a
// line. A word wider than the line stays on a line of its own. `widthOf`
// returns the drawn width of a string in pixels.
template <typename Text, typename WidthOf, typename OnLine>
void forEachLine(const Text& text, int maxWidth, WidthOf widthOf,
                 OnLine onLine) {
    Text word;
    Text line;
    const auto textLen = text.length();

    for (decltype(text.length()) i = 0; i < textLen; ++i) {
        if (text[i] == '\\' && i + 1 < textLen && text[i + 1] == 'n') {
            if (word.length() > 0) {
                if (line.length() > 0) {
                    line += ' ';
                }
                line += word;
            }
            onLine(line);
            line = Text();
            word = Text();
            i++;  // Skip the 'n'
            continue;
        }
        const char c = text[i];
        if (c == ' ' || c == '\n' || i == textLen - 1) {
            if (i == textLen - 1 && c != ' ' && c != '\n') {
                word += c;
            }
            Text testLine = line;
            if (testLine.length() > 0) {
                testLine += ' ';
            }
            testLine += word;
            if (widthOf(testLine) > maxWidth && line.length() > 0) {
                onLine(line);
                line = word;
            } else {
                if (line.length() > 0) {
                    line += ' ';
                }
                line += word;
            }
            word = Text();
            if (c == '\n') {
                onLine(line);
                line = Text();
            }
        } else {
            word += c;
        }
    }
    if (line.length() > 0) {
        onLine(line);
    }
}

// The page between the header row and the footer row (the button hint).
constexpr int PAGE_TOP = 8;
constexpr int FOOTER_TOP = 56;

// u8g2_font_helvR08_tr, the page font: ascent, descent below the baseline,
// and the step from one line's baseline to the next (getMaxCharHeight). A
// line drawn at baseline b covers rows b - 9 to b + 1 (descent 2 counts row
// b - 1 as the first row of letters without descenders).
constexpr int TEXT_ASCENT = 8;
constexpr int TEXT_DESCENT = 2;
constexpr int TEXT_LINE_STEP = 11;

// Rows from the first row of `lines` lines of text to their last baseline.
constexpr int blockHeight(int lines) {
    return lines > 0 ? TEXT_ASCENT + (lines - 1) * TEXT_LINE_STEP : 0;
}

// funIconsFont glyphs are 21 rows tall; drawTextPage leaves 4 rows under one.
constexpr int ICON_HEIGHT = 21;
constexpr int ICON_GAP = 4;

// Lines of page text that end above the footer row when the text starts at
// row `top` (drawWrappedText puts the first baseline one ascent below it).
constexpr int linesThatFit(int top) {
    int lines = 0;
    for (int baseline = top + TEXT_ASCENT;
         baseline + TEXT_DESCENT - 1 < FOOTER_TOP;
         baseline += TEXT_LINE_STEP) {
        lines++;
    }
    return lines;
}

// A text page with an icon and no title or tagline: two lines.
constexpr int LINES_UNDER_ICON =
    linesThatFit(PAGE_TOP + ICON_HEIGHT + ICON_GAP);

// The row a centred page starts its content at (drawTextPage with center),
// for content `height` rows from its first row to its last baseline
// (calculateContentHeight). Centred on row 32, then moved up until the last
// line's descenders end above the footer row, but never into the header row.
// Centring alone put the last baseline of 45 or 46 rows of content on row 55,
// and the lowest row of g, p and y on row 56, which the page does not send.
constexpr int PAGE_CENTRE = (PAGE_TOP + FOOTER_TOP) / 2;
constexpr int centredTop(int height) {
    const int centred = PAGE_CENTRE - height / 2;
    const int lowest = FOOTER_TOP - TEXT_DESCENT - height;
    const int top = centred < lowest ? centred : lowest;
    return top < PAGE_TOP ? PAGE_TOP : top;
}

}  // namespace textWrap

#endif  // DTT_TEXT_WRAP_H
