#include "leds.h"
#include "TaskStackSizes.h"

#ifndef PROVISION

#include <Arduino.h>
#include <driver/rmt.h>

#include <atomic>

#include "esp_log.h"
#include "handles.h"
#include "ledColour.h"
#include "ledFade.h"

static auto TAG = "LED";

constexpr unsigned NUM_LEDS = 3;
// What the LEDs show. The emulator reads it under this name
// (software/scripts/emulator/gdbside/world.py).
ledColour::Rgb leds[NUM_LEDS];

namespace {
// The frame is 72 pulses and its end, more than the 64 one block of the RMT
// peripheral's memory holds. With two blocks all of it is in the peripheral
// before the first pulse leaves: no interrupt has to bring the rest in time,
// however busy Wi-Fi keeps the processor.
constexpr rmt_channel_t RMT_CHANNEL = RMT_CHANNEL_0;
constexpr uint8_t RMT_BLOCKS = 2;
constexpr uint8_t RMT_DIVIDER = 2;  // 80 MHz / 2: ledColour's ticks of 25 ns
constexpr unsigned FRAME_PULSES = NUM_LEDS * ledColour::pulsesPerLed + 1;
static_assert(FRAME_PULSES <= RMT_BLOCKS * SOC_RMT_MEM_WORDS_PER_CHANNEL,
              "the whole frame must fit the peripheral's memory");
// 90 us for the pulses, then the silence after which the LEDs show them.
constexpr uint32_t FRAME_US = 400;

constexpr TickType_t FADE_STEP = pdMS_TO_TICKS(10);

std::atomic<uint32_t> requested{0};  // ledFade::pack
TaskHandle_t ledTask = nullptr;

uint32_t frameSentUs = 0;

void sendFrame() {
    uint32_t pulses[FRAME_PULSES];
    uint32_t *next = pulses;
    for (const ledColour::Rgb &led : leds) {
        next = ledColour::writePulses(ledColour::corrected(led), next);
    }
    *next = ledColour::frameEnd;

    // The peripheral may still be reading the frame before this one.
    const uint32_t sinceUs = micros() - frameSentUs;
    if (sinceUs < FRAME_US) delayMicroseconds(FRAME_US - sinceUs);
    static_assert(sizeof(rmt_item32_t) == sizeof(uint32_t), "one word a pulse");
    rmt_fill_tx_items(RMT_CHANNEL,
                      reinterpret_cast<const rmt_item32_t *>(pulses),
                      FRAME_PULSES, 0);
    rmt_tx_start(RMT_CHANNEL, true);
    frameSentUs = micros();
}

void showLight(const ledFade::Light &light) {
    const ledColour::Rgb colour =
        ledColour::fromHue(light.hue, light.brightness);
    for (ledColour::Rgb &led : leds) led = colour;
    sendFrame();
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

void initLeds() {
    ESP_LOGI(TAG, "Initializing LEDs...");
    rmt_config_t config = RMT_DEFAULT_CONFIG_TX(
        static_cast<gpio_num_t>(LED_PIN), RMT_CHANNEL);
    config.clk_div = RMT_DIVIDER;
    config.mem_block_num = RMT_BLOCKS;
    const esp_err_t result = rmt_config(&config);
    if (result != ESP_OK) {
        ESP_LOGE(TAG, "No LEDs: %s", esp_err_to_name(result));
        return;
    }
    showLight({});

#ifdef DEBUG_LEDS
    ESP_LOGI(TAG, "DEBUG_LEDS is defined, showing red and green");
    showLight({LED_RED, 255});
    vTaskDelay(1000);
    showLight({LED_GREEN, 255});
    vTaskDelay(1000);
    showLight({});
#endif

    ESP_LOGI(TAG, "LED initialization complete.");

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
