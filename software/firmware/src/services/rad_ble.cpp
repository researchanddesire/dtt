#include "rad_ble.h"

#if DTT_ENABLE_RAD_BLE

#include <Preferences.h>
#include <WiFi.h>
#include <esp_ota_ops.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>

#include <atomic>
#include <mutex>

#include "FirmwareProvenance.h"
#include "FirmwareProvenanceResponse.h"
#include "constants/Version.h"
#include "input.h"
#include "services/blePairing.h"
#include "services/board.hpp"
#include "services/chargerWatch.h"
#include "services/leds.h"
#include "services/rad_ble_events.h"
#include "services/wifi_service.h"
#include "state/events.hpp"
#include "state/state.h"
#include "utils/advertisingKeeper.h"
#include "utils/update.hpp"
#include "wifiSettings.h"

#ifndef PROVISION
#include <LiveAdjust.h>
#include <TrainingFeed.h>
#include <esp_heap_caps.h>

#include "pages/play/page.h"
#include "services/vibrator.h"
#endif

#ifndef FIRMWARE_BUILD_SHA
#define FIRMWARE_BUILD_SHA "unknown"
#endif

#ifndef FIRMWARE_TRACK
#define FIRMWARE_TRACK "development"
#endif

#ifndef DTT_RADBLE_QUEUE_DEPTH
#define DTT_RADBLE_QUEUE_DEPTH 0  // library default
#endif
#ifndef DTT_RADBLE_TASK_STACK_BYTES
#define DTT_RADBLE_TASK_STACK_BYTES 0  // library default
#endif

#if !RADBLE_HAS_PAIRING
#error "The DTT needs a RadBLE release with Security::Paired"
#endif

// Development builds keep the bench surface: the virtual button and state
// events, the diagnostic reward and punishment pulses, calibration and update
// channel writes and Wi-Fi control. Release builds expose only what a
// trainer's controller app uses.
#ifdef VERSIONDEV
#define DTT_RAD_BLE_BENCH_SURFACE 1
#else
#define DTT_RAD_BLE_BENCH_SURFACE 0
#endif

