#include <unity.h>

#include <algorithm>
#include <cstdint>
#include <vector>

// The native environment builds no application sources; this header is pure.
#include "../../src/state/countdown.h"

void setUp() {}
void tearDown() {}

namespace {

constexpr uint32_t PASS_MS = 100;

// The countdown as the firmware drives it. The state machine draws the first
// page and begins; the header bar sleeps for as long as it may, and sends a
// step when one is due; the state machine then draws the next page or, when
// all have had their second, begins the game.
struct Trainer {
    explicit Trainer(const uint32_t startedAt) : now(startedAt) {}

    Countdown countdown;
    uint32_t now;
    std::vector<uint32_t> pageAt;  // when each page appeared
    uint32_t gameAt = 0;
    bool playing = false;

    void start() {
        pageAt.push_back(now);
        countdown.begin(now);
    }

    // state/machine.h: play.begin + event<countdown_step>.
    void step() {
        if (countdown.over(now)) {
            countdown.end();
            playing = true;
            gameAt = now;
        } else if (countdown.turnPage(now)) {
            pageAt.push_back(now);
        }
    }

    // One pass of the header bar that needs `workMs` for the rest of its work.
    void pass(const uint32_t workMs = 0) {
        if (countdown.due(now)) step();
        now += workMs;
        // Nothing sleeps for less than a tick.
        now += std::max<uint32_t>(1, countdown.msLeft(now, PASS_MS));
    }

    void runUntilPlaying(const uint32_t workMs = 0) {
        for (int passes = 0; !playing && passes < 10000; ++passes) pass(workMs);
    }
};

}  // namespace

void test_every_page_stands_for_a_second() {
    Trainer trainer(5000);
    trainer.start();
    trainer.runUntilPlaying();

    TEST_ASSERT_TRUE(trainer.playing);
    TEST_ASSERT_EQUAL(Countdown::PAGES, trainer.pageAt.size());
    TEST_ASSERT_EQUAL_UINT32(5000, trainer.pageAt[0]);
    TEST_ASSERT_EQUAL_UINT32(6000, trainer.pageAt[1]);
    TEST_ASSERT_EQUAL_UINT32(7000, trainer.pageAt[2]);
    TEST_ASSERT_EQUAL_UINT32(8000, trainer.pageAt[3]);
    TEST_ASSERT_EQUAL_UINT32(9000, trainer.gameAt);
}

// A slow pass makes one page late, not the ones after it.
void test_lateness_does_not_add_up() {
    Trainer trainer(0);
    trainer.start();
    trainer.runUntilPlaying(37);

    TEST_ASSERT_TRUE(trainer.playing);
    for (int page = 1; page < Countdown::PAGES; ++page)
        TEST_ASSERT_UINT32_WITHIN(38, page * Countdown::PAGE_MS + 19,
                                  trainer.pageAt[page]);
    TEST_ASSERT_UINT32_WITHIN(38, 4 * Countdown::PAGE_MS + 19, trainer.gameAt);
}

// The page on the screen gives way as soon as its second is over, not at the
// header bar's next regular pass.
void test_the_header_bar_sleeps_no_longer_than_the_page_stands() {
    Countdown countdown;
    TEST_ASSERT_EQUAL_UINT32(PASS_MS, countdown.msLeft(0, PASS_MS));

    countdown.begin(0);
    TEST_ASSERT_EQUAL_UINT32(PASS_MS, countdown.msLeft(0, PASS_MS));
    TEST_ASSERT_EQUAL_UINT32(PASS_MS, countdown.msLeft(900, PASS_MS));
    TEST_ASSERT_EQUAL_UINT32(40, countdown.msLeft(960, PASS_MS));
    TEST_ASSERT_EQUAL_UINT32(0, countdown.msLeft(1000, PASS_MS));
    TEST_ASSERT_EQUAL_UINT32(0, countdown.msLeft(1700, PASS_MS));

    countdown.end();
    TEST_ASSERT_EQUAL_UINT32(PASS_MS, countdown.msLeft(1700, PASS_MS));
}

