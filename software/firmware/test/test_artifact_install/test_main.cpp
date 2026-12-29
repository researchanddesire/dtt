#include <unity.h>

#include <map>
#include <string>
#include <vector>

#include "ArtifactInstall.h"

#include "../test_artifact_parts/storage.h"

// The install function of the build with Bluetooth, on a computer: the headers
// next to this file stand in for the HTTP client, the flash and SHA-256, and
// the storage of test_artifact_parts answers. The OSSM has the same tests.

using firmware::Artifact;
using firmware::installInParts;

namespace {

constexpr std::uint32_t RELEASE = 1298848;  // firmware 2.0.109 for V2

Storage *storage = nullptr;
int clients = 0;      // made so far
int clientsLeft = 0;  // and not cleaned up
std::size_t largestIdle = 14848;  // the largest free block without one
std::size_t besideBlock = 20000;  // free with one, beside the largest block

std::string sha256Of(const std::vector<unsigned char> &bytes) {
    mbedtls_sha256_context sha;
    unsigned char digest[32];
    mbedtls_sha256_starts_ret(&sha, 0);
    mbedtls_sha256_update_ret(&sha, bytes.data(), bytes.size());
    mbedtls_sha256_finish_ret(&sha, digest);
    std::string hex;
    for (const unsigned char byte : digest) {
        char digits[3];
        snprintf(digits, sizeof(digits), "%02x", byte);
        hex += digits;
    }
    return hex;
}

bool startsWith(const std::string &text, const char *start) {
    return text.rfind(start, 0) == 0;
}

bool install(Storage &from, const std::string &sha256, std::string &error) {
    storage = &from;
    Update = {};
    clients = clientsLeft = 0;
    largestIdle = 14848;
    Artifact artifact;
    artifact.role = "application";
    artifact.url = "https://example.com/firmware.bin";
    artifact.sha256 = sha256;
    artifact.sizeBytes = from.image.size();
    const bool installed = installInParts(artifact, U_FLASH, error);
    TEST_ASSERT_EQUAL_INT(0, clientsLeft);
    TEST_ASSERT_EQUAL(installed, error.empty());
    TEST_ASSERT_EQUAL_INT(installed ? 1 : 0, Update.finished);
    // Nothing is left of an update that failed, and what never began is not
    // aborted: Arduino's abort() would then switch a pin that nobody named.
    TEST_ASSERT_EQUAL_UINT32(0, Update.held);
    if (Update.bytes.empty()) TEST_ASSERT_EQUAL_INT(0, Update.aborted);
    return installed;
}

bool install(Storage &from, std::string &error) {
    return install(from, sha256Of(from.image), error);
}

}  // namespace

// --- Stand-ins ---------------------------------------------------------------

UpdateClass Update;

std::uint32_t millis() { return storage->now(); }
void delay(std::uint32_t ms) { storage->pause(ms, {"waits", 0, 0, 0, 0}); }

extern "C" esp_err_t esp_crt_bundle_attach(void *) { return ESP_OK; }

// A client keeps its memory until it is cleaned up.
std::size_t heap_caps_get_free_size(std::uint32_t) {
    return clientsLeft > 0 ? storage->memory + besideBlock
                           : storage->idle - Update.held;
}
std::size_t heap_caps_get_largest_free_block(std::uint32_t) {
    return clientsLeft > 0 ? storage->memory : largestIdle;
}

struct esp_http_client {
    esp_http_client_config_t config;
    std::string url;
    std::map<std::string, std::string> headers;
    firmware::parts::Answer answer;
    std::int64_t unread = 0;

    void event(const char *key, const char *value) {
        std::string k = key, v = value;
        esp_http_client_event_t event{HTTP_EVENT_ON_HEADER, this,
                                      config.user_data, &k[0], &v[0]};
        config.event_handler(&event);
    }
    void data() {
        esp_http_client_event_t event{HTTP_EVENT_ON_DATA, this,
                                      config.user_data, nullptr, nullptr};
        config.event_handler(&event);
    }
};

esp_http_client_handle_t esp_http_client_init(
    const esp_http_client_config_t *config) {
    // Nobody would check the server's certificates.
    TEST_ASSERT_TRUE(config->crt_bundle_attach == esp_crt_bundle_attach);
    ++clients;
    ++clientsLeft;
    auto *client = new esp_http_client();
    client->config = *config;
    client->url = config->url;
    return client;
}

