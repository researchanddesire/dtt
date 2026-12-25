#include "TextPages.h"

#include "qrLink.h"
#include "qrcode.h"
#include "textWrap.h"
#include "titledPage.h"
#include "services/display.h"
#include "services/eeprom_service.h"

#define TEXT_PAGES_TAG "TEXT_PAGES"

// Wi-Fi Setup Page
const TextPage wifiSetupPage = {.header = WIFI,
                                .url = PAGE_WIFI_URL,
                                .content = PAGE_WIFI_CONTENT,
                                .rightFooter = PAGE_WIFI_RIGHT_FOOTER,
                                .showButton = true,
                                .center = true};

// Update Device Page
const TextPage updateDevicePage = {.header = PAGE_UPDATING_HEADER,
                                   .icon = 282,
                                   .content = PAGE_UPDATING_CONTENT};

// Pairing Page
const TextPage pairingPage = {.header = TRAINER_ID_LABEL,
                              .url = PAGE_PAIRING_URL,
                              .showTrainerId = true,
                              .content = PAGE_PAIRING_CONTENT,
                              .rightFooter = PAGE_PAIRING_RIGHT_FOOTER,
                              .showButton = true,
                              .center = true};

// Preflight Page
const TextPage preflightPage = {
    .icon = 185, .content = PAGE_PREFLIGHT_CONTENT, .center = true, .y = 10};

// Fetching Settings Page
const TextPage fetchingSettingsPage = {
    .icon = 297, .content = PAGE_FETCHING_CONTENT, .timeout = 60000};

// Bad Health Check Page
const TextPage badHealthCheckPage = {
    .url = PAGE_BAD_HEALTH_CHECK_URL,
    .title = PAGE_BAD_HEALTH_CHECK_TITLE,
    .content = PAGE_BAD_HEALTH_CHECK_CONTENT,
    .rightFooter = OK_BUTTON,
    .showButton = true};

// Calibration Pages
const TextPage calibrationMinPage = {
    .icon = 297,
    .content = "Put the tip in your mouth and press the button",
    .rightFooter = "Press",
    .showButton = true,
    .center = true};

const TextPage calibrationMaxPage = {
    .icon = 297,
    .content = "Go as deep as you can and press the button",
    .rightFooter = "Press",
    .showButton = true,
    .center = true};

// Final Page
const TextPage finalPage = {.icon = 297,
                            .content = PAGE_FINAL_CONTENT,
                            .rightFooter = PAGE_FINAL_RIGHT_FOOTER,
                            .showButton = true,
                            .timeout = 10000};

// Provisioning Page
const TextPage provisioningPage = {
    .header = "Provisioning",
    .content = "Getting your trainer ID...",
    .timeout = 45000,
    .center = true,
    .y = 10};

/**
 * Calculate the total height of all content elements in a TextPage.
 * This simulates the layout to determine how much vertical space the content will occupy.
 * 
 * @param page The TextPage to calculate height for
 * @param hasIcon Whether the page has an icon
 * @return Total height in pixels
 */
static int calculateContentHeight(const TextPage& page, bool hasIcon) {
    int calcY = 0;  // Track cumulative height as we simulate each element
    
    // Calculate icon height if present
    if (hasIcon) {
        display.setFont(funIconsFont);
        calcY += display.getFontAscent();  // Icon glyph height
        calcY += 4;  // Spacing after icon
    }
    
    // Calculate title height if present
    if (page.title.length() > 0) {
        display.setFont(u8g2_font_helvB08_tr);
        const int titleLines = calculateWrappedTextLines(0, page.title.c_str());
        calcY += titledPage::TITLE_GAP + textWrap::blockHeight(titleLines);
    }
    
    // Calculate tagline height if present
    if (page.tagline.length() > 0) {
        display.setFont(u8g2_font_helvR08_tr);
        const int taglineLines = calculateWrappedTextLines(0, page.tagline.c_str());
        calcY += titledPage::TAGLINE_GAP + textWrap::blockHeight(taglineLines);
    }
    
    // Calculate content height if present
    if (page.content.length() > 0) {
        display.setFont(u8g2_font_helvR08_tr);
        const int contentLines = calculateWrappedTextLines(page.x, page.content.c_str());
        // Content uses different spacing: first line uses fontHeight offset,
        // subsequent lines use lineHeight spacing
        const int contentFontHeight = display.getFontAscent();
        const int contentLineHeight = display.getMaxCharHeight();
        if (contentLines > 0) {
            calcY += contentFontHeight;  // First line baseline offset
            if (contentLines > 1) {
                calcY += (contentLines - 1) * contentLineHeight;  // Additional lines
            }
        }
    }
    
    return calcY;
}

