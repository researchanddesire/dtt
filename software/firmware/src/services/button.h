#ifndef BUTTON_SERVICE_H
#define BUTTON_SERVICE_H

#include <OneButton.h>

// Global instance declaration (do not initialize here)
extern OneButton btn;

// FreeRTOS task prototype
void vButtonTask(void *pvParameters);
#ifdef DTT_BLE_PAIRING_BENCH_HOOK
// Development bench only: presses from the serial console (ble-pair opens
// the pairing page from the welcome screen, ble-forget holds on that page).
void requestBenchDoublePress();
void requestBenchLongPress();
#endif

// Service initialization function prototype
void initButtonService();

#endif  // BUTTON_SERVICE_H
