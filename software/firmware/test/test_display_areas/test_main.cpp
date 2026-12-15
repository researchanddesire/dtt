#include <unity.h>

#include <array>
#include <cstdint>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/displayAreas.h"

void setUp() {}
void tearDown() {}

namespace {

using displayAreas::Area;

// A 128x64 one-bit canvas with the U8g2 calls displayAreas::clear() makes,
// in logical coordinates. As in U8g2 2.36.12: drawBox draws only inside the
// clip window, in draw colour 0 (clear), 1 (set) or 2 (XOR); clearBuffer
// empties the whole buffer and ignores the clip window (u8g2_ClearBuffer is a
// memset of the tile buffer).
class Canvas {
public:
    void setClipWindow(int x0, int y0, int x1, int y1) {
        clip_ = Area{x0, y0, x1, y1};
    }
    void setMaxClipWindow() { clip_ = FULL; }
    uint8_t getDrawColor() const { return color_; }
    void setDrawColor(uint8_t color) { color_ = color; }
    void drawBox(int x, int y, int w, int h) {
        for (int py = y; py < y + h; ++py) {
            for (int px = x; px < x + w; ++px) {
                if (!inside(clip_, px, py)) continue;
                bool &pixel = pixels_[py][px];
                pixel = color_ == 2 ? !pixel : color_ == 1;
            }
        }
    }
    void clearBuffer() {
        for (auto &row : pixels_) row.fill(false);
    }

    bool on(int x, int y) const { return pixels_[y][x]; }
    // Lights every pixel, whatever the clip window and colour.
    void fill() {
        for (auto &row : pixels_) row.fill(true);
    }

    static bool inside(const Area &a, int x, int y) {
        return x >= a.x0 && x < a.x1 && y >= a.y0 && y < a.y1;
    }
    static constexpr Area FULL{0, 0, displayAreas::WIDTH,
                               displayAreas::HEIGHT};

private:
    std::array<std::array<bool, displayAreas::WIDTH>, displayAreas::HEIGHT>
        pixels_{};
    Area clip_ = FULL;
    uint8_t color_ = 1;
};

const Area NAMED[] = {displayAreas::ICONS, displayAreas::HEADER,
                      displayAreas::TIMEOUT, displayAreas::FOOTER};

std::array<Area, 8> everyArea() {
    return {displayAreas::ICONS,
            displayAreas::HEADER,
            displayAreas::TIMEOUT,
            displayAreas::FOOTER,
            displayAreas::page(false, false),
            displayAreas::page(true, false),
            displayAreas::page(false, true),
            displayAreas::page(true, true)};
}

// The areas the screen is cut into: the top row (header, icons), the page
// rows, and the footer row (hint, timeout icon).
int areasCovering(int x, int y) {
    int count = Canvas::inside(displayAreas::page(false, false), x, y) ? 1 : 0;
    for (const Area &a : NAMED) count += Canvas::inside(a, x, y) ? 1 : 0;
    return count;
}

// Lights a few pixels in each part, as a text page with its header, hint,
// icons and timeout icon does.
void drawAWholeScreen(Canvas &canvas) {
    canvas.setMaxClipWindow();
    canvas.setDrawColor(1);
    canvas.drawBox(0, 1, 40, 6);     // header text
    canvas.drawBox(106, 1, 20, 6);   // Wi-Fi and battery icons
    canvas.drawBox(10, 20, 100, 9);  // page text
    canvas.drawBox(0, 57, 30, 6);    // left hint
    canvas.drawBox(90, 57, 26, 6);   // right hint
    canvas.drawBox(121, 57, 7, 7);   // timeout icon
}

std::array<std::array<bool, displayAreas::WIDTH>, displayAreas::HEIGHT>
snapshot(const Canvas &canvas) {
    std::array<std::array<bool, displayAreas::WIDTH>, displayAreas::HEIGHT> s{};
    for (int y = 0; y < displayAreas::HEIGHT; ++y)
        for (int x = 0; x < displayAreas::WIDTH; ++x) s[y][x] = canvas.on(x, y);
    return s;
}

}  // namespace

