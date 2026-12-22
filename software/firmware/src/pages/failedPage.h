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
#include "textShorten.h"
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

using textShorten::ELLIPSIS;

template <typename Text>
struct Fit {
    bool icon;  // draw ICON above the title
    Text text;  // the text to draw, whole or shortened
};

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

    int count = 0;
    const Text shown =
        textShorten::toLines(text, LINES_WITHOUT_ICON, width, measure, count);
    if (!measured) return {false, text};
    return {count <= LINES_WITH_ICON, shown};
}

}  // namespace failedPage

#endif  // DTT_FAILED_PAGE_H
