#include <unity.h>

#include <string>
#include <utility>
#include <vector>

// strings.h checks the pairing link against the dashboard origin; the native
// build has none, so give it the production one.
#define RAD_SERVER "https://dashboard.researchanddesire.com"
#include "../../src/constants/strings.h"
#include "../../src/pages/failedPage.h"
#include "../../src/pages/footerLayout.h"
#include "../../src/pages/provisionErrorPage.h"
#include "../../src/pages/qrLink.h"
#include "../../src/pages/segmentDetails.h"
#include "../../src/pages/textWrap.h"
#include "../../src/pages/titledPage.h"
#include "helvB08Widths.h"
#include "helvR08Widths.h"

void setUp() {}
void tearDown() {}

namespace {

constexpr int DISPLAY_WIDTH = 128;

std::vector<std::string> wrap(const std::string& text) {
    std::vector<std::string> lines;
    textWrap::forEachLine(text, DISPLAY_WIDTH, helvR08::strWidth,
                          [&](const std::string& l) { lines.push_back(l); });
    return lines;
}

void assertFitsUnderIcon(const char* text) {
    const auto lines = wrap(text);
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(textWrap::LINES_UNDER_ICON, lines.size(),
                                      text);
}

}  // namespace

// The widths the page font gives these lines on the Trainer (u8g2
// getStrWidth, measured with U8g2 2.36.12 on a computer).
void test_widths_match_the_page_font() {
    TEST_ASSERT_EQUAL(109, helvR08::strWidth("Using your last session."));
    TEST_ASSERT_EQUAL(115, helvR08::strWidth("Grades save once online."));
    TEST_ASSERT_EQUAL(116, helvR08::strWidth("You're offline. Using your"));
    TEST_ASSERT_EQUAL(122, helvR08::strWidth("last session - grades won't"));
    TEST_ASSERT_EQUAL(124, helvR08::strWidth("Well done! You finished the"));
    TEST_ASSERT_EQUAL(0, helvR08::strWidth(""));
}

// Icon rows 8-28, a 4-row gap, then baselines 41 and 52: their descenders end
// at rows 42 and 53. A third line at 63 would cover rows 54-64, mostly the
// footer row, which the page refresh does not send and where the button hint
// is drawn: only the tops of its tall letters showed, as dots above the hint.
void test_two_lines_fit_under_an_icon() {
    TEST_ASSERT_EQUAL(2, textWrap::LINES_UNDER_ICON);
    TEST_ASSERT_EQUAL(4, textWrap::linesThatFit(textWrap::PAGE_TOP));
}

void test_the_offline_page_text_fits() {
    const auto lines = wrap(PAGE_OFFLINE_CONTENT);
    TEST_ASSERT_EQUAL(2, lines.size());
    TEST_ASSERT_EQUAL_STRING("Using your last session.", lines[0].c_str());
    TEST_ASSERT_EQUAL_STRING("Grades save once online.", lines[1].c_str());
}

// researchanddesire/rad-app#3421: the old text took three lines and the
// Trainer showed only "You're offline. Using your / last session - grades
// won't".
void test_the_old_offline_text_did_not_fit() {
    const auto lines = wrap(
        "You're offline. Using your last session - grades won't save until "
        "you reconnect.");
    TEST_ASSERT_EQUAL(3, lines.size());
    TEST_ASSERT_EQUAL_STRING("save until you reconnect.", lines[2].c_str());
}

// The header row is free left of the three status icons (13 tiles); its font
// (spleen5x8) is five pixels a character.
void test_the_offline_header_fits_its_row() {
    TEST_ASSERT_LESS_OR_EQUAL(13 * 8,
                              5 * static_cast<int>(sizeof(PAGE_OFFLINE_HEADER) - 1));
}

// researchanddesire/rad-app#3516: the re-link instruction took three lines and
// the Trainer showed only "Press Re-link for this / trainer in the dashboard,".
void test_the_relink_page_shows_its_whole_instruction() {
    const auto lines = wrap(PAGE_RELINK_CONTENT);
    TEST_ASSERT_EQUAL(textWrap::LINES_UNDER_ICON, lines.size());
    TEST_ASSERT_EQUAL_STRING("Press Re-link in the", lines[0].c_str());
    TEST_ASSERT_EQUAL_STRING("dashboard, then Retry", lines[1].c_str());

    TEST_ASSERT_EQUAL(3, wrap("Press Re-link for this trainer in the "
                              "dashboard, then Retry").size());
}

// The page kept "Re-link Trainer" over any error that came after the first
// re-link answer, so a server or network fault read as a linking problem.
void test_only_the_relink_instruction_gets_the_relink_header() {
    using provisionErrorPage::header;
    TEST_ASSERT_EQUAL_STRING(PAGE_RELINK_HEADER,
                             header(std::string(PAGE_RELINK_CONTENT)));
    for (const char* error :
         {"", "HTTP 500", "Network error: read Timeout",
          "Network error, try again", "Timed out", "Save failed",
          "WiFi disconnected", "WiFi failed after 10 retries"}) {
        TEST_ASSERT_EQUAL_STRING_MESSAGE(PAGE_PROVISION_FAILED_HEADER,
                                         header(std::string(error)), error);
    }
}

// Every page that draws one of these texts under an icon.
void test_the_other_icon_page_texts_fit() {
    assertFitsUnderIcon(PAGE_SETTINGS_STALE_CONTENT);
    assertFitsUnderIcon(PAGE_FETCHING_CONTENT);
    assertFitsUnderIcon(PAGE_FINAL_CONTENT);
    assertFitsUnderIcon(PAGE_UPDATING_CONTENT);
    assertFitsUnderIcon(PAGE_PREFLIGHT_CONTENT);
}

