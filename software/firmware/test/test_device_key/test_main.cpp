#include <unity.h>

#include <cstdint>
#include <cstring>
#include <string>

// The native environment builds no application sources; this header is pure.
#include "../../src/services/deviceKeyProtocol.h"

using deviceKey::KeyAnswer;
using deviceKey::Refusal;

void setUp() {}
void tearDown() {}

namespace {

// Shared with the dashboard (rad-app apps/web/src/lib/dtt-device): the key is
// the bytes 00..1f, and its token must be exactly this.
constexpr const char* VECTOR_KEY = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8";
constexpr const char* VECTOR_TOKEN = "gaztT1k8yTXwKyL2uovbX7QhNanWOHXrzBotAWJHh-Q";

std::string tokenOf(const char* keyText) {
    uint8_t key[deviceKey::KEY_BYTES];
    TEST_ASSERT_TRUE(deviceKey::decodeKey(keyText, key));
    char token[deviceKey::TOKEN_TEXT_LENGTH + 1];
    TEST_ASSERT_TRUE(deviceKey::tokenFor(key, token));
    return token;
}

bool grantFrom(const char* json, deviceKey::Grant& grant) {
    JsonDocument doc;
    TEST_ASSERT_FALSE(deserializeJson(doc, json));
    return deviceKey::parseGrant(doc.as<JsonVariantConst>(), grant);
}

}  // namespace

void test_shared_vector_token() {
    uint8_t key[deviceKey::KEY_BYTES];
    TEST_ASSERT_TRUE(deviceKey::decodeKey(VECTOR_KEY, key));
    for (size_t index = 0; index < sizeof(key); ++index) {
        TEST_ASSERT_EQUAL_UINT8(index, key[index]);
    }
    TEST_ASSERT_EQUAL_STRING(VECTOR_TOKEN, tokenOf(VECTOR_KEY).c_str());
}

// RFC 4231 test case 2, to pin the HMAC itself, not only the shared vector.
void test_hmac_matches_rfc_4231() {
    const char* key = "Jefe";
    const char* message = "what do ya want for nothing?";
    uint8_t mac[deviceKey::HMAC_BYTES];
    TEST_ASSERT_TRUE(deviceKey::hmacSha256(reinterpret_cast<const uint8_t*>(key), 4,
                                           reinterpret_cast<const uint8_t*>(message),
                                           strlen(message), mac));
    const uint8_t expected[deviceKey::HMAC_BYTES] = {
        0x5b, 0xdc, 0xc1, 0x46, 0xbf, 0x60, 0x75, 0x4e, 0x6a, 0x04, 0x24,
        0x26, 0x08, 0x95, 0x75, 0xc7, 0x5a, 0x00, 0x3f, 0x08, 0x9d, 0x27,
        0x39, 0x83, 0x9d, 0xec, 0x58, 0xb9, 0x64, 0xec, 0x38, 0x43};
    TEST_ASSERT_EQUAL_HEX8_ARRAY(expected, mac, sizeof(expected));
}

void test_tokens_differ_per_key() {
    TEST_ASSERT_TRUE(tokenOf(VECTOR_KEY) !=
                     tokenOf("AQECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8"));
}

void test_malformed_keys_are_refused() {
    uint8_t key[deviceKey::KEY_BYTES];
    // Wrong lengths, a padded form, another alphabet, non-zero trailing bits.
    TEST_ASSERT_FALSE(deviceKey::decodeKey("", key));
    TEST_ASSERT_FALSE(deviceKey::decodeKey("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh", key));
    TEST_ASSERT_FALSE(deviceKey::decodeKey("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=", key));
    TEST_ASSERT_FALSE(deviceKey::decodeKey("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh+", key));
    TEST_ASSERT_FALSE(deviceKey::decodeKey("AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh9", key));
    TEST_ASSERT_FALSE(deviceKey::decodeKey(nullptr, key));
    // All zeros and all ones are never keys.
    TEST_ASSERT_FALSE(deviceKey::decodeKey("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", key));
    TEST_ASSERT_FALSE(deviceKey::decodeKey("__________________________________________8", key));
    for (const uint8_t byte : key) TEST_ASSERT_EQUAL_UINT8(0, byte);
}

void test_no_token_without_a_usable_key() {
    uint8_t key[deviceKey::KEY_BYTES] = {};
    char token[deviceKey::TOKEN_TEXT_LENGTH + 1] = {'x'};
    TEST_ASSERT_FALSE(deviceKey::tokenFor(key, token));
    TEST_ASSERT_EQUAL_STRING("", token);
}

