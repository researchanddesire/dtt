"""Build the DTT v2 assembly: board, screen, battery, case, switch cover and the suction cups.

Headless FreeCAD 1.0+:
    FreeCADCmd build_dtt_v2_assembly.py
It writes DTT-v2.FCStd and DTT-v2.step beside this script, the printed parts in parts/ (STEP and
STL) and render meshes plus scene files in build/ (git-ignored), which render_scenes.py turns into
images/.

Device coordinates: X across the board (right when you face the screen with the top end up), Y along
it (bottom end, toward the toy, at Y 0; top end at Y 64), Z out of the front face. The PCB front face
is Z 0, its back face Z -1.6. The wall is at -Z.

Board geometry comes from boards/dtt_v2 (board 38 x 64, R3): a KiCad STEP export
in parts/DTT-v2-Board.step and the part positions below, which match the board.
"""
import math
import os
import re
import sys
import json

import FreeCAD as App
import Part

HERE = os.path.dirname(os.path.abspath(__file__))
PARTS = os.path.join(HERE, 'parts')
BUILD = os.path.join(HERE, 'build')
LOGO = os.path.join(PARTS, 'RD-Logo.svg')
BOARD_STEP = os.environ.get('DTT_BOARD_STEP', os.path.join(PARTS, 'DTT-v2-Board.step'))
PANEL_STEP = os.environ.get('DTT_PANEL_STEP', os.path.join(
    HERE, '..', 'boards', 'dtt_v2', 'dtt_v2.3dshapes', 'Display_EastRising_ER-TFT020-3_ER-TPC020-3.step'))
V = App.Vector
FAR = 400.0

# name: (value, basis)
PARAMS = {
    # board (boards/dtt_v2)
    'PcbW': (38.0, 'board'), 'PcbL': (66.0, 'board'), 'PcbY0': (-2.0, 'board: bottom edge'), 'PcbT': (1.6, 'board'),
    'PcbR': (3.0, 'board corners'),
    'Holes': ([(-16.0, 2.5), (16.0, 2.5), (-16.0, 61.5), (16.0, 61.5)], 'board: case-screw holes, 3.2 mm'),
    'Screws': ([(-16.0, 2.5), (16.0, 2.5), (-16.0, 61.5), (16.0, 61.5)],
               'design: the rev 4 DTT\'s screws (0408LTFB, #4 x 1/2 in Torx flat head, self-tapping) through the rear '
               'face at all four holes, clear of the keyholes'),
    # screen: EastRising ER-TFT020-3 (2.0 in 240x320 IPS, ST7789) with the ER-TPC020-3 capacitive touch panel
    # (CST816D). Sizes from ER-TFT020-3_Datasheet.pdf, drawing 3.2 (https://www.buydisplay.com/download/manual/).
    # The panel itself is DS1's 3D model on the board, ribbons folded as fitted, loaded by panel().
    # Not in the datasheet and assumed, on the thick side: the ribbons' thickness, the touch controller on its
    # ribbon (0.75 tall over a 0.20 stiffener) and the backlight's solder joint on the display ribbon (0.40).
    'GlassW': (35.0, 'datasheet: cover lens 35.00 +/- 0.05'), 'GlassL': (49.0, 'datasheet: cover lens 49.00 +/- 0.05'),
    'GlassT': (3.62, 'datasheet: 3.62 +/- 0.2 overall: LCD 2.05, bond 0.17, touch sensor 0.30, cover lens 1.10'),
    'Lcd': ((34.6, 47.8, 2.05, 1.0), 'datasheet: LCD module width, length and thickness, and its bottom edge above '
            'the lens bottom edge; it is 0.2 inside the lens at the sides and the top'),
    'GlassY0': (6.8, 'design: lens bottom edge, which puts the active area where the bezel opening is'),
    'GlassFoam': (1.5, 'design: board to the LCD back, held by foam pads beside the ribbons. It clears J3 and J5 '
                  '(1.0 high) and the touch controller by 0.3 or more under the thickest panel (GlassTol), and '
                  'gives each ribbon room to fold at RibbonFold or more'),
    'GlassTol': (0.2, 'datasheet: tolerance on the panel\'s overall thickness'),
    'FoamPads': (((9.8, 10.0, 16.8, 52.0), (-16.8, 46.5, 9.0, 53.5), (-16.8, 24.0, -14.0, 45.0)),
                 'design: soft foam pads between the board and the LCD back, x0, y0, x1, y1: beside the ribbons, J3, '
                 'J5 and C16. 2.0 mm soft foam with adhesive on both faces, pressed to GlassFoam: they hold the panel on '
                 'the board, so the ribbons never carry it, and take the touch force into the board'),
    'ActiveW': (30.6, 'datasheet: 240 x 0.1275 mm'), 'ActiveL': (40.8, 'datasheet: 320 x 0.1275 mm'),
    'ActiveBottom': (6.2, 'datasheet: active area to the lens edge at the ribbon end (2.0 at the top, 2.2 at the '
                     'sides)'),
    'PanelXY': ((0.0, 33.4), 'board: DS1, the centre of the active area'),
    'Ribbons': (((7.5, 36.75, 14), (3.5, 31.0, 6)), 'datasheet: display ribbon width, length from the LCD edge and '
                'ways; touch ribbon width, length from the lens edge and ways. 0.5 mm pitch, both +/- 0.5 long, '
                '0.3 thick at the stiffened tips'),
    'RibbonT': ((0.15, 0.21), 'assumed: thickness of the display and the touch ribbon where they fold. Hirose\'s '
                'standard builds for ribbons with these 0.3 tips are 0.135 with one copper layer and 0.21 with two '
                '(FH34SRJ catalogue). The display ribbon has all its pads on one face; the touch ribbon carries a '
                'chip'),
    'RibbonFold': (1.0, 'rule: smallest inside radius of a ribbon fold: the strictest limit display makers publish '
                   'for their ribbons (Kyocera over 1.0, Sharp over 0.7), and 6 times RibbonT or more'),
    'RibbonTol': ((0.5, 0.35), 'datasheet: ribbon length tolerance; estimate: where the panel and connector '
                  'sit along the board'),
    # J3 (display, 14 ways) and J5 (touch, 6 ways): Hirose FH34SRJ-nS-0.5SH(50) on the board front under the LCD,
    # mouths toward the bottom end. Each ribbon folds round the LCD's bottom edge and runs under it into one. They
    # sit where each ribbon has length to spare for a fold of RibbonFold that starts 0.5 from the panel.
    'J3XY': ((0.0, 39.1), 'board: J3 body centre'), 'J5XY': ((-9.73, 32.2), 'board: J5 body centre'),
    'FpcConn': ((2.5, 3.8, 1.0, 2.875), 'Hirose FH34SRJ drawing: body length over 0.5 x (ways - 1), depth, height; '
                'how far the ribbon goes in from the mouth (estimated from the contact position)'),
    # ToF
    'TofXY': ((0.0, 0.3), 'board: U5, front, centred at the bottom end'), 'TofBody': ((4.4, 2.4, 1.0), 'VL53L4CD datasheet: 4.4 x 2.4 x 1.0'),
    'TofWin': ((5.0, 2.4), 'design: pill opening at the bezel underside, long axis along the sensor; 0.2 inside the '
               'adhesive ring\'s opening all round, more than the seat gap, so no adhesive shows in it'),
    'TofWinTaper': (10.0, 'design: window walls open outward, deg; as steep as the checked field allows, so the '
                    'opening at the face stays inside the button sticker\'s island'),
    'TofApert': (1.3, 'estimate: emitter and receiver within 1.3 of the sensor centre, 0.3 radius'),
    'TofCone': (12.0, 'design: checked half-angle, the 18 deg field (9 deg half) plus 3 deg margin'),
    'TofCover': ((7.0, 4.0, 0.5), 'design: IR-clear PMMA window over the sensor, L x W x T, bonded under a seat in '
                 'the bezel so liquid on the face stays out. ST AN5231 rev 2: over 87% at 940 nm, haze under 1%, '
                 'thinner is better'),
    'TofCoverGap': (0.3, 'design: air gap from the sensor top to the window; AN5231 rev 2 asks under 0.6 for the '
                    'VL53L4CD without a gasket'),
    'TofCoverTape': (0.1, 'design: die-cut adhesive ring between the window and its seat'),
    'TofTapeHole': ((5.4, 2.8), 'design: pill opening in the adhesive ring; bands 0.6 at the sides, 0.8 at the ends'),
    'TofSeat': ((0.3, 0.8, 0.15), 'design: seat under the bezel: pocket depth, wall round the pocket, gap round the '
                'window (enough for a printed pocket)'),
    # battery: rev 4 uses a 702035 LiPo; a 502035 drops the case by 2 mm
    'BatT': (7.0, 'rev 4 battery 702035'), 'BatW': (20.0, 'rev 4 battery'), 'BatL': (35.0, 'rev 4 battery'),
    'BatX': (1.5, 'design: battery centre right of the board centre, clear of the PH6 connector J4 (body to X -8.8)'),
    'BatY0': (14.35, 'design: battery bottom end. The keyhole clicks are placed from it, and this centres them on the case'),
    'BatZ': (-5.0, 'design: battery front face, behind the ESP32 module and the USB-C shell'),
    # case
    'Wall': (1.75, 'design: 0.25 beside the board'),
    'Draft': (1.0, 'design: walls, outside and in, narrowing away from the seam (the parting line of both shells), deg'),
    'PostDraft': (0.5, 'design: screw posts and bosses, deg a side'),
    'LipGap': (0.6, 'design: the lip stops this far either side of each side opening and of the switch cover\'s channel; '
               'the front shell\'s pocket for it stops 0.3 before that, so the wall beside each opening is solid'),
    'CaseX': (21.0, 'design: half width = board 19 + 0.25 + wall'),
    'CaseY0': (-4.0, 'design: bottom end face, 0.25 past the board plus the wall'),
    'CaseY1': (66.0, 'design: top end face, 0.25 past the board plus the wall'),
    'CaseR': (4.0, 'design: plan corners, board R3 + 1'),
    'TopZ': (6.32, 'design: bezel top: GlassFoam, the panel (GlassT), 0.1 for the adhesive frame and PlateT'),
    'PlateT': (1.1, 'design: bezel plate; leaves 0.8 under the sticker recess and over the ToF window seat, the SLA '
               'minimum wall'),
    'TopFillet': (1.2, 'design: same round as the rev 4 enclosed case'),
    'SeamZ': (-4.95, 'design: one straight line all round, at the floor of the switch window (GripZ[0] - SliderClear). '
              'The switch window, USB-C and the LED slit are notches in the front shell, closed by the rear cover\'s edge'),
    'RearZ': (-13.5, 'design: battery back -12.0, 0.3 clearance, 1.2 floor'),
    'Floor': (1.2, 'design'),
    'BottomChamfer': (0.8, 'design'),
    'WindowMargin': (0.4, 'design: bezel opening past the active area'),
    'ScreenTape': ((0.3, 0.3), 'design: die-cut adhesive frame from the glass top to the bezel underside: inset from '
                   'the glass edge, and its opening this far past the bezel opening so it stays hidden'),
    'WindowChamfer': (0.6, 'design: 45 deg on the bezel opening'),
    'ScrewD': (2.8, '0408LTFB: #4 thread'), 'ScrewLen': (12.7, '0408LTFB: 1/2 in overall, head included'),
    'ScrewTipZ': (2.5, 'design: screw tip in its boss, which puts the head 3.3 into the rear face'),
    'BossD': (5.6, 'design: screw bosses in the front shell, twice the screw; the lower two end 1.5 short of the lens'),
    'PilotD': (2.4, 'design: #4 self-tapping pilot'), 'PilotDepth': (3.0, 'design: 0.5 past the screw tip'),
    'ScrewClearD': (3.2, 'design'), 'CskD': (5.9, 'design: 82 deg countersink, #4 flat head 5.7 max'),
    'CboreD': (6.3, 'design: counterbore from the rear face down to the countersink, as on the rev 4 enclosed case'),
    'PostD': ((8.3, 5.6, 0.45), 'design: rear cover screw posts: round the counterbore and countersink, round the screw '
              'above them, and how far above the countersink the post steps in'),
    'LipT': (0.8, 'design: rear cover lip inside the front shell wall; leaves the wall outside it 0.8, the SLA minimum'), 'LipH': (1.5, 'design'),
    'LipClear': (0.15, 'design'),
    'GlassRibs': ((9.0, 31.0, 53.0), 'design: ribs on each long wall of the front shell, Y, beside the glass; they '
                  'locate it and the board rests on their tips'),
    'RibW': (1.7, 'design: rib depth from the wall, to X 17.55, 0.05 off the lens'),
    'RibT': (1.0, 'design: rib thickness, under 0.6 of the wall'),
    # side openings (device Y / Z)
    'LedXY': ((19.0, 36.25), 'board: D2, side-view charge LED on the back, lens at the board edge'),
    'LedBody': ((3.0, 2.0, 1.0), 'Kingbright KPA-3010: length along the edge, depth with the lens, height'),
    'LedSlit': (1.0, 'design: slit through the front shell wall in front of the lens, from the seam up to the board'),
    'UsbY': (28.0, 'board: J1'), 'UsbZ': (-3.23, 'board: J1 shell centre'), 'UsbWH': ((9.6, 3.8), 'design: HRO plug 8.3 x 2.6 + 0.6'),
    'Ph6Y': (28.5, 'board: J4'), 'Ph6Z': (-4.9, 'design: opening centre; J4\'s body is z -7.6 to the board'),
    'Ph6WH': ((15.0, 6.6), 'design: PHR-6 housing 13 x 5; from 0.6 below J4 up to the board, split by the seam'),
    'Sw2XY': ((-14.0, 42.5), 'board: SW2 BOOT, a top-push TS-1187A on the board back, plunger toward the rear cover'),
    'Sw2Body': (5.1, 'TS-1187A'), 'Sw2H': (1.5, 'TS-1187A: board to plunger top'),
    'PinBoreD': (1.5, 'design: paperclip bore, prints about 1.2 as a vertical hole'),
    'PinCskD': (2.5, 'design: lead-in on the outer face'),
    'BuzzerXY': ((14.05, 48.6), 'board: LS1, a 9 x 9 x 1.9 piezo on the board back, sound hole toward the rear cover'),
    'SoundHoleD': (1.5, 'design: hole through the back under the buzzer; it faces the wall, away from drool'),
    'PinTubeOD': (3.4, 'design: guide tube up from the floor so the clip lands on the plunger'),
    'PinTubeGap': (1.0, 'design: tube top to the plunger'),
    'Sticker': ((-18.6, 55.8, 18.6, 63.8, 1.5), 'design: recess for the printed sticker on the bezel above the window, '
                'x0, y0, x1, y1, corner radius; 1.0 from the window chamfer and the top round'),
    'StickerT': ((0.3, 0.25, 0.15), 'design: recess depth, sticker thickness (printed PET), gap round the sticker'),
    'StickerMark': ((-16.3, 62.8, 6.0), 'design: R+D mark (parts/RD-Logo.svg, from the Lockbox) on the sticker, its '
                    'left, top and height; left edge in line with the window chamfer'),
    # front buttons: SW3 (left, GPIO1) and SW4 (right, GPIO2) on the board front beside the ToF, each pressed by a
    # paddle cut free in the bezel plate. Every size is for the right paddle; the left one mirrors it in X.
    'BtnXY': ((8.8, 0.0), 'board: SW3 / SW4 plunger centres, X +/-8.8, Y 0; the switches turn the same way'),
    'BtnBody': ((3.9, 3.0, 2.0, 1.8), 'XUNPU TS-1088-AR02016 drawing: body X x Y, board to plunger top, plunger dia'),
    'BtnPadsX': (2.75, 'footprint: outer pad edge from the switch centre (pads 1.05 x 2.0 at +/-2.225)'),
    'BtnTravel': (0.2, 'TS-1088 drawing: travel 0.2 +/- 0.1'),
    'BtnForce': (1.6, 'TS-1088-AR02016: operating force 160 +/- 50 gf'),
    'BtnHinge': (6.8, 'design: hinge line at the lens bottom edge (GlassY0, checked); above it the lens is bonded to '
                 'the bezel and nothing moves'),
    'BtnPad': ((5.1, 12.5, -1.0, 2.2, 0.5), 'design: pressing pad x0, x1, y0, y1, corner radius: 7.4 x 3.2, a thumb\'s '
               'width; inside the slot 0.15 clear of the ToF window seat (X 4.45) and 0.2 clear of the lower boss '
               '(X 13.2); its free end as low as the button sticker\'s bond under it allows'),
    'BtnFillet': (0.6, 'design: round where the neck meets the pad, so the slot keeps one width round it'),
    'BtnNeck': (1.8, 'design: neck width from the pad up to the hinge, centred on the switch; sets the spring rate'),
    'BtnSlot': (0.5, 'design: slot round each paddle, through the plate; it ends in a 0.25 round each side of the neck '
                'at Y 6.55, under the hinge line'),
    'BtnPadZ': ((0.125, 2.4), 'design: pad top this far proud of the sticker recess floor, so the film lies on it '
                'where its adhesive is cut away; pad underside, 0.4 over the switch (the pad is a 3.75 thick block '
                'under this panel\'s taller bezel, stiff against the neck)'),
    'BtnGap': (0.1, 'design: preload gap from the striker to the plunger at rest'),
    'BtnStriker': (1.2, 'design: striker nub dia, centred on the plunger (1.8)'),
    'BtnStop': ((2.85, 0.8, 0.8), 'design: hard-stop ribs beside the switch: inner face from the switch centre, width, '
                'length in Y centred on the plunger, inside the pad\'s drafted outline. They land on bare board '
                '(solder mask) 0.10 outside the pads and 0.35 outside the switch terminals '
                'once the striker has moved BtnGap + BtnTravel, so a heavier press goes into the board, not the switch'),
    'BtnResin': ((2200.0, 2.0), 'assumed: shell modulus MPa and allowed repeated strain %: SLA standard resin breaks '
                 'at about 6% (a third of that), PC or PC/ABS for moulding yields at 5 to 6%'),
    'BtnStickerEdge': (1.6, 'design: the button sticker\'s edge is this far from the case\'s sides and bottom end and '
                       'from the screen opening\'s edge on the face, so its four margins match; its corners are the '
                       'case\'s R4 less this, concentric with them. The recess is StickerT gap bigger'),
    'BtnStickerT': ((0.3, 0.125, 0.125, 0.15), 'design: recess depth, PET film, adhesive, gap round the sticker '
                    '(0.25 thick, as the top sticker); thinner film than the top sticker so it flexes over the paddles'),
    'BtnStickerFree': (0.25, 'design: the adhesive is cut away over each paddle and its slot, this far past the slot, '
                       'so the film is free over the button; the adhesive round it seals the slot'),
    'BtnStickerNotch': ((3.6, 2.3), 'design: raised island round the ToF opening, flush with the face, half length and '
                        'half width as a pill on the ToF, open to the bottom edge; the sticker\'s die-cut notch is '
                        'StickerT gap round it. 0.34 outside the opening at the face'),
    'BtnMark': ((0.4, 0.35), 'design: printed pill outline on each pad, inset from the pad edge, line width'),
    'IconDepth': (0.4, 'design: reset icon moulded into the outer face as a recess; leaves the floor under it 0.8, the '
                  'SLA minimum'),
    'IconR': (2.9, 'design: icon ring centre radius'), 'IconLine': (1.0, 'design: line width for a 0.6 nozzle'),
    'IconArc': ((45.0, 255.0), 'design: ring tail angle and clockwise sweep, seen from the back'),
    'IconHead': ((2.8, 1.9), 'design: arrowhead base and length'),
    # slide switch SW1 and its printed cover (blue touch point), as on the rev 4 enclosed case
    'SwBody': (((14.9, 18.5), (9.5, 18.5), (-5.1, -1.6)), 'board: JS102011SAQN, X / Y / Z ranges'),
    'ActY': (15.55, 'board: actuator centre as drawn on the fab layer; the other detent is 3.1 lower'),
    'ActTravel': (3.1, 'board'), 'ActW': (1.5, 'board'), 'ActZ': ((-4.1, -2.6), 'estimate'), 'ActTipX': (20.7, 'board'),
    'GripL': (5.0, 'design'), 'GripZ': ((-4.8, -2.3), 'design: window height'), 'GripProud': (0.4, 'design'),
    'SliderClear': (0.15, 'design'), 'FlangeT': (0.7, 'design: between the switch body (X 18.5) and the wall'),
    'FlangeMargin': (0.9, 'design: flange past the window'),
    # suction cups: two keyholes in the rear cover, one below the battery and one above it. Each cup goes in through
    # a round entry hole and slides sideways into a click; the two slide opposite ways, so on the wall the case
    # can't shift either way. The head slides in a chamber inside the cover; its roof has windows for the mould.
    # The cup's sizes and the keyhole's come from cup_params() below.
    'LeadRoom': (2.0, 'design: lower chamber to the battery, for its leads to rise over the roof'),
    'KeyTailW': (2.0, 'design: slot on from the click pocket to the chamber wall, narrower than the groove, so the roof '
                 'over the holes reaches the wall'),
    'HeadRoom': (0.5, 'design: over the head'), 'RoofT': (0.9, 'design: roof over each chamber, bridged when printed'),
    'ChamberWall': (1.0, 'design: chamber walls inside the cover'),
    'StemSeat': (0.1, 'design: stem shoulder off the rear face'),
}

