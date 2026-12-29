#pragma once

// Loads an update image in small parts (ArtifactParts.h) and writes it to the
// program slot that isn't running.
//
// For builds whose TLS takes the memory for a piece of an answer when the piece
// arrives (CONFIG_MBEDTLS_DYNAMIC_BUFFER): the Trainer with Bluetooth. Every
// other build holds 16 KB for it as long as a connection is open, whatever the
// size of the answer, and loads the image in one answer
// (FirmwareUpdateRuntime.cpp).
//
// The connection is the OSSM's, and so are its tests (test_artifact_parts,
// test_artifact_install).

#include <Arduino.h>
#include <Update.h>
#include <esp_heap_caps.h>
#include <esp_http_client.h>
#include <esp_log.h>
#include <mbedtls/sha256.h>

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <string>

#include "ArtifactParts.h"
#include "FirmwareUpdateProtocol.h"

// Arduino has a header esp_crt_bundle.h too, with only its own copy of this.
extern "C" esp_err_t esp_crt_bundle_attach(void *conf);

namespace firmware {

// The size of a part while there is memory for it. Beside Bluetooth every round
// trip counts: 1.3 MB came in 35 to 43 s in parts of 16 KB, in 48 to 54 s in
// parts of 8 KB and in 67 to 99 s in parts of 4 KB. In one answer it takes 26
// to 30 s (Test Rig, 2026-12-28).
constexpr std::uint32_t LARGEST_PART = 16 * 1024;

// The connection that loads an image, part after part. It stays open in
// between, because opening it takes seconds.
class ArtifactConnection {
  public:
    // Internal RAM that has to be free before a connection is opened, and the
    // largest block of it. Opening one takes up to 27 KB for a moment, and 19 KB
    // for as long as it is open. A failed allocation in the Bluetooth stack can
    // restart the Trainer, so less than this is not tried, not even after a
    // break.
    static constexpr std::size_t FREE_TO_OPEN = 32 * 1024;
    static constexpr std::size_t BLOCK_TO_OPEN = 5 * 1024;

    explicit ArtifactConnection(const std::string &url) {
        config_.url = url.c_str();
        config_.method = HTTP_METHOD_GET;
        config_.timeout_ms = 15000;
        // Holds the headers of an answer. What it reads beyond them is kept in
        // a block of its own until it is asked for.
        config_.buffer_size = 2048;
        config_.crt_bundle_attach = esp_crt_bundle_attach;
        config_.event_handler = onEvent;
        config_.user_data = this;
        // One line for each part otherwise.
        esp_log_level_set("HTTP_CLIENT", ESP_LOG_WARN);
    }
    ~ArtifactConnection() { close(); }
    ArtifactConnection(const ArtifactConnection &) = delete;
    ArtifactConnection &operator=(const ArtifactConnection &) = delete;

    bool isOpen() const { return client_ != nullptr && !lastAnswer_; }

    bool mayOpen() const {
        return heap_caps_get_free_size(MEMORY) >= FREE_TO_OPEN &&
               heap_caps_get_largest_free_block(MEMORY) >= BLOCK_TO_OPEN;
    }

    // The block that an answer may take. What arrives before it is read waits
    // in the Wi-Fi's own buffers, beside that block: as much as the answer has,
    // and WAITING at the most.
    std::size_t room() const {
        const std::size_t free = heap_caps_get_free_size(MEMORY);
        const std::size_t largest = heap_caps_get_largest_free_block(MEMORY);
        const std::size_t left = free > KEEP_FREE ? free - KEEP_FREE : 0;
        return std::min(largest,
                        std::max(left / 2, left > WAITING ? left - WAITING : 0));
    }

    parts::Answer ask(const parts::Range &range) {
        parts::Answer answer;
        if (!isOpen()) {
            close();
            client_ = esp_http_client_init(&config_);
            if (client_ == nullptr) return answer;
            esp_http_client_set_header(client_, "Accept-Encoding", "identity");
        }
        char bytes[40];
        snprintf(bytes, sizeof(bytes), "bytes=%lu-%lu",
                 static_cast<unsigned long>(range.first),
                 static_cast<unsigned long>(range.last));
        contentRange_[0] = '\0';
        // On an open connection this only sends the next request.
        if (esp_http_client_set_header(client_, "Range", bytes) != ESP_OK ||
            esp_http_client_open(client_, 0) != ESP_OK) {
            return answer;
        }
        const std::int64_t length = esp_http_client_fetch_headers(client_);
        if (length < 0) {
            answer.status = parts::NO_ANSWER;
            return answer;
        }
        answer.status = esp_http_client_get_status_code(client_);
        answer.length = length;
        answer.contentRange = contentRange_;
        return answer;
    }

