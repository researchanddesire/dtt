#ifndef DTT_DISPLAY_AREAS_H
#define DTT_DISPLAY_AREAS_H

#include <stdint.h>
#include <string.h>

// The parts of the 128x64 screen that services/display.cpp clears on their
// own: the status icons and the header text on the top row, the timeout icon
// and the button hint on the footer row, and the page between them. Logical
// coordinates (as drawn, after the 180 degree rotation), whole 8x8 tiles.
//
// U8g2's clearBuffer() wipes the whole frame buffer and ignores the clip
// window, so a part is never cleared with it: the buffer would lose what the
// other parts show (researchanddesire/rad-app#3424).
//
// No Arduino types here, so the native tests can include this header.
namespace displayAreas {

constexpr int WIDTH = 128;
constexpr int HEIGHT = 64;
constexpr int ROW = 8;  // the top and footer rows are one tile high
constexpr int ICON_TILES = 3;
constexpr int TIMEOUT_TILES = 1;

// x0/y0 inclusive, x1/y1 exclusive, as U8g2's setClipWindow takes them.
struct Area {
    int x0;
    int y0;
    int x1;
    int y1;
};

constexpr Area ICONS{WIDTH - 8 * ICON_TILES, 0, WIDTH, ROW};
constexpr Area HEADER{0, 0, WIDTH - 8 * ICON_TILES, ROW};
constexpr Area TIMEOUT{WIDTH - 8 * TIMEOUT_TILES, HEIGHT - ROW, WIDTH, HEIGHT};
constexpr Area FOOTER{0, HEIGHT - ROW, WIDTH - 8 * TIMEOUT_TILES, HEIGHT};

// The page rows, and with them the whole footer row (hint and timeout icon)
// and the whole top row (header and icons) when asked for.
constexpr Area page(const bool includeFooter, const bool includeHeader) {
    return Area{0, includeHeader ? 0 : ROW, WIDTH,
                includeFooter ? HEIGHT : HEIGHT - ROW};
}

// Blanks `area` in the frame buffer and leaves the clip window on it: what is
// drawn next, until the next setMaxClipWindow, stays inside the area.
//
// The areas are whole tiles, so this writes the buffer's bytes: every play
// frame clears the page, and U8g2's drawBox sets those 7000 pixels one by one.
// The buffer is the panel's: eight rows of 128 bytes, a byte for eight pixels
// of one column, turned by 180 degrees from the logical picture (U8G2_R2).
//
// A template over the drawing surface (U8g2 in the firmware, a test canvas in
// the native tests).
template <typename Canvas>
void clear(Canvas &canvas, const Area &area) {
    canvas.setClipWindow(area.x0, area.y0, area.x1, area.y1);
    uint8_t *const buffer = canvas.getBufferPtr();
    for (int y = area.y0; y < area.y1; y += ROW) {
        memset(buffer + (HEIGHT / ROW - 1 - y / ROW) * WIDTH + WIDTH - area.x1,
               0, area.x1 - area.x0);
    }
}

}  // namespace displayAreas

#endif  // DTT_DISPLAY_AREAS_H
