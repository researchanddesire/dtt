#pragma once

#include <DttHardwareVariant.h>

#if DTT_ENABLE_RAD_BLE
#include <RadBle.h>

extern radble::Server radBleServer;
#endif

bool initRadBle();

// Starts advertising again when it has stopped and nobody is connected. The
// header bar's task calls it every 100 ms; builds without Bluetooth do nothing.
#if DTT_ENABLE_RAD_BLE
void serviceBleAdvertising();
#else
inline void serviceBleAdvertising() {}
#endif