esp_err_t esp_http_client_set_header(esp_http_client_handle_t client,
                                     const char *key, const char *value) {
    client->headers[key] = value;
    return ESP_OK;
}

esp_err_t esp_http_client_open(esp_http_client_handle_t client, int) {
    TEST_ASSERT_EQUAL_STRING("https://example.com/firmware.bin",
                             client->url.c_str());
    TEST_ASSERT_EQUAL_STRING("identity",
                             client->headers["Accept-Encoding"].c_str());
    unsigned long first = 0, last = 0;
    char end = 0;
    TEST_ASSERT_EQUAL_INT(
        2, sscanf(client->headers["Range"].c_str(), "bytes=%lu-%lu%c", &first,
                  &last, &end));
    client->answer = storage->ask({static_cast<std::uint32_t>(first),
                                   static_cast<std::uint32_t>(last)});
    return client->answer.status == firmware::parts::NOT_CONNECTED ? ESP_FAIL
                                                                   : ESP_OK;
}

int esp_http_client_fetch_headers(esp_http_client_handle_t client) {
    if (client->answer.status == firmware::parts::NO_ANSWER) return -1;
    client->unread = client->answer.length;
    client->event("content-type", "application/octet-stream");
    if (client->answer.contentRange[0] != '\0')
        client->event("content-range", client->answer.contentRange);
    client->event("Connection", storage->isOpen() ? "keep-alive" : "close");
    return client->answer.length;
}

int esp_http_client_get_status_code(esp_http_client_handle_t client) {
    return client->answer.status;
}

esp_err_t esp_http_client_set_timeout_ms(esp_http_client_handle_t client,
                                         int ms) {
    client->config.timeout_ms = ms;
    return ESP_OK;
}

// As the library has it: it waits until it has all the bytes it was asked for,
// or until none came for as long as the timeout.
int esp_http_client_read(esp_http_client_handle_t client, char *bytes,
                         int size) {
    int count = 0;
    while (count < size && client->unread > 0) {
        const std::uint32_t timeout = client->config.timeout_ms;
        if (storage->trickleMs > timeout) {
            storage->wait(timeout);
            return count;
        }
        const int read = storage->read(
            reinterpret_cast<unsigned char *>(bytes) + count, size - count);
        if (read <= 0) return count > 0 ? count : read;
        count += read;
        client->unread -= read;
        client->data();
    }
    return count;
}

esp_err_t esp_http_client_close(esp_http_client_handle_t) {
    storage->close();
    return ESP_OK;
}

esp_err_t esp_http_client_cleanup(esp_http_client_handle_t client) {
    --clientsLeft;
    delete client;
    return ESP_OK;
}

// --- Tests -------------------------------------------------------------------

void setUp() {}
void tearDown() {}

void test_the_checksum_is_the_real_one() {
    TEST_ASSERT_EQUAL_STRING(
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        sha256Of({'a', 'b', 'c'}).c_str());
}

void test_a_release_is_installed_with_6_kb_in_one_block() {
    Storage from(RELEASE);
    std::string error;
    TEST_ASSERT_TRUE(install(from, error));
    TEST_ASSERT_TRUE(Update.bytes == from.image);
    TEST_ASSERT_EQUAL_INT(1, Update.begun);
    TEST_ASSERT_EQUAL_INT(0, Update.aborted);
    TEST_ASSERT_EQUAL_INT(1, clients);
    TEST_ASSERT_EQUAL_INT(1, from.connections);
    TEST_ASSERT_TRUE(from.largestBlock <= 6 * 1024);
}

// The memory that a Trainer has during an update.
void test_with_enough_memory_the_parts_are_larger() {
    Storage from(RELEASE);
    from.memory = 32 * 1024;
    std::string error;
    TEST_ASSERT_TRUE(install(from, error));
    TEST_ASSERT_TRUE(Update.bytes == from.image);
    // The first 1 KB, then 16 KB each.
    TEST_ASSERT_EQUAL_UINT32(81, from.asked.size());
    TEST_ASSERT_EQUAL_UINT32(16749, from.largestBlock);
}

