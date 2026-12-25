#include "display.h"
#include "capturedDisplay.h"
#include "displayAreas.h"
#include "display_diff.h"
#include "panelBus.h"
#include "radPerf.h"
#include "pages/footerLayout.h"
#include "pages/textWrap.h"

#include <esp_log.h>

#include "constants/strings.h"
#include "footerHint.h"

static auto TAG = "DISPLAY";
U8G2_SSD1306_128X64_NONAME_F_HW_I2C display(U8G2_R2, OLED_RESET, /* clock=*/22,
                                            /* data=*/21);
SemaphoreHandle_t displayMutex = nullptr;

std::atomic<long> timeout{0};
bool showButton = false;

namespace {
// What the panel holds. Compared with U8g2's buffer on every flush.
uint8_t shown[display_diff::frameBytes];
// Rows the panel may not hold as `shown` says: a transfer failed. Bit 0 is
// buffer row 0. All of them until the first flush.
uint8_t unknownRows = 0xFF;
int scrubSlot = 0;
StatusOverlay overlay = nullptr;
// What page clears have taken out of the buffer since the last flush, which
// the overlay draws again.
bool iconsCleared = false;
bool timeoutCleared = false;

bool sendTiles(const int row, const int column, const int count) {
    display.updateDisplayArea(column, row, count, 1);
    if (panelBus::takeFailure()) {
        unknownRows |= 1u << row;
        return false;
    }
    const int offset =
        row * display_diff::rowBytes + column * display_diff::tileBytes;
    memcpy(shown + offset, display.getBufferPtr() + offset,
           count * display_diff::tileBytes);
    return true;
}
}  // namespace

#ifdef VERSIONDEV
DisplayStats displayStats;
#endif

void initDisplay() {
    ESP_LOGI(TAG, "Initializing display...");
    if (displayMutex == nullptr) {
        displayMutex = xSemaphoreCreateMutex();
        if (displayMutex == nullptr) {
            ESP_LOGE(TAG, "Failed to create display mutex");
        }
    }
    display.begin();
    display.setI2CAddress(0x3C << 1);  // 0x3C is common for 128x64 OLEDs
    display.setPowerSave(0);
    display.setContrast(255);
    // U8g2 has started the bus and set the panel up; pictures go its way.
    panelBus::install(display.getU8x8());
    display.clearBuffer();
    flushDisplay();
#ifdef VERSIONDEV
    startScreenCaptureConsole();
#endif

    ESP_LOGI(TAG, "Display initialization complete.");
}

void setStatusOverlay(const StatusOverlay draw) { overlay = draw; }

void flushDisplay() {
    if (overlay != nullptr) overlay(iconsCleared, timeoutCleared);
    iconsCleared = timeoutCleared = false;
    display.setMaxClipWindow();
    // Test Rig builds count and time the pictures that reach the panel.
    RadPerfDraw picture;
    bool sent = false;
#ifdef VERSIONDEV
    const uint32_t started = micros();
    uint32_t tiles = 0;
#endif
    const uint8_t *buffer = display.getBufferPtr();
    for (int row = 0; row < display_diff::tileRows; ++row) {
        const int offset = row * display_diff::rowBytes;
        display_diff::Span spans[display_diff::maxSpans];
        int count = 1;
        if (unknownRows & 1u << row) {
            unknownRows &= ~(1u << row);
            spans[0].count = display_diff::tileColumns;
        } else {
            count = display_diff::changedSpans(shown + offset, buffer + offset,
                                               spans);
        }
        for (int index = 0; index < count; ++index) {
            // A bus that does not answer costs up to 50 ms a try. The rest of
            // the picture still differs from `shown`: the next flush sends it.
            if (!sendTiles(row, spans[index].column, spans[index].count)) {
                if (!sent) picture.cancel();
                return;
            }
            sent = true;
#ifdef VERSIONDEV
            tiles += spans[index].count;
#endif
        }
    }
    if (!sent) picture.cancel();
#ifdef VERSIONDEV
    if (tiles > 0) {
        displayStats.frames += 1;
        displayStats.tiles += tiles;
        displayStats.flushUs += micros() - started;
    }
#endif
}

void scrubDisplay() {
    constexpr int slotTiles = display_diff::tileColumns / 2;
    display.setMaxClipWindow();
    sendTiles(scrubSlot / 2, scrubSlot % 2 * slotTiles, slotTiles);
    scrubSlot = (scrubSlot + 1) % (2 * display_diff::tileRows);
}

