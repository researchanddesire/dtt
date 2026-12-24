"""Compile actual vendored portal wait/save methods with synthetic clock/Wi-Fi."""

import pathlib
import re
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[2]


def method(source, signature):
    start = source.index(signature)
    body = source.index("{", start)
    depth = 1
    end = body + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def constants(source, names):
    """Copy the named PROGMEM string constants from a vendored header."""
    definitions = []
    for name in names:
        match = re.search(
            r"(?:constexpr|const) char %s\[\] PROGMEM\s*=\s*((?:\s*\"(?:[^\"\\]|\\.)*\")+)\s*;"
            % re.escape(name), source)
        if not match:
            raise AssertionError(f"{name} is not defined")
        definitions.append(f"const char {name}[] = {match.group(1)};")
    return "\n".join(definitions) + "\n"


HARNESS = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <memory>
#include <string>
#include "PortalSafety.h"

constexpr uint8_t WL_IDLE_STATUS = 0;
constexpr uint8_t WL_CONNECTED = 3;
constexpr uint8_t WL_CONNECT_FAILED = 4;
uint32_t clockMs = 0;
uint32_t millis() { return clockMs; }
void delay(uint32_t amount) { clockMs += amount; }
struct SyntheticWifi {
    int sdkWaits = 0;
    bool scheduledConnection = false;
    uint32_t connectsAt = 0;
    uint8_t status() {
        return scheduledConnection && clockMs >= connectsAt
            ? WL_CONNECTED : WL_IDLE_STATUS;
    }
    uint8_t waitForConnectResult() { ++sdkWaits; return WL_CONNECTED; }
} WiFi;
struct SyntheticServer {
    uint32_t address;
    uint16_t port;
    SyntheticServer(uint32_t address, uint16_t port): address(address), port(port) {}
    explicit SyntheticServer(uint16_t port): address(0), port(port) {}
    void handleClient() {}
};
struct SyntheticDns { void processNextRequest() {} };
class WiFiManager {
public:
    bool configPortalActive = true;
    uint32_t _configPortalAbsoluteStart = 0;
    uint32_t _configPortalTimeout = 300000;
    bool connect = true;
    bool _enableCaptivePortal = false;
    uint32_t _cpclosedelay = 2000;
    std::string _ssid = "synthetic";
    std::string _pass = "synthetic";
    bool _connectonsave = true;
    bool _disableConfigPortal = true;
    bool _shouldBreakAfterConfig = false;
    uint32_t connectAdvance = 0;
    uint8_t connectResult = WL_CONNECTED;
    int shutdowns = 0;
    int callbacks = 0;
    int connections = 0;
    int disabledStation = 0;
    std::function<void()> _savewificallback = [&] { ++callbacks; };
    std::unique_ptr<SyntheticServer> server{new SyntheticServer(80)};
    std::unique_ptr<SyntheticDns> dnsServer{new SyntheticDns};
    bool configPortalHasTimeout() {
        return configPortalActive && _configPortalTimeout > 0 &&
            portal_safety::remaining(_configPortalAbsoluteStart,
                                     _configPortalTimeout, clockMs) == 0;
    }
    bool shutdownConfigPortal() {
        ++shutdowns;
        configPortalActive = false;
        return true;
    }
    uint8_t connectWifi(const std::string&, const std::string&, bool) {
        ++connections;
        clockMs += connectAdvance;
        return connectResult;
    }
    bool WiFi_enableSTA(bool enabled) {
        if (!enabled) ++disabledStation;
        return true;
    }
    uint8_t waitForConnectResult(uint32_t timeout);
    uint8_t processConfigPortal();
};
"""

CASES = r"""
int main(int argc, char **argv) {
    assert(argc == 2);
    const int test = std::atoi(argv[1]);
    WiFiManager wm;
    switch (test) {
    case 0: {
        const auto captive = portal_safety::makeServer<SyntheticServer>(true, 0xc0a80401U, 80);
        const auto standalone = portal_safety::makeServer<SyntheticServer>(false, 0xc0a80401U, 80);
        assert(captive->address == 0xc0a80401U && captive->port == 80);
        assert(standalone->address == 0 && standalone->port == 80);
        break;
    }
    case 1:
        clockMs = 299950;
        assert(wm.waitForConnectResult(0) == WL_CONNECT_FAILED);
        assert(clockMs == 300000 && WiFi.sdkWaits == 0);
        break;
    case 2:
        clockMs = 299850;
        WiFi.scheduledConnection = true;
        WiFi.connectsAt = 299900;
        assert(wm.waitForConnectResult(0) == WL_CONNECTED);
        assert(clockMs < 300000 && WiFi.sdkWaits == 0);
        break;
    case 3:
        clockMs = 299500;
        assert(wm.waitForConnectResult(10) == WL_IDLE_STATUS);
        assert(clockMs == 299510);
        break;
    case 4:
        wm._configPortalAbsoluteStart = UINT32_MAX - 100;
        wm._configPortalTimeout = 300;
        clockMs = UINT32_MAX - 50;
        assert(wm.waitForConnectResult(0) == WL_CONNECT_FAILED);
        assert(uint32_t(clockMs - wm._configPortalAbsoluteStart) == 300);
        break;
    case 5:
        wm.configPortalActive = false;
        assert(wm.waitForConnectResult(0) == WL_CONNECTED);
        assert(WiFi.sdkWaits == 1);
        break;
    case 6:
        clockMs = 299900;
        wm.connectAdvance = 250;
        WiFi.scheduledConnection = true;
        WiFi.connectsAt = 300000;
        assert(wm.processConfigPortal() == WL_CONNECT_FAILED);
        assert(wm.callbacks == 0 && wm.shutdowns == 1);
        assert(wm.disabledStation == 0);
        assert(WiFi.status() == WL_CONNECTED);
        break;
    case 7:
        clockMs = 299900;
        wm._enableCaptivePortal = true;
        assert(wm.processConfigPortal() == WL_CONNECT_FAILED);
        assert(clockMs == 300000 && wm.connections == 0);
        assert(wm.callbacks == 0 && wm.shutdowns == 1);
        break;
    case 8:
        clockMs = 299500;
        wm.connectAdvance = 100;
        assert(wm.processConfigPortal() == WL_CONNECTED);
        assert(wm.callbacks == 1 && wm.shutdowns == 1);
        break;
    case 9:
        clockMs = 1000;
        wm.connectResult = WL_CONNECT_FAILED;
        assert(wm.processConfigPortal() == WL_IDLE_STATUS);
        assert(wm.disabledStation == 1 && wm.shutdowns == 0);
        assert(wm.callbacks == 0);
        break;
    default: assert(false);
    }
}
"""


SAVE_HARNESS = r"""
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <utility>
#include <vector>
#include "PortalSafety.h"

