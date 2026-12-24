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
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <memory>
#include <new>
#include <string>
#include "PortalSafety.h"
#include "WifiJoin.h"

using boolean = bool;
constexpr uint8_t WL_IDLE_STATUS = 0;
constexpr uint8_t WL_CONNECTED = 3;
constexpr uint8_t WL_CONNECT_FAILED = 4;
uint32_t clockMs = 0;
uint32_t millis() { return clockMs; }
void delay(uint32_t amount) { clockMs += amount; }
#define log_e(message) assert(!message)

using esp_err_t = int;
constexpr esp_err_t ESP_OK = 0;
constexpr esp_err_t ESP_FAIL = -1;
constexpr uint8_t WIFI_REASON_UNSPECIFIED = 1;
enum wifi_interface_t { WIFI_IF_STA };
enum wifi_storage_t { WIFI_STORAGE_FLASH, WIFI_STORAGE_RAM };
struct wifi_sta_config_t {
    uint8_t ssid[32];
    uint8_t password[64];
    struct { int8_t rssi; } threshold;
};
union wifi_config_t { wifi_sta_config_t sta; };

wifi_config_t network(const char *name, const char *password) {
    wifi_config_t config{};
    std::memcpy(config.sta.ssid, name, std::strlen(name));
    std::memcpy(config.sta.password, password, std::strlen(password));
    config.sta.threshold.rssi = -127;
    return config;
}
bool holds(const wifi_config_t &config, const char *name, const char *password) {
    const wifi_config_t expected = network(name, password);
    return !std::memcmp(config.sta.ssid, expected.sta.ssid, 32) &&
           !std::memcmp(config.sta.password, expected.sta.password, 64);
}

// How the router answers a login.
struct Login { bool joins; uint8_t reason; uint32_t takesMs; };

// The Wi-Fi driver as the setup uses it: one network in RAM, one in its flash.
// It leaves out the flash when it is given the network it has in RAM.
struct SyntheticWifi {
    int sdkWaits = 0;
    bool scheduledConnection = false;
    uint32_t connectsAt = 0;
    wifi_config_t ram = network("Old home", "old password");
    wifi_config_t flash = ram;
    wifi_storage_t storage = WIFI_STORAGE_FLASH;
    bool station = false;
    bool autoReconnect = true;
    bool loggingIn = false;
    uint32_t loginEndsAt = 0;
    int logins = 0;
    int busy = 0;           // refuses a network this many times
    bool refusesLogins = false;
    Login router{true, 0, 4000};
    uint8_t status() {
        if (loggingIn && router.joins && clockMs >= loginEndsAt) return WL_CONNECTED;
        return scheduledConnection && clockMs >= connectsAt
            ? WL_CONNECTED : WL_IDLE_STATUS;
    }
    uint8_t waitForConnectResult() { ++sdkWaits; return WL_CONNECTED; }
    void setAutoReconnect(bool on) { autoReconnect = on; }
    esp_err_t take(const wifi_config_t &config) {
        if (!station) return ESP_FAIL;
        if (busy > 0) { --busy; return ESP_FAIL; }
        const bool known = !std::memcmp(&ram, &config, sizeof(config));
        ram = config;
        if (storage == WIFI_STORAGE_FLASH && !known) flash = config;
        return ESP_OK;
    }
    void begin(const char *name, const char *password, int, const uint8_t *,
               bool connect) {
        assert(!connect && std::strlen(name) <= 32 && std::strlen(password) <= 64);
        assert(take(network(name, password)) == ESP_OK);
    }
} WiFi;
esp_err_t esp_wifi_get_config(wifi_interface_t, wifi_config_t *config) {
    *config = WiFi.ram;
    return ESP_OK;
}
esp_err_t esp_wifi_set_config(wifi_interface_t, wifi_config_t *config) {
    return WiFi.take(*config);
}
esp_err_t esp_wifi_set_storage(wifi_storage_t storage) {
    WiFi.storage = storage;
    return ESP_OK;
}
esp_err_t esp_wifi_connect() {
    assert(WiFi.station && !WiFi.loggingIn);
    ++WiFi.logins;
    if (WiFi.refusesLogins) return ESP_FAIL;
    WiFi.loggingIn = true;
    WiFi.loginEndsAt = clockMs + WiFi.router.takesMs;
    return ESP_OK;
}

