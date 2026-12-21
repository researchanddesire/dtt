#include <unity.h>

#include <cstring>
#include <string>

// The native environment builds no application sources; this header is pure.
#include "../../src/pages/qrLink.h"
#include "helvB10HexWidths.h"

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

// Measured with u8g2_GetStrWidth itself (U8g2 2.36.12).
void test_widths_match_the_trainer_id_font() {
    TEST_ASSERT_EQUAL(46, helvB10::strWidth("111111"));
    TEST_ASSERT_EQUAL(47, helvB10::strWidth("000000"));
    TEST_ASSERT_EQUAL(51, helvB10::strWidth("7226AB"));
    TEST_ASSERT_EQUAL(53, helvB10::strWidth("AC4F19"));
    TEST_ASSERT_EQUAL(60, helvB10::strWidth("DBDA3B"));
    TEST_ASSERT_EQUAL(66, helvB10::strWidth("CDCDCD"));
}

// rad-app#3515: "DBDA3B" was 80 pixels wide in the font used before (helvB14)
// and covered columns 53 to 57 of the code, which then could not be read.
// Every ID starts and ends with some digit; the four between only add their
// advance, so four of each digit stand for every mix of them.
void test_every_trainer_id_stays_clear_of_the_code() {
    int widest = 0;
    for (const char first : std::string(helvB10::HEX_DIGITS)) {
        for (const char middle : std::string(helvB10::HEX_DIGITS)) {
            for (const char last : std::string(helvB10::HEX_DIGITS)) {
                const std::string id = first + std::string(4, middle) + last;
                TEST_ASSERT_EQUAL(qrLink::SHORT_ID_LENGTH, id.size());
                const int width = helvB10::strWidth(id);
                const int x = qrLink::trainerIdX(width);
                TEST_ASSERT_GREATER_OR_EQUAL_MESSAGE(
                    qrLink::CODE_WIDTH + qrLink::TEXT_GAP, x, id.c_str());
                TEST_ASSERT_LESS_OR_EQUAL_MESSAGE(qrLink::DISPLAY_WIDTH,
                                                  x + width, id.c_str());
                if (width > widest) widest = width;
            }
        }
    }
    TEST_ASSERT_EQUAL(66, widest);
}

void test_the_trainer_id_is_centred_beside_the_code() {
    TEST_ASSERT_EQUAL(58, qrLink::CODE_WIDTH);
    TEST_ASSERT_EQUAL(63, qrLink::trainerIdX(60));
    TEST_ASSERT_EQUAL(60, qrLink::trainerIdX(66));
}

// Whatever is stored as the ID, the code keeps its gap.
void test_a_wide_trainer_id_never_reaches_the_code() {
    for (int width = 0; width <= 300; ++width) {
        TEST_ASSERT_GREATER_OR_EQUAL(qrLink::CODE_WIDTH + qrLink::TEXT_GAP,
                                     qrLink::trainerIdX(width));
    }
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
    RUN_TEST(test_widths_match_the_trainer_id_font);
    RUN_TEST(test_every_trainer_id_stays_clear_of_the_code);
    RUN_TEST(test_the_trainer_id_is_centred_beside_the_code);
    RUN_TEST(test_a_wide_trainer_id_never_reaches_the_code);
    return UNITY_END();
}
