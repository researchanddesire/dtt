#pragma once

#ifndef ACTIONS_HPP
#define ACTIONS_HPP

#include <Arduino.h>
#include <esp_heap_caps.h>
#include <wifiSettings.h>

#include "pages/TextPages.h"
#include "pages/failedPage.h"
#include "pages/segmentDetails.h"
#include "services/blePairing.h"
#include "services/button.h"
#include "services/display.h"
#include "services/wifi_service.h"
#include "state/events.hpp"
#include "state/utils.h"
#include "utils/update.hpp"

#ifndef PROVISION
#include <Calibration.h>
#include <SessionSnapshot.h>

#include "input.h"
#include "pages/play/page.h"
#include "services/leds.h"
#include "services/rad_ble_events.h"
#include "services/vibrator.h"
#include "utils.h"
#endif

#define ACTIONS_TAG "ACTIONS"

static constexpr uint8_t RUNTIME_TASK_STACK_MULTIPLIER = 8;
// The Bluetooth pairing page task draws text pages and polls the pairing
// record; it exists only while the page is open.
static constexpr uint8_t BLE_PAIRING_TASK_STACK_MULTIPLIER = 6;
static constexpr uint8_t SENSOR_TASK_STACK_MULTIPLIER = 4;
#ifdef PROVISION
static constexpr uint8_t UPDATE_TASK_STACK_MULTIPLIER = 10;
#else
static constexpr uint8_t UPDATE_TASK_STACK_MULTIPLIER =
    RUNTIME_TASK_STACK_MULTIPLIER;
#endif

// Auto-advance timeouts for the detail and result screens. Hands-free mode
// shortens the wait so the session, each segment, and the score/failure screens
// advance without a button press; the manual flow keeps the longer reading time.
static constexpr long DETAIL_TIMEOUT_MS = 10000;
static constexpr long RESULT_TIMEOUT_MS = 30000;
static constexpr long DETAIL_TIMEOUT_HANDS_FREE_MS = 5000;
static constexpr long RESULT_TIMEOUT_HANDS_FREE_MS = 7000;

// The checks run from boot, behind the welcome screen, and send
// `preflight_done` themselves when they end. When they have ended already there
// is nothing to wait for, and no page to show.
constexpr auto preflightCheck = []() {
    if (dashboardState.preflightPending) {
        drawTextPage(preflightPage);
        return;
    }
    process_preflight_done(false);
};

constexpr auto startTask = [](auto task, const char *taskName,
                              TaskHandle_t *pHandle, uint8_t size = 10,
                              uint8_t core = 1) {
    return [task, taskName, pHandle, size, core]() mutable {
        const uint32_t stackBytes = size * configMINIMAL_STACK_SIZE;
        const size_t internalBefore =
            heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        const size_t largestBefore = heap_caps_get_largest_free_block(
            MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        ESP_LOGI(ACTIONS_TAG,
                 "Starting task %s stack=%lu core=%u internal=%u largest=%u "
                 "psram=%u freePsram=%u",
                 taskName, static_cast<unsigned long>(stackBytes), core,
                 static_cast<unsigned>(internalBefore),
                 static_cast<unsigned>(largestBefore),
                 static_cast<unsigned>(ESP.getPsramSize()),
                 static_cast<unsigned>(ESP.getFreePsram()));
        if (pHandle != nullptr) {
            *pHandle = nullptr;
        }
        const BaseType_t result = xTaskCreatePinnedToCore(
            task, taskName, stackBytes, nullptr, 1, pHandle, core);
        ESP_LOGI(
            ACTIONS_TAG, "Task %s create=%s internal=%u largest=%u handle=%p",
            taskName, result == pdPASS ? "ok" : "FAILED",
            static_cast<unsigned>(
                heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)),
            static_cast<unsigned>(heap_caps_get_largest_free_block(
                MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT)),
            pHandle == nullptr ? nullptr : *pHandle);
    };
};

// Puts away what belongs to the page that is being left. The picture stays:
// the page that follows draws all of its own, so the screen goes from one to
// the other without a dark moment in between.
#ifdef PROVISION
constexpr auto clear = []() {
    timeout = 0;
    showButton = false;
};
#else
constexpr auto clear = []() {
    setLedOff();
    timeout = 0;
    showButton = false;

    {
        TrainingGuard guard(trainingMutex);
        trainingLifecycle.stop();
        currentSegment.reset();
    }
};
#endif  // PROVISION