#define FPSTR(value) (value)
#define F(value) (value)
using boolean = bool;

class String : public std::string {
public:
    String() = default;
    String(const char *value) : std::string(value) {}
    String(std::string value) : std::string(std::move(value)) {}
    void replace(const String &from, const String &to) {
        for (size_t at = find(from); at != npos; at = find(from, at + to.size()))
            std::string::replace(at, from.size(), to);
    }
};

enum HTTPMethod { HTTP_GET, HTTP_POST };

struct SyntheticServer {
    HTTPMethod requestMethod = HTTP_POST;
    std::vector<std::pair<String, String>> args;
    std::vector<String> headers;
    int status = 0;
    String body;
    HTTPMethod method() const { return requestMethod; }
    String arg(const String &name) const {
        for (const auto &entry : args)
            if (entry.first == name) return entry.second;
        return "";
    }
    bool hasArg(const String &name) const { return !arg(name).empty(); }
    void sendHeader(const String &name, const String &, bool = false) {
        headers.push_back(name);
    }
    void send(int code, const String &, const String &content) {
        status = code;
        body = content;
    }
};
"""

SAVE_MANAGER = r"""
class WiFiManager {
public:
    std::unique_ptr<SyntheticServer> server{new SyntheticServer};
    char _saveToken[portal_safety::SAVE_TOKEN_LENGTH + 1] = {};
    String _ssid;
    String _pass;
    String _sta_static_ip;
    String _sta_static_gw;
    String _sta_static_sn;
    String _sta_static_dns;
    bool connect = false;
    bool expired = false;
    bool _showPassword = false;
    int requests = 0;
    bool configPortalHasTimeout() { return expired; }
    void handleRequest() { ++requests; }
    template <typename T>
    bool optionalIPFromString(T *target, const char *value) {
        *target = value;
        return true;
    }
    String WiFi_SSID(bool = true) const { return "saved"; }
    String WiFi_psk(bool = true) const { return ""; }
    bool WiFi_scanNetworks(bool, bool) { return true; }
    String getScanItemOut() { return ""; }
    String htmlEntities(String value, bool = false) { return value; }
    void reportStatus(String &) {}
    String getHTTPHead(const String &title) { return "<title>" + title + "</title>"; }
    void HTTPSend(const String &content) { server->send(200, "text/html", content); }
    void handleWifi(boolean scan);
    void handleWifiSave();
};
"""

SAVE_CASES = r"""
void post(WiFiManager &wm, HTTPMethod method, const char *token) {
    wm.server->requestMethod = method;
    wm.server->args = {{"s", "home"}, {"p", "secret"}, {"ip", "10.0.0.9"},
                       {"gw", "10.0.0.1"}, {"sn", "255.255.255.0"},
                       {"dns", "10.0.0.53"}};
    if (token) wm.server->args.push_back({"token", token});
    wm.handleWifiSave();
}