void test_a_page_is_not_turned_early() {
    Countdown countdown;
    countdown.begin(0);
    TEST_ASSERT_FALSE(countdown.due(999));
    TEST_ASSERT_FALSE(countdown.turnPage(999));
    TEST_ASSERT_EQUAL(0, countdown.page());
    TEST_ASSERT_TRUE(countdown.turnPage(1000));
    TEST_ASSERT_EQUAL(1, countdown.page());
    TEST_ASSERT_FALSE(countdown.turnPage(1000));
    TEST_ASSERT_EQUAL(1, countdown.page());
}

// The clock can pass the last second between the question whether the game
// begins and the request for the next page. There is none after "Good Luck!".
void test_the_last_page_has_no_next_one() {
    Countdown countdown;
    countdown.begin(0);
    TEST_ASSERT_TRUE(countdown.turnPage(1000));
    TEST_ASSERT_TRUE(countdown.turnPage(2000));
    TEST_ASSERT_FALSE(countdown.over(3000));
    TEST_ASSERT_TRUE(countdown.turnPage(3000));
    TEST_ASSERT_EQUAL(Countdown::PAGES - 1, countdown.page());

    TEST_ASSERT_FALSE(countdown.over(3999));
    TEST_ASSERT_FALSE(countdown.turnPage(4000));
    TEST_ASSERT_EQUAL(Countdown::PAGES - 1, countdown.page());
    TEST_ASSERT_TRUE(countdown.over(4000));
}

// Ended in the countdown: no page follows and no game begins.
void test_a_countdown_that_was_left_does_nothing_more() {
    Trainer trainer(0);
    trainer.start();
    while (trainer.pageAt.size() < 2) trainer.pass();
    trainer.countdown.end();
    TEST_ASSERT_FALSE(trainer.countdown.running());
    for (int passes = 0; passes < 100; ++passes) trainer.pass();

    TEST_ASSERT_FALSE(trainer.playing);
    TEST_ASSERT_EQUAL(2, trainer.pageAt.size());
}

// The header bar found a step due, but the game was ended and started again
// before the state machine took it: the new countdown keeps its first page.
void test_a_step_for_an_earlier_countdown_does_nothing() {
    Trainer trainer(0);
    trainer.start();
    while (!trainer.playing) trainer.pass();
    trainer.playing = false;
    trainer.pageAt.clear();

    trainer.start();
    trainer.step();
    TEST_ASSERT_FALSE(trainer.playing);
    TEST_ASSERT_EQUAL(1, trainer.pageAt.size());
    TEST_ASSERT_EQUAL(0, trainer.countdown.page());
}

// millis() starts again at zero after 49.7 days.
void test_the_clock_may_start_again_in_a_countdown() {
    const uint32_t start = UINT32_MAX - 1500;
    Trainer trainer(start);
    trainer.start();
    trainer.runUntilPlaying();

    TEST_ASSERT_TRUE(trainer.playing);
    TEST_ASSERT_EQUAL(Countdown::PAGES, trainer.pageAt.size());
    TEST_ASSERT_EQUAL_UINT32(4 * Countdown::PAGE_MS, trainer.gameAt - start);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_every_page_stands_for_a_second);
    RUN_TEST(test_lateness_does_not_add_up);
    RUN_TEST(test_the_header_bar_sleeps_no_longer_than_the_page_stands);
    RUN_TEST(test_a_page_is_not_turned_early);
    RUN_TEST(test_the_last_page_has_no_next_one);
    RUN_TEST(test_a_countdown_that_was_left_does_nothing_more);
    RUN_TEST(test_a_step_for_an_earlier_countdown_does_nothing);
    RUN_TEST(test_the_clock_may_start_again_in_a_countdown);
    return UNITY_END();
}
