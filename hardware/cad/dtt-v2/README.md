# DTT v2 assembly

The whole DTT v2 in one model: the [rev 5 board](../../pcb/kicad-rev5/dtt_v2/)
with its parts, the 2.0 in touch panel, a 702035 LiPo, a two-part printed case
with a blue switch cover, and two suction cups that click into the rear cover.
42 x 70 x 17.4 mm (the rev 4 case is 50 x 95 x 22).

![Hero](images/DTT-v2-Hero.png)

| Front | Rear | Exploded |
| --- | --- | --- |
| ![Front](images/DTT-v2-Front.png) | ![Rear](images/DTT-v2-Rear.png) | ![Exploded](images/DTT-v2-Exploded.png) |

| Section | Section at the switch | Switch side |
| --- | --- | --- |
| ![Section](images/DTT-v2-Section-Long.png) | ![Switch section](images/DTT-v2-Section-Switch.png) | ![Switch](images/DTT-v2-Switch-Side.png) |

| BOOT hole | Through the BOOT hole | Charge LED |
| --- | --- | --- |
| ![BOOT](images/Detail-Boot-Pin.png) | ![BOOT section](images/Section-Boot-Pin.png) | ![LED](images/Detail-Charge-LED.png) |

| R+D emblem | ToF window | Screen ribbon through the board |
| --- | --- | --- |
| ![Emblem](images/Detail-Emblem.png) | ![ToF](images/Detail-ToF-Window.png) | ![FPC](images/Section-FPC.png) |

| Back | With its cups | From the side | Through the lower keyhole |
| --- | --- | --- | --- |
| ![Back](images/DTT-v2-Back.png) | ![Cups](images/DTT-v2-Rear-Cups.png) | ![Side](images/DTT-v2-Side-Cups.png) | ![Keyhole](images/Section-Keyhole.png) |

## How it goes together

- The glass sits on a 0.5 mm foam gasket under the front shell bezel. The
  board screws up to the front shell with four M2 x 16 flat-head screws
  through the rear cover, countersunk flush.
- The R+D emblem is engraved 0.6 mm into the top-left of the bezel and
  filled blue.
- The seam is at the back of the PCB, so USB-C, the PH6 port and the switch
  window are all in the rear cover.
- The screen's FPC goes down through a slot in the board just below the glass
  to its connector on the back.
- A red LED at the board edge, just above USB-C, shines through a 1 mm
  pinhole at the seam while the battery charges.
- BOOT is only for recovering from a bad firmware: push a paperclip into the
  hole in the white arrow on the back and switch on while holding it. A tube
  inside guides the clip onto the button.
- The battery lies behind USB-C and the module, on two ribs in the rear
  cover, between the two keyholes. Its leads leave the lower end and rise
  over the lower keyhole's roof to J2.
- The ToF looks out through a pill-shaped window centred at the bottom of the
  bezel. Its walls open outward, so the bezel stays clear of the sensor's 18°
  field out to about 26° off axis.
- Two 3/4 in suction cups click into keyholes in the rear cover, one below
  the battery and one above it, on the centreline. Pressed on the wall they
  are flush with the ends of the case (0.2 mm inside). Push each
  head through its round hole and slide the cup sideways until it clicks:
  the lower one slides left, the upper one right (seen from the back), so on
  the wall the case can't shift either way. Each head slides in a chamber
  roofed over inside the cover, so the board stays enclosed.

## Print

| Part | File | Colour | Orientation |
| --- | --- | --- | --- |
| Front shell | `parts/Front-Shell-Black.stl` + `parts/Front-Shell-Blue.stl` (emblem) as one object | black + blue | bezel face down |
| Rear cover | `parts/Rear-Cover-Black.stl` + `parts/Rear-Cover-White.stl` (BOOT icon) as one object | black + white | outer face down |
| Switch cover | `parts/Switch-Cover-Blue.stl` | blue | flange face down |

## Hardware

| Qty | Part |
| --- | --- |
| 4 | M2 x 16 flat head self-tapping screw |
| 1 | 702035 LiPo, 7 x 20 x 35 mm, 400 mAh, PH 2.0 plug |
| 2 | Suction cup, Uline S-17646 (3/4 in, 19 mm) |

## Source

`build_dtt_v2_assembly.py` builds everything in FreeCAD from
`parts/DTT-v2-Board.step` (the KiCad export). Every dimension and its basis is
in `PARAMS`. It writes `DTT-v2.FCStd` (one group per subassembly plus a
parameter sheet), `DTT-v2.step`, `parts/` and the checks: no interference
anywhere, and each cup goes in freely and holds the case up, down,
sideways and off the wall.
`render_dtt_v2.py` then makes the images.

```
FreeCADCmd hardware/cad/dtt-v2/build_dtt_v2_assembly.py
python3 hardware/cad/dtt-v2/render_dtt_v2.py
```

## Open items

- Panel glass outline (36 x 52 mm) and the FPC's exit, width and length are
  assumed until a sample arrives.
- The screws reach 2.5 mm into the front shell bosses. Check they hold.
- The 3/4 in cup's head and neck are scaled from the 1 3/4 in cup by Uline's
  nub sizes. Measure a sample before the keyholes are final.
  `DTT_CUP=S-17647` builds for the 1 1/8 in cup instead.
- A clockwise twist (seen from the front) is held only by the clicks for the
  first 13°, since both cups then slide toward their entries.
