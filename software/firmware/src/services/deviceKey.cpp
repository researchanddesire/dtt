#include "deviceKey.h"

#include <Preferences.h>
#include <WiFi.h>
#include <esp_ota_ops.h>

#include "constants/Version.h"
#include "eeprom_service.h"
#include "factoryId.h"
#include "wifiSettings.h"

namespace {

constexpr const char *TAG = "DEVICE_KEY";
constexpr const char *NVS_NAMESPACE = "dttIdentity";
constexpr const char *NVS_KEY = "key";

// The token is read by every task that posts to the dashboard; the key itself
// stays in NVS and is only in RAM while it is stored or turned into a token.
portMUX_TYPE tokenMux = portMUX_INITIALIZER_UNLOCKED;
char cachedToken[deviceKey::TOKEN_TEXT_LENGTH + 1] = {};
bool cachedTokenPresent = false;

void setCachedToken(const char *token) {
    portENTER_CRITICAL(&tokenMux);
    if (token == nullptr) {
        memset(cachedToken, 0, sizeof(cachedToken));
        cachedTokenPresent = false;
    } else {
        strncpy(cachedToken, token, deviceKey::TOKEN_TEXT_LENGTH);
        cachedToken[deviceKey::TOKEN_TEXT_LENGTH] = '\0';
        cachedTokenPresent = true;
    }
    portEXIT_CRITICAL(&tokenMux);
}

bool useKey(const uint8_t (&key)[deviceKey::KEY_BYTES]) {
    char token[deviceKey::TOKEN_TEXT_LENGTH + 1] = {};
    const bool derived = deviceKey::tokenFor(key, token);
    setCachedToken(derived ? token : nullptr);
    memset(token, 0, sizeof(token));
    return derived;
}

// "1234-5678-9ABC" for a board with a burned factory ID; anything else
// ("none", "foreign", "unreadable") is not sent.
bool isFactoryIdText(const char *text) {
    if (text == nullptr || strlen(text) != 14) return false;
    for (size_t index = 0; index < 14; ++index) {
        const char c = text[index];
        if (index == 4 || index == 9) {
            if (c != '-') return false;
        } else if (!isxdigit(static_cast<unsigned char>(c))) {
            return false;
        }
    }
    return true;
}

// A new image that is then rolled back must not leave the trainer bound to a
// key the older firmware cannot use, so a key is asked for only once the
// running image has been confirmed.
bool runningImageConfirmed() {
    const esp_partition_t *running = esp_ota_get_running_partition();
    if (running == nullptr) return false;
    esp_ota_img_states_t state = ESP_OTA_IMG_UNDEFINED;
    const esp_err_t result = esp_ota_get_state_partition(running, &state);
    return result == ESP_ERR_NOT_SUPPORTED ||
           (result == ESP_OK && state != ESP_OTA_IMG_PENDING_VERIFY);
}

void wipe(String &text) {
    if (text.length() > 0) memset(text.begin(), 0, text.length());
    text = "";
}

}  // namespace

const char *const RELINK_MESSAGE =
    "Press Re-link for this trainer in the dashboard, then Retry";

void loadDeviceKey() {
    uint8_t key[deviceKey::KEY_BYTES] = {};
    Preferences preferences;
    bool loaded = false;
    if (preferences.begin(NVS_NAMESPACE, false)) {
        loaded = preferences.isKey(NVS_KEY) &&
                 preferences.getBytesLength(NVS_KEY) == sizeof(key) &&
                 preferences.getBytes(NVS_KEY, key, sizeof(key)) == sizeof(key) &&
                 useKey(key);
        preferences.end();
    }
    memset(key, 0, sizeof(key));
    if (!loaded) setCachedToken(nullptr);
    ESP_LOGI(TAG, "device key %s", loaded ? "present" : "absent");
}

bool hasDeviceKey() {
    portENTER_CRITICAL(&tokenMux);
    const bool present = cachedTokenPresent;
    portEXIT_CRITICAL(&tokenMux);
    return present;
}

bool copyDeviceToken(char (&token)[deviceKey::TOKEN_TEXT_LENGTH + 1]) {
    portENTER_CRITICAL(&tokenMux);
    const bool present = cachedTokenPresent;
    memcpy(token, cachedToken, sizeof(token));
    portEXIT_CRITICAL(&tokenMux);
    if (!present) memset(token, 0, sizeof(token));
    return present;
}