constexpr auto disconnectWifi = []() {
    WiFi.disconnect(true);

    WiFi.setAutoReconnect(false);
    WiFi.setAutoConnect(false);
};

constexpr auto drawPage = [](const TextPage *page,
                             bool processDoneAfter = false) {
    return [page, processDoneAfter]() {
        ESP_LOGD(ACTIONS_TAG, "Drawing page");
        if (page->url.length() > 0) {
            drawQRCodePage(*page);
        } else {
            drawTextPage(*page);
        }

        if (processDoneAfter) {
            process_done();
        }
    };
};

// Picks copy from live state so the message is honest: a get-settings failure
// while still online (dashboard errored) is NOT the same as being offline.
constexpr auto drawLoadSettingsPage = []() {
    const bool online =
        (WiFiClass::status() == WL_CONNECTED) && healthCheckPassed;
    drawTextPage(TextPage{
        .header = online ? EMPTY_STRING : PAGE_OFFLINE_HEADER,
        .icon = 297,
        .content = online ? PAGE_SETTINGS_STALE_CONTENT : PAGE_OFFLINE_CONTENT,
        .rightFooter = NEXT_HOLD_PLAY,
        .showButton = true,
        .timeout = 10000,
    });
};

constexpr auto espRestart = []() { esp_restart(); };

#if DTT_RAD_BLE_REQUIRES_PAIRING && !defined(PROVISION)
constexpr auto openBluetoothPairing = []() { blePairingBegin(); };
constexpr auto closeBluetoothPairing = []() { blePairingEnd(); };
// The welcome screen is left for good: a press no longer waits for a second.
constexpr auto stopDoublePress = []() { endDoublePress(); };
constexpr auto forgetBluetoothDevices = []() { blePairingForgetAll(); };
#endif

constexpr auto updateDevice = []() {
    if (updateTaskHandle != nullptr) {
        ESP_LOGW(ACTIONS_TAG, "Update task already active; ignoring duplicate start");
        return;
    }
    const BaseType_t result = xTaskCreatePinnedToCore(
        [](void *pvParameters) {
#ifdef PROVISION
            const bool success = updateSoftware();
            updateTaskHandle = nullptr;
            if (success) {
                process_update_complete();
            } else {
                process_update_failed();
            }
#else
            // A successful install reboots and never returns. Both a
            // no-update result and a recoverable error return through the
            // existing update -> preflight edge.
            updateSoftware();
            updateTaskHandle = nullptr;
            process_fail();
#endif
            vTaskDelete(nullptr);
        },
        updateTaskName, UPDATE_TASK_STACK_MULTIPLIER * configMINIMAL_STACK_SIZE,
        nullptr, 1, &updateTaskHandle, 1);
    if (result != pdPASS) {
        updateTaskHandle = nullptr;
        ESP_LOGE(ACTIONS_TAG, "Failed to create update task");
#ifdef PROVISION
        process_update_failed();
#else
        process_fail();
#endif
    }
};

constexpr auto provisionTimedOut = []() {
    provisionError = "Timed out";
};

constexpr auto drawProvisionError = []() {
    drawTextPage(TextPage{.header = dashboardState.needsRelink
                                        ? "Re-link Trainer"
                                        : "Provision Failed",
                          .icon = 483,
                          .content = provisionError,
                          .rightFooter = "Retry",
                          .showButton = true,
                          .timeout = 0,
                          .center = true});
};

#ifdef PROVISION
constexpr auto drawProvisionSuccess = []() {
    drawTextPage(TextPage{.header = "Provisioning",
                          .content = "ID: " + trainerIdShort + String("\n #") +
                                     String(serialNumber),
                          .rightFooter = "Update",
                          .showButton = true,
                          .timeout = 0,
                          .center = true,
                          .y = 10});
};

constexpr auto drawProvisionUpdateError = []() {
    drawTextPage(TextPage{.header = "Update Failed",
                          .icon = 483,
                          .content = "Update did not finish",
                          .rightFooter = "Retry",
                          .showButton = true,
                          .timeout = 0,
                          .center = true});
};
#endif

#ifndef PROVISION