void test_line_breaks_in_the_text_end_a_line() {
    const auto lines = wrap(PAGE_WIFI_CONTENT);
    TEST_ASSERT_EQUAL(2, lines.size());
    TEST_ASSERT_EQUAL_STRING("Connect to", lines[0].c_str());
    TEST_ASSERT_EQUAL_STRING("'Trainer Setup'", lines[1].c_str());

    const auto escaped = wrap("One\\nTwo");
    TEST_ASSERT_EQUAL(2, escaped.size());
    TEST_ASSERT_EQUAL_STRING("One", escaped[0].c_str());
    TEST_ASSERT_EQUAL_STRING("Two", escaped[1].c_str());
}

void test_a_word_wider_than_the_line_keeps_a_line_of_its_own() {
    const std::string word(30, 'W');
    const auto lines = wrap("a " + word + " b");
    TEST_ASSERT_EQUAL(3, lines.size());
    TEST_ASSERT_EQUAL_STRING(word.c_str(), lines[1].c_str());
}

// --- Footer row: the button hints (setFooter) ---

namespace {

// The hint font, spleen5x8_mu, gives every character a 5-pixel cell (U8g2
// 2.36.12 getStrWidth); setFooter draws the hints in capitals.
int hintWidth(const std::string& text) {
    return 5 * static_cast<int>(text.size());
}

// The left hint ends at least a space before the right one starts.
void assertHintsKeepApart(const std::string& left, const std::string& right) {
    const int rightX = footerLayout::rightHintX(hintWidth(right));
    const std::string message = left + " | " + right;
    TEST_ASSERT_GREATER_OR_EQUAL_MESSAGE(0, rightX, message.c_str());
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(rightX - 5, hintWidth(left),
                                      message.c_str());
}

}  // namespace

// researchanddesire/rad-app#3422: the right hint was drawn at 128 - width - 8,
// so its cell ended at column 119, next to the timeout icon's first lit
// column (121): "RESTART" and "NEXT" light column 119 and left one blank
// column. Now at least three stay blank whatever the last letter.
void test_the_right_hint_keeps_a_gap_before_the_timeout_icon() {
    TEST_ASSERT_EQUAL(120, footerLayout::TIMEOUT_TILE_X);
    TEST_ASSERT_EQUAL(121, footerLayout::TIMEOUT_ICON_FIRST_COLUMN);
    TEST_ASSERT_EQUAL(1, footerLayout::TIMEOUT_ICON_FIRST_COLUMN -
                             (128 - hintWidth("RESTART") - 8 +
                              hintWidth("RESTART")));

    for (const char* hint :
         {NEXT_HOLD_PLAY, PAGE_FINAL_RIGHT_FOOTER, "Restart", PLAY, OK_BUTTON}) {
        const int width = hintWidth(hint);
        TEST_ASSERT_EQUAL_MESSAGE(3, footerLayout::rightHintIconGap(width), hint);
        TEST_ASSERT_EQUAL_MESSAGE(118, footerLayout::rightHintX(width) + width,
                                  hint);
    }
    TEST_ASSERT_EQUAL(38, footerLayout::rightHintX(hintWidth(NEXT_HOLD_PLAY)));
}

// Every page that shows two hints, with the widest left hint it can have.
void test_both_hints_fit_side_by_side() {
    // Session, toy and segment details: "<segment>/<count>" and Next / Play
    // (a complete session has at most 8 segments; leave room for two digits).
    assertHintsKeepApart("10/10", NEXT_HOLD_PLAY);
    assertHintsKeepApart("10/10", PLAY);
    // Calibration failed.
    assertHintsKeepApart("Hold: keep", "Retry");
    // Welcome: version and serial number (the dashboard's trainer number, a
    // few digits; six leave room), then pairing and Skip / Hold Wi-Fi.
    assertHintsKeepApart("v2.10.123.DEV", "999999");
    assertHintsKeepApart(BLE_PAIRING_HINT, std::string(SKIP) + SLASH + HOLD +
                                               SPACE + WIFI);
    // Pairing page: the Trainer ID and Skip.
    assertHintsKeepApart("ID: 1234567890", PAGE_PAIRING_RIGHT_FOOTER);
    // Bluetooth pairing code, no left hint.
    assertHintsKeepApart("", BLE_PAIRING_FOOTER);
}

namespace {

std::string welcomeRightHint() {
    return std::string(SKIP) + SLASH + HOLD + SPACE + WIFI;
}

// Blank columns between the divider and each hint, taking a character's whole
// cell as lit: the left hint's last letter may light its cell's last column
// (T does), the right hint's first may light its first column (S does).
int blankLeftOfDivider(int leftWidth, int rightWidth) {
    return footerLayout::hintDividerX(leftWidth, rightWidth) - leftWidth;
}

int blankRightOfDivider(int leftWidth, int rightWidth) {
    return footerLayout::rightHintX(rightWidth) -
           footerLayout::hintDividerX(leftWidth, rightWidth) - 1;
}

}  // namespace

// researchanddesire/rad-app#3434: on the welcome page of a pairing build "2X BT"
// and "SKIP / HOLD WI-FI" stood 8 columns apart, two more than the words
// inside a hint, and read as one hint. Hints closer than two character cells
// now get a divider, a line as tall as the capitals in the middle of the gap.
void test_hints_that_stand_close_get_a_divider() {
    const int left = hintWidth(BLE_PAIRING_HINT);
    const int right = hintWidth(welcomeRightHint());
    TEST_ASSERT_EQUAL(25, left);
    TEST_ASSERT_EQUAL(33, footerLayout::rightHintX(right));
    TEST_ASSERT_EQUAL(8, footerLayout::hintGap(left, right));
    TEST_ASSERT_TRUE(footerLayout::hintsNeedDivider(left, right));
    // Measured with U8g2 2.36.12 on a computer: T lights column 24 and S
    // column 33, so columns 25-27 and 29-32 stay blank around the line.
    TEST_ASSERT_EQUAL(28, footerLayout::hintDividerX(left, right));
    TEST_ASSERT_EQUAL(3, blankLeftOfDivider(left, right));
    TEST_ASSERT_EQUAL(4, blankRightOfDivider(left, right));
    // The capitals light rows 58-63 above the baseline at 64.
    TEST_ASSERT_EQUAL(58, footerLayout::HINT_BASELINE -
                              footerLayout::HINT_CAP_HEIGHT);
}

