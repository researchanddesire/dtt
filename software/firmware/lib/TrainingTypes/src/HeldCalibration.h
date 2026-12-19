#ifndef HELD_CALIBRATION_H
#define HELD_CALIBRATION_H

// What the Trainer does with the calibration it holds when a session page is
// put in place (a page loaded from the dashboard or the cache, a controller
// app's session, or its own session coming back after a controller app).
// Plain C++ templates so the host tests can check them.
//
// The calibration is the range of the toy in use. A page that carries a
// usable toy calibration brings its own range. Otherwise the page's positions
// are placeholders: the Trainer trains on the range it calibrated, unless the
// page names another toy than the one it calibrated, in which case it asks
// for a new calibration as it does for any toy it has no range for.

#include <cstddef>
#include <cstdint>

enum class HeldCalibration {
    None,      // nothing held, or the page brings its own calibration
    Applied,   // the held range now sets every segment's positions
    AskAgain,  // the page names another toy: the held range was dropped
};

// A toy is remembered by a 32-bit key of its id (FNV-1a) rather than a copy of
// the id: V1 images have little room left. 0 means no toy was named: an
// empty id, or the placeholder of a session without a toy.
template <typename Text>
inline uint32_t toyKey(const Text &id, const char *placeholderId) {
    if (id.length() == 0 || id == placeholderId) return 0;
    uint32_t key = 2166136261u;
    for (size_t index = 0; index < id.length(); ++index) {
        key ^= static_cast<uint8_t>(id[index]);
        key *= 16777619u;
    }
    return key == 0 ? 1 : key;
}

template <typename SessionType>
inline uint32_t pageToyKey(const SessionType &session,
                           const char *placeholderId) {
    return session.toy.has_value() ? toyKey(session.toy->id, placeholderId)
                                   : 0;
}

inline HeldCalibration heldCalibrationFor(const bool pageCalibrated,
                                          const bool trainerCalibrated,
                                          const uint32_t calibratedToy,
                                          const uint32_t pageToy) {
    if (pageCalibrated || !trainerCalibrated) return HeldCalibration::None;
    if (calibratedToy != 0 && pageToy != 0 && calibratedToy != pageToy)
        return HeldCalibration::AskAgain;
    return HeldCalibration::Applied;
}

// Records which toy a new calibration belongs to. Call it wherever
// session.isCalibrated becomes true.
template <typename SessionType>
inline void noteCalibratedToy(SessionType &session,
                              const char *placeholderId) {
    session.calibratedToyKey = pageToyKey(session, placeholderId);
}

// Puts the held calibration on the session that was just put in place.
// calibratedMinPosition is the tip (the segments' start position) and
// calibratedMaxPosition the deepest position (their end position), as
// captureMaxPosition and a page's toy calibration store them.
template <typename SessionType>
inline HeldCalibration applyHeldCalibration(SessionType &session,
                                            const char *placeholderId) {
    const bool pageCalibrated =
        session.toy.has_value() && session.toy->calibration.isCalibrated;
    const HeldCalibration action =
        heldCalibrationFor(pageCalibrated, session.isCalibrated,
                           session.calibratedToyKey,
                           pageToyKey(session, placeholderId));
    if (action == HeldCalibration::Applied) {
        for (auto &segment : session.segments) {
            segment.params.startPosition = session.calibratedMinPosition;
            segment.params.endPosition = session.calibratedMaxPosition;
        }
    } else if (action == HeldCalibration::AskAgain) {
        session.isCalibrated = false;
    }
    return action;
}

#endif  // HELD_CALIBRATION_H
