#!/usr/bin/env python3
"""Verify an entire Tria release ZIP without extracting, or check its freshly extracted tree.

Use --checkout for a Git working tree. --write-checkout regenerates both root manifests from
tracked working-tree bytes (stage new files before writing); no build or vendor files are assumed.
SHA-256 covers corruption, not authenticity. Trust the release source independently.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'SHA256SUMS'
META = 'BUNDLE.json'
CONFIG = '.cargo/config.toml'


WINDOWS_DEVICES = {'con', 'prn', 'aux', 'nul', 'conin$', 'conout$'} | {
    prefix + digit for prefix in ('com', 'lpt') for digit in '123456789¹²³'
}


def safe(name):
    """Portable relative filename, with no silent Windows extraction renaming."""
    p = PurePosixPath(name)
    components = name.split('/')
    if (not p.parts or p.is_absolute() or any(s in ('.', '..', '') for s in components)
            or any(c in name for c in '\\:<>|"?*')
            or any(ord(c) < 32 for c in name)):
        raise ValueError('Unsafe path: ' + repr(name))
    for part in components:
        device = part.split('.', 1)[0].rstrip(' ').casefold()
        if part.endswith(('.', ' ')) or device in WINDOWS_DEVICES:
            raise ValueError('Non-portable Windows path: ' + repr(name))
    return name


def validate_inventory(names):
    """No file/parent conflicts or aliased path components, even on casefolding filesystems."""
    prefixes = {}
    for name in sorted(names):
        components = safe(name).split('/')
        key = tuple(unicodedata.normalize('NFC', unicodedata.normalize('NFC', part).casefold())
                    for part in components)
        for depth in range(1, len(components) + 1):
            normalized = key[:depth]
            original = '/'.join(components[:depth])
            is_file = depth == len(components)
            if normalized not in prefixes:
                prefixes[normalized] = original, is_file
                continue
            previous, previous_file = prefixes[normalized]
            if previous != original:
                raise ValueError('Non-portable case/Unicode path collision: ' + repr(previous)
                                 + ' and ' + repr(original))
            if previous_file != is_file:
                raise ValueError('File/directory path conflict: ' + repr(original))
            if is_file:
                raise ValueError('Duplicate file inventory entry: ' + repr(original))


def data_stats():
    return dict(project_files=0, project_bytes=0, rust_files=0, rust_lines=0, rust_bytes=0,
                vendor_files=0, vendor_bytes=0)


def count(totals, name, data):
    if name in (META, MANIFEST, CONFIG):
        return
    if name.startswith('vendor/'):
        totals['vendor_files'] += 1
        totals['vendor_bytes'] += len(data)
        return
    totals['project_files'] += 1
    totals['project_bytes'] += len(data)
    if name.endswith('.rs'):
        totals['rust_files'] += 1
        totals['rust_bytes'] += len(data)
        totals['rust_lines'] += len(data.splitlines())


def manifests(names, read):
    validate_inventory(set(names) | {META, MANIFEST})
    totals = data_stats()
    sums = {}
    for name in sorted(names - {META, MANIFEST}):
        blob = read(name)
        count(totals, name, blob)
        sums[name] = hashlib.sha256(blob).hexdigest()
    meta = (json.dumps(totals, indent=2) + '\n').encode()
    sums[META] = hashlib.sha256(meta).hexdigest()
    digests = ''.join(f'{digest}  {name}\n' for name, digest in sorted(sums.items())).encode()
    return {META: meta, MANIFEST: digests}


def parse_manifest(data):
    listed = {}
    lines = data.decode('utf-8').split('\n')
    if lines[-1] == '':
        lines.pop()
    for line in lines:
        match = re.fullmatch(r'([a-f0-9]{64})  (.+)', line.removesuffix('\r'))
        if not match:
            raise ValueError('Malformed SHA256SUMS line')
        name = safe(match[2])
        if name == MANIFEST or name in listed:
            raise ValueError('Duplicate or self-referential checksum: ' + name)
        listed[name] = match[1]
    validate_inventory([MANIFEST, *listed])
    return listed


def verify(names, read):
    validate_inventory(names)
    if not {META, MANIFEST} <= names:
        raise ValueError('Missing SHA256SUMS or BUNDLE.json')
    listed = parse_manifest(read(MANIFEST))
    difference = set(listed) ^ (names - {MANIFEST})
    if difference:
        raise ValueError('File inventory mismatch: ' + ', '.join(sorted(difference)[:8]))
    totals = data_stats()
    for name, digest in listed.items():
        data = read(name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('Changed: ' + name)
        count(totals, name, data)
    if json.loads(read(META)) != totals:
        raise ValueError('BUNDLE.json counters do not describe these files')
    return len(listed)


def verify_archive(path):
    with zipfile.ZipFile(path) as archive:
        names = set()
        for info in archive.infolist():
            if not info.filename.startswith('tria-rs/'):
                raise ValueError('Entry outside tria-rs/: ' + info.filename)
            name = safe(info.filename[len('tria-rs/'):])
            kind = stat.S_IFMT(info.external_attr >> 16)
            if name in names or info.is_dir() or kind not in (0, stat.S_IFREG):
                raise ValueError('Duplicate or non-file ZIP entry: ' + name)
            names.add(name)
        return verify(names, lambda name: archive.read('tria-rs/' + name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group()
    src.add_argument('archive', nargs='?', type=Path)
    src.add_argument('--checkout', action='store_true')
    src.add_argument('--write-checkout', action='store_true')
    args = parser.parse_args()
    if args.archive:
        total = verify_archive(args.archive)
    else:
        if args.checkout or args.write_checkout:
            tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode('utf8')
            names = {safe(n) for n in tracked.split('\0') if n}
        else:
            # No guessing at Git ignores. Verify only a clean extracted release here.
            names = {safe(p.relative_to(ROOT).as_posix()) for p in ROOT.rglob('*') if not p.is_dir() or p.is_symlink()}
        def read(name):
            path = ROOT / name
            if not path.is_file() or path.resolve() != path:
                raise ValueError('Missing or non-regular file: ' + name)
            return path.read_bytes()
        if args.write_checkout:
            # Preflight both output destinations before writing either. Missing
            # tracked metadata can be regenerated; existing destinations must
            # be regular files, not links, directories or other special files.
            for name in (META, MANIFEST):
                try:
                    mode = (ROOT / name).lstat().st_mode
                except FileNotFoundError:
                    continue
                if not stat.S_ISREG(mode):
                    raise ValueError('Invalid checkout metadata destination: ' + name)
            for name, data in manifests(names, read).items():
                (ROOT / name).write_bytes(data)
        total = verify(names, read)
    print('Matched all', total, 'SHA-256 digests and bundle counters')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile) as err:
        sys.exit(str(err))