// Every other page keeps its hints at least two cells apart, or has one hint,
// and gets no divider.
void test_hints_far_enough_apart_get_no_divider() {
    const std::vector<std::pair<std::string, std::string>> pages = {
        {"10/10", NEXT_HOLD_PLAY},
        {"10/10", PLAY},
        {"Hold: keep", "Retry"},
        {"", THREE_STRIKES_RIGHT_FOOTER},
        {"v2.10.123.DEV", "999999"},
        {"ID: 1234567890", PAGE_PAIRING_RIGHT_FOOTER},
        {"", BLE_PAIRING_FOOTER},
        {"", welcomeRightHint()},
        {BLE_PAIRING_HINT, ""},
    };
    for (const auto& [leftHint, rightHint] : pages) {
        const int left = hintWidth(leftHint);
        const int right = hintWidth(rightHint);
        const std::string message = leftHint + " | " + rightHint;
        TEST_ASSERT_FALSE_MESSAGE(footerLayout::hintsNeedDivider(left, right),
                                  message.c_str());
        if (left > 0 && right > 0) {
            TEST_ASSERT_GREATER_OR_EQUAL_MESSAGE(
                footerLayout::HINT_GAP_WITHOUT_DIVIDER,
                footerLayout::hintGap(left, right), message.c_str());
        }
    }
}

// Whatever two hints fit side by side (a space apart at least, as
// test_both_hints_fit_side_by_side asks), a divider between them stays at
// least two blank columns clear of each.
void test_a_divider_stays_clear_of_both_hints() {
    const int cell = footerLayout::HINT_CELL_WIDTH;
    int dividers = 0;
    for (int left = cell; left <= footerLayout::TIMEOUT_TILE_X; left += cell) {
        for (int right = cell; right <= footerLayout::TIMEOUT_TILE_X;
             right += cell) {
            if (footerLayout::hintGap(left, right) < cell) continue;
            if (!footerLayout::hintsNeedDivider(left, right)) continue;
            ++dividers;
            TEST_ASSERT_GREATER_OR_EQUAL(2, blankLeftOfDivider(left, right));
            TEST_ASSERT_GREATER_OR_EQUAL(2, blankRightOfDivider(left, right));
        }
    }
    TEST_ASSERT_GREATER_THAN(0, dividers);
}

// --- Segment page: the line under the segment's name (drawSegmentDetails) ---

namespace {

using segmentDetails::Goal;

std::string goalText(Goal goal, int target, float rpm) {
    char text[48];
    const int length =
        segmentDetails::formatGoal(text, sizeof(text), goal, target, rpm);
    TEST_ASSERT_LESS_THAN(static_cast<int>(sizeof(text)), length);
    return text;
}

std::string detailsLine(Goal goal, int target, float rpm,
                        const std::string& difficulty) {
    return segmentDetails::line(goalText(goal, target, rpm), difficulty,
                                helvR08::strWidth);
}

// The page has room for one line under the icon and the segment's name
// (the review capture: "Keep the pace" over "20 RPM / Medium").
void assertOneLine(const std::string& text) {
    TEST_ASSERT_EQUAL_MESSAGE(1, wrap(text).size(), text.c_str());
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(segmentDetails::LINE_WIDTH,
                                      helvR08::strWidth(text), text.c_str());
}

}  // namespace

void test_counted_segments_show_their_unit() {
    TEST_ASSERT_EQUAL_STRING("20 reps / Normal",
                             detailsLine(Goal::REPETITIONS, 20, 0, "Normal")
                                 .c_str());
    TEST_ASSERT_EQUAL_STRING("45 s / Hard",
                             detailsLine(Goal::SECONDS, 45, 0, "Hard").c_str());
    // Bluetooth sessions may leave the difficulty out.
    TEST_ASSERT_EQUAL_STRING("12 reps",
                             detailsLine(Goal::REPETITIONS, 12, 0, "").c_str());
}

// researchanddesire/rad-app#3426: a freeform segment's target is its length
// in seconds, and the page read "20 RPM / Medium" for 20 s at 30 strokes a
// minute ("300 RPM" for a 5-minute dashboard segment). The pace was nowhere.
void test_a_freeform_segment_shows_its_length_and_pace() {
    TEST_ASSERT_EQUAL_STRING("20 s @ 30 RPM / Medium",
                             detailsLine(Goal::PACE, 20, 30, "Medium").c_str());
    // The dashboard sends whole minutes, times 60.
    TEST_ASSERT_EQUAL_STRING("5 min @ 60 RPM / Normal",
                             detailsLine(Goal::PACE, 5 * 60, 60, "Normal")
                                 .c_str());
    TEST_ASSERT_EQUAL_STRING("90 s @ 45 RPM", goalText(Goal::PACE, 90, 45).c_str());
    // The dashboard allows a fractional pace.
    TEST_ASSERT_EQUAL_STRING("20 min @ 32.5 RPM",
                             goalText(Goal::PACE, 20 * 60, 32.5f).c_str());
    TEST_ASSERT_EQUAL_STRING("20 min @ 33 RPM",
                             goalText(Goal::PACE, 20 * 60, 33.02f).c_str());
    // No pace to keep: the length alone.
    TEST_ASSERT_EQUAL_STRING("20 min", goalText(Goal::PACE, 1200, 0).c_str());
    TEST_ASSERT_EQUAL_STRING("20 min", goalText(Goal::PACE, 1200, NAN).c_str());
}