# Suction cups the keyholes can be built for; DTT_CUP picks one. Uline gives each cup's diameter (at rest and pressed
# on a flat surface) and its nub's diameter and height, in inches. The head, groove and stem are scaled by the nub
# from the 1 3/4 in S-17648 measured for rev 4, so measure a sample before tooling.
CUPS = {
    'S-17646': ('Uline S-17646, 3/4 in', 19.05, 22.2, 9 / 32, 3 / 16),
    'S-17647': ('Uline S-17647, 1 1/8 in', 28.6, 31.75, 5 / 16, 1 / 4),
}
REF = dict(D=44.45, NubD=9 / 16 * 25.4, NubH=5 / 16 * 25.4, Head=15.0, Stem=3.0, Groove=8.5, GrooveH=2.5, HeadT=3.0,
           Depth=14.0)


def cup_params(key):
    name, d, pressed, nub_d, nub_h = CUPS[key]
    kd, kh = nub_d * 25.4 / REF['NubD'], nub_h * 25.4 / REF['NubH']
    head, groove, gh = REF['Head'] * kd, REF['Groove'] * kd, REF['GrooveH'] * kh
    entry = head + 0.6
    rc = entry / 2 + PARAMS['ChamberWall'][0]
    by0, bl = PARAMS['BatY0'][0], PARAMS['BatL'][0]
    yl, yu = by0 - PARAMS['LeadRoom'][0] - rc, by0 + bl + 0.3 + rc
    r2 = lambda v: round(v, 2)
    return {
        'Cup': (key, name + ' (DTT_CUP picks another: ' + ', '.join(CUPS) + ')'),
        'CupD': (d, 'Uline: at rest'), 'CupPressed': (pressed, 'Uline: pressed on a flat surface'),
        'CupDepth': (r2(REF['Depth'] * d / REF['D']), 'estimate'),
        'StemD': (r2(head), 'scaled from the Uline nub: head'), 'StemLen': (r2(REF['Stem'] * kh), 'scaled'),
        'GrooveD': (r2(groove), 'scaled'), 'GrooveH': (r2(gh), 'scaled'), 'HeadT': (r2(REF['HeadT'] * kh), 'scaled'),
        'KeyEntryD': (r2(entry), 'design: head + 0.6'), 'KeySlotW': (r2(groove + 0.4), 'design: free on the groove'),
        'KeySnap': ((r2(groove + 0.1), r2(groove - 0.5 * kd), r2(1.5 * kd)),
                    'design: click pocket, mouth and lead-in, scaled from the enclosed case (37d3090): the groove '
                    'squeezes through the mouth and sits 0.1 loose'),
        'KeyLandT': (r2(gh - 0.1), 'design: land under the head, in the groove'),
        'CupSlide': (round(entry / 2 + groove / 2 + 0.05, 1), 'design: entry to click, the groove just leaves the entry'),
        'CupClick': (((0.0, r2(yl)), (0.0, r2(yu))),
                     'design: click centres, lower / upper, on the centreline and as close to the battery as the '
                     'chambers allow. The lower entry is to the right (its cup slides left), the upper one to the left'),
    }


PARAMS.update(cup_params(os.environ.get('DTT_CUP', 'S-17646')))
P = {k: v for k, (v, _) in PARAMS.items()}

BLACK = (0.16, 0.16, 0.17)
BLUE = (0.09, 0.42, 0.93)
PCB = (0.12, 0.35, 0.22)
GLASS = (0.05, 0.05, 0.07)
LCD = (0.56, 0.57, 0.59)
FOAM = (0.80, 0.78, 0.66)
SCREEN = (0.14, 0.22, 0.42)
BATTERY = (0.72, 0.72, 0.75)
CUP = (0.80, 0.84, 0.88)
METAL = (0.75, 0.75, 0.78)


# ----------------------------------------------------------------------------- helpers
def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    if min(x1 - x0, y1 - y0, z1 - z0) <= 1e-6:
        raise ValueError('box with no size: x %s..%s y %s..%s z %s..%s' % (x0, x1, y0, y1, z0, z1))
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(d, x, y, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def rounded_rect(x0, y0, x1, y1, r, z=0.0):
    r = min(r, (x1 - x0) / 2 - 1e-3, (y1 - y0) / 2 - 1e-3)
    k = r * (1 - math.sqrt(0.5))
    e = [Part.LineSegment(V(x0 + r, y0, z), V(x1 - r, y0, z)),
         Part.Arc(V(x1 - r, y0, z), V(x1 - k, y0 + k, z), V(x1, y0 + r, z)),
         Part.LineSegment(V(x1, y0 + r, z), V(x1, y1 - r, z)),
         Part.Arc(V(x1, y1 - r, z), V(x1 - k, y1 - k, z), V(x1 - r, y1, z)),
         Part.LineSegment(V(x1 - r, y1, z), V(x0 + r, y1, z)),
         Part.Arc(V(x0 + r, y1, z), V(x0 + k, y1 - k, z), V(x0, y1 - r, z)),
         Part.LineSegment(V(x0, y1 - r, z), V(x0, y0 + r, z)),
         Part.Arc(V(x0, y0 + r, z), V(x0 + k, y0 + k, z), V(x0 + r, y0, z))]
    return Part.Face(Part.Wire([s.toShape() for s in e]))


def rrect_prism(x0, y0, x1, y1, r, z0, z1):
    return rounded_rect(x0, y0, x1, y1, r, z0).extrude(V(0, 0, z1 - z0))


def prism(points_xy, z0, z1):
    pts = [V(x, y, z0) for x, y in points_xy]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, z1 - z0))


def stadium_x(cy, cz, w, h, r, x0, x1):
    """Rounded rectangle in the YZ plane (w along Y, h along Z), extruded along X from x0 to x1."""
    f = rounded_rect(cy - w / 2, cz - h / 2, cy + w / 2, cz + h / 2, r)
    f.rotate(V(0, 0, 0), V(0, 0, 1), 90)       # XY -> (-Y)X : x becomes y
    f.rotate(V(0, 0, 0), V(0, 1, 0), 90)       # then into the YZ plane
    # after the two rotations the face lies in the plane x = 0 with y -> y, z -> z (checked by bbox)
    b = f.BoundBox
    f.translate(V(-b.XMin, cy - (b.YMin + b.YMax) / 2, cz - (b.ZMin + b.ZMax) / 2))
    f.translate(V(x0, 0, 0))
    return f.extrude(V(x1 - x0, 0, 0))


def yz_rect(cy, cz, w, h, r, x0, x1):
    """Rounded rectangle in the YZ plane built directly, extruded along X."""
    f = rounded_rect(cy - w / 2, cz - h / 2, cy + w / 2, cz + h / 2, r)   # in XY: x = Y, y = Z
    m = App.Matrix()
    # map (x, y, z) -> (0, x, y): rotate about the axis (1,1,1) by 120 deg
    m.A11, m.A12, m.A13 = 0, 0, 1
    m.A21, m.A22, m.A23 = 1, 0, 0
    m.A31, m.A32, m.A33 = 0, 1, 0
    f = f.transformGeometry(m)
    f.translate(V(x0, 0, 0))
    return f.extrude(V(x1 - x0, 0, 0))


def try_fillet(shape, edges, radii, label):
    if not edges:
        print('%s: no edges' % label)
        return shape
    for r in radii:
        try:
            s = shape.makeFillet(r, edges)
            if s.isValid() and len(s.Solids) == 1:
                print('%s: fillet R%.2f on %d edges' % (label, r, len(edges)))
                return s
        except Exception as ex:
            print('%s: fillet R%.2f failed (%s)' % (label, r, ex))
    print('%s: left sharp' % label)
    return shape


def try_chamfer(shape, edges, d, label):
    try:
        s = shape.makeChamfer(d, edges)
        if s.isValid() and len(s.Solids) == 1:
            print('%s: chamfer %.2f on %d edges' % (label, d, len(edges)))
            return s
        print('%s: chamfer gave an invalid shape, skipped' % label)
    except Exception as ex:
        print('%s: chamfer failed (%s)' % (label, ex))
    return shape


def edges_at_z(shape, z, tol=1e-4):
    return [e for e in shape.Edges if abs(e.BoundBox.ZMin - z) < tol and abs(e.BoundBox.ZMax - z) < tol]


def round_face(face, concave, convex):
    if concave:
        face = face.makeOffset2D(concave, join=0).makeOffset2D(-concave, join=0)
    if convex:
        face = face.makeOffset2D(-convex, join=0).makeOffset2D(convex, join=0)
    return face


def flat_face(solids, z):
    s = solids[0].fuse(solids[1:]).removeSplitter() if len(solids) > 1 else solids[0]
    return [f for f in s.Faces if abs(f.CenterOfMass.z - z) < 1e-6 and abs(f.normalAt(0, 0).z) > 0.99][0]


def drafted(x0, y0, x1, y1, r, z0, z1, side):
    """Rounded-rectangle prism from z0 to z1, as drawn at the seam. On the front shell's side of the seam (side 1)
    or the rear cover's (side -1) it narrows by the draft for each mm away from the seam."""
    t, zs = math.tan(math.radians(P['Draft'])), P['SeamZ']

    def wire(z):
        d = max(0.0, (z - zs) * side) * t
        return rounded_rect(x0 + d, y0 + d, x1 - d, y1 - d, r - d, z).OuterWire
    zz = [z0] + ([zs] if (z0 - zs) * (z1 - zs) < 0 else []) + [z1]
    return Part.makeLoft([wire(z) for z in zz], True, True)


def case_outline(z0, z1, side):
    return drafted(-P['CaseX'], P['CaseY0'], P['CaseX'], P['CaseY1'], P['CaseR'], z0, z1, side)