constexpr auto next = []() { process_done(false); };
// The state monitor sends the `done` that leaves play.preflight, so the next
// task starts after the one that led here has ended and freed its stack.
constexpr auto runPlayPreflight = []() { wakeStateMonitor(); };
constexpr auto startTrainingRun = []() {
    startTrainingTasks(RUNTIME_TASK_STACK_MULTIPLIER * configMINIMAL_STACK_SIZE,
                       SENSOR_TASK_STACK_MULTIPLIER * configMINIMAL_STACK_SIZE);
};
constexpr auto stopTraining = []() { stopTrainingRun(); };
constexpr auto saveCompletedResult = []() { startSaveResultsTask(); };


inline bool sessionLoadComplete = false;
constexpr auto beginSessionLoad = []() { sessionLoadComplete = false; };
constexpr auto failSessionLoad = []() { process_fail(); };
constexpr auto applyLoadedSession = [](const session_load_ready &request) {
    TrainingGuard guard(trainingMutex);
    request.applied = request.apply();
    // The trainer's own session is back in place of any controller app's.
    if (request.applied) adoptLoadedSession();
    sessionLoadComplete = request.applied;
    if (request.applied)
        process_done(false);
    else
        process_fail();
};

constexpr auto incrementSegmentIdx = []() { TrainingGuard guard(trainingMutex); session.segmentIdx++; };

constexpr auto clearSegmentIndex = []() {
    TrainingGuard guard(trainingMutex);
    session.id = uuid();
    session.segmentIdx = 0;
    setLedOff();
};

// The tip reading waits for the deep reading to pass the range check, so a
// failed recalibration keeps the previous calibration. One shared instance:
// the state machine runs these actions from more than one source file, and a
// per-file copy left the problem page reading a value nothing had set.
inline float pendingTipCm = 0.0f;
inline CalibrationProblem calibrationProblem = CalibrationProblem::None;

constexpr auto captureMinPosition = []() {
    TrainingGuard guard(trainingMutex);
    pendingTipCm = getDistance(100);
};

constexpr auto captureMaxPosition = []() {
    {
        TrainingGuard guard(trainingMutex);
        const float deepCm = getDistance(100);
        calibrationProblem = checkCalibration(pendingTipCm, deepCm);
        if (calibrationProblem == CalibrationProblem::None) {
            session.calibratedMinPosition = calibrationTipCm(pendingTipCm);
            session.calibratedMaxPosition = deepCm;

            for (auto &segment : session.segments) {
                segment.params.startPosition = session.calibratedMinPosition;
                segment.params.endPosition = session.calibratedMaxPosition;
            }

            session.isCalibrated = true;
            rememberCalibratedToy();

            startCalibrationUpload(session.calibratedMaxPosition,
                                   session.calibratedMinPosition);
        } else {
            ESP_LOGW(ACTIONS_TAG, "Rejected calibration: tip %.2f cm, deep %.2f cm",
                     pendingTipCm, deepCm);
        }
    }
    // Outside the training lock: the next state draws a page, and the play
    // draw loop takes the display before the training lock.
    if (calibrationProblem == CalibrationProblem::None)
        process_done(false);
    else
        process_fail();
};

constexpr auto drawCalibrationProblem = []() {
    String content;
    switch (calibrationProblem) {
        case CalibrationProblem::OutOfRange:
            content = "Toy not detected. Point it at the sensor";
            break;
        case CalibrationProblem::Reversed:
            content = "Tip first, then as deep as you can. Try again";
            break;
        case CalibrationProblem::TooShort:
            content = "Not enough movement. Go deeper on the second press";
            break;
        default:
            content = "Sensor error. Try again";
            break;
    }
    const bool canKeepPrevious =
        (session.toy.has_value() && session.toy->calibration.isCalibrated) ||
        session.isCalibrated;
    drawTextPage(TextPage{
        .icon = 297,
        .content = content,
        .leftFooter = canKeepPrevious ? "Hold: keep" : EMPTY_STRING,
        .rightFooter = "Retry",
        .showButton = true,
        .center = true});
};

// While a controller app (such as E-Stim Bridge) runs the session, the
// trainer shows only the app's name: the game is picked in the app.
inline String segmentHeader(const Segment &segment) {
    return controllerSessionActive() ? controllerSessionName() : segment.name;
}