// researchanddesire/rad-app#3518: the built-in session is five repetitions, but
// its page said "1 segment, 5 minutes", and it ended with the placeholder
// "Default Final Text". The description names the same goal as the segment's own
// page, and both texts take one line.
void test_the_built_in_session_says_what_it_plays() {
    TEST_ASSERT_EQUAL_STRING("1 segment, 5 reps", DEFAULT_SESSION_DESCRIPTION);
    TEST_ASSERT_EQUAL_STRING(
        ("1 segment, " + goalText(Goal::REPETITIONS, DEFAULT_SEGMENT_REPS, 0))
            .c_str(),
        DEFAULT_SESSION_DESCRIPTION);
    assertOneLine(DEFAULT_SESSION_DESCRIPTION);
    TEST_ASSERT_EQUAL_STRING("Good Job", DEFAULT_SESSION_FINAL_TEXT);
    assertOneLine(DEFAULT_SESSION_FINAL_TEXT);
}

// A line with the difficulty that would wrap loses the difficulty instead:
// its second line would sit on the footer row, where it is not seen.
void test_the_difficulty_is_left_out_when_the_line_would_wrap() {
    const std::string longest = detailsLine(Goal::PACE, 1440 * 60, 1000, "Normal");
    TEST_ASSERT_EQUAL_STRING("1440 min @ 1000 RPM", longest.c_str());
    assertOneLine(longest);
    TEST_ASSERT_EQUAL_STRING(
        "8 reps",
        detailsLine(Goal::REPETITIONS, 8, 0, std::string(40, 'W')).c_str());
    // A width the display cannot tell (it stayed busy): no difficulty.
    TEST_ASSERT_EQUAL_STRING(
        "8 reps", segmentDetails::line(std::string("8 reps"),
                                       std::string("Easy"),
                                       [](const std::string&) { return -1; })
                      .c_str());
}

// Every line the dashboard can send fits on the one line: the training form's
// limits (TrainingSettingsForm/schema.ts: repetitions up to 5000, endurance
// up to 10 h in seconds, freeform up to 24 h in minutes at 1 to 1000 RPM) and
// its difficulties (getDifficulty: Easy, Normal, Hard).
void test_every_dashboard_segment_line_fits() {
    const char* const difficulties[] = {"Easy", "Normal", "Hard"};
    const float paces[] = {1, 9, 30, 60, 99, 120, 999, 1000, 32.5f, 999.5f};
    for (const char* difficulty : difficulties) {
        for (int reps = 1; reps <= 5000; reps++) {
            assertOneLine(detailsLine(Goal::REPETITIONS, reps, 0, difficulty));
        }
        for (int seconds = 1; seconds <= 10 * 3600; seconds++) {
            assertOneLine(detailsLine(Goal::SECONDS, seconds, 0, difficulty));
        }
        for (int minutes = 1; minutes <= 24 * 60; minutes++) {
            for (float pace : paces) {
                assertOneLine(
                    detailsLine(Goal::PACE, minutes * 60, pace, difficulty));
            }
        }
    }
    // Typical plans keep their difficulty.
    TEST_ASSERT_EQUAL_STRING("20 min @ 60 RPM / Normal",
                             detailsLine(Goal::PACE, 1200, 60, "Normal").c_str());
    TEST_ASSERT_EQUAL_STRING("100 reps / Hard",
                             detailsLine(Goal::REPETITIONS, 100, 0, "Hard").c_str());
}

// --- Centred pages and the Failed page (researchanddesire/rad-app#3427) ---

// Content of `height` rows (first row to last baseline) drawn by a centred
// page keeps its last line's descenders (baseline + 1) above the footer row
// whenever it fits at all, and never starts in the header row.
void test_centred_content_keeps_its_descenders_above_the_footer() {
    for (int height = 0; height <= 80; ++height) {
        const int top = textWrap::centredTop(height);
        TEST_ASSERT_GREATER_OR_EQUAL(textWrap::PAGE_TOP, top);
        if (textWrap::PAGE_TOP + height + 1 < textWrap::FOOTER_TOP) {
            TEST_ASSERT_LESS_THAN(textWrap::FOOTER_TOP, top + height + 1);
        }
        // Content that fits centred is still centred on row 32.
        if (height <= 44) {
            TEST_ASSERT_EQUAL(32 - height / 2, top);
        }
    }
    // Icon, one-line title and one line of text: 45 rows. Centring alone
    // started it at row 10 and put the text's baseline on row 55, so the
    // lowest row of "Try again!"'s y and g (row 56) was never sent.
    TEST_ASSERT_EQUAL(9, textWrap::centredTop(45));
    TEST_ASSERT_EQUAL(8, textWrap::centredTop(46));
    TEST_ASSERT_EQUAL(8, textWrap::centredTop(60));
}

