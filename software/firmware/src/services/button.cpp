#include "button.h"
#include "TaskStackSizes.h"

#include <atomic>

#include "services/blePairing.h"
#include "services/board.hpp"
#include "services/chargerWatch.h"
#include "state/state.h"

#define BUTTON_TAG "BUTTON"

// Initialize the global OneButton instance
OneButton btn;  // false = active high

namespace {
constexpr TickType_t POLL = pdMS_TO_TICKS(10);
constexpr int DEBOUNCE_MS = 30;
// A press counts as soon as the button is let go. Only the welcome screen of a
// build with Bluetooth pairing listens for a double press, so only there does
// a press wait this long for a second one.
constexpr unsigned DOUBLE_PRESS_MS = 400;
// A second press within this time of the first is the same press: a page
// that has only just appeared is not skipped by it.
constexpr uint32_t REPEAT_GUARD_MS = 400;

#if DTT_RAD_BLE_REQUIRES_PAIRING
std::atomic<bool> doublePressWanted{true};
#endif
uint32_t lastClickAt = 0;
bool clicked = false;
}  // namespace

void endDoublePress() {
#if DTT_RAD_BLE_REQUIRES_PAIRING
    doublePressWanted = false;
#endif
}

#ifdef DTT_BLE_PAIRING_BENCH_HOOK
#ifndef FIRMWARE_TRACK
#define FIRMWARE_TRACK "development"
#endif
namespace {
constexpr bool sameText(const char *left, const char *right) {
    return *left == *right && (*left == '\0' || sameText(left + 1, right + 1));
}
static_assert(sameText(FIRMWARE_TRACK, "development"),
              "The bench double press is for development firmware only");
// Set by the serial console; the button task presses on its next tick, so
// the event comes from the button task exactly as a real press does.
std::atomic<bool> benchDoublePress{false};
std::atomic<bool> benchLongPress{false};
}  // namespace

void requestBenchDoublePress() { benchDoublePress.store(true); }
void requestBenchLongPress() { benchLongPress.store(true); }
#endif

void onButtonDoubleClick();
void onButtonLongPressStart();

// FreeRTOS task to poll the button
[[noreturn]] void vButtonTask(void *pvParameters) {
    while (true) {
#if DTT_RAD_BLE_REQUIRES_PAIRING
        btn.setClickMs(doublePressWanted ? DOUBLE_PRESS_MS : 0);
#endif
        btn.tick();
#ifdef DTT_BLE_PAIRING_BENCH_HOOK
        if (benchDoublePress.exchange(false)) onButtonDoubleClick();
        if (benchLongPress.exchange(false)) onButtonLongPressStart();
#endif
        vTaskDelay(POLL);
    }
}

void onButtonClick() {
    chargerWatch.pressed();
    const uint32_t now = millis();
    const bool repeated = clicked && now - lastClickAt < REPEAT_GUARD_MS;
    clicked = true;
    lastClickAt = now;
    if (repeated) return;
    ESP_LOGI(BUTTON_TAG, "Button clicked");
    stateMachine->process_event(button_pressed{});
}
void onButtonDoubleClick() {
    chargerWatch.pressed();
    ESP_LOGI(BUTTON_TAG, "Button double clicked");
    stateMachine->process_event(button_double_pressed{});
}
void onButtonLongPressStart() {
    chargerWatch.pressed();
    ESP_LOGI(BUTTON_TAG, "Button long press started");
    stateMachine->process_event(button_long_pressed{});
}
// Service initialization function
void initButtonService() {
    btn.setup(BUTTON_IN, INPUT_PULLUP, false);  // false = active high
    btn.setDebounceMs(DEBOUNCE_MS);
    btn.attachClick(onButtonClick);
#if DTT_RAD_BLE_REQUIRES_PAIRING
    btn.attachDoubleClick(onButtonDoubleClick);
#endif
    btn.attachLongPressStart(onButtonLongPressStart);

    // Start the FreeRTOS task for button polling, pinned to core 0
    xTaskCreatePinnedToCore(vButtonTask,                    // Task function
                            drawButtonTaskName,             // Name
                            taskStacks::button,            // Stack size
                            nullptr,                        // Parameters
                            1,                              // Priority
                            &drawButtonTaskHandle,          // Task handle
                            0                               // Core 0
    );
}
