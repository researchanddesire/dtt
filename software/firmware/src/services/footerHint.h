#pragma once

// The button hint on the display's footer row. setFooter draws the row only
// when the hint changes. A page that clears the footer row itself (clearPage
// with the footer, as the QR code pages do) takes the hint off the screen, so
// the record forgets it and the next setFooter draws its hint even when the
// text is the same (researchanddesire/rad-app#3420). The same goes for a page
// that draws into the row after its hint (footerDrawnOver). setHeader keeps
// the header text with the same record.
//
// A template so the native tests can use std::string where the firmware uses
// Arduino's String.
namespace footerHint {

template <typename Text>
class OnScreen {
public:
    // Whether this hint has to be drawn: it differs from the one on the
    // screen, or the footer row has been cleared since. Records it as shown.
    bool needsDrawing(const Text &left, const Text &right) {
        if (known_ && left == left_ && right == right_) return false;
        left_ = left;
        right_ = right;
        known_ = true;
        return true;
    }

    // The footer row was cleared or drawn over: whatever hint comes next is
    // drawn.
    void forget() { known_ = false; }

private:
    // The display starts blank, which is the empty hint.
    Text left_{};
    Text right_{};
    bool known_ = true;
};

}  // namespace footerHint