namespace {

failedPage::Fit<std::string> fitFailure(const std::string& text) {
    return failedPage::fit(text, DISPLAY_WIDTH, helvR08::strWidth);
}

// The Failed page's last baseline: drawTextPage's centred layout
// (calculateContentHeight) of the icon, the one-line title and `lines` lines
// of failure text.
int failedPageLastBaseline(bool icon, int lines) {
    const int height =
        (icon ? textWrap::ICON_HEIGHT + textWrap::ICON_GAP : 0) +
        failedPage::TITLE_ASCENT + failedPage::TITLE_GAP +
        textWrap::TEXT_ASCENT + (lines - 1) * textWrap::TEXT_LINE_STEP;
    return textWrap::centredTop(height) + height;
}

bool endsWith(const std::string& text, const std::string& end) {
    return text.size() >= end.size() &&
           text.compare(text.size() - end.size(), end.size(), end) == 0;
}

std::string withSpaces(std::string text) {
    for (char& c : text) {
        if (c == '\n') c = ' ';
    }
    return text;
}

// What the Failed page shows for `text`: as many lines as fit (one under the
// icon, three without), each as wide as the page at most, and the text
// whole, or its start up to a word followed by "...".
void assertFailedPageShows(const std::string& text) {
    const auto fitted = fitFailure(text);
    const auto lines = wrap(fitted.text);
    const int room = fitted.icon ? failedPage::LINES_WITH_ICON
                                 : failedPage::LINES_WITHOUT_ICON;
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(room, lines.size(), text.c_str());
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(
        textWrap::FOOTER_TOP - textWrap::TEXT_DESCENT,
        failedPageLastBaseline(fitted.icon, static_cast<int>(lines.size())),
        text.c_str());
    for (const auto& line : lines) {
        TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(DISPLAY_WIDTH,
                                          helvR08::strWidth(line),
                                          text.c_str());
    }
    if (fitted.text == text) return;

    // Shortened: only when the text would not fit, at a word, with "...".
    TEST_ASSERT_GREATER_THAN_MESSAGE(failedPage::LINES_WITHOUT_ICON,
                                     wrap(text).size(), text.c_str());
    TEST_ASSERT_FALSE_MESSAGE(fitted.icon, text.c_str());
    TEST_ASSERT_TRUE_MESSAGE(endsWith(fitted.text, failedPage::ELLIPSIS),
                             fitted.text.c_str());
    const std::string kept = withSpaces(
        fitted.text.substr(0, fitted.text.size() - 3));
    const std::string whole = withSpaces(text);
    TEST_ASSERT_TRUE_MESSAGE(whole.compare(0, kept.size(), kept) == 0,
                             fitted.text.c_str());
    TEST_ASSERT_TRUE_MESSAGE(
        kept.empty() ||
            std::string(" ,.;:-").find(whole[kept.size()]) != std::string::npos,
        fitted.text.c_str());
}

}  // namespace

// The title and the icon leave one line for the text; without the icon,
// three.
void test_the_failed_page_has_room_for_one_line_under_the_icon() {
    TEST_ASSERT_EQUAL(1, failedPage::LINES_WITH_ICON);
    TEST_ASSERT_EQUAL(3, failedPage::LINES_WITHOUT_ICON);
    TEST_ASSERT_LESS_OR_EQUAL(54, failedPageLastBaseline(true, 1));
    TEST_ASSERT_GREATER_THAN(54, failedPageLastBaseline(true, 2));
    TEST_ASSERT_LESS_OR_EQUAL(54, failedPageLastBaseline(false, 3));
    TEST_ASSERT_GREATER_THAN(54, failedPageLastBaseline(false, 4));
}

void test_the_default_failure_text_keeps_the_icon() {
    const auto fitted = fitFailure(FAILED_DEFAULT_TEXT);
    TEST_ASSERT_TRUE(fitted.icon);
    TEST_ASSERT_EQUAL_STRING(FAILED_DEFAULT_TEXT, fitted.text.c_str());
}

// The rig's Trainer showed "Keep your pace above 30" and never "strokes a
// minute." (part B1 of the screen review, Dec 16).
void test_a_two_line_failure_text_goes_without_the_icon() {
    const std::string text = "Keep your pace above 30 strokes a minute.";
    const auto lines = wrap(text);
    TEST_ASSERT_EQUAL(2, lines.size());
    TEST_ASSERT_EQUAL_STRING("Keep your pace above 30", lines[0].c_str());

    const auto fitted = fitFailure(text);
    TEST_ASSERT_FALSE(fitted.icon);
    TEST_ASSERT_EQUAL_STRING(text.c_str(), fitted.text.c_str());
    assertFailedPageShows(text);
}

// AI training's fail mode writes its own text (AITraining/utils/failMode.ts).
void test_the_ai_fail_mode_text_is_shown_whole() {
    for (int grade = 0; grade <= 100; ++grade) {
        const std::string text = "Not quite! Score " + std::to_string(grade) +
                                 "% to pass. Try again.";
        const auto fitted = fitFailure(text);
        TEST_ASSERT_EQUAL_STRING(text.c_str(), fitted.text.c_str());
        assertFailedPageShows(text);
    }
}

void test_line_breaks_in_a_failure_text_count_as_lines() {
    const auto fitted = fitFailure("Slow down.\\nKeep it steady.");
    TEST_ASSERT_FALSE(fitted.icon);
    assertFailedPageShows("Slow down.\\nKeep it steady.");
    assertFailedPageShows("One\nTwo\nThree\nFour");
}

// The dashboard takes up to 80 characters (TrainingSettingsForm/schema.ts);
// wide letters take four lines and are shortened at a word.
void test_a_text_longer_than_the_page_ends_with_an_ellipsis() {
    const std::string text =
        "WOW! MAKE EVERY MOVE WIDER, WARMER AND MORE MEASURED: WE KNOW YOU "
        "WANT MORE NOW";
    TEST_ASSERT_LESS_OR_EQUAL(80, text.size());
    TEST_ASSERT_GREATER_THAN(3, wrap(text).size());

    const auto fitted = fitFailure(text);
    TEST_ASSERT_FALSE(fitted.icon);
    const auto lines = wrap(fitted.text);
    TEST_ASSERT_EQUAL(3, lines.size());
    TEST_ASSERT_TRUE(endsWith(lines[2], "..."));
    assertFailedPageShows(text);

    // Punctuation before the cut is left out: "...", not ",...".
    TEST_ASSERT_TRUE(fitted.text.find(",...") == std::string::npos);
    TEST_ASSERT_TRUE(fitted.text.find(" ...") == std::string::npos);
}

