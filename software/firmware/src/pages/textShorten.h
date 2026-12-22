#ifndef DTT_TEXT_SHORTEN_H
#define DTT_TEXT_SHORTEN_H

// Shortens a text that needs more lines than its page has room for: it ends
// at a word, with "...", instead of being cut wherever the page ends. The
// Failed page (failedPage.h) and the pages with a title (titledPage.h) use it.
//
// No Arduino types here, so the native tests can include this header.
#include "textWrap.h"

namespace textShorten {

// The page fonts have no ellipsis glyph.
constexpr char ELLIPSIS[] = "...";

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

// `text` in at most `maxLines` lines (one or more) of `width` pixels: whole
// when it fits, otherwise its first lines as they wrapped, the last of them
// cut at a word to leave room for "...". `count` is set to the lines the whole
// text needs. `widthOf` returns the drawn width of a string in the font the
// text is drawn in.
template <typename Text, typename WidthOf>
Text toLines(const Text& text, int maxLines, int width, WidthOf widthOf,
             int& count) {
    Text shortened;
    Text last;
    count = 0;
    textWrap::forEachLine(text, width, widthOf, [&](const Text& line) {
        ++count;
        if (count < maxLines) {
            shortened += line;
            shortened += '\n';
        } else if (count == maxLines) {
            last = line;
        }
    });
    if (count <= maxLines) return text;

    last = detail::withoutTrailingPunctuation(last);
    while (last.length() > 0) {
        Text candidate = last;
        candidate += ELLIPSIS;
        if (widthOf(candidate) <= width) break;
        last = detail::withoutTrailingPunctuation(detail::withoutLastWord(last));
    }
    shortened += last;
    shortened += ELLIPSIS;
    return shortened;
}

}  // namespace textShorten

#endif  // DTT_TEXT_SHORTEN_H
