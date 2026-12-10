#pragma once

// The trainer's device key (deviceKeyProtocol.h, rad-app#3138), kept in NVS
// namespace "dttIdentity". It survives firmware updates and the PR harness
// (which restores NVS after flashing); it is lost only when NVS is erased, and
// the trainer then asks the dashboard for a new one.
//
// Once a trainer has used its key, the dashboard answers requests for it only
// when they carry its token. postJson() adds the token to every request.
// Neither the key nor the token is ever logged, shown, printed on the serial
// console or offered over Bluetooth.

#include <Arduino.h>

#include "deviceKeyProtocol.h"

// Reads the stored key. Call once from setup(), before any task posts to the
// dashboard.
void loadDeviceKey();
bool hasDeviceKey();
// Copies the token of the stored key. False, with an empty token, without one.
bool copyDeviceToken(char (&token)[deviceKey::TOKEN_TEXT_LENGTH + 1]);
// Writes the key and reads it back before using it.
bool storeDeviceKey(const uint8_t (&key)[deviceKey::KEY_BYTES]);
// Forgets a key the dashboard no longer accepts, so it can issue a new one.
void forgetDeviceKey();

struct DeviceKeyResult {
    deviceKey::KeyAnswer answer = deviceKey::KeyAnswer::TryLater;
    int httpStatus = 0;
    // Set for Granted: the key was written and read back.
    bool stored = false;
    // The trainer the key belongs to, for a trainer that is provisioning.
    String trainerId;
    int serialNumber = 0;
};

// Asks the dashboard for this trainer's key (POST /device-key) and stores a
// key it grants. heldTrainerId is the trainer ID this device already holds,
// or empty while it provisions; a key for another trainer is never stored.
DeviceKeyResult requestDeviceKey(const String &heldTrainerId);

// The screen text that asks the owner to re-link the trainer.
extern const char *const RELINK_MESSAGE;
// The dashboard holds this trainer bound to a key this device does not hold:
// shows the re-link page after preflight.
void markRelinkNeeded();

#ifndef PROVISION
// Preflight, once per boot: a trainer with an ID and no key asks for one.
void ensureDeviceKey();
// Preflight, after is-paired answered with an identity refusal. A token the
// dashboard refuses is forgotten and a new key is asked for; a bound trainer
// without a key needs its owner. True when is-paired should be asked again.
bool recoverDeviceIdentity(uint8_t refusal);
#endif
