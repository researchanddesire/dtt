#ifndef DTT_COUNTDOWN_H
#define DTT_COUNTDOWN_H

#include <algorithm>
#include <atomic>
#include <cstdint>

// The countdown before a game (play.begin): "Starting in 3", 2, 1 and "Good
// Luck!", each for a second.
//
// The state machine draws one of these pages and returns. The header bar
// (components/HeaderBar.cpp), which runs all timed pages, sends
// `countdown_step` when the next one is due. While one action drew all four
// and waited after each, the state machine and the task that had started the
// game were busy for four seconds: a Trainer started over Bluetooth reported
// nothing and took no request until its game had begun
// (researchanddesire/rad-app#3650).
//
// No Arduino types here, so the native tests can include this header.
class Countdown {
public:
    static constexpr uint32_t PAGE_MS = 1000;
    static constexpr int PAGES = 4;

    // The first page is on the screen.
    void begin(const uint32_t now) {
        page_ = 0;
        dueAt_ = now + PAGE_MS;
        running_ = true;
    }

    // The game begins, or the countdown was left.
    void end() { running_ = false; }

    bool running() const { return running_; }

    // How long the page on the screen still has, and `atMost` when that is
    // longer or nothing counts down.
    uint32_t msLeft(const uint32_t now, const uint32_t atMost) const {
        if (!running_) return atMost;
        const auto left = static_cast<int32_t>(dueAt_ - now);
        return left > 0 ? std::min(static_cast<uint32_t>(left), atMost) : 0;
    }

    // The page on the screen has had its second.
    bool due(const uint32_t now) const { return msLeft(now, 1) == 0; }

    // Every page has had its second.
    bool over(const uint32_t now) const {
        return page_ == PAGES - 1 && due(now);
    }

    // Goes to the next page. Returns false when it is not due: the step that
    // asked for it was meant for a countdown that has ended since.
    bool turnPage(const uint32_t now) {
        if (page_ == PAGES - 1 || !due(now)) return false;
        ++page_;
        // Counted from the start, so a late page does not make the rest late.
        dueAt_ += PAGE_MS;
        return true;
    }

    // 0 for "3" to 3 for "Good Luck!".
    int page() const { return page_; }

private:
    // Everything changes under the state machine's lock. The header bar reads
    // `running_` and `dueAt_` without it, to know when to send a step.
    int page_ = 0;
    std::atomic<uint32_t> dueAt_{0};
    std::atomic<bool> running_{false};
};

inline Countdown gameCountdown;

#endif  // DTT_COUNTDOWN_H
