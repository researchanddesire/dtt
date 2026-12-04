# DTT v2 PCB (rev 5)

ESP32-S3 board for the DTT v2: 2.0 in touch screen, VL53L4CD time-of-flight
sensor, LSM6DSO + LIS3MDL 9DOF IMU, side PH6 accessory port, a charge LED and
a piezo buzzer.
No button or headphone jack. 38 x 66 mm (rev 4 is 44 x 92 mm) with four
3.2 mm case-screw holes for the rev 4 DTT's #4 screws. LCSC numbers on every
part except the screen connector J3, TE 2-1734839-1. The
[case](../../../cad/dtt-v2/) is built around it.

The screen FPC goes through a 14 x 1.2 mm slot just below the glass to J3 on
the back, which leaves the bottom edge free for the ToF, centred. J3's mouth
is 2.85 mm from the slot, so the tail's stiffener lies flat before the cable
bends.

Status: routed, KiCad 9 DRC clean, production files ready. Not yet fabbed.

| Back | Front |
| --- | --- |
| ![Back](images/back.png) | ![Front](images/front.png) |

## Source

`build_dtt_v2.py` generates the schematic, libraries, project and placed board
from one netlist; `route_dtt_v2.py` routes it (about an hour). Both overwrite
the board, so once it is hand-edited in KiCad, stop running them.

## Production

`production/` has what JLCPCB needs: `DTT-v2-gerber.zip`, `jlcpcb-bom.csv` and
`jlcpcb-cpl.csv` (placement), plus `schematic.pdf` and the full parts list
`pcb-bom.csv`. 2 layers, 1.6 mm, 0.3 mm smallest hole, assembled on both
sides: U5, the ToF, is the only part on the front. LCSC doesn't stock J3, so
add TE 2-1734839-1 through JLCPCB's global sourcing (Mouser has it). Check
part rotations in JLCPCB's placement preview. Regenerate with KiCad 9:

```
python3 export_production.py
```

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

D2, a side-view red LED (Kingbright KPA-3010EC) at the right edge just above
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

## I2C addresses

Touch 0x15, ToF 0x29, IMU 0x6A, magnetometer 0x1C.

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

- Check on a panel sample: LEDA/LEDK order, FPC contact side (J3 is
  top-contact for now), glass outline (36 x 52 mm assumed).
- Backlight is 3.3 V through 10 R, so not full brightness.
- Battery: 702035 (400 mAh). R3 is 3.3k, so the TP4054 charges at about 300 mA (0.76C).
- SW1 reuses the rev 4 footprint with its tight locating holes.
- The FPC slot assumes a tail 11 to 13 mm wide that reaches J3, with a
  stiffener of 5.5 mm or less so it lies flat between the slot and J3. Check
  on the sample.
- D2, LS1 and J4 are JLCPCB extended parts, and D2 has little stock; check
  before ordering. Any 3.0 x 1.0 mm side-view LED on the same pads fits D2.
