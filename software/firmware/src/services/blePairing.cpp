#include "blePairing.h"

#if DTT_RAD_BLE_REQUIRES_PAIRING && !defined(PROVISION)

#include <NimBLEDevice.h>
#include <esp_heap_caps.h>

#include <atomic>

#include "blePairingModel.h"
#include "constants/strings.h"
#include "pages/TextPages.h"
#include "services/display.h"
#include "services/handles.h"
#include "services/rad_ble.h"
#include "state/state.h"

using namespace sml;

namespace {

constexpr const char* BLE_PAIRING_TAG = "BLE_PAIRING";

// Written by the NimBLE host task (and the button task for a forget), read
// and cleared by the page task.
enum PendingFlag : uint32_t {
    CODE_SHOWN = 1U << 0,
    PAIRED = 1U << 1,
    FAILED = 1U << 2,
    WINDOW_CLOSED = 1U << 3,
    FORGOTTEN = 1U << 4,
    FORGET_FAILED = 1U << 5,
};
std::atomic<uint32_t> pendingFlags{0};
std::atomic<uint32_t> pendingCode{0};
std::atomic<bool> pageOpen{false};
std::atomic<bool> windowOpenedOk{false};

bool onPairingPage() { return stateMachine->is("bluetoothPairing"_s); }

void drawCode(uint32_t code) {
    char text[7];
    blePairing::formatCode(code, text);
    timeout = 0;
    showButton = true;
    if (xSemaphoreTake(displayMutex, 100) != pdTRUE) return;
    String header = BLE_PAIRING_HEADER;
    String left = EMPTY_STRING;
    String right = BLE_PAIRING_FOOTER;
    setHeader(header);
    setFooter(left, right);
    clearPage();
    display.setFont(u8g2_font_helvR08_tr);
    const int labelWidth = display.getStrWidth(BLE_PAIRING_CODE_LABEL);
    display.drawStr((128 - labelWidth) / 2, 24, BLE_PAIRING_CODE_LABEL);
    display.setFont(u8g2_font_helvB14_tr);
    const int codeWidth = display.getStrWidth(text);
    display.drawStr((128 - codeWidth) / 2, 46, text);
    flushDisplay();
    xSemaphoreGive(displayMutex);
}

void drawMessage(const char* content) {
    drawTextPage(TextPage{.header = BLE_PAIRING_HEADER,
                          .content = content,
                          .rightFooter = BLE_PAIRING_FOOTER,
                          .showButton = true,
                          .center = true});
}

void draw(blePairing::Screen screen, uint32_t code) {
    switch (screen) {
        case blePairing::Screen::Waiting:
            drawMessage(BLE_PAIRING_WAITING_CONTENT);
            break;
        case blePairing::Screen::Code:
            drawCode(code);
            break;
        case blePairing::Screen::Paired:
            drawMessage(BLE_PAIRING_PAIRED_CONTENT);
            break;
        case blePairing::Screen::Failed:
            drawMessage(BLE_PAIRING_FAILED_CONTENT);
            break;
        case blePairing::Screen::Forgotten:
            drawMessage(BLE_PAIRING_FORGOTTEN_CONTENT);
            break;
        case blePairing::Screen::ForgetFailed:
            drawMessage(BLE_PAIRING_FORGET_FAILED_CONTENT);
            break;
        case blePairing::Screen::Unavailable:
            drawMessage(BLE_PAIRING_UNAVAILABLE_CONTENT);
            break;
        case blePairing::Screen::Closed:
            drawMessage(BLE_PAIRING_CLOSED_CONTENT);
            break;
    }
}

}  // namespace

bool blePairingAvailableFromButton() {
    return drawButtonTaskHandle != nullptr &&
           xTaskGetCurrentTaskHandle() == drawButtonTaskHandle;
}

void blePairingBegin() {
    // Only the physical button reaches this page (see the guard above); a
    // second check here keeps a future transition from opening the window
    // on behalf of a Bluetooth request.
    pendingFlags.store(0);
    pageOpen.store(true);
    const bool ok = xTaskGetCurrentTaskHandle() == drawButtonTaskHandle &&
                    radBleServer.openPairingWindow();
    windowOpenedOk.store(ok);
    ESP_LOGI(BLE_PAIRING_TAG, "pairing page open, window %s, %d paired",
             ok ? "open" : "unavailable", radBleServer.pairingCount());
}

void blePairingEnd() {
    pageOpen.store(false);
    radBleServer.closePairingWindow();
}

void blePairingForgetAll() {
    const bool forgotten = radBleServer.forgetAllPairings();
    // A device that was connected keeps its encrypted link until it
    // disconnects; end it so nothing stays paired after "forget".
    NimBLEServer* server = NimBLEDevice::getServer();
    if (server != nullptr) {
        for (const uint16_t handle : server->getPeerDevices())
            server->disconnect(handle);
    }
    pendingFlags.fetch_or(forgotten ? FORGOTTEN : FORGET_FAILED);
}

void blePairingNoteCode(uint32_t code) {
    if (!pageOpen.load()) return;
    pendingCode.store(code);
    pendingFlags.fetch_or(CODE_SHOWN);
}

void blePairingNoteFinished(bool paired) {
    // This runs on the NimBLE host task, which also ran the pairing's P-256
    // work: its stack headroom here is the margin pairing leaves.
    Serial.printf(
        "[DTT] pairing %s, Bluetooth host stack headroom %u, internal RAM "
        "free %u largest %u\n",
        paired ? "ok" : "failed",
        static_cast<unsigned>(uxTaskGetStackHighWaterMark(nullptr)),
        static_cast<unsigned>(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)),
        static_cast<unsigned>(
            heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL)));
    if (!pageOpen.load()) return;
    pendingFlags.fetch_or(paired ? PAIRED : FAILED);
}

void blePairingNoteWindow(bool open) {
    if (!open && pageOpen.load()) pendingFlags.fetch_or(WINDOW_CLOSED);
}

void blePairingTask(void*) {
    blePairing::Model model;
    model.opened(windowOpenedOk.load(), millis());
    bool drawn = false;
    blePairing::Screen shown = blePairing::Screen::Waiting;
    uint32_t shownCode = 0;
    while (onPairingPage()) {
        const uint32_t now = millis();
        const uint32_t flags = pendingFlags.exchange(0);
        // Apply in the order the library reports them: a code, its result,
        // then the window closing after it.
        if (flags & CODE_SHOWN) model.showCode(pendingCode.load(), now);
        if (flags & FAILED) model.finished(false, now);
        if (flags & PAIRED) model.finished(true, now);
        if (flags & WINDOW_CLOSED) model.windowClosed(now);
        if (flags & FORGOTTEN) model.forgotten(true, now);
        if (flags & FORGET_FAILED) model.forgotten(false, now);

        const blePairing::Screen screen = model.screen(now);
        if (!drawn || screen != shown ||
            (screen == blePairing::Screen::Code && model.code() != shownCode)) {
            draw(screen, model.code());
            drawn = true;
            shown = screen;
            shownCode = model.code();
        }
        if (model.leave(now)) {
            stateMachine->process_event(done{});
            break;
        }
        vTaskDelay(pdMS_TO_TICKS(100));
    }
    Serial.printf("[DTT] pairing page closed, task stack headroom %u\n",
                  static_cast<unsigned>(uxTaskGetStackHighWaterMark(nullptr)));
    vTaskDelete(nullptr);
}

#endif
