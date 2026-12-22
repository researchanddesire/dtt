#ifndef DTT_TITLED_PAGE_H
#define DTT_TITLED_PAGE_H

// How a text page fits its title: a session's, toy's or segment's name, with
// a tagline, a text or both under it. Under an icon the page has room for two
// lines in all, so a name of two lines pushed the line under it into the
// footer row, where the page does not show it (researchanddesire/rad-app#3517).
// Now a page whose lines do not fit under its icon goes without the icon, and
// a title too long even for that is shortened at a word and ends with "...".
// test/test_text_page_fit checks it with the fonts' widths.
//
// No Arduino types here, so the native tests can include this header.
#include "textShorten.h"
#include "textWrap.h"

namespace titledPage {

// The rows drawTextPage leaves under the title and under the tagline. The
// title's font (u8g2_font_helvB08_tr) has the ascent and line step of the page
// font, so textWrap::blockHeight measures both.
constexpr int TITLE_GAP = 4;
constexpr int TAGLINE_GAP = 2;

// Rows from the first row of a page's content to its last baseline.
constexpr int contentHeight(bool icon, int titleLines, int taglineLines,
                            int textLines) {
    int height = icon ? textWrap::ICON_HEIGHT + textWrap::ICON_GAP : 0;
    height += textWrap::blockHeight(titleLines);
    if (taglineLines > 0) {
        height += TITLE_GAP + textWrap::blockHeight(taglineLines);
    }
    if (textLines > 0) {
        height += (taglineLines > 0 ? TAGLINE_GAP : TITLE_GAP) +
                  textWrap::blockHeight(textLines);
    }
    return height;
}

constexpr bool fits(bool icon, int titleLines, int taglineLines,
                    int textLines) {
    return contentHeight(icon, titleLines, taglineLines, textLines) <=
           textWrap::FOOTER_TOP - textWrap::TEXT_DESCENT - textWrap::PAGE_TOP;
}

template <typename Text>
struct Fit {
    bool icon;   // draw the page's icon
    Text title;  // the title to draw, whole or shortened
};

// How a page draws `title` above a tagline of `taglineLines` lines and a text
// of `textLines` lines (0 for one the page does not have). `icon` says whether
// the page has an icon; `widthOf` returns the drawn width of a string in the
// title's font.
template <typename Text, typename WidthOf>
Fit<Text> fit(const Text& title, bool icon, int taglineLines, int textLines,
              int width, WidthOf widthOf) {
    // At least one line, whatever stands under it.
    int room = 1;
    while (fits(false, room + 1, taglineLines, textLines)) {
        ++room;
    }
    int lines = 0;
    const Text shown =
        textShorten::toLines(title, room, width, widthOf, lines);
    return {icon && fits(true, lines, taglineLines, textLines), shown};
}

}  // namespace titledPage

#endif  // DTT_TITLED_PAGE_H
