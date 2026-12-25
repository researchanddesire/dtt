#include <unity.h>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/ledFade.h"

using ledFade::Fade;
using ledFade::Light;
using ledFade::Request;

void runColourTests();  // colour.cpp

void setUp() {}
void tearDown() {}

namespace {
constexpr uint8_t RED = 0;
constexpr uint8_t GREEN = 96;
constexpr uint8_t BLUE = 150;

// A light that already shows `light`.
Fade showing(const Light &light) {
    Fade fade;
    fade.start({light, 0}, 0);
    fade.at(0);
    return fade;
}
}  // namespace

void test_a_request_travels_whole() {
    const Request request =
        ledFade::unpack(ledFade::pack({{GREEN, 200}, 1500}));
    TEST_ASSERT_EQUAL_UINT8(GREEN, request.light.hue);
    TEST_ASSERT_EQUAL_UINT8(200, request.light.brightness);
    TEST_ASSERT_EQUAL_UINT16(1500, request.fadeMs);
}

void test_a_request_without_a_fade_shows_at_once() {
    Fade fade = showing({BLUE, 255});
    fade.start({{RED, 255}, 0}, 100);
    TEST_ASSERT_TRUE(fade.running());
    TEST_ASSERT_TRUE((Light{RED, 255}) == fade.at(100));
    TEST_ASSERT_FALSE(fade.running());
}

void test_a_fade_ends_on_the_light_asked_for() {
    Fade fade = showing({BLUE, 255});
    fade.start({{GREEN, 100}, 250}, 1000);
    TEST_ASSERT_TRUE((Light{BLUE, 255}) == fade.at(1000));
    const Light half = fade.at(1125);
    TEST_ASSERT_EQUAL_UINT8((BLUE + GREEN) / 2, half.hue);
    TEST_ASSERT_UINT8_WITHIN(1, 178, half.brightness);
    TEST_ASSERT_TRUE(fade.running());
    TEST_ASSERT_TRUE((Light{GREEN, 100}) == fade.at(1250));
    TEST_ASSERT_FALSE(fade.running());
}

// Off has no colour: the light comes up in the colour asked for.
void test_a_light_that_was_off_comes_up_in_its_own_colour() {
    Fade fade;
    fade.start({{BLUE, 255}, 1500}, 0);
    for (uint32_t now = 0; now <= 1500; now += 10)
        TEST_ASSERT_EQUAL_UINT8(BLUE, fade.at(now).hue);
}

// Blue to red and back crosses magenta. Green means "in the window" during
// play, so the light must not pass through it between the other two.
void test_red_and_blue_fade_without_passing_green() {
    const Light ends[][2] = {{{BLUE, 255}, {RED, 255}},
                             {{RED, 255}, {BLUE, 255}}};
    for (const auto &pair : ends) {
        Fade fade = showing(pair[0]);
        fade.start({pair[1], 250}, 0);
        for (uint32_t now = 0; now <= 250; now += 5) {
            const uint8_t hue = fade.at(now).hue;
            TEST_ASSERT_TRUE(hue == RED || hue >= BLUE);
        }
        TEST_ASSERT_TRUE(pair[1] == fade.at(250));
    }
}

void test_a_new_request_goes_on_from_the_light_shown() {
    Fade fade = showing({GREEN, 255});
    fade.start({{GREEN, 0}, 200}, 0);
    const Light half = fade.at(100);
    fade.start({{GREEN, 255}, 200}, 100);
    TEST_ASSERT_TRUE(half == fade.at(100));
}

void test_a_fade_survives_the_clock_wrapping() {
    Fade fade = showing({GREEN, 0});
    fade.start({{GREEN, 200}, 100}, 0xFFFFFFCE);  // 50 ms before the wrap
    TEST_ASSERT_UINT8_WITHIN(1, 100, fade.at(0).brightness);
    TEST_ASSERT_EQUAL_UINT8(200, fade.at(50).brightness);
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_a_request_travels_whole);
    RUN_TEST(test_a_request_without_a_fade_shows_at_once);
    RUN_TEST(test_a_fade_ends_on_the_light_asked_for);
    RUN_TEST(test_a_light_that_was_off_comes_up_in_its_own_colour);
    RUN_TEST(test_red_and_blue_fade_without_passing_green);
    RUN_TEST(test_a_new_request_goes_on_from_the_light_shown);
    RUN_TEST(test_a_fade_survives_the_clock_wrapping);
    runColourTests();
    return UNITY_END();
}
