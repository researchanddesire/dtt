"""Build the DTT v2 assembly: board, screen, battery, case, switch cover and the suction cups.

Headless FreeCAD 1.0+:
    FreeCADCmd build_dtt_v2_assembly.py
It writes DTT-v2.FCStd and DTT-v2.step beside this script, the printed parts in parts/ (STEP and
STL) and render meshes plus scene files in build/ (git-ignored), which render_scenes.py turns into
images/.

Device coordinates: X across the board (right when you face the screen with the top end up), Y along
it (bottom end, toward the toy, at Y 0; top end at Y 64), Z out of the front face. The PCB front face
is Z 0, its back face Z -1.6. The wall is at -Z.

Board geometry comes from hardware/pcb/kicad-rev5/dtt_v2 (board 38 x 64, R3): a KiCad STEP export
in parts/DTT-v2-Board.step and the part positions below, which match build_dtt_v2.py PLACE.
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
V = App.Vector
FAR = 400.0

# name: (value, basis)
PARAMS = {
    # board (hardware/pcb/kicad-rev5/dtt_v2)
    'PcbW': (38.0, 'board'), 'PcbL': (66.0, 'board'), 'PcbY0': (-2.0, 'board: bottom edge'), 'PcbT': (1.6, 'board'),
    'PcbR': (3.0, 'board corners'),
    'FpcSlot': ((-7.0, 2.9, 7.0, 4.1), 'board: slot the screen FPC passes through, just below the glass'),
    'Holes': ([(-16.0, 2.5), (16.0, 2.5), (-16.0, 61.5), (16.0, 61.5)], 'board: M2 case-screw holes, 2.2 mm'),
    'Screws': ([(-16.0, 2.5), (16.0, 2.5), (-16.0, 61.5), (16.0, 61.5)],
               'design: M2 x 16 flat head through the rear face at all four holes, clear of the keyholes'),
    # screen: bare 2.0 in 240x320 IPS panel with CST816D touch; glass outline assumed until a sample is measured
    'GlassW': (36.0, 'assumed'), 'GlassL': (52.0, 'assumed'), 'GlassT': (2.3, 'assumed: LCD 1.3 + touch glass 1.0'),
    'GlassY0': (5.0, 'design: glass bottom edge, 0.2 clear of the lower bosses; the FPC goes down through the board slot below it'),
    'GlassFoam': (0.5, 'design: tape under the glass, over the trimmed USB-C shield legs'),
    'ActiveW': (30.6, 'panel: 240 x 0.1275 mm'), 'ActiveL': (40.8, 'panel: 320 x 0.1275 mm'),
    'ActiveBottom': (8.0, 'assumed: driver-IC border at the FPC end'),
    'FpcW': (13.0, 'assumed: tail into the 21-pin connector'),
    'FpcBack': (9.5, 'board: J3 on the back, its contacts at Y 10'),
    # ToF
    'TofXY': ((0.0, 0.3), 'board: U5, front, centred below the FPC slot'), 'TofBody': ((4.4, 2.4, 1.0), 'VL53L4CD datasheet: 4.4 x 2.4 x 1.0'),
    'TofWin': ((5.4, 2.8), 'design: pill window at the bezel underside, long axis along the sensor'),
    'TofWinTaper': (20.0, 'design: window walls open outward, deg'),
    'TofApert': (1.3, 'estimate: emitter and receiver within 1.3 of the sensor centre, 0.3 radius'),
    'TofCone': (12.0, 'design: checked half-angle, the 18 deg field (9 deg half) plus 3 deg margin'),
    # battery: rev 4 uses a 702035 LiPo; a 502035 drops the case by 2 mm
    'BatT': (7.0, 'rev 4 battery 702035'), 'BatW': (20.0, 'rev 4 battery'), 'BatL': (35.0, 'rev 4 battery'),
    'BatX': (1.5, 'design: battery centre right of the board centre, clear of the PH6 connector J4 (body to X -8.8)'),
    'BatY0': (14.35, 'design: battery bottom end. The keyhole clicks are placed from it, and this centres them on the case'),
    'BatZ': (-5.0, 'design: battery front face, behind the ESP32 module and the USB-C shell'),
    # case
    'Wall': (1.75, 'design: 0.25 beside the board'),
    'CaseX': (21.0, 'design: half width = board 19 + 0.25 + wall'),
    'CaseY0': (-4.0, 'design: bottom end face, 0.25 past the board plus the wall'),
    'CaseY1': (66.0, 'design: top end face, 0.25 past the board plus the wall'),
    'CaseR': (4.0, 'design: plan corners, board R3 + 1'),
    'TopZ': (3.9, 'design: bezel top, 1.0 mm plate over the glass with 0.1 clearance'),
    'TopFillet': (1.2, 'design: same round as the rev 4 enclosed case'),
    'SeamZ': (-1.6, 'design: at the PCB back face, so every side opening is in the rear cover'),
    'RearZ': (-13.5, 'design: battery back -12.0, 0.3 clearance, 1.2 floor'),
    'Floor': (1.2, 'design'),
    'BottomChamfer': (0.8, 'design'),
    'WindowMargin': (0.4, 'design: bezel opening past the active area'),
    'WindowChamfer': (0.6, 'design: 45 deg on the bezel opening'),
    'BossD': (4.6, 'design: screw bosses in the front shell and posts in the rear cover'),
    'PilotD': (1.6, 'design: M2 self-tapping pilot'), 'PilotDepth': (3.0, 'design: 0.5 past the screw tip; 0.3 under the emblem'),
    'ScrewClearD': (2.4, 'design'), 'CskD': (4.4, 'design: 82 deg countersink for an M2 flat head'),
    'LipT': (0.85, 'design: rear cover lip inside the front shell wall'), 'LipH': (1.5, 'design'),
    'LipClear': (0.15, 'design'),
    'RimW': (1.2, 'design: PCB rests on a rim beside the glass, X 18.05 to 19.25'),
    # side openings (device Y / Z)
    'LedXY': ((19.0, 36.25), 'board: D2, side-view charge LED on the back, lens at the board edge'),
    'LedBody': ((3.0, 2.0, 1.0), 'Kingbright KPA-3010: length along the edge, depth with the lens, height'),
    'LedHole': ((1.0, 1.0), 'design: pinhole through the side wall, Y x Z: a notch in the top of the rear-cover wall '
                'in front of the lens, closed above by the front shell'),
    'UsbY': (28.0, 'board: J1'), 'UsbZ': (-3.23, 'board: J1 shell centre'), 'UsbWH': ((9.6, 3.8), 'design: HRO plug 8.3 x 2.6 + 0.6'),
    'Ph6Y': (28.5, 'board: J4'), 'Ph6Z': (-4.6, 'board: J4 body centre'), 'Ph6WH': ((15.0, 7.2), 'design: PHR-6 housing 13 x 5'),
    'Sw2XY': ((-14.0, 42.5), 'board: SW2 BOOT, a top-push TS-1187A on the board back, plunger toward the rear cover'),
    'Sw2Body': (5.1, 'TS-1187A'), 'Sw2H': (1.5, 'TS-1187A: board to plunger top'),
    'PinBoreD': (1.5, 'design: paperclip bore, prints about 1.2 as a vertical hole'),
    'PinCskD': (2.5, 'design: lead-in on the outer face'),
    'PinTubeOD': (3.4, 'design: guide tube up from the floor so the clip lands on the plunger'),
    'PinTubeGap': (1.0, 'design: tube top to the plunger'),
    'Emblem': ((-16.3, 63.8, 8.0), 'design: R+D mark (parts/RD-Logo.svg, from the Lockbox) on the bezel, top left: '
               'left edge in line with the window chamfer, top and height; 1.0 from the chamfer and the top round'),
    'EmblemT': (0.6, 'design: engraved and filled blue, 2 layers at 0.30'),
    'IconInlayT': (0.6, 'design: white reset icon inlaid in the outer face, 2 layers at 0.30'),
    'IconR': (2.9, 'design: icon ring centre radius'), 'IconLine': (1.0, 'design: line width for a 0.6 nozzle'),
    'IconArc': ((45.0, 255.0), 'design: ring tail angle and clockwise sweep, seen from the back'),
    'IconHead': ((2.8, 1.9), 'design: arrowhead base and length'),
    # slide switch SW1 and its printed cover (blue touch point), as on the rev 4 enclosed case
    'SwBody': (((14.9, 18.5), (9.5, 18.5), (-5.1, -1.6)), 'board: JS102011JAQN, X / Y / Z ranges'),
    'ActY': (15.55, 'board: actuator centre as drawn on the fab layer; the other detent is 3.1 lower'),
    'ActTravel': (3.1, 'board'), 'ActW': (1.5, 'board'), 'ActZ': ((-4.1, -2.6), 'estimate'), 'ActTipX': (20.7, 'board'),
    'GripL': (5.0, 'design'), 'GripZ': ((-4.8, -2.3), 'design: window height'), 'GripProud': (0.4, 'design'),
    'SliderClear': (0.15, 'design'), 'FlangeT': (0.7, 'design: between the switch body (X 18.5) and the wall'),
    'FlangeMargin': (0.9, 'design: flange past the window'),
    # suction cups: two keyholes in the rear cover, one below the battery and one above it. Each cup goes in through
    # a round entry hole and slides sideways into a click; the two slide opposite ways, so on the wall the case
    # can't shift either way. The head slides in a chamber roofed over inside the cover, so the board stays enclosed.
    # The cup's sizes and the keyhole's come from cup_params() below.
    'LeadRoom': (2.0, 'design: lower chamber to the battery, for its leads to rise over the roof'),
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
WHITE = (0.93, 0.93, 0.92)
PCB = (0.12, 0.35, 0.22)
GLASS = (0.05, 0.05, 0.07)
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


def prism_xz(points_xz, y0, y1):
    pts = [V(x, y0, z) for x, z in points_xz]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, y1 - y0, 0))


def prism_yz(points_yz, x0, x1):
    pts = [V(x0, y, z) for y, z in points_yz]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(x1 - x0, 0, 0))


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
            return s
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


def case_outline(z0, z1, grow=0.0):
    return rrect_prism(-P['CaseX'] - grow, P['CaseY0'] - grow, P['CaseX'] + grow, P['CaseY1'] + grow,
                       P['CaseR'] + grow, z0, z1)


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
    """A clockwise open-circle arrow round the BOOT pin hole, as seen from the back (X mirrored)."""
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
    return face.extrude(V(0, 0, P['IconInlayT']))


def board_proxies():
    """Boxes for the parts whose 3D models are not in the KiCad export."""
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
        'U6 IMU': box(-1.5 + P['TofXY'][0] * 0 - 3.7, -1.2, 47.5, 50.5, zb - 0.83, zb),
        'U7 magnetometer': box(0.0, 2.0, 14.0, 16.0, zb - 1.0, zb),
    }
    tx, ty = P['TofXY']
    tw, tl, th = P['TofBody']
    parts['U5 ToF'] = box(tx - tw / 2, tx + tw / 2, ty - tl / 2, ty + tl / 2, 0, th)
    (lx, ly), (ll, ld, lh) = P['LedXY'], P['LedBody']
    parts['D2 charge LED'] = box(lx - ld, lx, ly - ll / 2, ly + ll / 2, zb - lh, zb)
    return parts


def glass():
    w, L, t = P['GlassW'], P['GlassL'], P['GlassT']
    y0 = P['GlassY0']
    z0 = P['GlassFoam']
    g = box(-w / 2, w / 2, y0, y0 + L, z0, z0 + t)
    aw, al = P['ActiveW'], P['ActiveL']
    ay0 = y0 + P['ActiveBottom']
    active = box(-aw / 2, aw / 2, ay0, ay0 + al, z0 + t - 0.05, z0 + t + 0.001)
    # FPC: from under the glass bottom edge down through the board slot to the connector on the back
    fw, t = P['FpcW'], 0.12
    sx0, sy0, sx1, sy1 = P['FpcSlot']
    yv = (sy0 + sy1) / 2                       # runs down the middle of the slot

    def quarter(yc, zc, r, up):
        ring = Part.makeCylinder(r + t / 2, fw, V(-fw / 2, yc, zc), V(1, 0, 0)).cut(
            Part.makeCylinder(r - t / 2, fw, V(-fw / 2, yc, zc), V(1, 0, 0)))
        return ring.common(box(-fw / 2, fw / 2, yc - r - 1, yc, zc if up else zc - r - 1, zc + r + 1 if up else zc))
    zf, rf = z0 + 0.6 + t / 2, 0.8             # front run, as it leaves the panel
    zb, rb = -P['PcbT'] - 0.75, 0.75           # back run, into J3
    strip = box(-fw / 2, fw / 2, yv + rf, y0 + 2.0, zf - t / 2, zf + t / 2)
    down = box(-fw / 2, fw / 2, yv - t / 2, yv + t / 2, zb + rb, zf - rf)
    back = box(-fw / 2, fw / 2, yv + rb, P['FpcBack'], zb - t / 2, zb + t / 2)
    fpc = strip.fuse([quarter(yv + rf, zf - rf, rf, True), down, quarter(yv + rb, zb + rb, rb, False), back])
    return g.cut(active), active, fpc.removeSplitter()


def battery():
    w, L, t = P['BatW'], P['BatL'], P['BatT']
    y0, z1, xc = P['BatY0'], P['BatZ'], P['BatX']
    b = box(xc - w / 2, xc + w / 2, y0, y0 + L, z1 - t, z1)
    return try_fillet(b, [e for e in b.Edges if abs(e.BoundBox.YMax - e.BoundBox.YMin) > 1], (1.0,), 'battery')


def active_y():
    return P['GlassY0'] + P['ActiveBottom'], P['GlassY0'] + P['ActiveBottom'] + P['ActiveL']


# ----------------------------------------------------------------------------- case
def side_cuts():
    """Openings in the rear cover sides: USB-C, PH6, switch window and flange channel."""
    x = P['CaseX']
    w, h = P['UsbWH']
    usb = yz_rect(P['UsbY'], P['UsbZ'], w, h, h / 2 - 1e-3, x - 4, x + 2)
    w, h = P['Ph6WH']
    ph6 = yz_rect(P['Ph6Y'], P['Ph6Z'], w, h, 1.0, -x - 2, -x + 4)
    return [usb, ph6, led_hole()] + slider_cuts()


def led_hole():
    """Pinhole in front of the charge LED: a notch in the top of the rear-cover wall, closed above by the front shell."""
    (lx, ly), (wy, wz) = P['LedXY'], P['LedHole']
    zs = P['SeamZ']
    return box(P['CaseX'] - P['Wall'] - 0.3, P['CaseX'] + 1, ly - wy / 2, ly + wy / 2, zs - wz, zs)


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
    return dict(xi=xi, xf=xf, xw=xw, gz0=gz0, gz1=gz1, fz0=gz0 - m, fz1=fz1, ya=ya, wl=wl, fl=fl, c=c)


def slider_cuts():
    g = slider_geom()
    ya, c = g['ya'], g['c']
    chan = box(g['xi'] - 0.3, P['CaseX'] - P['Wall'] + 0.01, ya - g['fl'] / 2 - c, ya + g['fl'] / 2 + c,
               g['fz0'] - c, g['fz1'] + c)
    win = box(g['xw'] - 0.2, P['CaseX'] + 2, ya - g['wl'] / 2, ya + g['wl'] / 2, g['gz0'] - c, g['gz1'] + c)
    return [chan, win]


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


def emblem():
    """The R+D mark engraved into the bezel top, as the blue inlay that fills it. The mark is the logo's paths above
    the wordmark (SVG y < 560): its dark areas print blue and the letters between them stay black."""
    svg = open(LOGO).read()
    paths = [('st0' in a, svg_polygons(d)) for a, d in re.findall(r'<path([^>]*?)\sd="([^"]+)"', svg, re.S)]
    paths = [(light, ps) for light, ps in paths if max(y for p in ps for _, y in p) < 560]
    us = [u for _, ps in paths for p in ps for u, _ in p]
    vs = [v for _, ps in paths for p in ps for _, v in p]
    (xl, yt, h), t, zt = P['Emblem'], P['EmblemT'], P['TopZ']
    k = h / (max(vs) - min(vs))

    def solid(poly):
        pts = []
        for u, v in poly:
            q = V(xl + (u - min(us)) * k, yt - (v - min(vs)) * k, zt - t)
            if not pts or (q - pts[-1]).Length > 0.01:
                pts.append(q)
        if (pts[0] - pts[-1]).Length < 0.01:
            pts.pop()
        return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, t))
    dark = [solid(p) for light, ps in paths if not light for p in ps]
    light = [solid(p) for is_light, ps in paths if is_light for p in ps]
    return dark[0].fuse(dark[1:]).cut(light).removeSplitter()


def tof_window(z0, z1):
    tx, ty = P['TofXY']
    (L, W), g = P['TofWin'], math.tan(math.radians(P['TofWinTaper']))
    za, zb = z0 - 0.3, z1 + 0.3
    grow = lambda z: (z - z0) * g
    pill = lambda z: rounded_rect(tx - L / 2 - grow(z), ty - W / 2 - grow(z), tx + L / 2 + grow(z),
                                  ty + W / 2 + grow(z), W / 2 + grow(z), z).OuterWire
    return Part.makeLoft([pill(za), pill(zb)], True)


def tof_cones(height=4.0):
    """The ToF emitter and receiver fields, as cones from the sensor top, for the clearance check."""
    tx, ty = P['TofXY']
    a, r = P['TofApert'], 0.3
    z = P['TofBody'][2]
    t = math.tan(math.radians(P['TofCone']))
    return [Part.makeCone(r, r + height * t, height, V(tx + dx, ty, z)) for dx in (-a, a)]


def front_shell():
    x, y0, y1 = P['CaseX'], P['CaseY0'], P['CaseY1']
    zt, zs, w = P['TopZ'], P['SeamZ'], P['Wall']
    s = case_outline(zs, zt)
    s = try_fillet(s, edges_at_z(s, zt), (P['TopFillet'], 0.8), 'front shell top edge')
    # hollow: everything inside the walls below the plate
    plate_bottom = zt - 1.0
    s = s.cut(rrect_prism(-x + w, y0 + w, x - w, y1 - w, P['CaseR'] - w, zs - 1, plate_bottom))
    # window over the active area, chamfered on the outside
    ay0, ay1 = active_y()
    m = P['WindowMargin']
    wx, wy0, wy1 = P['ActiveW'] / 2 + m, ay0 - m, ay1 + m
    s = s.cut(box(-wx, wx, wy0, wy1, plate_bottom - 1, zt + 1))
    c = P['WindowChamfer']
    s = s.cut(prism_yz([(wy0 - c, zt + 0.01), (wy0 + 0.01, zt - c), (wy0 + 0.01, zt + 0.01)], -wx - 1, wx + 1))
    s = s.cut(prism_yz([(wy1 + c, zt + 0.01), (wy1 - 0.01, zt - c), (wy1 - 0.01, zt + 0.01)], -wx - 1, wx + 1))
    s = s.cut(prism_xz([(-wx - c, zt + 0.01), (-wx + 0.01, zt - c), (-wx + 0.01, zt + 0.01)], wy0 - 1, wy1 + 1))
    s = s.cut(prism_xz([(wx + c, zt + 0.01), (wx - 0.01, zt - c), (wx - 0.01, zt + 0.01)], wy0 - 1, wy1 + 1))
    # rims the PCB rests on, beside the glass along the long sides, and bosses at the screw holes
    adds = []
    rw = P['RimW']
    for sx in (-1, 1):
        xa, xb = sorted((sx * (x - w + 0.01), sx * (x - w - rw)))
        adds.append(box(xa, xb, P['PcbY0'], P['PcbY0'] + P['PcbL'], 0.0, plate_bottom + 0.01))
    for hx, hy in P['Holes']:
        adds.append(cyl(P['BossD'], hx, hy, 0.0, plate_bottom + 0.01))
    s = s.fuse(adds).removeSplitter()
    for hx, hy in P['Holes']:
        s = s.cut(cyl(P['PilotD'], hx, hy, -1.0, P['PilotDepth']))
    # ToF window: a pill slot whose walls open outward, wide enough that the bezel never clips the field
    s = s.cut(tof_window(plate_bottom, zt))
    s = s.cut(emblem())
    # lip joint: the rear cover's lip rises inside the front shell wall along the long sides
    lt, lh, lc = P['LipT'], P['LipH'], P['LipClear']
    for sx in (-1, 1):
        xa, xb = sorted((sx * (x - w - 0.01), sx * (x - w + lt + lc)))
        s = s.cut(box(xa, xb, P['CaseR'], y1 - P['CaseR'], zs - 1, zs + lh + lc))
    return s.removeSplitter()


def rear_cover():
    x, y0, y1 = P['CaseX'], P['CaseY0'], P['CaseY1']
    zs, zr, w, fl = P['SeamZ'], P['RearZ'], P['Wall'], P['Floor']
    s = case_outline(zr, zs)
    s = try_chamfer(s, edges_at_z(s, zr), P['BottomChamfer'], 'rear cover bottom')
    s = s.cut(rrect_prism(-x + w, y0 + w, x - w, y1 - w, P['CaseR'] - w, zr + fl, zs + 1))
    # lip along the long sides
    lt, lh = P['LipT'], P['LipH']
    lips = []
    for sx in (-1, 1):
        xa, xb = sorted((sx * (x - w), sx * (x - w + lt)))
        lips.append(box(xa, xb, P['CaseR'] + 0.3, y1 - P['CaseR'] - 0.3, zs - 0.01, zs + lh))
    # screw posts up to the PCB back
    posts = [cyl(P['BossD'], hx, hy, zr + fl - 0.01, zs) for hx, hy in P['Screws']]
    # ribs beside the battery
    bw, by0, bl, bx = P['BatW'], P['BatY0'], P['BatL'], P['BatX']
    ribs = [box(bx + sx * (bw / 2 + 0.3), bx + sx * (bw / 2 + 1.3), by0 - 0.3, by0 + bl + 0.3, zr + fl - 0.01,
                zr + fl + 2.0) for sx in (-1, 1)]
    hx, hy, _, tube_top = pin_geom()
    tube = cyl(P['PinTubeOD'], hx, hy, zr + fl - 0.01, tube_top)
    s = s.fuse(lips + posts + ribs + [tube] + chambers()).removeSplitter()
    s = s.cut(keyhole_cuts()).removeSplitter()
    # BOOT pin hole through the back and up the tube, with a lead-in, and the white icon round it
    s = s.cut(cyl(P['PinBoreD'], hx, hy, zr - 1, tube_top + 1))
    rk, rb = P['PinCskD'] / 2, P['PinBoreD'] / 2
    s = s.cut(Part.makeCone(rk + 0.3, rb, rk - rb + 0.3, V(hx, hy, zr - 0.3)))
    s = s.cut(reset_icon())
    # screw holes with countersinks on the outside
    for hx, hy in P['Screws']:
        s = s.cut(cyl(P['ScrewClearD'], hx, hy, zr - 1, zs + 1))
        rk, rc = P['CskD'] / 2, P['ScrewClearD'] / 2
        h = (rk - rc) / math.tan(math.radians(41))
        s = s.cut(Part.makeCone(rk + 0.5 * math.tan(math.radians(41)), rc, h + 0.5, V(hx, hy, zr - 0.5)))
    s = s.cut(side_cuts()).removeSplitter()
    return s


def screw(hx, hy, zr=None, length=16.0):
    zr = P['RearZ'] if zr is None else zr
    dk, d = P['CskD'] - 0.2, 2.0
    k = (dk - d) / 2 / math.tan(math.radians(41))
    head = Part.makeCone(dk / 2, d / 2, k, V(hx, hy, zr))
    shank = cyl(d, hx, hy, zr + k - 0.01, zr + length - 0.5)
    tip = Part.makeCone(d / 2, 0.3, 0.5, V(hx, hy, zr + length - 0.5))
    s = head.fuse([shank, tip])
    rec = cyl(1.6, hx, hy, zr - 0.1, zr + 0.8).fuse(
        [cyl(0.6, hx + 0.85 * math.cos(math.pi * i / 3), hy + 0.85 * math.sin(math.pi * i / 3), zr - 0.1, zr + 0.8)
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


def stadium(key, r, z0, z1):
    """What a disc of radius r sweeps sliding from a keyhole's entry to its click, from z0 to z1."""
    (cx, cy), (ex, ey), _ = cup_keys()[key]
    return cyl(2 * r, cx, cy, z0, z1).fuse([cyl(2 * r, ex, ey, z0, z1),
                                           box(min(cx, ex), max(cx, ex), cy - r, cy + r, z0, z1)])