static_assert(footerLayout::TIMEOUT_TILE_X == displayAreas::TIMEOUT.x0,
              "the footer layout keeps the timeout tile where it is drawn");

// The header text and the button hint now in the buffer. Play sets its header
// on every frame, and the text is the same on most of them.
static footerHint::OnScreen<String> headerOnScreen;
static footerHint::OnScreen<String> footerOnScreen;

void clearPage(const bool includeFooter, const bool includeHeader) {
    const auto area = displayAreas::page(includeFooter, includeHeader);
    displayAreas::clear(display, area);
    if (includeHeader) {
        headerOnScreen.forget();
        iconsCleared = true;
    }
    if (includeFooter) {
        footerOnScreen.forget();
        timeoutCleared = true;
    }
}

void footerDrawnOver() { footerOnScreen.forget(); }

static int strWidth(const String& s) { return display.getStrWidth(s.c_str()); }

int drawWrappedText(const int x, const int y, const String& text,
                    const bool center) {
    const int lineHeight = display.getMaxCharHeight();
    int cursorY = y + display.getFontAscent();
    int lineCount = 0;

    textWrap::forEachLine(text, display.getDisplayWidth() - x, strWidth,
                          [&](const String& l) {
                              int drawX = x;
                              if (center) {
                                  const int lineWidth = strWidth(l);
                                  drawX = (display.getDisplayWidth() - x -
                                           lineWidth) / 2 + x;
                              }
                              display.drawStr(drawX, cursorY, l.c_str());
                              cursorY += lineHeight;
                              lineCount++;
                          });
    return lineCount;
}

/**
 * Calculate the number of lines that text will wrap to when displayed, with
 * the same rule as drawWrappedText() (textWrap::forEachLine), without
 * drawing anything, so pages can work out their height before they draw.
 *
 * @param x The x-offset for the text (affects available width)
 * @param text The text string to calculate lines for
 * @return The number of lines the text will occupy when wrapped
 */
int calculateWrappedTextLines(const int x, const String& text) {
    int lineCount = 0;
    textWrap::forEachLine(text, display.getDisplayWidth() - x, strWidth,
                          [&](const String&) { lineCount++; });
    return lineCount;
}

int pageTextWidth(const String& text) {
    if (displayMutex == nullptr ||
        xSemaphoreTake(displayMutex, 100) != pdTRUE) {
        return -1;
    }
    // Every page sets its own font before it draws text.
    display.setFont(u8g2_font_helvR08_tr);
    const int width = strWidth(text);
    xSemaphoreGive(displayMutex);
    return width;
}

void setHeader(String& text) {
    if (!headerOnScreen.needsDrawing(text, EMPTY_STRING)) return;
    text.toUpperCase();
    displayAreas::clear(display, displayAreas::HEADER);
    display.setFont(u8g2_font_spleen5x8_mu);
    display.drawStr(0, 8, text.c_str());
    display.setMaxClipWindow();
}

void setFooter(String& left, String& right) {
    if (!footerOnScreen.needsDrawing(left, right)) {
        return;
    }
    left.toUpperCase();
    right.toUpperCase();
    // The whole row: a page may have drawn into the corner of the timeout icon.
    displayAreas::clear(display, displayAreas::TIMEOUT);
    timeoutCleared = true;
    displayAreas::clear(display, displayAreas::FOOTER);
    display.setFont(u8g2_font_spleen5x8_mu);
    const int leftWidth = display.getStrWidth(left.c_str());
    const int rightWidth = display.getStrWidth(right.c_str());
    display.drawStr(0, footerLayout::HINT_BASELINE, left.c_str());
    // A small gap before the timeout icon, so the icon does not read as part
    // of the hint.
    display.drawStr(footerLayout::rightHintX(rightWidth),
                    footerLayout::HINT_BASELINE, right.c_str());
    // Hints that stand closer than two characters get a divider, so they do
    // not read as one.
    if (footerLayout::hintsNeedDivider(leftWidth, rightWidth)) {
        display.drawVLine(
            footerLayout::hintDividerX(leftWidth, rightWidth),
            footerLayout::HINT_BASELINE - footerLayout::HINT_CAP_HEIGHT,
            footerLayout::HINT_CAP_HEIGHT);
    }
    // The pairing page draws its code after the hint.
    display.setMaxClipWindow();
}