constexpr auto drawSessionDetails = []() {
    restoreOwnSessionIfReleased();
    String leftFooter = EMPTY_STRING;

    leftFooter =
        String(session.segmentIdx + 1) + "/" + String(session.segmentCount);

    drawTextPage(TextPage{
        .header = SESSION_HEADER,
        .icon = session.iconId.value_or(249),
        .title = controllerSessionActive() ? controllerSessionName() : session.name,
        .tagline = controllerSessionActive() ? String() : session.tagline,
        .content = controllerSessionActive() ? String(CONTROLLER_CONNECTED)
                                             : session.description,
        .leftFooter = leftFooter.c_str(),
        .rightFooter = session.hasSeenSessionDetails ? PLAY : NEXT_HOLD_PLAY,
        .timeout = session.handsFreeMode ? DETAIL_TIMEOUT_HANDS_FREE_MS
                                         : DETAIL_TIMEOUT_MS,
        .center = true,
    });
};

constexpr auto drawToyDetails = []() {
    restoreOwnSessionIfReleased();
    String leftFooter = EMPTY_STRING;
    bool hasSeenSessionDetails = false;

    leftFooter =
        String(session.segmentIdx + 1) + "/" + String(session.segmentCount);

    hasSeenSessionDetails = session.hasSeenSessionDetails;

    drawTextPage(TextPage{
        .header = TOY_HEADER,
        .icon = 269,
        .title = session.toy.value().name,
        .content = session.toy.value().tagline,
        .leftFooter = leftFooter.c_str(),
        .rightFooter = hasSeenSessionDetails ? PLAY : NEXT_HOLD_PLAY,
        .timeout = session.handsFreeMode ? DETAIL_TIMEOUT_HANDS_FREE_MS
                                         : DETAIL_TIMEOUT_MS,
        .center = true,
    });
};

constexpr auto drawSegmentDetails = []() {
    restoreOwnSessionIfReleased();
    TrainingGuard guard(trainingMutex);
    const Segment *segment = getSegmentByIdx(session.segmentIdx);
    if (segment == nullptr) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        process_fail();
        return;
    }
    session.hasSeenSessionDetails = true;

    const String leftFooter =
        String(session.segmentIdx + 1) + "/" + String(session.segmentCount);

    int icon = -1;
    auto goal = segmentDetails::Goal::REPETITIONS;

    if (segment->type == TrainingType::REPETITION) {
        icon = 362;
    } else if (segment->type == TrainingType::BOUNCE) {
        icon = 362;
    } else if (segment->type == TrainingType::ENDURANCE) {
        icon = 505;
        goal = segmentDetails::Goal::SECONDS;
    } else if (segment->type == TrainingType::FREEFORM) {
        // Its target is the length in seconds; the pace is trainingSpeed.
        icon = 588;
        goal = segmentDetails::Goal::PACE;
    }

    char goalText[48];
    segmentDetails::formatGoal(goalText, sizeof(goalText), goal,
                               segment->params.target,
                               segment->params.trainingSpeed);
    // Bluetooth sessions may leave difficulty out; show no "/ " then. A
    // difficulty that would push the line past the page's width is left out.
    const String content = segmentDetails::line(
        String(goalText), segment->difficulty, pageTextWidth);

    // A controller app picks the game; the trainer doesn't show it.
    const bool controlled = controllerSessionActive();
    drawTextPage(TextPage{
        .header = SEGMENT_HEADER,
        .icon = controlled ? 249 : icon,
        .title = segmentHeader(*segment),
        .content = controlled ? String(CONTROLLER_CONNECTED) : content,
        .leftFooter = leftFooter.c_str(),
        .rightFooter = NEXT_HOLD_PLAY,
        .timeout = session.handsFreeMode ? DETAIL_TIMEOUT_HANDS_FREE_MS
                                         : DETAIL_TIMEOUT_MS,
        .center = true,
    });
};

constexpr auto drawBegin = []() {
    const auto segment = copySegmentByIdx(session.segments, session.segmentIdx);
    if (!segment.has_value()) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        process_fail();
        return;
    }

    ESP_LOGD(ACTIONS_TAG, "Drawing begin 3");

    drawTextPage(TextPage{.header = segmentHeader(*segment),
                          .icon = 296,
                          .content = STARTING_IN_3,
                          .center = true,
                          .y = 15});
    vTaskDelay(1000 / portTICK_PERIOD_MS);

    ESP_LOGD(ACTIONS_TAG, "Drawing 2");
    drawTextPage(TextPage{
        .header = segmentHeader(*segment),
        .icon = 284,
        .content = STARTING_IN_2,
        .center = true,
        .y = 15,
    });
    vTaskDelay(1000 / portTICK_PERIOD_MS);

    ESP_LOGD(ACTIONS_TAG, "Drawing 1");
    drawTextPage(TextPage{
        .header = segmentHeader(*segment),
        .icon = 295,
        .content = STARTING_IN_1,
        .center = true,
        .y = 15,
    });
    vTaskDelay(1000 / portTICK_PERIOD_MS);
    drawTextPage(TextPage{
        .header = segmentHeader(*segment),
        .icon = 282,
        .content = STARTING_IN_0,
        .center = true,
        .y = 15,
    });
    vTaskDelay(1000 / portTICK_PERIOD_MS);
    process_done(false);
};

