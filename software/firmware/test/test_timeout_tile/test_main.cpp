#include <unity.h>

#include <initializer_list>

// The native environment builds no application sources; this header is pure.
#include "../../src/components/timeoutTile.h"

void setUp() {}
void tearDown() {}

namespace {

using timeoutTile::Glyph;

// A small model of the timeout tile as the firmware drives it: pages set
// `timeout` and `showButton` and the `clear` action blanks the tile on the
// panel (clearTimeout + refreshTimeout, which marks it cleared); the header
// bar, with the display taken, reads both values once, draws the glyph they
// call for when the record says so, and records that glyph.
struct Tile {
    long timeout = 0;
    bool showButton = false;

    timeoutTile::OnScreen onScreen;
    bool clearedMark = false;  // services/display.cpp timeoutTileCleared
    Glyph panel = Glyph::None;
    int draws = 0;

    // A page.
    void showPage(const long pageTimeout, const bool button) {
        timeout = pageTimeout;
        showButton = button;
    }
    // The state machine's `clear`, between pages.
    void clear() {
        timeout = 0;
        showButton = false;
        panel = Glyph::None;
        clearedMark = true;
    }
    // One pass of the header bar.
    void headerBar(const bool displayTaken = true) {
        if (!displayTaken) return;
        if (clearedMark) {
            clearedMark = false;
            onScreen.cleared();
        }
        const Glyph wanted = timeoutTile::glyphFor(timeout, showButton);
        if (!onScreen.needsDrawing(wanted)) return;
        panel = wanted;
        ++draws;
        onScreen.drew(wanted);
    }
};

}  // namespace

// The steps of the old drawTimeoutIcon, kept as they were.
void test_levels_follow_the_time_left() {
    TEST_ASSERT_EQUAL(0, timeoutTile::level(15000));
    TEST_ASSERT_EQUAL(0, timeoutTile::level(5000));
    TEST_ASSERT_EQUAL(1, timeoutTile::level(4999));
    TEST_ASSERT_EQUAL(1, timeoutTile::level(4000));
    TEST_ASSERT_EQUAL(2, timeoutTile::level(3000));
    TEST_ASSERT_EQUAL(3, timeoutTile::level(2000));
    TEST_ASSERT_EQUAL(4, timeoutTile::level(1000));
    TEST_ASSERT_EQUAL(5, timeoutTile::level(250));
    TEST_ASSERT_EQUAL(6, timeoutTile::level(249));
    TEST_ASSERT_EQUAL(6, timeoutTile::level(0));
    TEST_ASSERT_EQUAL(6, timeoutTile::level(-1));
}

void test_glyphs_match_the_old_drawing() {
    const struct {
        long timeout;
        Glyph glyph;
    } steps[] = {{6000, Glyph::Ghost},   {4500, Glyph::Ring0},
                 {3500, Glyph::Ring25},  {2500, Glyph::Ring50},
                 {1500, Glyph::Ring75},  {500, Glyph::Ring100}};
    for (const auto &step : steps) {
        // A counting timeout shows the same ring with or without a button.
        TEST_ASSERT_TRUE(step.glyph ==
                         timeoutTile::glyphFor(step.timeout, false));
        TEST_ASSERT_TRUE(step.glyph ==
                         timeoutTile::glyphFor(step.timeout, true));
    }
    // No timeout: the button ring, or nothing.
    TEST_ASSERT_TRUE(Glyph::Ghost == timeoutTile::glyphFor(0, true));
    TEST_ASSERT_TRUE(Glyph::None == timeoutTile::glyphFor(0, false));
}

// The panel starts blank (initDisplay), so a page without a timeout or a
// button needs no drawing; a glyph is drawn once and not again.
void test_a_glyph_is_drawn_once() {
    Tile tile;
    tile.headerBar();
    TEST_ASSERT_EQUAL(0, tile.draws);

    tile.showPage(0, true);
    tile.headerBar();
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);
    TEST_ASSERT_EQUAL(1, tile.draws);
}

// researchanddesire/rad-app#3433: the Bluetooth pairing page, opened from the
// welcome page. The header bar's pass lands after `clear` and before the
// pairing page sets `showButton`: it draws nothing, and the old bookkeeping,
// which read `showButton` again afterwards, recorded the ring as shown. Now
// the next pass draws it.
void test_the_pairing_page_from_the_welcome_page_shows_its_ring() {
    Tile tile;
    tile.showPage(15000, false);  // welcome page
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);

    tile.clear();
    tile.headerBar();  // between the clear and the pairing page
    TEST_ASSERT_TRUE(Glyph::None == tile.panel);

    tile.showPage(0, true);  // pairing page
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);
}

// The `clear` blanks the tile behind the header bar's back. A page that
// wants the glyph the tile showed before the clear gets it drawn again: the
// welcome page's 5 s ghost and the pairing page's button ring are the same
// glyph.
void test_a_clear_draws_the_same_glyph_again() {
    Tile tile;
    tile.showPage(15000, false);  // welcome page
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);

    tile.clear();
    tile.showPage(0, true);  // pairing page, before the next pass
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);
    TEST_ASSERT_EQUAL(2, tile.draws);

    // The pairing page's result pages are drawn after another clear.
    tile.clear();
    tile.showPage(0, true);
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);
}

// A clear before a page without a timeout or a button leaves the tile blank
// with no drawing (the play pages draw near that corner).
void test_a_clear_before_a_page_without_a_ring_draws_nothing() {
    Tile tile;
    tile.showPage(0, true);
    tile.headerBar();
    const int draws = tile.draws;

    tile.clear();
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::None == tile.panel);
    TEST_ASSERT_EQUAL(draws, tile.draws);
}

// A pass that could not take the display records nothing, so the next pass
// draws.
void test_a_pass_without_the_display_draws_later() {
    Tile tile;
    tile.showPage(0, true);
    tile.headerBar(false);
    TEST_ASSERT_TRUE(Glyph::None == tile.panel);
    tile.headerBar();
    TEST_ASSERT_TRUE(Glyph::Ghost == tile.panel);
}

// A countdown steps the ring down, then leaves the button ring (or nothing).
void test_a_countdown_steps_the_ring() {
    for (const bool button : {true, false}) {
        Tile tile;
        tile.showPage(5000, button);
        const struct {
            long timeout;
            Glyph glyph;
        } steps[] = {{5000, Glyph::Ghost},  {4900, Glyph::Ring0},
                     {3900, Glyph::Ring25}, {2900, Glyph::Ring50},
                     {1900, Glyph::Ring75}, {900, Glyph::Ring100},
                     {200, button ? Glyph::Ghost : Glyph::None},
                     {0, button ? Glyph::Ghost : Glyph::None}};
        for (const auto &step : steps) {
            tile.timeout = step.timeout;
            tile.headerBar();
            TEST_ASSERT_TRUE(step.glyph == tile.panel);
        }
        // Ghost, five rings, then the end: one draw each.
        TEST_ASSERT_EQUAL(7, tile.draws);
    }
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_levels_follow_the_time_left);
    RUN_TEST(test_glyphs_match_the_old_drawing);
    RUN_TEST(test_a_glyph_is_drawn_once);
    RUN_TEST(test_the_pairing_page_from_the_welcome_page_shows_its_ring);
    RUN_TEST(test_a_clear_draws_the_same_glyph_again);
    RUN_TEST(test_a_clear_before_a_page_without_a_ring_draws_nothing);
    RUN_TEST(test_a_pass_without_the_display_draws_later);
    RUN_TEST(test_a_countdown_steps_the_ring);
    return UNITY_END();
}