int served = 0;  // passes in which the setup page answered
struct SyntheticServer {
    uint32_t address;
    uint16_t port;
    SyntheticServer(uint32_t address, uint16_t port): address(address), port(port) {}
    explicit SyntheticServer(uint16_t port): address(0), port(port) {}
    void handleClient() { ++served; }
};
struct SyntheticDns { void processNextRequest() {} };
class WiFiManager {
public:
    bool configPortalActive = true;
    bool webPortalActive = false;
    bool _configPortalIsBlocking = false;
    bool abort = false;
    uint32_t _configPortalAbsoluteStart = 0;
    uint32_t _configPortalTimeout = 300000;
    std::string _ssid;
    std::string _pass;
    bool _disableConfigPortal = true;
    WifiJoin _join;
    std::unique_ptr<wifi_config_t> _ownNetwork;
    std::atomic<uint8_t> _lostReason{WifiJoin::kNoReason};
    int shutdowns = 0;
    int callbacks = 0;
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
    bool WiFi_Disconnect() {
        WiFi.loggingIn = false;
        return true;
    }
    bool WiFi_enableSTA(bool enabled) {
        WiFi.station = enabled;
        if (!enabled) WiFi.loggingIn = false;
        return true;
    }
    uint8_t waitForConnectResult(uint32_t timeout);
    boolean process();
    uint8_t processConfigPortal();
    bool serviceJoin();
    bool startLogin();
    bool storeNewNetwork();
    void putOwnNetworkBack();
};

// A phone saves a network; the save handler itself is tested further down.
void save(WiFiManager &wm, const char *name, const char *password, Login login) {
    wm._ssid = name;
    wm._pass = password;
    WiFi.router = login;
    wm._join.ask(wm._pass.size(), clockMs);
}

// The driver reports that the router refused the login.
void hearDriver(WiFiManager &wm) {
    if (!WiFi.loggingIn || WiFi.router.joins || clockMs < WiFi.loginEndsAt) return;
    WiFi.loggingIn = false;
    wm._lostReason = WiFi.router.reason;
}
"""

CASES = r"""
// One pass of the setup page's task.
bool pass(WiFiManager &wm) {
    clockMs += 50;
    hearDriver(wm);
    return wm.process();
}

