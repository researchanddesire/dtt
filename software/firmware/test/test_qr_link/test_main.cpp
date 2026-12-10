#include <unity.h>

#include <cstring>
#include <string>

// The native environment builds no application sources; this header is pure.
#include "../../src/pages/qrLink.h"

void setUp() {}
void tearDown() {}

namespace {

const char PRODUCTION[] = "https://dashboard.researchanddesire.com";
const char STAGING[] = "https://staging.researchanddesire.com";
const char SHORT_ID[] = "7226Ab";

size_t pairingLinkLength(const char *origin) {
    return (std::string(origin) + DTT_PAIRING_PATH + SHORT_ID).size();
}

}  // namespace

// Measured with the encoder itself (ricmoo/QRCode 0.0.1, version 3, level L):
// every text up to 53 bytes decodes, none from 54 bytes does.
void test_a_version_3_code_holds_53_bytes() {
    TEST_ASSERT_TRUE(qrLink::fits(0));
    TEST_ASSERT_TRUE(qrLink::fits(53));
    TEST_ASSERT_FALSE(qrLink::fits(54));
    TEST_ASSERT_FALSE(qrLink::fits(64));
}

// 29 modules at two pixels each is the largest code the 64-row display shows.
void test_the_code_fits_the_display() {
    TEST_ASSERT_EQUAL(29, qrLink::MODULES);
    TEST_ASSERT_LESS_OR_EQUAL(64, qrLink::MODULES * 2);
    TEST_ASSERT_GREATER_THAN(64, (4 * (qrLink::SYMBOL_VERSION + 1) + 17) * 2);
}

void test_the_short_id_is_six_characters() {
    TEST_ASSERT_EQUAL(qrLink::SHORT_ID_LENGTH, std::strlen(SHORT_ID));
}

void test_the_production_pairing_link_fits() {
    TEST_ASSERT_EQUAL(50, pairingLinkLength(PRODUCTION));
    TEST_ASSERT_TRUE(qrLink::fits(pairingLinkLength(PRODUCTION)));
    TEST_ASSERT_TRUE(qrLink::pairingLinkFits(
        "https://dashboard.researchanddesire.com" DTT_PAIRING_PATH));
}

void test_the_staging_pairing_link_fits() {
    TEST_ASSERT_EQUAL(48, pairingLinkLength(STAGING));
    TEST_ASSERT_TRUE(qrLink::pairingLinkFits(
        "https://staging.researchanddesire.com" DTT_PAIRING_PATH));
}

// rad-app#3157: production Trainers drew this link, 63 bytes, in a symbol
// that holds 53, and the code could not be scanned.
void test_the_link_this_replaces_did_not_fit() {
    const std::string old =
        std::string(PRODUCTION) + "/app/settings?dtt=" + SHORT_ID;
    TEST_ASSERT_EQUAL(63, old.size());
    TEST_ASSERT_FALSE(qrLink::fits(old.size()));
    TEST_ASSERT_FALSE(qrLink::pairingLinkFits(
        "https://dashboard.researchanddesire.com/app/settings?dtt="));
}

// The setup page's Wi-Fi code carries a 16-character password
// (wifi_service.cpp).
void test_the_wifi_setup_text_fits() {
    const std::string wifi = std::string("WIFI:T:WPA;S:Trainer Setup;P:") +
                             std::string(16, 'a') + ";;";
    TEST_ASSERT_EQUAL(47, wifi.size());
    TEST_ASSERT_TRUE(qrLink::fits(wifi.size()));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_a_version_3_code_holds_53_bytes);
    RUN_TEST(test_the_code_fits_the_display);
    RUN_TEST(test_the_short_id_is_six_characters);
    RUN_TEST(test_the_production_pairing_link_fits);
    RUN_TEST(test_the_staging_pairing_link_fits);
    RUN_TEST(test_the_link_this_replaces_did_not_fit);
    RUN_TEST(test_the_wifi_setup_text_fits);
    return UNITY_END();
}