constexpr auto applyRequestedSession =
    [](const session_replace_requested &request) {
        TrainingGuard guard(trainingMutex);
        if (trainingLifecycle.active()) return;
        currentSegment.reset();
        request.applied = request.apply();
    };

constexpr auto recoverMissingSegment = []() {
    TrainingGuard guard(trainingMutex);
    // Recovery must not reload the same corrupt cache into a countdown loop.
    // A later preflight can fetch validated dashboard settings normally.
    session = Session{};
    adoptLoadedSession();
    sessionLoadComplete = true;
};

constexpr auto drawGrade = []() {
    TrainingGuard guard(trainingMutex);
    if (!currentSegment) return;
    int grade = currentSegment->grade();
    int icon = 482;
    String content = EMPTY_STRING;
    String title = String(grade) + "%";

    if (grade >= 100) {
        icon = 502;
        content = GRADE_100;
        setLed(LED_GREEN);
    } else if (grade >= 90) {
        icon = 658;
        content = GRADE_90;
        setLed(LED_GREEN);
    } else if (grade >= 80) {
        icon = 587;
        content = GRADE_80;
        setLed(LED_GREEN);
    } else if (grade >= 70) {
        icon = 228;
        content = GRADE_70;
        setLed(LED_GREEN);
    } else if (grade == 69) {
        icon = 269;
        content = GRADE_69;
        setLed(LED_GREEN);
    } else if (grade >= 60) {
        icon = 290;
        content = GRADE_60;
        setLed(LED_YELLOW);
    } else if (grade >= 50) {
        icon = 592;
        content = GRADE_50;
        setLed(LED_YELLOW);
    } else if (grade >= 40) {
        icon = 483;
        content = GRADE_40;
        setLed(LED_YELLOW);
    } else if (grade >= 30) {
        icon = 253;
        content = GRADE_30;
        setLed(LED_RED);
    } else if (grade >= 20) {
        icon = 241;
        content = GRADE_20;
        setLed(LED_RED);
    } else {
        icon = 323;
        content = GRADE_0;
        setLed(LED_RED);
    }

    const Segment *segment = getSegmentByIdx(session.segmentIdx);
    if (segment == nullptr) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        return;
    }

    drawTextPage(TextPage{.header = segmentHeader(*segment),
                          .icon = icon,
                          .title = title.c_str(),
                          .content = content.c_str(),
                          .rightFooter = NEXT,
                          .timeout = session.handsFreeMode
                                         ? RESULT_TIMEOUT_HANDS_FREE_MS
                                         : RESULT_TIMEOUT_MS,
                          .center = true});
};

constexpr auto evaluateAndIncrementFailure = []() {
    TrainingGuard guard(trainingMutex);
    if (!currentSegment) return;
    const Segment* segment = getSegmentByIdx(session.segmentIdx);
    if (segment == nullptr) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        return;
    }

    if (!segment->passFail.enabled) {
        ESP_LOGD(ACTIONS_TAG, "Pass/fail not enabled for segment");
        return;
    }

    int grade = currentSegment->grade();
    bool passed = (grade >= segment->passFail.threshold);

    ESP_LOGD(ACTIONS_TAG, "Pass/fail evaluation: grade=%d, threshold=%d, passed=%d",
             grade, segment->passFail.threshold, passed);

    if (passed) {
        session.segmentFailureCounts[segment->id] = 0;
        ESP_LOGD(ACTIONS_TAG, "Segment passed, reset failure counter");
    } else {
        session.segmentFailureCounts[segment->id]++;
        int failureCount = session.segmentFailureCounts[segment->id];
        ESP_LOGD(ACTIONS_TAG, "Segment failed, count=%d", failureCount);
    }
};