def inside(z0, z1, side):
    """The space inside the walls of the front shell (side 1) or the rear cover (side -1)."""
    x, y0, y1, w = P['CaseX'], P['CaseY0'], P['CaseY1'], P['Wall']
    return drafted(-x + w, y0 + w, x - w, y1 - w, P['CaseR'] - w, z0, z1, side)


def post(x, y, d, z_root, z_tip, side=0):
    """A screw post or boss, d at its tip, drafted thicker toward its root. With the side of the seam it is on, it
    runs out as wide as itself into each wall of the case it cuts into or misses by under 1 mm, so it meets the
    wall square, with no narrow slot, and a narrower post stacked on it never overhangs it."""
    h = abs(z_tip - z_root)
    r0, r1 = d / 2 + h * math.tan(math.radians(P['PostDraft'])), d / 2
    s = Part.makeCone(r0, r1, h, V(x, y, z_root)) if z_tip > z_root else Part.makeCone(r1, r0, h, V(x, y, z_tip))
    if not side:
        return s
    z0, z1 = sorted((z_root, z_tip))
    deg = P['PostDraft'] if z_tip < z_root else -P['PostDraft']
    near = lambda gap: 0 < gap < r1 + 1.0
    xw = math.copysign(P['CaseX'] - P['Wall'], x)
    webs = []
    if near(abs(xw - x)):
        webs.append(flared(*sorted((x, xw + math.copysign(0.5, x))), y - r1, y + r1, z0, z1, z_tip, deg))
    for yw in (P['CaseY0'] + P['Wall'], P['CaseY1'] - P['Wall']):
        if near(abs(yw - y)):
            webs.append(flared(x - r1, x + r1, *sorted((y, yw + math.copysign(0.5, yw - y))), z0, z1, z_tip, deg))
    if not webs:
        return s
    # trimmed 0.3 inside the case's outer faces, so a run-out into a corner never shows on them
    cx, cy0, cy1 = P['CaseX'] - 0.3, P['CaseY0'] + 0.3, P['CaseY1'] - 0.3
    outline = drafted(-cx, cy0, cx, cy1, P['CaseR'] - 0.3, z0 - 0.01, z1 + 0.01, side)
    return s.fuse([w.common(outline) for w in webs]).removeSplitter()


def flared(x0, x1, y0, y1, z0, z1, zref, deg):
    """Box from z0 to z1, as drawn at zref; its sides move out by deg for each mm above zref and in below it
    (a negative deg the other way). Ribs, lips and tabs narrow toward their tips this way."""
    k = math.tan(math.radians(deg))

    def wire(z):
        d = (z - zref) * k
        return Part.makePolygon([V(x0 - d, y0 - d, z), V(x1 + d, y0 - d, z), V(x1 + d, y1 + d, z),
                                 V(x0 - d, y1 + d, z), V(x0 - d, y0 - d, z)])
    return Part.makeLoft([wire(z0), wire(z1)], True, True)


# ----------------------------------------------------------------------------- board and stack
def load_board():
    """KiCad STEP export (x = KiCad x, y = -KiCad y, front face at z 1.51) into device coordinates."""
    import Import
    doc = App.newDocument('board')
    Import.insert(BOARD_STEP, doc.Name)
    shapes = [o.Shape for o in doc.Objects if hasattr(o, 'Shape') and not o.InList]
    s = shapes[0] if len(shapes) == 1 else Part.makeCompound(shapes)
    sol = sorted(s.Solids, key=lambda x: -x.Volume)
    board = sol[0]
    zf = board.BoundBox.ZMax
    s.translate(V(-119.0, 164.0, -zf))
    App.closeDocument(doc.Name)
    pcb = [x for x in s.Solids if abs(x.Volume - board.Volume) < 1e-6][0]
    others = Part.makeCompound([x for x in s.Solids if abs(x.Volume - board.Volume) > 1e-6])
    return pcb, others


def sw2_proxy(zb):
    (hx, hy), b, h = P['Sw2XY'], P['Sw2Body'] / 2, P['Sw2H']
    return box(hx - b, hx + b, hy - b, hy + b, zb - h + 0.35, zb).fuse(box(hx - 0.9, hx + 0.9, hy - 0.9, hy + 0.9,
                                                                         zb - h, zb - h + 0.36))


def pin_geom():
    (hx, hy) = P['Sw2XY']
    plunger = -P['PcbT'] - P['Sw2H']
    return hx, hy, plunger, plunger - P['PinTubeGap']


def reset_icon():
    """A clockwise open-circle arrow round the BOOT pin hole, as seen from the back (X mirrored): the recess for it
    in the rear face."""
    hx, hy, _, _ = pin_geom()
    zr = P['RearZ']
    r, lw = P['IconR'], P['IconLine']
    ro, ri = r + lw / 2, r - lw / 2
    t0, sweep = P['IconArc']
    t1 = t0 - sweep
    base, length = P['IconHead']
    to_dev = lambda sx, sy: V(hx - sx, hy + sy, zr)
    pol = lambda rad, deg: (rad * math.cos(math.radians(deg)), rad * math.sin(math.radians(deg)))
    tm = (t0 + t1) / 2
    arc_o = Part.Arc(to_dev(*pol(ro, t0)), to_dev(*pol(ro, tm)), to_dev(*pol(ro, t1))).toShape()
    arc_i = Part.Arc(to_dev(*pol(ri, t1)), to_dev(*pol(ri, tm)), to_dev(*pol(ri, t0))).toShape()
    band = Part.Face(Part.Wire([arc_o, Part.LineSegment(to_dev(*pol(ro, t1)), to_dev(*pol(ri, t1))).toShape(), arc_i,
                                Part.LineSegment(to_dev(*pol(ri, t0)), to_dev(*pol(ro, t0))).toShape()]))
    a = math.radians(t1)
    n, tg = (math.cos(a), math.sin(a)), (math.sin(a), -math.cos(a))      # radial, clockwise tangent
    bx, by = r * n[0], r * n[1]
    pts = [(bx + n[0] * base / 2, by + n[1] * base / 2), (bx + tg[0] * length, by + tg[1] * length),
           (bx - n[0] * base / 2, by - n[1] * base / 2)]
    # overlap the band a little so the head and the ring fuse into one face
    pts = [(x - tg[0] * 0.05, y - tg[1] * 0.05) if i != 1 else (x, y) for i, (x, y) in enumerate(pts)]
    head = Part.Face(Part.makePolygon([to_dev(*q) for q in pts] + [to_dev(*pts[0])]))
    face = band.fuse(head).removeSplitter()
    return face.extrude(V(0, 0, P['IconDepth']))


def board_proxies():
    """Datasheet envelopes of the connectors, switches, sensors and LED, for the checks only: J3's and J5's have the
    mouth the ribbon goes into and SW2's the plunger the paperclip presses. The KiCad models of these parts are what
    is shown and exported."""
    zb = -P['PcbT']
    (sx0, sx1), (sy0, sy1), (sz0, sz1) = P['SwBody']
    az0, az1 = P['ActZ']
    ay = P['ActY']
    parts = {
        'J1 USB-C': box(10.2, 19.15, 24.3, 31.7, zb - 3.26, zb),
        'J2 battery connector': box(-17.75, -9.85, 6.1, 13.7, zb - 6.0, zb).fuse(
            box(-15.3, -12.3, 11.6, 15.1, zb - 0.3, zb)),
        'J4 PH6 port': box(-16.4, -8.8, 20.55, 36.45, zb - 6.0, zb).fuse(box(-10.9, -7.4, 23.0, 34.0, zb - 0.3, zb)),
        'SW1 slide switch': box(sx0, sx1, sy0, sy1, sz0, sz1).fuse(
            box(sx1 - 0.01, P['ActTipX'], ay - P['ActW'] / 2, ay + P['ActW'] / 2, az0, az1)),
        'SW2 BOOT button': sw2_proxy(zb),
        'U6 IMU': box(-5.2, -2.2, 13.75, 16.25, zb - 0.83, zb),
        'U7 magnetometer': box(0.0, 2.0, 14.0, 16.0, zb - 1.0, zb),
    }
    tx, ty = P['TofXY']
    tw, tl, th = P['TofBody']
    parts['U5 ToF'] = box(tx - tw / 2, tx + tw / 2, ty - tl / 2, ty + tl / 2, 0, th)
    (lx, ly), (ll, ld, lh) = P['LedXY'], P['LedBody']
    parts['D2 charge LED'] = box(lx - ld, lx, ly - ll / 2, ly + ll / 2, zb - lh, zb)
    parts['J3 display connector'] = fpc_conn_proxy(P['J3XY'], P['Ribbons'][0][2])
    parts['J5 touch connector'] = fpc_conn_proxy(P['J5XY'], P['Ribbons'][1][2])
    return parts


def fpc_conn_proxy(xy, ways):
    """An FH34SRJ on the board front, from Hirose's drawing: the body less the mouth the ribbon tip goes into (the
    tip is 0.5 x (ways + 1) wide and 0.3 thick)."""
    (cx, cy), (over, depth, h, reach) = xy, P['FpcConn']
    half, tip = (0.5 * (ways - 1) + over) / 2, 0.5 * (ways + 1) / 2 + 0.1
    y0 = cy - depth / 2
    return box(cx - half, cx + half, y0, y0 + depth, 0.0, h).cut(box(cx - tip, cx + tip, y0 - 0.01, y0 + reach + 0.05,
                                                                   0.2, 0.65))


def load_panel():
    """DS1's model as the board shows it, ribbons folded as fitted: its bodies in device coordinates. The model's
    origin is the centre of the active area on the board's front face."""
    import Import
    doc = App.newDocument('panel')
    Import.insert(PANEL_STEP, doc.Name)
    solids = [s.copy() for o in doc.Objects if hasattr(o, 'Shape') and not o.InList for s in o.Shape.Solids]
    App.closeDocument(doc.Name)
    px, py = P['PanelXY']
    for s in solids:
        s.translate(V(px, py, 0.0))
    return solids


def panel():
    """The screen, from DS1's model: the glass stack (lens, sensor film and LCD), the active area, the ribbons (with
    their stiffeners and the touch controller), and the same bodies by name."""
    solids = load_panel()
    lw, ll, _, _ = P['Lcd']
    sizes = {'active': (P['ActiveW'], P['ActiveL']), 'lens': (P['GlassW'], P['GlassL']), 'lcd': (lw, ll)}
    named = {}
    for s in solids:
        b = s.BoundBox
        hit = [k for k, (w, l) in sizes.items() if abs(b.XLength - w) < 0.02 and abs(b.YLength - l) < 0.02]
        if hit:
            named[hit[0]] = s
        elif b.XLength > 30:
            named['film'] = s
    if sorted(named) != ['active', 'film', 'lcd', 'lens']:
        raise ValueError('panel model: only %s found by size' % sorted(named))
    used = [id(v) for v in named.values()]
    named['ribbons'] = Part.makeCompound([s for s in solids if id(s) not in used])
    named['bodies'] = solids
    g = Part.makeCompound([named['lens'], named['film'], named['lcd']])
    return g, named['active'], named['ribbons'], named


def foam_pads():
    """The foam pads under the LCD, at their pressed height."""
    return Part.makeCompound([box(x0, x1, y0, y1, 0.0, P['GlassFoam']) for x0, y0, x1, y1 in P['FoamPads']])


def without_panel(shown, bodies):
    """The board's parts less DS1's model (the case takes the panel from the model itself), and how many of the
    model's bodies the board export has in the same place. KiCad stands its models on the copper and mask, 0.085
    above the bare board the export's front face is taken from, so a body counts when it is within 0.2."""
    keep, found = [], 0
    for s in shown.Solids:
        if any(abs(s.Volume - b.Volume) < 1e-3 and s.CenterOfMass.distanceToPoint(b.CenterOfMass) < 0.2
               for b in bodies):
            found += 1
        else:
            keep.append(s)
    return Part.makeCompound(keep), found


def battery():
    w, L, t = P['BatW'], P['BatL'], P['BatT']
    y0, z1, xc = P['BatY0'], P['BatZ'], P['BatX']
    b = box(xc - w / 2, xc + w / 2, y0, y0 + L, z1 - t, z1)
    return try_fillet(b, [e for e in b.Edges if abs(e.BoundBox.YMax - e.BoundBox.YMin) > 1], (1.0,), 'battery')


def active_y():
    return P['GlassY0'] + P['ActiveBottom'], P['GlassY0'] + P['ActiveBottom'] + P['ActiveL']


# ----------------------------------------------------------------------------- case
def side_cuts():
    """Openings in the long sides, each a notch open to the seam, so both shells mould without side actions: USB-C, the
    LED slit and the switch window in the front shell, closed by the rear cover's edge; PH6 split by the seam; and the
    switch cover's channel. Returns the cuts for the front shell and for the rear cover."""
    win, fchan, rchan = slider_cuts()
    ph6 = ph6_opening()
    return [usb_opening(), led_slit(), ph6, win, fchan], [ph6, rchan]


def usb_pill():
    """The USB-C opening's pill, round the plug through the side wall."""
    w, h = P['UsbWH']
    return yz_rect(P['UsbY'], P['UsbZ'], w, h, h / 2 - 1e-3, P['CaseX'] - 4, P['CaseX'] + 2)


def usb_opening():
    """USB-C opening in the front shell: the pill's upper half, its sides carried straight down to the seam."""
    w = P['UsbWH'][0]
    x, y = P['CaseX'], P['UsbY']
    return usb_pill().fuse(box(x - 4, x + 2, y - w / 2, y + w / 2, P['SeamZ'] - 1, P['UsbZ'])).removeSplitter()


def ph6_opening():
    """PH6 opening, a rounded rectangle from just below J4 up to the board; the seam splits it between the shells."""
    w, h = P['Ph6WH']
    return yz_rect(P['Ph6Y'], P['Ph6Z'], w, h, 1.0, -P['CaseX'] - 2, -P['CaseX'] + 4)


def led_slit():
    """Slit through the front shell wall in front of the charge LED's lens, from the seam up to the board."""
    (_, ly), wy = P['LedXY'], P['LedSlit']
    return box(P['CaseX'] - P['Wall'] - 0.3, P['CaseX'] + 1, ly - wy / 2, ly + wy / 2, P['SeamZ'] - 1, -P['PcbT'])


def side_openings():
    """(side, y0, y1) of each opening in a long side, and of the switch cover's channel: +1 right (USB-C side), -1 left."""
    g = slider_geom()
    half = g['fl'] / 2 + P['ActTravel'] / 2 + g['c']
    (_, ly), wy = P['LedXY'], P['LedSlit']
    uw, pw = P['UsbWH'][0] / 2, P['Ph6WH'][0] / 2
    return [(1, P['UsbY'] - uw, P['UsbY'] + uw), (1, ly - wy / 2, ly + wy / 2), (1, g['ya'] - half, g['ya'] + half),
            (-1, P['Ph6Y'] - pw, P['Ph6Y'] + pw)]


def lip_runs():
    """(side, y0, y1) of each run of the rear cover's lip along the long sides. It stops LipGap short of each opening;
    runs under 2 mm are left out."""
    out = []
    for sx in (-1, 1):
        runs = [(P['CaseR'] + 0.3, P['CaseY1'] - P['CaseR'] - 0.3)]
        for side, oy0, oy1 in side_openings():
            if side == sx:
                a, b = oy0 - P['LipGap'], oy1 + P['LipGap']
                runs = [r for y0, y1 in runs for r in ((y0, min(y1, a)), (max(y0, b), y1)) if r[1] - r[0] >= 2.0]
        out += [(sx, y0, y1) for y0, y1 in runs]
    return out


