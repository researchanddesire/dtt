# DTT v2 assembly

The whole DTT v2 in one model: the [rev 5 board](../boards/dtt_v2/)
with its parts, the 2.0 in touch panel, a 702035 LiPo, a two-part case with a
blue switch cover, and two suction cups that click into the rear cover. The
same model is printed now and can be injection moulded later.
42 x 70 x 17.5 mm (the rev 4 case is 50 x 95 x 22).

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

| Sticker | ToF window | Through the ToF window | Screen ribbon through the board |
| --- | --- | --- | --- |
| ![Sticker](images/Detail-Sticker.png) | ![ToF](images/Detail-ToF-Window.png) | ![ToF section](images/Section-ToF-Window.png) | ![FPC](images/Section-FPC.png) |

| ToF window into its seat | ToF window and ring | Screen adhesive frame |
| --- | --- | --- |
| ![ToF parts](images/Exploded-ToF-Window.png) | ![ToF window](images/Part-ToF-Window.png) | ![Screen frame](images/Part-Screen-Tape.png) |

| Back | With its cups | From the side | Through the lower keyhole |
| --- | --- | --- | --- |
| ![Back](images/DTT-v2-Back.png) | ![Cups](images/DTT-v2-Rear-Cups.png) | ![Side](images/DTT-v2-Side-Cups.png) | ![Keyhole](images/Section-Keyhole.png) |

## How it goes together

- The glass sits on a 0.5 mm foam gasket and is bonded to the bezel by a
  0.1 mm die-cut adhesive frame, so spit can't seep in round it. Three thin
  ribs on each long wall of the front shell locate the glass, and the board
  rests on their tips. Four #4 x 1/2 in Torx flat-head screws, the rev 4
  DTT's 0408LTFB, go through the rear cover and the board into the front
  shell. Their heads sit 3.3 mm deep in counterbores.
- A 36.9 x 7.7 mm PET sticker with the R+D mark sits in a 0.3 mm recess
  across the top of the bezel. `parts/Sticker.svg` has its artwork and cut
  line.
- The seam runs straight round the case, level with the floor of the switch
  window. The switch window, the USB-C opening and the charge LED's slit are
  notches in the front shell's side, and the rear cover's edge closes them.
  The seam splits the PH6 opening. The switch cover rides on the switch's
  lever, so it goes in with the board.
- The screen's FPC goes down through a slot in the board just below the glass
  to its connector on the back, J3 (TE 2-1734839-1). J3's mouth is 2.85 mm
  from the slot, so the tail's stiffener lies flat before the cable bends.
  KiCad has no 3D model for J3, so the assembly draws it from TE's drawing.
- A red LED at the board edge, just above USB-C, shines through a 1 mm slit
  in the side while the battery charges.
- BOOT is only for recovering from a bad firmware: push a paperclip into the
  hole in the arrow moulded into the back and switch on while holding it. A
  tube inside guides the clip onto the button.
- The battery lies behind USB-C and the module, on two ribs in the rear
  cover, between the two keyholes. Its leads leave the lower end and rise
  over the lower keyhole's roof to J2.
- The ToF looks out through a pill-shaped opening centred at the bottom of the
  bezel. Its walls open outward, so the bezel stays clear of the sensor's 18°
  field out to about 26° off axis. Behind it a 0.5 mm IR-clear PMMA window,
  bonded into a seat under the bezel with a 0.1 mm adhesive ring, keeps spit
  off the sensor. It is 0.3 mm above the sensor, inside ST's 0.6 mm limit for
  a window with no gasket (AN5231). The ring's opening is 0.2 mm wider all
  round than the bezel's, more than the window's 0.15 mm play in its seat, so
  no adhesive shows and the ring bonds 0.6 mm wide wherever the window sits.
  Firmware runs ST's crosstalk calibration with the window in place.
- The piezo buzzer on the back of the board sounds through a 1.5 mm hole in
  the back, which faces the wall, away from spit.
- Two 3/4 in suction cups click into keyholes in the rear cover, one below
  the battery and one above it, on the centreline. Pressed on the wall they
  are flush with the ends of the case (0.2 mm inside). Push each
  head through its round hole and slide the cup sideways until it clicks:
  the lower one slides left, the upper one right (seen from the back), so on
  the wall the case can't shift either way. Each head slides in a chamber
  inside the cover. The chamber roof has windows over the land, so it moulds
  without side actions; with a cup out you can glimpse the board through them
  at an angle.

## Moulding

- Both shells part at the seam and pull straight out; the switch cover pulls
  sideways. Nothing is undercut.
- Draft: 1° on the walls, 0.5° on posts, ribs, lips, the ToF window seat and
  chamber walls.
- The switch window, USB-C, the LED slit and PH6 are notches open to the
  seam. The USB-C opening is a pill's upper half with straight sides down to
  the seam, so its round ends need no side action.
- The BOOT arrow is a 0.6 mm recess moulded into the back.
- Left square for the toolmaker: holes (core pins), the side notches, the
  keyhole slots and chamber insides (shut-offs), the switch channel and the
  recess walls.