    int read(unsigned char *bytes, std::size_t size) {
        return esp_http_client_read(client_, reinterpret_cast<char *>(bytes),
                                    size);
    }

    void close() {
        lastAnswer_ = false;
        if (client_ == nullptr) return;
        esp_http_client_close(client_);
        esp_http_client_cleanup(client_);
        client_ = nullptr;
    }

    std::uint32_t now() const { return millis(); }

    void pause(std::uint32_t ms, const parts::Result &result) {
        ESP_LOGW("ARTIFACT", "%s at byte %lu (HTTP %d), trying again in %lu ms",
                 result.error, static_cast<unsigned long>(result.bytes),
                 result.status, static_cast<unsigned long>(ms));
        delay(ms);
    }

  private:
    static constexpr std::uint32_t MEMORY =
        MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    // Left to the rest of the firmware while an answer is held.
    static constexpr std::size_t KEEP_FREE = 6 * 1024;
    // Four packets fit into the window that the storage may fill before it has
    // to wait (5,760 bytes), and with their buffers they take 7 KB.
    static constexpr std::size_t WAITING = 7 * 1024;

    static esp_err_t onEvent(esp_http_client_event_t *event) {
        auto &self = *static_cast<ArtifactConnection *>(event->user_data);
        // esp_http_client_read() waits until it has all the bytes it was asked
        // for, and for each of them as long as timeout_ms. When the time for
        // the whole image is over, it gets only what is there already.
        if (self.now() - self.started_ >= parts::LONGEST_MS)
            esp_http_client_set_timeout_ms(event->client, 1);
        if (event->event_id != HTTP_EVENT_ON_HEADER) return ESP_OK;
        if (parts::sameText(event->header_key, "Content-Range")) {
            snprintf(self.contentRange_, sizeof(self.contentRange_), "%s",
                     event->header_value);
        } else if (parts::sameText(event->header_key, "Connection")) {
            self.lastAnswer_ = parts::sameText(event->header_value, "close");
        }
        return ESP_OK;
    }

    esp_http_client_config_t config_ = {};
    esp_http_client_handle_t client_ = nullptr;
    char contentRange_[48] = "";
    bool lastAnswer_ = false;  // the server closes after this one
    const std::uint32_t started_ = now();
};

// The caller has checked that the address is HTTPS and that the clock is
// right, which the SDK compares the certificates' dates with.
inline bool installInParts(const Artifact &artifact, const int updateCommand,
                           std::string &error) {
    mbedtls_sha256_context sha;
    mbedtls_sha256_init(&sha);
    bool hashed = mbedtls_sha256_starts_ret(&sha, 0) == 0;
    bool begun = false;
    parts::Result result;
    if (hashed) {
        ArtifactConnection connection(artifact.url);
        result = parts::load(
            connection, artifact.sizeBytes,
            [&](unsigned char *bytes, const std::size_t size) {
                // Not before the first answer is right. The connection is open
                // by then: it needs the memory more than Update's buffer does.
                if (!begun && !Update.begin(artifact.sizeBytes, updateCommand)) {
                    // It names every reason but one: no block for its buffer.
                    error = Update.hasError()
                                ? "update partition rejected artifact"
                                : "low-memory: no block for Update's buffer";
                    return false;
                }
                begun = true;
                if (Update.write(bytes, size) != size) return false;
                hashed = mbedtls_sha256_update_ret(&sha, bytes, size) == 0;
                return hashed;
            },
            LARGEST_PART);
    }
    std::uint8_t digest[32] = {};
    hashed = hashed && mbedtls_sha256_finish_ret(&sha, digest) == 0;
    mbedtls_sha256_free(&sha);
    ESP_LOGW("ARTIFACT", "%lu of %lu bytes in %lu requests, %lu failed",
             static_cast<unsigned long>(result.bytes),
             static_cast<unsigned long>(artifact.sizeBytes),
             static_cast<unsigned long>(result.requests),
             static_cast<unsigned long>(result.failures));

    if (error.empty()) {
        if (!hashed) {
            error = "artifact SHA-256 calculation failed";
        } else if (result.error != nullptr) {
            error = std::string(result.error) + " (HTTP " +
                    std::to_string(result.status) + ")";
        } else if (!sha256Matches(artifact.sha256, digest)) {
            error = "artifact SHA-256 mismatch";
        } else if (Update.end(true)) {
            return true;
        } else {
            error = "artifact finalization failed";
        }
    }
    if (begun) Update.abort();
    return false;
}

}  // namespace firmware
