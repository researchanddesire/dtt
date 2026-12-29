#ifndef GUARDS_HPP
#define GUARDS_HPP
#include "countdown.h"
#include "events.hpp"
#include "wifiSettings.h"
#include "services/blePairing.h"
#include "services/chargerWatch.h"

template <typename Event = done>
constexpr auto isWifiConnected =
    [](const Event &event) { return WiFiClass::status() == WL_CONNECTED; };

template <typename Event = done>
constexpr auto isHealthCheckPassed =
    [](const Event &event) { return healthCheckPassed == true; };

template <typename Event = done>
constexpr auto isOnline = [](const Event &event) {
    return isWifiConnected<Event>(event) && isHealthCheckPassed<Event>(event);
};

template <typename Event = done>
constexpr auto isPaired =
    [](const Event &) -> bool { return dashboardState.isPaired; };

template <typename Event = done>
constexpr auto hasUpdate =
    [](const Event &) -> bool { return dashboardState.hasUpdate; };

template <typename Event = done>
constexpr auto hasTrainerId =
    [](const Event &) -> bool { return !trainerId.isEmpty(); };

#if DTT_RAD_BLE_REQUIRES_PAIRING && !defined(PROVISION)
// The physical button, not a Bluetooth request, sent this event.
template <typename Event = done>
constexpr auto isPhysicalButton =
    [](const Event &) -> bool { return blePairingAvailableFromButton(); };
#endif

// The dashboard holds this trainer bound to a device key it does not hold.
template <typename Event = done>
constexpr auto needsRelink =
    [](const Event &) -> bool { return dashboardState.needsRelink; };

template <typename Event = done>
constexpr auto preflightPending =
    [](const Event &) -> bool { return dashboardState.preflightPending; };

#ifndef PROVISION

constexpr auto isCountdownOver =
    [](const countdown_step &) { return gameCountdown.over(millis()); };

constexpr auto completedTrainingWorker = [](const training_worker_finished& event) {
    TrainingGuard guard(trainingMutex);
    return currentSegment && trainingLifecycle.mayComplete(
        event.generation, currentSegment->state == TrainingState::END);
};
constexpr auto currentTrainingWorker = [](const training_worker_failed& event) {
    TrainingGuard guard(trainingMutex);
    return trainingLifecycle.current(event.generation);
};
constexpr auto currentWorkerOutOfMemory =
    [](const training_worker_failed& event) {
        TrainingGuard guard(trainingMutex);
        return event.outOfMemory &&
               trainingLifecycle.current(event.generation);
    };

template <typename Event = done>
constexpr auto isSessionLoadComplete =
    [](const Event &) { return sessionLoadComplete; };

template <typename Event = done>
constexpr auto hasNext = [](const Event &) {
    return session.segmentCount > 0 &&
           session.segmentIdx < session.segmentCount - 1;
};

template <typename Event = done>
constexpr auto isNextLoaded = [](const Event &) {
    return isSegmentLoaded(session.segmentIdx + 1);
};

template <typename Event = done>
constexpr auto hasToy =
    [](const Event &) -> bool { return session.toy.has_value(); };

template <typename Event = done>
constexpr auto hasSeenSessionDetails =
    [](const Event &) -> bool { return session.hasSeenSessionDetails; };

// Plugged in, and nobody has pressed the button since.
template <typename Event = done>
constexpr auto isLeftToCharge =
    [](const Event &) -> bool { return chargerWatch.waitsForPress(); };

// A hands-free session goes on without a press, but not while the Trainer is
// left to charge.
template <typename Event = done>
constexpr auto startsByItself = [](const Event &) -> bool {
    return session.handsFreeMode && !chargerWatch.waitsForPress();
};

template <typename Event = done>
constexpr auto isCalibrated = [](const Event &) -> bool {
    if (session.toy.has_value() && session.toy->calibration.isCalibrated) {
        return true;
    }
    return session.isCalibrated;
};

template <typename Event = done>
constexpr auto isPassFailEnabled =
    [](const Event &) -> bool {
        const Segment* segment = getSegmentByIdx(session.segmentIdx);
        if (segment == nullptr) {
            return false;
        }
        return segment->passFail.enabled;
    };

#endif  // PROVISION

#endif  // GUARDS_HPP
