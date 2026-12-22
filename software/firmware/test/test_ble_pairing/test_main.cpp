#include <unity.h>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/blePairingModel.h"

using blePairing::Model;
using blePairing::RESULT_SHOWN_MS;
using blePairing::Screen;

void setUp() {}
void tearDown() {}

void test_open_window_waits_for_a_client() {
    Model model;
    model.opened(true, 1000);
    TEST_ASSERT_TRUE(model.screen(1000) == Screen::Waiting);
    TEST_ASSERT_TRUE(model.windowOpen());
    TEST_ASSERT_FALSE(model.leave(1000 + 60000));
}

void test_window_that_cannot_open_says_so_then_leaves() {
    Model model;
    model.opened(false, 0);
    TEST_ASSERT_TRUE(model.screen(0) == Screen::Unavailable);
    TEST_ASSERT_FALSE(model.leave(RESULT_SHOWN_MS - 1));
    TEST_ASSERT_TRUE(model.leave(RESULT_SHOWN_MS));
}

void test_code_is_shown_then_pairing_succeeds_and_leaves() {
    Model model;
    model.opened(true, 0);
    model.showCode(42, 10);
    TEST_ASSERT_TRUE(model.screen(10) == Screen::Code);
    TEST_ASSERT_EQUAL_UINT32(42, model.code());
    model.finished(true, 500);
    model.windowClosed(501);  // the library closes the window after a pairing
    TEST_ASSERT_TRUE(model.screen(501) == Screen::Paired);
    TEST_ASSERT_FALSE(model.leave(500 + RESULT_SHOWN_MS - 1));
    TEST_ASSERT_TRUE(model.leave(500 + RESULT_SHOWN_MS));
}

void test_window_closing_before_the_result_keeps_the_pairing() {
    Model model;
    model.opened(true, 0);
    model.showCode(7, 10);
    model.windowClosed(20);
    model.finished(true, 21);
    TEST_ASSERT_TRUE(model.screen(21) == Screen::Paired);
    TEST_ASSERT_TRUE(model.leave(21 + RESULT_SHOWN_MS));
}

void test_failed_attempt_returns_to_waiting_while_the_window_is_open() {
    Model model;
    model.opened(true, 0);
    model.showCode(123456, 10);
    model.finished(false, 100);
    TEST_ASSERT_TRUE(model.screen(100) == Screen::Failed);
    TEST_ASSERT_TRUE(model.screen(100 + RESULT_SHOWN_MS) == Screen::Waiting);
    TEST_ASSERT_FALSE(model.leave(100 + 10 * RESULT_SHOWN_MS));
    // A second attempt shows its own code.
    model.showCode(654321, 9000);
    TEST_ASSERT_TRUE(model.screen(9000) == Screen::Code);
    TEST_ASSERT_EQUAL_UINT32(654321, model.code());
}

void test_failed_attempt_then_window_closed_shows_both_then_leaves() {
    Model model;
    model.opened(true, 0);
    model.finished(false, 100);
    model.windowClosed(200);
    TEST_ASSERT_TRUE(model.screen(200) == Screen::Failed);
    TEST_ASSERT_TRUE(model.screen(100 + RESULT_SHOWN_MS) == Screen::Closed);
    TEST_ASSERT_FALSE(model.leave(100 + 2 * RESULT_SHOWN_MS - 1));
    TEST_ASSERT_TRUE(model.leave(100 + 2 * RESULT_SHOWN_MS));
}

void test_window_time_limit_closes_the_page() {
    Model model;
    model.opened(true, 0);
    model.windowClosed(120000);
    TEST_ASSERT_TRUE(model.screen(120000) == Screen::Closed);
    TEST_ASSERT_TRUE(model.leave(120000 + RESULT_SHOWN_MS));
}

void test_a_result_after_success_is_ignored() {
    Model model;
    model.opened(true, 0);
    model.finished(true, 10);
    model.finished(false, 20);
    model.showCode(99, 30);
    TEST_ASSERT_TRUE(model.screen(30) == Screen::Paired);
}

void test_forget_shows_its_notice_and_holds_the_page() {
    Model model;
    model.opened(true, 0);
    model.forgotten(true, 1000);
    TEST_ASSERT_TRUE(model.screen(1000) == Screen::Forgotten);
    model.windowClosed(1500);
    TEST_ASSERT_FALSE(model.leave(1000 + blePairing::FORGOTTEN_SHOWN_MS - 1));
    TEST_ASSERT_TRUE(model.screen(1000 + blePairing::FORGOTTEN_SHOWN_MS) == Screen::Closed);
    TEST_ASSERT_TRUE(model.leave(1500 + RESULT_SHOWN_MS + blePairing::FORGOTTEN_SHOWN_MS));
}

void test_forget_that_leaves_a_device_says_so() {
    Model model;
    model.opened(true, 0);
    model.forgotten(false, 1000);
    TEST_ASSERT_TRUE(model.screen(1000) == Screen::ForgetFailed);
    TEST_ASSERT_TRUE(model.screen(1000 + blePairing::FORGOTTEN_SHOWN_MS) == Screen::Waiting);
    model.forgotten(true, 9000);
    TEST_ASSERT_TRUE(model.screen(9000) == Screen::Forgotten);
}

void test_times_survive_the_millis_wrap() {
    Model model;
    const uint32_t start = 0xFFFFFF00U;
    model.opened(true, start);
    model.finished(true, start);
    TEST_ASSERT_FALSE(model.leave(start + 10));
    TEST_ASSERT_TRUE(model.leave(start + RESULT_SHOWN_MS));  // wraps past zero
}

void test_codes_are_six_digits() {
    char text[7];
    blePairing::formatCode(42, text);
    TEST_ASSERT_EQUAL_STRING("000042", text);
    blePairing::formatCode(999999, text);
    TEST_ASSERT_EQUAL_STRING("999999", text);
    blePairing::formatCode(1234567, text);
    TEST_ASSERT_EQUAL_STRING("234567", text);
    Model model;
    model.opened(true, 0);
    model.showCode(1000042, 1);
    TEST_ASSERT_EQUAL_UINT32(42, model.code());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_open_window_waits_for_a_client);
    RUN_TEST(test_window_that_cannot_open_says_so_then_leaves);
    RUN_TEST(test_code_is_shown_then_pairing_succeeds_and_leaves);
    RUN_TEST(test_window_closing_before_the_result_keeps_the_pairing);
    RUN_TEST(test_failed_attempt_returns_to_waiting_while_the_window_is_open);
    RUN_TEST(test_failed_attempt_then_window_closed_shows_both_then_leaves);
    RUN_TEST(test_window_time_limit_closes_the_page);
    RUN_TEST(test_a_result_after_success_is_ignored);
    RUN_TEST(test_forget_shows_its_notice_and_holds_the_page);
    RUN_TEST(test_forget_that_leaves_a_device_says_so);
    RUN_TEST(test_times_survive_the_millis_wrap);
    RUN_TEST(test_codes_are_six_digits);
    return UNITY_END();
}