- Check it with `dfm_check.py` (needs trimesh, embreex and cascadio):

```
cd mech
python3 dfm_check.py parts/Front-Shell-Black.step parts/Rear-Cover-Black.step
python3 dfm_check.py --pull x parts/Switch-Cover-Blue.step
```

## Print

| Part | File | Colour | Orientation |
| --- | --- | --- | --- |
| Front shell | `parts/Front-Shell-Black.stl` | black | bezel face down |
| Rear cover | `parts/Rear-Cover-Black.stl` | black | outer face down |
| Switch cover | `parts/Switch-Cover-Blue.stl` | blue | flange face down |

The shells are printed in SLA resin. Their walls are 0.8 mm or more: the bezel
plate is 1.1 mm, leaving 0.8 under the sticker recess and over the ToF window
seat, the rear cover's lip and the front shell wall outside it are 0.8, and the
BOOT arrow is 0.4 deep in the 1.2 mm floor. The switch cover's flange is 0.7,
the room between the switch body and the wall. Each part's `.fab.json` in
`parts/` records its size and volume; they are printed in-house, not ordered.

## Hardware

| Qty | Part |
| --- | --- |
| 1 | [DTT v2 board](../boards/dtt_v2/), assembled from its `production/` files |
| 1 | 2.0 in 240 x 320 IPS panel with CST816D touch and a 21-pin 0.5 mm FPC, the one in Waveshare's 2inch Capacitive Touch LCD |
| 1 | Foam gasket under the panel, 0.5 mm double-sided foam tape |
| 4 | #4 x 1/2 in Torx flat head self-tapping screw, 0408LTFB (as rev 4) |
| 1 | 702035 LiPo, 7 x 20 x 35 mm, 400 mAh, PH 2.0 plug with + on pin 1 (as rev 4) |
| 2 | Suction cup, Uline S-17646 (3/4 in, 19 mm) |
| 1 | Bezel sticker, 0.25 mm PET, cut to `parts/Sticker.svg` |
| 1 | ToF window with adhesive ring: 7 x 4 x 0.5 mm clear PMMA, over 87% transmission and under 1% haze at 940 nm, with a 0.1 mm 3M 93010LE ring on one face. `parts/ToF-Window.step`, sheet 1 of `parts/ToF-Window-and-Tapes.pdf` |
| 1 | Screen adhesive frame, 0.1 mm 3M 93010LE, die-cut. `parts/Screen-Adhesive.step`, sheet 2 |

An acrylic lens maker or a die-cut converter can make both from the PDF.
Peel the window's liner and press it into its seat before the board goes in.

## Build

1. Trim the USB-C shell legs flush on the front of the board.
2. Peel the ToF window's liner and press it into its seat under the bezel.
3. Stick the screen adhesive frame round the bezel opening and peel its
   second liner.
4. Press the panel face down onto the frame, between the ribs, FPC at the
   ToF end. Put the foam gasket on its back.
5. Slide the switch cover onto the switch's lever, grip outward.
6. Pass the FPC through the board's slot and lay the board on the rib tips,
   the switch cover's grip going into its window. Latch the FPC into J3 on
   the back.
7. Lay the battery on the rear cover's ribs, plug it into J2, close the rear
   cover and drive the four screws.
8. Stick the sticker in its recess. Click the cups in: the lower one slides
   left, the upper one right, seen from the back.

## Source

`build_dtt_v2_assembly.py` builds everything in FreeCAD from
`parts/DTT-v2-Board.step` (the KiCad export). Every dimension and its basis is
in `PARAMS`. It writes `DTT-v2.FCStd` (one group per subassembly, in the
render colours, plus a parameter sheet), `DTT-v2.step`, `parts/` and the
checks: no interference anywhere, and each cup goes in freely and holds the
case up, down, sideways and off the wall.
`render_dtt_v2.py` then makes the images, and `draw_dtt_v2_parts.py` the
window and adhesive drawing (it needs Chrome or Chromium).

```
FreeCADCmd mech/build_dtt_v2_assembly.py
python3 mech/render_dtt_v2.py
python3 mech/draw_dtt_v2_parts.py
```

## Open items

- Panel glass outline (36 x 52 mm) and the FPC's exit and length are
  assumed until a sample arrives. The screen adhesive frame follows the glass.
  At J3 the FPC is 11.0 mm wide, as TE's drawing asks for 21 pins.
- The screws reach 2.5 mm into the front shell bosses. Check they hold.
- The 3/4 in cup's head and neck are scaled from the 1 3/4 in cup by Uline's
  nub sizes. Measure a sample before the keyholes are final.
  `DTT_CUP=S-17647` builds for the 1 1/8 in cup instead.
- A clockwise twist (seen from the front) is held only by the clicks for the
  first 13°, since both cups then slide toward their entries.
- Check on the first print that the buzzer is loud enough through the back
  hole, and the ToF's crosstalk with its window in place.