def lip_x(sx, a, b):
    xa, xb = sorted((sx * a, sx * b))
    return xa, xb


def slider_geom():
    c = P['SliderClear']
    xi = P['SwBody'][0][1] + 0.05                 # flange inner face, just off the switch body
    xf = xi + P['FlangeT']
    xw = P['CaseX'] - P['Wall']                   # wall inner face
    gz0, gz1 = P['GripZ']
    m = P['FlangeMargin']
    t, gl = P['ActTravel'], P['GripL']
    ya = P['ActY'] - t / 2                        # grip centred between the two detents
    wl = gl + t + 2 * c                           # window length
    fl = wl + 2 * m + t                           # flange covers the window at both ends of the travel
    fz1 = min(gz1 + m, -P['PcbT'] - 0.2)       # the flange stops short of the PCB back face
    return dict(xi=xi, xf=xf, xw=xw, gz0=gz0, gz1=gz1, fz0=gz0 - m, fz1=fz1, ya=ya, wl=wl, fl=fl, c=c, roof=gz0 - c)


def slider_cuts():
    """The switch window, a notch in the front shell whose floor is the rear cover's edge, and the channel the cover's
    flange slides in, 0.1 into the inner wall, in the front shell (above the seam) and the rear cover (below it)."""
    g = slider_geom()
    ya, c = g['ya'], g['c']
    win = box(g['xw'] - 0.3, P['CaseX'] + 2, ya - g['wl'] / 2, ya + g['wl'] / 2, P['SeamZ'] - 1, g['gz1'] + c)
    half = g['fl'] / 2 + P['ActTravel'] / 2 + c   # the flange over its whole travel
    fchan = box(g['xi'] - 0.3, g['xw'] + 0.1, ya - half, ya + half, P['SeamZ'] - 1, g['fz1'] + c)
    rchan = box(g['xi'] - 0.3, g['xw'] + 0.1, ya - half, ya + half, g['fz0'] - c, P['SeamZ'] + 1)
    return win, fchan, rchan


def build_slider():
    g = slider_geom()
    ya = P['ActY'] - P['ActTravel'] / 2 + P['ActTravel'] / 2   # drawn as at the upper detent (ActY)
    yc = P['ActY']                                          # grip centred on the actuator
    gl = P['GripL']
    xo = P['CaseX'] + P['GripProud']
    flange = box(g['xi'], g['xf'], yc - g['fl'] / 2, yc + g['fl'] / 2, g['fz0'], g['fz1'])
    grip = box(g['xf'] - 0.01, xo, yc - gl / 2, yc + gl / 2, g['gz0'], g['gz1'])
    outer = [e for e in grip.Edges if abs(e.BoundBox.XMin - xo) < 1e-6 and abs(e.BoundBox.XMax - xo) < 1e-6]
    grip = try_fillet(grip, outer, (0.5,), 'grip')
    s = flange.fuse(grip)
    for dy in (-1.5, 0.0, 1.5):
        s = s.cut(box(xo - 0.35, yc + dy - 0.3, g['gz0'] - 1, xo + 1, yc + dy + 0.3, g['gz1'] + 1))
    az0, az1 = P['ActZ']
    w = P['ActW'] + 0.4
    s = s.cut(box(g['xi'] - 1, P['ActTipX'] + 0.4, P['ActY'] - w / 2, P['ActY'] + w / 2, az0 - 0.25, az1 + 0.25))
    return s.removeSplitter()


def svg_polygons(d, steps=4):
    """The subpaths of an SVG path (M, L, C, c and z only, as Illustrator writes them) as polygons."""
    toks = re.findall(r'[A-Za-z]|-?(?:\d+\.\d*|\.\d+|\d+)', d)
    polys, poly, cur, start, cmd, i = [], [], (0.0, 0.0), (0.0, 0.0), None, 0
    while i < len(toks):
        if toks[i].isalpha():
            cmd, i = toks[i], i + 1
            if cmd in 'zZ':
                polys, poly, cur = polys + [poly], [], start
            continue
        n = 6 if cmd in 'Cc' else 2
        q = [float(t) for t in toks[i:i + n]]
        i += n
        if cmd == 'c':
            q = [v + cur[k % 2] for k, v in enumerate(q)]
        if cmd == 'M':
            cur = start = (q[0], q[1])
            poly, cmd = [cur], 'L'
        elif cmd == 'L':
            cur = (q[0], q[1])
            poly.append(cur)
        elif cmd in 'Cc':
            p0, p1, p2, p3 = cur, q[0:2], q[2:4], q[4:6]
            for k in range(1, steps + 1):
                u = k / steps
                a = 1 - u
                poly.append(tuple(a ** 3 * p0[j] + 3 * a * a * u * p1[j] + 3 * a * u * u * p2[j] + u ** 3 * p3[j]
                                  for j in range(2)))
            cur = p3
        else:
            raise ValueError('SVG command %s' % cmd)
    return polys + ([poly] if poly else [])


def logo_mark():
    """The R+D mark: the logo's paths above the wordmark (SVG y < 560), as (light, polygons, d) per path, and the
    mark's bounding box (u0, v0, u1, v1) in SVG units."""
    svg = open(LOGO).read()
    paths = [('st0' in a, svg_polygons(d), d) for a, d in re.findall(r'<path([^>]*?)\sd="([^"]+)"', svg, re.S)]
    paths = [p for p in paths if max(y for poly in p[1] for _, y in poly) < 560]
    us = [u for p in paths for poly in p[1] for u, _ in poly]
    vs = [v for p in paths for poly in p[1] for _, v in poly]
    return paths, (min(us), min(vs), max(us), max(vs))


def sticker():
    """The printed sticker in its recess, black with the R+D mark in blue (for the model and renders)."""
    x0, y0, x1, y1, r = P['Sticker']
    depth, t, gap = P['StickerT']
    zb = P['TopZ'] - depth
    base = rrect_prism(x0 + gap, y0 + gap, x1 - gap, y1 - gap, r - gap, zb, zb + t)
    paths, (u0, v0, u1, v1) = logo_mark()
    (xl, yt, h) = P['StickerMark']
    k = h / (v1 - v0)

    def solid(poly):
        pts = []
        for u, v in poly:
            q = V(xl + (u - u0) * k, yt - (v - v0) * k, zb + t - 0.02)
            if not pts or (q - pts[-1]).Length > 0.01:
                pts.append(q)
        if (pts[0] - pts[-1]).Length < 0.01:
            pts.pop()
        return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, 0.03))
    dark = [solid(poly) for light, ps, _ in paths if not light for poly in ps]
    light = [solid(poly) for is_light, ps, _ in paths if is_light for poly in ps]
    return base, dark[0].fuse(dark[1:]).cut(light).removeSplitter()


def sticker_svg(path):
    """Artwork for the label printer, in mm, as seen from the front: the cut line filled black and the R+D mark in the
    product blue (a placeholder until the blue is matched to the switch cover)."""
    x0, y0, x1, y1, r = P['Sticker']
    gap = P['StickerT'][2]
    x0, y0, x1, y1, r = x0 + gap, y0 + gap, x1 - gap, y1 - gap, r - gap
    w, h = x1 - x0, y1 - y0
    paths, (u0, v0, u1, v1) = logo_mark()
    (xl, yt, mh) = P['StickerMark']
    k = mh / (v1 - v0)
    f = lambda v: '%.3f' % v
    cut = ('M%s,0 H%s A%s,%s 0 0 1 %s,%s V%s A%s,%s 0 0 1 %s,%s H%s A%s,%s 0 0 1 0,%s V%s A%s,%s 0 0 1 %s,0 Z'
           % (f(r), f(w - r), f(r), f(r), f(w), f(r), f(h - r), f(r), f(r), f(w - r), f(h), f(r), f(r), f(r),
              f(h - r), f(r), f(r), f(r), f(r)))
    tr = 'translate(%s,%s) scale(%.6f) translate(%s,%s)' % (f(xl - x0), f(y1 - yt), k, f(-u0), f(-v0))
    body = ['<path id="cut" d="%s" fill="#1d1d1f" stroke="#ff00ff" stroke-width="0.05"/>' % cut,
            '<g id="mark" transform="%s">' % tr]
    body += ['  <path d="%s" fill="%s"/>' % (' '.join(d.split()), '#1d1d1f' if light else '#176bee')
             for light, _, d in sorted(paths, key=lambda q: q[0])]
    body.append('</g>')
    open(path, 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n'
                          '<!-- DTT v2 bezel sticker, %s x %s mm, seen from the front. Magenta: cut line. -->\n'
                          '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s">\n%s\n</svg>\n'
                          % (f(w), f(h), f(w), f(h), f(w), f(h), '\n'.join(body)))


def tof_window(z0, z1):
    tx, ty = P['TofXY']
    (L, W), g = P['TofWin'], math.tan(math.radians(P['TofWinTaper']))
    za, zb = z0 - 0.3, z1 + 0.3
    grow = lambda z: (z - z0) * g
    pill = lambda z: rounded_rect(tx - L / 2 - grow(z), ty - W / 2 - grow(z), tx + L / 2 + grow(z),
                                  ty + W / 2 + grow(z), W / 2 + grow(z), z).OuterWire
    return Part.makeLoft([pill(za), pill(zb)], True)


def tof_cover_z():
    """Bottom and top of the ToF cover window."""
    z0 = P['TofBody'][2] + P['TofCoverGap']
    return z0, z0 + P['TofCover'][2]


def tof_cover():
    tx, ty = P['TofXY']
    (L, W, _), (z0, z1) = P['TofCover'], tof_cover_z()
    return rrect_prism(tx - L / 2, ty - W / 2, tx + L / 2, ty + W / 2, 0.6, z0, z1)


def tof_seat(plate_bottom):
    """The boss under the bezel the cover window is bonded into: (boss, pocket). The ToF opening goes on up through it
    from the pocket's ceiling."""
    tx, ty = P['TofXY']
    (L, W, _), (_, z1) = P['TofCover'], tof_cover_z()
    depth, wall, gap = P['TofSeat']
    zc = z1 + P['TofCoverTape']                    # pocket ceiling
    zb = zc - depth                                # seat bottom face
    a, b = L / 2 + gap, W / 2 + gap
    k = math.tan(math.radians(P['PostDraft']))
    h = plate_bottom + 0.01 - zb

    def ring(z, d):
        return rounded_rect(tx - a - wall - d, ty - b - wall - d, tx + a + wall + d, ty + b + wall + d,
                            0.6 + gap + wall + d, z).OuterWire
    boss = Part.makeLoft([ring(zb, 0.0), ring(plate_bottom + 0.01, h * k)], True)
    pocket = rrect_prism(tx - a, ty - b, tx + a, ty + b, 0.6 + gap, zb - 0.1, zc)     # the window outline, offset
    return boss, pocket


def tof_tape():
    """Die-cut adhesive ring on the window's top face: the window outline less a pill opening."""
    tx, ty = P['TofXY']
    (L, W, _), (_, z1) = P['TofCover'], tof_cover_z()
    hl, hw = P['TofTapeHole']
    t = P['TofCoverTape']
    ring = rrect_prism(tx - L / 2, ty - W / 2, tx + L / 2, ty + W / 2, 0.6, z1, z1 + t)
    return ring.cut(rrect_prism(tx - hl / 2, ty - hw / 2, tx + hl / 2, ty + hw / 2, hw / 2, z1 - 1, z1 + t + 1))


def screen_tape():
    """Die-cut adhesive frame bonding the glass to the bezel underside, hidden behind the bezel."""
    w, L, y0 = P['GlassW'], P['GlassL'], P['GlassY0']
    inset, over = P['ScreenTape']
    zg, zp = P['GlassFoam'] + P['GlassT'], P['TopZ'] - P['PlateT']
    ay0, ay1 = active_y()
    m = P['WindowMargin'] + over
    wx, wy0, wy1 = P['ActiveW'] / 2 + m, ay0 - m, ay1 + m
    frame = rrect_prism(-w / 2 + inset, y0 + inset, w / 2 - inset, y0 + L - inset, 0.5, zg, zp)
    return frame.cut(rrect_prism(-wx, wy0, wx, wy1, 0.5, zg - 1, zp + 1))


def tof_cones(height=4.0):
    """The ToF emitter and receiver fields, as cones from the sensor top, for the clearance check."""
    tx, ty = P['TofXY']
    a, r = P['TofApert'], 0.3
    z = P['TofBody'][2]
    t = math.tan(math.radians(P['TofCone']))
    return [Part.makeCone(r, r + height * t, height, V(tx + dx, ty, z)) for dx in (-a, a)]


# ----------------------------------------------------------------------------- front buttons
def mirror_x(shape):
    """The shape mirrored in the plane X = 0, with its faces kept facing outward."""
    return shape.mirror(V(0, 0, 0), V(1, 0, 0))


def both_sides(shape):
    """The right button's shape and its mirror on the left."""
    return [shape, mirror_x(shape)]


def rect_face(x0, y0, x1, y1, z):
    return Part.Face(Part.makePolygon([V(x0, y0, z), V(x1, y0, z), V(x1, y1, z), V(x0, y1, z), V(x0, y0, z)]))


def btn_levels():
    """Z of the plate underside, the sticker recess floor and the pad top, underside, striker tip and stop rib tip."""
    zt, plate = P['TopZ'], P['TopZ'] - P['PlateT']
    floor = zt - P['BtnStickerT'][0]
    proud, pad_bottom = P['BtnPadZ']
    tip = P['BtnBody'][2] + P['BtnGap']
    return dict(plate=plate, floor=floor, pad_top=floor + proud, pad_bottom=pad_bottom, tip=tip,
                stop=btn_stop_z())


def btn_root():
    """Y of the flexure root: the slot ends in a round under the hinge line."""
    return P['BtnHinge'] - P['BtnSlot'] / 2


def btn_stop_z():
    """Height of the stop ribs' tips above the board. The pad turns about the hinge, so a rib's far end (toward the
    free end) moves more than the striker; the ribs land there when the striker has moved BtnGap + BtnTravel."""
    (_, ys), (_, _, length) = P['BtnXY'], P['BtnStop']
    a = btn_root() - ys
    return (P['BtnGap'] + P['BtnTravel']) * (a + length / 2) / a


def btn_paddle_face(z, grow=0.0):
    """The right paddle in plan at height z: the pad and the neck up to past the hinge, the neck blended into the pad
    by BtnFillet, then offset by `grow` all round (a true offset, so a slot cut from it has one width throughout)."""
    x0, x1, y0, y1, r = P['BtnPad']
    (xc, _), w = P['BtnXY'], P['BtnNeck'] / 2
    pad = rounded_rect(x0, y0, x1, y1, r, z)
    neck = rect_face(xc - w, y1 - r, xc + w, P['BtnHinge'] + 2, z)
    face = round_face(pad.fuse(neck).removeSplitter().Faces[0], P['BtnFillet'], 0)
    if grow:
        face = face.makeOffset2D(grow, join=0)
    return Part.Face(face.OuterWire) if not isinstance(face, Part.Face) else face


def btn_slot(z0, z1):
    """The right paddle's slot through the plate: the paddle grown by the slot width, less the paddle, up to the root,
    with a round end each side of the neck."""
    s, root = P['BtnSlot'], btn_root()
    (xc, _), w = P['BtnXY'], P['BtnNeck'] / 2
    ring = btn_paddle_face(z0, s).cut(btn_paddle_face(z0))
    ring = ring.common(rect_face(-FAR, -FAR, FAR, root, z0))
    slot = ring.extrude(V(0, 0, z1 - z0))
    ends = [cyl(s, xc + sx * (w + s / 2), root, z0, z1) for sx in (-1, 1)]
    return slot.fuse(ends).removeSplitter()


