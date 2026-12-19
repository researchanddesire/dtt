#include <unity.h>

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

// The native environment builds no application sources; this header is pure.
#include "HeldCalibration.h"

void setUp() {}
void tearDown() {}

namespace {

// The parts of Session, Toy and Segment that HeldCalibration.h reads, with
// std::string in place of Arduino's String.
struct FakeCalibration {
    bool isCalibrated = false;
};

struct FakeToy {
    std::string id;
    FakeCalibration calibration;
};

struct FakeParams {
    float startPosition = 0.0f;
    float endPosition = 0.0f;
};

struct FakeSegment {
    FakeParams params;
};

struct FakeSession {
    std::optional<FakeToy> toy;
    std::vector<FakeSegment> segments;
    bool isCalibrated = false;
    float calibratedMinPosition = 0.0f;  // tip (start position)
    float calibratedMaxPosition = 0.0f;  // deepest (end position)
    uint32_t calibratedToyKey = 0;
};

const char *const PLACEHOLDER = "_default";
constexpr float PAGE_TIP_CM = 16.0f;
constexpr float PAGE_DEEP_CM = 2.0f;
constexpr float TRAINER_TIP_CM = 16.0f;
constexpr float TRAINER_DEEP_CM = 4.0f;

FakeToy toy(const std::string &id, bool calibrated = false) {
    return FakeToy{id, FakeCalibration{calibrated}};
}

// A page as sessionFromJson leaves it before any calibration is put on it:
// its own positions in every segment, the trainer's held calibration as it
// was before the page came.
void loadPage(FakeSession &session, std::optional<FakeToy> pageToy,
              size_t segments = 3) {
    session.toy = pageToy;
    session.segments.assign(segments,
                            FakeSegment{FakeParams{PAGE_TIP_CM, PAGE_DEEP_CM}});
}

// captureMaxPosition on the trainer.
void calibrateOnTrainer(FakeSession &session, float tipCm, float deepCm) {
    session.calibratedMinPosition = tipCm;
    session.calibratedMaxPosition = deepCm;
    for (auto &segment : session.segments) {
        segment.params.startPosition = tipCm;
        segment.params.endPosition = deepCm;
    }
    session.isCalibrated = true;
    noteCalibratedToy(session, PLACEHOLDER);
}

void assertSegments(const FakeSession &session, float tipCm, float deepCm) {
    TEST_ASSERT_FALSE(session.segments.empty());
    for (const auto &segment : session.segments) {
        TEST_ASSERT_EQUAL_FLOAT(tipCm, segment.params.startPosition);
        TEST_ASSERT_EQUAL_FLOAT(deepCm, segment.params.endPosition);
    }
}

}  // namespace

// Before any calibration the page's positions stay, and the trainer asks.
void test_nothing_held_keeps_the_page() {
    FakeSession session;
    loadPage(session, toy("toy-a"));
    TEST_ASSERT_EQUAL(HeldCalibration::None,
                      applyHeldCalibration(session, PLACEHOLDER));
    TEST_ASSERT_FALSE(session.isCalibrated);
    assertSegments(session, PAGE_TIP_CM, PAGE_DEEP_CM);
}

// A page with a usable toy calibration brings its own range.
void test_a_calibrated_page_brings_its_own_range() {
    FakeSession session;
    loadPage(session, toy("toy-a"));
    calibrateOnTrainer(session, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    loadPage(session, toy("toy-a", true));
    TEST_ASSERT_EQUAL(HeldCalibration::None,
                      applyHeldCalibration(session, PLACEHOLDER));
    assertSegments(session, PAGE_TIP_CM, PAGE_DEEP_CM);
}

// The reported case: calibrated on the trainer (tip 16 cm, deepest 4 cm), the
// upload never reached the dashboard, "Start again" loads the same page with
// its 16 / 2 cm positions. The session trains on the calibration.
void test_a_reloaded_page_trains_on_the_trainer_calibration() {
    FakeSession session;
    loadPage(session, toy("toy-a"));
    calibrateOnTrainer(session, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    assertSegments(session, TRAINER_TIP_CM, TRAINER_DEEP_CM);

    loadPage(session, toy("toy-a"));
    assertSegments(session, PAGE_TIP_CM, PAGE_DEEP_CM);
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(session, PLACEHOLDER));
    TEST_ASSERT_TRUE(session.isCalibrated);
    assertSegments(session, TRAINER_TIP_CM, TRAINER_DEEP_CM);
}

// The next page of a longer session (fetched mid-session) is the same case.
void test_every_segment_of_a_later_page_gets_the_range() {
    FakeSession session;
    loadPage(session, toy("toy-a"));
    calibrateOnTrainer(session, 18.5f, 6.0f);
    loadPage(session, toy("toy-a"), 10);
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(session, PLACEHOLDER));
    TEST_ASSERT_EQUAL(10, session.segments.size());
    assertSegments(session, 18.5f, 6.0f);
}