void refused(const WiFiManager &wm) {
    assert(wm.server->status == 403);
    assert(!wm.connect && wm._ssid.empty() && wm._pass.empty());
    assert(wm.requests == 0);
}

int main(int argc, char **argv) {
    assert(argc == 2);
    const int test = std::atoi(argv[1]);
    WiFiManager wm;
    const uint8_t entropy[portal_safety::SAVE_TOKEN_BYTES] = {
        0x00, 0x01, 0x23, 0x45, 0x67, 0x89, 0xab, 0xcd,
        0xef, 0xfe, 0xdc, 0xba, 0x98, 0x76, 0x54, 0x32};
    portal_safety::formatToken(entropy, wm._saveToken);
    const String token = wm._saveToken;
    switch (test) {
    case 0: {
        char expected[portal_safety::SAVE_TOKEN_LENGTH + 1] = {};
        for (size_t index = 0; index < sizeof(entropy); ++index)
            std::snprintf(expected + 2 * index, 3, "%02x", entropy[index]);
        assert(token == expected);
        assert(portal_safety::tokenMatches(wm._saveToken, token.c_str(), token.size()));
        break;
    }
    case 1:
        wm.server->requestMethod = HTTP_GET;
        wm.handleWifi(true);
        assert(wm.server->status == 200);
        assert(wm.server->body.find("<form method='POST' action='wifisave'>") != String::npos);
        assert(wm.server->body.find("<input type='hidden' name='token' value='" + token + "'>") != String::npos);
        assert(wm.server->body.find("name='ip'") == String::npos);
        assert(wm.server->body.find("name='dns'") == String::npos);
        break;
    case 2:
        post(wm, HTTP_POST, token.c_str());
        assert(wm.server->status == 200 && wm.connect && wm.requests == 1);
        assert(wm._ssid == "home" && wm._pass == "secret");
        assert(wm._sta_static_ip.empty() && wm._sta_static_gw.empty());
        assert(wm._sta_static_sn.empty() && wm._sta_static_dns.empty());
        assert(wm.server->headers.empty());
        break;
    case 3:
        post(wm, HTTP_POST, nullptr);
        refused(wm);
        break;
    case 4: {
        String other = token;
        other[0] = other[0] == 'f' ? 'e' : 'f';
        post(wm, HTTP_POST, other.c_str());
        refused(wm);
        break;
    }
    case 5:
        post(wm, HTTP_GET, token.c_str());
        refused(wm);
        break;
    case 6:
        post(wm, HTTP_POST, (token + "0").c_str());
        refused(wm);
        post(wm, HTTP_POST, token.substr(0, 31).c_str());
        refused(wm);
        break;
    case 7:
        std::memset(wm._saveToken, 0, sizeof(wm._saveToken));
        post(wm, HTTP_POST, "");
        refused(wm);
        post(wm, HTTP_POST, token.c_str());
        refused(wm);
        break;
    case 8:
        wm.expired = true;
        post(wm, HTTP_POST, token.c_str());
        refused(wm);
        assert(wm.server->body == "Setup session expired");
        break;
    default: assert(false);
    }
}
"""

SAVE_CONSTANTS = (
    "S_token", "T_v", "T_p", "S_passph", "S_titlewifi", "S_titlewifisaved",
    "S_titlewifisettings", "HTTP_FORM_START", "HTTP_FORM_TOKEN",
    "HTTP_FORM_WIFI", "HTTP_FORM_WIFI_END", "HTTP_FORM_END", "HTTP_SCAN_LINK",
    "HTTP_SAVED", "HTTP_END",
)


# The Trainer's own side of a setup: its page task, what it does when the
# network was saved, and the rows of its state table (rad-app#3773). The
# wearer's phone is a list of saves; the portal is the vendored one above.
FINISH_HARNESS = r"""
#include <cstdio>
#include <cstring>
#include <vector>
#include "boost/sml.hpp"
#define RAD_SERVER "https://dashboard.researchanddesire.com"
#include "constants/strings.h"
#include "state/events.hpp"
namespace sml = boost::sml;
using namespace sml;

