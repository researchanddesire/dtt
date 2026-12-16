#ifndef DTT_FOOTER_LAYOUT_H
#define DTT_FOOTER_LAYOUT_H

// Where setFooter (services/display.cpp) puts the button hints on the footer
// row (rows 56-63). The left hint starts at x 0; the right hint ends a few
// columns before the timeout icon, which owns the last 8-pixel tile (drawn by
// drawTimeoutIcon in components/HeaderBar.cpp at x 120).
//
// Measured with U8g2 2.36.12 on a computer: every timeout glyph lights
// columns 121-127 when drawn at x 120, and the hint font (spleen5x8_mu) gives
// every character a 5-pixel cell whose last column some letters light (T, M,
// W, "-"), so a hint drawn flush against the tile (the old x, 128 - width - 8)
// was one blank column away from the icon and read as part of the word
// (researchanddesire/rad-app#3422).
//
// No Arduino types here, so the native tests can include this header.
namespace footerLayout {

constexpr int DISPLAY_WIDTH = 128;
constexpr int TIMEOUT_TILE_X = DISPLAY_WIDTH - 8;
// The first column a timeout glyph lights.
constexpr int TIMEOUT_ICON_FIRST_COLUMN = TIMEOUT_TILE_X + 1;
// Columns left free between the right hint's last character cell and the
// timeout tile.
constexpr int RIGHT_HINT_MARGIN = 2;

// The x setFooter draws the right hint at, for a hint `textWidth` pixels wide.
constexpr int rightHintX(int textWidth) {
    return TIMEOUT_TILE_X - RIGHT_HINT_MARGIN - textWidth;
}

// The fewest blank columns between the right hint and the timeout icon: the
// hint's last character may light the last column of its cell.
constexpr int rightHintIconGap(int textWidth) {
    return TIMEOUT_ICON_FIRST_COLUMN - (rightHintX(textWidth) + textWidth);
}

// The hints' baseline, and the rows their capitals light above it (58-63).
constexpr int HINT_BASELINE = 64;
constexpr int HINT_CAP_HEIGHT = 6;

// Two hints closer than two character cells read as one: the words inside a
// hint are one cell apart, and on the welcome page of a pairing build "2X BT"
// and "SKIP / HOLD WI-FI" stood only 8 columns apart
// (researchanddesire/rad-app#3434). setFooter draws a divider between them.
constexpr int HINT_CELL_WIDTH = 5;
constexpr int HINT_GAP_WITHOUT_DIVIDER = 2 * HINT_CELL_WIDTH;

// The columns between the left hint's last character cell and the right
// hint's first one.
constexpr int hintGap(int leftWidth, int rightWidth) {
    return rightHintX(rightWidth) - leftWidth;
}

constexpr bool hintsNeedDivider(int leftWidth, int rightWidth) {
    return leftWidth > 0 && rightWidth > 0 &&
           hintGap(leftWidth, rightWidth) < HINT_GAP_WITHOUT_DIVIDER;
}

// The divider's column: the middle of the gap, the extra column of an even
// gap on the right side, before the right hint's first character, which may
// light the first column of its cell.
constexpr int hintDividerX(int leftWidth, int rightWidth) {
    return leftWidth + (hintGap(leftWidth, rightWidth) - 1) / 2;
}

}  // namespace footerLayout

#endif  // DTT_FOOTER_LAYOUT_H
