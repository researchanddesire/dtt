#include <unity.h>

// The native environment builds no application sources; this header is pure.
#include "../../src/utils/advertisingKeeper.h"

void setUp() {}
void tearDown() {}

namespace {
constexpr uint32_t WAIT_MS = AdvertisingKeeper::OFF_BEFORE_START_MS;
}  // namespace

void test_a_trainer_that_advertises_is_left_alone() {
    AdvertisingKeeper keeper;
    TEST_ASSERT_FALSE(keeper.due(true, true, 0));
    TEST_ASSERT_FALSE(keeper.due(true, true, 10 * WAIT_MS));
}

void test_a_trainer_with_a_client_is_left_alone() {
    AdvertisingKeeper keeper;
    TEST_ASSERT_FALSE(keeper.due(false, false, 0));
    TEST_ASSERT_FALSE(keeper.due(false, false, 10 * WAIT_MS));
}

// The radio stops advertising as soon as it has accepted a client, a moment
// before NimBLE reports the connection.
void test_a_connection_being_set_up_is_given_its_time() {
    AdvertisingKeeper keeper;
    TEST_ASSERT_FALSE(keeper.due(true, false, 1000));
    TEST_ASSERT_FALSE(keeper.due(true, false, 1000 + WAIT_MS - 1));
    TEST_ASSERT_FALSE(keeper.due(false, false, 1000 + WAIT_MS));
    // The client leaves later: the wait starts anew.
    TEST_ASSERT_FALSE(keeper.due(true, false, 60000));
    TEST_ASSERT_FALSE(keeper.due(true, false, 60000 + WAIT_MS - 1));
    TEST_ASSERT_FALSE(keeper.due(true, true, 60000 + WAIT_MS));
}

// The fault: the connection broke before it was complete, and no event ever
// started advertising again.
void test_a_trainer_that_stays_silent_starts_again_and_again() {
    AdvertisingKeeper keeper;
    uint32_t now = 5000;
    TEST_ASSERT_FALSE(keeper.due(true, false, now));
    for (int attempt = 0; attempt < 10; ++attempt) {
        TEST_ASSERT_FALSE(keeper.due(true, false, now + WAIT_MS - 1));
        now += WAIT_MS;
        TEST_ASSERT_TRUE(keeper.due(true, false, now));
        // Once per wait, however often it is asked.
        TEST_ASSERT_FALSE(keeper.due(true, false, now));
        TEST_ASSERT_FALSE(keeper.due(true, false, now + 100));
    }
    TEST_ASSERT_FALSE(keeper.due(true, true, now + 200));
}

void test_the_wait_survives_the_millisecond_counter_wrapping() {
    AdvertisingKeeper keeper;
    const uint32_t silentAt = UINT32_MAX - 500;
    TEST_ASSERT_FALSE(keeper.due(true, false, silentAt));
    TEST_ASSERT_FALSE(keeper.due(true, false, silentAt + WAIT_MS - 1));
    TEST_ASSERT_TRUE(keeper.due(true, false, silentAt + WAIT_MS));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_a_trainer_that_advertises_is_left_alone);
    RUN_TEST(test_a_trainer_with_a_client_is_left_alone);
    RUN_TEST(test_a_connection_being_set_up_is_given_its_time);
    RUN_TEST(test_a_trainer_that_stays_silent_starts_again_and_again);
    RUN_TEST(test_the_wait_survives_the_millisecond_counter_wrapping);
    return UNITY_END();
}
