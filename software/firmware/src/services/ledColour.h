#ifndef DTT_LED_COLOUR_H
#define DTT_LED_COLOUR_H

#include <stdint.h>

#include <initializer_list>

// From a light to the pulses on the LEDs' data line.
//
// The colours and the pulse lengths are the ones FastLED 3.10.3 gave
// (Copyright (c) 2013 FastLED, MIT: ledColour.LICENSE), so the light looks as
// it did when that library drove it: hsv2rgb_rainbow() at full saturation, the
// TypicalLEDStrip correction and the WS2811 timing at 800 kHz. test_led_fade
// compares every hue at every brightness.
//
// No Arduino or driver types here, so the native tests can include this header.
namespace ledColour {

struct Rgb {
    uint8_t r = 0;
    uint8_t g = 0;
    uint8_t b = 0;
};

// scale 255 leaves the value as it is.
constexpr uint8_t scaled(const uint8_t value, const uint8_t scale) {
    return static_cast<uint8_t>(value * (scale + 1) >> 8);
}

// The hue circle has eight sections of 32 hues: red, orange, yellow, green,
// aqua, blue, purple and pink. Within a section a colour gives a third (or two)
// of its brightness to the next one.
constexpr Rgb fromHue(const uint8_t hue, const uint8_t brightness) {
    const auto along = static_cast<uint8_t>((hue & 0x1F) << 3);
    const uint8_t third = scaled(along, 85);
    const uint8_t two = scaled(along, 170);
    int r = 0;
    int g = 0;
    int b = 0;
    switch (hue >> 5) {
        case 0: r = 255 - third; g = third; break;
        case 1: r = 171; g = 85 + third; break;
        case 2: r = 171 - two; g = 170 + third; break;
        case 3: g = 255 - third; b = third; break;
        case 4: g = 171 - two; b = 85 + two; break;
        case 5: r = third; b = 255 - third; break;
        case 6: r = 85 + third; b = 171 - third; break;
        default: r = 170 + third; b = 85 - third; break;
    }
    if (brightness == 0) return {};
    // Squared, because eyes see the lower half of a brightness as most of it.
    const auto scale = brightness == 255
                           ? uint8_t{255}
                           : static_cast<uint8_t>(
                                 (brightness * brightness >> 8) + 1);
    return {scaled(static_cast<uint8_t>(r), scale),
            scaled(static_cast<uint8_t>(g), scale),
            scaled(static_cast<uint8_t>(b), scale)};
}

// The green and blue dies of these LEDs are brighter than the red one.
constexpr Rgb corrected(const Rgb colour) {
    return {colour.r, scaled(colour.g, 176), scaled(colour.b, 240)};
}

// One bit on the line: high, then low, in ticks of 25 ns. This is the word the
// RMT peripheral takes, two durations of 15 bits, each with its level on top.
constexpr uint32_t pulse(const uint32_t high, const uint32_t low) {
    return low << 16 | 1u << 15 | high;
}
constexpr uint32_t zeroBit = pulse(12, 38);
constexpr uint32_t oneBit = pulse(25, 25);
// A word without a duration ends the frame.
constexpr uint32_t frameEnd = 0;

constexpr unsigned pulsesPerLed = 24;

// Writes one LED's pulses, green, red and blue with the highest bit first, and
// returns where the next LED's go.
inline uint32_t *writePulses(const Rgb colour, uint32_t *out) {
    for (const uint8_t value : {colour.g, colour.r, colour.b}) {
        for (unsigned bit = 0x80; bit != 0; bit >>= 1) {
            *out++ = value & bit ? oneBit : zeroBit;
        }
    }
    return out;
}

}  // namespace ledColour

#endif  // DTT_LED_COLOUR_H
