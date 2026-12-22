#ifndef TEXT_PAGES_H
#define TEXT_PAGES_H

#include <Arduino.h>

#include "constants/iconFonts.h"
#include "constants/strings.h"
#include "services/eeprom_service.h"
struct TextPage {
    String header = EMPTY_STRING;
    // https://github.com/olikraus/u8g2/wiki/fntgrpstreamline
    int icon = -1;
    String url = EMPTY_STRING;
    bool showTrainerId = false;
    String title = EMPTY_STRING;
    String tagline = EMPTY_STRING;
    String content = EMPTY_STRING;
    String leftFooter = EMPTY_STRING;
    String rightFooter = EMPTY_STRING;
    bool showButton = false;
    long timeout = 0;
    bool center = false;
    int x = 0;
    int y = 0;
};

// Pages drawn by the state machine. They are defined once, in TextPages.cpp:
// a definition here would build every page again in each file that includes
// this header (rad-app#3496).
extern const TextPage wifiSetupPage;
extern const TextPage updateDevicePage;
extern const TextPage pairingPage;
extern const TextPage preflightPage;
extern const TextPage fetchingSettingsPage;
extern const TextPage badHealthCheckPage;
extern const TextPage calibrationMinPage;
extern const TextPage calibrationMaxPage;
extern const TextPage finalPage;
extern const TextPage provisioningPage;

void drawTextPage(TextPage page);
void drawQRCodePage(TextPage page);

#endif  // TEXT_PAGES_H