// Texts the dashboard can send, made of words of every width: each is shown
// whole when it fits, and otherwise up to a word with "...".
void test_every_dashboard_failure_text_is_readable() {
    const char* words[] = {"a",       "I",      "go",     "WW",
                           "keep",    "your",   "pace",   "above",
                           "30",      "strokes", "minute.", "Try",
                           "again!",  "MMMMM",  "slower,", "deeper",
                           "wwwwwww", "steady", "breathe", "100%"};
    const int wordCount = sizeof(words) / sizeof(words[0]);
    unsigned seed = 3427;
    int shortened = 0;
    for (int n = 0; n < 2000; ++n) {
        std::string text;
        for (;;) {
            seed = seed * 1103515245u + 12345u;
            const std::string word = words[(seed >> 16) % wordCount];
            const std::string next = text.empty() ? word : text + " " + word;
            if (next.size() > 80) break;
            text = next;
            seed = seed * 1103515245u + 12345u;
            if ((seed >> 16) % 23 == 0) break;
        }
        assertFailedPageShows(text);
        if (fitFailure(text).text != text) shortened++;
    }
    TEST_ASSERT_GREATER_THAN(0, shortened);
}

// When the page font cannot be measured (display busy), the text is drawn
// whole without the icon, which leaves it the most room.
void test_an_unmeasured_text_goes_without_the_icon() {
    const auto fitted = failedPage::fit(
        std::string("Try again!"), DISPLAY_WIDTH,
        [](const std::string&) { return -1; });
    TEST_ASSERT_FALSE(fitted.icon);
    TEST_ASSERT_EQUAL_STRING("Try again!", fitted.text.c_str());
}

// --- Three strikes page (drawThreeStrikesScreen) ---

// researchanddesire/rad-app#3423: the page showed "RESTARTING..." on the left
// of the hint row and "RESTART" on the right, so it read as both "wait" and
// "press". A press and the page's timeout both start the session again: the
// page has one hint, for the press, and its text says the session restarts
// by itself.
void test_the_three_strikes_page_says_the_session_restarts_by_itself() {
    const auto lines = wrap(THREE_STRIKES_CONTENT);
    TEST_ASSERT_EQUAL(2, lines.size());
    TEST_ASSERT_EQUAL_STRING("3 failed attempts", lines[0].c_str());
    TEST_ASSERT_EQUAL_STRING("Session restarts soon", lines[1].c_str());
    assertFitsUnderIcon(THREE_STRIKES_CONTENT);

    // Centred under the header: the skull on rows 10-30, then baselines 43
    // and 54, so the second line, descenders included, ends by row 55, above
    // the hint row.
    const int height = textWrap::ICON_HEIGHT + textWrap::ICON_GAP +
                       textWrap::TEXT_ASCENT + textWrap::TEXT_LINE_STEP;
    TEST_ASSERT_EQUAL(10, textWrap::centredTop(height));
    TEST_ASSERT_EQUAL(textWrap::FOOTER_TOP - textWrap::TEXT_DESCENT,
                      textWrap::centredTop(height) + height);

    // The one hint keeps its gap before the timeout icon.
    TEST_ASSERT_EQUAL_STRING("Restart", THREE_STRIKES_RIGHT_FOOTER);
    TEST_ASSERT_EQUAL(3, footerLayout::rightHintIconGap(
                             hintWidth(THREE_STRIKES_RIGHT_FOOTER)));
}

// --- Pages with a title: session, toy and segment names (titledPage.h) ---

namespace {

std::vector<std::string> wrapTitle(const std::string& title) {
    std::vector<std::string> lines;
    textWrap::forEachLine(title, DISPLAY_WIDTH, helvB08::strWidth,
                          [&](const std::string& l) { lines.push_back(l); });
    return lines;
}

int linesOf(const std::string& text) {
    return static_cast<int>(wrap(text).size());
}

titledPage::Fit<std::string> fitTitle(const std::string& title,
                                      const std::string& tagline,
                                      const std::string& text = "") {
    return titledPage::fit(title, true, linesOf(tagline), linesOf(text),
                           DISPLAY_WIDTH, helvB08::strWidth);
}

// The last baseline of a centred page as drawTextPage lays it out: it centres
// on calculateContentHeight, which counts the gap under the last title or
// tagline too.
int titledPageLastBaseline(bool icon, int titleLines, int taglineLines,
                           int textLines) {
    int centred = icon ? textWrap::ICON_HEIGHT + textWrap::ICON_GAP : 0;
    centred += titledPage::TITLE_GAP + textWrap::blockHeight(titleLines);
    if (taglineLines > 0) {
        centred += titledPage::TAGLINE_GAP + textWrap::blockHeight(taglineLines);
    }
    centred += textWrap::blockHeight(textLines);
    return textWrap::centredTop(centred) +
           titledPage::contentHeight(icon, titleLines, taglineLines, textLines);
}

// Every line of the page ends above the footer row, and the name is whole or
// its start up to a word followed by "...".
void assertTitledPageShows(const std::string& title, const std::string& tagline,
                           const std::string& text = "") {
    const std::string page = title + " | " + tagline + " | " + text;
    const auto fitted = fitTitle(title, tagline, text);
    const auto lines = wrapTitle(fitted.title);
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(
        textWrap::FOOTER_TOP - textWrap::TEXT_DESCENT,
        titledPageLastBaseline(fitted.icon, static_cast<int>(lines.size()),
                               linesOf(tagline), linesOf(text)),
        page.c_str());
    for (const auto& line : lines) {
        TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(DISPLAY_WIDTH, helvB08::strWidth(line),
                                          page.c_str());
    }
    if (fitted.title == title) return;
    TEST_ASSERT_FALSE_MESSAGE(fitted.icon, page.c_str());
    TEST_ASSERT_TRUE_MESSAGE(endsWith(fitted.title, textShorten::ELLIPSIS),
                             fitted.title.c_str());
    const std::string kept =
        withSpaces(fitted.title.substr(0, fitted.title.size() - 3));
    TEST_ASSERT_EQUAL_MESSAGE(0, title.compare(0, kept.size(), kept),
                              fitted.title.c_str());
}

}  // namespace

