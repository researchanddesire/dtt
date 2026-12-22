#pragma once

#include <cstdint>

// How a Trainer on its pairing screen asks the dashboard whether it has been
// paired. The screen has no time limit, so a Trainer left on it asks for as
// long as it stays switched on (rad-app#3350). Pure, for the native tests.
namespace pairingPoll {

// Someone pairing right now sees the Trainer move on within two seconds.
constexpr uint32_t FAST_INTERVAL_MS = 2000;
constexpr uint32_t FAST_PERIOD_MS = 3UL * 60UL * 1000UL;
// After that, a Trainer that is simply left on the screen asks every 10 s.
constexpr uint32_t SLOW_INTERVAL_MS = 10000;

// The pause before the next question, given how long the pairing screen has
// been shown (millis() differences, so a wrapped clock still counts up).
constexpr uint32_t delayMs(uint32_t shownMs) {
    return shownMs < FAST_PERIOD_MS ? FAST_INTERVAL_MS : SLOW_INTERVAL_MS;
}

// Whether a question is worth asking again straight away. Only a request that
// got no answer (HTTPClient's codes are negative) or a server error can come
// out differently half a second later. An answer such as "not paired" (418),
// a refusal or a rate limit (429) cannot.
constexpr bool retryAfter(int httpCode) {
    return httpCode <= 0 || httpCode >= 500;
}

}  // namespace pairingPoll
