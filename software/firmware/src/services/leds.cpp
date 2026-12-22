#include "leds.h"
#include "TaskStackSizes.h"

#ifndef PROVISION

#include <Arduino.h>

#include <atomic>

#include "esp_log.h"
#include "ledFade.h"

static auto TAG = "LED";

CRGB leds[NUM_LEDS];
float ledPaceSpeedRpm = 60.0;  // Default value, adjust as needed

namespace {
constexpr TickType_t FADE_STEP = pdMS_TO_TICKS(10);

std::atomic<uint32_t> requested{0};  // ledFade::pack
TaskHandle_t ledTask = nullptr;

void showLight(const ledFade::Light &light) {
    fill_solid(leds, NUM_LEDS, CHSV(light.hue, 255, light.brightness));
    FastLED.show();
}

// Sleeps until a page or the play loop asks for another light, then plays the
// fade to it at 100 steps a second.
[[noreturn]] void ledsTask(void *) {
    ledFade::Fade fade;
    uint32_t playing = 0;
    ledFade::Light shown;
    while (true) {
        ulTaskNotifyTake(pdTRUE, fade.running() ? FADE_STEP : portMAX_DELAY);
        const uint32_t wanted = requested;
        if (wanted != playing) {
            playing = wanted;
            fade.start(ledFade::unpack(wanted), millis());
        }
        const ledFade::Light light = fade.at(millis());
        if (light == shown) continue;
        shown = light;
        showLight(light);
    }
}

void request(const ledFade::Request &next) {
    requested = ledFade::pack(next);
    if (ledTask != nullptr) xTaskNotifyGive(ledTask);
}
}  // namespace

void initFastLEDs() {
    ESP_LOGI(TAG, "Initializing FastLEDs...");
    CFastLED::addLeds<LED_TYPE, LED_PIN, COLOR_ORDER>(leds, NUM_LEDS)
        .setCorrection(TypicalLEDStrip);
    FastLED.setBrightness(BRIGHTNESS);
    FastLED.show();

#ifdef DEBUG_LEDS
    ESP_LOGI(TAG, "DEBUG_LEDS is defined, showing red and green");
    showLight({LED_RED, 255});
    vTaskDelay(1000);
    showLight({LED_GREEN, 255});
    vTaskDelay(1000);
    showLight({});
#endif

    ESP_LOGI(TAG, "FastLEDs initialization complete.");

    // Above the network and storage tasks on this core, as the play tasks are
    // (pages/play/page.cpp): during play the light says whether the depth is
    // right, and a TLS handshake must not hold it back.
    xTaskCreatePinnedToCore(ledsTask, ledsTaskName, taskStacks::leds, nullptr,
                            2, &ledTask, 1);
}

void setLed(uint8_t color_value, const uint8_t brightness,
            const uint16_t duration_ms) {
    const ledFade::Light light{color_value, brightness};
    // The play loop asks for its light on every pass; a fade to the same one
    // goes on as it is.
    if (ledFade::unpack(requested).light == light) return;
    request({light, duration_ms});
}

void setLedOff() { request({}); }

#endif  // PROVISION
