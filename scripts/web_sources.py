#!/usr/bin/env python3
"""Tell whether packages/tria-web/wasm was built from the current sources.

The compiled module is committed, so it can fall behind the Rust code without any test
noticing. Run with --update right after building it, and without arguments to check.
"""
import argparse,hashlib,re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WASM=ROOT/'packages/tria-web/wasm'
STAMP=WASM/'SOURCES.sha256'

def crates(manifest,seen):
    """The crate at `manifest` and every path dependency below it."""
    manifest=manifest.resolve()
    if manifest in seen:return seen
    seen.add(manifest)
    for path in re.findall(r'path\s*=\s*"([^"]+)"',manifest.read_text(encoding='utf8')):
        target=manifest.parent/path/'Cargo.toml'
        if target.is_file():crates(target,seen)
    return seen

def digests():
    files={ROOT/'Cargo.toml',ROOT/'crates/tria-wasm/Cargo.lock'}
    for manifest in crates(ROOT/'crates/tria-wasm/Cargo.toml',set()):
        files.add(manifest)
        files.update(p for p in (manifest.parent/'src').rglob('*') if p.is_file())
    files.update(p for p in WASM.iterdir() if p!=STAMP)
    # Line ends differ between checkouts, so text is compared without them.
    def digest(p):
        data=p.read_bytes()
        return hashlib.sha256(data if p.suffix=='.wasm' else data.replace(b'\r\n',b'\n')).hexdigest()
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(files)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--update',action='store_true',help='Record the current sources as built')
    now=digests()
    if p.parse_args().update:
        STAMP.write_text(''.join(f'{h}  {name}\n' for name,h in now.items()),encoding='utf8',newline='\n')
        print('Recorded',len(now),'files');return 0
    if not STAMP.is_file():
        sys.exit(f'{STAMP.relative_to(ROOT)} is missing, so nobody knows which sources the module has. Build it and run with --update.')
    old=dict(reversed(line.split('  ',1)) for line in STAMP.read_text(encoding='utf8').splitlines())
    changed=sorted(n for n in old.keys()|now.keys() if old.get(n)!=now.get(n))
    if changed:
        sys.exit('The web package is older than its sources. Rebuild it and run with --update. Changed: '+', '.join(changed[:8])+(f' and {len(changed)-8} more' if len(changed)>8 else ''))
    print('The web package matches',len(now),'source files');return 0

if __name__=='__main__':
    sys.exit(main())
