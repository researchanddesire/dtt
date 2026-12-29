#pragma once

#include <atomic>

// USB power switches the Trainer on, and whoever plugs it in mostly means to
// charge it. So from the moment it is plugged in nothing starts by itself until
// somebody presses the button: the welcome page stays, and a hands-free session
// waits on its details pages (researchanddesire/rad-app#4100).
//
// Plugged in means that there is USB power, whether the battery is still
// charging or full.
//
// No Arduino types here, so the native tests can include this header.
class ChargerWatch {
public:
    // The header bar's reading of the 5 V pin, at most a second old. The state
    // machine asks this object and never the pin: a reading takes 100 ms.
    void reading(const bool pluggedIn) {
        if (pluggedIn && !pluggedIn_) pressed_ = false;
        pluggedIn_ = pluggedIn;
    }

    // Somebody is there: a press of the button, or an app that takes the
    // Trainer to a page or gives it a session.
    void pressed() { pressed_ = true; }

    bool waitsForPress() const {
#ifdef AUTOPLAY_FOR_VIDEO
        // This build plays without a person, on a bench and on USB power.
        return false;
#else
        return pluggedIn_ && !pressed_;
#endif
    }

private:
    // Waits until the first reading says otherwise.
    std::atomic<bool> pluggedIn_{true};
    std::atomic<bool> pressed_{false};
};

inline ChargerWatch chargerWatch;
