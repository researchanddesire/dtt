#include "HeaderBar.h"
#include "services/TaskStackSizes.h"
#include "services/hardwareHealth.h"
#include "timeoutTile.h"

#include "WiFi.h"
#include "input.h"
#include "pages/footerLayout.h"
#include "services/display.h"
#include "services/displayAreas.h"
#include "state/state.h"

static bool lastHealthCheckPassed = false;
static bool lastWifiStatus = false;
static uint8_t lastBatteryLevel = 0;
static bool lastCharging = false;
// What the timeout tile shows (researchanddesire/rad-app#3433).
static timeoutTile::OnScreen timeoutOnScreen;

bool shouldDrawWifiIcon() {
    if (const bool currentWifiStatus = WiFi.status() != WL_CONNECTED;
        currentWifiStatus != lastWifiStatus ||
        healthCheckPassed != lastHealthCheckPassed) {
        return true;
    }
    return false;
}
// --- Simple Icon Drawing Functions ---
void drawWifiIcon(const int16_t x, const int16_t y, const bool wifiDown,
                  const bool healthOk) {
    display.setFont(wifiFont);
    if (wifiDown || !healthOk) {
        display.drawGlyph(x, y + 8, GLYPH_WIFI_OFF);
    } else {
        display.drawGlyph(x, y + 8, GLYPH_WIFI_2_BARS);
    }
}

int getBatteryLevel(const float voltage) {
    if (voltage > 3.9) return 3;
    if (voltage > 3.65) return 2;
    if (voltage > 3.4) return 1;
    return 0;
}

bool shouldDrawBatteryIcon(const bool charging, const int level) {
    return charging != lastCharging || level != lastBatteryLevel;
}

void drawBatteryIcon(const int16_t x, const int16_t y, const bool charging,
                     const float voltage) {
    display.setFont(wifiFont);
    if (charging)
        display.drawGlyph(x, y + 8, GLYPH_BATTERY_CHARGING);
    else if (voltage > 3.9)
        display.drawGlyph(x, y + 8, GLYPH_BATTERY_FULL);
    else if (voltage > 3.65)
        display.drawGlyph(x, y + 8, GLYPH_BATTERY_MID);
    else
        display.drawGlyph(x, y + 8, GLYPH_BATTERY_LOW);
}

// What the timeout tile should show now. `timeout` and `showButton` are read
// once, so the glyph drawn and the glyph recorded are the same.
static timeoutTile::Glyph wantedTimeoutGlyph() {
    return timeoutTile::glyphFor(timeout, showButton);
}

static bool shouldDrawTimeoutIcon() {
    return timeoutTileNeedsDrawing() ||
           timeoutOnScreen.needsDrawing(wantedTimeoutGlyph());
}

static uint16_t glyphCode(const timeoutTile::Glyph glyph) {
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

// Blanks the tile and draws `glyph` in the frame buffer; the caller sends it.
// Blanks with displayAreas::clear, not clearTimeout, which is for pages.
static void drawTimeoutIcon(const timeoutTile::Glyph glyph) {
    const int x = footerLayout::TIMEOUT_TILE_X;
    const int y = 58;
    displayAreas::clear(display, displayAreas::TIMEOUT);
    if (glyph == timeoutTile::Glyph::None) return;
    display.setFont(timeoutFont);
    display.drawGlyph(x, y + 8, glyphCode(glyph));
}

// --- Header Bar Task ---
void headerBarTask(void *pvParameters) {
    vTaskDelay(1000 / portTICK_PERIOD_MS);
    long lastLoopTime = millis();
    while (true) {
        // This loop runs page timeouts on every screen, so it is the UI
        // progress the health heartbeat reports.
        hardwareHealthMenuProgress();
        long now = millis();
        long elapsedLoop = now - lastLoopTime;
        lastLoopTime = now;

        if (timeout > 0) {
            timeout -= elapsedLoop;
            if (timeout <= 0) {
                timeout = 0;
                stateMachine->process_event(timeout_expired{});
            }
        }

        // Read power before taking the display: the readings can take over
        // 100 ms, and play frames wait on the display while we hold it.
        const bool charging = checkIfCharging();
        const float voltage = getBatteryVoltage();
        const int batteryLevel = getBatteryLevel(voltage);
        const bool shouldDrawWifi = shouldDrawWifiIcon();
        const bool shouldDrawBattery = shouldDrawBatteryIcon(charging, batteryLevel);
        const bool shouldDrawTimeout = shouldDrawTimeoutIcon();
        // A page that cleared the top row left the icons on the panel but not
        // in the frame buffer (the USB screen capture copies the buffer).
        const bool iconsCleared = statusIconsNeedDrawing();

        const bool shouldDraw = shouldDrawWifi || shouldDrawBattery ||
                                iconsCleared || shouldDrawTimeout;
        if (!shouldDraw) {
            vTaskDelay(100 / portTICK_PERIOD_MS);
            continue;
        }

        ESP_LOGV("headerBar",
                 "Header drawing because of wifi: %d, bat: %d, time: %d",
                 shouldDrawWifi, shouldDrawBattery, shouldDrawTimeout);

        // Only what was drawn is recorded: a draw that could not take the
        // display is tried again on the next pass, and a value that changes
        // after its draw is seen then (researchanddesire/rad-app#3433).
        if (xSemaphoreTake(displayMutex, 100) == pdTRUE) {
            // Taken with the mutex held, so a page clear cannot slip between.
            const bool redrawIcons = takeStatusIconsCleared();
            if (shouldDrawWifi || shouldDrawBattery || redrawIcons) {
                const bool wifiDown = WiFi.status() != WL_CONNECTED;
                const bool healthOk = healthCheckPassed;
                clearIcons();
                drawWifiIcon(128 - 26, 0, wifiDown, healthOk);
                drawBatteryIcon(128 - 12, 0, charging, voltage);
                refreshIcons();
                lastWifiStatus = wifiDown;
                lastHealthCheckPassed = healthOk;
                lastBatteryLevel = batteryLevel;
                lastCharging = charging;
                ESP_LOGD("headerBar",
                         "shouldDrawWifi: %d, shouldDrawBattery: %d",
                         shouldDrawWifi, shouldDrawBattery);
            }
            // A page that blanked the tile (the `clear` action does, between
            // pages) left it showing nothing.
            if (takeTimeoutTileCleared()) timeoutOnScreen.cleared();
            const timeoutTile::Glyph glyph = wantedTimeoutGlyph();
            if (timeoutOnScreen.needsDrawing(glyph)) {
                drawTimeoutIcon(glyph);
                refreshTimeout();
                timeoutOnScreen.drew(glyph);
            }
            xSemaphoreGive(displayMutex);
        }

        vTaskDelay(100 / portTICK_PERIOD_MS);
    }
}

void initHeaderBar() {
    xTaskCreatePinnedToCore(headerBarTask, drawBatteryTaskName,
                            taskStacks::header, nullptr,
                            tskIDLE_PRIORITY, &drawBatteryTaskHandle, 0);
}
