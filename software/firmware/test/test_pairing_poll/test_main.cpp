#include <unity.h>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/pairingPoll.h"

void setUp() {}
void tearDown() {}

// Someone pairing in the first three minutes sees the Trainer move on within
// two seconds.
void test_the_first_three_minutes_ask_every_two_seconds() {
    TEST_ASSERT_EQUAL_UINT32(2000, pairingPoll::delayMs(0));
    TEST_ASSERT_EQUAL_UINT32(2000, pairingPoll::delayMs(60UL * 1000UL));
    TEST_ASSERT_EQUAL_UINT32(2000, pairingPoll::delayMs(3UL * 60UL * 1000UL - 1));
}

// A Trainer left on the pairing screen asks every ten seconds after that, for
// as long as it stays there.
void test_a_trainer_left_on_the_screen_asks_every_ten_seconds() {
    TEST_ASSERT_EQUAL_UINT32(10000, pairingPoll::delayMs(3UL * 60UL * 1000UL));
    TEST_ASSERT_EQUAL_UINT32(10000, pairingPoll::delayMs(24UL * 3600UL * 1000UL));
    TEST_ASSERT_EQUAL_UINT32(10000, pairingPoll::delayMs(UINT32_MAX));
}

// An answer from the dashboard does not change half a second later, so it is
// not asked again within the round.
void test_an_answer_is_not_asked_again() {
    TEST_ASSERT_FALSE(pairingPoll::retryAfter(200));
    TEST_ASSERT_FALSE(pairingPoll::retryAfter(400));
    TEST_ASSERT_FALSE(pairingPoll::retryAfter(401));
    TEST_ASSERT_FALSE(pairingPoll::retryAfter(403));
    TEST_ASSERT_FALSE(pairingPoll::retryAfter(418));  // not paired
    TEST_ASSERT_FALSE(pairingPoll::retryAfter(429));  // rate limited
}

// No answer (HTTPClient's negative codes) or a server error can be different
// on the next try.
void test_no_answer_or_a_server_error_is_asked_again() {
    TEST_ASSERT_TRUE(pairingPoll::retryAfter(-1));   // connection refused
    TEST_ASSERT_TRUE(pairingPoll::retryAfter(-11));  // read timeout
    TEST_ASSERT_TRUE(pairingPoll::retryAfter(0));
    TEST_ASSERT_TRUE(pairingPoll::retryAfter(500));
    TEST_ASSERT_TRUE(pairingPoll::retryAfter(503));
    TEST_ASSERT_TRUE(pairingPoll::retryAfter(504));
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_the_first_three_minutes_ask_every_two_seconds);
    RUN_TEST(test_a_trainer_left_on_the_screen_asks_every_ten_seconds);
    RUN_TEST(test_an_answer_is_not_asked_again);
    RUN_TEST(test_no_answer_or_a_server_error_is_asked_again);
    return UNITY_END();
}