// Widths the title font gives these names (u8g2 getStrWidth, measured with
// U8g2 2.36.12 on a computer).
void test_title_widths_match_the_title_font() {
    TEST_ASSERT_EQUAL(164, helvB08::strWidth("Slow and steady evening training"));
    TEST_ASSERT_EQUAL(123, helvB08::strWidth("Slow and steady evening"));
    TEST_ASSERT_EQUAL(150, helvB08::strWidth("Silicone Dragon, Medium, Firm"));
    TEST_ASSERT_EQUAL(94, helvB08::strWidth("Session Complete!"));
}

// Names of one line, and of two with nothing under them, look as before.
void test_a_name_that_fits_keeps_its_icon() {
    for (const auto& [name, tagline] :
         std::vector<std::pair<std::string, std::string>>{
             {"Warm Up", "Breathe and take it slow"},
             {"Warm Up", ""},
             {DEFAULT_TOY_NAME, DEFAULT_TOY_DESCRIPTION},
             {"Slow and steady evening training", ""}}) {
        const auto fitted = fitTitle(name, tagline);
        TEST_ASSERT_TRUE_MESSAGE(fitted.icon, name.c_str());
        TEST_ASSERT_EQUAL_STRING(name.c_str(), fitted.title.c_str());
        assertTitledPageShows(name, tagline);
    }
    // A page without an icon does not get one.
    TEST_ASSERT_FALSE(titledPage::fit(std::string("Session Complete!"), false, 1,
                                      0, DISPLAY_WIDTH, helvB08::strWidth)
                          .icon);
}

// researchanddesire/rad-app#3517: the session page put the tagline, and the
// toy page the toy's tagline (its text), on row 58 and below, in the footer.
void test_a_two_line_name_with_a_tagline_goes_without_the_icon() {
    const std::string session = "Slow and steady evening training";
    const std::string tagline = "Breathe and take it slow";
    TEST_ASSERT_EQUAL(2, wrapTitle(session).size());
    TEST_ASSERT_FALSE(titledPage::fits(true, 2, 1, 0));
    auto fitted = fitTitle(session, tagline);
    TEST_ASSERT_FALSE(fitted.icon);
    TEST_ASSERT_EQUAL_STRING(session.c_str(), fitted.title.c_str());
    assertTitledPageShows(session, tagline);

    const std::string toy = "Silicone Dragon, Medium, Firm";
    const std::string toyTagline = "Rinse it before you start";
    TEST_ASSERT_EQUAL(2, wrapTitle(toy).size());
    fitted = fitTitle(toy, "", toyTagline);
    TEST_ASSERT_FALSE(fitted.icon);
    TEST_ASSERT_EQUAL_STRING(toy.c_str(), fitted.title.c_str());
    assertTitledPageShows(toy, "", toyTagline);
}

// The dashboard takes session names of up to 128 characters: the name is
// shortened, the tagline is not.
void test_a_name_longer_than_the_page_ends_with_an_ellipsis() {
    const std::string name =
        "A long and slow evening session with plenty of breaks, some deeper "
        "rounds in the middle and a very gentle finish to end the day";
    TEST_ASSERT_LESS_OR_EQUAL(128, name.size());
    TEST_ASSERT_GREATER_THAN(4, wrapTitle(name).size());
    TEST_ASSERT_EQUAL(4, wrapTitle(fitTitle(name, "").title).size());
    TEST_ASSERT_EQUAL(3, wrapTitle(fitTitle(name, "Take it slow").title).size());
    TEST_ASSERT_TRUE(endsWith(fitTitle(name, "Take it slow").title, "..."));
    assertTitledPageShows(name, "");
    assertTitledPageShows(name, "Take it slow");
    // Wide taglines of 25 characters take up to three lines.
    assertTitledPageShows(name, "WWWW WWWW WWWW WWWW WWWWW");
    assertTitledPageShows("Warm Up", "WWWW WWWW WWWW WWWW WWWWW");
}

// Names and taglines the dashboard can send, made of words of every width.
void test_every_dashboard_name_and_tagline_fits() {
    const char* words[] = {"a",     "I",     "go",      "WW",      "keep",
                           "slow",  "pace,", "evening", "Dragon,", "30",
                           "MMMMM", "Firm",  "wwwwwww", "steady",  "100%"};
    const int wordCount = sizeof(words) / sizeof(words[0]);
    unsigned seed = 3517;
    auto randomText = [&](size_t longest) {
        std::string text;
        for (;;) {
            seed = seed * 1103515245u + 12345u;
            const std::string word = words[(seed >> 16) % wordCount];
            const std::string next = text.empty() ? word : text + " " + word;
            if (next.size() > longest) return text;
            text = next;
            seed = seed * 1103515245u + 12345u;
            if ((seed >> 16) % 9 == 0) return text;
        }
    };
    int withIcon = 0;
    int shortened = 0;
    for (int n = 0; n < 4000; ++n) {
        const std::string name = randomText(128);
        const std::string tagline = n % 3 == 0 ? "" : randomText(25);
        assertTitledPageShows(name, tagline);
        assertTitledPageShows(name, "", tagline);
        const auto fitted = fitTitle(name, tagline);
        withIcon += fitted.icon ? 1 : 0;
        shortened += fitted.title != name ? 1 : 0;
    }
    TEST_ASSERT_GREATER_THAN(0, withIcon);
    TEST_ASSERT_GREATER_THAN(0, shortened);
}

// The final page has no icon, so its title ("Session Complete!") leaves three
// lines for the final message, which the dashboard keeps to 50 characters.
void test_the_final_message_fits_under_its_title() {
    TEST_ASSERT_TRUE(titledPage::fits(false, 1, 3, 0));
    TEST_ASSERT_FALSE(titledPage::fits(false, 1, 4, 0));
    TEST_ASSERT_LESS_OR_EQUAL(54, titledPageLastBaseline(false, 1, 3, 0));
}