void keepsItsOwnNetwork(const WiFiManager &wm) {
    assert(holds(WiFi.flash, "Old home", "old password"));
    assert(holds(WiFi.ram, "Old home", "old password"));
    assert(WiFi.storage == WIFI_STORAGE_FLASH && WiFi.autoReconnect);
    assert(!WiFi.station && !wm._ownNetwork);
    assert(wm.callbacks == 0);
}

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
    case 6:  // the right password: stored once the Trainer is on the network
        clockMs = 1000;
        save(wm, "New home", "new password", {true, 0, 4000});
        while (!pass(wm)) {
            assert(holds(WiFi.flash, "Old home", "old password"));
            assert(wm.callbacks == 0 && clockMs < 60000);
        }
        assert(holds(WiFi.flash, "New home", "new password"));
        assert(WiFi.storage == WIFI_STORAGE_FLASH && WiFi.autoReconnect);
        assert(WiFi.logins == 1 && wm.callbacks == 1 && wm.shutdowns == 1);
        break;
    case 7:  // its own network has a new password
        clockMs = 1000;
        save(wm, "Old home", "new password", {true, 0, 4000});
        while (!pass(wm)) assert(clockMs < 60000);
        assert(holds(WiFi.flash, "Old home", "new password"));
        break;
    case 8: {  // it can't join: whatever the reason, it keeps what it had
        const struct { uint8_t reason; WifiJoin::Outcome outcome; } answers[] = {
            {WifiJoin::kNoHandshake, WifiJoin::Outcome::WrongPassword},
            {WifiJoin::kLoginFailed, WifiJoin::Outcome::WrongPassword},
            {WifiJoin::kNoNetwork, WifiJoin::Outcome::NotFound},
            {WIFI_REASON_UNSPECIFIED, WifiJoin::Outcome::NotJoined},
            {WifiJoin::kOwnLeaving, WifiJoin::Outcome::NotJoined}};
        for (const auto &answer : answers) {
            for (int busy = 0; busy < 3; ++busy) {
                clockMs = 1000;
                save(wm, "New home", "wrong password", {false, answer.reason, 4000});
                do {
                    assert(!pass(wm));
                    assert(holds(WiFi.flash, "Old home", "old password"));
                    // The driver may need a moment after the last login.
                    if (wm._join.outcome() == WifiJoin::Outcome::None) WiFi.busy = 0;
                } while (wm._join.running());
                assert(wm._join.outcome() == answer.outcome);
                // The page went on answering all the time.
                assert(served > 0 && wm.configPortalActive && wm.shutdowns == 0);
                keepsItsOwnNetwork(wm);
            }
        }
        break;
    }
    case 9:  // the driver takes its own network back only at the third time
        clockMs = 1000;
        save(wm, "New home", "wrong password", {false, WifiJoin::kNoHandshake, 4000});
        while (WiFi.logins < 2) assert(!pass(wm));
        WiFi.busy = 2;
        while (wm._join.running()) assert(!pass(wm));
        assert(wm._ownNetwork && WiFi.storage == WIFI_STORAGE_RAM);
        pass(wm);
        pass(wm);
        keepsItsOwnNetwork(wm);
        break;
    case 10:  // the driver takes no login at all
        clockMs = 1000;
        WiFi.refusesLogins = true;
        save(wm, "New home", "new password", {true, 0, 4000});
        while (wm._join.running()) assert(!pass(wm));
        assert(wm._join.outcome() == WifiJoin::Outcome::NotJoined);
        assert(WiFi.logins == 3);
        keepsItsOwnNetwork(wm);
        break;
    case 11: {  // nothing is served from the network the Trainer has joined
        clockMs = 1000;
        save(wm, "New home", "new password", {true, 0, 4000});
        bool joined = false;
        while (!joined) {
            const int before = served;
            joined = pass(wm);
            assert(served == before + (WiFi.status() == WL_CONNECTED ? 0 : 1));
        }
        break;
    }
    case 12: {  // saved in the last second: tried to its end, unattended
        clockMs = 299000;
        save(wm, "New home", "new password", {true, 0, 4000});
        bool joined = false;
        while (!joined) {
            const int before = served;
            joined = pass(wm);
            assert(clockMs < 300000 || served == before);
            assert(clockMs < 310000);
        }
        assert(clockMs > 300000);
        assert(wm.callbacks == 1 && wm.shutdowns == 1);
        assert(holds(WiFi.flash, "New home", "new password"));
        break;
    }
    case 13:  // the same with a wrong password: then the setup closes
        clockMs = 299000;
        save(wm, "New home", "wrong password", {false, WifiJoin::kNoHandshake, 4000});
        while (wm.configPortalActive) {
            const int before = served;
            assert(!pass(wm));
            assert(clockMs < 300000 || served == before);
            assert(clockMs < 335000);
        }
        assert(clockMs > 300000 && wm.shutdowns == 1);
        keepsItsOwnNetwork(wm);
        break;
    case 14:  // nobody saves anything
        while (wm.configPortalActive) assert(!pass(wm));
        assert(clockMs == 300000 && wm.shutdowns == 1 && WiFi.logins == 0);
        assert(holds(WiFi.flash, "Old home", "old password"));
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
#include "WifiJoin.h"

