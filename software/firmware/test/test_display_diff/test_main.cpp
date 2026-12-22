#include <unity.h>

#include <cstring>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/display_diff.h"

using display_diff::changedSpans;
using display_diff::Span;

void setUp() {}
void tearDown() {}

static uint8_t shown[display_diff::rowBytes];
static uint8_t next[display_diff::rowBytes];

static void sameRows() {
    memset(shown, 0x5a, sizeof(shown));
    memcpy(next, shown, sizeof(next));
}

static void touch(int tile) { next[tile * display_diff::tileBytes + 3] ^= 0x01; }

void test_an_unchanged_row_sends_nothing() {
    sameRows();
    Span spans[display_diff::maxSpans];
    TEST_ASSERT_EQUAL_INT(0, changedSpans(shown, next, spans));
}

void test_one_changed_pixel_sends_one_tile() {
    sameRows();
    touch(11);
    Span spans[display_diff::maxSpans];
    TEST_ASSERT_EQUAL_INT(1, changedSpans(shown, next, spans));
    TEST_ASSERT_EQUAL_UINT8(11, spans[0].column);
    TEST_ASSERT_EQUAL_UINT8(1, spans[0].count);
}

void test_the_two_ends_of_a_box_are_sent_as_two_short_runs() {
    // Both ends of the depth window moved: the tiles between them stay off
    // the bus.
    sameRows();
    touch(0);
    touch(1);
    touch(14);
    Span spans[display_diff::maxSpans];
    TEST_ASSERT_EQUAL_INT(2, changedSpans(shown, next, spans));
    TEST_ASSERT_EQUAL_UINT8(0, spans[0].column);
    TEST_ASSERT_EQUAL_UINT8(2, spans[0].count);
    TEST_ASSERT_EQUAL_UINT8(14, spans[1].column);
    TEST_ASSERT_EQUAL_UINT8(1, spans[1].count);
}

void test_a_one_tile_gap_is_joined_and_a_two_tile_gap_is_not() {
    sameRows();
    touch(4);
    touch(6);   // one unchanged tile between: cheaper to send it
    touch(9);   // two unchanged tiles between: a new run
    Span spans[display_diff::maxSpans];
    TEST_ASSERT_EQUAL_INT(2, changedSpans(shown, next, spans));
    TEST_ASSERT_EQUAL_UINT8(4, spans[0].column);
    TEST_ASSERT_EQUAL_UINT8(3, spans[0].count);
    TEST_ASSERT_EQUAL_UINT8(9, spans[1].column);
    TEST_ASSERT_EQUAL_UINT8(1, spans[1].count);
}

void test_a_whole_changed_row_is_one_run() {
    sameRows();
    for (int tile = 0; tile < display_diff::tileColumns; ++tile) touch(tile);
    Span spans[display_diff::maxSpans];
    TEST_ASSERT_EQUAL_INT(1, changedSpans(shown, next, spans));
    TEST_ASSERT_EQUAL_UINT8(0, spans[0].column);
    TEST_ASSERT_EQUAL_UINT8(16, spans[0].count);
}

void test_every_changed_tile_is_covered_even_past_the_run_limit() {
    // Changed tiles three apart would be six runs; a seventh must not be lost.
    sameRows();
    for (int tile = 0; tile < display_diff::tileColumns; tile += 3) touch(tile);
    Span wide[display_diff::maxSpans];
    const int found = changedSpans(shown, next, wide, 1);
    TEST_ASSERT_LESS_OR_EQUAL_INT(display_diff::maxSpans, found);
    bool covered[display_diff::tileColumns] = {};
    for (int index = 0; index < found; ++index)
        for (int tile = wide[index].column; tile < wide[index].column + wide[index].count; ++tile)
            covered[tile] = true;
    for (int tile = 0; tile < display_diff::tileColumns; tile += 3) TEST_ASSERT_TRUE(covered[tile]);
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_an_unchanged_row_sends_nothing);
    RUN_TEST(test_one_changed_pixel_sends_one_tile);
    RUN_TEST(test_the_two_ends_of_a_box_are_sent_as_two_short_runs);
    RUN_TEST(test_a_one_tile_gap_is_joined_and_a_two_tile_gap_is_not);
    RUN_TEST(test_a_whole_changed_row_is_one_run);
    RUN_TEST(test_every_changed_tile_is_covered_even_past_the_run_limit);
    return UNITY_END();
}
