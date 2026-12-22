#ifndef DTT_PANEL_BUS_H
#define DTT_PANEL_BUS_H

#include <U8g2lib.h>

// How a row of tiles travels to the OLED.
//
// U8g2 sends a run of tiles as two short command transactions and then one
// data transaction for every 24 bytes. On the ESP32 each of them is a driver
// call that puts the task to sleep and wakes it again, so a play frame of
// about 200 bytes slept and woke more than twenty times: CPU spent on waiting,
// and a turn lost to any other task of the same priority each time.
//
// This sends the same commands and the same data at the same bus speed in one
// transaction, with a repeated START between the two. The data goes straight
// from U8g2's buffer, without a copy.
namespace panelBus {

// Takes over from U8g2's own transfer. Call once, after display.begin() has
// started the I2C driver and sent the panel's setup.
void install(u8x8_t *u8x8);

// Whether a transfer since the last call was not acknowledged by the panel.
// The caller holds the display mutex, as for every drawing call.
bool takeFailure();

}  // namespace panelBus

#endif  // DTT_PANEL_BUS_H
