# DTT v2 assembly

The whole DTT v2 in one model: the [rev 5 board](../boards/dtt_v2/)
with its parts, the 2.0 in touch panel, a 702035 LiPo, a two-part case with a
blue switch cover, and two suction cups that click into the rear cover. The
same model is printed now and can be injection moulded later.
42 x 70 x 19.8 mm (the rev 4 case is 50 x 95 x 22).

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

| Sticker | ToF window | Through the ToF window |
| --- | --- | --- |
| ![Sticker](images/Detail-Sticker.png) | ![ToF](images/Detail-ToF-Window.png) | ![ToF section](images/Section-ToF-Window.png) |

| Screen ribbons, section along the centre | Ribbons, foam pads and connectors, panel shown clear |
| --- | --- |
| ![Ribbons section](images/Section-FPC.png) | ![Ribbons](images/Detail-Ribbons.png) |

| Front buttons | Through a button | Across both buttons |
| --- | --- | --- |
| ![Buttons](images/Detail-Buttons.png) | ![Button section](images/Section-Button.png) | ![Buttons across](images/Section-Button-Across.png) |

| Paddles from inside | Button sticker (`parts/Button-Sticker.svg`) |
| --- | --- |
| ![Paddles](images/Detail-Buttons-Inside.png) | ![Button sticker](images/Button-Sticker.png) |

| ToF window into its seat | ToF window and ring | Screen adhesive frame |
| --- | --- | --- |
| ![ToF parts](images/Exploded-ToF-Window.png) | ![ToF window](images/Part-ToF-Window.png) | ![Screen frame](images/Part-Screen-Tape.png) |

| Back | With its cups | From the side | Through the lower keyhole |
| --- | --- | --- | --- |
| ![Back](images/DTT-v2-Back.png) | ![Cups](images/DTT-v2-Rear-Cups.png) | ![Side](images/DTT-v2-Side-Cups.png) | ![Keyhole](images/Section-Keyhole.png) |

## How it goes together

- The screen is EastRising's ER-TFT020-3 with the ER-TPC020-3 touch panel:
  a 35.0 x 49.0 mm cover lens over the LCD, 3.62 mm thick in all. The lens is
  bonded to the bezel by a 0.1 mm die-cut adhesive frame, so spit can't seep
  in round it. Three soft foam pads, stuck to both, fill the 1.5 mm between
  the LCD's back and the board: they hold the panel on the board and take the
  touch force into it. That gap leaves 0.3 mm over J3 and J5 under the
  thickest panel the datasheet allows (3.62 + 0.2 mm). Three thin ribs on
  each long wall of the front shell locate the lens, and the board rests on
  their tips. Four #4 x 1/2 in Torx flat-head screws, the rev 4
  DTT's 0408LTFB, go through the rear cover and the board into the front
  shell. Their heads sit 3.3 mm deep in counterbores.
- A 36.9 x 7.7 mm PET sticker with the R+D mark sits in a 0.3 mm recess
  across the top of the bezel. `parts/Sticker.svg` has its artwork and cut
  line.
- Two buttons sit either side of the ToF, level with it: SW3 on the left and
  SW4 on the right (seen from the front), tact switches on the board front.
  Each is pressed through a paddle cut free in the bezel plate by a 0.5 mm
  slot of one width, rounded at every corner: a 7.4 x 3.2 mm pad on a 1.8 mm
  wide, 0.8 mm thick neck, filleted into the pad and hinged at the lens edge
  (Y 6.8), since the lens is bonded to the bezel above it. The pad is a
  3.75 mm deep block that reaches down to the switch. A
  striker under it sits 0.1 mm over the switch's plunger. After that
  gap and the switch's 0.2 mm travel, two ribs beside the switch land on the
  board, so a hard press goes into the board, not the switch. The neck bends
  0.9% at most (1.9 N/mm at the striker). A press clicks at about 2.2 N on
  the striker and 2.5 N at the pad centre.
- A second sticker, 38.8 x 12.8 mm, covers the bezel below the screen and
  closes the button slots against spit. It sits in a 0.3 mm recess, its edge
  1.6 mm from the case's sides, its bottom end and the screen opening, with
  its corners concentric with the case's. It is 0.125 mm PET
  on 0.125 mm adhesive. The adhesive is cut away over each paddle and its slot
  (0.25 past it), so the film lies free on the pad and follows it. The
  adhesive round each free zone, at least 0.6 mm wide, seals the slots. A
  notch in the sticker leaves a raised island round the ToF opening, 0.47
  outside the opening and 1.0 mm outside the sensor's field (12 deg, as the
  bezel). Pill outlines printed on it mark the buttons.
  `parts/Button-Sticker.svg` has the artwork, cut line and adhesive-free
  zones.
- The seam runs straight round the case, level with the floor of the switch
  window. The switch window, the USB-C opening and the charge LED's slit are
  notches in the front shell's side, and the rear cover's edge closes them.
  The seam splits the PH6 opening. The switch cover rides on the switch's
  lever, so it goes in with the board.
