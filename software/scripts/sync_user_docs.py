#!/usr/bin/env python3
"""Mirror Simple Docs' DTT content into docs/."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = 'https://github.com/researchanddesire/simple-docs.git'
# Documentation pages, their navigation metadata and images; nothing else is
# copied into the repository.
ALLOWED_SUFFIXES = {'.md', '.mdx', '.json', '.png', '.jpg', '.jpeg', '.gif',
                    '.svg', '.webp', '.avif'}
MAX_FILE_BYTES = 10 * 1024 * 1024


def files(directory):
    """Read every documentation file in directory.

    The whole tree is refused if it holds a symbolic link, a special file, a
    file type outside ALLOWED_SUFFIXES or a file over MAX_FILE_BYTES, so only
    regular documentation files inside the tree are ever read.
    """
    found = {}
    for path in sorted(directory.rglob('*')):
        name = path.relative_to(directory)
        if path.is_symlink():
            raise ValueError(f'Refusing symbolic link in user docs: {name}')
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f'Refusing special file in user docs: {name}')
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            raise ValueError(f'Refusing unexpected file type in user docs: {name}')
        if path.lstat().st_size > MAX_FILE_BYTES:
            raise ValueError(f'Refusing user docs file over {MAX_FILE_BYTES} bytes: {name}')
        found[name] = path.read_bytes()
    return found


def sync(source, destination, check=False):
    expected = files(source)
    if not expected or Path('index.mdx') not in expected:
        raise ValueError('Expected Simple Docs content/dtt with index.mdx')
    actual = files(destination)
    changed = sorted(name for name in expected.keys() | actual.keys()
                     if expected.get(name) != actual.get(name))
    if check:
        if changed:
            raise ValueError('User docs differ: ' + ', '.join(map(str, changed)))
    elif changed:
        for name in actual.keys() - expected.keys():
            (destination/name).unlink()
        for name, data in expected.items():
            path = destination/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for path in sorted(destination.rglob('*'), reverse=True):
            if path.is_dir() and not any(path.iterdir()):
                path.rmdir()
    print(f'{len(expected)} DTT documentation files; {len(changed)} differences.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Local Simple Docs checkout')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.source:
        sync(args.source/'content/dtt', ROOT/'docs', args.check)
        return
    with tempfile.TemporaryDirectory(prefix='dtt-user-docs-') as temporary:
        checkout = Path(temporary)/'simple-docs'
        subprocess.run(['git','clone','--quiet','--depth=1','--filter=blob:none',
                        '--sparse','--branch','main',UPSTREAM,str(checkout)], check=True)
        subprocess.run(['git','-C',str(checkout),'sparse-checkout','set','content/dtt'], check=True)
        sync(checkout/'content/dtt', ROOT/'docs', args.check)


if __name__ == '__main__':
    main()
