#ifndef DTT_LED_FADE_H
#define DTT_LED_FADE_H

#include <math.h>
#include <stdint.h>

// The status light: one colour for the three LEDs, reached with a fade.
//
// setLed() and setLedOff() are called from the play loop, the state machine
// and Bluetooth, and the light's own task plays the fade. What they ask for
// travels as one 32-bit word, so the task never sees half a request.
//
// No Arduino types here, so the native tests can include this header.
namespace ledFade {

struct Light {
    uint8_t hue = 0;         // ledColour's hue circle: 0 red, 96 green, 160 blue
    uint8_t brightness = 0;  // 0 is off

    constexpr bool operator==(const Light &other) const {
        return hue == other.hue && brightness == other.brightness;
    }
};

struct Request {
    Light light;
    uint16_t fadeMs = 0;
};

constexpr uint32_t pack(const Request &request) {
    return static_cast<uint32_t>(request.light.hue) << 24 |
           static_cast<uint32_t>(request.light.brightness) << 16 |
           request.fadeMs;
}

constexpr Request unpack(const uint32_t word) {
    return Request{Light{static_cast<uint8_t>(word >> 24),
                         static_cast<uint8_t>(word >> 16)},
                   static_cast<uint16_t>(word)};
}

class Fade {
public:
    // Starts from what the light shows now, also in the middle of a fade.
    void start(const Request &request, const uint32_t nowMs) {
        from_ = shown_;
        // A light that is off has no colour to fade from.
        if (from_.brightness == 0) from_.hue = request.light.hue;
        to_ = request.light;
        startedMs_ = nowMs;
        lengthMs_ = request.fadeMs;
        running_ = true;
    }

    // The light at this moment of the fade.
    Light at(const uint32_t nowMs) {
        const uint32_t elapsed = nowMs - startedMs_;
        if (!running_ || elapsed >= lengthMs_) {
            running_ = false;
            shown_ = to_;
            return shown_;
        }
        const float progress = static_cast<float>(elapsed) / lengthMs_;
        const float eased =
            0.5f * (1.0f - cosf(static_cast<float>(M_PI) * progress));
        // The short way round the hue circle: from red to blue through
        // magenta, never through the green that means "in the window".
        const auto turn = static_cast<int8_t>(to_.hue - from_.hue);
        shown_.hue = static_cast<uint8_t>(from_.hue + lroundf(eased * turn));
        shown_.brightness = static_cast<uint8_t>(
            from_.brightness +
            lroundf(eased * (to_.brightness - from_.brightness)));
        return shown_;
    }

    bool running() const { return running_; }

private:
    Light from_;
    Light to_;
    Light shown_;
    uint32_t startedMs_ = 0;
    uint32_t lengthMs_ = 0;
    bool running_ = false;
};

}  // namespace ledFade

#endif  // DTT_LED_FADE_H