def drafted_rrect(x0, y0, x1, y1, r, z_root, z_tip):
    """Rounded-rectangle boss from z_root to z_tip, as drawn at its root, narrowing toward its tip by PostDraft."""
    d = abs(z_tip - z_root) * math.tan(math.radians(P['PostDraft']))
    wires = [rounded_rect(x0, y0, x1, y1, r, z_root).OuterWire,
             rounded_rect(x0 + d, y0 + d, x1 - d, y1 - d, r - d, z_tip).OuterWire]
    return Part.makeLoft(wires, True, True)


def btn_paddle_adds():
    """What the right paddle carries besides the plate: the pad raised to the film, thickened underneath, the striker
    and the two stop ribs, each drafted like the shell's posts and ribs."""
    lv = btn_levels()
    x0, x1, y0, y1, r = P['BtnPad']
    (xc, ys), (inner, rw, rl) = P['BtnXY'], P['BtnStop']
    top = drafted_rrect(x0, y0, x1, y1, r, lv['floor'] - 0.01, lv['pad_top'])
    under = drafted_rrect(x0, y0, x1, y1, r, lv['plate'] + 0.01, lv['pad_bottom'])
    nub = post(xc, ys, P['BtnStriker'], lv['pad_bottom'] + 0.01, lv['tip'])
    ribs = [flared(*sorted((xc + sx * inner, xc + sx * (inner + rw))), ys - rl / 2, ys + rl / 2, lv['stop'],
                   lv['pad_bottom'] + 0.01, lv['stop'], P['PostDraft']) for sx in (-1, 1)]
    return top.fuse([under, nub] + ribs).removeSplitter()


def btn_paddle_solid():
    """The right paddle on its own (plate, pad, striker and ribs, up to the root), for the checks."""
    lv = btn_levels()
    plate = btn_paddle_face(lv['plate']).extrude(V(0, 0, lv['floor'] - lv['plate']))
    plate = plate.common(box(-FAR, FAR, -FAR, btn_root(), -FAR, FAR))
    return plate.fuse(btn_paddle_adds()).removeSplitter()


def btn_turn():
    """The paddle's turn about its root when the striker has moved BtnGap + BtnTravel, deg."""
    return math.degrees((P['BtnGap'] + P['BtnTravel']) / (btn_root() - P['BtnXY'][1]))


def btn_pressed(shape, extra=1.0):
    """A right-paddle shape turned down about the root as far as the stop (times `extra`)."""
    s = shape.copy()
    s.rotate(V(0, btn_root(), btn_levels()['plate']), V(1, 0, 0), btn_turn() * extra)
    return s


def btn_switch_proxy(xc):
    """TS-1088 envelope for the checks: the body and the plunger."""
    (_, ys), (bx, by, h, pd) = P['BtnXY'], P['BtnBody']
    body = box(xc - bx / 2, xc + bx / 2, ys - by / 2, ys + by / 2, 0, 1.5)
    return body.fuse(cyl(pd, xc, ys, 1.49, h))


def btn_sticker_faces(z):
    """Plan faces of the button sticker at z: (outline with the ToF notch, adhesive-free zones, printed marks)."""
    x0, y0, x1, y1, r = btn_recess_rect()
    gap = P['BtnStickerT'][3]
    outline = rounded_rect(x0 + gap, y0 + gap, x1 - gap, y1 - gap, r - gap, z).cut(btn_island_face(z, gap))
    free = btn_paddle_face(z, P['BtnSlot'] + P['BtnStickerFree']).common(
        rect_face(-FAR, -FAR, FAR, P['BtnHinge'] + P['BtnStickerFree'], z))
    free = Part.makeCompound(both_sides(free))
    inset, lw = P['BtnMark']
    px0, px1, py0, py1, pr = P['BtnPad']
    ring = rounded_rect(px0 + inset, py0 + inset, px1 - inset, py1 - inset, (py1 - py0) / 2 - inset, z).cut(
        rounded_rect(px0 + inset + lw, py0 + inset + lw, px1 - inset - lw, py1 - inset - lw,
                     (py1 - py0) / 2 - inset - lw, z))
    marks = Part.makeCompound(both_sides(ring))
    return outline, free, marks


def btn_island_face(z, grow=0.0):
    """The raised island round the ToF opening, open to the bottom of the recess, grown by `grow`."""
    tx, ty = P['TofXY']
    hl, hw = P['BtnStickerNotch']
    hl, hw = hl + grow, hw + grow
    pill = rounded_rect(tx - hl, ty - hw, tx + hl, ty + hw, hw - 1e-3, z)
    tail = rect_face(tx - hl, btn_recess_rect()[1] - 5, tx + hl, ty, z)
    return pill.fuse(tail).removeSplitter()


def btn_recess_rect():
    """The button sticker's recess, x0, y0, x1, y1, corner radius: the sticker (BtnStickerEdge from the case's sides,
    bottom end and the screen opening at the face) grown by the sticker gap."""
    m, gap = P['BtnStickerEdge'], P['BtnStickerT'][3]
    window = active_y()[0] - P['WindowMargin'] - P['WindowChamfer']
    return (-P['CaseX'] + m - gap, P['CaseY0'] + m - gap, P['CaseX'] - m + gap, window - m + gap, P['CaseR'] - m + gap)


def btn_recess(zt, depth):
    x0, y0, x1, y1, r = btn_recess_rect()
    rec = rrect_prism(x0, y0, x1, y1, r, zt - depth, zt + 1)
    return rec.cut(btn_island_face(zt - depth - 1).extrude(V(0, 0, depth + 3)))


def button_sticker():
    """The button sticker in its recess: film over the whole outline, adhesive except over the paddles, and the
    printed marks (for the model and renders)."""
    depth, film, glue, _ = P['BtnStickerT']
    zb = P['TopZ'] - depth
    outline, free, marks = btn_sticker_faces(zb)
    adhesive = outline.cut(free).extrude(V(0, 0, glue))
    sheet = outline.copy()
    sheet.translate(V(0, 0, glue))
    body = adhesive.fuse(sheet.extrude(V(0, 0, film))).removeSplitter()
    marks = marks.copy()
    marks.translate(V(0, 0, glue + film - 0.02))
    return body, marks.extrude(V(0, 0, 0.03))


def svg_path(face, ox, oy):
    """SVG path data of a face's wires (mm, y down from oy)."""
    out = []
    for w in face.Wires:
        pts = w.discretize(Deflection=0.005)
        out.append('M' + ' L'.join('%.3f,%.3f' % (p.x - ox, oy - p.y) for p in pts) + ' Z')
    return ' '.join(out)


def button_sticker_svg(path):
    """Artwork for the button sticker, in mm, as seen from the front: the cut line filled black, the button marks in
    the product blue, and the adhesive-free zones (kiss cut in the adhesive only, not printed)."""
    x0, y0, x1, y1, _ = btn_recess_rect()
    gap = P['BtnStickerT'][3]
    ox, oy = x0 + gap, y1 - gap
    w, h = x1 - x0 - 2 * gap, y1 - y0 - 2 * gap
    outline, free, marks = btn_sticker_faces(0)
    f = lambda v: '%.3f' % v
    body = ['<path id="cut" d="%s" fill="#1d1d1f" stroke="#ff00ff" stroke-width="0.05"/>' % svg_path(outline, ox, oy),
            '<path id="marks" d="%s" fill="#176bee" fill-rule="evenodd"/>' % ' '.join(
                svg_path(m, ox, oy) for m in marks.Faces),
            '<g id="adhesive-free" fill="none" stroke="#00b7ff" stroke-width="0.05" stroke-dasharray="0.3 0.2">',
            ] + ['  <path d="%s"/>' % svg_path(z, ox, oy) for z in free.Faces] + ['</g>']
    open(path, 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n'
                          '<!-- DTT v2 button sticker, %s x %s mm, seen from the front. Magenta: cut line. Cyan dashed: '
                          'no adhesive inside (kiss cut in the adhesive layer only), not printed. -->\n'
                          '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s">\n'
                          '%s\n</svg>\n' % (f(w), f(h), f(w), f(h), f(w), f(h), '\n'.join(body)))


def btn_numbers():
    """The flexure as a beam from its root to the striker: a neck BtnNeck wide and plate-thick, then the stiff pad.
    Returns spring rate at the striker (N/mm), root strain at the stop (%), forces (N) and the film's share."""
    lv = btn_levels()
    e_mod, _ = P['BtnResin']
    root, (_, ys) = btn_root(), P['BtnXY']
    x0, x1, y0, y1, _ = P['BtnPad']
    a = root - ys
    t_neck, t_pad = lv['floor'] - lv['plate'], lv['pad_top'] - lv['pad_bottom']
    i_neck, i_pad = P['BtnNeck'] * t_neck ** 3 / 12, (x1 - x0) * t_pad ** 3 / 12
    ln = root - y1                                        # neck length, root to the pad
    comp = ((a ** 3 - (a - ln) ** 3) / 3 / i_neck + (a - ln) ** 3 / 3 / i_pad) / e_mod
    k = 1 / comp
    d_stop = P['BtnGap'] + P['BtnTravel']
    p_stop = k * d_stop
    strain = p_stop * a * t_neck / 2 / (e_mod * i_neck) * 100
    # the film, free over the paddle and its slots, deflects with the pad: a strip clamped at the free zone's ends
    film = P['BtnStickerT'][1]
    span = x1 - x0 + 2 * (P['BtnSlot'] + P['BtnStickerFree'])
    i_film = (y1 - y0) * film ** 3 / 12
    d_centre = d_stop * (root - (y0 + y1) / 2) / a
    k_film = 192 * 4000.0 * i_film / span ** 3            # PET, E 4 GPa
    film_strain = 12 * d_centre * film / span ** 2 * 100
    lever = a / (root - (y0 + y1) / 2)                    # force at the pad centre over force at the striker
    at_click = k * (P['BtnGap'] + P['BtnTravel']) + P['BtnForce']
    return dict(k=k, strain=strain, preload=k * P['BtnGap'], stop_force=p_stop, click_striker=at_click,
                click_centre=at_click * lever + k_film * d_centre, film=k_film * d_centre, film_strain=film_strain,
                turn=btn_turn(), tip=d_stop * (root - y0) / a)


def front_shell():
    x, y0, y1 = P['CaseX'], P['CaseY0'], P['CaseY1']
    zt, zs, w = P['TopZ'], P['SeamZ'], P['Wall']
    s = case_outline(zs, zt, 1)
    s = try_fillet(s, edges_at_z(s, zt), (P['TopFillet'], 0.8), 'front shell top edge')
    # hollow: everything inside the walls below the plate
    plate_bottom = zt - P['PlateT']
    s = s.cut(inside(zs - 1, plate_bottom, 1))
    # window over the active area, chamfered on the outside
    ay0, ay1 = active_y()
    m = P['WindowMargin']
    wx, wy0, wy1 = P['ActiveW'] / 2 + m, ay0 - m, ay1 + m
    s = s.cut(flared(-wx, wx, wy0, wy1, plate_bottom - 1, zt + 1, plate_bottom, P['Draft']))
    c = P['WindowChamfer']
    s = s.cut(flared(-wx, wx, wy0, wy1, zt - c, zt + 0.01, zt - c, 45))
    # ribs beside the glass on the long walls, which the PCB rests on, and bosses at the screw holes
    adds = []
    rw, rt = P['RibW'], P['RibT']
    for sx in (-1, 1):
        xa, xb = sorted((sx * (x - w + 0.3), sx * (x - w - rw)))
        for ry in P['GlassRibs']:
            adds.append(flared(xa, xb, ry - rt / 2, ry + rt / 2, 0.0, plate_bottom + 0.01, plate_bottom,
                               P['PostDraft']))
    for hx, hy in P['Holes']:
        boss = post(hx, hy, P['BossD'], plate_bottom + 0.01, 0.0, side=1)
        if hy < P['GlassY0']:
            boss = boss.common(flared(hx - 5, hx + 5, hy - 5, P['GlassY0'] - 0.2, -1.0, plate_bottom + 1, 0.0,
                                      P['PostDraft']))
        adds.append(boss)
    s = s.fuse(adds).removeSplitter()
    for hx, hy in P['Holes']:
        s = s.cut(cyl(P['PilotD'], hx, hy, -1.0, P['PilotDepth']))
    # ToF window: a pill slot whose walls open outward, wide enough that the bezel never clips the field
    boss, pocket = tof_seat(plate_bottom)
    s = s.fuse(boss).cut(pocket)
    s = s.cut(tof_window(tof_cover_z()[1] + P['TofCoverTape'], zt))
    # recess for the printed sticker above the window
    sx0, sy0, sx1, sy1, sr = P['Sticker']
    s = s.cut(rrect_prism(sx0, sy0, sx1, sy1, sr, zt - P['StickerT'][0], zt + 1))
    # front buttons: the button sticker's recess, each paddle's pad, striker and stop ribs, and its slot
    s = s.cut(btn_recess(zt, P['BtnStickerT'][0]))
    s = s.fuse(both_sides(btn_paddle_adds())).removeSplitter()
    s = s.cut(both_sides(btn_slot(plate_bottom - 1, zt + 1)))
    # lip joint: the rear cover's lip rises inside the front shell wall, in runs along the long sides
    lt, lh, lc = P['LipT'], P['LipH'], P['LipClear']
    for sx, ly0, ly1 in lip_runs():
        s = s.cut(flared(*lip_x(sx, x - w - 0.1, x - w + lt + lc), ly0 - 0.3, ly1 + 0.3, zs - 1, zs + lh + lc, zs,
                         -P['Draft']))
    s = s.cut(side_cuts()[0])
    return s.removeSplitter()


def rear_cover():
    x, y0, y1 = P['CaseX'], P['CaseY0'], P['CaseY1']
    zs, zr, w, fl = P['SeamZ'], P['RearZ'], P['Wall'], P['Floor']
    s = case_outline(zr, zs, -1)
    s = try_chamfer(s, edges_at_z(s, zr), P['BottomChamfer'], 'rear cover bottom')
    s = s.cut(inside(zr + fl, zs + 1, -1))
    # lip along the long sides, in runs between the side openings
    lt, lh = P['LipT'], P['LipH']
    lips = [flared(*lip_x(sx, x - w, x - w + lt), ly0, ly1, zs - 0.01, zs + lh, zs, -P['Draft'])
            for sx, ly0, ly1 in lip_runs()]
    # screw posts up to the PCB back, thick round the counterbore and countersink. Below the seam they run out into
    # the walls; above it they stand 0.2 clear of the front shell's walls
    dl, du, step = P['PostD']
    zc, zb = screw_head_z() + csk_depth() + step, -P['PcbT']
    clear = drafted(-x + w + 0.2, y0 + w + 0.2, x - w - 0.2, y1 - w - 0.2, P['CaseR'] - w - 0.2, zs, zb + 0.01, 1).fuse(
        box(-x, x, y0, y1, zr, zs))
    ds = du + 2 * (zb - zs) * math.tan(math.radians(P['PostDraft']))     # one cone from the step up to the board
    posts = []
    for hx, hy in P['Screws']:
        posts += [post(hx, hy, dl, zr + fl - 0.01, zc, side=-1), post(hx, hy, ds, zc - 0.01, zs, side=-1),
                  post(hx, hy, du, zs, zb).common(clear)]
    # ribs beside the battery
    bw, by0, bl, bx = P['BatW'], P['BatY0'], P['BatL'], P['BatX']
    ribs = [flared(*sorted((bx + sx * (bw / 2 + 0.3), bx + sx * (bw / 2 + 1.3))), by0 - 0.3, by0 + bl + 0.3,
                   zr + fl - 0.01, zr + fl + 2.0, zr + fl, -P['PostDraft']) for sx in (-1, 1)]
    hx, hy, _, tube_top = pin_geom()
    tube = post(hx, hy, P['PinTubeOD'], zr + fl - 0.01, tube_top)
    s = s.fuse(lips + posts + ribs + [tube] + chambers()).removeSplitter()
    s = s.cut(keyhole_cuts()).removeSplitter()
    # BOOT pin hole through the back and up the tube, with a lead-in, and the icon round it
    s = s.cut(cyl(P['PinBoreD'], hx, hy, zr - 1, tube_top + 1))
    rk, rb = P['PinCskD'] / 2, P['PinBoreD'] / 2
    s = s.cut(Part.makeCone(rk + 0.3, rb, rk - rb + 0.3, V(hx, hy, zr - 0.3)))
    s = s.cut(reset_icon())
    # sound hole under the buzzer
    s = s.cut(cyl(P['SoundHoleD'], *P['BuzzerXY'], zr - 1, zr + fl + 1))
    # screw holes: a counterbore from the outside down to the head, then the countersink
    zh, t = screw_head_z(), math.tan(math.radians(41))
    rk, rc = P['CskD'] / 2, P['ScrewClearD'] / 2
    for hx, hy in P['Screws']:
        s = s.cut(cyl(P['ScrewClearD'], hx, hy, zr - 1, zb + 1))
        s = s.cut(cyl(P['CboreD'], hx, hy, zr - 1, zh))
        s = s.cut(Part.makeCone(rk + 0.01 * t, rc, csk_depth() + 0.01, V(hx, hy, zh - 0.01)))
    s = s.cut(side_cuts()[1]).removeSplitter()
    return s