namespace {

constexpr bool sameText(const char* left, const char* right) {
    return *left == *right && (*left == '\0' || sameText(left + 1, right + 1));
}

// Every link of a release build must pair (passkey entry, LE Secure
// Connections, bonding) before it reads or changes anything beyond the
// public Bluetooth fields. Only development builds stay open, and
// pre_build_script.py keeps their flags out of release builds.
constexpr radble::Security kRadBleSecurity =
    DTT_RAD_BLE_REQUIRES_PAIRING ? radble::Security::Paired
                                 : radble::Security::Open;
static_assert(kRadBleSecurity == radble::Security::Paired ||
                  sameText(FIRMWARE_TRACK, "development"),
              "Release firmware cannot enable Bluetooth without pairing");
static_assert(!DTT_RAD_BLE_BENCH_SURFACE ||
                  sameText(FIRMWARE_TRACK, "development"),
              "Only development firmware keeps the Bluetooth bench surface");
static_assert(DTT_RADBLE_TASK_STACK_BYTES == 0 ||
                  (DTT_RADBLE_TASK_STACK_BYTES >= 8192 &&
                   DTT_RADBLE_TASK_STACK_BYTES <= 12288),
              "RadBLE task stack must stay between 8 and 12 KiB");
static_assert(DTT_RADBLE_QUEUE_DEPTH == 0 ||
                  (DTT_RADBLE_QUEUE_DEPTH >= 4 && DTT_RADBLE_QUEUE_DEPTH <= 16),
              "RadBLE queue depth must stay between 4 and 16");

// Direct OTA installs only signed releases for this hardware variant and, on
// a release build, its own track: staging firmware cannot be moved to the
// production key over Bluetooth, nor the reverse. Development builds accept
// either track.
constexpr const char* kOtaTrack = sameText(FIRMWARE_TRACK, "main")      ? "main"
                                  : sameText(FIRMWARE_TRACK, "staging") ? "staging"
                                                                        : nullptr;

constexpr uint16_t R = radble::RESOURCE_READABLE |
                       radble::RESOURCE_AVAILABLE;
constexpr uint16_t RW = R | radble::RESOURCE_WRITABLE |
                        radble::RESOURCE_LEASE_REQUIRED;
constexpr uint16_t RWS = RW | radble::RESOURCE_SAFETY_CRITICAL;
constexpr uint16_t RS = R | radble::RESOURCE_STREAMABLE;
constexpr uint16_t RP = R | radble::RESOURCE_PERSISTENT;
constexpr uint16_t RWP = RW | radble::RESOURCE_PERSISTENT;
// Persistent settings only the bench may change.
constexpr uint16_t BENCH_RWP = DTT_RAD_BLE_BENCH_SURFACE ? RWP : RP;

const radble::Resource RESOURCES[] = {
    {"essential", "essential.live", "essential", "object", "", RS,
     "{\"characteristic\":\"2010\",\"changeDriven\":true,\"maxRateHz\":4}"},
    {"device_name", "device.name", "setting", "string", "", RWP,
     "{\"maxBytes\":24,\"emptyResets\":true}"},
    {"firmware_provenance", "device.firmwareProvenance", "setting", "object",
     "", R, ""},
#if DTT_RAD_BLE_BENCH_SURFACE
    {"main", "button.main", "button", "bool", "", RS,
     "{\"events\":[\"click\",\"double\",\"long\",\"multiple\"]}"},
#else
    {"main", "button.main", "button", "bool", "", RS, ""},
#endif
    {"distance", "analog.distance", "analog", "float", "cm", RS,
     "{\"min\":0}"},
    {"distance_voltage", "analog.distanceVoltage", "analog", "float", "V",
     RS, ""},
    {"distance_raw", "analog.distanceRaw", "analog", "int", "raw", RS, ""},
    {"battery_raw", "analog.batteryRaw", "analog", "int", "raw", RS, ""},
    {"battery", "power.batteryVoltage", "power", "float", "V", RS, ""},
    {"battery_percent", "power.batteryPercent", "power", "int", "percent", RS,
     "{\"min\":0,\"max\":100}"},
    {"charging", "power.charging", "power", "bool", "", RS, ""},
    {"health", "connectivity.health", "connectivity", "bool", "", R, ""},
    {"voltage_slope", "setting.voltageCalibrationInverseSlope", "setting",
     "float", "adc/V", BENCH_RWP, "{\"min\":100,\"max\":2000}"},
    {"voltage_offset", "setting.voltageCalibrationOffset", "setting",
     "float", "V", BENCH_RWP, "{\"min\":-1,\"max\":1}"},
#ifndef PROVISION
    {"settings_fetch", "connectivity.settings", "connectivity", "object", "", R,
     "{\"diagnosticOnly\":true,\"schema\":2}"},
    {"position", "motion.position", "motion", "float", "cm", RS, ""},
    {"speed", "motion.speed", "motion", "float", "cm/s", RS, ""},
    {"rpm", "motion.rpm", "motion", "float", "rpm", RS, ""},
    {"position_state", "motion.positionState", "motion", "int", "enum", RS,
     ""},
    {"training_state", "motion.trainingState", "motion", "int", "enum", RS,
     ""},
    {"strokes", "motion.strokeCount", "motion", "int", "strokes", RS,
     ""},
    {"progress", "motion.progress", "motion", "float", "ratio", RS,
     "{\"min\":0,\"max\":1}"},
    {"grade", "motion.grade", "motion", "int", "percent", RS,
     "{\"min\":0,\"max\":100}"},
    {"distance_trained", "motion.distance", "motion", "float", "cm", RS,
     ""},
    {"current_value", "motion.currentValue", "motion", "int", "", RS,
     ""},
    {"target_value", "motion.target", "motion", "int", "", RS, ""},
    {"window_time", "motion.windowTime", "motion", "object", "ms", RS,
     ""},
    {"streak", "motion.streak", "motion", "object", "strokes", RS, ""},
    // The trainer has no encoder control. The encoder surface carries the
    // compact live feed, so it streams without changing the motion payload.
    {"live", "encoder.live", "encoder", "object", "", RS,
     "{\"maxBytes\":160}"},
    {"memory", "device.memory", "setting", "object", "", R,
     "{\"diagnosticOnly\":true}"},
    {"session", "session.current", "setting", "object", "", R, ""},
    {"hands_free", "session.handsFree", "setting", "bool", "", RW, ""},
    {"session_name", "session.name", "setting", "string", "", R, ""},
    {"session_segment", "session.segmentIndex", "setting", "int", "index", R,
     ""},
    {"calibration_min", "session.calibrationMin", "setting", "float", "cm", R,
     ""},
    {"calibration_max", "session.calibrationMax", "setting", "float", "cm", R,
     ""},
    {"session_apply", "session.definition", "setting", "object", "", RWP,
     "{\"operation\":\"session.apply\",\"maxSegmentsPerRequest\":8,"
     "\"controllerMaxLength\":32}"},
    {"controller", "device.controller", "setting", "object", "", RW,
     "{\"operation\":\"controller.claim\",\"maxLength\":32}"},
    {"segment_live", "segment.live", "setting", "object", "", RW,
     "{\"operation\":\"segment.adjust\",\"fields\":[\"targetWindow\","
     "\"trainingSpeed\"]}"},
#endif
    // The full trainer ID is never readable over Bluetooth; the short ID
    // identifies the trainer to a person.
    {"trainer_short_id", "device.trainerShortId", "setting", "string", "", RP,
     ""},
    {"serial_number", "device.serialNumber", "setting", "int", "", RP, ""},
#ifdef PROVISION
    {"factory_identity", "factory.identity", "setting", "object", "",
     RWS | radble::RESOURCE_PERSISTENT,
     "{\"operation\":\"factory.identity.write\"}"},
#endif
    {"update_channel", "device.alphaChannel", "setting", "bool", "",
     BENCH_RWP, ""},
    {"led", "indicator.status", "indicator", "object", "hsv", RW, ""},
#ifndef PROVISION
#if DTT_RAD_BLE_BENCH_SURFACE
    {"reward", "haptic.reward", "haptic", "int", "percent", RWS,
     "{\"min\":0,\"max\":100,\"maxDurationMs\":2000}"},
    {"punishment", "haptic.punishment", "haptic", "bool", "", RWS,
     "{\"maxDurationMs\":250}"},
#endif
    {"recalibrate", "target.recalibrate", "target", "event", "", RW, ""},
    {"restart", "target.restartTraining", "target", "event", "", RW, ""},
    {"preflight", "target.preflight", "target", "event", "", RW, ""},
    {"pairing", "target.pairing", "target", "event", "", RW, ""},
    {"wifi_setup", "target.wifi", "target", "event", "", RW, ""},
    {"target_calibration_min", "target.calibrationMin", "target", "event", "", RW,
     ""},
    {"target_calibration_max", "target.calibrationMax", "target", "event", "", RW,
     ""},
    {"session_details", "target.sessionDetails", "target", "event", "", RW,
     ""},
    {"play", "target.play", "target", "event", "", RW, ""},
    {"end_segment", "target.endSegment", "target", "event", "", RW, ""},
#ifdef BYPASS_PLAY
    {"target_grade", "target.grade", "target", "event", "", RW, ""},
#endif
    {"retry", "target.retry", "target", "event", "", RW, ""},
    {"final", "target.final", "target", "event", "", RW, ""},
#endif
    {"update", "target.update", "target", "event", "", RW, ""},
#ifdef PROVISION
    {"provisioning", "target.provisioning", "target", "event", "", RW, ""},
#endif
#if DTT_RAD_BLE_BENCH_SURFACE
    {"event_timeout", "event.timeout", "event", "event", "", RW, ""},
    {"event_done", "event.done", "event", "event", "", RW, ""},
    {"event_fail", "event.fail", "event", "event", "", RW, ""},
    {"event_preflight", "event.preflightDone", "event", "event", "", RW,
     ""},
#ifndef PROVISION
    {"event_segment_failed", "event.segmentFailed", "event", "event", "", RW,
     ""},
    {"event_three_strikes", "event.threeStrikes", "event", "event", "", RW,
     ""},
    {"event_recalibrate", "event.recalibrate", "event", "event", "", RW,
     ""},
#endif
#endif
    {"wifi", "connectivity.wifi", "connectivity", "object", "", RS, ""},
};

String stateName() {
    String state = "starting";
    if (stateMachine != nullptr)
        stateMachine->visit_current_states(
            [&state](auto current) { state = current.c_str(); });
    return state;
}

struct PowerTelemetry {
    bool valid = false;
    uint32_t updatedAt = 0;
    int raw = 0;
    float voltage = 0.0f;
    int percent = 0;
    bool charging = false;
};

PowerTelemetry powerTelemetry;

void refreshPowerTelemetry(bool force = false) {
    const uint32_t now = millis();
    if (!force && powerTelemetry.valid &&
        now - powerTelemetry.updatedAt < 1000U)
        return;
    powerTelemetry.raw = readAdc(BATTERY_SENSE_INPUT);
    powerTelemetry.voltage = getBatteryVoltage();
    powerTelemetry.percent = constrain(
        static_cast<int>((powerTelemetry.voltage - 3.3f) * 111.11f), 0, 100);
    powerTelemetry.charging = checkIfCharging();
    powerTelemetry.updatedAt = millis();
    powerTelemetry.valid = true;
}

void loadVoltageCalibration() {
    Preferences preferences;
    if (!preferences.begin("radble-dtt", true)) return;
    global_voltageCalibrationInverseSlope = preferences.getFloat(
        "voltageSlope", global_voltageCalibrationInverseSlope);
    global_voltageCalibrationOffset = preferences.getFloat(
        "voltageOffset", global_voltageCalibrationOffset);
    preferences.end();
}

radble::Result calibrationValue(const String &path) {
    JsonDocument document;
    document["path"] = path;
    if (path == "setting.voltageCalibrationInverseSlope")
        document["value"] = global_voltageCalibrationInverseSlope;
    else if (path == "setting.voltageCalibrationOffset")
        document["value"] = global_voltageCalibrationOffset;
    else
        return radble::Result::failure("unknown_path", "Unknown calibration setting");
    String output;
    serializeJson(document, output);
    return radble::Result::success(output);
}

#ifndef PROVISION
radble::Result settingsFetchDiagnostic(JsonObjectConst args) {
    const auto requested = args["view"];
    SettingsFetchView view;
    if ((!requested.isNull() &&
         (!requested.is<const char *>() ||
          requested.as<JsonString>().size() != std::strlen(requested.as<const char *>()))) ||
        !parseSettingsFetchView(requested | "summary", view))
        return radble::Result::failure("invalid_value", "Unknown settings diagnostic view");
    JsonDocument document;
    document["path"] = "connectivity.settings";
    writeSettingsFetchStatus(document.as<JsonObject>(), getSettingsFetchStatus(), view);
    String output;
    serializeJson(document, output);
    return radble::Result::success(output);
}

radble::Result sessionDefinition(size_t index) {
    if (index >= session.segments.size())
        return radble::Result::failure("invalid_value", "Segment index is out of range");
    const Segment &segment = session.segments[index];
    JsonDocument document;
    document["id"] = session.id;
    document["name"] = session.name;
    document["segmentCount"] = session.segments.size();
    document["index"] = index;
    JsonObject item = document["segment"].to<JsonObject>();
    item["id"] = segment.id;
    item["idx"] = segment.idx;
    item["name"] = segment.name;
    item["type"] = static_cast<int>(segment.type);
    item["target"] = segment.params.target;
    item["start"] = segment.params.startPosition;
    item["end"] = segment.params.endPosition;
    item["speed"] = segment.params.trainingSpeed;
    item["window"] = segment.params.targetWindow;
    String output;
    serializeJson(document, output);
    return radble::Result::success(output);
}

// The segment the live feed describes, bound when it starts training.
// Guarded by trainingMutex.
struct FeedSegment {
    uint16_t index = 0;
    float tipCm = 0.0f;
    float deepCm = 0.0f;
};
FeedSegment feedSegment;

// Segment events wait here for the RadBLE worker. Null until the server runs.
std::atomic<QueueHandle_t> trainingEvents{nullptr};
constexpr UBaseType_t TRAINING_EVENT_QUEUE_LENGTH = 4;

// Compact sample for the encoder surface. The caller holds trainingMutex.
String liveFeedJson() {
    TrainingFeedSample sample;
    sample.segment = session.segmentIdx;
    // A segment that was stopped before its end keeps stale readings, so the
    // feed describes a segment only while it runs and after it has ended.
    if (currentSegment != nullptr &&
        (trainingLifecycle.active() ||
         currentSegment->state == TrainingState::END)) {
        const SegmentBase& segment = *currentSegment;
        const float tipCm = feedSegment.tipCm;
        const float deepCm = feedSegment.deepCm;
        sample.available = true;
        sample.segment = feedSegment.index;
        sample.depth =
            trainingFeedScale(segment.currentPosition, tipCm, deepCm);
        sample.positionState = static_cast<int>(segment.positionState);
        sample.trainingState = static_cast<int>(segment.state);
        sample.strokes = segment.statistics.strokes > 0
                             ? static_cast<uint32_t>(segment.statistics.strokes)
                             : 0U;
        sample.progress = segment.getTrainingProgress();
        sample.grade = segment.grade();
        // Freeform compares rpm with its target and has no positional window.
        if (segment.type != TrainingType::FREEFORM) {
            sample.windowStart =
                trainingFeedScale(segment.startWindow, tipCm, deepCm);
            sample.windowEnd =
                trainingFeedScale(segment.endWindow, tipCm, deepCm);
        }
    }
    char json[TRAINING_FEED_SAMPLE_MAX_BYTES + 1];
    if (writeTrainingFeedSample(sample, json, sizeof(json)) == 0) return "{}";
    return json;
}

void queueTrainingEvent(const TrainingFeedEvent& event) {
    const QueueHandle_t queue = trainingEvents.load();
    if (queue != nullptr) xQueueSend(queue, &event, 0);
}

// Publishes queued segment events. Runs on the RadBLE worker, the task that
// publishes the library's own state and lease events.
void publishTrainingEvents() {
    const QueueHandle_t queue = trainingEvents.load();
    if (queue == nullptr) return;
    // A notification carries whatever the event characteristic holds when the
    // host task sends it, and the worker publishes its own events around
    // snapshot calls. Keep each segment event a few milliseconds from its
    // neighbours so neither replaces the other.
    const TickType_t spacing = pdMS_TO_TICKS(5) > 0 ? pdMS_TO_TICKS(5) : 1;
    TrainingFeedEvent event;
    char json[TRAINING_FEED_EVENT_MAX_BYTES + 1];
    while (xQueueReceive(queue, &event, 0) == pdTRUE) {
        if (writeTrainingFeedEvent(event, json, sizeof(json)) == 0) continue;
        vTaskDelay(spacing);
        radBleServer.publishEvent(json);
        vTaskDelay(spacing);
    }
}
#endif

volatile uint32_t pulseGeneration[2] = {0, 0};

void requestNetworkOtaTask(void*) {
    vTaskDelay(pdMS_TO_TICKS(500));
    if (stateMachine == nullptr ||
        !stateMachine->process_event(force_update{}))
        Serial.println("[RAD BLE][DTT] network OTA state rejected");
    vTaskDelete(nullptr);
}

#if DTT_RAD_BLE_BENCH_SURFACE
struct PulseRequest {
    uint8_t output;
    uint16_t durationMs;
    uint32_t generation;
};

void pulseTask(void* parameter) {
    const PulseRequest request = *static_cast<PulseRequest*>(parameter);
    delete static_cast<PulseRequest*>(parameter);
    vTaskDelay(pdMS_TO_TICKS(request.durationMs));
    if (request.generation != pulseGeneration[request.output]) {
        vTaskDelete(nullptr);
        return;
    }
    if (request.output == 0)
        ledcWrite(0, 0);
    else
        digitalWrite(PUNISHMENT_OUTPUT, LOW);
    Serial.printf("[RAD BLE][DTT] diagnostic output %u off\n", request.output);
    vTaskDelete(nullptr);
}

radble::Result startPulse(uint8_t output, int value, int durationMs) {
    const String state = stateName();
    if (state.startsWith("play"))
        return radble::Result::failure(
            "invalid_state", "Diagnostic outputs are disabled during training");
    durationMs = constrain(durationMs, 1, output == 0 ? 2000 : 250);
    const uint32_t generation = ++pulseGeneration[output];
    if (output == 0)
        ledcWrite(0, map(constrain(value, 0, 100), 0, 100, 0, 255));
    else
        digitalWrite(PUNISHMENT_OUTPUT, value ? HIGH : LOW);
    auto* pulse =
        new PulseRequest{output, static_cast<uint16_t>(durationMs), generation};
    if (xTaskCreate(pulseTask, "rad-ble-pulse", 2048, pulse, 1, nullptr) !=
        pdPASS) {
        delete pulse;
        if (output == 0) ledcWrite(0, 0);
        else digitalWrite(PUNISHMENT_OUTPUT, LOW);
        return radble::Result::failure("busy", "Could not schedule output timeout");
    }
    return radble::Result::success(
        "{\"durationMs\":" + String(durationMs) + "}");
}
#endif

#ifndef PROVISION
// A controller app's name, as shown on the trainer: 1 to 32 characters.
bool readControllerName(JsonVariantConst value, String &name) {
    if (!value.is<const char*>()) return false;
    name = value.as<const char*>();
    name.trim();
    if (name.length() == 0 || name.length() > 32) return false;
    for (size_t i = 0; i < name.length(); ++i)
        if (name[i] == '"' || name[i] == '\\' ||
            static_cast<unsigned char>(name[i]) < 0x20)
            return false;
    return true;
}

// Changes the playing segment's block width or speed. Its deep end (max
// depth) stays where the segment started. Fields left out keep their
// current value; the reply holds the values now in use.
radble::Result adjustPlayingSegment(JsonObjectConst args) {
    if (!args["endPosition"].isNull())
        return radble::Result::failure(
            "unsupported", "Max depth can't be changed while playing");
    static const char* const FIELDS[] = {"targetWindow", "trainingSpeed"};
    for (const char* field : FIELDS)
        if (!args[field].isNull() && !args[field].is<float>())
            return radble::Result::failure("invalid_value",
                                           "Segment values must be numbers");
    TrainingGuard guard(trainingMutex);
    if (!trainingLifecycle.active() || !currentSegment ||
        currentSegment->state != TrainingState::TRAINING)
        return radble::Result::failure("invalid_state",
                                       "No segment is playing");
    SegmentBase& segment = *currentSegment;
    if (segment.type == TrainingType::ENDURANCE)
        return radble::Result::failure(
            "unsupported", "Endurance segments can't be changed while playing");
    const LiveAdjustValues requested{
        segment.params.endPosition,
        args["targetWindow"] | segment.params.targetWindow,
        args["trainingSpeed"] | segment.params.trainingSpeed};
    if (!liveAdjustFinite(requested))
        return radble::Result::failure("invalid_value",
                                       "Segment values must be finite");
    // The deep end is held where it is, so a wider block can only take the
    // room between it and the tip.
    const LiveAdjustValues applied = clampLiveAdjust(
        requested, {segment.params.startPosition, segment.params.endPosition,
                    MINIMUM_STROKE_LENGTH_CM});
    segment.adjust(applied.endPosition, applied.targetWindow,
                   applied.trainingSpeed);
    JsonDocument document;
    document["targetWindow"] = segment.params.targetWindow;
    document["trainingSpeed"] = segment.params.trainingSpeed;
    String output;
    serializeJson(document, output);
    Serial.printf("[RAD BLE][DTT] segment adjusted %s\n", output.c_str());
    return radble::Result::success(output);
}
#endif

radble::Result handleCommand(JsonObjectConst request, void*) {
    if (stateMachine == nullptr)
        return radble::Result::failure("not_ready", "DTT is still starting");
    const String operation = request["op"] | "";
    const String path = request["path"] | "";
    const JsonObjectConst args = request["args"].as<JsonObjectConst>();

    if (operation == "ota.start" && String(args["transport"] | "") == "wifi") {
        if (WiFi.status() != WL_CONNECTED)
            return radble::Result::failure("network_failed", "Wi-Fi is disconnected");
        const String state = stateName();
#ifdef PROVISION
        const bool canUpdate = state == "init" || state == "provisioning.done";
#else
        const bool canUpdate = state == "init.idle" ||
                               state == "play.preflight" ||
                               state == "play.loadSettings" ||
                               state.startsWith("play.details");
#endif
        if (!canUpdate)
            return radble::Result::failure(
                "invalid_state", "Enter a safe idle page before network OTA");
        if (xTaskCreate(requestNetworkOtaTask, "rad-net-ota", 4096, nullptr, 1,
                        nullptr) != pdPASS)
            return radble::Result::failure("busy", "Could not schedule network OTA");
        return radble::Result::success(R"({"transport":"wifi","requested":true})");
    }

    if (operation == "sensor.read" || operation == "setting.read") {
        if (path == "device.firmwareProvenance") {
            const auto snapshot = firmware::provenance::runningSnapshot(
                FIRMWARE_TRACK, "dtt", VERSION, FIRMWARE_BUILD_SHA);
            const auto reply = firmware::provenance::response(snapshot, args);
            return reply.ok ? radble::Result::success(reply.json.c_str())
                            : radble::Result::failure(reply.code, reply.message);
        }
#ifndef PROVISION
        if (path == "connectivity.settings")
            return settingsFetchDiagnostic(args);
#endif
#ifndef PROVISION
        // As in snapshot(): no hardware reading with the training lock held.
        const bool hardwareOnly = path == "button.main" ||
                                  path.startsWith("analog.") ||
                                  path.startsWith("power.");
        std::unique_lock<ESP32RecursiveMutex> guard(trainingMutex,
                                                    std::defer_lock);
        if (!hardwareOnly) guard.lock();
#endif
        JsonDocument document;
        document["path"] = path;
        if (path == "button.main")
            document["value"] = digitalRead(BUTTON_IN) == LOW;
        else if (path == "analog.distance") document["value"] = getDistance(5);
        else if (path == "analog.distanceVoltage")
            document["value"] = getAnalogVoltage(SENSOR_INPUT, 5);
        else if (path == "analog.distanceRaw")
            document["value"] = readAdc(SENSOR_INPUT);
        else if (path == "analog.batteryRaw" ||
                 path == "power.batteryVoltage" ||
                 path == "power.batteryPercent" ||
                 path == "power.charging") {
            refreshPowerTelemetry();
            if (path == "analog.batteryRaw")
                document["value"] = powerTelemetry.raw;
            else if (path == "power.batteryVoltage")
                document["value"] = powerTelemetry.voltage;
            else if (path == "power.batteryPercent")
                document["value"] = powerTelemetry.percent;
            else
                document["value"] = powerTelemetry.charging;
        } else if (path == "connectivity.health")
            document["value"] = healthCheckPassed;
        else if (path == "connectivity.wifi") {
            const bool connected = WiFi.status() == WL_CONNECTED;
            document["connected"] = connected;
            if (connected) {
                document["rssi"] = WiFi.RSSI();
                document["ip"] = WiFi.localIP().toString();
            }
        }
        else if (path == "setting.voltageCalibrationInverseSlope" ||
                 path == "setting.voltageCalibrationOffset")
            return calibrationValue(path);
#ifndef PROVISION
        else if (path == "motion.position")
            document["value"] = currentSegment ? currentSegment->currentPosition : 0;
        else if (path == "motion.speed")
            document["value"] = currentSegment ? currentSegment->currentSpeed : 0;
        else if (path == "motion.rpm")
            document["value"] = currentSegment ? currentSegment->currentRpm : 0;
        else if (path == "motion.positionState")
            document["value"] = currentSegment
                                    ? static_cast<int>(currentSegment->positionState)
                                    : 0;
        else if (path == "motion.trainingState")
            document["value"] = currentSegment
                                    ? static_cast<int>(currentSegment->state)
                                    : 0;
        else if (path == "motion.strokeCount")
            document["value"] = currentSegment ? currentSegment->statistics.strokes : 0;
        else if (path == "motion.progress")
            document["value"] = currentSegment ? currentSegment->getTrainingProgress() : 0.0f;
        else if (path == "motion.grade")
            document["value"] = currentSegment ? currentSegment->grade() : 0;
        else if (path == "motion.distance")
            document["value"] = currentSegment ? currentSegment->statistics.distance : 0.0f;
        else if (path == "motion.currentValue")
            document["value"] = currentSegment ? currentSegment->currentValue : 0;
        else if (path == "motion.target")
            document["value"] = currentSegment ? currentSegment->params.target : 0;
        else if (path == "motion.windowTime") {
            document["insideMs"] = currentSegment ? currentSegment->timeInsideWindow : 0;
            document["outsideMs"] = currentSegment ? currentSegment->timeOutsideWindow : 0;
        } else if (path == "motion.streak") {
            document["current"] = currentSegment ? currentSegment->currentStreak : 0;
            document["longest"] = currentSegment ? currentSegment->longestStreak : 0;
        }
        else if (path == "session.handsFree")
            document["value"] = session.handsFreeMode;
        else if (path == "session.current") {
            document["id"] = session.id;
            document["name"] = session.name;
            document["segmentIndex"] = session.segmentIdx;
            document["segmentCount"] = session.segmentCount;
            document["handsFree"] = session.handsFreeMode;
            document["calibrated"] = session.isCalibrated;
        } else if (path == "session.name")
            document["value"] = session.name;
        else if (path == "session.segmentIndex")
            document["value"] = session.segmentIdx;
        else if (path == "session.calibrationMin")
            document["value"] = session.calibratedMinPosition;
        else if (path == "session.calibrationMax")
            document["value"] = session.calibratedMaxPosition;
        else if (path == "session.definition")
            return sessionDefinition(args["index"] | session.segmentIdx);
        else if (path == "encoder.live")
            return radble::Result::success(liveFeedJson());
        else if (path == "device.controller") {
            if (controllerSessionActive())
                document["name"] = controllerSessionName();
            else
                document["name"] = nullptr;
        } else if (path == "device.memory") {
            // Internal RAM, where task stacks come from. A segment start needs
            // one block as large as the draw task's stack.
            constexpr uint32_t caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
            document["uptimeS"] = millis() / 1000;
            document["freeInternal"] = heap_caps_get_free_size(caps);
            document["largestInternal"] =
                heap_caps_get_largest_free_block(caps);
            document["minFreeInternal"] = heap_caps_get_minimum_free_size(caps);
            JsonObject failed = document["failedStarts"].to<JsonObject>();
            failed["count"] = trainingStartFailure.count;
            if (trainingStartFailure.count > 0) {
                failed["atS"] = trainingStartFailure.atMs / 1000;
                failed["step"] = trainingStartFailure.step;
                failed["freeInternal"] = trainingStartFailure.freeInternal;
                failed["largestInternal"] =
                    trainingStartFailure.largestInternal;
            }
        }
#endif
        else if (path == "device.trainerShortId")
            document["value"] = trainerIdShort;
        else if (path == "device.serialNumber")
            document["value"] = serialNumber;
        else if (path == "device.alphaChannel")
            document["value"] = isAlphaVersion;
        else return radble::Result::failure("unknown_path", "Unknown resource path");
        String output;
        serializeJson(document, output);
        return radble::Result::success(output);
    }

#if DTT_RAD_BLE_BENCH_SURFACE
    if (operation == "input.emit" || operation == "event.emit") {
        chargerWatch.pressed();
        bool handled = false;
        const String event = args["event"] | "click";
        if (path == "button.main") {
            if (event == "click")
                handled = stateMachine->process_event(button_pressed{});
            else if (event == "double")
                handled = stateMachine->process_event(button_double_pressed{});
            else if (event == "long")
                handled = stateMachine->process_event(button_long_pressed{});
            else if (event == "multiple")
                if (!args["count"].is<int>() || args["count"].as<int>() < 2 ||
                    args["count"].as<int>() > 20)
                    return radble::Result::failure(
                        "invalid_value", "Multiple-click count must be 2..20");
                else
                    handled = stateMachine->process_event(
                        button_multiple_pressed{.count =
                            static_cast<uint8_t>(args["count"].as<int>())});
            else
                return radble::Result::failure("invalid_value",
                                               "Unknown button event");
        } else if (operation == "event.emit" && path == "event.timeout")
            handled = stateMachine->process_event(timeout_expired{});
        else if (operation == "event.emit" && path == "event.done")
            handled = stateMachine->process_event(done{});
        else if (operation == "event.emit" && path == "event.fail")
            handled = stateMachine->process_event(fail{});
        else if (operation == "event.emit" && path == "event.preflightDone")
            handled = stateMachine->process_event(preflight_done{});
#ifndef PROVISION
        else if (operation == "event.emit" && path == "event.segmentFailed")
            handled = stateMachine->process_event(segment_failed{});
        else if (operation == "event.emit" && path == "event.threeStrikes")
            handled = stateMachine->process_event(three_strikes{});
        else if (operation == "event.emit" && path == "event.recalibrate")
            handled = stateMachine->process_event(recalibrate{});
#endif
        else
            return radble::Result::failure("unknown_path", "Unknown event path");
        if (!handled)
            return radble::Result::failure(
                "guard_rejected", "The current state rejected this event");
        Serial.printf("[RAD BLE][DTT] event %s %s\n", path.c_str(),
                      event.c_str());
        return radble::Result::success();
    }
#endif

    if (operation == "setting.write" && path == "session.handsFree") {
#ifndef PROVISION
        if (!args["value"].is<bool>())
            return radble::Result::failure("invalid_value",
                                           "A boolean hands-free value is required");
        session.handsFreeMode = args["value"] | false;
        Serial.printf("[RAD BLE][DTT] handsFree=%d\n", session.handsFreeMode);
        return radble::Result::success(
            session.handsFreeMode ? "{\"value\":true}" : "{\"value\":false}");
#else
        return radble::Result::failure("unsupported", "No session in provisioning firmware");
#endif
    }

#if DTT_RAD_BLE_BENCH_SURFACE
    if (operation == "setting.write" && path == "device.alphaChannel") {
        if (!args["value"].is<bool>())
            return radble::Result::failure("invalid_value",
                                           "A boolean update channel is required");
        const bool requested = args["value"] | false;
        if (requested != isAlphaVersion) toggleIsAlpha();
        return radble::Result::success(
            isAlphaVersion ? "{\"value\":true}" : "{\"value\":false}");
    }

    if ((operation == "setting.write" || operation == "setting.reset") &&
        (path == "setting.voltageCalibrationInverseSlope" ||
         path == "setting.voltageCalibrationOffset")) {
        const bool slope = path.endsWith("InverseSlope");
        const float defaultValue = slope ? 630.0f : 0.15f;
        if (operation == "setting.write" && !args["value"].is<float>())
            return radble::Result::failure("invalid_value", "A numeric calibration value is required");
        const float value = operation == "setting.reset"
                                ? defaultValue
                                : args["value"].as<float>();
        if ((slope && (value < 100.0f || value > 2000.0f)) ||
            (!slope && (value < -1.0f || value > 1.0f)))
            return radble::Result::failure("invalid_value", "Calibration value is out of range");
        Preferences preferences;
        if (!preferences.begin("radble-dtt", false))
            return radble::Result::failure("storage_failed", "Could not open calibration storage");
        const size_t stored = slope ? preferences.putFloat("voltageSlope", value)
                                    : preferences.putFloat("voltageOffset", value);
        preferences.end();
        if (stored != sizeof(float))
            return radble::Result::failure("storage_failed", "Could not store calibration value");
        if (slope)
            global_voltageCalibrationInverseSlope = value;
        else
            global_voltageCalibrationOffset = value;
        powerTelemetry.valid = false;
        return calibrationValue(path);
    }
#endif

#ifndef PROVISION
    if (operation == "session.apply" && path == "session.definition") {
        chargerWatch.pressed();
        if (!args["session"].is<JsonObjectConst>())
            return radble::Result::failure("invalid_value", "A complete session object is required");
        // An app that runs the trainer itself names itself here. Its session
        // isn't saved, and the trainer shows only that name for it.
        String controller;
        if (!args["controller"].isNull() &&
            !readControllerName(args["controller"], controller))
            return radble::Result::failure("invalid_value",
                                           "controller must be 1 to 32 characters");
        JsonDocument replacement;
        replacement.set(args["session"]);
        String applyError = "Stop active training before replacing the session";
        bool applied = false;
        // process_event serializes the state check and mutation with countdown
        // and training transitions. Checking currentSegment here would race.
        const bool accepted =
            stateMachine != nullptr &&
            stateMachine->process_event(session_replace_requested{
                [&]() {
                    return applySessionDocument(replacement, applyError,
                                                controller);
                },
                applied});
        if (!accepted)
            return radble::Result::failure("invalid_state", applyError.c_str());
        if (!applied)
            return radble::Result::failure("invalid_value", applyError.c_str());
        Serial.printf("[RAD BLE][DTT] session replaced (%u segments)\n",
                      static_cast<unsigned>(session.segments.size()));
        return radble::Result::success(
            "{\"segmentCount\":" + String(session.segments.size()) + "}");
    }

    if (operation == "segment.adjust" && path == "segment.live")
        return adjustPlayingSegment(args);
    if (operation == "controller.claim" && path == "device.controller") {
        String name;
        if (!readControllerName(args["name"], name))
            return radble::Result::failure("invalid_value",
                                           "name must be 1 to 32 characters");
        claimController(name);
        // Show it on the details screens straight away.
        if (stateMachine != nullptr) stateMachine->process_event(controller_changed{});
        return radble::Result::success("{\"name\":\"" + name + "\"}");
    }
#else
    if (operation == "factory.identity.write" && path == "factory.identity") {
        if (!args["trainerId"].is<const char *>() ||
            !args["serialNumber"].is<int>())
            return radble::Result::failure("invalid_value", "trainerId and serialNumber are required");
        const String requestedId = args["trainerId"].as<String>();
        const int requestedSerial = args["serialNumber"].as<int>();
        if (requestedId.length() < 6 || requestedId.length() > 99 ||
            requestedSerial < 0)
            return radble::Result::failure("invalid_value", "Factory identity is out of range");
        saveToEEPROM(requestedId, requestedSerial);
        return radble::Result::success(
            "{\"trainerId\":\"" + trainerId + "\",\"serialNumber\":" +
            String(serialNumber) + "}");
    }
#endif

    if (operation == "target.set") {
        chargerWatch.pressed();
        bool handled = false;
#ifndef PROVISION
        if (path == "target.recalibrate")
            handled = stateMachine->process_event(recalibrate{});
        else if (path == "target.restartTraining")
            handled = stateMachine->process_event(restart_training{});
        else if (path == "target.preflight")
            handled = stateName() == "init.idle" &&
                      stateMachine->process_event(button_pressed{});
        else if (path == "target.pairing")
            handled = stateName() == "init.idle" &&
                      stateMachine->process_event(request_pairing{});
        else if (path == "target.wifi")
            handled = stateName() == "init.idle" &&
                      stateMachine->process_event(button_long_pressed{});
        else if (path == "target.calibrationMin")
            handled = stateMachine->process_event(recalibrate{});
        else if (path == "target.calibrationMax")
            handled = stateName() == "play.calibration.min" &&
                      stateMachine->process_event(button_pressed{});
        else if (path == "target.sessionDetails")
            handled = stateName() == "play.ready" &&
                      stateMachine->process_event(done{});
        else if (path == "target.play")
            handled = stateName().startsWith("play.details") &&
                      stateMachine->process_event(button_long_pressed{});
        else if (path == "target.endSegment")
            handled = stateName() == "play.idle" &&
                      stateMachine->process_event(end_segment{});
#ifdef BYPASS_PLAY
        else if (path == "target.grade")
            handled = stateName() == "play.idle" &&
                      stateMachine->process_event(button_long_pressed{});
#endif
        else if (path == "target.retry")
            handled = stateName() == "play.failed" &&
                      stateMachine->process_event(done{});
        else if (path == "target.final")
            handled = stateName() == "play.grade" &&
                      stateMachine->process_event(done{});
        else
#endif
        if (path == "target.update")
            handled = stateMachine->process_event(force_update{});
#ifdef PROVISION
        else if (path == "target.provisioning")
            handled = stateMachine->process_event(preflight_done{});
#endif
        else return radble::Result::failure("unknown_path", "Unknown target path");
        if (!handled)
            return radble::Result::failure(
                "guard_rejected", "The current state rejected this target");
        Serial.printf("[RAD BLE][DTT] target %s\n", path.c_str());
        return radble::Result::success();
    }

    if (operation == "indicator.set") {
        if (path != "indicator.status")
            return radble::Result::failure("unknown_path", "Unknown indicator path");
        if ((!args["hue"].isNull() && !args["hue"].is<int>()) ||
            (!args["brightness"].isNull() && !args["brightness"].is<int>()) ||
            (!args["durationMs"].isNull() && !args["durationMs"].is<int>()))
            return radble::Result::failure("invalid_value",
                                           "Indicator values must be integers");
        const int hue = args["hue"] | 0;
        const int brightness = args["brightness"] | 255;
        const int fadeMs = args["durationMs"] | 0;
        if (hue < 0 || hue > 255 || brightness < 0 || brightness > 255 ||
            fadeMs < 0 || fadeMs > 2000)
            return radble::Result::failure("invalid_value",
                                           "Indicator value is out of range");
        setLed(hue, brightness, fadeMs);
        Serial.printf("[RAD BLE][DTT] indicator hue=%d brightness=%d\n", hue,
                      brightness);
        return radble::Result::success();
    }

#if !defined(PROVISION) && DTT_RAD_BLE_BENCH_SURFACE
    if (operation == "haptic.set" && path == "haptic.reward") {
        if (!args["value"].is<int>() ||
            (!args["durationMs"].isNull() && !args["durationMs"].is<int>()))
            return radble::Result::failure("invalid_value",
                                           "Reward value and duration must be integers");
        const int value = args["value"].as<int>();
        const int durationMs = args["durationMs"] | 250;
        if (value < 0 || value > 100 || durationMs < 1 || durationMs > 2000)
            return radble::Result::failure("invalid_value",
                                           "Reward pulse is out of range");
        return startPulse(0, value, durationMs);
    }
    if (operation == "haptic.set" && path == "haptic.punishment") {
        if ((!args["value"].is<bool>() && !args["value"].is<int>()) ||
            (!args["durationMs"].isNull() && !args["durationMs"].is<int>()))
            return radble::Result::failure(
                "invalid_value", "Punishment value and duration are invalid");
        const int value = args["value"] | 0;
        const int durationMs = args["durationMs"] | 100;
        if ((value != 0 && value != 1) || durationMs < 1 || durationMs > 250)
            return radble::Result::failure("invalid_value",
                                           "Punishment pulse is out of range");
        return startPulse(1, value, durationMs);
    }
#endif

    return radble::Result::failure("unsupported", "Operation is not supported");
}

String snapshot(radble::Surface surface, void*) {
#ifndef PROVISION
    // RadBLE reads State from its worker at least every 250 ms.
    if (surface == radble::Surface::State) {
        publishTrainingEvents();
        // Lease releases can come from the Bluetooth host task; the state
        // machine is driven from this one, as for commands.
        if (takeControllerReleaseNotice() && stateMachine != nullptr)
            stateMachine->process_event(controller_changed{});
    }
#endif
    const String currentState = stateName();
    // Hardware is read without the training lock, which both play loops take
    // on every pass: the ADC samples for tens of milliseconds, and the power
    // reading, new once a second, takes over 100.
    if (surface == radble::Surface::Essential) refreshPowerTelemetry();
#ifndef PROVISION
    const bool hardwareOnly = surface == radble::Surface::Button ||
                              surface == radble::Surface::Analog ||
                              surface == radble::Surface::Power;
    std::unique_lock<ESP32RecursiveMutex> guard(trainingMutex, std::defer_lock);
    if (!hardwareOnly) guard.lock();
#endif
    JsonDocument document;
    switch (surface) {
        case radble::Surface::State:
            document["state"] = currentState;
#ifndef PROVISION
            document["sessionId"] = session.id;
            document["segment"] = session.segmentIdx;
            document["segmentCount"] = session.segmentCount;
            document["training"] = trainingLifecycle.active();
#endif
            break;
        case radble::Surface::Essential:
            document["state"] = currentState;
            document["powered"] = true;
            document["batteryPercent"] = powerTelemetry.percent;
            document["charging"] = powerTelemetry.charging;
#ifndef PROVISION
            document["gameMode"] = trainingLifecycle.active();
            if (trainingLifecycle.active() && currentSegment) {
                document["positionCm"] = currentSegment->currentPosition;
                document["targetStartCm"] = currentSegment->startWindow;
                document["targetEndCm"] = currentSegment->endWindow;
                document["gradePercent"] = currentSegment->grade();
            } else {
                document["positionCm"] = nullptr;
                document["targetStartCm"] = nullptr;
                document["targetEndCm"] = nullptr;
                document["gradePercent"] = nullptr;
            }
#else
            document["gameMode"] = false;
            document["positionCm"] = nullptr;
            document["targetStartCm"] = nullptr;
            document["targetEndCm"] = nullptr;
            document["gradePercent"] = nullptr;
#endif
            break;
        case radble::Surface::Button:
            document["id"] = "main";
            document["pressed"] = digitalRead(BUTTON_IN) == LOW;
            break;
#ifndef PROVISION
        case radble::Surface::Encoder:
            return liveFeedJson();
#endif
        case radble::Surface::Analog:
            document["distanceCm"] = getDistance(1);
            document["distanceVoltage"] = getAnalogVoltage(SENSOR_INPUT, 1);
            document["distanceRaw"] = readAdc(SENSOR_INPUT);
            refreshPowerTelemetry();
            document["batteryRaw"] = powerTelemetry.raw;
            break;
        case radble::Surface::Power:
            refreshPowerTelemetry();
            document["raw"] = powerTelemetry.raw;
            document["voltage"] = powerTelemetry.voltage;
            document["percent"] = powerTelemetry.percent;
            document["charging"] = powerTelemetry.charging;
            break;
        case radble::Surface::Motion:
#ifndef PROVISION
            document["available"] = currentSegment != nullptr;
            if (currentSegment != nullptr) {
                document["position"] = currentSegment->currentPosition;
                document["speed"] = currentSegment->currentSpeed;
                document["rpm"] = currentSegment->currentRpm;
                document["positionState"] =
                    static_cast<int>(currentSegment->positionState);
                document["trainingState"] =
                    static_cast<int>(currentSegment->state);
                document["strokes"] = currentSegment->statistics.strokes;
                document["progress"] = currentSegment->getTrainingProgress();
                document["grade"] = currentSegment->grade();
                document["distanceCm"] = currentSegment->statistics.distance;
                document["currentValue"] = currentSegment->currentValue;
                document["target"] = currentSegment->params.target;
                document["insideMs"] = currentSegment->timeInsideWindow;
                document["outsideMs"] = currentSegment->timeOutsideWindow;
            }
#else
            document["available"] = false;
#endif
            break;
        case radble::Surface::Connectivity:
            document["wifi"] = WiFi.status() == WL_CONNECTED;
            document["rssi"] = WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : 0;
            document["ip"] = WiFi.localIP().toString();
            document["health"] = healthCheckPassed;
            break;
        case radble::Surface::Indicator:
            document["id"] = "led";
            document["available"] = true;
            break;
        case radble::Surface::Haptic:
            document["rewardAvailable"] = true;
            document["punishmentAvailable"] = true;
            document["diagnosticOnly"] = true;
            break;
        default:
            return "{}";
    }
    String output;
    serializeJson(document, output);
    return output;
}

radble::Result prepareOta(bool starting, const char*, void*) {
    if (!starting) return radble::Result::success();
    if (esp_ota_get_next_update_partition(nullptr) == nullptr)
        return radble::Result::failure(
            "unsupported_partition", "No inactive OTA application slot exists");
    const String state = stateName();
    if (state == "play.idle" || state == "play.begin")
        return radble::Result::failure(
            "invalid_state", "Stop the training session before direct OTA");
    if (!checkIfCharging() && getBatteryVoltage() < 3.5f)
        return radble::Result::failure(
            "preflight_failed", "Battery is too low for direct OTA");
    ++pulseGeneration[0];
    ++pulseGeneration[1];
    ledcWrite(0, 0);
    digitalWrite(PUNISHMENT_OUTPUT, LOW);
    Serial.println("[RAD BLE][DTT] direct OTA outputs disabled");
    return radble::Result::success();
}

void releaseDiagnosticOutputs(void*) {
#ifndef PROVISION
    // Whoever held control is gone: a controller app's session gives way.
    markControllerReleased();
#endif
    ++pulseGeneration[0];
    ++pulseGeneration[1];
    ledcWrite(0, 0);
    digitalWrite(PUNISHMENT_OUTPUT, LOW);
    setLedOff();
}

class ServerCallbacks final : public NimBLEServerCallbacks {
    void onConnect(NimBLEServer*, NimBLEConnInfo& connection) override {
        radBleServer.onConnect(connection.getConnHandle());
    }

