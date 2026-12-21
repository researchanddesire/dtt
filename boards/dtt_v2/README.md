# DTT v2 PCB (rev 5)

ESP32-S3 board for the DTT v2: 2.0 in touch screen, VL53L4CD time-of-flight
sensor, LSM6DSO + LIS2MDL 9DOF IMU, side PH6 accessory port, a charge LED, a
piezo buzzer and two front buttons beside the ToF.
No headphone jack. 38 x 66 mm with four 3.2 mm holes for the
case's #4 screws. Every part the fab places has an MPN and an LCSC number;
the screen, DS1, is bought separately and fitted by hand. The
[case](../../mech/) is built around it.

The screen's two ribbons fold round the LCD's bottom edge and run under it
into J3 (display) and J5 (touch) on the front of the board.
That leaves the bottom edge free for the ToF, centred, with a button on each
side.

Status: routed, production files ready, not yet fabbed. KiCad 10 ERC is clean
and DRC (with the fab's limits in `dtt_v2.kicad_dru`) shows only U4's relaxed
antenna keepout.

3D models: KiCad's library has none for J1-J5, DS1, D2, SW1, SW2 or U5, so
`dtt_v2.3dshapes/` holds simple dimensioned SolidCraft models for them (sources
in `src/`; DS1's is the panel as fitted, with both ribbons folded into their
connectors), the HRO TYPE-C-31-M-12 STEP from KiCad's openair-max demo for J1,
and KiCad's LGA-12, LGA-14 and TS-1088 models for U7, U6, SW3 and SW4
(`dtt_v2.pretty/SW_SPST_TS-1088-xR020` is KiCad's footprint for them). Footprints reference them
through `${KIPRJMOD}`.

| Back | Front |
| --- | --- |
| ![Back](images/back.png) | ![Front](images/front.png) |

## Production

`production/` has what JLCPCB needs: `DTT-v2-gerber.zip`, `jlcpcb-bom.csv` and
`jlcpcb-cpl.csv` (placement), plus `schematic.pdf` and the full parts list
`pcb-bom.csv`. 2 layers, 1.6 mm, 0.3 mm smallest hole, assembled on both
sides. The front carries U5 (the ToF), the front buttons SW3 and SW4, and,
under the LCD, the ribbon connectors J3 and J5 with C16. The screen DS1 is in
`pcb-bom.csv` as fitted by hand and in neither JLCPCB file. Check part
rotations in JLCPCB's placement preview: J3 and J5 have their mouths toward
the bottom edge and pin 1 at the right, seen from the front. Regenerate with
KiCad 10:

```
python3 export_production.py
```

### Assembly and panel

U4, U5, U6 and U7 need the fab's standard assembly (they are not offered on
economic assembly), which places both sides but takes nothing under
70 x 70 mm. Order the board panelized by the fab: 2 boards side by side, a
2 mm routing gap with mouse-bite tabs, and 5 mm rails with fiducials and
tooling holes across the top and bottom ends, about 78 x 80 mm. SW1's lever is
the only part past the outline (about 1.2 mm past the right edge): it sits in
the 2 mm gap or hangs off the panel's side, which carries no rail. SW3 and SW4
sit 0.5 mm inside the bottom edge, so put that edge's mouse bites at its
corners (outside X +/-12.5 from the board centre, under the screw holes),
away from them and from U5. SW1 is the gull-wing JS102011SAQN (C221660, in
the fab's stock), which replaced the out-of-stock J-lead JS102011JAQN with its
body and actuator in the same place. LCSC has J2 (S2B-PH-SM4-TB(LF)(SN)) at
zero stock; it comes through global sourcing.

## PH6 accessory port

| Pin | Signal |
| --- | --- |
| 1 | GND |
| 2 | VSYS (0.5 A PTC) |
| 3 | OUT1, 3.3 V high-side |
| 4 | OUT2, 3.3 V high-side |
| 5 | I2C SDA |
| 6 | I2C SCL |

Existing 3.5 mm accessories use an adapter: tip GND, ring 1 OUT1, ring 2 OUT2.

## Charge LED

D2, a side-view red LED (Kingbright KPA-3010SURCK) at the right edge just above
USB-C, shines through the case wall while the TP4054 charges: +3V3, 1k, D2,
CHRG. It is off when the battery is full or USB is out.

## Buzzer

LS1, a Murata PKMCS0909E4000-R1 piezo (9 x 9 x 1.9 mm, C910763), sits on the
back at the upper right, beside the module. The module is 0.5 mm left of
centre to make room. GPIO18 (BUZ_A) and GPIO41 (BUZ_B) drive it push-pull
with no other parts: one LEDC output and the same signal inverted, so it
sees 6.6 V peak to peak, twice what one pin gives. It plays any tone and is
loudest near 4 kHz (65 dB at 10 cm from 3 V). It sounds through a hole in
the back of the case.

## Front buttons

SW3 (left, `BTN_L`, GPIO1) and SW4 (right, `BTN_R`, GPIO2), seen from the
front, sit either side of the ToF, 8.8 mm from it, under paddles in the case's
bezel. Each is a XUNPU TS-1088-AR02016 (LCSC C720477, Basic): 3.9 x 3.0 x
2.0 mm, 0.2 +/- 0.1 mm travel, 1.6 N (160 +/- 50 gf), rated for 100,000 cycles.
They are wired like BOOT: switch to GND, 10k pull-up to +3V3 (R25, R26, on the
back behind each switch), so a press reads low. GPIO1 and GPIO2 are RTC GPIOs,
so either button can wake the chip from deep sleep (ext1, any low; RTC
peripherals stay off as the pull-ups are external). There is no RC filter:
firmware debounces, as for BOOT. There is no ESD part: nothing conductive is
exposed, since each switch is behind a 0.8 mm plastic paddle under a sealed
PET sticker. GPIO7, GPIO15 and GPIO42 stay free.

## I2C addresses

Touch 0x15, ToF 0x29, IMU 0x6A, magnetometer 0x1E (LIS2MDL; CS tied high for
I2C, DRDY on GPIO48).

## Screen

DS1 is EastRising's ER-TFT020-3 with the ER-TPC020-3 capacitive touch panel
bonded on (buydisplay.com): a 2.0 in 240 x 320 IPS panel, ST7789 over 4-wire
SPI, and a CST816D touch controller on a ribbon of its own. Sizes and pins are
from its [datasheet](https://www.buydisplay.com/download/manual/ER-TFT020-3_Datasheet.pdf),
drawing 3.2. The cover lens is 35.0 x 49.0 mm and the panel 3.62 mm thick.

Both ribbons are 0.5 mm pitch with a 0.3 mm stiffened tip. Their connectors
are Hirose FH34SRJ (1.0 mm high, back-flip lock), which touch the ribbon on
both faces, so the contact side does not matter. Pin 1 of each ribbon meets
pin 1 of its connector.

Display ribbon, 7.5 mm wide, 36.75 +/- 0.5 mm from the LCD's edge, into J3
(FH34SRJ-14S-0.5SH(50), C324724):

| Pin | Ribbon | Board | | Pin | Ribbon | Board |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | NC | open | | 8 | SDA | `LCD_MOSI`, GPIO11 |
| 2 | GND | GND | | 9 | SCK | `LCD_SCK`, GPIO12 |
| 3 | LED- | `LCD_LEDK`: R12, Q2 | | 10 | VDD | +3V3 |
| 4 | LED+ | +3V3 | | 11 | IOVDD | +3V3 |
| 5 | GND | GND | | 12 | CS | `LCD_CS`, GPIO13 |
| 6 | RESET | `LCD_RST`, GPIO3 | | 13 | GND | GND |
| 7 | RS (DC) | `LCD_DC`, GPIO10 | | 14 | NC | open |

Touch ribbon, 3.5 mm wide, 31.0 +/- 0.5 mm from the lens edge, into J5
(FH34SRJ-6S-0.5SH(50), C224194):

| Pin | Ribbon | Board |
| --- | --- | --- |
| 1 | VCI | +3V3 |
| 2 | GND | GND |
| 3 | RST | `TP_RST`, GPIO40 |
| 4 | SCL | `I2C_SCL`, GPIO9 |
| 5 | SDA | `I2C_SDA`, GPIO8 |
| 6 | INT | `TP_INT`, GPIO14 |

The SPI clock and data are on SPI2's direct pins (GPIO12, GPIO11); CS, DC and
reset are plain GPIO outputs. GPIO3 (reset) is a strapping pin, but the chip
reads it only if the `STRAP_JTAG_SEL` eFuse is burned, so leave that eFuse
alone. GPIO14 is an RTC GPIO, so a touch can wake the chip from deep sleep.
The panel has no tearing-effect output. C16 (1 uF) decouples VDD and IOVDD at
J3.

The backlight is three LEDs in parallel, rated 60 mA at 2.9 to 3.1 V. LED+ is
on +3V3 at J3. LED- returns through R12 (10 R) and Q2 to ground, and GPIO21
(`LCD_BL`) switches Q2 for PWM dimming. That drives the LEDs at about 30 to
40 mA.

J3 is on the board's centre line, 41.1 mm above its bottom edge; J5 is
9.73 mm left of centre, seen from the front, and 34.2 mm above the bottom
edge. Both mouths face the bottom edge. Those places leave each ribbon about
2 mm longer than the tightest fold round the panel needs, so a fold can start
0.5 mm clear of the panel and keep an inside radius of 1.0 mm or more. The
ribbons' +/- 0.5 mm and the placement of the panel and connectors use up to
0.85 mm of that. The LCD's back is 1.5 mm above the board: 0.3 mm over the
connectors under the thickest panel the datasheet allows.

The datasheet gives neither the ribbons' thickness nor a bend radius. The
folds assume 0.15 mm for the display ribbon (one copper layer) and 0.21 mm
for the touch ribbon (two), the standard builds for ribbons with these tips,
and a 1.0 mm inside radius, the strictest limit found in display makers'
specifications (Kyocera 1.0 mm, Sharp 0.7 mm). The [case](../../mech/) build
checks both folds.

## Open items

- Firmware support for the front buttons (GPIO1, GPIO2, active low).

- Check on a panel sample, and ask EastRising: the ribbons' thickness where
  they fold (0.15 and 0.21 mm assumed), the smallest bend radius (1.0 mm
  assumed), the height of the touch controller on its ribbon with its
  stiffener (1.16 mm assumed, 1.3 mm free under the thickest panel), and
  which side of each ribbon pin 1 is on.
- The display ribbon has 3.0 mm of bare contacts where Hirose's own ribbon has
  1.5 mm. J3 takes 2.9 mm of it, but if any shows, insulate the LCD's metal
  back over J3.
- J3's and J5's footprints are SamacSys's: pads as Hirose's recommended
  pattern, and a courtyard that keeps parts out from behind the lock.
- Backlight: 10 R gives about 30 to 40 mA of the 60 mA rating. 4.7 R would
  come near it, but with 0.3 V of headroom the current then follows the LEDs'
  forward voltage.
- Battery: 702035 (400 mAh). R3 is 3.3k, so the TP4054 charges at about 300 mA (0.76C).
- D2's polarity: the KPA-3010SURCK uses the KPA-3010 footprint drawn for the
  KPA-3010EC. Check the cathode on the first boards.
- Sourcing for 1000: PKMCS0909E4000-R1 (LS1) is last time buy; buy the run's
  quantity up front or pick a replacement. The screen comes from EastRising
  (buydisplay.com, part ER-TFT020-3 with the capacitive touch panel option):
  in stock at $7.43 each, $6.97 from 100, quoted from 500.