#define FPSTR(value) (value)
#define F(value) (value)
using boolean = bool;
uint32_t millis() { return 1000; }

struct wifi_sta_config_t {
    uint8_t ssid[32];
    uint8_t password[64];
};
struct wifi_config_t { wifi_sta_config_t sta; };

class String : public std::string {
public:
    String() = default;
    String(const char *value) : std::string(value) {}
    String(std::string value) : std::string(std::move(value)) {}
    void remove(size_t index) { if (index < size()) erase(index); }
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
    String _title = "Trainer";
    WifiJoin _join;
    std::unique_ptr<wifi_config_t> _ownNetwork;
    int loginsEnded = 0;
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
    String htmlEntities(String value, bool = false) {
        value.replace("<", "&lt;");
        return value;
    }
    bool WiFi_Disconnect() { ++loginsEnded; return true; }
    void reportStatus(String &) {}
    String getHTTPHead(const String &title) { return "<title>" + title + "</title>"; }
    void HTTPSend(const String &content) { server->send(200, "text/html", content); }
    void handleWifi(boolean scan);
    void handleWifiSave();
    void handleWifiJoin();
};
"""

SAVE_CASES = r"""
void post(WiFiManager &wm, HTTPMethod method, const char *token,
          const char *name = "home", const char *password = "secret12") {
    wm.server->requestMethod = method;
    wm.server->args = {{"s", name}, {"p", password}, {"ip", "10.0.0.9"},
                       {"gw", "10.0.0.1"}, {"sn", "255.255.255.0"},
                       {"dns", "10.0.0.53"}};
    if (token) wm.server->args.push_back({"token", token});
    wm.handleWifiSave();
}

void refused(const WiFiManager &wm) {
    assert(wm.server->status == 403);
    assert(!wm._join.running() && wm._ssid.empty() && wm._pass.empty());
    assert(wm.requests == 0);
}

bool says(const WiFiManager &wm, const char *text) {
    return wm.server->body.find(text) != String::npos;
}

// The page that waits for the Trainer asks again by itself; the page with the
// result does not, and leads back to the networks.
void waits(const WiFiManager &wm) {
    assert(wm.server->status == 200 && wm._join.running());
    assert(says(wm, "<strong>Connecting</strong>"));
    assert(says(wm, "<meta http-equiv='refresh' content='3;url=/wifijoin'>"));
    assert(!says(wm, "action='/wifi'"));
    assert(wm.server->headers == std::vector<String>{"Cache-Control"});
}

void tells(const WiFiManager &wm, const char *title, const char *help) {
    assert(wm.server->status == 200 && !wm._join.running());
    assert(says(wm, title) && says(wm, help) && !says(wm, "{"));
    assert(!says(wm, "http-equiv='refresh'"));
    assert(says(wm, "<form action='/wifi' method='get'>"));
}