def screw_head_z():
    """Top of each screw head, in its counterbore."""
    return P['ScrewTipZ'] - P['ScrewLen']


def csk_depth():
    return (P['CskD'] - P['ScrewClearD']) / 2 / math.tan(math.radians(41))


def screw(hx, hy):
    """0408LTFB: #4 x 1/2 in Torx flat head, self-tapping, its head in the counterbore."""
    zh, L = screw_head_z(), P['ScrewLen']
    dk, d = P['CskD'] - 0.2, P['ScrewD']
    k = (dk - d) / 2 / math.tan(math.radians(41))
    head = Part.makeCone(dk / 2, d / 2, k, V(hx, hy, zh))
    shank = cyl(d, hx, hy, zh + k - 0.01, zh + L - 1.0)
    tip = Part.makeCone(d / 2, 0.4, 1.0, V(hx, hy, zh + L - 1.0))
    s = head.fuse([shank, tip])
    rec = cyl(1.6, hx, hy, zh - 0.1, zh + 0.9).fuse(
        [cyl(0.6, hx + 0.85 * math.cos(math.pi * i / 3), hy + 0.85 * math.sin(math.pi * i / 3), zh - 0.1, zh + 0.9)
         for i in range(6)])
    return s.cut(rec).removeSplitter()


# ----------------------------------------------------------------------------- suction-cup keyholes
def land_top():
    return P['RearZ'] + P['KeyLandT']


def ceiling():
    return land_top() + P['HeadT'] + P['HeadRoom']


def roof_top():
    return ceiling() + P['RoofT']


def cup_keys():
    """Click centre, entry centre and slide direction along X (entry to click) of each keyhole."""
    (lx, ly), (ux, uy) = P['CupClick']
    sl = P['CupSlide']
    return {'L': ((lx, ly), (lx + sl, ly), -1), 'U': ((ux, uy), (ux - sl, uy), 1)}


def stadium(key, r, z0, z1, taper=0.0):
    """What a disc of radius r sweeps sliding from a keyhole's entry to its click, from z0 to z1; taper makes it
    that much narrower at z1."""
    (cx, cy), (ex, ey), _ = cup_keys()[key]
    if not taper:
        return cyl(2 * r, cx, cy, z0, z1).fuse([cyl(2 * r, ex, ey, z0, z1),
                                               box(min(cx, ex), max(cx, ex), cy - r, cy + r, z0, z1)])
    r1, xa, xb = r - taper, min(cx, ex), max(cx, ex)
    mid = Part.makeLoft([Part.makePolygon([V(xa, cy - q, z), V(xb, cy - q, z), V(xb, cy + q, z), V(xa, cy + q, z),
                                           V(xa, cy - q, z)]) for q, z in ((r, z0), (r1, z1))], True, True)
    return Part.makeCone(r, r1, z1 - z0, V(cx, cy, z0)).fuse([Part.makeCone(r, r1, z1 - z0, V(ex, ey, z0)), mid])


def chambers():
    """A block over each keyhole from the floor up to the roof: it holds the land, the walls round the head's path
    and the roof, and it merges into the case walls where it meets them."""
    r = P['KeyEntryD'] / 2 + P['ChamberWall']
    zr = P['RearZ']
    z0, z1 = zr + P['Floor'] - 0.01, roof_top()
    taper = (z1 - z0) * math.tan(math.radians(P['PostDraft']))
    return [stadium(k, r, z0, z1, taper).common(inside(zr, 0, -1)) for k in cup_keys()]


def through_holes(key, z0, z1):
    """What goes right through the land of one keyhole, from z0 to z1: the entry hole, the slot that narrows to a mouth,
    the click pocket and the tail on from the pocket to the chamber wall."""
    (cx, cy), (ex, ey), d = cup_keys()[key]
    re, w = P['KeyEntryD'] / 2, P['KeySlotW'] / 2
    dp, mouth, lead = P['KeySnap']
    m, t = mouth / 2, P['KeyTailW'] / 2
    ym = math.sqrt((dp / 2) ** 2 - m ** 2)        # the mouth's offset from the pocket centre
    yl = ym + lead
    sl = P['CupSlide']
    # (along, across) from the click, along running from the entry to the click
    pts = [(-sl, -w), (-sl, w), (-yl, w), (-ym, m), (0, m), (0, -m), (-ym, -m), (-yl, -w)]
    at = lambda q: [(cx + d * a, cy + b) for a, b in q]
    return [cyl(2 * re, ex, ey, z0, z1), prism(at(pts), z0, z1), cyl(dp, cx, cy, z0, z1),
            prism(at([(0, -t), (re, -t), (re, t), (0, t)]), z0, z1)]


def keyhole_cuts():
    """Each keyhole: its through holes, and over the land the chamber the head slides along. The roof is kept only
    over the through holes, so moulding forms the roof's underside through them and the land's top through windows
    in the roof; from outside you still see roof, not the board."""
    zr, zl, zc, zt = P['RearZ'], land_top(), ceiling(), roof_top()
    re = P['KeyEntryD'] / 2
    cuts = []
    for key, ((cx, cy), (ex, ey), d) in cup_keys().items():
        entry, slot, pocket, tail = through_holes(key, zr - 1, zl + 0.5)
        cuts += [entry.fuse(cyl(2 * re, ex, ey, zl, zc)), slot, pocket, tail, stadium(key, re, zl, zc)]
        # windows: the chamber on the click side of the entry's centre, less the roof over the through holes
        half = box(*sorted((ex, ex + d * 100)), cy - 50, cy + 50, zc - 1, zt + 1)
        window = stadium(key, re, zc - 0.01, zt + 1).common(half)
        cuts.append(window.cut(through_holes(key, zc - 1, zt + 2)))
    return cuts


def cup_shape(x, y, dx=0.0, dz=0.0):
    """Suction cup clicked into a keyhole: the cup toward the wall, stem, groove through the land, head in the
    chamber. dx moves it along X (back toward the entry), dz out of the cover."""
    x, zr = x + dx, P['RearZ'] - dz
    rs = P['StemD'] / 2
    zs = zr - P['StemSeat']
    rim = zr - P['CupDepth']
    zb = zs - P['StemLen']
    outside = Part.makeCone(P['CupD'] / 2, rs, zb - rim, V(x, y, rim))
    inside = Part.makeCone(P['CupD'] / 2 - 1.2, rs - 1.2, zb - rim - 1.5, V(x, y, rim - 0.1))
    stem = cyl(2 * rs, x, y, zb - 0.5, zs)
    groove = cyl(P['GrooveD'], x, y, zs - 0.01, zs + P['GrooveH'] + 0.01)
    head = cyl(2 * rs, x, y, zs + P['GrooveH'], zs + P['GrooveH'] + P['HeadT'])
    return outside.cut(inside).fuse([stem, groove, head]).removeSplitter()


def cups():
    return {k: cup_shape(cx, cy) for k, ((cx, cy), _, _) in cup_keys().items()}


# ----------------------------------------------------------------------------- checks, export, scenes
def check(label, shape):
    bb = shape.optimalBoundingBox()
    print('CHECK %s: valid %s, solids %d, %.1f x %.1f x %.1f mm, %.1f cm3' % (
        label, shape.isValid(), len(shape.Solids), bb.XLength, bb.YLength, bb.ZLength, shape.Volume / 1000))


def overlap(a, b):
    try:
        return a.common(b).Volume
    except Exception:
        return float('nan')


def mesh(shape, path, fine=0.03):
    import MeshPart
    m = MeshPart.meshFromShape(Shape=shape, LinearDeflection=fine, AngularDeflection=0.25, Relative=False)
    m.write(path)


def cup_checks(rear, cupd, parts):
    """How the cups sit and hold, and what the keyholes leave room for."""
    zr = P['RearZ']
    rest = {k: overlap(c, rear) for k, c in cupd.items()}
    for k, c in cupd.items():
        print('CHECK cup %s at rest: %.3f mm3 in the rear cover, head %.2f under the roof, %.2f from the board parts' % (
            k, rest[k], ceiling() - c.BoundBox.ZMax, c.distToShape(parts)[0]))
    dp, mouth, _ = P['KeySnap']
    print('CHECK clicks: the %.1f groove squeezes %.2f through the %.1f mouth into the %.1f pocket, %.2f loose there' % (
        P['GrooveD'], P['GrooveD'] - mouth, mouth, dp, dp - P['GrooveD']))
    # sliding in: the cup from its entry to just before the lead-in must meet nothing
    stop = math.sqrt((dp / 2) ** 2 - (mouth / 2) ** 2) + P['KeySnap'][2] + 0.45
    for k, ((cx, cy), (ex, ey), d) in cup_keys().items():
        worst = 0.0
        for i in range(0, 21):
            a = P['CupSlide'] * i / 20
            if P['CupSlide'] - a < stop:
                break
            worst = max(worst, overlap(cup_shape(cx, cy, dx=-d * (P['CupSlide'] - a)), rear))
        print('CHECK cup %s goes in: from the entry to the mouth worst %.3f mm3 in the rear cover' % (k, worst))
    moves = [('up', V(0, 2, 0)), ('down', V(0, -2, 0)), ('left', V(-2, 0, 0)), ('right', V(2, 0, 0)),
             ('off the wall', V(0, 0, 1.0))]
    for name, mv in moves:
        moved = rear.translated(mv)
        stuck = ['%s (%.0f mm3)' % (k, v) for k, v in ((k, overlap(c, moved)) for k, c in cupd.items())
                 if v > rest[k] + 1.0]
        print('CHECK case pushed %s on its cups: %s' % (name, 'blocked by cup ' + ', '.join(stuck) if stuck
                                                       else 'COMES OFF'))
    (lx, ly), (ux, uy) = P['CupClick']
    mid = V((lx + ux) / 2, (ly + uy) / 2, 0)
    for sgn in (1, -1):
        hit = None
        for a in range(1, 21):
            moved = rear.copy()
            moved.rotate(mid, V(0, 0, 1), sgn * a)
            stuck = [k for k, c in cupd.items() if overlap(c, moved) > rest[k] + 1.0]
            if stuck:
                hit = (a, stuck)
                break
        print('CHECK case twisted %s about the middle: %s' % ('anticlockwise' if sgn > 0 else 'clockwise',
              'blocked by cup %s at %d deg' % (', '.join(hit[1]), hit[0]) if hit else 'COMES OFF'))
    for label, dd in (('at rest', P['CupD']), ('pressed', P['CupPressed'])):
        print('CHECK %s cups %.1f apart, %s %.1f: discs %.1f to %.1f in Y, case %.2f to %.2f, so %.2f inside the ends' % (
            P['Cup'], uy - ly, label, dd, ly - dd / 2, uy + dd / 2, P['CaseY0'], P['CaseY1'],
            min(ly - dd / 2 - P['CaseY0'], P['CaseY1'] - uy - dd / 2)))
    edge = rounded_rect(-P['CaseX'], P['CaseY0'], P['CaseX'], P['CaseY1'], P['CaseR'], zr).OuterWire
    edge_webs, csk_webs = [], []
    for k, ((cx, cy), (ex, ey), d) in cup_keys().items():
        edge_webs.append(edge.distToShape(Part.Vertex(V(ex, ey, zr)))[0] - P['KeyEntryD'] / 2)
        csk_webs += [math.hypot(ex - hx, ey - hy) - P['KeyEntryD'] / 2 - P['CskD'] / 2 for hx, hy in P['Screws']]
    print('CHECK entry holes: %.2f to the outside edge (the rear edge chamfer is %.1f), %.2f to a countersink' % (
        min(edge_webs), P['BottomChamfer'], min(csk_webs)))
    ch = chambers()
    bb = battery().BoundBox
    print('CHECK battery to the chamber walls: lower %.2f (room for its leads), upper %.2f' % (
        bb.YMin - ch[0].BoundBox.YMax, ch[1].BoundBox.YMin - bb.YMax))
    posts = Part.makeCompound([cyl(P['BossD'], hx, hy, zr, P['SeamZ']) for hx, hy in P['Screws']])
    print('CHECK chambers to the screw posts: %.2f mm' % Part.makeCompound(ch).distToShape(posts)[0])


def gui_colours(path, colours, bb):
    """Add the GuiDocument.xml that a FreeCAD file saved without the GUI lacks: each body in its render
    colour, the origins hidden, and an isometric view of the whole device."""
    import zipfile
    from xml.sax.saxutils import quoteattr

    def prop(name, kind, body):
        return '<Property name="%s" type="%s">%s</Property>' % (name, kind, body)

    vps = []
    for name, col in colours.items():
        props = [prop('Visibility', 'App::PropertyBool', '<Bool value="%s"/>' % ('false' if col == 'hidden' else 'true'))]
        if col not in (None, 'hidden'):
            r, g, b = (int(round(v * 255)) for v in col)
            props.append(prop('ShapeColor', 'App::PropertyColor', '<PropertyColor value="%d"/>' % ((r << 24) | (g << 16) | (b << 8))))
        vps.append('<ViewProvider name="%s" expanded="0"><Properties Count="%d" TransientCount="0">%s</Properties></ViewProvider>'
                   % (name, len(props), ''.join(props)))
    # FreeCAD's isometric camera: quaternion (0.424708, 0.17592, 0.339851, 0.820473), looking from (1, -1, 1)
    c, d = bb.Center, bb.DiagonalLength
    dist = 2 * d
    pos = [c[i] + dist * v / math.sqrt(3) for i, v in enumerate((1, -1, 1))]
    cam = ('#Inventor V2.1 ascii\n\n\nOrthographicCamera {\n  viewportMapping ADJUST_CAMERA\n'
           '  position %.4f %.4f %.4f\n  orientation 0.742885 0.307711 0.594456  1.21712\n'
           '  nearDistance %.4f\n  farDistance %.4f\n  aspectRatio 1\n  focalDistance %.4f\n  height %.4f\n\n}\n'
           % (pos[0], pos[1], pos[2], dist - d, dist + d, dist, 1.1 * d))
    xml = ("<?xml version='1.0' encoding='utf-8'?>\n<Document SchemaVersion=\"1\" HasExpansion=\"0\">\n"
           '<ViewProviderData Count="%d">%s</ViewProviderData>\n<Camera settings=%s/>\n</Document>\n'
           % (len(vps), ''.join(vps), quoteattr(cam, {'\n': '&#10;'})))
    with zipfile.ZipFile(path, 'a', zipfile.ZIP_DEFLATED) as z:
        if 'GuiDocument.xml' not in z.namelist():
            z.writestr('GuiDocument.xml', xml)