// rad-app#3773: the page the setup network leaves after five minutes. The
// button restarts the Trainer there, so the text names the button.
void test_the_closed_setup_page_says_what_helps() {
    assertTitledPageShows(PAGE_WIFI_CLOSED_TITLE, "", PAGE_WIFI_CLOSED_CONTENT);
    TEST_ASSERT_EQUAL(1, wrapTitle(PAGE_WIFI_CLOSED_TITLE).size());
    const auto lines = wrap(PAGE_WIFI_CLOSED_CONTENT);
    TEST_ASSERT_EQUAL(2, lines.size());
    TEST_ASSERT_EQUAL_STRING("Press the button", lines[0].c_str());
    TEST_ASSERT_EQUAL_STRING("to start again", lines[1].c_str());
}

// --- Pages with a code: a title and a text beside it (drawQRCodePage) ---

namespace {

// Where drawQRCodePage puts them: the title two columns right of the text,
// and the first of them two rows under the header row.
constexpr int BESIDE_CODE = DISPLAY_WIDTH - qrLink::CODE_WIDTH;
constexpr int BESIDE_CODE_TOP = textWrap::PAGE_TOP + 2;

void assertFitsBesideCode(const char* title, const char* text) {
    int titleLines = 0;
    textWrap::forEachLine(std::string(title), BESIDE_CODE - 4,
                          helvB08::strWidth, [&](const std::string& line) {
                              ++titleLines;
                              TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(
                                  BESIDE_CODE - 4, helvB08::strWidth(line),
                                  title);
                          });
    int textLines = 0;
    textWrap::forEachLine(std::string(text), BESIDE_CODE - 2,
                          helvR08::strWidth, [&](const std::string& line) {
                              ++textLines;
                              TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(
                                  BESIDE_CODE - 2, helvR08::strWidth(line),
                                  text);
                          });
    TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(
        textWrap::FOOTER_TOP - textWrap::TEXT_DESCENT,
        BESIDE_CODE_TOP +
            titledPage::contentHeight(false, titleLines, 0, textLines),
        title);
}

}  // namespace

// While the Trainer joins the network that was saved on the phone, and when it
// can't. The code stays on the page, for a phone that was dropped.
void test_the_setup_page_says_how_the_network_went() {
    assertFitsBesideCode(PAGE_WIFI_JOINING_TITLE, PAGE_WIFI_JOINING_CONTENT);
    assertFitsBesideCode(PAGE_WIFI_WRONG_PASSWORD_TITLE,
                         PAGE_WIFI_AGAIN_CONTENT);
    assertFitsBesideCode(PAGE_WIFI_NOT_FOUND_TITLE, PAGE_WIFI_AGAIN_CONTENT);
    assertFitsBesideCode(PAGE_WIFI_NOT_JOINED_TITLE, PAGE_WIFI_AGAIN_CONTENT);
}

void test_the_bad_health_check_page_fits_beside_its_code() {
    assertFitsBesideCode(PAGE_BAD_HEALTH_CHECK_TITLE,
                         PAGE_BAD_HEALTH_CHECK_CONTENT);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_widths_match_the_page_font);
    RUN_TEST(test_two_lines_fit_under_an_icon);
    RUN_TEST(test_the_offline_page_text_fits);
    RUN_TEST(test_the_old_offline_text_did_not_fit);
    RUN_TEST(test_the_offline_header_fits_its_row);
    RUN_TEST(test_the_relink_page_shows_its_whole_instruction);
    RUN_TEST(test_only_the_relink_instruction_gets_the_relink_header);
    RUN_TEST(test_the_other_icon_page_texts_fit);
    RUN_TEST(test_line_breaks_in_the_text_end_a_line);
    RUN_TEST(test_a_word_wider_than_the_line_keeps_a_line_of_its_own);
    RUN_TEST(test_the_right_hint_keeps_a_gap_before_the_timeout_icon);
    RUN_TEST(test_both_hints_fit_side_by_side);
    RUN_TEST(test_hints_that_stand_close_get_a_divider);
    RUN_TEST(test_hints_far_enough_apart_get_no_divider);
    RUN_TEST(test_a_divider_stays_clear_of_both_hints);
    RUN_TEST(test_counted_segments_show_their_unit);
    RUN_TEST(test_a_freeform_segment_shows_its_length_and_pace);
    RUN_TEST(test_the_built_in_session_says_what_it_plays);
    RUN_TEST(test_the_difficulty_is_left_out_when_the_line_would_wrap);
    RUN_TEST(test_every_dashboard_segment_line_fits);
    RUN_TEST(test_centred_content_keeps_its_descenders_above_the_footer);
    RUN_TEST(test_the_failed_page_has_room_for_one_line_under_the_icon);
    RUN_TEST(test_the_default_failure_text_keeps_the_icon);
    RUN_TEST(test_a_two_line_failure_text_goes_without_the_icon);
    RUN_TEST(test_the_ai_fail_mode_text_is_shown_whole);
    RUN_TEST(test_line_breaks_in_a_failure_text_count_as_lines);
    RUN_TEST(test_a_text_longer_than_the_page_ends_with_an_ellipsis);
    RUN_TEST(test_every_dashboard_failure_text_is_readable);
    RUN_TEST(test_an_unmeasured_text_goes_without_the_icon);
    RUN_TEST(test_the_three_strikes_page_says_the_session_restarts_by_itself);
    RUN_TEST(test_title_widths_match_the_title_font);
    RUN_TEST(test_a_name_that_fits_keeps_its_icon);
    RUN_TEST(test_a_two_line_name_with_a_tagline_goes_without_the_icon);
    RUN_TEST(test_a_name_longer_than_the_page_ends_with_an_ellipsis);
    RUN_TEST(test_every_dashboard_name_and_tagline_fits);
    RUN_TEST(test_the_final_message_fits_under_its_title);
    RUN_TEST(test_the_closed_setup_page_says_what_helps);
    RUN_TEST(test_the_setup_page_says_how_the_network_went);
    RUN_TEST(test_the_bad_health_check_page_fits_beside_its_code);
    return UNITY_END();
}