// Every try ends with this reason.
void refuseLogins(WiFiManager &wm, uint8_t reason) {
    for (uint32_t now = 1000; wm._join.running(); now += 50)
        wm._join.next(false, reason, now);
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
        waits(wm);
        assert(says(wm, "joining <b>home</b>"));
        assert(wm._ssid == "home" && wm._pass == "secret12");
        assert(wm._sta_static_ip.empty() && wm._sta_static_gw.empty());
        assert(wm._sta_static_sn.empty() && wm._sta_static_dns.empty());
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
    case 9: {
        const struct { uint8_t reason; const char *title, *help; } answers[] = {
            {WifiJoin::kNoHandshake, S_wrongpassword, S_wrongpasswordhelp},
            {WifiJoin::kNoNetwork, S_notfoundnetwork, S_notfoundnetworkhelp},
            {1, S_notjoined, S_notjoinedhelp}};
        for (const auto &answer : answers) {
            post(wm, HTTP_POST, token.c_str());
            // The page asks for the result, which saves nothing.
            wm.server->requestMethod = HTTP_GET;
            wm.server->args = {{"s", "other"}, {"p", "other"}};
            wm.server->headers.clear();
            wm.handleWifiJoin();
            waits(wm);
            assert(wm._ssid == "home" && wm._pass == "secret12");
            refuseLogins(wm, answer.reason);
            wm.handleWifiJoin();
            tells(wm, answer.title, answer.help);
            wm.server->headers.clear();
        }
        break;
    }
    case 10:  // a password that no network has
        post(wm, HTTP_POST, token.c_str(), "home", "short");
        assert(wm._join.next(false, 0, 1050) == WifiJoin::Act::GiveUp);
        wm.handleWifiJoin();
        tells(wm, S_wrongpassword, S_wrongpasswordhelp);
        break;
    case 11: {  // the longest name and password, and longer ones
        const String name(std::string(32, 'n')), password(std::string(64, 'p'));
        post(wm, HTTP_POST, token.c_str(), name.c_str(), password.c_str());
        assert(wm._ssid == name && wm._pass == password);
        post(wm, HTTP_POST, token.c_str(), (name + "x").c_str(),
             (password + "x").c_str());
        assert(wm._ssid == name && wm._pass == password);
        break;
    }
    case 12:  // the name is shown as text
        post(wm, HTTP_POST, token.c_str(), "<script>", "secret12");
        assert(says(wm, "&lt;script>") && !says(wm, "<script>"));
        break;
    case 13:  // no network was chosen
        post(wm, HTTP_POST, token.c_str(), "", "");
        tells(wm, S_nonetwork, S_nonetworkhelp);
        // Only a password: it is for the network the Trainer has.
        post(wm, HTTP_POST, token.c_str(), "", "secret12");
        assert(wm._ssid == "saved" && wm._join.running());
        break;
    case 14:  // saved again while the Trainer tries the first one
        post(wm, HTTP_POST, token.c_str());
        assert(wm.loginsEnded == 0);
        wm._ownNetwork.reset(new wifi_config_t);
        post(wm, HTTP_POST, token.c_str(), "home", "another password");
        assert(wm.loginsEnded == 1 && wm._pass == "another password");
        assert(wm._join.running());
        break;
    default: assert(false);
    }
}
"""

SAVE_CONSTANTS = (
    "S_token", "T_v", "T_p", "T_n", "T_t", "S_passph", "S_titlewifi",
    "S_nonetwork", "S_nonetworkhelp", "S_wrongpassword", "S_wrongpasswordhelp",
    "S_notfoundnetwork", "S_notfoundnetworkhelp", "S_notjoined",
    "S_notjoinedhelp", "HTTP_FORM_START", "HTTP_FORM_TOKEN", "HTTP_FORM_WIFI",
    "HTTP_FORM_WIFI_END", "HTTP_FORM_END", "HTTP_SCAN_LINK", "HTTP_JOINING",
    "HTTP_NOT_JOINED", "HTTP_JOIN_AGAIN", "HTTP_END",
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

struct Save { uint32_t atMs; Login login; };
struct Setup : WiFiManager {
    std::vector<Save> saves;
    void setSaveConfigCallback(std::function<void()> callback) {
        _savewificallback = std::move(callback);
    }
    void startConfigPortal(const char *, const char *) {
        configPortalActive = true;
        _configPortalAbsoluteStart = clockMs;
    }
    bool getConfigPortalActive() const { return configPortalActive; }
    void stopConfigPortal() { shutdownConfigPortal(); }
    bool joining() const { return _join.running(); }
    WifiJoin::Outcome joinOutcome() const { return _join.outcome(); }
    void process() {
        if (!saves.empty() && clockMs >= saves.front().atMs) {
            save(*this, "New home", "new password", saves.front().login);
            saves.erase(saves.begin());
        }
        hearDriver(*this);
        WiFiManager::process();
    }
} wm;
"""