def inner_plan(z0, z1):
    x, y0, y1, w = P['CaseX'], P['CaseY0'], P['CaseY1'], P['Wall']
    return rrect_prism(-x + w, y0 + w, x - w, y1 - w, P['CaseR'] - w, z0, z1)


def chambers():
    """A block over each keyhole from the floor up to the roof: it holds the land, the walls round the head's path
    and the roof, and it merges into the case walls where it meets them."""
    r = P['KeyEntryD'] / 2 + P['ChamberWall']
    zr = P['RearZ']
    return [stadium(k, r, zr + P['Floor'] - 0.01, roof_top()).common(inner_plan(zr, 0)) for k in cup_keys()]


def keyhole_cuts():
    """Entry hole for the head, slot for the groove that narrows to a mouth and opens into the click pocket, and over
    the land the chamber the head slides along."""
    zr, zl, zc = P['RearZ'], land_top(), ceiling()
    re, w = P['KeyEntryD'] / 2, P['KeySlotW'] / 2
    dp, mouth, lead = P['KeySnap']
    m = mouth / 2
    ym = math.sqrt((dp / 2) ** 2 - m ** 2)        # the mouth's offset from the pocket centre
    yl = ym + lead
    sl = P['CupSlide']
    cuts = []
    for key, ((cx, cy), (ex, ey), d) in cup_keys().items():
        # (along, across) from the click, along running from the entry to the click
        pts = [(-sl, -w), (-sl, w), (-yl, w), (-ym, m), (0, m), (0, -m), (-ym, -m), (-yl, -w)]
        slot = prism([(cx + d * a, cy + b) for a, b in pts], zr - 1, zl + 0.5)
        cuts += [cyl(2 * re, ex, ey, zr - 1, zc), cyl(dp, cx, cy, zr - 1, zl + 0.5), slot, stadium(key, re, zl, zc)]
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


