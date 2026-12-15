#ifndef DTT_DISPLAY_AREAS_H
#define DTT_DISPLAY_AREAS_H

#include <stdint.h>

// The parts of the 128x64 screen that services/display.cpp clears and sends
// on their own: the status icons and the header text on the top row, the
// timeout icon and the button hint on the footer row, and the page between
// them. Logical coordinates (as drawn, after the 180 degree rotation), whole
// 8x8 tiles, so each part's refresh sends exactly that part.
//
// U8g2's clearBuffer() wipes the whole frame buffer and ignores the clip
// window. The clear helpers used to call it with a clip window set, so every
// clear (the header bar clears its icons and the timeout icon every second)
// emptied the whole buffer while only the cleared part was sent: the panel
// kept the page, the buffer lost it, and the development USB screen capture,
// which copies the buffer, showed blank pages
// (researchanddesire/rad-app#3424). clear() blanks only the area.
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

// Whether clearing `area` takes the status icons (Wi-Fi, battery) out of the
// frame buffer. A page that clears the top row (clearPage with the header)
// sends the header text but not the icon tiles, so the panel keeps the icons
// while the buffer loses them: the header bar then draws them again.
constexpr bool coversStatusIcons(const Area &area) {
    return area.x0 < ICONS.x1 && ICONS.x0 < area.x1 && area.y0 < ICONS.y1 &&
           ICONS.y0 < area.y1;
}

// Blanks `area` in the frame buffer and leaves the clip window on it, as the
// clear helpers always have: what is drawn next, until the next
// setMaxClipWindow, stays inside the area. Everything outside it keeps its
// pixels, so the buffer goes on matching the panel.
//
// A template over the drawing surface (U8g2 in the firmware, a test canvas in
// the native tests).
template <typename Canvas>
void clear(Canvas &canvas, const Area &area) {
    canvas.setClipWindow(area.x0, area.y0, area.x1, area.y1);
    const uint8_t color = canvas.getDrawColor();
    canvas.setDrawColor(0);
    canvas.drawBox(area.x0, area.y0, area.x1 - area.x0, area.y1 - area.y0);
    canvas.setDrawColor(color);
}

}  // namespace displayAreas

#endif  // DTT_DISPLAY_AREAS_H