FINISH_CASES = r"""
// Runs the page's task until it ends or the Trainer restarts.
bool restartsDuringSetup(std::vector<Save> saves) {
    wm.saves = std::move(saves);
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

// What the Trainer's page said beside the code, one after the other, once the
// password of the setup network stood there.
void codePagesSaid(std::vector<std::pair<const char *, const char *>> texts) {
    assert(codePages.size() == texts.size() + 1);
    assert(codePages[0].title.empty());
    assert(codePages[0].content == "Password: 5A5A5A5A 5A5A5A5A");
    for (size_t index = 0; index < texts.size(); ++index) {
        const TextPage &page = codePages[index + 1];
        assert(page.title == texts[index].first);
        assert(page.content == texts[index].second);
    }
    // A phone that was dropped can come back at any time.
    for (const TextPage &page : codePages) {
        assert(page.url == "WIFI:T:WPA;S:Trainer Setup;P:5A5A5A5A5A5A5A5A;;");
        assert(page.rightFooter == "Restart");
    }
}

constexpr std::pair<const char *, const char *> kConnecting{
    "Connecting", "This can take half a minute"};
constexpr const char *kAgain = "Try again on your phone";

int main(int argc, char **argv) {
    assert(argc == 2);
    sml::sm<Machine> machine;
    stateMachine = &machine;
    switch (std::atoi(argv[1])) {
    case 0:  // the right password
        assert(restartsDuringSetup({{60000, {true, 0, 4000}}}));
        codePagesSaid({kConnecting});
        assert(textPages.empty() && clockMs < 70000);
        assert(holds(WiFi.flash, "New home", "new password"));
        break;
    case 1:  // a wrong one first: the page says so and stays open for another
        assert(restartsDuringSetup({
            {60000, {false, WifiJoin::kNoHandshake, 4000}},
            {120000, {true, 0, 4000}}}));
        codePagesSaid({kConnecting, {"Wrong password", kAgain}, kConnecting});
        assert(textPages.empty());
        assert(clockMs > 120000 && clockMs < 130000);
        break;
    case 2:  // nobody uses it
        assert(!restartsDuringSetup({}));
        codePagesSaid({});
        setupIsClosed();
        break;
    case 3:  // saved so late that the five minutes run out on the way
        assert(restartsDuringSetup({{297000, {true, 0, 4000}}}));
        codePagesSaid({kConnecting});
        assert(textPages.empty() && clockMs > 300000 && clockMs < 305000);
        assert(holds(WiFi.flash, "New home", "new password"));
        break;
    case 4:  // the same with a wrong password
        assert(!restartsDuringSetup(
            {{297000, {false, WifiJoin::kNoHandshake, 4000}}}));
        assert(holds(WiFi.flash, "Old home", "old password"));
        setupIsClosed();
        break;
    case 5:  // the other reasons
        assert(!restartsDuringSetup({
            {60000, {false, WifiJoin::kNoNetwork, 2500}},
            {120000, {false, WIFI_REASON_UNSPECIFIED, 2500}}}));
        codePagesSaid({kConnecting, {"Network not found", kAgain},
                       kConnecting, {"Can't connect", kAgain}});
        assert(holds(WiFi.flash, "Old home", "old password"));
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
         "-I", str(ROOT / "lib/WifiJoin/src"),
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
        process = "".join(method(source, signature) for signature in (
            "boolean WiFiManager::process()",
            "uint8_t WiFiManager::processConfigPortal()",
            "bool WiFiManager::serviceJoin()",
            "bool WiFiManager::startLogin()",
            "bool WiFiManager::storeNewNetwork()",
            "void WiFiManager::putOwnNetworkBack()"))
        cls.directory = tempfile.TemporaryDirectory(prefix="dtt-wifi-portal-")
        directory = pathlib.Path(cls.directory.name)
        cls.binary = compile_harness(
            directory, "portal",
            HARNESS
            + method(source, "uint8_t WiFiManager::waitForConnectResult(uint32_t timeout)")
            + process + CASES)
        cls.save_binary = compile_harness(
            directory, "save",
            SAVE_HARNESS + constants(strings, SAVE_CONSTANTS) + SAVE_MANAGER
            + method(source, "void WiFiManager::handleWifi(boolean scan)")
            + method(source, "void WiFiManager::handleWifiSave()")
            + method(source, "void WiFiManager::handleWifiJoin()")
            + SAVE_CASES)
        service = (ROOT / "src/services/wifi_service.cpp").read_text(encoding="utf-8")
        machine = (ROOT / "src/state/machine.h").read_text(encoding="utf-8")
        rows = machine[machine.index('"wifiSettings"_s + on_entry<_>'):]
        rows = rows[:rows.index('"update"_s + on_entry<_>')]
        callback = service[service.index("wm.setSaveConfigCallback("):]
        callback = callback[:callback.index("\n    });") + 8]
        cls.finish_binary = compile_harness(
            directory, "finish",
            HARNESS + process
            + FINISH_HARNESS.replace("@ROWS@", rows)
            + method(service, "const char* joinProblem(WifiJoin::Outcome outcome)")
            + method(service, "void drawWifiJoinPage(TextPage page)")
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

    def test_the_old_network_stays_stored_until_the_new_one_works(self):
        self.run_case(6)

    def test_a_new_password_for_its_own_network_is_stored(self):
        self.run_case(7)

    def test_a_network_that_refuses_leaves_the_old_one_in_place(self):
        self.run_case(8)

    def test_a_busy_driver_gets_the_old_network_back_later(self):
        self.run_case(9)

    def test_a_driver_that_takes_no_login_ends_the_try(self):
        self.run_case(10)

    def test_nothing_is_served_once_the_new_network_is_joined(self):
        self.run_case(11)

    def test_a_save_in_the_last_second_is_tried_without_serving_requests(self):
        self.run_case(12)

    def test_the_setup_closes_after_a_late_save_that_failed(self):
        self.run_case(13)

    def test_an_unused_portal_closes_at_its_limit(self):
        self.run_case(14)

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

    def test_the_phone_is_told_how_it_went(self):
        self.run_save_case(9)

    def test_a_password_too_short_is_told_as_a_wrong_one(self):
        self.run_save_case(10)

    def test_the_longest_name_and_password_are_kept_whole(self):
        self.run_save_case(11)

    def test_the_name_of_the_network_is_escaped(self):
        self.run_save_case(12)

    def test_a_save_without_a_name(self):
        self.run_save_case(13)

    def test_another_save_ends_the_login_that_runs(self):
        self.run_save_case(14)

    def test_the_trainer_and_the_phone_use_the_same_words(self):
        strings = (ROOT / "src/constants/strings.h").read_text(encoding="utf-8")
        phone = (ROOT / "lib/WiFiManager/wm_strings.h").read_text(encoding="utf-8")

        def text(source, name):
            return re.search(r"\b%s\b[^=;]*=\s*\"([^\"]*)\"" % name, source)[1]

        for page, answer in (("PAGE_WIFI_WRONG_PASSWORD_TITLE", "S_wrongpassword"),
                             ("PAGE_WIFI_NOT_FOUND_TITLE", "S_notfoundnetwork"),
                             ("PAGE_WIFI_NOT_JOINED_TITLE", "S_notjoined")):
            self.assertEqual(text(strings, page), text(phone, answer))
        self.assertIn("<strong>%s</strong>" % text(strings, "PAGE_WIFI_JOINING_TITLE"), phone)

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

    def test_a_wrong_password_is_told_and_keeps_the_setup_open(self):
        self.run_finish_case(1)

    def test_an_unused_setup_closes_and_a_press_starts_again(self):
        self.run_finish_case(2)

    def test_a_save_in_the_last_seconds_still_restarts_the_trainer(self):
        self.run_finish_case(3)

    def test_a_wrong_password_in_the_last_seconds_closes_the_setup(self):
        self.run_finish_case(4)

    def test_every_other_reason_is_told_on_the_page(self):
        self.run_finish_case(5)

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
