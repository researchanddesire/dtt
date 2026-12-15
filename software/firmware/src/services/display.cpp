#include "display.h"
#include "capturedDisplay.h"
#include "pages/footerLayout.h"
#include "pages/textWrap.h"

#include <esp_log.h>

#include <algorithm>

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

#define ICON_TILES 3
#define TIMEOUT_TILES 1
static_assert(footerLayout::TIMEOUT_TILE_X == 128 - 8 * TIMEOUT_TILES,
              "the footer layout keeps the timeout tile where it is drawn");

void clearIcons() {
    display.setClipWindow(128 - 8 * ICON_TILES, 0, 128, 8);
    display.clearBuffer();
}

void clearHeader() {
    display.setClipWindow(0, 0, 128 - 8 * ICON_TILES, 8);
    display.clearBuffer();
}

void clearTimeout() {
    display.setClipWindow(128 - 8 * TIMEOUT_TILES, 56, 128, 64);
    display.clearBuffer();
}

void clearFooter() {
    display.setClipWindow(0, 56, 128 - 8 * TIMEOUT_TILES, 64);
    display.clearBuffer();
}

// The button hint setFooter last drew on the footer row.
static footerHint::OnScreen<String> footerOnScreen;

auto clearPage(const bool includeFooter, const bool includeHeader) -> void {
    const int y1 = includeHeader ? 0 : 8;
    const int y2 = includeFooter ? 64 : 56;

    display.setClipWindow(0, y1, 128, y2);
    display.clearBuffer();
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
    display.drawStr(0, 64, left.c_str());
    // A small gap before the timeout icon, so the icon does not read as part
    // of the hint.
    display.drawStr(footerLayout::rightHintX(display.getStrWidth(right.c_str())),
                    64, right.c_str());
    refreshFooter();
}