constexpr auto evaluatePassFail = []() {
    TrainingGuard guard(trainingMutex);
    if (!currentSegment) return;
    const Segment* segment = getSegmentByIdx(session.segmentIdx);
    if (segment == nullptr) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        process_done(false);
        return;
    }

    if (!segment->passFail.enabled) {
        ESP_LOGD(ACTIONS_TAG, "Pass/fail not enabled for segment");
        process_done(false);
        return;
    }

    int grade = currentSegment->grade();
    bool passed = (grade >= segment->passFail.threshold);
    int failureCount = session.segmentFailureCounts[segment->id];

    if (passed) {
        process_done(false);
    } else {
        if (failureCount >= 3) {
            process_three_strikes();
        } else {
            process_segment_failed();
        }
    }
};

constexpr auto drawFailureScreen = []() {
    TrainingGuard guard(trainingMutex);
    if (!currentSegment) return;
    const Segment* segment = getSegmentByIdx(session.segmentIdx);
    if (segment == nullptr) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        return;
    }
    int failureCount = session.segmentFailureCounts[segment->id];

    int grade = currentSegment->grade();

    String failureText = segment->passFail.failureText.length() > 0
        ? segment->passFail.failureText
        : String(FAILED_DEFAULT_TEXT);

    String attemptText = String(FAILED_ATTEMPT_PREFIX) +
                        String(failureCount) +
                        String(FAILED_ATTEMPT_SUFFIX);

    String title = String(grade) + "% - " + attemptText;

    // Under the icon there is room for one line of text: a longer text goes
    // without the icon, and one longer than the page ends with "..." at a
    // word (researchanddesire/rad-app#3427).
    const auto fitted =
        failedPage::fit(failureText, display.getDisplayWidth(), pageTextWidth);

    drawTextPage(TextPage{
        .header = segmentHeader(*segment),
        .icon = fitted.icon ? failedPage::ICON : -1,
        .title = title.c_str(),
        .content = fitted.text.c_str(),
        .rightFooter = FAILED_PRESS_TO_RETRY,
        .showButton = true,
        .timeout = session.handsFreeMode ? RESULT_TIMEOUT_HANDS_FREE_MS
                                         : RESULT_TIMEOUT_MS,
        .center = true
    });

    setLed(LED_RED);
};

constexpr auto drawGradeOrFailure = []() {
    TrainingGuard guard(trainingMutex);
    if (!currentSegment) return;
    evaluateAndIncrementFailure();

    const Segment* segment = getSegmentByIdx(session.segmentIdx);
    if (segment == nullptr) {
        ESP_LOGD(ACTIONS_TAG, "Segment not found for idx %d", session.segmentIdx);
        return;
    }
    int grade = currentSegment->grade();
    const bool failed =
        segment->passFail.enabled && grade < segment->passFail.threshold;
#if DTT_ENABLE_RAD_BLE
    // Builds without Bluetooth skip the lookup as well as the call.
    radBleSegmentCompleted(
        session.segmentIdx, grade,
        segment->passFail.enabled ? (failed ? 0 : 1) : -1,
        segment->passFail.enabled ? session.segmentFailureCounts[segment->id]
                                  : 0);
#endif

    if (failed) {
        drawFailureScreen();
    } else {
        drawGrade();
    }
};

constexpr auto drawFinalPage = []() {
    TextPage page = {
        .title = "Session Complete!",
        .rightFooter = PAGE_FINAL_RIGHT_FOOTER,
        .showButton = true,
        .timeout = 10000,
        .center = true
    };

    if (session.finalText.length() > 0) {
        page.tagline = session.finalText;
    }

    if (session.finalColor.has_value()) {
        setLed(session.finalColor.value());
    } else {
        setLed(LED_MAGENTA);
    }

    drawTextPage(page);
};

// A press and the timeout both restart the session. The page has one hint,
// for the press, and says in its text that the session restarts by itself
// (researchanddesire/rad-app#3423).
constexpr auto drawThreeStrikesScreen = []() {
    drawTextPage(TextPage{
        .header = THREE_STRIKES_HEADER,
        .icon = 483,
        .content = THREE_STRIKES_CONTENT,
        .rightFooter = THREE_STRIKES_RIGHT_FOOTER,
        .showButton = true,
        .timeout = 5000,
        .center = true
    });

    setLed(LED_RED);
};

constexpr auto restartTraining = []() {
    TrainingGuard guard(trainingMutex);
    session.id = uuid();
    session.segmentFailureCounts.clear();
    session.segmentIdx = 0;
    session.hasSeenSessionDetails = false;
    process_done(false);
};

constexpr auto retrySegment = []() {
    process_done(false);
};

#endif  // PROVISION

#endif  // ACTIONS_HPP
