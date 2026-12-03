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

#if DTT_ENABLE_RAD_BLE
    {"rad-ble-v1", 8192},     // RadBLE worker: custom_radble_stack_bytes, platformio.ini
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
    {"loopTask", CONFIG_ARDUINO_LOOP_STACK_SIZE},  // ends when loop() first runs
    {"arduino_events", 4096},                      // Arduino core, WiFiGeneric.cpp
    {"sys_evt", ESP_TASKD_EVENT_STACK},
    {"esp_timer", ESP_TASK_TIMER_STACK},
    {"tiT", ESP_TASK_TCPIP_STACK},
    {"wifi", 0},                                   // sized inside the Wi-Fi library
    {"ipc0", CONFIG_ESP_IPC_TASK_STACK_SIZE},
    {"ipc1", CONFIG_ESP_IPC_TASK_STACK_SIZE},
    {"Tmr Svc", configTIMER_TASK_STACK_DEPTH},
    {"IDLE0", configIDLE_TASK_STACK_SIZE},
    {"IDLE1", configIDLE_TASK_STACK_SIZE},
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
