#include <unity.h>

#include <string>
#include <vector>

// The native environment builds no application sources; this header is pure.
#include "SegmentList.h"

void setUp() {}
void tearDown() {}

namespace {

// Stands in for Segment: a value that owns heap memory, like its Strings.
struct FakeSegment {
    std::string id;
    float startPosition = 0.0f;
};

void loadPage(std::vector<FakeSegment> &segments, std::size_t count) {
    resetSegmentList(segments, count);
    for (std::size_t index = 0; index < count; ++index)
        segments.push_back(FakeSegment{"segment-" + std::to_string(index), 1.0f});
}

void test_a_page_takes_exactly_its_size() {
    std::vector<FakeSegment> segments;
    loadPage(segments, 100);
    TEST_ASSERT_EQUAL_UINT32(100, segments.size());
    TEST_ASSERT_EQUAL_UINT32(100, segments.capacity());
}

void test_a_page_is_read_without_moving_the_list() {
    std::vector<FakeSegment> segments;
    resetSegmentList(segments, 10);
    const FakeSegment *storage = segments.data();
    for (int index = 0; index < 10; ++index) segments.push_back(FakeSegment{});
    TEST_ASSERT_EQUAL_PTR(storage, segments.data());
}

void test_a_short_page_after_a_long_one_gives_the_room_back() {
    std::vector<FakeSegment> segments;
    loadPage(segments, 100);
    loadPage(segments, 3);
    TEST_ASSERT_EQUAL_UINT32(3, segments.size());
    TEST_ASSERT_EQUAL_UINT32(3, segments.capacity());
    TEST_ASSERT_EQUAL_STRING("segment-2", segments[2].id.c_str());
}

void test_an_empty_page_holds_no_storage() {
    std::vector<FakeSegment> segments;
    loadPage(segments, 4);
    loadPage(segments, 0);
    TEST_ASSERT_EQUAL_UINT32(0, segments.size());
    TEST_ASSERT_EQUAL_UINT32(0, segments.capacity());
}

void test_growing_by_doubling_is_what_it_replaces() {
    // What clear() and push_back alone kept after a 100-segment page.
    std::vector<FakeSegment> segments;
    for (int index = 0; index < 100; ++index) segments.push_back(FakeSegment{});
    segments.clear();
    for (int index = 0; index < 3; ++index) segments.push_back(FakeSegment{});
    TEST_ASSERT_GREATER_OR_EQUAL_UINT32(100, segments.capacity());
}

}  // namespace

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_a_page_takes_exactly_its_size);
    RUN_TEST(test_a_page_is_read_without_moving_the_list);
    RUN_TEST(test_a_short_page_after_a_long_one_gives_the_room_back);
    RUN_TEST(test_an_empty_page_holds_no_storage);
    RUN_TEST(test_growing_by_doubling_is_what_it_replaces);
    return UNITY_END();
}