def btn_checks(front, g, pcb, models, proxies, tcover, ttape, bsticker, fpc):
    """The front buttons: striker to switch, the stop, what the paddles clear at rest and pressed, the sticker over
    the slots and clear of the ToF, and the flexure's numbers."""
    lv = btn_levels()
    (xc, ys), (bx, by, bh, pd) = P['BtnXY'], P['BtnBody']
    paddle = btn_paddle_solid()
    sw = btn_switch_proxy(xc)
    nub_tip = paddle.common(cyl(P['BtnStriker'] + 0.01, xc, ys, -FAR, FAR)).optimalBoundingBox().ZMin
    print('CHECK buttons: striker %.2f dia over the %.1f plunger, %.2f above it at rest (preload gap); stop ribs %.2f '
          'above the board; switch body %.2f under the pad' % (
              P['BtnStriker'], pd, nub_tip - bh, lv['stop'], lv['pad_bottom'] - 1.5))
    ribs = paddle.common(box(-FAR, FAR, -FAR, FAR, -FAR, lv['pad_bottom'] - 0.02))
    ribs = ribs.cut(cyl(P['BtnStriker'] + 0.2, xc, ys, -FAR, FAR))
    pressed = btn_pressed(paddle)
    p_ribs = btn_pressed(ribs)
    centre = Part.Vertex(V(xc, ys, nub_tip))
    centre.rotate(V(0, btn_root(), lv['plate']), V(1, 0, 0), btn_turn())
    p_tip = centre.Point.z
    print('CHECK buttons pressed to the stop (%.2f deg about the root at Y %.2f): striker centre %.2f down, %.2f above '
          'the plunger\'s end of travel; stop ribs %.3f off the board, %.2f from the pads in X' % (
              btn_turn(), btn_root(), nub_tip - p_tip, p_tip - (bh - P['BtnTravel']),
              p_ribs.optimalBoundingBox().ZMin, P['BtnStop'][0] - P['BtnPadsX']))
    no_ribs = paddle.cut(ribs)
    over = btn_pressed(no_ribs, 1.5)
    # everything the paddle must clear, other than its own switch's plunger
    others = [('panel', g), ('ToF window', tcover), ('ToF adhesive ring', ttape), ('ribbons', fpc)]
    plunger = cyl(pd + 0.05, xc, ys, 1.49, bh + 1)
    parts = pcb.fuse([models] + list(proxies.values())).cut(plunger)
    for label, shp in others + [('board and parts (less the plunger)', parts)]:
        print('CHECK right paddle vs %s: at rest %.3f mm3, %.2f apart; at the stop %.3f; ribs aside, at 1.5x the stop '
              '%.3f mm3' % (label, overlap(paddle, shp), paddle.distToShape(shp)[0], overlap(pressed, shp),
                            overlap(over, shp)))
    seat = front.common(box(-FAR, P['BtnPad'][0] - P['BtnSlot'] + 0.01, -FAR, FAR, -FAR, lv['plate'] + 0.01)).common(
        box(0, FAR, -FAR, FAR, -FAR, FAR))
    bosses = Part.makeCompound([cyl(P['BossD'], hx, hy, 0, lv['plate']) for hx, hy in P['Holes'] if hy < 10])
    print('CHECK right paddle swept to 1.5x the stop: %.2f from the ToF window seat, %.2f from the lower bosses' % (
        min(over.distToShape(seat)[0], paddle.distToShape(seat)[0]),
        min(over.distToShape(bosses)[0], paddle.distToShape(bosses)[0])))
    region = box(0, FAR, -4.5, 6, 0, FAR)
    right, left = front.common(region), front.common(mirror_x(region))
    print('CHECK paddles symmetric: above the board, the front shell right of centre and the mirror of its left differ '
          'by %.4f mm3 over the button region' % (right.cut(mirror_x(left)).Volume + mirror_x(left).cut(right).Volume))
    # the sticker: every slot under its adhesive-sealed film, the narrowest bond round the free zones, and the ToF
    depth = P['BtnStickerT'][0]
    outline, free, _ = btn_sticker_faces(0)
    film = outline.extrude(V(0, 0, 1)).translated(V(0, 0, -0.5))
    slots = both_sides(btn_slot(-0.5, 0.5))
    slot_area = sum(sl.Volume for sl in slots)
    uncovered = sum(sl.cut(film).Volume for sl in slots)
    bond = Part.makeCompound([e for e in outline.Edges])
    free_edges = Part.makeCompound([e for f in free.Faces for e in f.Edges])
    print('CHECK button sticker: %.1f x %.1f mm; slots %.1f mm2, %.3f mm2 of them not under the film; adhesive round '
          'the free zones at least %.2f wide; %.3f mm3 in the shell, top %.2f under the bezel face' % (
              outline.BoundBox.XLength, outline.BoundBox.YLength, slot_area, uncovered,
              bond.distToShape(free_edges)[0], overlap(bsticker, front), P['TopZ'] - bsticker.BoundBox.ZMax))
    ob = outline.BoundBox
    window = active_y()[0] - P['WindowMargin'] - P['WindowChamfer']
    print('CHECK button sticker margins: %.2f to the left side, %.2f to the right, %.2f to the bottom end, %.2f to the '
          'screen opening' % (ob.XMin + P['CaseX'], P['CaseX'] - ob.XMax, ob.YMin - P['CaseY0'], window - ob.YMax))
    tall = Part.makeCompound(tof_cones(height=6.0))
    print('CHECK button sticker vs ToF field (%.0f deg, as the bezel): %.3f mm3, %.2f apart; notch %.2f outside the '
          'opening at the face' % (P['TofCone'], overlap(tall, bsticker), tall.distToShape(bsticker)[0],
                                   P['BtnStickerNotch'][1] + P['BtnStickerT'][3] - (P['TofWin'][1] / 2 + (
                                       P['TopZ'] - tof_cover_z()[1] - P['TofCoverTape'])
                                       * math.tan(math.radians(P['TofWinTaper'])))))
    n = btn_numbers()
    print('CHECK button flexure: %.2f N/mm at the striker, %.2f N preload to touch the plunger, stop at %.2f + %.2f mm '
          '(%.2f deg, free end %.2f down); peak strain at the root %.2f%% (allowed %.1f%%); press to the click %.1f N '
          'at the striker, %.1f N at the pad centre (film %.2f N, its strain %.2f%%)' % (
              n['k'], n['preload'], P['BtnGap'], P['BtnTravel'], n['turn'], n['tip'], n['strain'], P['BtnResin'][1],
              n['click_striker'], n['click_centre'], n['film'], n['film_strain']))


