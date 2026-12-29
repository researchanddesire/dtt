#include "HeaderBar.h"
#include "services/TaskStackSizes.h"
#include "services/hardwareHealth.h"
#include "timeoutTile.h"

#include <algorithm>

#include "WiFi.h"
#include "input.h"
#include "pages/footerLayout.h"
#include "pages/welcome/page.h"
#include "services/chargerWatch.h"
#include "services/display.h"
#include "services/displayAreas.h"
#include "services/leds.h"
#include "services/rad_ble.h"
#include "state/countdown.h"
#include "state/state.h"

namespace {
// The pause between two passes of the header bar.
constexpr uint32_t PASS_MS = 100;

// The two status icons. The header bar works them out, and draws them into
// every page at flush time; both with the display mutex held.
struct StatusIcons {
    uint16_t wifi = 0;
    uint16_t battery = 0;

    bool operator!=(const StatusIcons &other) const {
        return wifi != other.wifi || battery != other.battery;
    }
};
StatusIcons icons;
bool iconsChanged = false;
// What the timeout tile shows (researchanddesire/rad-app#3433).
timeoutTile::OnScreen timeoutOnScreen;

uint16_t batteryGlyph(const bool charging, const float voltage) {
    if (charging) return GLYPH_BATTERY_CHARGING;
    if (voltage > 3.9) return GLYPH_BATTERY_FULL;
    if (voltage > 3.65) return GLYPH_BATTERY_MID;
    return GLYPH_BATTERY_LOW;
}

StatusIcons currentIcons() {
    StatusIcons result;
    result.wifi = WiFi.status() == WL_CONNECTED && healthCheckPassed
                      ? GLYPH_WIFI_2_BARS
                      : GLYPH_WIFI_OFF;
    // The readings can take over 100 ms: never with the display mutex held.
    const bool charging = checkIfCharging();
    chargerWatch.reading(charging);
    result.battery = batteryGlyph(charging, getBatteryVoltage());
    return result;
}

// What the timeout tile should show now. `timeout` and `showButton` are read
// once, so the glyph drawn and the glyph recorded are the same.
timeoutTile::Glyph wantedTimeoutGlyph() {
    return timeoutTile::glyphFor(timeout, showButton);
}

uint16_t glyphCode(const timeoutTile::Glyph glyph) {
    switch (glyph) {
        case timeoutTile::Glyph::Ghost:
            return GLYPH_TIMEOUT_GHOST;
        case timeoutTile::Glyph::Ring0:
            return GLYPH_TIMEOUT_0;
        case timeoutTile::Glyph::Ring25:
            return GLYPH_TIMEOUT_25;
        case timeoutTile::Glyph::Ring50:
            return GLYPH_TIMEOUT_50;
        case timeoutTile::Glyph::Ring75:
            return GLYPH_TIMEOUT_75;
        case timeoutTile::Glyph::Ring100:
            return GLYPH_TIMEOUT_100;
        case timeoutTile::Glyph::None:
        default:
            return 0;
    }
}

// The flush overlay (services/display.h): puts the icons and the timeout glyph
// into the picture when they changed or a page clear took them out of it.
void drawStatus(const bool iconsCleared, const bool timeoutCleared) {
    if (iconsCleared || iconsChanged) {
        iconsChanged = false;
        displayAreas::clear(display, displayAreas::ICONS);
        display.setFont(wifiFont);
        if (icons.wifi != 0) display.drawGlyph(128 - 26, 8, icons.wifi);
        if (icons.battery != 0) display.drawGlyph(128 - 12, 8, icons.battery);
    }
    // A page that cleared the tile may have drawn into it since (the play
    // follower reaches the corner): it is left alone unless a glyph goes there.
    if (timeoutCleared) timeoutOnScreen.cleared();
    const timeoutTile::Glyph glyph = wantedTimeoutGlyph();
    if (timeoutOnScreen.needsDrawing(glyph)) {
        displayAreas::clear(display, displayAreas::TIMEOUT);
        if (glyph != timeoutTile::Glyph::None) {
            display.setFont(timeoutFont);
            display.drawGlyph(footerLayout::TIMEOUT_TILE_X, 58 + 8,
                              glyphCode(glyph));
        }
        timeoutOnScreen.drew(glyph);
    }
}

void countDownTimeout(const long elapsedMs) {
    long left = timeout;
    if (left <= 0) return;
#ifndef PROVISION
    // Left to charge, the welcome page waits for a press. Its countdown stands
    // at the full time, which looks like the button ring of any page that
    // waits, and starts from there once the cable is out. The light goes off:
    // the page may be up all night.
    static bool waited = false;
    const bool waits =
        chargerWatch.waitsForPress() && stateMachine->is("init.idle"_s);
    if (waits && !waited) setLed(LED_LOGO_BLUE, 0, 1500);
    waited = waits;
    if (waits) {
        // A page that came up in the meantime keeps its own limit.
        timeout.compare_exchange_strong(left, WELCOME_TIMEOUT_MS);
        return;
    }
#endif
    const long next = std::max(0L, left - elapsedMs);
    // A page that set its own limit in the meantime keeps it.
    if (timeout.compare_exchange_strong(left, next) && next == 0)
        stateMachine->process_event(timeout_expired{});
}

// The next page of the countdown before a game, or the game itself.
void runGameCountdown() {
    if (gameCountdown.due(millis()))
        stateMachine->process_event(countdown_step{});
}
}  // namespace

// --- Header Bar Task ---
void headerBarTask(void *pvParameters) {
    vTaskDelay(1000 / portTICK_PERIOD_MS);
    long lastLoopTime = millis();
    while (true) {
        // This loop runs page timeouts on every screen, so it is the UI
        // progress the health heartbeat reports.
        hardwareHealthMenuProgress();
        const long now = millis();
        countDownTimeout(now - lastLoopTime);
        lastLoopTime = now;
        runGameCountdown();

        // The countdown keeps the icons it began with: a power reading would
        // make its next page late.
        const StatusIcons wanted =
            gameCountdown.running() ? icons : currentIcons();
        // A draw that could not take the display is tried again on the next
        // pass (researchanddesire/rad-app#3433).
        if (xSemaphoreTake(displayMutex, 100) == pdTRUE) {
            if (icons != wanted) {
                icons = wanted;
                iconsChanged = true;
            }
            if (iconsChanged ||
                timeoutOnScreen.needsDrawing(wantedTimeoutGlyph())) {
                flushDisplay();
            }
            scrubDisplay();
            xSemaphoreGive(displayMutex);
        }

        serviceBleAdvertising();

        vTaskDelay(pdMS_TO_TICKS(gameCountdown.msLeft(millis(), PASS_MS)));
    }
}

void initHeaderBar() {
    setStatusOverlay(drawStatus);
    xTaskCreatePinnedToCore(headerBarTask, drawBatteryTaskName,
                            taskStacks::header, nullptr,
                            tskIDLE_PRIORITY, &drawBatteryTaskHandle, 0);
}
