"""Render the DTT v2 assembly images from the build/ meshes (run build_dtt_v2_assembly.py first).

    python3 render_dtt_v2.py            # writes images/*.png

Device coordinates: X across the board, Y up the board, Z toward the user (0 at the PCB front face).
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, 'build')
IMAGES = os.path.join(HERE, 'images')
COL = json.load(open(os.path.join(BUILD, 'colours.json')))

CASE = ['front', 'sticker', 'sticker_mark', 'btn_sticker', 'btn_sticker_mark', 'tof_window', 'tof_tape', 'screen_tape', 'rear', 'slider']
INSIDE = ['pcb', 'models', 'glass', 'lcd', 'active', 'fpc', 'foam', 'battery', 'screws']
UP_Y = [0, 1, 0]
# the ToF window and its adhesive in light colours for the close-ups (dark glass in the others)
GREY = [0.55, 0.56, 0.58]          # the black shell in grey where black hides its shape
SEAL = {'tof_window': [0.45, 0.82, 0.95], 'tof_tape': [0.92, 0.30, 0.62], 'screen_tape': [0.92, 0.30, 0.62]}


def part(name, prefix='', offset=(0, 0, 0), alpha=1.0, color=None):
    path = os.path.join(BUILD, prefix + name + '.stl')
    if not os.path.exists(path):
        return None
    return {'stl': path, 'color': color or COL[name], 'alpha': alpha, 'offset': list(offset)}


def scene(out, names, cam, size=(1200, 950), prefix='', offsets=None, alphas=None, colors=None):
    offsets, alphas, colors = offsets or {}, alphas or {}, colors or {}
    parts = [part(n, prefix, offsets.get(n, (0, 0, 0)), alphas.get(n, 1.0), colors.get(n)) for n in names]
    return {'out': os.path.join(IMAGES, out), 'size': list(size), 'camera': cam, 'background': [1, 1, 1],
            'parts': [p for p in parts if p]}


def main():
    os.makedirs(IMAGES, exist_ok=True)
    front34 = {'dir': [-0.55, -0.5, -1.0], 'up': UP_Y}
    rear34 = {'dir': [-0.6, -0.5, 1.0], 'up': UP_Y}          # camera on the USB-C side, behind
    rear34_l = {'dir': [0.6, -0.5, 1.0], 'up': UP_Y}         # camera on the PH6 side, behind
    scenes = [
        scene('DTT-v2-Hero.png', CASE + ['glass', 'active', 'cups'], front34, (1400, 1100)),
        scene('DTT-v2-Front.png', CASE + ['glass', 'active'], front34),
        scene('DTT-v2-Rear.png', CASE + INSIDE, rear34),
        scene('DTT-v2-Rear-Cups.png', CASE + INSIDE + ['cups'], rear34),
        scene('DTT-v2-Back.png', CASE + INSIDE, {'dir': [0.3, 0.45, 1.0], 'up': UP_Y}, (900, 1200)),
        scene('DTT-v2-Side-PH6.png', CASE + INSIDE, rear34_l),
        scene('DTT-v2-Side-Cups.png', CASE + ['glass', 'active', 'cups'], {'dir': [-1.0, -0.35, -0.45], 'up': UP_Y}),
        scene('DTT-v2-Exploded.png', CASE + INSIDE, {'dir': [-1.0, -0.45, -0.75], 'up': UP_Y}, (1400, 1200),
              offsets={'front': (0, 0, 26), 'sticker': (0, 0, 32), 'sticker_mark': (0, 0, 32), 'btn_sticker': (0, 0, 32), 'btn_sticker_mark': (0, 0, 32), 'tof_window': (0, 0, 20), 'tof_tape': (0, 0, 22), 'screen_tape': (0, 0, 19.5), 'glass': (0, 0, 13), 'lcd': (0, 0, 13), 'active': (0, 0, 13), 'fpc': (0, 0, 13), 'foam': (0, 0, 6),
                       'battery': (0, 0, -10), 'rear': (0, 0, -26), 'screws': (0, 0, -40), 'slider': (7, 0, 0)}),
        scene('DTT-v2-Switch-Side.png', CASE + INSIDE,
              {'dir': [-1.0, -0.3, -0.4], 'up': UP_Y, 'center': [21, 16, -4], 'zoom': 3.2}, (1000, 800)),
        scene('DTT-v2-Section-Long.png', CASE + INSIDE, {'dir': [-1.0, -0.3, -0.35], 'up': UP_Y}, (1400, 1000),
              prefix='secx_'),
        scene('DTT-v2-Section-Switch.png', CASE + INSIDE,
              {'dir': [0.25, 1.0, -0.55], 'up': [0, 0, 1], 'center': [0, 16, -5], 'zoom': 1.6}, (1400, 900),
              prefix='secy_'),
        scene('Detail-ToF-Window.png', CASE + ['glass', 'active', 'pcb', 'models'],
              {'dir': [-0.3, 0.45, -1.0], 'up': UP_Y, 'center': [0, 0.3, 3.0], 'zoom': 4.5}, (900, 700),
              colors=SEAL),
        scene('Exploded-ToF-Window.png', ['front', 'tof_tape', 'tof_window'],
              {'dir': [0.8, 0.12, 1.0], 'up': UP_Y, 'center': [0, 0.3, -0.5], 'zoom': 3.6}, (1000, 800),
              offsets={'tof_tape': (0, 0, -3.0), 'tof_window': (0, 0, -6.0)}, colors=SEAL),
        scene('Part-Screen-Tape.png', ['screen_tape', 'glass', 'lcd', 'active'], front34, (900, 1000), colors=SEAL),
        scene('Part-ToF-Window.png', ['tof_tape', 'tof_window'],
              {'dir': [-0.5, -0.6, -1.0], 'up': UP_Y, 'zoom': 1.0}, (900, 650), colors=SEAL),
        scene('Section-FPC.png', CASE + INSIDE,
              {'dir': [-1.0, 0.0, 0.0], 'up': [0, 0, 1], 'center': [0, 24.0, 1.0], 'zoom': 1.7}, (1600, 600),
              prefix='secx_', colors={'front': GREY}),
        scene('Detail-Ribbons.png', ['pcb', 'models', 'fpc', 'foam', 'lcd', 'glass', 'active'],
              {'dir': [-0.35, 0.75, -1.0], 'up': UP_Y, 'center': [0, 24, 1.0], 'zoom': 1.5}, (1200, 900),
              alphas={'glass': 0.25, 'lcd': 0.25, 'active': 0.25}),
        scene('Section-ToF-Window.png', CASE + INSIDE,
              {'dir': [-1.0, -0.1, -0.15], 'up': UP_Y, 'center': [0, 1.0, 1.0], 'zoom': 8.0}, (1000, 800),
              prefix='secx_', colors=SEAL),
        scene('Detail-Sticker.png', CASE + ['glass', 'active'],
              {'dir': [0.25, 0.4, -1.0], 'up': UP_Y, 'center': [-11, 59.5, 3.5], 'zoom': 2.6}, (1000, 800)),
        scene('Detail-Buttons.png', CASE + ['glass', 'active'],
              {'dir': [-0.15, 0.35, -1.0], 'up': UP_Y, 'center': [0, 1.5, 3.5], 'zoom': 2.2}, (1200, 700)),
        scene('Detail-Buttons-Inside.png', ['front'],
              {'dir': [0.15, 0.2, 1.0], 'up': UP_Y, 'center': [0, 1.0, 2.5], 'zoom': 3.0}, (1200, 700),
              colors={'front': GREY}),
        scene('Section-Button.png', CASE + INSIDE,
              {'dir': [-1.0, 0.0, 0.0], 'up': [0, 0, 1], 'center': [8.8, 1.8, 1.2], 'zoom': 4.2}, (1400, 700),
              prefix='secb_', colors={'front': GREY}),
        scene('Section-Button-Across.png', CASE + INSIDE,
              {'dir': [0.0, 1.0, 0.0], 'up': [0, 0, 1], 'center': [0, 0, 1.2], 'zoom': 2.0}, (1400, 600),
              prefix='secq_', colors={'front': GREY}),
        scene('Detail-Charge-LED.png', CASE + INSIDE,
              {'dir': [-1.0, -0.15, -0.2], 'up': UP_Y, 'center': [21, 36.25, -2], 'zoom': 4.0}, (1000, 800)),
        scene('Detail-Boot-Pin.png', CASE + INSIDE,
              {'dir': [0.3, -0.35, 1.0], 'up': UP_Y, 'center': [-14, 42.5, -13.5], 'zoom': 4.0}, (900, 800)),
        scene('Section-Boot-Pin.png', CASE + INSIDE,
              {'dir': [0.05, 1.0, 0.02], 'up': [0, 0, 1], 'center': [-14, 42.5, -7.5], 'zoom': 2.8}, (1100, 900),
              prefix='secp_'),
        scene('Section-Keyhole.png', CASE + INSIDE + ['cups'],
              {'dir': [0.1, 1.0, 0.25], 'up': [0, 0, 1], 'center': [3, 7.3, -9.5], 'zoom': 1.6}, (1400, 900),
              prefix='seck_'),
        scene('Part-Front-Shell-Inside.png', ['front'], {'dir': [0.35, 0.45, 1.0], 'up': UP_Y}, (1000, 800)),
        scene('Part-Rear-Cover-Inside.png', ['rear'], {'dir': [-0.35, -0.45, -1.0], 'up': UP_Y}, (1000, 800)),
        scene('Part-Switch-Cover.png', ['slider'], {'dir': [-1.0, -0.6, -0.8], 'up': UP_Y, 'zoom': 1.0}, (800, 700)),
        scene('Stack-Board-Screen-Battery.png', INSIDE, {'dir': [-0.7, -0.5, -1.0], 'up': UP_Y}),
        scene('Stack-Board-Rear.png', ['pcb', 'models', 'battery'], {'dir': [-0.6, -0.5, 1.0], 'up': UP_Y}),
    ]
    sc = os.path.join(BUILD, 'scenes.json')
    json.dump(scenes, open(sc, 'w'), indent=1)
    subprocess.check_call([sys.executable, os.path.join(HERE, 'render3d.py'), sc])


if __name__ == '__main__':
    main()
