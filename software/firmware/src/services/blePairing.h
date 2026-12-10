#pragma once

#include <DttHardwareVariant.h>

#include <cstdint>

// Bluetooth pairing on the trainer (rad-app#3137). Release builds require a
// paired link for everything but the public Bluetooth fields; a phone or
// computer pairs only while the pairing page is open, by typing the six-digit
// code the trainer shows. The page opens from a physical double press on the
// welcome screen, never from a Bluetooth request.

// Release builds with Bluetooth require pairing; development (VERSIONDEV)
// builds keep the open bench surface. A development build may still set
// DTT_RAD_BLE_REQUIRES_PAIRING=1 to test pairing on the bench.
#ifndef DTT_RAD_BLE_REQUIRES_PAIRING
#if DTT_ENABLE_RAD_BLE && !defined(VERSIONDEV)
#define DTT_RAD_BLE_REQUIRES_PAIRING 1
#else
#define DTT_RAD_BLE_REQUIRES_PAIRING 0
#endif
#endif

#if DTT_RAD_BLE_REQUIRES_PAIRING && !DTT_ENABLE_RAD_BLE
#error "DTT_RAD_BLE_REQUIRES_PAIRING needs DTT_ENABLE_RAD_BLE"
#endif

#if DTT_RAD_BLE_REQUIRES_PAIRING

// True when the caller is the button task, so the event comes from the
// physical button and not from Bluetooth.
bool blePairingAvailableFromButton();

// Page entry and exit (state machine actions).
void blePairingBegin();
void blePairingEnd();
// Removes every paired device and drops the connection, from the page.
void blePairingForgetAll();

// RadBLE pairing callbacks (NimBLE host task): record only, never draw.
void blePairingNoteCode(uint32_t code);
void blePairingNoteFinished(bool paired);
void blePairingNoteWindow(bool open);

// The page task: draws the screen and ends the page when it is done.
void blePairingTask(void* parameters);

#endif
