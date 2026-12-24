#include <unity.h>

#include <string>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/footerHint.h"

void setUp() {}
void tearDown() {}

namespace {

using Hint = footerHint::OnScreen<std::string>;

const std::string NONE;

// A small model of the footer row as display.cpp drives it: setFooter draws
// the hint when the record says so; clearPage with the footer clears the row
// and forgets the hint; flushDisplay sends the row as it now is.
struct FooterRow {
    Hint hint;
    std::string buffer;  // the hint in the frame buffer
    std::string screen;  // the hint on the display

    void setFooter(const std::string &left, const std::string &right) {
        if (!hint.needsDrawing(left, right)) return;
        buffer = left + "|" + right;
    }
    void clearPageWithFooter() {
        buffer.clear();
        hint.forget();
    }
    void drawCodeIntoRow() {
        buffer += " and the code";
        hint.forget();
    }
    void flushDisplay() { screen = buffer; }
};

}  // namespace

// The display starts blank, which needs no drawing for a page without a hint.
void test_a_blank_display_needs_no_empty_hint() {
    Hint hint;
    TEST_ASSERT_FALSE(hint.needsDrawing(NONE, NONE));
}

// A hint is drawn once and not again while it stays on the screen.
void test_an_unchanged_hint_is_drawn_once() {
    Hint hint;
    TEST_ASSERT_TRUE(hint.needsDrawing(NONE, "OK"));
    TEST_ASSERT_FALSE(hint.needsDrawing(NONE, "OK"));
}

void test_a_changed_hint_is_drawn() {
    Hint hint;
    TEST_ASSERT_TRUE(hint.needsDrawing(NONE, "Skip"));
    TEST_ASSERT_TRUE(hint.needsDrawing(NONE, "Restart"));
    TEST_ASSERT_TRUE(hint.needsDrawing("ID: 7226Ab", "Restart"));
    TEST_ASSERT_FALSE(hint.needsDrawing("ID: 7226Ab", "Restart"));
}

// After the footer row is cleared, the same hint, even an empty one, is drawn
// again.
void test_a_cleared_row_draws_the_same_hint_again() {
    Hint hint;
    TEST_ASSERT_TRUE(hint.needsDrawing(NONE, "Skip"));
    hint.forget();
    TEST_ASSERT_TRUE(hint.needsDrawing(NONE, "Skip"));
    TEST_ASSERT_FALSE(hint.needsDrawing(NONE, "Skip"));

    hint.forget();
    TEST_ASSERT_TRUE(hint.needsDrawing(NONE, NONE));
}

// The QR code reaches into the footer row beside the hint. The page after the
// Wi-Fi setup's code has the same hint, and kept the code's lowest rows.
void test_the_code_leaves_the_row_with_the_next_page() {
    FooterRow row;
    row.clearPageWithFooter();
    row.setFooter(NONE, "Restart");
    row.drawCodeIntoRow();
    row.flushDisplay();
    TEST_ASSERT_EQUAL_STRING("|Restart and the code", row.screen.c_str());

    row.setFooter(NONE, "Restart");
    row.flushDisplay();
    TEST_ASSERT_EQUAL_STRING("|Restart", row.screen.c_str());
}

// researchanddesire/rad-app#3420: the QR code pages set the hint and then
// cleared the footer row, so the row they sent had no hint.
void test_a_hint_set_before_the_clear_is_lost() {
    FooterRow row;
    row.setFooter(NONE, "OK");
    row.clearPageWithFooter();
    row.flushDisplay();
    TEST_ASSERT_EQUAL_STRING("", row.screen.c_str());
}

// Set after the clear, the hint stays on the screen: E-DTT-1 (OK), the
// pairing page (Skip) and Wi-Fi setup (Restart).
void test_a_qr_page_keeps_its_hint() {
    for (const char *hint : {"OK", "Skip", "Restart"}) {
        FooterRow row;
        row.clearPageWithFooter();
        row.setFooter(NONE, hint);
        row.flushDisplay();
        TEST_ASSERT_EQUAL_STRING((std::string("|") + hint).c_str(),
                                 row.screen.c_str());
    }
}

// The same QR page drawn twice, with a full clear between (the state
// machine's `clear`), shows its hint both times.
void test_a_qr_page_drawn_again_keeps_its_hint() {
    FooterRow row;
    for (int draw = 0; draw < 2; ++draw) {
        row.clearPageWithFooter();
        row.setFooter(NONE, "Skip");
        row.flushDisplay();
        TEST_ASSERT_EQUAL_STRING("|Skip", row.screen.c_str());

        row.clearPageWithFooter();
        row.flushDisplay();
        TEST_ASSERT_EQUAL_STRING("", row.screen.c_str());
    }
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_a_blank_display_needs_no_empty_hint);
    RUN_TEST(test_an_unchanged_hint_is_drawn_once);
    RUN_TEST(test_a_changed_hint_is_drawn);
    RUN_TEST(test_a_cleared_row_draws_the_same_hint_again);
    RUN_TEST(test_the_code_leaves_the_row_with_the_next_page);
    RUN_TEST(test_a_hint_set_before_the_clear_is_lost);
    RUN_TEST(test_a_qr_page_keeps_its_hint);
    RUN_TEST(test_a_qr_page_drawn_again_keeps_its_hint);
    return UNITY_END();
}