    void onDisconnect(NimBLEServer* server, NimBLEConnInfo& connection,
                      int) override {
        radBleServer.onDisconnect(connection.getConnHandle());
        server->startAdvertising();
    }

    // Pairing: the library supplies a fresh code for every pairing, refuses
    // numeric comparison and checks that the link is authenticated.
    uint32_t onPassKeyDisplay() override {
        return radBleServer.onPassKeyDisplay();
    }

    void onConfirmPassKey(NimBLEConnInfo& connection, uint32_t pin) override {
        radBleServer.onConfirmPassKey(connection, pin);
    }

    void onAuthenticationComplete(NimBLEConnInfo& connection) override {
        radBleServer.onAuthenticationComplete(connection);
    }
};

#if DTT_RAD_BLE_REQUIRES_PAIRING
// Pairing callbacks run on the NimBLE host task; the pairing page draws.
void showPairingCode(uint32_t code, void*) { blePairingNoteCode(code); }
void pairingFinished(bool paired, void*) { blePairingNoteFinished(paired); }
void pairingWindowChanged(bool open, void*) { blePairingNoteWindow(open); }
#endif

ServerCallbacks serverCallbacks;

// Set once Bluetooth is up. Until then a silent radio is no fault.
std::atomic<bool> advertisingWanted{false};

}  // namespace

