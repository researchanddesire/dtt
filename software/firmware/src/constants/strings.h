#ifndef DTT_STRINGS_H
#define DTT_STRINGS_H

#ifdef ARDUINO
#include "Arduino.h"
#else
// The native tests (test/test_text_page_fit) read the page text without the
// Arduino core.
#ifndef PROGMEM
#define PROGMEM
#endif
#endif
#include "pages/qrLink.h"
#define DOCS_URL "https://docs.researchanddesire.com"

constexpr char REPETITION_STRING PROGMEM[] = "repetition";
constexpr char ENDURANCE_STRING PROGMEM[] = "endurance";
constexpr char FREEFORM_STRING PROGMEM[] = "freeform";
constexpr char BOUNCE_STRING PROGMEM[] = "bounce";

constexpr char DEFAULT_ID PROGMEM[] = "_default";
constexpr char DEFAULT_SEGMENT_NAME PROGMEM[] = "Repetition";
constexpr char DEFAULT_SEGMENT_DIFFICULTY PROGMEM[] = "Easy";
constexpr char DEFAULT_SEGMENT_TYPE PROGMEM[] = "repetition";
constexpr char DEFAULT_SEGMENT_START_POSITION PROGMEM[] = "16";
constexpr char DEFAULT_SEGMENT_END_POSITION PROGMEM[] = "2";

constexpr char DEFAULT_TOY_NAME PROGMEM[] = "Starter Toy";
constexpr char DEFAULT_TOY_DESCRIPTION PROGMEM[] = "6 inch, pink";

// The built-in session, played when no dashboard session is stored: one
// Repetition segment (defaultSegment in Session.h). Its number of reps is
// written once, here, so the description cannot differ from what is played.
#define DEFAULT_SEGMENT_REPS 5
#define DTT_TO_TEXT_(value) #value
#define DTT_TO_TEXT(value) DTT_TO_TEXT_(value)

constexpr char DEFAULT_SESSION_NAME PROGMEM[] = "Default Session";
constexpr char DEFAULT_SESSION_DESCRIPTION PROGMEM[] =
    "1 segment, " DTT_TO_TEXT(DEFAULT_SEGMENT_REPS) " reps";
// The dashboard's own default final message.
constexpr char DEFAULT_SESSION_FINAL_TEXT PROGMEM[] = "Good Job";

constexpr char SESSION_HEADER PROGMEM[] = "SESSION";
constexpr char TOY_HEADER PROGMEM[] = "TOY";
constexpr char SEGMENT_HEADER PROGMEM[] = "SEGMENT";

constexpr char EMPTY_STRING PROGMEM[] = "";

// PAGES

constexpr char PAGE_WIFI_URL PROGMEM[] = "WIFI:T:WPA;S:Trainer Setup;P:;;";
constexpr char PAGE_WIFI_CONTENT PROGMEM[] = "Connect to\n'Trainer Setup'";
constexpr char PAGE_WIFI_RIGHT_FOOTER PROGMEM[] = "Restart";
// Beside the setup page's code, once a network was saved on the phone. The
// phone says the same (lib/WiFiManager/wm_strings.h).
constexpr char PAGE_WIFI_JOINING_TITLE PROGMEM[] = "Connecting";
constexpr char PAGE_WIFI_JOINING_CONTENT PROGMEM[] =
    "This can take half a minute";
constexpr char PAGE_WIFI_WRONG_PASSWORD_TITLE PROGMEM[] = "Wrong password";
constexpr char PAGE_WIFI_NOT_FOUND_TITLE PROGMEM[] = "Network not found";
constexpr char PAGE_WIFI_NOT_JOINED_TITLE PROGMEM[] = "Can't connect";
constexpr char PAGE_WIFI_AGAIN_CONTENT PROGMEM[] = "Try again on your phone";
// The setup network has closed: nobody used it for five minutes.
constexpr char PAGE_WIFI_CLOSED_TITLE PROGMEM[] = "Setup closed";
#ifdef PROVISION
// The factory build's button restarts it only once it is online.
constexpr char PAGE_WIFI_CLOSED_CONTENT PROGMEM[] = "Power cycle to retry";
#else
constexpr char PAGE_WIFI_CLOSED_CONTENT PROGMEM[] =
    "Press the button\nto start again";
