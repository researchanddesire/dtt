# DTT v2 PCB (rev 5)

ESP32-S3 board for the DTT v2: 2.0 in touch screen, VL53L4CD time-of-flight
sensor, LSM6DSO + LIS2MDL 9DOF IMU, side PH6 accessory port, a charge LED, a
piezo buzzer and two front buttons beside the ToF.
No headphone jack. 38 x 66 mm with four 3.2 mm holes for the
case's #4 screws. Every part has an MPN
and, except the screen connector J3 (TE 2-1734839-1), an LCSC number. The
[case](../../mech/) is built around it.

The screen FPC goes through a 14 x 1.2 mm slot just below the glass to J3 on
the back, which leaves the bottom edge free for the ToF, centred. J3's mouth
is 2.85 mm from the slot, so the tail's stiffener lies flat before the cable
bends.

Status: routed, production files ready, not yet fabbed. KiCad 10 ERC is clean
and DRC (with the fab's limits in `dtt_v2.kicad_dru`) shows only SW1's own
locating holes 0.115 mm from its pads (the footprint as JS102011JAQN's
drawing gives it, accepted) and U4's relaxed antenna keepout.

3D models: KiCad's library has none for J1-J4, D2, SW1, SW2 or U5, so
`dtt_v2.3dshapes/` holds simple dimensioned SolidCraft models for them (sources
in `src/`), the HRO TYPE-C-31-M-12 STEP from KiCad's openair-max demo for J1,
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
sides: U5 (the ToF) and the two front buttons SW3 and SW4 are the only parts on
the front. LCSC doesn't stock J3, so
add TE 2-1734839-1 through JLCPCB's global sourcing (Mouser has it). Check
part rotations in JLCPCB's placement preview. Regenerate with KiCad 10:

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
away from them and from U5. LCSC has SW1 (JS102011JAQN) and J2
(S2B-PH-SM4-TB(LF)(SN)) at zero stock; both come through global sourcing like
J3 (the distributor holds thousands of each).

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
PET sticker. GPIO3 and GPIO42 stay free.

## I2C addresses

Touch 0x15, ToF 0x29, IMU 0x6A, magnetometer 0x1E (LIS2MDL; CS tied high for
I2C, DRDY on GPIO48).

## Screen

Bare 2.0 in 240x320 IPS panel with CST816D touch, the one inside Waveshare's
"2inch Capacitive Touch LCD" module. 21-pin 0.5 mm FPC, pin order from that
module's schematic:

| Pin | Signal | | Pin | Signal |
| --- | --- | --- | --- | --- |
| 1 | GND | | 12 | RS (DC) |
| 2 | LEDK | | 13 | CS |
| 3 | LEDA | | 14 | GND |
| 4 | GND | | 15 | TP_VDD (3.3 V) |
| 5, 6 | VCC (3.3 V) | | 16 | TP_RESET |
| 7 | GND | | 17 | TP_INT |
| 8 | RESET | | 18 | TP_SDA |
| 9 | SCL (SPI clock) | | 19 | TP_SCL |
| 10 | TE | | 20, 21 | GND |
| 11 | SDA (MOSI) | | | |

## Open items

- Firmware support for the front buttons (GPIO1, GPIO2, active low).

- Check on a panel sample: LEDA/LEDK order, FPC contact side (J3 is
  top-contact for now), glass outline (36 x 52 mm assumed).
- Backlight is 3.3 V through 10 R, so not full brightness.
- Battery: 702035 (400 mAh). R3 is 3.3k, so the TP4054 charges at about 300 mA (0.76C).
- SW1 reuses the rev 4 footprint with its tight locating holes.
- The FPC slot assumes a tail 11 to 13 mm wide that reaches J3, with a
  stiffener of 5.5 mm or less so it lies flat between the slot and J3. Check
  on the sample.
- D2's polarity: the KPA-3010SURCK uses the KPA-3010 footprint drawn for the
  KPA-3010EC. Check the cathode on the first boards.
- Sourcing for 1000: PKMCS0909E4000-R1 (LS1) and TE 2-1734839-1 (J3) are last
  time buy; buy the run's quantity up front or pick replacements.