// Each area is whole 8x8 tiles on the screen, so the refresh that follows a
// clear sends exactly the cleared area.
void test_areas_are_whole_tiles_on_the_screen() {
    for (const Area &a : everyArea()) {
        TEST_ASSERT_EQUAL(0, a.x0 % 8);
        TEST_ASSERT_EQUAL(0, a.y0 % 8);
        TEST_ASSERT_EQUAL(0, a.x1 % 8);
        TEST_ASSERT_EQUAL(0, a.y1 % 8);
        TEST_ASSERT_TRUE(a.x0 >= 0 && a.x0 < a.x1 && a.x1 <= 128);
        TEST_ASSERT_TRUE(a.y0 >= 0 && a.y0 < a.y1 && a.y1 <= 64);
    }
}

// Header, icons, page, hint and timeout icon cover every pixel exactly once.
void test_the_areas_cut_the_screen_without_overlap() {
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 128; ++x) TEST_ASSERT_EQUAL(1, areasCovering(x, y));
}

// clearPage's flags add the whole footer row and the whole top row.
void test_page_areas() {
    const Area page = displayAreas::page(false, false);
    TEST_ASSERT_EQUAL(8, page.y0);
    TEST_ASSERT_EQUAL(56, page.y1);
    for (int y = 0; y < 64; ++y) {
        for (int x = 0; x < 128; ++x) {
            const bool top = y < 8, footerRow = y >= 56;
            TEST_ASSERT_EQUAL(!top && !footerRow,
                              Canvas::inside(page, x, y));
            TEST_ASSERT_EQUAL(!top, Canvas::inside(
                                        displayAreas::page(true, false), x, y));
            TEST_ASSERT_EQUAL(!footerRow,
                              Canvas::inside(displayAreas::page(false, true),
                                             x, y));
            TEST_ASSERT_TRUE(Canvas::inside(displayAreas::page(true, true), x, y));
        }
    }
}

// Every clear blanks its area and nothing else.
void test_each_clear_keeps_every_pixel_outside_its_area() {
    for (const Area &a : everyArea()) {
        Canvas canvas;
        canvas.fill();
        displayAreas::clear(canvas, a);
        for (int y = 0; y < 64; ++y)
            for (int x = 0; x < 128; ++x)
                TEST_ASSERT_EQUAL(!Canvas::inside(a, x, y), canvas.on(x, y));
    }
}

// What blanked the USB capture (researchanddesire/rad-app#3424): the header
// bar clears and redraws its icons and the timeout icon every second while a
// page is up. The page, its header and its hint must stay in the buffer.
void test_header_bar_updates_keep_the_page_in_the_buffer() {
    Canvas canvas;
    drawAWholeScreen(canvas);
    const auto before = snapshot(canvas);

    displayAreas::clear(canvas, displayAreas::ICONS);
    canvas.drawBox(106, 1, 20, 6);
    canvas.setMaxClipWindow();
    displayAreas::clear(canvas, displayAreas::TIMEOUT);
    canvas.drawBox(121, 57, 7, 7);
    canvas.setMaxClipWindow();

    TEST_ASSERT_TRUE(before == snapshot(canvas));
}

// The old helpers' clearBuffer: the same updates leave only the icons.
void test_clear_buffer_would_lose_the_page() {
    Canvas canvas;
    drawAWholeScreen(canvas);
    canvas.setClipWindow(displayAreas::TIMEOUT.x0, displayAreas::TIMEOUT.y0,
                         displayAreas::TIMEOUT.x1, displayAreas::TIMEOUT.y1);
    canvas.clearBuffer();
    TEST_ASSERT_FALSE(canvas.on(10, 20));  // page text gone from the buffer
    TEST_ASSERT_FALSE(canvas.on(0, 1));    // header text gone
    TEST_ASSERT_FALSE(canvas.on(0, 57));   // hint gone
}

