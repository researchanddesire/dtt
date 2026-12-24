#include <unity.h>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/ledColour.h"

using ledColour::Rgb;

namespace {
void expectColour(const uint8_t r, const uint8_t g, const uint8_t b,
                  const Rgb &is) {
    TEST_ASSERT_EQUAL_UINT8(r, is.r);
    TEST_ASSERT_EQUAL_UINT8(g, is.g);
    TEST_ASSERT_EQUAL_UINT8(b, is.b);
}

uint32_t crc32(uint32_t crc, const uint8_t value) {
    crc ^= value;
    for (int bit = 0; bit < 8; bit++) {
        crc = crc >> 1 ^ (crc & 1 ? 0xEDB88320u : 0u);
    }
    return crc;
}

// The colours of services/leds.h, as FastLED gave them.
void test_the_named_colours() {
    expectColour(255, 0, 0, ledColour::fromHue(0, 255));      // red
    expectColour(161, 175, 0, ledColour::fromHue(66, 255));   // yellow
    expectColour(0, 255, 0, ledColour::fromHue(96, 255));     // green
    expectColour(0, 54, 202, ledColour::fromHue(150, 255));   // logo blue
    expectColour(0, 0, 255, ledColour::fromHue(160, 255));    // blue
    expectColour(170, 0, 85, ledColour::fromHue(224, 255));   // magenta
}

void test_half_a_brightness_is_a_quarter_of_the_light() {
    expectColour(65, 0, 0, ledColour::fromHue(0, 128));
    expectColour(41, 45, 0, ledColour::fromHue(66, 128));
}

void test_the_lowest_brightness_is_not_dark_and_zero_is() {
    expectColour(0, 1, 0, ledColour::fromHue(96, 10));
    expectColour(0, 0, 0, ledColour::fromHue(96, 0));
}

void test_green_and_blue_are_held_back_beside_red() {
    expectColour(255, 176, 240, ledColour::corrected({255, 255, 255}));
}

// Every hue at every brightness, in the order the bytes go down the line. The
// sum is the one over the bytes FastLED 3.10.3 sent for the same 65,536 lights
// (fill_solid() with CHSV(hue, 255, brightness), TypicalLEDStrip, brightness
// 255, order GRB, no dithering).
void test_every_light_is_the_one_fastled_gave() {
    uint32_t crc = 0xFFFFFFFFu;
    for (int hue = 0; hue < 256; hue++) {
        for (int brightness = 0; brightness < 256; brightness++) {
            const Rgb led = ledColour::corrected(
                ledColour::fromHue(static_cast<uint8_t>(hue),
                                   static_cast<uint8_t>(brightness)));
            crc = crc32(crc, led.g);
            crc = crc32(crc, led.r);
            crc = crc32(crc, led.b);
        }
    }
    TEST_ASSERT_EQUAL_HEX32(0x62309B78u, crc ^ 0xFFFFFFFFu);
}

// 300 ns high and 950 ns low for a 0, 625 ns and 625 ns for a 1.
void test_the_length_of_a_pulse() {
    TEST_ASSERT_EQUAL_UINT32(12, ledColour::zeroBit & 0x7FFF);
    TEST_ASSERT_EQUAL_UINT32(38, ledColour::zeroBit >> 16 & 0x7FFF);
    TEST_ASSERT_EQUAL_UINT32(25, ledColour::oneBit & 0x7FFF);
    TEST_ASSERT_EQUAL_UINT32(25, ledColour::oneBit >> 16 & 0x7FFF);
    for (const uint32_t bit : {ledColour::zeroBit, ledColour::oneBit}) {
        TEST_ASSERT_EQUAL_UINT32(1, bit >> 15 & 1);  // starts high
        TEST_ASSERT_EQUAL_UINT32(0, bit >> 31);      // ends low
    }
    TEST_ASSERT_EQUAL_UINT32(0, ledColour::frameEnd);
}

void test_an_led_takes_green_red_blue_with_the_highest_bit_first() {
    uint32_t pulses[ledColour::pulsesPerLed + 1] = {};
    const Rgb colour{0b10000001, 0b11110000, 0b00000110};
    uint32_t *next = ledColour::writePulses(colour, pulses);
    TEST_ASSERT_EQUAL_PTR(pulses + ledColour::pulsesPerLed, next);
    TEST_ASSERT_EQUAL_UINT32(0, *next);

    uint32_t sent = 0;
    for (unsigned i = 0; i < ledColour::pulsesPerLed; i++) {
        sent = sent << 1 | (pulses[i] == ledColour::oneBit ? 1u : 0u);
    }
    TEST_ASSERT_EQUAL_HEX32(0b11110000'10000001'00000110u, sent);
}

}  // namespace

void runColourTests() {
    RUN_TEST(test_the_named_colours);
    RUN_TEST(test_half_a_brightness_is_a_quarter_of_the_light);
    RUN_TEST(test_the_lowest_brightness_is_not_dark_and_zero_is);
    RUN_TEST(test_green_and_blue_are_held_back_beside_red);
    RUN_TEST(test_every_light_is_the_one_fastled_gave);
    RUN_TEST(test_the_length_of_a_pulse);
    RUN_TEST(test_an_led_takes_green_red_blue_with_the_highest_bit_first);
}
