#ifndef LEDS_SERVICE_H
#define LEDS_SERVICE_H

#include <stdint.h>

#define LED_YELLOW 66
#define LED_RED 0
#define LED_GREEN 96
#define LED_LOGO_BLUE 150
#define LED_BLUE 160
#define LED_MAGENTA 224

#ifdef PROVISION

inline void initLeds() {}
inline void setLed(uint8_t, uint8_t = 255, uint16_t = 250) {}
inline void setLedOff() {}

#else

#define LED_PIN 17

void initLeds();

void setLed(uint8_t color_value, uint8_t brightness = 255,
            uint16_t duration_ms = 250);
void setLedOff();

#endif  // PROVISION

#endif  // LEDS_SERVICE_H