// A page that names another toy asks for a new calibration, as it would for
// any toy the trainer has no range for, and keeps its positions meanwhile.
void test_another_toy_asks_again() {
    FakeSession session;
    loadPage(session, toy("toy-a"));
    calibrateOnTrainer(session, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    loadPage(session, toy("toy-b"));
    TEST_ASSERT_EQUAL(HeldCalibration::AskAgain,
                      applyHeldCalibration(session, PLACEHOLDER));
    TEST_ASSERT_FALSE(session.isCalibrated);
    assertSegments(session, PAGE_TIP_CM, PAGE_DEEP_CM);

    // Loading it again does not bring the other toy's range back.
    loadPage(session, toy("toy-b"));
    TEST_ASSERT_EQUAL(HeldCalibration::None,
                      applyHeldCalibration(session, PLACEHOLDER));
    TEST_ASSERT_FALSE(session.isCalibrated);
}

// Calibrating the new toy makes its range the held one.
void test_a_new_calibration_belongs_to_the_new_toy() {
    FakeSession session;
    loadPage(session, toy("toy-a"));
    calibrateOnTrainer(session, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    loadPage(session, toy("toy-b"));
    applyHeldCalibration(session, PLACEHOLDER);
    calibrateOnTrainer(session, 12.0f, 5.0f);
    TEST_ASSERT_EQUAL_UINT32(toyKey(std::string("toy-b"), PLACEHOLDER),
                             session.calibratedToyKey);

    loadPage(session, toy("toy-b"));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(session, PLACEHOLDER));
    assertSegments(session, 12.0f, 5.0f);
    loadPage(session, toy("toy-a"));
    TEST_ASSERT_EQUAL(HeldCalibration::AskAgain,
                      applyHeldCalibration(session, PLACEHOLDER));
}

// Without a named toy on either side the calibration is the toy in use: a
// controller app's session (no toy), a page after a calibration made on a
// page without a toy, or on the recovery session's placeholder toy.
void test_without_a_named_toy_the_calibration_is_kept() {
    FakeSession controller;
    loadPage(controller, toy("toy-a"));
    calibrateOnTrainer(controller, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    loadPage(controller, std::nullopt);
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(controller, PLACEHOLDER));
    assertSegments(controller, TRAINER_TIP_CM, TRAINER_DEEP_CM);

    FakeSession noToy;
    loadPage(noToy, std::nullopt);
    calibrateOnTrainer(noToy, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    TEST_ASSERT_EQUAL_UINT32(0, noToy.calibratedToyKey);
    loadPage(noToy, toy("toy-a"));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(noToy, PLACEHOLDER));
    assertSegments(noToy, TRAINER_TIP_CM, TRAINER_DEEP_CM);

    FakeSession recovery;
    loadPage(recovery, toy(PLACEHOLDER));
    calibrateOnTrainer(recovery, TRAINER_TIP_CM, TRAINER_DEEP_CM);
    loadPage(recovery, toy("toy-a"));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(recovery, PLACEHOLDER));
    assertSegments(recovery, TRAINER_TIP_CM, TRAINER_DEEP_CM);
}

// A dashboard calibration also belongs to its toy: a later page for that toy
// that comes without one keeps the range, another toy asks again.
void test_a_page_calibration_is_held_for_its_toy() {
    FakeSession session;
    loadPage(session, toy("toy-a", true));
    // What sessionFromJson does for a calibrated page.
    session.isCalibrated = true;
    session.calibratedMinPosition = 15.0f;
    session.calibratedMaxPosition = 3.5f;
    noteCalibratedToy(session, PLACEHOLDER);
    TEST_ASSERT_EQUAL_UINT32(toyKey(std::string("toy-a"), PLACEHOLDER),
                             session.calibratedToyKey);

    loadPage(session, toy("toy-a"));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied,
                      applyHeldCalibration(session, PLACEHOLDER));
    assertSegments(session, 15.0f, 3.5f);
    loadPage(session, toy("toy-c"));
    TEST_ASSERT_EQUAL(HeldCalibration::AskAgain,
                      applyHeldCalibration(session, PLACEHOLDER));
}

void test_the_decision_table() {
    const uint32_t none = 0;
    const uint32_t a = toyKey(std::string("toy-a"), PLACEHOLDER);
    const uint32_t b = toyKey(std::string("toy-b"), PLACEHOLDER);
    TEST_ASSERT_EQUAL(HeldCalibration::None, heldCalibrationFor(true, true, a, b));
    TEST_ASSERT_EQUAL(HeldCalibration::None, heldCalibrationFor(false, false, a, a));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied, heldCalibrationFor(false, true, a, a));
    TEST_ASSERT_EQUAL(HeldCalibration::AskAgain, heldCalibrationFor(false, true, a, b));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied, heldCalibrationFor(false, true, none, b));
    TEST_ASSERT_EQUAL(HeldCalibration::Applied, heldCalibrationFor(false, true, a, none));
}

// No toy and the placeholder both read as "no toy named"; real ids differ.
void test_toy_keys() {
    TEST_ASSERT_EQUAL_UINT32(0, toyKey(std::string(), PLACEHOLDER));
    TEST_ASSERT_EQUAL_UINT32(0, toyKey(std::string(PLACEHOLDER), PLACEHOLDER));
    const uint32_t a = toyKey(std::string("toy-a"), PLACEHOLDER);
    TEST_ASSERT_NOT_EQUAL(0, a);
    TEST_ASSERT_EQUAL_UINT32(a, toyKey(std::string("toy-a"), PLACEHOLDER));
    TEST_ASSERT_NOT_EQUAL(a, toyKey(std::string("toy-b"), PLACEHOLDER));
    // Dashboard toy ids are numbers; neighbours must not collide.
    TEST_ASSERT_NOT_EQUAL(toyKey(std::string("41"), PLACEHOLDER),
                          toyKey(std::string("42"), PLACEHOLDER));
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_nothing_held_keeps_the_page);
    RUN_TEST(test_a_calibrated_page_brings_its_own_range);
    RUN_TEST(test_a_reloaded_page_trains_on_the_trainer_calibration);
    RUN_TEST(test_every_segment_of_a_later_page_gets_the_range);
    RUN_TEST(test_another_toy_asks_again);
    RUN_TEST(test_a_new_calibration_belongs_to_the_new_toy);
    RUN_TEST(test_without_a_named_toy_the_calibration_is_kept);
    RUN_TEST(test_a_page_calibration_is_held_for_its_toy);
    RUN_TEST(test_the_decision_table);
    RUN_TEST(test_toy_keys);
    return UNITY_END();
}
