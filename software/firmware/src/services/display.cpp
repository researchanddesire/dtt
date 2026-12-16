#include "display.h"
#include "capturedDisplay.h"
#include "displayAreas.h"
#include "pages/footerLayout.h"
#include "pages/textWrap.h"

#include <esp_log.h>

#include <algorithm>
#include <atomic>

#include "constants/strings.h"
#include "footerHint.h"

static auto TAG = "DISPLAY";
U8G2_SSD1306_128X64_NONAME_F_HW_I2C display(U8G2_R2, OLED_RESET, /* clock=*/22,
                                            /* data=*/21);
SemaphoreHandle_t displayMutex = nullptr;

long timeout = 0;
bool showButton = false;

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
    display.clearBuffer();
    display.sendBuffer();
#ifdef VERSIONDEV
    startScreenCaptureConsole();
#endif

    ESP_LOGI(TAG, "Display initialization complete.");
}

// The refresh helpers send the tiles the clear helpers clear.
constexpr int ICON_TILES = displayAreas::ICON_TILES;
constexpr int TIMEOUT_TILES = displayAreas::TIMEOUT_TILES;
static_assert(footerLayout::TIMEOUT_TILE_X == 128 - 8 * TIMEOUT_TILES,
              "the footer layout keeps the timeout tile where it is drawn");

// Each clear blanks only its own area of the frame buffer. Never call
// display.clearBuffer() here: it wipes the whole buffer whatever the clip
// window, so the buffer (and the USB screen capture) would lose the page the
// panel still shows (researchanddesire/rad-app#3424).
void clearIcons() { displayAreas::clear(display, displayAreas::ICONS); }

void clearHeader() { displayAreas::clear(display, displayAreas::HEADER); }

// Set when a page blanks the timeout tile (clearTimeout), which the header
// bar owns: it then draws what the tile should show again, even the glyph it
// drew there last (researchanddesire/rad-app#3433). Read without the display
// mutex, set and taken with it. The header bar blanks the tile itself with
// displayAreas::clear, which leaves this alone.
static std::atomic<bool> timeoutTileCleared{false};

bool timeoutTileNeedsDrawing() { return timeoutTileCleared.load(); }

bool takeTimeoutTileCleared() { return timeoutTileCleared.exchange(false); }

void clearTimeout() {
    displayAreas::clear(display, displayAreas::TIMEOUT);
    timeoutTileCleared = true;
}

void clearFooter() { displayAreas::clear(display, displayAreas::FOOTER); }

// The button hint setFooter last drew on the footer row.
static footerHint::OnScreen<String> footerOnScreen;

// Set when a page clear has taken the status icons out of the buffer; the
// header bar draws them again. Read without the display mutex, set and taken
// with it.
static std::atomic<bool> statusIconsCleared{false};

bool statusIconsNeedDrawing() { return statusIconsCleared.load(); }

bool takeStatusIconsCleared() { return statusIconsCleared.exchange(false); }

auto clearPage(const bool includeFooter, const bool includeHeader) -> void {
    const auto area = displayAreas::page(includeFooter, includeHeader);
    displayAreas::clear(display, area);
    if (displayAreas::coversStatusIcons(area)) statusIconsCleared = true;
    // The page takes the footer row: the next setFooter draws its hint again.
    if (includeFooter) footerOnScreen.forget();
}

void refreshIcons() {
    display.setMaxClipWindow();
    display.updateDisplayArea(0, 7, ICON_TILES, 1);
}

// Header tiles that may show drawn pixels. setHeader sends only the tiles its
// old and new text cover; a full header refresh may have drawn anywhere.
static int headerTilesOnScreen = 16 - ICON_TILES;

void refreshHeader() {
    display.setMaxClipWindow();
    display.updateDisplayArea(ICON_TILES, 7, 16 - ICON_TILES, 1);
    headerTilesOnScreen = 16 - ICON_TILES;
}

void refreshPage(bool includeFooter, bool includeHeader) {
    display.setMaxClipWindow();

    if (includeFooter) {
        refreshFooter();
    }
    if (includeHeader) {
        refreshHeader();
    }

    display.updateDisplayArea(0, 1, 16, 6);
}

void refreshTimeout() {
    display.setMaxClipWindow();
    display.updateDisplayArea(0, 0, TIMEOUT_TILES, 1);
}

void refreshFooter() {
    display.setMaxClipWindow();
    display.updateDisplayArea(TIMEOUT_TILES, 0, 16 - TIMEOUT_TILES, 1);
}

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

static String lastHeaderText = EMPTY_STRING;

void setHeader(String& text) {
    if (text == lastHeaderText) {
        return;
    }
    lastHeaderText = text;
    text.toUpperCase();
    clearHeader();
    display.setFont(u8g2_font_spleen5x8_mu);
    display.drawStr(0, 8, text.c_str());
    // Play countdowns change the header every frame. Send the tiles the old
    // and new text cover (from the left edge) instead of the whole row.
    const int textTiles = std::min(
        16 - ICON_TILES, (display.getStrWidth(text.c_str()) + 7) / 8);
    const int tiles = std::max(textTiles, headerTilesOnScreen);
    display.setMaxClipWindow();
    if (tiles > 0) display.updateDisplayArea(16 - tiles, 7, tiles, 1);
    headerTilesOnScreen = textTiles;
}

void setFooter(String& left, String& right) {
    if (!footerOnScreen.needsDrawing(left, right)) {
        return;
    }
    left.toUpperCase();
    right.toUpperCase();
    clearFooter();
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
    refreshFooter();
}