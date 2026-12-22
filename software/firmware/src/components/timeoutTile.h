#ifndef DTT_TIMEOUT_TILE_H
#define DTT_TIMEOUT_TILE_H

#include <stdint.h>

// The last tile of the footer row (x 120-127, rows 56-63), which the header
// bar (components/HeaderBar.cpp) draws into every page: the page timeout
// counting down as a ring that empties, and the button ring of a page with a
// button hint.
//
// The header bar draws the tile only when what it should show changes. It
// decides that from one reading of `timeout` and `showButton`, records the
// glyph it drew, and hears from the display when a page cleared the footer
// row. Reading the two again for the record, or not hearing of a clear, left
// the ring off for as long as a page was up (researchanddesire/rad-app#3433).
//
// No Arduino types here, so the native tests can include this header.
namespace timeoutTile {

// What the tile can show.
enum class Glyph : uint8_t {
    None,     // blank
    Ghost,    // the button ring; also a timeout of 5 s or more
    Ring0,    // a timeout of 4-5 s left
    Ring25,   // 3-4 s
    Ring50,   // 2-3 s
    Ring75,   // 1-2 s
    Ring100,  // 0.25-1 s
};

// The timeout's step, 0 (5 s or more left) to 6 (under 0.25 s, or none).
constexpr int level(const long timeoutMs) {
    if (timeoutMs >= 5000) return 0;
    if (timeoutMs >= 4000) return 1;
    if (timeoutMs >= 3000) return 2;
    if (timeoutMs >= 2000) return 3;
    if (timeoutMs >= 1000) return 4;
    if (timeoutMs >= 250) return 5;
    return 6;
}

// What the tile shows for a timeout of `timeoutMs` on a page that does or
// does not show a button hint.
constexpr Glyph glyphFor(const long timeoutMs, const bool showButton) {
    switch (level(timeoutMs)) {
        case 0:
            return Glyph::Ghost;
        case 1:
            return Glyph::Ring0;
        case 2:
            return Glyph::Ring25;
        case 3:
            return Glyph::Ring50;
        case 4:
            return Glyph::Ring75;
        case 5:
            return Glyph::Ring100;
        default:
            return showButton ? Glyph::Ghost : Glyph::None;
    }
}

// The glyph the tile holds in the picture.
class OnScreen {
public:
    // Whether the tile has to be drawn to show `wanted`.
    constexpr bool needsDrawing(const Glyph wanted) const {
        return wanted != shown_;
    }

    // The header bar drew `glyph`.
    constexpr void drew(const Glyph glyph) { shown_ = glyph; }

    // A page cleared the footer row: the tile holds no glyph, so whatever is
    // wanted there next is drawn again, even the one it held before.
    constexpr void cleared() { shown_ = Glyph::None; }

    constexpr Glyph shown() const { return shown_; }

private:
    // initDisplay clears the whole panel.
    Glyph shown_ = Glyph::None;
};

}  // namespace timeoutTile

#endif  // DTT_TIMEOUT_TILE_H
