#ifndef DTT_QR_LINK_H
#define DTT_QR_LINK_H

#include <cstddef>

// The text pages draw a version 3 QR code at two pixels per module: 29
// modules, 58 of the display's 64 rows. Version 4 would need 66 rows.
//
// The encoder (ricmoo/QRCode 0.0.1) does not check that its text fits. Text
// with lower-case letters is stored in byte mode, where a version 3 symbol at
// error-correction level L holds 53 bytes; one byte more and the symbol has no
// valid error correction, so no phone can read it. The production pairing link
// used to be 63 bytes (researchanddesire/rad-app#3157).
//
// No Arduino types here, so the native tests can include this header.
namespace qrLink {

constexpr int SYMBOL_VERSION = 3;
constexpr int MODULES = 4 * SYMBOL_VERSION + 17;
constexpr int MODULE_PIXELS = 2;
// The code fills the display's first columns; the page's text goes beside it.
constexpr int CODE_WIDTH = MODULES * MODULE_PIXELS;
constexpr size_t BYTE_CAPACITY = 53;

// The pairing link is this path on the dashboard followed by the short Trainer
// ID. The dashboard forwards it to the settings page, which asks before it
// pairs.
#define DTT_PAIRING_PATH "/dtt/"
// eeprom_service keeps the first six characters of the Trainer ID.
constexpr size_t SHORT_ID_LENGTH = 6;

// The pairing page draws the short Trainer ID beside the code. A reader needs
// blank columns there: an ID drawn over the code, or against it, left about
// one Trainer in seven with a code that could not be read
// (researchanddesire/rad-app#3515). The page's font for it, helvB10, draws any
// six hex digits at most 66 pixels wide (test/test_qr_link); helvB14 needed up
// to 85.
constexpr int DISPLAY_WIDTH = 128;
constexpr int TEXT_GAP = MODULE_PIXELS;

// The x the ID is drawn at: centred beside the code. One too wide for the room
// there loses its end at the display's edge, never the gap to the code.
constexpr int trainerIdX(int idWidth) {
    const int centred = CODE_WIDTH + (DISPLAY_WIDTH - CODE_WIDTH - idWidth) / 2;
    const int first = CODE_WIDTH + TEXT_GAP;
    return centred < first ? first : centred;
}

constexpr bool fits(size_t length) { return length <= BYTE_CAPACITY; }

constexpr size_t textLength(const char *text) {
    return *text == '\0' ? 0 : 1 + textLength(text + 1);
}

// Whether a pairing link that starts with `prefix` (dashboard origin and
// DTT_PAIRING_PATH) still fits once the short Trainer ID is added.
constexpr bool pairingLinkFits(const char *prefix) {
    return fits(textLength(prefix) + SHORT_ID_LENGTH);
}

}  // namespace qrLink

#endif  // DTT_QR_LINK_H