def main():
    os.makedirs(PARTS, exist_ok=True)
    os.makedirs(BUILD, exist_ok=True)
    pcb, models = load_board()
    proxies = board_proxies()
    g, active, fpc = glass()
    bat = battery()
    front = front_shell()
    rear = rear_cover()
    icon = reset_icon()
    badge = emblem()
    slider = build_slider()
    screws = [screw(hx, hy) for hx, hy in P['Screws']]
    cupd = cups()

    for label, s in [('front shell', front), ('emblem', badge), ('rear cover', rear), ('rear icon', icon),
                     ('switch cover', slider)]:
        check(label, s)
    print('CHECK case %.1f x %.1f x %.1f mm' % (2 * P['CaseX'], P['CaseY1'] - P['CaseY0'], P['TopZ'] - P['RearZ']))
    pcb_all = pcb.fuse([models] + list(proxies.values()))
    for label, s in [('front shell', front), ('rear cover', rear), ('switch cover', slider)]:
        print('CHECK %s vs board and parts: overlap %.3f mm3' % (label, overlap(s, pcb_all)))
        print('CHECK %s vs glass: overlap %.3f mm3, vs battery %.3f' % (label, overlap(s, g), overlap(s, bat)))
    print('CHECK battery vs board and parts: overlap %.3f mm3, gap %.2f' % (overlap(bat, pcb_all),
                                                                         bat.distToShape(pcb_all)[0]))
    print('CHECK front shell vs rear cover: overlap %.3f mm3' % overlap(front, rear))
    print('CHECK roofs to the board parts above them: %.2f mm' % Part.makeCompound(chambers()).distToShape(pcb_all)[0])
    cones = Part.makeCompound(tof_cones())
    print('CHECK ToF field (%.0f deg half-angle) vs front shell %.3f, glass %.3f mm3' % (
        P['TofCone'], overlap(cones, front), overlap(cones, g)))
    print('CHECK rear icon vs rear cover: overlap %.3f mm3, flush %s' % (
        overlap(icon, rear), abs(icon.BoundBox.ZMin - rear.BoundBox.ZMin) < 1e-6))
    print('CHECK emblem vs front shell: overlap %.3f mm3, flush %s, %.2f mm from the screw pilots' % (
        overlap(badge, front), abs(badge.BoundBox.ZMax - P['TopZ']) < 1e-6,
        badge.distToShape(Part.makeCompound([cyl(P['PilotD'], hx, hy, -1.0, P['PilotDepth'])
                                             for hx, hy in P['Holes']]))[0]))
    (lx, ly), (ll, ld, lh) = P['LedXY'], P['LedBody']
    ray = box(lx, P['CaseX'] + 1, ly - 0.3, ly + 0.3, P['SeamZ'] - lh + 0.2, P['SeamZ'] - 0.2)
    print('CHECK LED pinhole: a 0.6 ray from the lens to the outside meets %.3f mm3 of the case' % (
        overlap(ray, Part.makeCompound([front, rear]))))
    sx0, sy0, sx1, sy1 = P['FpcSlot']
    slot = box(sx0, sx1, sy0, sy1, -P['PcbT'], 0.0)
    print('CHECK FPC: %.3f mm3 in the board outside the slot, %.2f mm from the slot walls, %.3f mm3 into parts' % (
        overlap(fpc, pcb), fpc.common(slot).distToShape(pcb)[0] if overlap(fpc, slot) > 0 else -1,
        overlap(fpc, models.fuse(list(proxies.values())))))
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

    def add(group, name, label, shape):
        if group not in groups:
            groups[group] = doc.addObject('App::Part', group)
            groups[group].Label = group
        o = doc.addObject('Part::Feature', name)
        o.Label = label
        o.Shape = shape
        groups[group].addObject(o)
        return o

    add('Board', 'Pcb', 'PCB (KiCad export)', pcb)
    add('Board', 'Components', 'Components (KiCad models)', models)
    for name, s in proxies.items():
        add('Board', 'Proxy_' + name.split()[0], name + ' (proxy)', s)
    add('Screen', 'Glass', 'Touch panel glass', g)
    add('Screen', 'Active', 'Active area', active)
    add('Screen', 'Fpc', 'Screen FPC', fpc)
    add('Battery', 'Battery', 'LiPo %dx%dx%d' % (P['BatT'], P['BatW'], P['BatL']), bat)
    add('Case', 'FrontShell', 'Front shell - print black', front)
    add('Case', 'Emblem', 'Front shell R+D emblem - print blue', badge)
    add('Case', 'RearCover', 'Rear cover - print black', rear)
    add('Case', 'RearIcon', 'Rear cover BOOT icon - print white', icon)
    add('Case', 'SwitchCover', 'Switch cover - print blue', slider)
    for i, s in enumerate(screws, 1):
        add('Case', 'Screw%d' % i, 'M2 x 16 flat head self-tapping %d' % i, s)
    for k, cup in cupd.items():
        add('Cups', 'Cup' + k, 'Suction cup %s, %s (proxy)' % ({'L': 'lower', 'U': 'upper'}[k], P['Cup']), cup)
    sheet = doc.addObject('Spreadsheet::Sheet', 'Parameters')
    sheet.set('A1', 'Parameter'); sheet.set('B1', 'Value'); sheet.set('C1', 'Basis')
    for i, (k, (v, note)) in enumerate(PARAMS.items(), 2):
        sheet.set('A%d' % i, k); sheet.set('B%d' % i, str(v)); sheet.set('C%d' % i, note)
    doc.recompute()
    doc.saveAs(os.path.join(HERE, 'DTT-v2.FCStd'))
    Part.makeCompound([pcb, models, g, active, fpc, bat, front, badge, rear, icon, slider] + screws
                      + list(cupd.values()) + list(proxies.values())).exportStep(os.path.join(HERE, 'DTT-v2.step'))
    for name, s in [('Front-Shell-Black', front), ('Front-Shell-Blue', badge), ('Rear-Cover-Black', rear), ('Rear-Cover-White', icon),
                    ('Switch-Cover-Blue', slider)]:
        s.exportStep(os.path.join(PARTS, name + '.step'))
        mesh(s, os.path.join(PARTS, name + '.stl'), 0.02)
    # render meshes
    vis = {'pcb': (pcb, PCB), 'models': (models, METAL), 'glass': (g, GLASS), 'active': (active, SCREEN),
           'fpc': (fpc, (0.85, 0.6, 0.2)), 'battery': (bat, BATTERY), 'front': (front, BLACK), 'front_emblem': (badge, BLUE),
           'rear': (rear, BLACK),
           'rear_icon': (icon, WHITE), 'slider': (slider, BLUE),
           'screws': (Part.makeCompound(screws), (0.55, 0.55, 0.58)),
           'cups': (Part.makeCompound(list(cupd.values())), CUP),
           'proxies': (Part.makeCompound(list(proxies.values())), (0.35, 0.35, 0.38))}
    for name, (s, col) in vis.items():
        mesh(s, os.path.join(BUILD, name + '.stl'), 0.05)
    # sections for the renders: the half x <= 0, the half y >= the switch actuator, through the BOOT hole, and
    # through the lower keyhole's click
    secs = {'secx': box(-FAR, 0.0, -FAR, FAR, -FAR, FAR), 'secy': box(-FAR, FAR, P['ActY'], FAR, -FAR, FAR),
            'secp': box(-FAR, FAR, P['Sw2XY'][1], FAR, -FAR, FAR),
            'seck': box(-FAR, FAR, P['CupClick'][0][1], FAR, -FAR, FAR)}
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