radble::Server radBleServer;

#ifndef PROVISION
void radBleSegmentStarted(const uint16_t segment, const int type,
                          const int target, const float tipCm,
                          const float deepCm) {
    {
        TrainingGuard guard(trainingMutex);
        feedSegment = {segment, tipCm, deepCm};
    }
    TrainingFeedEvent event;
    event.kind = TrainingFeedEvent::SegmentStarted;
    event.segment = segment;
    event.type = static_cast<uint8_t>(constrain(type, 0, 255));
    event.target = target > 0 ? static_cast<uint32_t>(target) : 0U;
    queueTrainingEvent(event);
}

void radBleSegmentCompleted(const uint16_t segment, const int grade,
                            const int passed, const int strikes) {
    TrainingFeedEvent event;
    event.kind = TrainingFeedEvent::SegmentCompleted;
    event.segment = segment;
    event.grade = static_cast<uint8_t>(constrain(grade, 0, 100));
    event.passed = static_cast<int8_t>(passed < 0 ? -1 : passed != 0);
    event.strikes = static_cast<uint8_t>(constrain(strikes, 0, 255));
    queueTrainingEvent(event);
}
#endif

bool initRadBle() {
    loadVoltageCalibration();
    refreshPowerTelemetry(true);
    static String deviceName = radble::loadDeviceName("DTT");
    NimBLEDevice::init(deviceName.c_str());
    NimBLEDevice::setMTU(512);
    auto* server = NimBLEDevice::createServer();
    server->setCallbacks(&serverCallbacks);
    radble::Config config = {
        .identity = {
            .deviceType = "DTT",
            .deviceName = "DTT",
            .serviceUuid = radble::DTT_SERVICE_UUID,
            .firmwareVersion = VERSION,
            .build = FIRMWARE_BUILD_SHA,
            .partitionLayout = "dtt-ota-16mb-v1",
        },
        // Outside development builds there is no Wi-Fi control (the
        // library gates it on CAP_CONNECTIVITY; Wi-Fi setup uses the
        // trainer's own portal) and no diagnostic outputs.
        .capabilities = radble::CAP_BUTTON | radble::CAP_POWER |
                        radble::CAP_ANALOG |
#ifndef PROVISION
                        radble::CAP_MOTION |
#if DTT_RAD_BLE_BENCH_SURFACE
                        radble::CAP_HAPTIC |
#endif
#endif
#if DTT_RAD_BLE_BENCH_SURFACE
                        radble::CAP_CONNECTIVITY |
#endif
                        radble::CAP_INDICATOR | radble::CAP_SENSOR_STREAM,
        .channels = radble::CHANNEL_SENSOR_STREAM | radble::CHANNEL_BUTTON |
                    radble::CHANNEL_POWER | radble::CHANNEL_ANALOG |
#ifndef PROVISION
                    radble::CHANNEL_MOTION |
#if DTT_RAD_BLE_BENCH_SURFACE
                    radble::CHANNEL_HAPTIC |
#endif
#endif
#if DTT_RAD_BLE_BENCH_SURFACE
                    radble::CHANNEL_CONNECTIVITY |
#endif
                    radble::CHANNEL_APPLICATION_OTA |
                    radble::CHANNEL_INDICATOR | radble::CHANNEL_BATTERY,
        .resources = RESOURCES,
        .resourceCount = sizeof(RESOURCES) / sizeof(RESOURCES[0]),
        .callbacks = {
            .commandHandler = handleCommand,
            .snapshotHandler = snapshot,
            .otaDataHandler = nullptr,
            .otaSafetyHandler = prepareOta,
            .leaseReleaseHandler = releaseDiagnosticOutputs,
            .streamSafetyHandler = nullptr,
            .readSnapshotHandler = nullptr,
            .otaVerifyHandler = nullptr,
            // Unpaired links are refused by the library before this point.
            .authorizeHandler = nullptr,
            // The trainer has no motor to stop when a lease runs out.
            .leaseStopHandler = nullptr,
        },
        .context = nullptr,
    };
    config.taskStackBytes = DTT_RADBLE_TASK_STACK_BYTES;
    config.queueDepth = DTT_RADBLE_QUEUE_DEPTH;
    config.otaVerification.hardwareVariant = DTT_HARDWARE_VARIANT;
    config.otaVerification.track = kOtaTrack;
    config.security = kRadBleSecurity;
#if DTT_RAD_BLE_REQUIRES_PAIRING
    config.pairing = {showPairingCode, pairingFinished, pairingWindowChanged};
#endif
    if (!radBleServer.begin(server, config)) return false;
#ifndef PROVISION
    trainingEvents = xQueueCreate(TRAINING_EVENT_QUEUE_LENGTH,
                                  sizeof(TrainingFeedEvent));
#endif
    auto* advertising = NimBLEDevice::getAdvertising();
    advertising->setName(deviceName.c_str());
    advertising->addServiceUUID(radBleServer.serviceUuid());
    advertising->enableScanResponse(true);
    const bool started = advertising->start();
    advertisingWanted = true;
    return started;
}

void serviceBleAdvertising() {
    static AdvertisingKeeper keeper;

    if (!advertisingWanted) return;
    auto* advertising = NimBLEDevice::getAdvertising();
    const bool alone = NimBLEDevice::getServer()->getConnectedCount() == 0;
    if (!keeper.due(alone, advertising->isAdvertising(), millis())) return;

    const bool started = advertising->start();
    Serial.println(started ? "[RAD BLE][DTT] advertising had stopped; started again"
                           : "[RAD BLE][DTT] advertising has stopped and did not start");
}

#endif