void test_grant_is_parsed() {
    deviceKey::Grant grant;
    TEST_ASSERT_TRUE(grantFrom(
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":1,)"
        R"("trainerId":"B1E57A229D22417E88B476977AF7226A","serialNumber":42})",
        grant));
    TEST_ASSERT_EQUAL_STRING("B1E57A229D22417E88B476977AF7226A", grant.trainerId);
    TEST_ASSERT_EQUAL_INT(42, grant.serialNumber);
    TEST_ASSERT_EQUAL_UINT8(0x1f, grant.key[31]);

    // A trainer without a serial number yet.
    TEST_ASSERT_TRUE(grantFrom(
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":1,)"
        R"("trainerId":"B1E57A229D22417E88B476977AF7226A","serialNumber":null})",
        grant));
    TEST_ASSERT_EQUAL_INT(0, grant.serialNumber);
}

void test_malformed_grants_are_refused() {
    deviceKey::Grant grant;
    const char* bad[] = {
        // Another key version.
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":2,"trainerId":"AB"})",
        // No version.
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","trainerId":"AB"})",
        // A malformed key.
        R"({"deviceKey":"AAEC","keyVersion":1,"trainerId":"AB"})",
        // A trainer ID that is not one.
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":1,"trainerId":"a b"})",
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":1,"trainerId":""})",
        // A negative or non-numeric serial number.
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":1,"trainerId":"AB","serialNumber":-1})",
        R"({"deviceKey":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","keyVersion":1,"trainerId":"AB","serialNumber":"7"})",
        R"([1,2,3])",
    };
    for (const char* json : bad) {
        TEST_ASSERT_FALSE_MESSAGE(grantFrom(json, grant), json);
        TEST_ASSERT_EQUAL_STRING("", grant.trainerId);
        TEST_ASSERT_EQUAL_UINT8(0, grant.key[0]);
        TEST_ASSERT_EQUAL_UINT8(0, grant.key[1]);
    }
}

void test_trainer_ids_compare_without_case() {
    TEST_ASSERT_TRUE(deviceKey::sameTrainerId("B1E57A22", "b1e57a22"));
    TEST_ASSERT_FALSE(deviceKey::sameTrainerId("B1E57A22", "B1E57A2"));
    TEST_ASSERT_FALSE(deviceKey::sameTrainerId("B1E57A22", "B1E57A23"));
    TEST_ASSERT_FALSE(deviceKey::sameTrainerId(nullptr, "B1"));
    std::string longest(deviceKey::TRAINER_ID_MAX, 'A');
    TEST_ASSERT_TRUE(deviceKey::isTrainerId(longest.c_str()));
    longest.push_back('A');
    TEST_ASSERT_FALSE(deviceKey::isTrainerId(longest.c_str()));
}

void test_key_answers() {
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(201, nullptr) == KeyAnswer::Granted);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(428, "provision_first") == KeyAnswer::ProvisionFirst);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(409, "already_provisioned") == KeyAnswer::RelinkNeeded);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(409, "trainer_mismatch") == KeyAnswer::TrainerMismatch);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(409, "provision_pending") == KeyAnswer::Refused);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(403, "factory_id_mismatch") == KeyAnswer::Refused);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(400, "invalid_request") == KeyAnswer::Refused);
    // A dashboard that has no device keys yet.
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(404, nullptr) == KeyAnswer::NotOffered);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(429, "rate_limited") == KeyAnswer::TryLater);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(503, "provisioning_paused") == KeyAnswer::TryLater);
    TEST_ASSERT_TRUE(deviceKey::classifyKeyAnswer(-1, nullptr) == KeyAnswer::TryLater);
}

void test_identity_refusals() {
    TEST_ASSERT_TRUE(deviceKey::refusalFrom("device_token_required") == Refusal::TokenRequired);
    TEST_ASSERT_TRUE(deviceKey::refusalFrom("device_token_refused") == Refusal::TokenRefused);
    TEST_ASSERT_TRUE(deviceKey::refusalFrom("identity_unavailable") == Refusal::Unavailable);
    TEST_ASSERT_TRUE(deviceKey::refusalFrom("") == Refusal::None);
    TEST_ASSERT_TRUE(deviceKey::refusalFrom("something_else") == Refusal::None);
    TEST_ASSERT_TRUE(deviceKey::refusalFrom(nullptr) == Refusal::None);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_shared_vector_token);
    RUN_TEST(test_hmac_matches_rfc_4231);
    RUN_TEST(test_tokens_differ_per_key);
    RUN_TEST(test_malformed_keys_are_refused);
    RUN_TEST(test_no_token_without_a_usable_key);
    RUN_TEST(test_grant_is_parsed);
    RUN_TEST(test_malformed_grants_are_refused);
    RUN_TEST(test_trainer_ids_compare_without_case);
    RUN_TEST(test_key_answers);
    RUN_TEST(test_identity_refusals);
    return UNITY_END();
}