/**
 * Calculate the starting Y position for vertically centered content: centred
 * between the header (y=8) and the footer (y=56), then moved up so the last
 * line's descenders end above the footer, never above the header
 * (textWrap::centredTop, checked by test/test_text_page_fit).
 *
 * @param totalHeight Total height of all content elements
 * @return Starting Y position for drawing content
 */
static int calculateCenteredStartY(int totalHeight) {
    return textWrap::centredTop(totalHeight);
}

void drawTextPage(TextPage page) {
#ifdef AUTOPLAY_FOR_VIDEO
    page.timeout = 1000;
#else
    timeout = page.timeout;
#endif

    showButton = page.showButton;

    if (xSemaphoreTake(displayMutex, 100) == pdTRUE) {
        if (page.showTrainerId) {
            const String leftFooterStr = "ID: " + trainerIdShort;
            page.leftFooter = leftFooterStr.c_str();
        }

        setHeader(page.header);
        setFooter(page.leftFooter, page.rightFooter);

        clearPage();
        display.setFont(u8g2_font_helvR08_tr);

        bool hasIcon = page.icon > -1;
        if (page.title.length() > 0) {
            // A long name goes without the icon, or is shortened, before it
            // pushes the line under it into the footer (titledPage.h).
            const int taglineLines = calculateWrappedTextLines(0, page.tagline);
            const int contentLines =
                calculateWrappedTextLines(page.x, page.content);
            display.setFont(u8g2_font_helvB08_tr);
            const auto fitted = titledPage::fit(
                page.title, hasIcon, taglineLines, contentLines,
                display.getDisplayWidth(), [](const String& text) -> int {
                    return display.getStrWidth(text.c_str());
                });
            hasIcon = fitted.icon;
            page.title = fitted.title;
        }

        // Calculate starting Y position (centered if requested)
        int startY = 8 + page.y;  // Default starting position (below header)
        if (page.center) {
            const int totalHeight = calculateContentHeight(page, hasIcon);
            startY = calculateCenteredStartY(totalHeight);
        }
        
        // Draw all content elements starting from calculated position
        int iconY = startY;

        if (hasIcon) {
            display.setFont(funIconsFont);
            iconY += display.getFontAscent();
            display.drawGlyph((128 - 21) / 2, iconY, page.icon);
            iconY += 4;
        }

        if (page.title.length() > 0) {
            display.setFont(u8g2_font_helvB08_tr);
            display.getStrWidth(page.title.c_str());
            const int lines =
                drawWrappedText(0, iconY, page.title.c_str(), true);
            iconY += titledPage::TITLE_GAP + textWrap::blockHeight(lines);
        }

        if (page.tagline.length() > 0) {
            display.setFont(u8g2_font_helvR08_tr);
            const int taglineLines =
                drawWrappedText(0, iconY, page.tagline.c_str(), true);
            iconY += titledPage::TAGLINE_GAP + textWrap::blockHeight(taglineLines);
        }

        if (page.content.length() > 0) {
            display.setFont(u8g2_font_helvR08_tr);
            drawWrappedText(page.x, iconY, page.content.c_str(), page.center);
        }

        flushDisplay();
        xSemaphoreGive(displayMutex);
    }
}

