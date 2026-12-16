#ifndef DISPLAY_H
#define DISPLAY_H

#include <U8g2lib.h>

#include "freertos/semphr.h"

#define SCREEN_WIDTH 128  // OLED display width, in pixels
#define SCREEN_HEIGHT 64  // OLED display height, in pixels
#define OLED_RESET U8X8_PIN_NONE

extern U8G2_SSD1306_128X64_NONAME_F_HW_I2C display;
extern SemaphoreHandle_t displayMutex;

extern long timeout;
extern bool showButton;

void initDisplay();

// For pages: blanks the timeout tile in the frame buffer, and tells the
// header bar, which owns the tile, to draw it again.
void clearTimeout();
void refreshTimeout();
// A page blanked the timeout tile: the header bar draws it again. The first
// only looks; the second, called with the display mutex held, also resets it.
bool timeoutTileNeedsDrawing();
bool takeTimeoutTileCleared();

void clearIcons();
void refreshIcons();
// A page clear took the Wi-Fi and battery icons out of the frame buffer (the
// panel still shows them): the header bar draws them again. The first only
// looks; the second, called with the display mutex held, also resets it.
bool statusIconsNeedDrawing();
bool takeStatusIconsCleared();

void clearHeader();
void clearFooter();
void clearPage(bool includeFooter = false, bool includeHeader = false);

void refreshHeader();

void refreshFooter();

void setHeader(String &text);
void setFooter(String &left, String &right);

void refreshPage(bool includeFooter = false, bool includeHeader = false);

int drawWrappedText(int x, int y, const String &text, bool center = false);
int calculateWrappedTextLines(int x, const String &text);
// Width of `text` in the page font (helvR08), for a page that picks its text
// before drawTextPage draws it; -1 when the display stays busy.
int pageTextWidth(const String &text);

#endif  // DISPLAY_H