struct String : std::string {
    using std::string::string;
    String() = default;
    String(std::string value) : std::string(std::move(value)) {}
    String substring(size_t from, size_t to = npos) const {
        return substr(from, to == npos ? npos : to - from);
    }
};
struct TextPage { String url, title, content, rightFooter; };
const TextPage wifiSetupPage{PAGE_WIFI_URL, "", PAGE_WIFI_CONTENT,
                             PAGE_WIFI_RIGHT_FOOTER};
std::vector<TextPage> codePages, textPages;
void drawQRCodePage(const TextPage &page) { codePages.push_back(page); }
void drawTextPage(const TextPage &page) { textPages.push_back(page); }
void esp_fill_random(void *data, size_t size) { std::memset(data, 0x5a, size); }
constexpr int pdMS_TO_TICKS(int ms) { return ms; }
void vTaskDelay(int ms) { delay(ms); }
constexpr int WIFI_MANAGER_PORTAL_TIMEOUT = 300;

struct Restart {};
constexpr auto espRestart = []() { throw Restart{}; };
constexpr auto drawPage = [](const TextPage *) { return []() {}; };
constexpr auto startTask = [](auto...) { return []() {}; };
void processWifiTask(void *) {}
constexpr char processWifiTaskName[] = "wifi";
void *processWifiTaskHandle = nullptr;
constexpr int RUNTIME_TASK_STACK_MULTIPLIER = 8;

struct Machine {
    auto operator()() const {
        return make_transition_table(
            *"init.idle"_s + event<button_long_pressed> = "wifiSettings"_s,
            "provisioning.wifiSettings"_s = X,
            @ROWS@
            "update"_s = X
        );
    }
};
sml::sm<Machine> *stateMachine = nullptr;

