#pragma once

// The trainer's device key (rad-app#3138). The dashboard issues each trainer
// one random 256-bit key. The trainer keeps it in NVS and proves itself with a
// token derived from it, sent with every dashboard request:
//
//   token = base64url(HMAC-SHA256(key, "dtt-device-token-v1")), no padding
//
// The label is shared with the dashboard's SQL and never changes. Neither the
// key nor the token is ever logged, printed on the serial console, shown on
// the screen or offered over Bluetooth.
//
// Pure: no Arduino or ESP-IDF headers apart from mbedTLS on the device, so the
// native tests include it directly.

#include <ArduinoJson.h>

#include <cstddef>
#include <cstdint>
#include <cstring>

#if defined(ESP_PLATFORM)
#include <mbedtls/md.h>
#endif

namespace deviceKey {

constexpr std::size_t KEY_BYTES = 32;
constexpr std::size_t KEY_TEXT_LENGTH = 43;
constexpr std::size_t TOKEN_TEXT_LENGTH = 43;
constexpr std::size_t HMAC_BYTES = 32;
constexpr const char* TOKEN_LABEL = "dtt-device-token-v1";
// Request header that carries the token, and the response header in which the
// dashboard names an identity refusal.
constexpr const char* TOKEN_HEADER = "X-DTT-Device-Token";
constexpr const char* IDENTITY_HEADER = "X-DTT-Device-Identity";
// A trainer ID as the dashboard hands it out (its hash ID). The EEPROM slot
// holds at most 99 characters; the dashboard never issues more than 64.
constexpr std::size_t TRAINER_ID_MAX = 64;

// ---------------------------------------------------------------------------
// base64url, RFC 4648 section 5, without padding.

inline int base64UrlValue(char value) {
    if (value >= 'A' && value <= 'Z') return value - 'A';
    if (value >= 'a' && value <= 'z') return value - 'a' + 26;
    if (value >= '0' && value <= '9') return value - '0' + 52;
    if (value == '-') return 62;
    if (value == '_') return 63;
    return -1;
}

// Decodes exactly `capacity` bytes. Other alphabets, other lengths and
// non-zero trailing bits are refused, so one value has one spelling.
inline bool base64UrlDecodeExact(const char* text, std::size_t length,
                                 std::uint8_t* output, std::size_t capacity) {
    if (text == nullptr || length % 4 == 1) return false;
    const std::size_t remainder = length % 4;
    const std::size_t decoded = length / 4 * 3 + (remainder == 0 ? 0 : remainder - 1);
    if (decoded != capacity) return false;
    std::uint32_t accumulator = 0;
    int bits = 0;
    std::size_t written = 0;
    for (std::size_t index = 0; index < length; ++index) {
        const int value = base64UrlValue(text[index]);
        if (value < 0) return false;
        accumulator = (accumulator << 6) | static_cast<std::uint32_t>(value);
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            output[written++] = static_cast<std::uint8_t>((accumulator >> bits) & 0xFF);
        }
    }
    return written == capacity && (accumulator & ((1U << bits) - 1U)) == 0;
}

