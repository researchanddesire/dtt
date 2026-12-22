#pragma once

// The Trainer's FreeRTOS tasks for the Test Rig stack report (RAD_PERF tasks):
// {name as FreeRTOS stores it, stack bytes requested at creation}. Included by
// radHil.cpp only. Rig builds are the staging application: never PROVISION,
// VERSIONDEV or a lab build.
//
// FreeRTOS keeps configMAX_TASK_NAME_LEN - 1 (15) characters of a name and
// finds a task by the stored text, so a longer name is listed cut short. The
// report skips a task that is not running, so workers that live for one state
// or one request are listed too.

#include <esp_task.h>
#include <freertos/FreeRTOS.h>

#include "TaskStackSizes.h"
#include "handles.h"
#include "radPerf.h"

namespace radPerfStacks {
// state/actions.hpp sizes its tasks in multiples of configMINIMAL_STACK_SIZE.
// It defines the state machine's actions, so it cannot be included here.
constexpr uint32_t standard = 10 * configMINIMAL_STACK_SIZE;  // startTask's default size
constexpr uint32_t runtime = 8 * configMINIMAL_STACK_SIZE;    // RUNTIME_TASK_STACK_MULTIPLIER
constexpr uint32_t sensor = 4 * configMINIMAL_STACK_SIZE;     // SENSOR_TASK_STACK_MULTIPLIER
}  // namespace radPerfStacks

inline constexpr RadPerfTask radPerfTasks[] = {
    // Running for the whole boot.
    {"stateMonitor", 4 * configMINIMAL_STACK_SIZE},  // state/state.cpp
    {drawBatteryTaskName, taskStacks::header},       // components/HeaderBar.cpp
    {drawButtonTaskName, taskStacks::button},        // services/button.cpp
    {ledsTaskName, taskStacks::leds},                // services/leds.cpp
    {"serialIdentity", 3072},                        // services/serialIdentity.cpp
    {"radHil", 5120},                                // services/radHil.cpp
    {"rad-hil-net", 6144},                           // services/radHil.cpp

    // Running for one state or one request.
    {"preflightChecks", 10 * configMINIMAL_STACK_SIZE},  // preflightChecksTask, services/wifi_service.cpp
    {welcomeTaskName, radPerfStacks::standard},          // state/machine.h
    {provisionTaskName, radPerfStacks::standard},        // state/machine.h
    {processWifiTaskName, radPerfStacks::runtime},       // state/machine.h
    {"checkIfPairedTa", radPerfStacks::runtime},         // checkIfPairedTask, state/machine.h
    {"fetchSettingsTa", radPerfStacks::runtime},         // fetchSettingsTask, state/machine.h
    {loadSessionTaskName, radPerfStacks::runtime},       // state/machine.h
    {updateTaskName, radPerfStacks::runtime},            // UPDATE_TASK_STACK_MULTIPLIER, state/actions.hpp
    {distanceTaskName, radPerfStacks::sensor},           // sensorStackBytes, pages/play/page.cpp
    {"drawPlayModeTas", radPerfStacks::runtime},         // drawPlayModeTask: drawStackBytes, pages/play/page.cpp
    {"notifyTrainingT", 8 * configMINIMAL_STACK_SIZE},   // notifyTrainingTask, pages/play/page.cpp
    {saveResultsTaskName, 8 * configMINIMAL_STACK_SIZE}, // wifiSettings.cpp
    {"calibrationUplo", 8 * configMINIMAL_STACK_SIZE},   // calibrationUpload, wifiSettings.cpp

#if DTT_ENABLE_RAD_BLE
    {"rad-ble-v1", 8192},     // RadBLE worker: custom_radble_stack_bytes, platformio.ini
    {blePairingTaskName, 6 * configMINIMAL_STACK_SIZE},  // BLE_PAIRING_TASK_STACK_MULTIPLIER, state/actions.hpp
    {"rad-ble-pulse", 2048},  // services/rad_ble.cpp
    {"rad-net-ota", 4096},    // services/rad_ble.cpp
#ifdef CONFIG_BT_NIMBLE_HOST_TASK_STACK_SIZE
    {"nimble_host", CONFIG_BT_NIMBLE_HOST_TASK_STACK_SIZE},
#else
    {"nimble_host", 4096},    // NimBLE-Arduino 2.4.0 nimconfig.h default
#endif
    {"btController", ESP_TASK_BT_CONTROLLER_STACK},
#endif

    // Arduino core and ESP-IDF.
    {"arduino_events", 4096},                      // Arduino core, WiFiGeneric.cpp
    {"sys_evt", ESP_TASKD_EVENT_STACK},
    {"esp_timer", ESP_TASK_TIMER_STACK},
    {"tiT", ESP_TASK_TCPIP_STACK},
    {"wifi", 0},                                   // sized inside the Wi-Fi library
    // Not listed, to spare the 4 MB image: the SDK's ipc0, ipc1 and timer
    // service tasks; loopTask, which ends when loop() first runs; and the idle
    // tasks, which this SDK both names IDLE.
};

namespace radPerfStacks {
constexpr bool namesFit() {
    for (const RadPerfTask& task : radPerfTasks) {
        size_t length = 0;
        while (task.name[length] != '\0') ++length;
        if (length >= static_cast<size_t>(configMAX_TASK_NAME_LEN)) return false;
    }
    return true;
}
}  // namespace radPerfStacks
static_assert(radPerfStacks::namesFit(), "List a task by the name FreeRTOS stores, cut to fit");