void drawQRCodePage(TextPage page) {
    showButton = page.showButton;

    if (xSemaphoreTake(displayMutex, 100) == pdTRUE) {
        // The code takes the full height, so the page clears the header and
        // footer rows as well. The hint goes on after the clear, beside the
        // code, or the page would have a footer row without it.
        clearPage(true, true);
        setFooter(page.leftFooter, page.rightFooter);

        static QRCode qrcode;
        constexpr int scale = qrLink::MODULE_PIXELS;

        // NOLINTBEGIN(modernize-avoid-c-arrays)
        uint8_t qrcodeData[qrcode_getBufferSize(qrLink::SYMBOL_VERSION)];
        // NOLINTEND(modernize-avoid-c-arrays)

        String url = (page.url.length() > 0)
                         ? page.url
                         : "https://docs.researchanddesire.com";

        // The pairing page's link ends with the short Trainer ID.
        const bool isPairingLink = page.showTrainerId && page.url.length() > 0;
        if (isPairingLink) {
            url += trainerIdShort;
        }

        // The encoder does not check its input. Text past the capacity gives
        // a symbol no phone can read, and far past it runs off the codeword
        // buffer, so such a code is not drawn at all: the page keeps its
        // text, and the pairing page its Trainer ID to type in. Nor is a
        // pairing code drawn for a Trainer that has no ID yet.
        const bool drawCode = qrLink::fits(url.length()) &&
                              !(isPairingLink && trainerIdShort.length() == 0);
        if (drawCode) {
            qrcode_initText(&qrcode, qrcodeData, qrLink::SYMBOL_VERSION, ECC_LOW,
                            url.c_str());

            const int yOffset =
                constrain((64 - qrcode.size * scale) / 2, 0, 64);

            for (uint8_t y = 0; y < qrcode.size; y++) {
                for (uint8_t x = 0; x < qrcode.size; x++) {
                    if (qrcode_getModule(&qrcode, x, y)) {
                        constexpr int xOffset = 0;
                        display.drawBox(xOffset + x * scale,
                                        yOffset + y * scale, scale, scale);
                    }
                }
            }
            // The page after this one may have the same hint, and would keep
            // the lowest rows of the code beside it.
            footerDrawnOver();
        } else {
            ESP_LOGW(TEXT_PAGES_TAG, "QR code not drawn: %u bytes of text",
                     static_cast<unsigned>(url.length()));
        }

        // The text keeps its place beside the code whether or not one is drawn.
        constexpr int codeWidth = qrLink::CODE_WIDTH;

        const bool hasIcon = page.icon > -1;
        int textY = 8;

        if (page.showTrainerId) {
            // The ID stands clear of the status icons (rows 0 to 7), and the
            // three lines of text under it end above the hint.
            // qrLink::trainerIdX says why the ID needs this font.
            display.setFont(u8g2_font_helvB10_tr);
            textY = 22;
            const int idWidth = display.getStrWidth(trainerIdShort.c_str());
            display.drawStr(qrLink::trainerIdX(idWidth), textY,
                            trainerIdShort.c_str());
            textY += 4;
        } else if (hasIcon) {
            display.setFont(funIconsFont);
            textY += display.getFontAscent();
            display.drawGlyph((128 - codeWidth - 21) / 2 + codeWidth, 30,
                              page.icon);
            display.setFont(u8g2_font_helvR08_tr);
            textY += 4;
        } else {
            // just a little more y padding if no icon or trainer id
            textY += 2;
        }

        if (page.title.length() > 0) {
            display.setFont(u8g2_font_helvB08_tr);
            display.getStrWidth(page.title.c_str());
            const int lines =
                drawWrappedText(codeWidth + 4, textY, page.title.c_str(), true);
            textY += titledPage::TITLE_GAP + textWrap::blockHeight(lines);
        }

        if (page.content.length() > 0) {
            display.setFont(u8g2_font_helvR08_tr);
            drawWrappedText(codeWidth + 2, textY, page.content.c_str(),
                            page.center);
        }
        flushDisplay();
        xSemaphoreGive(displayMutex);
    }
}