#endif

constexpr char PAGE_UPDATING_HEADER PROGMEM[] = "Updating";
constexpr char PAGE_UPDATING_CONTENT PROGMEM[] =
    "Thanks for waiting! You're almost ready to play.";

// The short Trainer ID is added when the page is drawn (TextPages.cpp).
constexpr char PAGE_PAIRING_URL PROGMEM[] = RAD_SERVER DTT_PAIRING_PATH;
static_assert(qrLink::pairingLinkFits(PAGE_PAIRING_URL),
              "The pairing link is too long for the pairing page's QR code: "
              "shorten RAD_SERVER or DTT_PAIRING_PATH (see pages/qrLink.h)");
constexpr char PAGE_PAIRING_CONTENT PROGMEM[] =
    "Pair me for more settings and fun!";
constexpr char PAGE_PAIRING_RIGHT_FOOTER PROGMEM[] = "Skip";

constexpr char PAGE_PREFLIGHT_CONTENT PROGMEM[] = "Getting ready...";

constexpr char PAGE_FETCHING_CONTENT PROGMEM[] =
    "I'm getting your settings from the dashboard.";

// Under the page's icon only two lines fit above the button hint
// (textWrap::LINES_UNDER_ICON, test/test_text_page_fit), so "Offline" goes in
// the header. Grades wait in the upload queue until the Trainer is online.
constexpr char PAGE_OFFLINE_HEADER PROGMEM[] = "Offline";
constexpr char PAGE_OFFLINE_CONTENT PROGMEM[] =
    "Using your last session. Grades save once online.";

constexpr char PAGE_SETTINGS_STALE_CONTENT PROGMEM[] =
    "Couldn't refresh settings. Using your last session.";

// The provisioning error page (pages/provisionErrorPage.h). The re-link text
// names the button the owner presses in the dashboard, then the one here.
constexpr char PAGE_PROVISION_FAILED_HEADER PROGMEM[] = "Provision Failed";
constexpr char PAGE_RELINK_HEADER PROGMEM[] = "Re-link Trainer";
constexpr char PAGE_RELINK_CONTENT PROGMEM[] =
    "Press Re-link in the dashboard, then Retry";

constexpr char PAGE_BAD_HEALTH_CHECK_URL PROGMEM[] = DOCS_URL "/e-dtt-1";

constexpr char PAGE_BAD_HEALTH_CHECK_TITLE PROGMEM[] = "E-DTT-1";

constexpr char PAGE_BAD_HEALTH_CHECK_CONTENT PROGMEM[] =
    "No internet. Check firewall and router.";

constexpr char PAGE_FINAL_CONTENT PROGMEM[] =
    "Well done! You finished the session.";
constexpr char PAGE_FINAL_RIGHT_FOOTER PROGMEM[] = "Play Again";

constexpr char NEXT PROGMEM[] = "Next";
constexpr char SKIP PROGMEM[] = "Skip";
constexpr char HOLD PROGMEM[] = "Hold";
constexpr char WIFI PROGMEM[] = "Wi-Fi";
constexpr char SLASH PROGMEM[] = " / ";
constexpr char CONTROLLER_CONNECTED PROGMEM[] = "Connected";
constexpr char SPACE PROGMEM[] = " ";
constexpr char PLAY PROGMEM[] = "PLAY!";

constexpr char OK_BUTTON PROGMEM[] = "OK";
constexpr char NEXT_HOLD_PLAY PROGMEM[] = "NEXT / HOLD PLAY";

constexpr char ERROR_MESSAGE PROGMEM[] = "Segment is nullptr";
constexpr char ERROR_HEADER PROGMEM[] = "ERROR";
constexpr char ERROR_RIGHT_FOOTER PROGMEM[] = "RESET";

constexpr char TRAINER_ID_LABEL PROGMEM[] = "Trainer ID";
// Header of the Trainer ID page in firmware its owner built from the public source.
constexpr char COMMUNITY_BUILD_HEADER PROGMEM[] = "Community build";

