#pragma once

#include <cstdint>

// A Trainer that does not advertise cannot be found over Bluetooth.
// Advertising ends when a client connects, and the disconnect starts it again
// (services/rad_ble.cpp). But since NimBLE-Arduino 2.3 NimBLE tells nobody
// about a connection that breaks while it is still being set up, as with a
// phone at the edge of its range: neither a connect nor a disconnect comes.
// Nothing started advertising again then, and the device could not be found
// until it was restarted (researchanddesire/rad-app#3618, measured on the
// Lockbox, which has the same rule).
//
// So a Trainer that has not advertised for two seconds without a client
// starts again, and again every two seconds for as long as that did not help.
// The wait covers a connection that is being set up.
//
// This is the bookkeeping only; serviceBleAdvertising in services/rad_ble.cpp
// starts advertising. Pure, for the native tests.
class AdvertisingKeeper {
  public:
    static constexpr uint32_t OFF_BEFORE_START_MS = 2000;

    // Called often. `wanted`: the Trainer should be advertising now, because
    // Bluetooth is up and no client is connected. True when the caller should
    // start advertising.
    bool due(const bool wanted, const bool advertising, const uint32_t nowMs) {
        if (!wanted || advertising) {
            off = false;
            return false;
        }
        if (!off) {
            off = true;
            sinceMs = nowMs;
            return false;
        }
        if (static_cast<uint32_t>(nowMs - sinceMs) < OFF_BEFORE_START_MS)
            return false;
        // The next attempt waits as long again.
        sinceMs = nowMs;
        return true;
    }

  private:
    bool off = false;
    // When advertising was first seen off, or last started.
    uint32_t sinceMs = 0;
};