// What arrives before it is read waits in the Wi-Fi's buffers, beside the block
// of the answer: up to four packets of 1,436 bytes, in 1,700 bytes each. A
// failed allocation in the Bluetooth stack can restart the Trainer.
void test_every_answer_leaves_memory_to_the_rest_of_the_firmware() {
    std::map<std::uint32_t, int> sizes;
    for (std::size_t free = 12 * 1024; free <= 48 * 1024; free += 256) {
        Storage from(120000);
        from.memory = free;
        besideBlock = 0;
        std::string error;
        TEST_ASSERT_TRUE(install(from, error));
        besideBlock = 20000;
        TEST_ASSERT_TRUE(Update.bytes == from.image);
        TEST_ASSERT_EQUAL_INT(1, clients);
        const std::uint32_t size = from.asked[1].length();
        const std::size_t packets =
            std::min<std::size_t>((size + 1086 + 1435) / 1436, 4);
        TEST_ASSERT_TRUE(free >= firmware::parts::blockFor(size) +
                                     packets * 1700 + 4608);
        ++sizes[size];
    }
    // From 1 to 16 KB, each of them somewhere.
    TEST_ASSERT_EQUAL_UINT32(5, sizes.size());
}

void test_a_wrong_checksum_installs_nothing() {
    Storage from(100000);
    const std::string sha256 = sha256Of(from.image);
    from.image[99999] ^= 1;
    std::string error;
    TEST_ASSERT_FALSE(install(from, sha256, error));
    TEST_ASSERT_EQUAL_STRING("artifact SHA-256 mismatch", error.c_str());
    TEST_ASSERT_EQUAL_UINT32(100000, Update.bytes.size());
    TEST_ASSERT_EQUAL_INT(1, Update.aborted);
}

void test_a_broken_connection_is_replaced_by_a_new_one() {
    Storage from(100000);
    from.fault = [](std::size_t request, Storage::Fault &f) {
        if (request == 5) f.breaks = 100;
        if (request == 9) f.last = true;
    };
    std::string error;
    TEST_ASSERT_TRUE(install(from, error));
    TEST_ASSERT_TRUE(Update.bytes == from.image);
    TEST_ASSERT_EQUAL_INT(1, Update.begun);
    TEST_ASSERT_EQUAL_INT(3, clients);
    TEST_ASSERT_EQUAL_UINT32(1, from.pauses.size());
}

void test_a_storage_that_falls_silent_ends_the_install_within_3_minutes() {
    Storage from(100000);
    from.fault = [&](std::size_t request, Storage::Fault &f) {
        if (request < 5) return;
        f.status = firmware::parts::NO_ANSWER;
        from.answerMs = 4200 + 15000;
    };
    const std::uint32_t started = from.now();
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_TRUE(from.now() - started < 3 * 60 * 1000);
}

void test_a_download_that_stays_incomplete_installs_nothing() {
    Storage from(100000);
    from.fault = [](std::size_t request, Storage::Fault &f) {
        if (request > 5) f.status = firmware::parts::NOT_CONNECTED;
    };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_EQUAL_INT(1, Update.aborted);
}

void test_a_refused_download_does_not_touch_the_flash() {
    Storage from(100000);
    from.fault = [](std::size_t, Storage::Fault &f) { f.status = 404; };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_EQUAL_STRING(
        "artifact server gave another answer (HTTP 404)", error.c_str());
    TEST_ASSERT_EQUAL_INT(0, Update.begun);
    TEST_ASSERT_EQUAL_UINT32(1, from.asked.size());
}

void test_an_address_that_moved_is_not_followed() {
    Storage from(100000);
    from.fault = [](std::size_t, Storage::Fault &f) { f.status = 302; };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_EQUAL_INT(0, Update.begun);
    TEST_ASSERT_EQUAL_UINT32(1, from.asked.size());
}

void test_too_little_memory_says_so() {
    Storage from(100000);
    from.memory = 2500;
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_TRUE(startsWith(error, "low-memory"));
}

void test_a_new_connection_needs_as_much_memory_as_the_first() {
    for (bool enough : {false, true}) {
        Storage from(100000);
        // What Update's buffer leaves of it.
        from.idle = 4096 + 32 * 1024 - (enough ? 0 : 1);
        from.fault = [](std::size_t request, Storage::Fault &f) {
            if (request == 5) f.breaks = 100;
        };
        std::string error;
        TEST_ASSERT_EQUAL(enough, install(from, error));
        TEST_ASSERT_EQUAL(enough, !startsWith(error, "low-memory"));
        TEST_ASSERT_EQUAL_INT(enough ? 2 : 1, clients);
        TEST_ASSERT_EQUAL_INT(clients, from.connections);
        // It waits for the memory as long as for a network.
        TEST_ASSERT_EQUAL_UINT32(enough ? 1 : 5, from.pauses.size());
    }
}

