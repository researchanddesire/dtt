#include <unity.h>

#include <string>
#include <vector>

// strings.h checks the pairing link against the dashboard origin; the native
// build has none, so give it the production one.
#define RAD_SERVER "https://dashboard.researchanddesire.com"
#include "../../src/constants/strings.h"
#include "../../src/pages/textWrap.h"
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

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_widths_match_the_page_font);
    RUN_TEST(test_two_lines_fit_under_an_icon);
    RUN_TEST(test_the_offline_page_text_fits);
    RUN_TEST(test_the_old_offline_text_did_not_fit);
    RUN_TEST(test_the_offline_header_fits_its_row);
    RUN_TEST(test_the_other_icon_page_texts_fit);
    RUN_TEST(test_line_breaks_in_the_text_end_a_line);
    RUN_TEST(test_a_word_wider_than_the_line_keeps_a_line_of_its_own);
    return UNITY_END();
}