// A page, a header and a hint each redraw their own area: clearing one keeps
// the others (setHeader and setFooter run before clearPage on text pages).
void test_page_clear_keeps_header_and_hint() {
    Canvas canvas;
    drawAWholeScreen(canvas);
    displayAreas::clear(canvas, displayAreas::page(false, false));
    TEST_ASSERT_TRUE(canvas.on(0, 1));     // header text
    TEST_ASSERT_TRUE(canvas.on(106, 1));   // icons
    TEST_ASSERT_TRUE(canvas.on(0, 57));    // left hint
    TEST_ASSERT_TRUE(canvas.on(121, 57));  // timeout icon
    TEST_ASSERT_FALSE(canvas.on(10, 20));  // page text cleared
}

// The clip window stays on the cleared area, so what is drawn next stays
// inside it (a page's text cannot run onto the hint row).
void test_drawing_after_a_clear_stays_inside_the_area() {
    for (const Area &a : everyArea()) {
        Canvas canvas;
        displayAreas::clear(canvas, a);
        canvas.drawBox(0, 0, 128, 64);
        for (int y = 0; y < 64; ++y)
            for (int x = 0; x < 128; ++x)
                TEST_ASSERT_EQUAL(Canvas::inside(a, x, y), canvas.on(x, y));
    }
}

// The draw colour is the caller's again after a clear.
void test_clear_restores_the_draw_colour() {
    for (const uint8_t color : {0, 1, 2}) {
        Canvas canvas;
        canvas.setDrawColor(color);
        displayAreas::clear(canvas, displayAreas::FOOTER);
        TEST_ASSERT_EQUAL(color, canvas.getDrawColor());
    }
}

// Only a page clear that takes the top row takes the status icons out of the
// buffer (the QR pages and the clear between states); the header bar then
// draws them again. Page, header text, hint and timeout clears keep them.
void test_only_top_row_page_clears_take_the_icons() {
    TEST_ASSERT_TRUE(displayAreas::coversStatusIcons(displayAreas::page(true, true)));
    TEST_ASSERT_TRUE(displayAreas::coversStatusIcons(displayAreas::page(false, true)));
    TEST_ASSERT_FALSE(displayAreas::coversStatusIcons(displayAreas::page(true, false)));
    TEST_ASSERT_FALSE(displayAreas::coversStatusIcons(displayAreas::page(false, false)));
    TEST_ASSERT_FALSE(displayAreas::coversStatusIcons(displayAreas::HEADER));
    TEST_ASSERT_FALSE(displayAreas::coversStatusIcons(displayAreas::FOOTER));
    TEST_ASSERT_FALSE(displayAreas::coversStatusIcons(displayAreas::TIMEOUT));
    TEST_ASSERT_TRUE(displayAreas::coversStatusIcons(displayAreas::ICONS));
    // Checked against the pixels: an area covers the icons exactly when
    // clearing it turns an icon pixel off.
    for (const Area &a : everyArea()) {
        Canvas canvas;
        drawAWholeScreen(canvas);
        displayAreas::clear(canvas, a);
        TEST_ASSERT_EQUAL(displayAreas::coversStatusIcons(a), !canvas.on(106, 1));
    }
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_areas_are_whole_tiles_on_the_screen);
    RUN_TEST(test_the_areas_cut_the_screen_without_overlap);
    RUN_TEST(test_page_areas);
    RUN_TEST(test_each_clear_keeps_every_pixel_outside_its_area);
    RUN_TEST(test_header_bar_updates_keep_the_page_in_the_buffer);
    RUN_TEST(test_clear_buffer_would_lose_the_page);
    RUN_TEST(test_page_clear_keeps_header_and_hint);
    RUN_TEST(test_drawing_after_a_clear_stays_inside_the_area);
    RUN_TEST(test_clear_restores_the_draw_colour);
    RUN_TEST(test_only_top_row_page_clears_take_the_icons);
    return UNITY_END();
}
