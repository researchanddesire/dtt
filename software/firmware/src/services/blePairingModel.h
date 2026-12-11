#pragma once

#include <cstdint>

// What the trainer's Bluetooth pairing page shows. RadBLE's pairing callbacks
// run on the NimBLE host task and only record what happened; the page task
// feeds those records into this model and draws the screen it names. Plain
// C++ so the native tests cover it.
namespace blePairing {

enum class Screen : uint8_t {
    Waiting,      // window open, no client has asked to pair yet
    Code,         // a client is pairing: show its six-digit code
    Paired,       // the client typed the code
    Failed,       // wrong code, cancelled, or not authenticated
    Forgotten,    // every paired device was removed
    ForgetFailed, // a paired device could not be removed
    Unavailable,  // the window could not be opened
    Closed,       // the window ended without a pairing
};

// How long a result stays on screen before the page moves on.
constexpr uint32_t RESULT_SHOWN_MS = 3000;
constexpr uint32_t FORGOTTEN_SHOWN_MS = 5000;

class Model {
public:
    void opened(bool ok, uint32_t now) {
        windowOpen_ = ok;
        set(ok ? Screen::Waiting : Screen::Unavailable, now);
    }

    void showCode(uint32_t code, uint32_t now) {
        if (base_ == Screen::Paired) return;
        code_ = code % 1000000U;
        set(Screen::Code, now);
    }

    void finished(bool paired, uint32_t now) {
        if (base_ == Screen::Paired) return;
        set(paired ? Screen::Paired : Screen::Failed, now);
    }

    // The window closes after a pairing, on its time limit, or when the
    // page leaves; only the last two end the page without a result.
    void windowClosed(uint32_t now) {
        if (!windowOpen_) return;
        windowOpen_ = false;
        if (base_ == Screen::Paired || base_ == Screen::Failed) return;
        set(Screen::Closed, now);
    }

    // ok is false when a paired device could not be removed: the page says
    // so instead of claiming the trainer forgot it.
    void forgotten(bool ok, uint32_t now) {
        forgottenAt_ = now;
        forgottenShown_ = true;
        forgetOk_ = ok;
    }

    Screen screen(uint32_t now) const {
        if (forgottenShowing(now))
            return forgetOk_ ? Screen::Forgotten : Screen::ForgetFailed;
        if (base_ == Screen::Failed && elapsed(now) >= RESULT_SHOWN_MS)
            return windowOpen_ ? Screen::Waiting : Screen::Closed;
        return base_;
    }

    // The page has shown its last screen and returns to the trainer's flow.
    bool leave(uint32_t now) const {
        if (forgottenShowing(now)) return false;
        switch (base_) {
            case Screen::Paired:
            case Screen::Unavailable:
            case Screen::Closed:
                return elapsed(now) >= RESULT_SHOWN_MS;
            case Screen::Failed:
                // A failed attempt shows, then the window waits for another;
                // if the window has closed meanwhile, "closed" shows too.
                return !windowOpen_ && elapsed(now) >= 2 * RESULT_SHOWN_MS;
            default:
                return false;
        }
    }

    uint32_t code() const { return code_; }
    bool windowOpen() const { return windowOpen_; }

private:
    void set(Screen screen, uint32_t now) {
        base_ = screen;
        since_ = now;
    }

    // Unsigned arithmetic keeps working across the millis() wrap.
    uint32_t elapsed(uint32_t now) const { return now - since_; }

    bool forgottenShowing(uint32_t now) const {
        return forgottenShown_ && now - forgottenAt_ < FORGOTTEN_SHOWN_MS;
    }

    Screen base_ = Screen::Waiting;
    uint32_t since_ = 0;
    uint32_t code_ = 0;
    uint32_t forgottenAt_ = 0;
    bool forgottenShown_ = false;
    bool forgetOk_ = true;
    bool windowOpen_ = false;
};

// The code as the client must type it: six digits, zero padded.
inline void formatCode(uint32_t code, char (&out)[7]) {
    code %= 1000000U;
    for (int i = 5; i >= 0; --i) {
        out[i] = static_cast<char>('0' + code % 10U);
        code /= 10U;
    }
    out[6] = '\0';
}

}  // namespace blePairing
