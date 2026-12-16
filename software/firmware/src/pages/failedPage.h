#ifndef DTT_FAILED_PAGE_H
#define DTT_FAILED_PAGE_H

// How the Failed page (drawFailureScreen) fits a pass/fail segment's failure
// text. The page shows the segment's name in the header, the grade and the
// attempt ("0% - Attempt 1/3") as its title, then the failure text. With the
// failed icon above the title there is room for one line of text only, so a
// longer text goes without the icon and gets three lines; a text that needs
// more than three is shortened at a word and ends with "..." instead of being
// cut wherever the page ends. test/test_text_page_fit checks it with the page
// font.
//
// No Arduino types here, so the native tests can include this header.
#include "textWrap.h"

namespace failedPage {

// funIconsFont glyph drawn above the title when the text has room for it.
constexpr int ICON = 323;

// The title (u8g2_font_helvB08_tr, ascent 8, one line) and the gap
// drawTextPage leaves under it.
constexpr int TITLE_ASCENT = 8;
constexpr int TITLE_GAP = 4;

// Lines of failure text that end above the footer row with and without the
// icon (drawTextPage moves centred content up until its last line does).
constexpr int LINES_WITH_ICON =
    textWrap::linesThatFit(textWrap::PAGE_TOP + textWrap::ICON_HEIGHT +
                           textWrap::ICON_GAP + TITLE_ASCENT + TITLE_GAP);
constexpr int LINES_WITHOUT_ICON =
    textWrap::linesThatFit(textWrap::PAGE_TOP + TITLE_ASCENT + TITLE_GAP);

// The page font has no ellipsis glyph.
constexpr char ELLIPSIS[] = "...";

template <typename Text>
struct Fit {
    bool icon;  // draw ICON above the title
    Text text;  // the text to draw, whole or shortened
};

namespace detail {

template <typename Text>
Text firstChars(const Text& text, int count) {
    Text out;
    for (int i = 0; i < count; ++i) {
        out += text[i];
    }
    return out;
}

inline bool trimmedAtTheEnd(char c) {
    return c == ' ' || c == ',' || c == ';' || c == ':' || c == '-' ||
           c == '.';
}

// `text` without spaces or punctuation at its end, so "..." follows a word.
template <typename Text>
Text withoutTrailingPunctuation(const Text& text) {
    int end = static_cast<int>(text.length());
    while (end > 0 && trimmedAtTheEnd(text[end - 1])) {
        --end;
    }
    return firstChars(text, end);
}

// `text` without its last word, or without its last character when it is
// one word.
template <typename Text>
Text withoutLastWord(const Text& text) {
    int end = static_cast<int>(text.length());
    while (end > 0 && text[end - 1] != ' ') {
        --end;
    }
    if (end == 0) {
        end = static_cast<int>(text.length()) - 1;
    }
    return firstChars(text, end > 0 ? end : 0);
}

}  // namespace detail

// How the Failed page draws `text`, which drawTextPage wraps at `width`
// pixels. `widthOf` returns the drawn width of a string in the page font, or
// a negative number when it cannot tell; then the text is drawn whole without
// the icon, which leaves it the most room.
template <typename Text, typename WidthOf>
Fit<Text> fit(const Text& text, int width, WidthOf widthOf) {
    bool measured = true;
    auto measure = [&](const Text& t) {
        const int w = widthOf(t);
        if (w < 0) {
            measured = false;
        }
        return w;
    };

    Text lines[LINES_WITHOUT_ICON];
    int count = 0;
    textWrap::forEachLine(text, width, measure, [&](const Text& line) {
        if (count < LINES_WITHOUT_ICON) {
            lines[count] = line;
        }
        ++count;
    });

    if (!measured) return {false, text};
    if (count <= LINES_WITH_ICON) return {true, text};
    if (count <= LINES_WITHOUT_ICON) return {false, text};

    // The words of the first lines as they wrapped, then as much of the last
    // line as leaves room for "...".
    Text last = detail::withoutTrailingPunctuation(lines[LINES_WITHOUT_ICON - 1]);
    while (last.length() > 0) {
        Text candidate = last;
        candidate += ELLIPSIS;
        const int w = measure(candidate);
        if (!measured) return {false, text};
        if (w <= width) break;
        last = detail::withoutTrailingPunctuation(detail::withoutLastWord(last));
    }

    Text shortened;
    for (int i = 0; i < LINES_WITHOUT_ICON - 1; ++i) {
        shortened += lines[i];
        shortened += '\n';
    }
    shortened += last;
    shortened += ELLIPSIS;
    return {false, shortened};
}

}  // namespace failedPage

#endif  // DTT_FAILED_PAGE_H