- The screen's two ribbons fold round the LCD's bottom edge and run under
  it, between the foam pads, into J3 (display) and J5 (touch) on the front
  of the board: Hirose FH34SRJ connectors, 1.0 mm high, mouths toward the
  bottom end. Each fold starts 0.5 mm from the panel and has an inside radius
  of 1.0 mm or more (1.03 mm display, 1.29 mm touch), with about 2 mm of
  ribbon to spare beyond the tightest fold the panel allows, against 0.85 mm
  of tolerance. Nothing holds a ribbon in its fold, so it takes its own
  radius. The datasheet gives neither the ribbons' thickness nor a bend
  radius: the folds assume 0.15 mm (display, one copper layer) and 0.21 mm
  (touch, two), the standard builds for ribbons with these tips, and 1.0 mm
  is the strictest limit found in display makers' specifications (Kyocera's;
  Sharp asks 0.7 mm). The folds stand 1.6 mm below the lens edge at most,
  2.3 mm from the paddles and 2.7 mm from the lower bosses. The panel in the
  model is DS1's 3D model from the board, with the ribbons folded as fitted.
- A red LED at the board edge, just above USB-C, shines through a 1 mm slit
  in the side while the battery charges.
- BOOT is only for recovering from a bad firmware: push a paperclip into the
  hole in the arrow moulded into the back and switch on while holding it. A
  tube inside guides the clip onto the button.
- The battery lies behind USB-C and the module, on two ribs in the rear
  cover, between the two keyholes. Its leads leave the lower end and rise
  over the lower keyhole's roof to J2.
- The ToF looks out through a pill-shaped opening centred at the bottom of the
  bezel. Its walls open outward at 10°, so the bezel stays clear of the
  sensor's 18° field out to about 17° off axis; the sensor's face is 5.3 mm
  behind the bezel face. Behind it a 0.5 mm IR-clear PMMA window,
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
- Draft: 1° on the walls, 0.5° on posts, ribs, lips, the ToF window seat,
  chamber walls, and the button pads, strikers and stop ribs.
- The switch window, USB-C, the LED slit and PH6 are notches open to the
  seam. The USB-C opening is a pill's upper half with straight sides down to
  the seam, so its round ends need no side action.
- The BOOT arrow is a 0.6 mm recess moulded into the back.
- Left square for the toolmaker: holes (core pins), the side notches, the
  keyhole slots and chamber insides (shut-offs), the button slots
  (shut-offs), the switch channel and the recess walls. The paddles need no
  slides.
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
plate is 1.1 mm, leaving 0.8 under the sticker recesses (the button necks)
and over the ToF window seat, the stop ribs are 0.8 wide, the rear cover's lip and the front shell wall outside it are 0.8, and the
BOOT arrow is 0.4 deep in the 1.2 mm floor. The switch cover's flange is 0.7,
the room between the switch body and the wall. Each part's `.fab.json` in
`parts/` records its size and volume; they are printed in-house, not ordered.

## Hardware