struct Save { uint32_t atMs; bool rightPassword; uint32_t takesMs; };
struct Setup : WiFiManager {
    std::vector<Save> saves;
    void setSaveConfigCallback(std::function<void()> callback) {
        _savewificallback = std::move(callback);
    }
    void startConfigPortal(const char *, const char *) {
        configPortalActive = true;
        connect = false;
        _configPortalAbsoluteStart = clockMs;
    }
    bool getConfigPortalActive() const { return configPortalActive; }
    void stopConfigPortal() { shutdownConfigPortal(); }
    void process() {
        if (!configPortalActive) return;
        if (!saves.empty() && clockMs >= saves.front().atMs) {
            connect = true;
            connectAdvance = saves.front().takesMs;
            connectResult = saves.front().rightPassword ? WL_CONNECTED
                                                        : WL_CONNECT_FAILED;
            saves.erase(saves.begin());
        }
        processConfigPortal();
    }
} wm;
"""

FINISH_CASES = r"""
// Runs the page's task until it ends or the Trainer restarts.
bool restartsDuringSetup(std::vector<Save> saves) {
    wm.saves = std::move(saves);
    wm._enableCaptivePortal = true;
    @CALLBACK@
    stateMachine->process_event(button_long_pressed{});
    assert(stateMachine->is("wifiSettings"_s));
    try {
        runWifiSetup();
    } catch (const Restart &) {
        return true;
    }
    return false;
}

bool restartsOnAPress() {
    try {
        stateMachine->process_event(button_pressed{});
    } catch (const Restart &) {
        return true;
    }
    return false;
}

void setupIsClosed() {
    assert(clockMs >= 300000 && !wm.configPortalActive);
    assert(textPages.size() == 1);
    assert(textPages[0].title == PAGE_WIFI_CLOSED_TITLE);
    assert(textPages[0].content == PAGE_WIFI_CLOSED_CONTENT);
    assert(textPages[0].url.empty());
    assert(textPages[0].rightFooter == "Restart");
    assert(restartsOnAPress());
}