void test_a_connection_that_the_server_closed_gives_its_memory_back_first() {
    Storage from(100000);
    from.fault = [](std::size_t request, Storage::Fault &f) {
        f.last = request == 5;
    };
    std::string error;
    TEST_ASSERT_TRUE(install(from, error));
    TEST_ASSERT_EQUAL_INT(2, clients);
    TEST_ASSERT_EQUAL_UINT32(0, from.pauses.size());
}

void test_a_memory_in_small_pieces_opens_no_connection() {
    Storage from(100000);
    from.fault = [](std::size_t request, Storage::Fault &f) {
        if (request != 5) return;
        largestIdle = 5 * 1024 - 1;
        f.breaks = 100;
    };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_TRUE(startsWith(error, "low-memory"));
    TEST_ASSERT_EQUAL_INT(1, clients);
}

void test_a_flash_buffer_without_memory_says_so() {
    Storage from(100000);
    from.fault = [](std::size_t, Storage::Fault &) { Update.noBlock = true; };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_TRUE(startsWith(error, "low-memory"));
    TEST_ASSERT_EQUAL_UINT32(1, from.asked.size());
    TEST_ASSERT_EQUAL_UINT32(0, Update.bytes.size());
}

// Each byte comes before the client gives up on it.
void test_single_bytes_do_not_hold_an_install_longer_than_15_minutes() {
    for (int status : {206, 200}) {
        Storage from(100000);
        from.memory = 20 * 1024;
        from.trickleMs = 14000;
        from.fault = [&](std::size_t, Storage::Fault &f) { f.status = status; };
        const std::uint32_t started = from.now();
        std::string error;
        TEST_ASSERT_FALSE(install(from, error));
        TEST_ASSERT_TRUE(startsWith(error, "artifact download took too long"));
        TEST_ASSERT_TRUE(from.now() - started < 15 * 60 * 1000 + 15000);
        TEST_ASSERT_EQUAL_INT(1, clients);
    }
}

void test_a_slot_that_rejects_the_image_ends_the_download_at_once() {
    Storage from(100000);
    from.fault = [](std::size_t, Storage::Fault &) { Update.accepts = false; };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_EQUAL_STRING("update partition rejected artifact",
                             error.c_str());
    TEST_ASSERT_EQUAL_UINT32(1, from.asked.size());
}

void test_a_failed_write_installs_nothing() {
    Storage from(100000);
    from.fault = [](std::size_t, Storage::Fault &) { Update.takes = 50000; };
    std::string error;
    TEST_ASSERT_FALSE(install(from, error));
    TEST_ASSERT_EQUAL_STRING("artifact write failed (HTTP 206)", error.c_str());
    TEST_ASSERT_EQUAL_INT(1, Update.aborted);
}

int main(int, char **) {
    UNITY_BEGIN();
    RUN_TEST(test_the_checksum_is_the_real_one);
    RUN_TEST(test_a_release_is_installed_with_6_kb_in_one_block);
    RUN_TEST(test_with_enough_memory_the_parts_are_larger);
    RUN_TEST(test_every_answer_leaves_memory_to_the_rest_of_the_firmware);
    RUN_TEST(test_a_wrong_checksum_installs_nothing);
    RUN_TEST(test_a_broken_connection_is_replaced_by_a_new_one);
    RUN_TEST(test_a_storage_that_falls_silent_ends_the_install_within_3_minutes);
    RUN_TEST(test_a_download_that_stays_incomplete_installs_nothing);
    RUN_TEST(test_a_refused_download_does_not_touch_the_flash);
    RUN_TEST(test_an_address_that_moved_is_not_followed);
    RUN_TEST(test_too_little_memory_says_so);
    RUN_TEST(test_a_new_connection_needs_as_much_memory_as_the_first);
    RUN_TEST(
        test_a_connection_that_the_server_closed_gives_its_memory_back_first);
    RUN_TEST(test_a_memory_in_small_pieces_opens_no_connection);
    RUN_TEST(test_a_flash_buffer_without_memory_says_so);
    RUN_TEST(test_single_bytes_do_not_hold_an_install_longer_than_15_minutes);
    RUN_TEST(test_a_slot_that_rejects_the_image_ends_the_download_at_once);
    RUN_TEST(test_a_failed_write_installs_nothing);
    return UNITY_END();
}
