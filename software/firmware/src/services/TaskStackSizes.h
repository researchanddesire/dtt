#pragma once
#include <freertos/FreeRTOS.h>

namespace taskStacks {
// Staging/development V2 shares internal RAM with BLE and TLS. Keep generous margins over
// measured use (header 1956, button 580, LED 1036 bytes) without changing the
// production/V1 budgets. The state-monitor stack stays unchanged.
#if (defined(RAD_HIL_VARIANT) || defined(VERSIONDEV)) && DTT_ENABLE_RAD_BLE
constexpr unsigned header = 4096;
constexpr unsigned button = 6144;
constexpr unsigned leds = 3072;
#else
constexpr unsigned header = 10 * configMINIMAL_STACK_SIZE;
constexpr unsigned button = 10 * configMINIMAL_STACK_SIZE;
constexpr unsigned leds = 5 * configMINIMAL_STACK_SIZE;
#endif

// For every task that opens a secure connection. Checking the server's
// certificates goes deeper than anything else here, and how deep depends on the
// certificates the server sends. Its provider can replace them any day.
constexpr uint8_t secureMultiplier = 10;
constexpr unsigned secure = secureMultiplier * configMINIMAL_STACK_SIZE;
// The checks at the start ask for an update from deeper in our own code.
constexpr unsigned startChecks = secure + configMINIMAL_STACK_SIZE;
}