int main(int argc, char **argv) {
    assert(argc == 2);
    sml::sm<Machine> machine;
    stateMachine = &machine;
    switch (std::atoi(argv[1])) {
    case 0:  // the right password
        assert(restartsDuringSetup({{60000, true, 4000}}));
        assert(codePages.size() == 1 && textPages.empty());
        assert(clockMs < 70000);
        break;
    case 1:  // a wrong one first: the network stays open for another try
        assert(restartsDuringSetup({{60000, false, 10000}, {120000, true, 4000}}));
        assert(codePages.size() == 1 && textPages.empty());
        assert(clockMs > 120000 && clockMs < 130000);
        break;
    case 2:  // nobody uses it
        assert(!restartsDuringSetup({}));
        setupIsClosed();
        break;
    case 3:  // saved so late that the five minutes ran out on the way
        assert(!restartsDuringSetup({{297000, true, 4000}}));
        setupIsClosed();
        break;
    default: assert(false);
    }
}
"""


def compile_harness(directory, name, text):
    source = directory / f"{name}.cpp"
    source.write_text(text)
    binary = directory / name
    subprocess.run(
        ["c++", "-std=c++17", "-fsanitize=address,undefined",
         "-fno-omit-frame-pointer", "-I", str(ROOT / "lib/WiFiManager"),
         "-I", str(ROOT / "include"), "-I", str(ROOT / "src"),
         str(source), "-o", str(binary)],
        check=True, capture_output=True, text=True,
    )
    return binary


class PortalSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        library = ROOT / "lib/WiFiManager"
        source = (library / "WiFiManager.cpp").read_text()
        strings = (library / "wm_consts.h").read_text() + (library / "wm_strings.h").read_text()
        cls.directory = tempfile.TemporaryDirectory(prefix="dtt-wifi-portal-")
        directory = pathlib.Path(cls.directory.name)
        cls.binary = compile_harness(
            directory, "portal",
            HARNESS
            + method(source, "uint8_t WiFiManager::waitForConnectResult(uint32_t timeout)")
            + method(source, "uint8_t WiFiManager::processConfigPortal()")
            + CASES)
        cls.save_binary = compile_harness(
            directory, "save",
            SAVE_HARNESS + constants(strings, SAVE_CONSTANTS) + SAVE_MANAGER
            + method(source, "void WiFiManager::handleWifi(boolean scan)")
            + method(source, "void WiFiManager::handleWifiSave()")
            + SAVE_CASES)
        service = (ROOT / "src/services/wifi_service.cpp").read_text(encoding="utf-8")
        machine = (ROOT / "src/state/machine.h").read_text(encoding="utf-8")
        rows = machine[machine.index('"wifiSettings"_s + on_entry<_>'):]
        rows = rows[:rows.index('"update"_s + on_entry<_>')]
        callback = service[service.index("wm.setSaveConfigCallback("):]
        callback = callback[:callback.index("\n    });") + 8]
        cls.finish_binary = compile_harness(
            directory, "finish",
            HARNESS
            + method(source, "uint8_t WiFiManager::processConfigPortal()")
            + FINISH_HARNESS.replace("@ROWS@", rows)
            + method(service, "void runWifiSetup()")
            + FINISH_CASES.replace("@CALLBACK@", callback))

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_captive_binding_and_standalone_compatibility(self):
        self.run_case(0)

    def test_default_wait_cannot_exceed_portal_deadline(self):
        self.run_case(1)

    def test_successful_connection_before_deadline(self):
        self.run_case(2)

    def test_shorter_explicit_connection_timeout(self):
        self.run_case(3)

    def test_millisecond_rollover(self):
        self.run_case(4)

    def test_standalone_wait_keeps_sdk_behavior(self):
        self.run_case(5)

    def test_late_connection_preserved_without_save_callback(self):
        self.run_case(6)

    def test_captive_delay_cannot_start_connection_after_expiry(self):
        self.run_case(7)

    def test_successful_save_before_deadline(self):
        self.run_case(8)

    def test_failed_captive_connection_disables_station_before_serving_requests(self):
        self.run_case(9)

    def test_session_token_is_hex_and_matches_itself(self):
        self.run_save_case(0)

    def test_form_carries_the_session_token_without_address_fields(self):
        self.run_save_case(1)

    def test_save_with_session_token_ignores_address_fields(self):
        self.run_save_case(2)

    def test_save_without_token_is_refused(self):
        self.run_save_case(3)

    def test_save_with_another_token_is_refused(self):
        self.run_save_case(4)

    def test_save_by_get_is_refused(self):
        self.run_save_case(5)

    def test_save_with_longer_or_shorter_token_is_refused(self):
        self.run_save_case(6)

    def test_save_without_a_session_is_refused(self):
        self.run_save_case(7)

    def test_save_after_expiry_is_refused(self):
        self.run_save_case(8)

    def test_session_token_is_made_and_cleared_with_the_portal(self):
        source = (ROOT / "lib/WiFiManager/WiFiManager.cpp").read_text()
        setup = method(source, "void WiFiManager::setupHTTPServer()")
        self.assertIn("esp_fill_random(entropy, sizeof(entropy));", setup)
        self.assertIn("portal_safety::formatToken(entropy, _saveToken);", setup)
        shutdown = method(source, "bool WiFiManager::shutdownConfigPortal()")
        self.assertIn("memset(_saveToken, 0, sizeof(_saveToken));", shutdown)
        headers = source + (ROOT / "lib/WiFiManager/wm_consts.h").read_text()
        self.assertFalse("Access-Control-Allow-Origin" in headers,
                         "the setup portal sends no cross-origin headers")

    def test_the_trainer_restarts_once_its_network_is_saved(self):
        self.run_finish_case(0)

    def test_a_wrong_password_keeps_the_setup_open(self):
        self.run_finish_case(1)

    def test_an_unused_setup_closes_and_a_press_starts_again(self):
        self.run_finish_case(2)

    def test_a_save_that_came_too_late_closes_the_setup(self):
        self.run_finish_case(3)

    def run_case(self, case):
        subprocess.run([str(self.binary), str(case)], check=True,
                       capture_output=True, text=True)

    def run_save_case(self, case):
        subprocess.run([str(self.save_binary), str(case)], check=True,
                       capture_output=True, text=True)

    def run_finish_case(self, case):
        subprocess.run([str(self.finish_binary), str(case)], check=True,
                       capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
