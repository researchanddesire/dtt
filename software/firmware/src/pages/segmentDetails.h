#ifndef DTT_SEGMENT_DETAILS_H
#define DTT_SEGMENT_DETAILS_H

// The line under the segment's name on the segment page (drawSegmentDetails):
// what the segment asks for, then its difficulty when the whole line still
// fits on the page. test/test_text_page_fit checks it with the page font.
//
// No Arduino types here, so the native tests can include this header.
#include <cmath>
#include <cstddef>
#include <cstdio>

#include "../constants/strings.h"

namespace segmentDetails {

// What the target of a segment counts.
enum class Goal {
    REPETITIONS,  // repetition and bounce: "20 reps"
    SECONDS,      // endurance: "45 s"
    PACE,         // freeform: its length and the pace, "5 min @ 60 RPM"
};

// The page draws the line at x 0, centred, as wide as the display. Under the
// icon and the segment's name there is room for this one line only.
constexpr int LINE_WIDTH = 128;

// Writes the goal into `out` and returns its length, as snprintf does.
//
// A freeform segment's target is its length in seconds (FreeformSegment counts
// it down; the dashboard sends its minutes times 60) and its pace is
// trainingSpeed, in strokes a minute. A whole number of minutes reads as
// minutes. A pace that is not a positive number is left out.
inline int formatGoal(char* out, std::size_t size, Goal goal, int target,
                      float rpm) {
    if (goal == Goal::REPETITIONS) {
        return std::snprintf(out, size, "%d %s", target, REPETITIONS_SHORT);
    }
    if (goal == Goal::SECONDS) {
        return std::snprintf(out, size, "%d %s", target, SECONDS_SHORT);
    }

    const bool minutes = target >= 60 && target % 60 == 0;
    const int length = minutes ? target / 60 : target;
    const char* unit = minutes ? MINUTES_SHORT : SECONDS_SHORT;
    if (!std::isfinite(rpm) || rpm <= 0.0f || rpm >= 100000.0f) {
        return std::snprintf(out, size, "%d %s", length, unit);
    }

    const float rounded = std::round(rpm);
    if (std::fabs(rpm - rounded) < 0.05f) {
        return std::snprintf(out, size, "%d %s @ %ld %s", length, unit,
                             static_cast<long>(rounded), RPM_SHORT);
    }
    return std::snprintf(out, size, "%d %s @ %.1f %s", length, unit,
                         static_cast<double>(rpm), RPM_SHORT);
}

// The goal, then " / " and the difficulty when that is not empty and the line
// is at most LINE_WIDTH pixels wide; otherwise the goal alone, so the line
// never wraps onto the footer row, where it would not be seen. `widthOf`
// returns the drawn width of a string in the page font, or a negative number
// when it cannot tell.
template <typename Text, typename WidthOf>
Text line(const Text& goal, const Text& difficulty, WidthOf widthOf) {
    if (difficulty.length() == 0) return goal;
    Text withDifficulty = goal;
    withDifficulty += SLASH;
    withDifficulty += difficulty;
    const int width = widthOf(withDifficulty);
    return (width >= 0 && width <= LINE_WIDTH) ? withDifficulty : goal;
}

}  // namespace segmentDetails

#endif  // DTT_SEGMENT_DETAILS_H
