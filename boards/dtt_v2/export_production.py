#!/usr/bin/env python3
"""Export the DTT v2 (rev 5) manufacturing package for JLCPCB from its KiCad source.

    python3 export_production.py [--kicad-cli PATH]     # KiCad 10 (or 9) kicad-cli
    python3 export_production.py --check                # CI: production/ matches the sources

Writes production/: Gerbers and drills (also zipped), the JLCPCB BOM and placement (CPL), the full parts list
and the schematic PDF. Placement and Gerbers use the board's auxiliary origin, its bottom-left corner. Parts
fitted by hand after assembly (the screen) are in the full parts list only.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[1]
STEM = 'dtt_v2'
ZIP = 'DTT-v2-gerber.zip'
LAYERS = 'F.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.SilkS,B.SilkS,Edge.Cuts'
# parts JLCPCB does not stock: bought through its global sourcing (or sent in) by manufacturer part number
GLOBAL = {}
# parts fitted by hand at final assembly: in the full parts list, not in JLCPCB's BOM or placement
HAND = {'DS1': 'EastRising ER-TFT020-3 + ER-TPC020-3'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ref_key(ref):
    match = re.fullmatch(r'([A-Za-z]+)(\d+)', ref)
    return (match[1], int(match[2])) if match else (ref, 0)


def write_csv(path, header, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def source_files():
    keep = {'.kicad_pcb', '.kicad_sch', '.kicad_pro', '.kicad_sym', '.kicad_mod'}
    paths = [p for p in PROJECT.rglob('*') if p.is_file() and p.suffix in keep
             and not {'build', 'production'} & set(p.relative_to(PROJECT).parts)]
    return sorted(paths + [PROJECT / 'fp-lib-table', PROJECT / 'sym-lib-table', Path(__file__).resolve()])


def check_package(out):
    """Fail unless production/ was made from the current sources and is unchanged since."""
    manifest = json.loads((out / 'manifest.json').read_text())
    if {str(p.relative_to(ROOT)): sha(p) for p in source_files()} != manifest['source_sha256']:
        raise SystemExit('KiCad sources changed since production/ was made; run export_production.py')
    for name, expected in manifest['output_sha256'].items():
        if sha(out / name) != expected:
            raise SystemExit('production/%s differs from its manifest' % name)
    for line in (out / 'SHA256SUMS').read_text().splitlines():
        expected, name = line.split('  ', 1)
        if sha(out / name) != expected:
            raise SystemExit('production/%s differs from SHA256SUMS' % name)
    print('production/ matches the KiCad sources.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--kicad-cli', default=shutil.which('kicad-cli') or 'kicad-cli')
    parser.add_argument('--output', type=Path, default=PROJECT / 'production')
    parser.add_argument('--check', action='store_true', help='check production/ against the sources without KiCad')
    args = parser.parse_args()
    out = args.output.resolve()
    if args.check:
        check_package(out)
        return
    out.mkdir(parents=True, exist_ok=True)
    board = PROJECT / (STEM + '.kicad_pcb')
    schematic = PROJECT / (STEM + '.kicad_sch')

    def run(*command):
        subprocess.run([args.kicad_cli, *map(str, command)], check=True, stdout=subprocess.DEVNULL)

    with tempfile.TemporaryDirectory(prefix='dtt-v2-manufacturing-') as temporary:
        temp = Path(temporary)
        gerbers = temp / 'gerbers'
        gerbers.mkdir()
        run('pcb', 'export', 'gerbers', '-l', LAYERS, '--use-drill-file-origin', '-o', str(gerbers) + '/', board)
        run('pcb', 'export', 'drill', '--excellon-units', 'mm', '--drill-origin', 'plot', '-o', str(gerbers) + '/',
            board)
        run('pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--use-drill-file-origin', '-o',
            temp / 'pos.csv', board)
        run('sch', 'export', 'python-bom', '-o', temp / 'bom.xml', schematic)
        run('sch', 'export', 'pdf', '-o', temp / 'schematic.pdf', schematic)

        rows = []
        for comp in ET.parse(temp / 'bom.xml').findall('./components/comp'):
            fields = {f.get('name'): f.text or '' for f in comp.findall('./fields/field')}
            dnp = any(p.get('name') == 'dnp' for p in comp.findall('property'))
            rows.append([comp.get('ref'), comp.findtext('value', ''), comp.findtext('footprint', '').split(':')[-1],
                         fields.get('LCSC', ''), 'No' if dnp else 'By hand' if comp.get('ref') in HAND else 'Yes'])
        rows.sort(key=lambda row: ref_key(row[0]))
        populated = {row[0] for row in rows if row[4] == 'Yes'}
        missing = [row[0] for row in rows if row[4] == 'Yes' and not re.fullmatch(r'C\d+', row[3])
                   and row[0] not in GLOBAL]
        absent = sorted(set(HAND) - {row[0] for row in rows})
        if absent:
            raise ValueError('Hand-fitted parts missing from the schematic: %s' % ', '.join(absent))
        if missing:
            raise ValueError('Populated parts with no LCSC number or sourcing: %s' % ', '.join(missing))
        with (temp / 'pos.csv').open(newline='') as stream:
            positions = [p for p in csv.DictReader(stream)]
        pads = sorted({p['Ref'] for p in positions} - populated, key=ref_key)
        if not all(r.startswith('TP') for r in pads) or not populated <= {p['Ref'] for p in positions}:
            raise ValueError('BOM and placement disagree: %s' % sorted({p['Ref'] for p in positions} ^ populated))
        positions = sorted([p for p in positions if p['Ref'] in populated], key=lambda p: ref_key(p['Ref']))

        write_csv(temp / 'pcb-bom.csv', ['Reference', 'Value', 'Footprint', 'LCSC', 'Populate'],
                  [r[:3] + ([GLOBAL[r[0]] + ' (global sourcing)'] if r[0] in GLOBAL
                            else [HAND[r[0]] + ' (fitted at final assembly)'] if r[0] in HAND else [r[3]]) + r[4:]
                   for r in rows])
        groups = collections.OrderedDict()
        for row in rows:
            if row[4] == 'Yes':
                key = (row[1], row[3], row[2]) if row[0] not in GLOBAL else (row[0],)
                groups.setdefault(key, []).append(row)
        assembly = []
        for members in groups.values():
            ref = members[0][0]
            comment = GLOBAL[ref] if ref in GLOBAL else members[0][1]
            lcsc = '' if ref in GLOBAL else members[0][3]
            assembly.append([comment, ','.join(m[0] for m in members), members[0][2], lcsc, len(members)])
        write_csv(temp / 'jlcpcb-bom.csv', ['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'Quantity'],
                  assembly)
        write_csv(temp / 'jlcpcb-cpl.csv', ['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'],
                  [[p['Ref'], '%.4fmm' % float(p['PosX']), '%.4fmm' % float(p['PosY']),
                    'Top' if p['Side'] == 'top' else 'Bottom', '%g' % float(p['Rot'])] for p in positions])

        if (out / 'gerbers').exists():
            shutil.rmtree(out / 'gerbers')
        shutil.copytree(gerbers, out / 'gerbers')
        with ZipFile(out / ZIP, 'w', ZIP_DEFLATED) as archive:
            for path in sorted(gerbers.iterdir()):
                archive.write(path, path.name)
        names = ['pcb-bom.csv', 'jlcpcb-bom.csv', 'jlcpcb-cpl.csv', 'schematic.pdf']
        for name in names:
            shutil.copyfile(temp / name, out / name)

    outputs = sorted(list((out / 'gerbers').iterdir()) + [out / n for n in [ZIP] + names])
    manifest = {
        'project': str(PROJECT.relative_to(ROOT)),
        'kicad_version': subprocess.check_output([args.kicad_cli, 'version'], text=True).strip(),
        'units': 'mm',
        'origin': 'board bottom-left corner (KiCad auxiliary origin); X right, Y up',
        'pcb_components': len(rows),
        'populated_components': len(populated),
        'bottom_side': sorted({p['Ref'] for p in positions if p['Side'] != 'top'}, key=ref_key),
        'global_sourcing': GLOBAL,
        'hand_fitted': HAND,
        'test_pads_not_placed': pads,
        'source_sha256': {str(p.relative_to(ROOT)): sha(p) for p in source_files()},
        'output_sha256': {str(p.relative_to(out)): sha(p) for p in outputs},
    }
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    outputs.append(out / 'manifest.json')
    (out / 'SHA256SUMS').write_text(''.join('%s  %s\n' % (sha(p), p.relative_to(out)) for p in sorted(outputs)))
    print('Exported %d parts, %d placed (%d on the back) to %s' % (len(rows), len(positions),
                                                                  len(manifest['bottom_side']), out))


if __name__ == '__main__':
    main()