bool storeDeviceKey(const uint8_t (&key)[deviceKey::KEY_BYTES]) {
    if (!deviceKey::isUsableKey(key)) return false;
    Preferences preferences;
    if (!preferences.begin(NVS_NAMESPACE, false)) {
        ESP_LOGE(TAG, "device key storage unavailable");
        return false;
    }
    const size_t written = preferences.putBytes(NVS_KEY, key, sizeof(key));
    uint8_t readBack[deviceKey::KEY_BYTES] = {};
    const size_t read = preferences.getBytes(NVS_KEY, readBack, sizeof(readBack));
    preferences.end();
    const bool saved = written == sizeof(key) && read == sizeof(readBack) &&
                       memcmp(readBack, key, sizeof(key)) == 0;
    memset(readBack, 0, sizeof(readBack));
    if (!saved) {
        ESP_LOGE(TAG, "device key could not be stored");
        return false;
    }
    if (!useKey(key)) return false;
    ESP_LOGI(TAG, "device key stored");
    return true;
}

void forgetDeviceKey() {
    setCachedToken(nullptr);
    Preferences preferences;
    if (preferences.begin(NVS_NAMESPACE, false)) {
        if (preferences.isKey(NVS_KEY)) preferences.remove(NVS_KEY);
        preferences.end();
    }
    ESP_LOGW(TAG, "device key forgotten");
}

DeviceKeyResult requestDeviceKey(const String &heldTrainerId) {
    DeviceKeyResult result;
    if (!runningImageConfirmed()) {
        ESP_LOGI(TAG, "running image not confirmed yet; no key requested");
        return result;
    }
    if (!heldTrainerId.isEmpty() && !deviceKey::isTrainerId(heldTrainerId.c_str())) {
        result.answer = deviceKey::KeyAnswer::Refused;
        return result;
    }

    JsonDocument request;
    request["macAddress"] = WiFi.macAddress();
    const char *factoryId = factoryIdText();
    if (isFactoryIdText(factoryId)) request["factoryId"] = factoryId;
    if (!heldTrainerId.isEmpty()) request["trainerId"] = heldTrainerId;
    request["version"] = VERSION;

    String payload;
    result.httpStatus = postJson("/device-key", request, &payload, 15000);

    JsonDocument answer;
    const bool parsed = !payload.isEmpty() && !deserializeJson(answer, payload);
    wipe(payload);
    result.answer = deviceKey::classifyKeyAnswer(
        result.httpStatus, parsed ? answer["code"].as<const char *>() : nullptr);
    ESP_LOGI(TAG, "device key request HTTP %d answer %u", result.httpStatus,
             static_cast<unsigned>(result.answer));
    if (result.answer != deviceKey::KeyAnswer::Granted) return result;

    deviceKey::Grant grant;
    if (!parsed || !deviceKey::parseGrant(answer.as<JsonVariantConst>(), grant)) {
        answer.clear();
        ESP_LOGE(TAG, "device key answer malformed");
        result.answer = deviceKey::KeyAnswer::TryLater;
        return result;
    }
    answer.clear();
    if (!heldTrainerId.isEmpty() &&
        !deviceKey::sameTrainerId(heldTrainerId.c_str(), grant.trainerId)) {
        // The dashboard checks this too; never hold a key for another trainer.
        grant = deviceKey::Grant{};
        result.answer = deviceKey::KeyAnswer::TrainerMismatch;
        return result;
    }
    result.stored = storeDeviceKey(grant.key);
    result.trainerId = grant.trainerId;
    result.serialNumber = grant.serialNumber;
    grant = deviceKey::Grant{};
    return result;
}

void markRelinkNeeded() {
    dashboardState.needsRelink = true;
    provisionError = RELINK_MESSAGE;
}

#ifndef PROVISION
void ensureDeviceKey() {
    if (trainerId.isEmpty() || hasDeviceKey()) return;
    const DeviceKeyResult result = requestDeviceKey(trainerId);
    if (result.answer == deviceKey::KeyAnswer::RelinkNeeded) markRelinkNeeded();
}

bool recoverDeviceIdentity(const uint8_t refusal) {
    switch (static_cast<deviceKey::Refusal>(refusal)) {
        case deviceKey::Refusal::TokenRefused:
            if (!hasDeviceKey()) return false;
            forgetDeviceKey();
            ensureDeviceKey();
            if (!hasDeviceKey()) {
                markRelinkNeeded();
                return false;
            }
            return true;
        case deviceKey::Refusal::TokenRequired:
            if (!hasDeviceKey()) markRelinkNeeded();
            return false;
        case deviceKey::Refusal::None:
        case deviceKey::Refusal::Unavailable:
            break;
    }
    return false;
}
#endif
