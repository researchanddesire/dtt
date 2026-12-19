"""Drawing of the DTT v2 bought window and adhesive parts, for vendors: parts/ToF-Window-and-Tapes.pdf.

    python3 draw_dtt_v2_parts.py        # needs Chrome or Chromium (set CHROME to its path if it is not found)

Sheet 1: the ToF window with its adhesive ring. Sheet 2: the screen adhesive frame. Every size comes from PARAMS in
build_dtt_v2_assembly.py, so the drawing follows the model.
"""
import ast
import base64
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'parts', 'ToF-Window-and-Tapes.pdf')
REV, DATE = 'A', '2026-12-04'
TAPE = '3M 93010LE or equal'          # 0.10 mm, clear PET carrier, 300LSE acrylic adhesive, water resistant


def params():
    tree = ast.parse(open(os.path.join(HERE, 'build_dtt_v2_assembly.py')).read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'PARAMS':
            return {k: v for k, (v, _) in ast.literal_eval(node.value).items()}
    raise SystemExit('PARAMS not found')


P = params()


def f(v):
    return '%.2f' % v


def png(name):
    with open(os.path.join(HERE, 'images', name), 'rb') as fh:
        return 'data:image/png;base64,' + base64.b64encode(fh.read()).decode()


# ----------------------------------------------------------------------------- SVG pieces (paper mm, y down)
def line(x0, y0, x1, y1, cls='thin'):
    return '<line class="%s" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>' % (cls, x0, y0, x1, y1)


def text(x, y, s, anchor='middle', rot=0, cls='dim'):
    t = ' transform="rotate(%d %.2f %.2f)"' % (rot, x, y) if rot else ''
    return '<text class="%s" x="%.2f" y="%.2f" text-anchor="%s"%s>%s</text>' % (cls, x, y, anchor, t, s)


def dim_h(x0, x1, y_feat, y_dim, label):
    """Horizontal size between x0 and x1, measured from features at y_feat, its line at y_dim."""
    s = 1 if y_dim > y_feat else -1
    out = [line(x0, y_feat + s * 1.0, x0, y_dim + s * 1.5), line(x1, y_feat + s * 1.0, x1, y_dim + s * 1.5)]
    if abs(x1 - x0) > 12:
        out.append('<line class="dimline" marker-start="url(#a)" marker-end="url(#a)" x1="%.2f" y1="%.2f" '
                   'x2="%.2f" y2="%.2f"/>' % (x0, y_dim, x1, y_dim))
        out.append(text((x0 + x1) / 2, y_dim - 1.2, label))
    else:                                            # small: arrows from outside, text beside
        out.append('<line class="dimline" marker-end="url(#a)" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>'
                   % (x0 - 7, y_dim, x0, y_dim))
        out.append('<line class="dimline" marker-end="url(#a)" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>'
                   % (x1 + 7, y_dim, x1, y_dim))
        out.append(text(x1 + 8, y_dim + 1.2, label, 'start'))
    return '\n'.join(out)


def dim_v(y0, y1, x_feat, x_dim, label, side_text='left'):
    """Vertical size between y0 and y1, measured from features at x_feat, its line at x_dim."""
    s = 1 if x_dim > x_feat else -1
    out = [line(x_feat + s * 1.0, y0, x_dim + s * 1.5, y0), line(x_feat + s * 1.0, y1, x_dim + s * 1.5, y1)]
    if abs(y1 - y0) > 12:
        out.append('<line class="dimline" marker-start="url(#a)" marker-end="url(#a)" x1="%.2f" y1="%.2f" '
                   'x2="%.2f" y2="%.2f"/>' % (x_dim, y0, x_dim, y1))
        out.append(text(x_dim - 1.2, (y0 + y1) / 2, label, rot=-90))
    else:
        lo, hi = min(y0, y1), max(y0, y1)
        out.append('<line class="dimline" marker-end="url(#a)" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>'
                   % (x_dim, lo - 7, x_dim, lo))
        out.append('<line class="dimline" marker-end="url(#a)" x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f"/>'
                   % (x_dim, hi + 7, x_dim, hi))
        tx = x_dim + 2 if side_text == 'right' else x_dim - 2
        out.append(text(tx, (lo + hi) / 2 + 1.2, label, 'start' if side_text == 'right' else 'end'))
    return '\n'.join(out)


def leader(x0, y0, x1, y1, label, anchor='start'):
    dx = 1.5 if anchor == 'start' else -1.5
    return '\n'.join(['<polyline class="dimline" marker-start="url(#a)" points="%.2f,%.2f %.2f,%.2f %.2f,%.2f"/>'
                      % (x0, y0, x1, y1, x1 + 3 * (1 if anchor == 'start' else -1), y1),
                      text(x1 + 3 * (1 if anchor == 'start' else -1) + dx, y1 + 1.2, label, anchor)])


def centre_lines(cx, cy, hx, hy):
    return line(cx - hx, cy, cx + hx, cy, 'centre') + line(cx, cy - hy, cx, cy + hy, 'centre')


def rrect(x, y, w, h, r, cls):
    return '<rect class="%s" x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f"/>' % (cls, x, y, w, h, r)


DEFS = '''<defs>
<marker id="a" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="3.2" markerHeight="3.2" markerUnits="userSpaceOnUse"
 orient="auto-start-reverse"><path d="M0,1.5 L10,5 L0,8.5 z" fill="#111"/></marker>
<pattern id="hatch" width="1.6" height="1.6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
<rect width="1.6" height="1.6" fill="#f7d3e5"/><line x1="0" y1="0" x2="0" y2="1.6" stroke="#c2185b" stroke-width="0.25"/>
</pattern></defs>'''

STYLE = '''
@page { size: 297mm 210mm; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: "DejaVu Sans", "Liberation Sans", Arial, sans-serif; color: #111; }
.sheet { position: relative; width: 297mm; height: 210mm; overflow: hidden; page-break-after: always; }
.sheet:last-child { page-break-after: auto; }
svg.draw { position: absolute; left: 0; top: 0; width: 297mm; height: 210mm; }
.thin { stroke: #111; stroke-width: 0.18; }
.dimline { stroke: #111; stroke-width: 0.18; fill: none; }
.centre { stroke: #555; stroke-width: 0.15; stroke-dasharray: 4 1 0.6 1; }
.outline { stroke: #111; stroke-width: 0.45; fill: none; }
.part { stroke: #111; stroke-width: 0.45; fill: #ffffff; }
.tape { stroke: #111; stroke-width: 0.35; fill: url(#hatch); }
.pmma { stroke: #111; stroke-width: 0.45; fill: #dff1fa; }
.clear { stroke: #111; stroke-width: 0.35; fill: #ffffff; }
.frame { stroke: #111; stroke-width: 0.6; fill: none; }
text { font-size: 3.2px; }
.dim { font-size: 3.2px; }
.label { font-size: 3.6px; font-weight: bold; }
.small { font-size: 2.8px; fill: #333; }
.notes { position: absolute; font-size: 9.2pt; line-height: 1.35; }
.notes h3 { font-size: 10pt; margin: 0 0 1.5mm 0; }
.notes ol { margin: 0; padding-left: 5mm; }
.notes li { margin-bottom: 1.2mm; }
.tb { position: absolute; right: 10mm; bottom: 10mm; width: 112mm; border-collapse: collapse; font-size: 8.5pt; }
.tb td { border: 0.35mm solid #111; padding: 1mm 1.6mm; vertical-align: top; }
.tb .k { font-size: 6.5pt; color: #555; display: block; }
.tb .title { font-size: 12pt; font-weight: bold; }
.pic { position: absolute; }
.pic img { width: 100%; }
.pic div { font-size: 7.5pt; color: #555; text-align: center; }
'''


def title_block(title, part_file, scale, sheet):
    return '''<table class="tb">
<tr><td colspan="3"><span class="k">Company</span>R+D Labs Inc.</td><td colspan="2"><span class="k">Product</span>DTT v2</td></tr>
<tr><td colspan="5"><span class="k">Title</span><span class="title">%s</span></td></tr>
<tr><td colspan="5"><span class="k">3D file (same size, mm)</span>%s</td></tr>
<tr><td><span class="k">Units</span>mm</td><td><span class="k">Scale</span>%s</td><td><span class="k">Rev</span>%s</td>
<td><span class="k">Date</span>%s</td><td><span class="k">Sheet</span>%s</td></tr>
</table>''' % (title, part_file, scale, REV, DATE, sheet)


# ----------------------------------------------------------------------------- sheet 1: ToF window and ring
def sheet_window():
    L, W, T = P['TofCover']
    hl, hw = P['TofTapeHole']
    tt = P['TofCoverTape']
    r = 0.6                                           # window corners, as tof_cover() in the build
    S, cx, cy = 10.0, 82.0, 68.0
    X = lambda u: cx + u * S
    Y = lambda v: cy - v * S
    g = [DEFS, '<rect class="frame" x="10" y="10" width="277" height="190"/>']
    # top view: the window under its adhesive ring
    g.append(rrect(X(-L / 2), Y(W / 2), L * S, W * S, r * S, 'tape'))
    g.append(rrect(X(-hl / 2), Y(hw / 2), hl * S, hw * S, hw / 2 * S, 'clear'))
    g.append(centre_lines(cx, cy, L / 2 * S + 7, W / 2 * S + 7))
    g.append(dim_h(X(-L / 2), X(L / 2), Y(-W / 2), Y(-W / 2) + 12, f(L)))
    g.append(dim_v(Y(W / 2), Y(-W / 2), X(L / 2), X(L / 2) + 13, f(W)))
    g.append(dim_h(X(-hl / 2), X(hl / 2), cy, Y(W / 2) - 11, f(hl)))
    g.append(dim_v(Y(hw / 2), Y(-hw / 2), X(-(hl / 2 - hw / 2)), X(-L / 2) - 12, f(hw)))
    k = 0.7071
    g.append(leader(X(-(L / 2 - r) - r * k), Y(-(W / 2 - r) - r * k), X(-L / 2) - 10, Y(-W / 2) + 15,
                    'R%s (4x)' % f(r), 'end'))
    g.append(leader(X(hl / 2 - hw / 2 + hw / 2 * k), Y(hw / 2 * k), X(L / 2) + 4, Y(W / 2) - 15,
                    'Full round R%s (2x)' % f(hw / 2)))
    g.append(text(cx, Y(-W / 2) + 22, 'TOP VIEW, adhesive face up (10:1)', cls='label'))
    # legend
    lx, ly = 22, 117
    g.append('<rect class="tape" x="%.1f" y="%.1f" width="8" height="4"/>' % (lx, ly))
    g.append(text(lx + 10, ly + 3.2, 'Adhesive ring, %s thick, on the window' % f(tt), 'start'))
    g.append('<rect class="clear" x="%.1f" y="%.1f" width="8" height="4"/>' % (lx + 82, ly))
    g.append(text(lx + 92, ly + 3.2, 'Clear area (no adhesive)', 'start'))
    # side view: section through the middle, along the long side
    sy = 150.0
    g.append(rrect(X(-L / 2), sy, L * S, T * S, 0, 'pmma'))
    for u0, u1 in ((-L / 2, -hl / 2), (hl / 2, L / 2)):
        g.append(rrect(X(u0), sy - tt * S, (u1 - u0) * S, tt * S, 0, 'tape'))
    g.append(dim_v(sy, sy + T * S, X(L / 2), X(L / 2) + 13, f(T), 'right'))
    g.append(dim_v(sy - tt * S, sy, X(-L / 2), X(-L / 2) - 10, f(tt), 'left'))
    g.append(dim_h(X(-L / 2), X(-hl / 2), sy - tt * S, sy - 12, f((L - hl) / 2)))
    g.append(text(X(0), sy + T * S / 2 + 1.2, 'PMMA', cls='small'))
    g.append(text(X(0), sy - tt * S - 2.0, 'Adhesive face: bonds to the case', cls='small'))
    g.append(text(X(0), sy + T * S + 4.5, 'Other face: over the sensor', cls='small'))
    g.append(text(cx, sy + T * S + 14, 'SIDE VIEW, section through the middle (10:1)', cls='label'))
    svg = '<svg class="draw" viewBox="0 0 297 210" xmlns="http://www.w3.org/2000/svg">%s</svg>' % '\n'.join(g)
    notes = '''<div class="notes" style="left:170mm; top:14mm; width:113mm;">
<h3>Notes</h3><ol>
<li><b>Window:</b> clear cast PMMA (acrylic), %s &plusmn; 0.05 thick. At 940 nm: transmission 87%% or more, haze 1%% or less.</li>
<li><b>Adhesive:</b> %s mm double-sided acrylic tape, clear and waterproof, %s. On one face only, with its liner. Its opening is clear: no adhesive there.</li>
<li>Protective film on the other face.</li>
<li>Outline &plusmn; 0.05. Opening &plusmn; 0.10, centred on the outline.</li>
<li>Clean cut edges: no cracks, chips or burrs.</li>
<li>Inside the opening, both faces: no scratches, marks, dust or bubbles.</li>
<li>Pack flat, so nothing touches the clear area.</li>
<li>Use: bonded inside a plastic case, 0.3 mm over a VL53L4CD distance sensor.</li>
</ol></div>''' % (f(T), f(tt), TAPE)
    pic = '''<div class="pic" style="left:192mm; top:104mm; width:70mm;"><img src="%s"><div>3D view, not to scale (adhesive shown pink)</div></div>''' % png('Part-ToF-Window.png')
    return '<div class="sheet">%s%s%s%s</div>' % (svg, notes, pic, title_block(
        'ToF window with adhesive ring', 'ToF-Window.step (two bodies: window and adhesive ring)', '10:1', '1 of 2'))


# ----------------------------------------------------------------------------- sheet 2: screen adhesive frame
def sheet_frame():
    gw, gl, gy0 = P['GlassW'], P['GlassL'], P['GlassY0']
    inset, over = P['ScreenTape']
    m = P['WindowMargin'] + over
    ay0 = gy0 + P['ActiveBottom']
    ay1 = ay0 + P['ActiveL']
    ow, ol = gw - 2 * inset, gl - 2 * inset                 # outside
    hw = P['ActiveW'] + 2 * m                               # opening
    hb = ay0 - m - (gy0 + inset)                            # bottom band
    ht = (gy0 + gl - inset) - (ay1 + m)                     # top band
    hh = ol - hb - ht
    side = (ow - hw) / 2
    tt = P['TofCoverTape']
    r = 0.5
    S, cx, cy = 2.0, 82.0, 96.0
    X = lambda u: cx + u * S
    Y = lambda v: cy - (v - ol / 2) * S                     # v from the frame's bottom edge
    g = [DEFS, '<rect class="frame" x="10" y="10" width="277" height="190"/>']
    g.append(rrect(X(-ow / 2), Y(ol), ow * S, ol * S, r * S, 'tape'))
    g.append(rrect(X(-hw / 2), Y(hb + hh), hw * S, hh * S, r * S, 'clear'))
    g.append(centre_lines(cx, cy, ow / 2 * S + 7, ol / 2 * S + 3))
    # sizes: overall left and below, chains right and above
    g.append(dim_v(Y(ol), Y(0), X(-ow / 2), X(-ow / 2) - 12, f(ol)))
    g.append(dim_h(X(-ow / 2), X(ow / 2), Y(0), Y(0) + 18, f(ow)))
    g.append(dim_h(X(-hw / 2), X(hw / 2), Y(hb + hh), Y(ol) - 9, f(hw)))
    rx = X(ow / 2) + 12
    g.append(dim_v(Y(hb), Y(0), X(ow / 2), rx, f(hb), 'right'))
    g.append(dim_v(Y(hb + hh), Y(hb), X(hw / 2), rx, f(hh)))
    g.append(dim_v(Y(ol), Y(hb + hh), X(ow / 2), rx, f(ht), 'right'))
    g.append(dim_h(X(-ow / 2), X(-hw / 2), Y(0), Y(0) + 9, f(side) + ' (2x)'))
    g.append(leader(X(-(ow / 2 - r) - r * 0.7071), Y(ol - r + r * 0.7071), X(-ow / 2) - 8, Y(ol) - 9,
                    'R%s (8x)' % f(r), 'end'))
    g.append(text(cx, Y(0) + 4.2, 'BOTTOM: the FPC end of the panel', cls='small'))
    g.append(text(cx, Y(0) + 27, 'TOP VIEW (2:1), %s thick, corners inside and out R%s' % (f(tt), f(r)),
                  cls='label'))
    svg = '<svg class="draw" viewBox="0 0 297 210" xmlns="http://www.w3.org/2000/svg">%s</svg>' % '\n'.join(g)
    notes = '''<div class="notes" style="left:170mm; top:14mm; width:113mm;">
<h3>Notes</h3><ol>
<li><b>Adhesive:</b> %s mm double-sided acrylic tape, black or clear, waterproof, %s. Liners on both faces.</li>
<li>Outline and opening &plusmn; 0.10.</li>
<li><b>Preliminary:</b> the outside follows the panel's cover glass (%.1f x %.1f assumed, %s inside its edge). Confirm on a panel sample before cutting.</li>
<li>Use: bonds a 2.0 in touch panel's cover glass to the case bezel. The opening is outside the screen's view area.</li>
</ol></div>''' % (f(tt), TAPE, gw, gl, f(inset))
    pic = '''<div class="pic" style="left:200mm; top:84mm; width:54mm;"><img src="%s"><div>3D view on the panel, not to scale (adhesive shown pink)</div></div>''' % png('Part-Screen-Tape.png')
    return '<div class="sheet">%s%s%s%s</div>' % (svg, notes, pic, title_block(
        'Screen adhesive frame', 'Screen-Adhesive.step', '2:1', '2 of 2'))


def chrome():
    for c in [os.environ.get('CHROME'), 'google-chrome', 'chromium', 'chromium-browser', 'chrome']:
        if c and shutil.which(c):
            return shutil.which(c)
    raise SystemExit('Chrome or Chromium not found; set CHROME')


def main():
    html = '<!doctype html><html><head><meta charset="utf-8"><title>DTT v2 ToF window and tapes, rev %s</title>' \
           '<style>%s</style></head><body>%s%s</body></html>' % (REV, STYLE, sheet_window(), sheet_frame())
    os.makedirs(os.path.join(HERE, 'build'), exist_ok=True)
    page = os.path.join(HERE, 'build', 'drawing.html')
    open(page, 'w').write(html)
    subprocess.check_call([chrome(), '--headless=new', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer',
                           '--print-to-pdf=' + OUT, 'file://' + page], stderr=subprocess.DEVNULL)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