// Writes the encoding and a terminator; `output` holds at least
// ceil(length * 4 / 3) + 1 characters.
inline std::size_t base64UrlEncode(const std::uint8_t* data, std::size_t length,
                                   char* output) {
    static const char alphabet[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
    std::size_t written = 0;
    std::uint32_t accumulator = 0;
    int bits = 0;
    for (std::size_t index = 0; index < length; ++index) {
        accumulator = (accumulator << 8) | data[index];
        bits += 8;
        while (bits >= 6) {
            bits -= 6;
            output[written++] = alphabet[(accumulator >> bits) & 0x3F];
        }
    }
    if (bits > 0) output[written++] = alphabet[(accumulator << (6 - bits)) & 0x3F];
    output[written] = '\0';
    return written;
}

// ---------------------------------------------------------------------------
// HMAC-SHA256: mbedTLS on the device, a small portable version for the native
// tests. Both are checked against the vector the dashboard's tests share.

#if defined(ESP_PLATFORM)

inline bool hmacSha256(const std::uint8_t* key, std::size_t keyLength,
                       const std::uint8_t* message, std::size_t messageLength,
                       std::uint8_t (&output)[HMAC_BYTES]) {
    const mbedtls_md_info_t* info = mbedtls_md_info_from_type(MBEDTLS_MD_SHA256);
    return info != nullptr &&
           mbedtls_md_hmac(info, key, keyLength, message, messageLength, output) == 0;
}

#else

namespace host {

inline std::uint32_t rotateRight(std::uint32_t value, int bits) {
    return (value >> bits) | (value << (32 - bits));
}

class Sha256 {
   public:
    void update(const std::uint8_t* data, std::size_t length) {
        total_ += length;
        while (length > 0) {
            const std::size_t room = sizeof(block_) - used_;
            const std::size_t count = length < room ? length : room;
            std::memcpy(block_ + used_, data, count);
            used_ += count;
            data += count;
            length -= count;
            if (used_ == sizeof(block_)) {
                transform();
                used_ = 0;
            }
        }
    }

    void finish(std::uint8_t (&output)[HMAC_BYTES]) {
        const std::uint64_t bits = total_ * 8;
        const std::uint8_t marker = 0x80;
        update(&marker, 1);
        const std::uint8_t zero = 0;
        while (used_ != 56) update(&zero, 1);
        std::uint8_t length[8];
        for (int index = 0; index < 8; ++index) {
            length[index] = static_cast<std::uint8_t>(bits >> (56 - index * 8));
        }
        update(length, sizeof(length));
        for (int index = 0; index < 8; ++index) {
            output[index * 4] = static_cast<std::uint8_t>(state_[index] >> 24);
            output[index * 4 + 1] = static_cast<std::uint8_t>(state_[index] >> 16);
            output[index * 4 + 2] = static_cast<std::uint8_t>(state_[index] >> 8);
            output[index * 4 + 3] = static_cast<std::uint8_t>(state_[index]);
        }
    }

   private:
    void transform() {
        static const std::uint32_t constants[64] = {
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1,
            0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
            0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
            0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
            0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
            0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
            0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
            0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
            0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
            0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
            0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
        std::uint32_t words[64];
        for (int index = 0; index < 16; ++index) {
            words[index] = (static_cast<std::uint32_t>(block_[index * 4]) << 24) |
                           (static_cast<std::uint32_t>(block_[index * 4 + 1]) << 16) |
                           (static_cast<std::uint32_t>(block_[index * 4 + 2]) << 8) |
                           block_[index * 4 + 3];
        }
        for (int index = 16; index < 64; ++index) {
            const std::uint32_t low = rotateRight(words[index - 15], 7) ^
                                      rotateRight(words[index - 15], 18) ^
                                      (words[index - 15] >> 3);
            const std::uint32_t high = rotateRight(words[index - 2], 17) ^
                                       rotateRight(words[index - 2], 19) ^
                                       (words[index - 2] >> 10);
            words[index] = words[index - 16] + low + words[index - 7] + high;
        }
        std::uint32_t round[8];
        std::memcpy(round, state_, sizeof(round));
        for (int index = 0; index < 64; ++index) {
            const std::uint32_t sumHigh = rotateRight(round[4], 6) ^
                                          rotateRight(round[4], 11) ^
                                          rotateRight(round[4], 25);
            const std::uint32_t choose = (round[4] & round[5]) ^ (~round[4] & round[6]);
            const std::uint32_t first =
                round[7] + sumHigh + choose + constants[index] + words[index];
            const std::uint32_t sumLow = rotateRight(round[0], 2) ^
                                         rotateRight(round[0], 13) ^
                                         rotateRight(round[0], 22);
            const std::uint32_t majority =
                (round[0] & round[1]) ^ (round[0] & round[2]) ^ (round[1] & round[2]);
            const std::uint32_t second = sumLow + majority;
            round[7] = round[6];
            round[6] = round[5];
            round[5] = round[4];
            round[4] = round[3] + first;
            round[3] = round[2];
            round[2] = round[1];
            round[1] = round[0];
            round[0] = first + second;
        }
        for (int index = 0; index < 8; ++index) state_[index] += round[index];
    }

    std::uint32_t state_[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                               0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    std::uint8_t block_[64] = {};
    std::size_t used_ = 0;
    std::uint64_t total_ = 0;
};

}  // namespace host

// Keys are at most one SHA-256 block here, so no key hashing is needed.
inline bool hmacSha256(const std::uint8_t* key, std::size_t keyLength,
                       const std::uint8_t* message, std::size_t messageLength,
                       std::uint8_t (&output)[HMAC_BYTES]) {
    if (keyLength > 64) return false;
    std::uint8_t inner[64] = {};
    std::uint8_t outer[64] = {};
    std::memcpy(inner, key, keyLength);
    std::memcpy(outer, key, keyLength);
    for (int index = 0; index < 64; ++index) {
        inner[index] ^= 0x36;
        outer[index] ^= 0x5c;
    }
    std::uint8_t innerHash[HMAC_BYTES];
    host::Sha256 first;
    first.update(inner, sizeof(inner));
    first.update(message, messageLength);
    first.finish(innerHash);
    host::Sha256 second;
    second.update(outer, sizeof(outer));
    second.update(innerHash, sizeof(innerHash));
    second.finish(output);
    return true;
}

#endif

// ---------------------------------------------------------------------------
// Keys and tokens.

// A key of all zeros or all ones would mean a broken server or erased flash:
// never store or use it.
inline bool isUsableKey(const std::uint8_t (&key)[KEY_BYTES]) {
    bool allZero = true;
    bool allOne = true;
    for (const std::uint8_t byte : key) {
        allZero = allZero && byte == 0x00;
        allOne = allOne && byte == 0xFF;
    }
    return !allZero && !allOne;
}

// Accepts exactly 43 base64url characters that hold a usable 32-byte key.
inline bool decodeKey(const char* text, std::uint8_t (&key)[KEY_BYTES]) {
    std::memset(key, 0, sizeof(key));
    if (text == nullptr || std::strlen(text) != KEY_TEXT_LENGTH ||
        !base64UrlDecodeExact(text, KEY_TEXT_LENGTH, key, KEY_BYTES) ||
        !isUsableKey(key)) {
        std::memset(key, 0, sizeof(key));
        return false;
    }
    return true;
}

inline bool tokenFor(const std::uint8_t (&key)[KEY_BYTES],
                     char (&token)[TOKEN_TEXT_LENGTH + 1]) {
    token[0] = '\0';
    if (!isUsableKey(key)) return false;
    std::uint8_t mac[HMAC_BYTES];
    const bool signed_ = hmacSha256(key, KEY_BYTES,
                                    reinterpret_cast<const std::uint8_t*>(TOKEN_LABEL),
                                    std::strlen(TOKEN_LABEL), mac);
    if (signed_) base64UrlEncode(mac, sizeof(mac), token);
    std::memset(mac, 0, sizeof(mac));
    return signed_ && std::strlen(token) == TOKEN_TEXT_LENGTH;
}

// ---------------------------------------------------------------------------
// Trainer IDs.

inline bool isTrainerId(const char* text) {
    if (text == nullptr) return false;
    const std::size_t length = std::strlen(text);
    if (length == 0 || length > TRAINER_ID_MAX) return false;
    for (std::size_t index = 0; index < length; ++index) {
        const char c = text[index];
        const bool allowed = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') ||
                             (c >= 'a' && c <= 'z') || c == '-' || c == '_';
        if (!allowed) return false;
    }
    return true;
}

inline bool sameTrainerId(const char* left, const char* right) {
    if (left == nullptr || right == nullptr) return false;
    const std::size_t length = std::strlen(left);
    if (length != std::strlen(right)) return false;
    for (std::size_t index = 0; index < length; ++index) {
        char a = left[index];
        char b = right[index];
        if (a >= 'a' && a <= 'z') a = static_cast<char>(a - 'a' + 'A');
        if (b >= 'a' && b <= 'z') b = static_cast<char>(b - 'a' + 'A');
        if (a != b) return false;
    }
    return true;
}

// ---------------------------------------------------------------------------
// Dashboard answers.

// What the dashboard says about a request's identity, from IDENTITY_HEADER.
enum class Refusal : std::uint8_t {
    None,
    // The trainer has used its key and this request carried no token.
    TokenRequired,
    // The request's token is not the named trainer's.
    TokenRefused,
    // The token could not be checked; not a refusal, ask again later.
    Unavailable,
};

inline Refusal refusalFrom(const char* header) {
    if (header == nullptr) return Refusal::None;
    if (std::strcmp(header, "device_token_required") == 0) return Refusal::TokenRequired;
    if (std::strcmp(header, "device_token_refused") == 0) return Refusal::TokenRefused;
    if (std::strcmp(header, "identity_unavailable") == 0) return Refusal::Unavailable;
    return Refusal::None;
}

// What to do with the answer to POST /device-key.
enum class KeyAnswer : std::uint8_t {
    // 201 with a key: store it.
    Granted,
    // 428: no trainer has this MAC yet; provision through /provision first.
    ProvisionFirst,
    // 409 already_provisioned: the trainer uses a key this device does not
    // hold. Its owner must press Re-link in the dashboard.
    RelinkNeeded,
    // 409 trainer_mismatch: the dashboard knows this MAC as another trainer
    // than the one this device holds. No key; carry on as before.
    TrainerMismatch,
    // 404: a dashboard without device keys. Carry on as before.
    NotOffered,
    // Rate limited, paused, unavailable or no answer: ask on a later boot.
    TryLater,
    // Anything else (a factory ID the dashboard does not accept, a key that
    // was issued too often, a malformed request): no key, carry on.
    Refused,
};

inline KeyAnswer classifyKeyAnswer(int httpStatus, const char* code) {
    const char* text = code == nullptr ? "" : code;
    if (httpStatus == 201) return KeyAnswer::Granted;
    if (httpStatus == 428) return KeyAnswer::ProvisionFirst;
    if (httpStatus == 404) return KeyAnswer::NotOffered;
    if (httpStatus == 409 && std::strcmp(text, "already_provisioned") == 0)
        return KeyAnswer::RelinkNeeded;
    if (httpStatus == 409 && std::strcmp(text, "trainer_mismatch") == 0)
        return KeyAnswer::TrainerMismatch;
    if (httpStatus <= 0 || httpStatus == 408 || httpStatus == 429 || httpStatus >= 500)
        return KeyAnswer::TryLater;
    return KeyAnswer::Refused;
}

// The 201 answer: {deviceKey, keyVersion: 1, trainerId, serialNumber}.
struct Grant {
    std::uint8_t key[KEY_BYTES] = {};
    char trainerId[TRAINER_ID_MAX + 1] = {};
    int serialNumber = 0;
};

inline bool parseGrant(JsonVariantConst body, Grant& grant) {
    grant = Grant{};
    if (!body.is<JsonObjectConst>() || !body["keyVersion"].is<int>() ||
        body["keyVersion"].as<int>() != 1 || !body["deviceKey"].is<const char*>() ||
        !body["trainerId"].is<const char*>()) {
        return false;
    }
    const char* trainerId = body["trainerId"].as<const char*>();
    if (!isTrainerId(trainerId) || !decodeKey(body["deviceKey"].as<const char*>(), grant.key)) {
        grant = Grant{};
        return false;
    }
    std::strncpy(grant.trainerId, trainerId, TRAINER_ID_MAX);
    grant.trainerId[TRAINER_ID_MAX] = '\0';
    JsonVariantConst serial = body["serialNumber"];
    if (serial.is<int>() && serial.as<int>() >= 0) {
        grant.serialNumber = serial.as<int>();
    } else if (!serial.isNull()) {
        grant = Grant{};
        return false;
    }
    return true;
}

}  // namespace deviceKey
