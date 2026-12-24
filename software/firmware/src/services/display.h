#ifndef DISPLAY_H
#define DISPLAY_H

#include <U8g2lib.h>

#include <atomic>

#include "freertos/semphr.h"

#define SCREEN_WIDTH 128  // OLED display width, in pixels
#define SCREEN_HEIGHT 64  // OLED display height, in pixels
#define OLED_RESET U8X8_PIN_NONE

extern U8G2_SSD1306_128X64_NONAME_F_HW_I2C display;
extern SemaphoreHandle_t displayMutex;

// The page's time limit in milliseconds, 0 for none. The page sets it and the
// header bar counts it down, from different tasks.
extern std::atomic<long> timeout;
extern bool showButton;

void initDisplay();

// How a page reaches the panel
//
// A page draws its whole picture into U8g2's buffer: setHeader and setFooter
// for the top and footer rows, clearPage and the drawing for the rest. Then it
// calls flushDisplay(), which adds the status icons and sends only the 8x8
// tiles that differ from what the panel already shows (display_diff.h). A page
// never works out what to send, and a follower that moved a pixel costs a
// millisecond or two on the bus instead of 25 ms for the full screen. Hold
// displayMutex from the first drawing call to the flush, so the buffer is a
// whole picture whenever the mutex is free.
void flushDisplay();

// Sends one half row of the picture again, taking them in turn, so a panel
// that was disturbed is repaired within two seconds even where the picture
// has not changed. Hold displayMutex.
void scrubDisplay();

// Drawn over every page at flush time: the header bar's status icons and
// timeout icon. Told which of them a page clear has taken out of the buffer.
using StatusOverlay = void (*)(bool iconsCleared, bool timeoutCleared);
void setStatusOverlay(StatusOverlay draw);

// Blanks the page rows in the buffer, and with them the whole footer row and
// the whole top row when asked for. Drawing stays inside that area until the
// next flush, setHeader or setFooter.
void clearPage(bool includeFooter = false, bool includeHeader = false);

void setHeader(String &text);
void setFooter(String &left, String &right);
// A page drew into the footer row after its hint, as the QR code pages do: the
// next setFooter clears the row even when its hint is the same.
void footerDrawnOver();

#ifdef VERSIONDEV
// What the flushes sent since the reader last reset it: frames that changed
// the panel, tiles, and the time the transfers took.
struct DisplayStats {
    uint32_t frames = 0;
    uint32_t tiles = 0;
    uint32_t flushUs = 0;
};
extern DisplayStats displayStats;
#endif

int drawWrappedText(int x, int y, const String &text, bool center = false);
int calculateWrappedTextLines(int x, const String &text);
// Width of `text` in the page font (helvR08), for a page that picks its text
// before drawTextPage draws it; -1 when the display stays busy.
int pageTextWidth(const String &text);

#endif  // DISPLAY_H