// Bluetooth pairing page (services/blePairing.cpp). Footer text is drawn in
// capitals, five pixels a character.
constexpr char BLE_PAIRING_HINT PROGMEM[] = "2x BT";
constexpr char BLE_PAIRING_HEADER PROGMEM[] = "Bluetooth";
constexpr char BLE_PAIRING_FOOTER PROGMEM[] = "Back / Hold Forget";
constexpr char BLE_PAIRING_WAITING_CONTENT PROGMEM[] =
    "Connect from the app. Then type the code shown here.";
constexpr char BLE_PAIRING_CODE_LABEL PROGMEM[] = "Type this code";
constexpr char BLE_PAIRING_PAIRED_CONTENT PROGMEM[] = "Paired.";
constexpr char BLE_PAIRING_FAILED_CONTENT PROGMEM[] =
    "Not paired. Try again from the app.";
constexpr char BLE_PAIRING_FORGOTTEN_CONTENT PROGMEM[] =
    "Forgot all devices. Also remove DTT in their Bluetooth settings.";
constexpr char BLE_PAIRING_FORGET_FAILED_CONTENT PROGMEM[] =
    "Could not forget every device. Hold the button again.";
constexpr char BLE_PAIRING_UNAVAILABLE_CONTENT PROGMEM[] =
    "Bluetooth pairing is not available.";
constexpr char BLE_PAIRING_CLOSED_CONTENT PROGMEM[] = "Pairing closed.";

constexpr char ERROR_SPEED_TOO_HIGH PROGMEM[] = "Speed too high.";
constexpr char ERROR_SPEED_TOO_LOW PROGMEM[] = "Speed too low.";
constexpr char ERROR_INVALID_RANGE PROGMEM[] = "Invalid Range";
constexpr char ERROR_WINDOW_TOO_SMALL PROGMEM[] = "Small window.";

constexpr char GRADE_100 PROGMEM[] = "PERFECT!";
constexpr char GRADE_90 PROGMEM[] = "Great job! Gold star!";
constexpr char GRADE_80 PROGMEM[] = "Ribbit! Froggy proud!";
constexpr char GRADE_70 PROGMEM[] = "So cool, well done!";
constexpr char GRADE_69 PROGMEM[] = "Nice.";
constexpr char GRADE_60 PROGMEM[] = "You're doing great";
constexpr char GRADE_50 PROGMEM[] = "Keep hopping!";
constexpr char GRADE_40 PROGMEM[] = "Arrgh! Try again!";
constexpr char GRADE_30 PROGMEM[] = "Boo! Ghostly effort!";
constexpr char GRADE_20 PROGMEM[] = "Bombing out is not fun";
constexpr char GRADE_0 PROGMEM[] = "Oh poop! Next time";

constexpr char STARTING_IN_3 PROGMEM[] = "Starting in 3...";
constexpr char STARTING_IN_2 PROGMEM[] = "Starting in 2...";
constexpr char STARTING_IN_1 PROGMEM[] = "Starting in 1...";
constexpr char STARTING_IN_0 PROGMEM[] = "Good Luck!";

constexpr char REPETITIONS_SHORT PROGMEM[] = "reps";
constexpr char SECONDS_SHORT PROGMEM[] = "s";
constexpr char MINUTES_SHORT PROGMEM[] = "min";
constexpr char RPM_SHORT PROGMEM[] = "RPM";

// Pass/Fail strings
constexpr char FAILED_HEADER PROGMEM[] = "Failed";
constexpr char FAILED_DEFAULT_TEXT PROGMEM[] = "Try again!";
constexpr char FAILED_ATTEMPT_PREFIX PROGMEM[] = "Attempt ";
constexpr char FAILED_ATTEMPT_SUFFIX PROGMEM[] = "/3";
constexpr char FAILED_PRESS_TO_RETRY PROGMEM[] = "Press to retry";
constexpr char THREE_STRIKES_HEADER PROGMEM[] = "YOU FAIL";
// The page has one button hint, for the press. Its text says the session
// also starts again by itself when the page times out; both lines fit under
// the icon (test/test_text_page_fit).
constexpr char THREE_STRIKES_CONTENT PROGMEM[] =
    "3 failed attempts\nSession restarts soon";
constexpr char THREE_STRIKES_RIGHT_FOOTER PROGMEM[] = "Restart";

#endif