| Qty | Part |
| --- | --- |
| 1 | [DTT v2 board](../boards/dtt_v2/), assembled from its `production/` files |
| 1 | Screen: EastRising ER-TFT020-3 with the ER-TPC020-3 capacitive touch panel bonded on (buydisplay.com). 2.0 in 240 x 320 IPS, ST7789 and CST816D; lens 35.0 x 49.0 mm, 3.62 mm thick; ribbons of 14 and 6 ways at 0.5 mm. [Datasheet](https://www.buydisplay.com/download/manual/ER-TFT020-3_Datasheet.pdf), drawing 3.2. DS1 on the board |
| 3 | Foam pads under the LCD: 2.0 mm soft foam with adhesive on both faces, 7 x 42, 25.8 x 7 and 2.8 x 21 mm (`FoamPads` in the build script) |
| 4 | #4 x 1/2 in Torx flat head self-tapping screw, 0408LTFB (as rev 4) |
| 1 | 702035 LiPo, 7 x 20 x 35 mm, 400 mAh, PH 2.0 plug with + on pin 1 (as rev 4) |
| 2 | Suction cup, Uline S-17646 (3/4 in, 19 mm) |
| 1 | Bezel sticker, 0.25 mm PET, cut to `parts/Sticker.svg` |
| 1 | Button sticker, 0.125 mm printed PET on 0.125 mm water-resistant adhesive, the adhesive kiss-cut away inside the dashed zones, cut to `parts/Button-Sticker.svg` |
| 1 | ToF window with adhesive ring: 7 x 4 x 0.5 mm clear PMMA, over 87% transmission and under 1% haze at 940 nm, with a 0.1 mm 3M 93010LE ring on one face. `parts/ToF-Window.step`, sheet 1 of `parts/ToF-Window-and-Tapes.pdf` |
| 1 | Screen adhesive frame, 0.1 mm 3M 93010LE, die-cut. `parts/Screen-Adhesive.step`, sheet 2 |

An acrylic lens maker or a die-cut converter can make both from the PDF.
Peel the window's liner and press it into its seat before the board goes in.

## Build

1. Trim the USB-C shell legs flush on the front of the board.
2. Peel the ToF window's liner and press it into its seat under the bezel.
3. Stick the screen adhesive frame round the bezel opening and peel its
   second liner.
4. Stick the three foam pads on the front of the board: down the right side,
   across the top and down the left of the LCD's area, clear of J3, J5 and
   C16. Leave the liners on their upper faces.
5. Lay the board front up. Stand the panel on its ribbon edge across the
   board, just above the buttons, its back toward the connectors like an open
   lid. Slide the display ribbon into J3 and the touch ribbon into J5, each
   flat on the board and fully home, and press each lock down at its middle.
6. Lower the panel onto the foam, plug in USB and check the picture and the
   touch. A ribbon can still be re-seated now.
7. Lift the panel's top edge, peel the foam's liners and lower it again: the
   lens centred on the board, 1.5 mm inside each long edge, its bottom edge
   8.8 mm above the board's. Press it onto the foam. The ribbons fold round
   its bottom edge by themselves. Do not crease them or tape them down, and
   never lift the panel by them.
8. Slide the switch cover onto the switch's lever, grip outward.
9. Turn the board and panel over and lower them into the front shell, panel
   first: the ribs guide the lens onto the adhesive frame and the board lands
   on the rib tips, the switch cover's grip going into its window. Press on
   the board over the screen to bond the lens.
10. Lay the battery on the rear cover's ribs, plug it into J2, close the rear
    cover and drive the four screws.
11. Stick the sticker in its recess. Stick the button sticker in its recess
    round the ToF, then press it down round each button, not on the buttons,
    so the adhesive seals the slots. Click the cups in: the lower one slides
    left, the upper one right, seen from the back.

## Source

`build_dtt_v2_assembly.py` builds everything in FreeCAD from
`parts/DTT-v2-Board.step` (the KiCad export) and the panel's model in the
board's `dtt_v2.3dshapes/`. Every dimension and its basis is in `PARAMS`; the
screen's are from its datasheet, and the build checks the panel's model
against them, each ribbon's fold radius and spare length, and the room under
the LCD for the thickest panel. It writes `DTT-v2.FCStd` (one group per subassembly, in the
render colours, plus a parameter sheet), `DTT-v2.step`, `parts/` and the
checks: no interference anywhere, each cup goes in freely and holds the
case up, down, sideways and off the wall, and the buttons. Their checks
cover the striker gap and the stop, the paddles pressed to and past the stop
against the panel, the ToF window, the ribbons, the board, the window seat and
the bosses, the slots under the button sticker's film, its bond width, its
clearance to the ToF field, and the flexure's strain and press force. It
also writes both stickers' SVGs.
`render_dtt_v2.py` then makes the images, and `draw_dtt_v2_parts.py` the
window and adhesive drawing (it needs Chrome or Chromium).

```
FreeCADCmd mech/build_dtt_v2_assembly.py
python3 mech/render_dtt_v2.py
python3 mech/draw_dtt_v2_parts.py
```

## Open items

- Check on a panel sample what the datasheet does not give: the ribbons'
  thickness where they fold (0.15 and 0.21 mm assumed) and the maker's
  smallest bend radius (1.0 mm assumed); the height of the touch controller
  on its ribbon with its stiffener (1.16 mm assumed, 1.3 mm free under the
  thickest panel) and of the backlight's solder joint on the display ribbon
  (0.4 mm assumed).
- The screen adhesive frame's bands are 1.0 mm at the top and 1.2 mm at the
  sides, all the lens's border allows. Check with the converter that the tape
  holds at that width, and that the foam pads carry a press without lifting
  the lens.
- Build the first unit by the steps above and check the lens goes between
  the ribs (0.05 mm a side) with the panel stuck on the board: the foam has to
  shear by as much as the panel was placed off centre. A jig that sets the
  panel on the board would make step 7 repeatable.
- Each button pad is a 3.75 mm deep block, thick for moulding. Core it out or
  fit a taller switch before tooling.
- The screws reach 2.5 mm into the front shell bosses. Check they hold.
- The 3/4 in cup's head and neck are scaled from the 1 3/4 in cup by Uline's
  nub sizes. Measure a sample before the keyholes are final.
  `DTT_CUP=S-17647` builds for the 1 1/8 in cup instead.
- A clockwise twist (seen from the front) is held only by the clicks for the
  first 13°, since both cups then slide toward their entries.
- Check on the first print that the buzzer is loud enough through the back
  hole, and the ToF's crosstalk with its window in place: the sensor looks
  out through a 4.4 mm deep opening above the window.
- Print the front shell and feel the buttons' click. The flexure numbers
  assume a 2.2 GPa resin allowed 2% repeated strain (about a third of
  standard SLA resin's elongation at break). A tough resin is safer for the
  neck. Tune `BtnNeck` (force) and `BtnGap` / `BtnStop` (preload and stop)
  after the sample.
- Button sticker: pick the PET and a water-resistant adhesive with the
  converter, and check the bond holds round the slots after many presses.