def main():
    os.makedirs(PARTS, exist_ok=True)
    os.makedirs(BUILD, exist_ok=True)
    pcb, shown = load_board()
    proxies = board_proxies()
    g, active, fpc, screen = panel()
    foam = foam_pads()
    shown, on_board = without_panel(shown, screen['bodies'])
    # the checks use the envelopes in place of the KiCad models of the same parts
    models = Part.makeCompound([s for s in shown.Solids
                                if not any(p.BoundBox.isInside(s.BoundBox.Center) for p in proxies.values())])
    bat = battery()
    front = front_shell()
    rear = rear_cover()
    sticker_base, sticker_mark = sticker()
    bsticker, bsticker_mark = button_sticker()
    tcover = tof_cover()
    ttape = tof_tape()
    stape = screen_tape()
    slider = build_slider()
    screws = [screw(hx, hy) for hx, hy in P['Screws']]
    cupd = cups()

    for label, s in [('front shell', front), ('rear cover', rear), ('switch cover', slider)]:
        check(label, s)
    print('CHECK case %.1f x %.1f x %.2f mm' % (2 * P['CaseX'], P['CaseY1'] - P['CaseY0'], P['TopZ'] - P['RearZ']))
    pcb_all = pcb.fuse([models] + list(proxies.values()))
    lens, lcd = screen['lens'].BoundBox, screen['lcd'].BoundBox
    ab = active.BoundBox
    print('CHECK panel (DS1\'s model, %d of its %d bodies in the board export at the same place): lens %.2f x %.2f x '
          '%.2f, LCD %.2f x %.2f x %.2f, %.2f overall; lens bottom edge at Y %.2f, LCD back %.2f above the board, lens '
          'top %.2f under the bezel plate; active area Y %.2f to %.2f (bezel opening %.2f to %.2f)' % (
              on_board, len(screen['bodies']), lens.XLength, lens.YLength, lens.ZLength, lcd.XLength, lcd.YLength,
              lcd.ZLength, lens.ZMax - lcd.ZMin, lens.YMin, lcd.ZMin, P['TopZ'] - P['PlateT'] - lens.ZMax, ab.YMin,
              ab.YMax, active_y()[0] - P['WindowMargin'], active_y()[1] + P['WindowMargin']))
    drift = max(abs(lens.XLength - P['GlassW']), abs(lens.YLength - P['GlassL']), abs(lens.ZMax - lcd.ZMin - P['GlassT']),
                abs(lens.YMin - P['GlassY0']), abs(lcd.ZMin - P['GlassFoam']), abs(lcd.ZLength - P['Lcd'][2]),
                abs(lcd.YMin - lens.YMin - P['Lcd'][3]), abs(ab.YMin - active_y()[0]), abs(ab.YMax - active_y()[1]),
                abs(P['BtnHinge'] - P['GlassY0']))
    print('CHECK panel model against the parameters: largest difference %.3f mm' % drift)
    print('CHECK panel vs board and parts: overlap %.3f mm3, the LCD back %.2f over them' % (
        overlap(g, pcb_all), g.distToShape(pcb_all)[0]))
    pads = P['FoamPads']
    print('CHECK foam pads: %d, %.1f cm2 (%.0f%% of the LCD back), at least %.2f inside its outline; overlap ribbons '
          '%.3f, board and parts %.3f, front shell %.3f mm3; %.2f to the ribbons, %.2f to the parts on the front' % (
              len(pads), foam.Volume / P['GlassFoam'] / 100, foam.Volume / P['GlassFoam'] / (lcd.XLength * lcd.YLength)
              * 100, min(min(x0 - lcd.XMin, lcd.XMax - x1, y0 - lcd.YMin, lcd.YMax - y1) for x0, y0, x1, y1 in pads),
              overlap(foam, fpc), overlap(foam, pcb_all), overlap(foam, front), foam.distToShape(fpc)[0],
              foam.distToShape(pcb_all.common(box(-FAR, FAR, -FAR, FAR, 0.01, FAR)))[0]))
    for label, s in [('front shell', front), ('rear cover', rear), ('switch cover', slider)]:
        print('CHECK %s vs board and parts: overlap %.3f mm3' % (label, overlap(s, pcb_all)))
        print('CHECK %s vs glass: overlap %.3f mm3, vs battery %.3f' % (label, overlap(s, g), overlap(s, bat)))
    print('CHECK battery vs board and parts: overlap %.3f mm3, gap %.2f' % (overlap(bat, pcb_all),
                                                                         bat.distToShape(pcb_all)[0]))
    print('CHECK front shell vs rear cover: overlap %.3f mm3' % overlap(front, rear))
    print('CHECK roofs to the board parts above them: %.2f mm' % Part.makeCompound(chambers()).distToShape(pcb_all)[0])
    cones = Part.makeCompound(tof_cones(height=P['TopZ'] - P['TofBody'][2] + 0.5))    # to past the bezel face
    print('CHECK ToF field (%.0f deg half-angle) vs front shell %.3f, glass %.3f mm3' % (
        P['TofCone'], overlap(cones, front), overlap(cones, g)))
    print('CHECK ToF cover: %.1f x %.1f x %.1f, %.2f above the sensor, overlap front shell %.3f, board and parts %.3f, '
          'ribbons %.3f mm3; %.2f to the ribbons' % (tcover.BoundBox.XLength, tcover.BoundBox.YLength, tcover.BoundBox.ZLength,
                                            tcover.BoundBox.ZMin - P['TofBody'][2], overlap(tcover, front),
                                            overlap(tcover, pcb_all), overlap(tcover, fpc), tcover.distToShape(fpc)[0]))
    tx, ty = P['TofXY']
    (cl, cw, _), (hl, hw), (ol, ow) = P['TofCover'], P['TofTapeHole'], P['TofWin']
    gap, zc = P['TofSeat'][2], tof_cover_z()[1] + P['TofCoverTape']
    opening = rrect_prism(tx - ol / 2, ty - ow / 2, tx + ol / 2, ty + ow / 2, ow / 2, zc - 0.5, zc + 0.05)
    worst = []
    d = 0.99 * gap
    for dx, dy in [(0, 0), (d, 0), (-d, 0), (0, d), (0, -d), (d * 0.7, d * 0.7), (-d * 0.7, -d * 0.7)]:
        mv = V(dx, dy, 0)
        worst.append(max(overlap(tcover.translated(mv), front), overlap(ttape.translated(mv), front),
                         overlap(ttape.translated(mv), opening)))
    print('CHECK ToF adhesive ring: %.2f thick, bands %.2f at the sides and %.2f at the ends; the bezel opening is '
          '%.2f inside its opening all round (seat gap %.2f); moved anywhere in its seat, the window and ring meet '
          '%.3f mm3 of the shell and the opening; ring vs window %.3f, ToF field %.3f mm3' % (
              ttape.BoundBox.ZLength, (cw - hw) / 2, (cl - hl) / 2, min(hw - ow, hl - ol) / 2, gap, max(worst),
              overlap(ttape, tcover), overlap(cones, ttape)))
    zg, zp = P['GlassFoam'] + P['GlassT'], P['TopZ'] - P['PlateT']
    inset, over = P['ScreenTape']
    ay0, ay1 = active_y()
    m = P['WindowMargin'] + over
    gy0, gy1 = P['GlassY0'] + inset, P['GlassY0'] + P['GlassL'] - inset
    print('CHECK screen adhesive frame: %.1f x %.1f x %.2f, bands %.2f at the sides, %.2f at the bottom, %.2f at the '
          'top; overlap front shell %.3f, glass %.3f, active area %.3f mm3' % (
              stape.BoundBox.XLength, stape.BoundBox.YLength, zp - zg, P['GlassW'] / 2 - inset - P['ActiveW'] / 2 - m,
              ay0 - m - gy0, gy1 - ay1 - m, overlap(stape, front), overlap(stape, g),
              overlap(stape, active.translated(V(0, 0, 0.1)))))
    print('CHECK front shell vs ribbons: overlap %.3f mm3, %.2f apart' % (overlap(front, fpc),
                                                                          front.distToShape(fpc)[0]))
    icon = reset_icon()
    print('CHECK BOOT icon: a %.1f deep recess in the rear face, %.3f mm3 of the rear cover left in it' % (
        P['IconDepth'], overlap(icon, rear)))
    zh = screw_head_z()
    heads = Part.makeCompound([cyl(P['CskD'] - 0.2, hx, hy, P['RearZ'] - 1, zh) for hx, hy in P['Screws']])
    print('CHECK screws: #4 x %.1f, heads %.2f into the rear face, %.2f into the front shell bosses (pilots %.1f past the '
          'tips); %.3f mm3 of the rear cover over the heads; lower bosses %.2f from the glass' % (
              P['ScrewLen'], zh - P['RearZ'], P['ScrewTipZ'], P['PilotDepth'] - P['ScrewTipZ'], overlap(heads, rear),
              front.common(box(-19.2, -12.0, -FAR, P['GlassY0'], -FAR, P['TopZ'] - P['PlateT'])).distToShape(g)[0]))
    sg = slider_geom()
    print('CHECK seam at z %.2f, the switch window\'s floor %.2f: front shell down to %.2f, rear cover side wall up to '
          '%.2f; lip runs %s' % (P['SeamZ'], sg['roof'], front.optimalBoundingBox().ZMin,
                                 rear.common(box(20.5, 22, -FAR, FAR, -FAR, FAR)).optimalBoundingBox().ZMax,
                                 ', '.join('%+d %.1f-%.1f' % r for r in lip_runs())))
    shells = Part.makeCompound([front, rear])
    slide = max(overlap(slider.translated(V(0, -P['ActTravel'] * i / 4, 0)), shells) for i in range(5))
    goes_in = max(overlap(slider.translated(V(0, -P['ActTravel'] * k, -dz)), front)
                  for k in (0, 1) for dz in (0.3, 0.6, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0))
    print('CHECK switch cover: over its %.1f travel it meets %.3f mm3 of the shells; on the board, at either detent, '
          'it goes into the front shell meeting %.3f mm3' % (P['ActTravel'], slide, goes_in))
    print('CHECK sticker: %.1f x %.1f mm, overlap with the front shell %.3f mm3, top %.2f under the bezel face, '
          'recess %.2f above the screw pilots' % (sticker_base.BoundBox.XLength, sticker_base.BoundBox.YLength,
                                                 overlap(sticker_base, front), P['TopZ'] - sticker_base.BoundBox.ZMax,
                                                 P['TopZ'] - P['StickerT'][0] - P['PilotDepth']))
    btn_checks(front, g, pcb, models, proxies, tcover, ttape, bsticker, fpc)
    (lx, ly), (ll, ld, lh) = P['LedXY'], P['LedBody']
    ray = box(lx, P['CaseX'] + 1, ly - 0.3, ly + 0.3, -P['PcbT'] - lh + 0.2, -P['PcbT'] - 0.2)
    print('CHECK LED slit: a 0.6 ray from the lens to the outside meets %.3f mm3 of the case' % (
        overlap(ray, Part.makeCompound([front, rear]))))
    bz = cyl(P['SoundHoleD'], *P['BuzzerXY'], P['RearZ'] - 1, -P['PcbT'] - 2.0)
    print('CHECK sound hole: from outside up to the buzzer it meets %.3f mm3 of the case, battery %.3f, board parts %.3f; '
          '%.2f to the battery' % (overlap(bz, Part.makeCompound([front, rear])), overlap(bz, bat), overlap(bz, pcb_all),
                                   bz.distToShape(bat)[0]))
    conns = [proxies['J3 display connector'], proxies['J5 touch connector']]
    rest = pcb.fuse([models] + [v for k, v in proxies.items() if k[:2] not in ('J3', 'J5')])
    reach = P['FpcConn'][3]
    tips = []
    for b in [c.BoundBox for c in conns]:
        ends = [r.BoundBox.YMax for r in fpc.Solids
                if b.XMin < r.BoundBox.Center.x < b.XMax and b.YMin < r.BoundBox.YMax < b.YMax]
        tips.append(max(ends) - b.YMin if ends else -1.0)
    print('CHECK ribbons: %.3f mm3 in the board and its other parts, %.2f off them; %.3f mm3 in the connector bodies, '
          'tips %.3f into J3 and %.3f into J5 (%.3f to the stop); %.3f mm3 in the panel; folds out to Y %.2f, %.2f '
          'below the lens edge and %.2f from the lower bosses' % (
              overlap(fpc, rest), fpc.distToShape(rest)[0], overlap(fpc, Part.makeCompound(conns)), tips[0], tips[1],
              reach, overlap(fpc, g), fpc.BoundBox.YMin, P['GlassY0'] - fpc.BoundBox.YMin,
              fpc.distToShape(Part.makeCompound([cyl(P['BossD'], hx, hy, 0, P['TopZ'] - P['PlateT'])
                                                 for hx, hy in P['Holes'] if hy < 10]))[0]))
    # the folds, measured on the model: each ribbon's part beyond the panel is a straight lead-in, a half circle and
    # the start of its run back under the LCD
    long_ones = sorted([b for b in screen['bodies'] if b.BoundBox.YLength > 20 and b.BoundBox.XLength < 20],
                       key=lambda b: -b.BoundBox.XLength)
    folds = []
    for ribbon, edge, t in zip(long_ones, (lcd.YMin, screen['film'].BoundBox.YMin), P['RibbonT']):
        out = ribbon.common(box(-FAR, FAR, -FAR, edge, -FAR, FAR)).BoundBox
        r = (out.ZLength - t) / 2
        lead = edge - (out.YMin + r + t / 2)
        tight = (out.ZMax - lcd.ZMin + 0.05) / 2
        folds.append((r - t / 2, (r - t / 2) / t, t, lead, 2 * lead + math.pi * (r - tight)))
    print('CHECK ribbon folds (DS1\'s model): display %.2f inside radius, %.1f x its assumed %.2f thickness, starting '
          '%.2f from the LCD\'s edge; touch %.2f, %.1f x %.2f, starting %.2f from the sensor film\'s edge (rule: %.1f '
          'or more). Length to spare before a fold is as tight as the panel allows: %.2f and %.2f, against %.2f of '
          'tolerance' % (folds[0][:4] + folds[1][:4] + (P['RibbonFold'], folds[0][4], folds[1][4], sum(P['RibbonTol']))))
    if len(long_ones) != 2 or min(f[0] for f in folds) < P['RibbonFold'] or min(f[4] for f in folds) < sum(P['RibbonTol']):
        raise ValueError('ribbon folds: tighter than RibbonFold, or less length to spare than RibbonTol')
    # what stands between the board and the LCD's back: the connectors, and the stacks on the ribbons (the touch
    # controller with its stiffener, the backlight's solder joint), each measured through the ribbon it sits on
    zmid = (lcd.ZMin + lcd.ZMax) / 2
    stacks = [fpc.common(box(b.XMin + 0.01, b.XMax - 0.01, b.YMin + 0.01, b.YMax - 0.01, -FAR, zmid)).BoundBox.ZLength
              for b in [s.BoundBox for s in fpc.Solids] if b.YLength < 20 and b.YMin > lcd.YMin]
    conn_h, stack, worst = max(c.BoundBox.ZMax for c in conns), max(stacks), lcd.ZMin - P['GlassTol']
    print('CHECK under the LCD: %.2f from the board to its back, %.2f under the thickest panel (+%.1f); J3 and J5 stand '
          '%.2f and the tallest stack on the ribbons %.2f (the touch controller, sizes assumed), which leaves %.2f and '
          '%.2f at the worst' % (lcd.ZMin, worst, P['GlassTol'], conn_h, stack, worst - conn_h, worst - stack))
    if min(worst - conn_h, worst - stack) < 0.1:
        raise ValueError('under the LCD: less than 0.1 left under the thickest panel')
    hx, hy, plunger, _ = pin_geom()
    clip = cyl(1.0, hx, hy, P['RearZ'] - 5, plunger + 0.3)
    others = pcb.fuse([models] + [v for k, v in proxies.items() if not k.startswith('SW2')])
    print('CHECK paperclip (1.0) up the BOOT hole: rear cover %.3f, battery %.3f, other parts %.3f mm3; '
          'presses the button %.2f mm3' % (overlap(clip, rear), overlap(clip, bat), overlap(clip, others),
                                           overlap(clip, proxies['SW2 BOOT button'])))
    print('CHECK switch cover vs shells: %.3f mm3' % overlap(slider, Part.makeCompound([front, rear])))
    cup_checks(rear, cupd, pcb_all)

    if os.environ.get('DTT_CHECK_ONLY'):
        print('done (checks only)')
        return
    # document
    doc = App.newDocument('DTT_v2')
    groups = {}

    colours = {}

    def add(group, name, label, shape, colour):
        if group not in groups:
            groups[group] = doc.addObject('App::Part', group)
            groups[group].Label = group
            colours[groups[group].Name] = None
            for f in [groups[group].Origin] + groups[group].Origin.OriginFeatures:
                colours[f.Name] = 'hidden'
        o = doc.addObject('Part::Feature', name)
        o.Label = label
        o.Shape = shape
        groups[group].addObject(o)
        colours[o.Name] = colour
        return o

    add('Board', 'Pcb', 'PCB (KiCad export)', pcb, PCB)
    add('Board', 'Components', 'Components (KiCad models)', shown, METAL)
    add('Screen', 'Lens', 'Cover lens (ER-TPC020-3)', screen['lens'], GLASS)
    add('Screen', 'TouchFilm', 'Touch sensor film (ER-TPC020-3)', screen['film'], (0.23, 0.24, 0.27))
    add('Screen', 'Lcd', 'LCD module (ER-TFT020-3)', screen['lcd'], LCD)
    add('Screen', 'Active', 'Active area', active, SCREEN)
    add('Screen', 'Ribbons', 'Display and touch ribbons, folded into J3 and J5', fpc, (0.85, 0.6, 0.2))
    add('Screen', 'FoamPads', 'Foam pads under the LCD, 2.0 mm pressed to %.2f' % P['GlassFoam'], foam, FOAM)
    add('Battery', 'Battery', 'LiPo %dx%dx%d' % (P['BatT'], P['BatW'], P['BatL']), bat, BATTERY)
    add('Case', 'FrontShell', 'Front shell - print black', front, BLACK)
    add('Case', 'Sticker', 'Sticker, printed PET (parts/Sticker.svg)', sticker_base, (0.09, 0.09, 0.10))
    add('Case', 'StickerMark', 'Sticker R+D mark (print, for renders)', sticker_mark, BLUE)
    add('Case', 'ButtonSticker', 'Button sticker, printed PET on die-cut adhesive (parts/Button-Sticker.svg)', bsticker,
        (0.09, 0.09, 0.10))
    add('Case', 'ButtonStickerMark', 'Button sticker marks (print, for renders)', bsticker_mark, BLUE)
    twin = add('Case', 'TofWindow', 'ToF window, IR-clear PMMA 0.5', tcover, (0.10, 0.14, 0.18))
    ttap = add('Case', 'TofWindowTape', 'ToF window adhesive ring, 0.1', ttape, (0.93, 0.72, 0.25))
    add('Screen', 'ScreenTape', 'Screen adhesive frame, 0.1', stape, (0.93, 0.72, 0.25))
    add('Case', 'RearCover', 'Rear cover - print black', rear, BLACK)
    add('Case', 'SwitchCover', 'Switch cover - print blue', slider, BLUE)
    for i, s in enumerate(screws, 1):
        add('Case', 'Screw%d' % i, '#4 x 1/2 in Torx flat head self-tapping (0408LTFB) %d' % i, s, (0.55, 0.55, 0.58))
    for k, cup in cupd.items():
        add('Cups', 'Cup' + k, 'Suction cup %s, %s (proxy)' % ({'L': 'lower', 'U': 'upper'}[k], P['Cup']), cup, CUP)
    sheet = doc.addObject('Spreadsheet::Sheet', 'Parameters')
    sheet.set('A1', 'Parameter'); sheet.set('B1', 'Value'); sheet.set('C1', 'Basis')
    for i, (k, (v, note)) in enumerate(PARAMS.items(), 2):
        sheet.set('A%d' % i, k); sheet.set('B%d' % i, str(v)); sheet.set('C%d' % i, note)
    doc.recompute()
    doc.saveAs(os.path.join(HERE, 'DTT-v2.FCStd'))
    gui_colours(os.path.join(HERE, 'DTT-v2.FCStd'), colours, Part.makeCompound([front, rear] + list(cupd.values())).BoundBox)
    Part.makeCompound([pcb, shown, g, active, fpc, foam, bat, front, sticker_base, bsticker, tcover, ttape, stape, rear, slider]
                      + screws
                      + list(cupd.values())).exportStep(os.path.join(HERE, 'DTT-v2.step'))
    sticker_svg(os.path.join(PARTS, 'Sticker.svg'))
    button_sticker_svg(os.path.join(PARTS, 'Button-Sticker.svg'))
    for name, s in [('Front-Shell-Black', front), ('Rear-Cover-Black', rear), ('Switch-Cover-Blue', slider)]:
        s.exportStep(os.path.join(PARTS, name + '.step'))
        mesh(s, os.path.join(PARTS, name + '.stl'), 0.02)
    import Import                                         # two named bodies: the window and its adhesive ring
    Import.export([twin, ttap], os.path.join(PARTS, 'ToF-Window.step'))
    stape.exportStep(os.path.join(PARTS, 'Screen-Adhesive.step'))
    # render meshes
    vis = {'pcb': (pcb, PCB), 'models': (shown, METAL),
           'glass': (Part.makeCompound([screen['lens'], screen['film']]), GLASS), 'lcd': (screen['lcd'], LCD),
           'active': (active, SCREEN),
           'fpc': (fpc, (0.85, 0.6, 0.2)), 'foam': (foam, FOAM), 'battery': (bat, BATTERY), 'front': (front, BLACK), 'sticker': (sticker_base, (0.09, 0.09, 0.10)),
           'sticker_mark': (sticker_mark, BLUE), 'btn_sticker': (bsticker, (0.09, 0.09, 0.10)),
           'btn_sticker_mark': (bsticker_mark, BLUE), 'tof_window': (tcover, (0.10, 0.14, 0.18)),
           'tof_tape': (ttape, (0.93, 0.72, 0.25)), 'screen_tape': (stape, (0.93, 0.72, 0.25)),
           'rear': (rear, BLACK), 'slider': (slider, BLUE),
           'screws': (Part.makeCompound(screws), (0.55, 0.55, 0.58)),
           'cups': (Part.makeCompound(list(cupd.values())), CUP)}
    for name, (s, col) in vis.items():
        mesh(s, os.path.join(BUILD, name + '.stl'), 0.05)
    # sections for the renders: the half x <= 0, the half y >= the switch actuator, through the BOOT hole, and
    # through the lower keyhole's click
    secs = {'secx': box(-FAR, 0.0, -FAR, FAR, -FAR, FAR), 'secy': box(-FAR, FAR, P['ActY'], FAR, -FAR, FAR),
            'secp': box(-FAR, FAR, P['Sw2XY'][1], FAR, -FAR, FAR),
            'seck': box(-FAR, FAR, P['CupClick'][0][1], FAR, -FAR, FAR),
            'secb': box(-FAR, P['BtnXY'][0], -FAR, FAR, -FAR, FAR),
            'secq': box(-FAR, FAR, P['BtnXY'][1], FAR, -FAR, FAR)}
    for sname, half in secs.items():
        for name, (s, col) in vis.items():
            try:
                cm = s.common(half)
            except Exception:
                continue
            if cm.Volume > 1e-6:
                mesh(cm, os.path.join(BUILD, '%s_%s.stl' % (sname, name)), 0.05)
    json.dump({k: c for k, (s, c) in vis.items()}, open(os.path.join(BUILD, 'colours.json'), 'w'))
    print('done')


if __name__ == '__main__' or True:
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        raise
