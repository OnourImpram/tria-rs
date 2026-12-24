#!/usr/bin/env python3
"""Package only project files and the self-contained viewer. Optionally include Cargo sources."""
from pathlib import Path
import argparse, hashlib, json, os, sys, zipfile, tomllib
ROOT=Path(__file__).resolve().parents[1]
IGNORED={'.git','vendor','target','__pycache__','node_modules','.venv','.idea','.vscode','dist','.cargo'}
BASE={'README.md','CONTRIBUTING.md','LICENSE-APACHE','LICENSE-MIT','Cargo.lock','Cargo.toml','CHANGELOG.md',
      'SECURITY.md','rust-toolchain.toml','rustfmt.toml','.gitattributes','.gitignore','BASLA.md','AGENTS.md'}
CONFIG=b'[source.crates-io]\nreplace-with = "vendored-sources"\n\n[source.vendored-sources]\ndirectory = "vendor"\n'
def project():
    for name in sorted(BASE):
        yield name,ROOT/name
    for group in ('.github','crates','docs','scripts','apps','packages'):
        for base,dirs,files in os.walk(ROOT/group):
            dirs[:]=sorted(x for x in dirs if x not in IGNORED and x!='pkg')
            for file in sorted(files):
                path=Path(base)/file
                if not path.name.endswith(('.pyc','.rs.bk','.log','.tmp','.DS_Store')):
                    yield path.relative_to(ROOT).as_posix(),path
    yield 'dist/Tria-Studio.html',ROOT/'dist/Tria-Studio.html'
    for p in sorted((ROOT/'dist/crates').glob('tria*.crate')):
        yield p.relative_to(ROOT).as_posix(),p

def external(vendor):
    targets=set()
    for name in ('Cargo.lock','apps/studio/Cargo.lock','apps/showcase-game/Cargo.lock','crates/tria-wgpu/Cargo.lock','crates/tria-wasm/Cargo.lock'):
        for pkg in tomllib.loads((ROOT/name).read_text())['package']:
            if 'source' in pkg:
                targets.add((pkg['name']+'-'+pkg['version'],pkg['checksum']))
    for name,checksum in sorted(targets):
        base=vendor/name
        checks=json.loads((base/'.cargo-checksum.json').read_text())
        if checks['package']!=checksum:raise ValueError(name)
        for item in sorted([*checks['files'],'.cargo-checksum.json']):
            p=base/item
            if not p.resolve().is_relative_to(base.resolve()):raise ValueError(item)
            if item!='.cargo-checksum.json' and hashlib.sha256(p.read_bytes()).hexdigest()!=checks['files'][item]:
                raise ValueError(item)
            yield 'vendor/'+name+'/'+item,p

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--vendor',type=Path)
    opts=parser.parse_args()
    opts.out.parent.mkdir(exist_ok=True,parents=True)
    result=dict(project_files=0,project_bytes=0,rust_files=0,rust_lines=0,rust_bytes=0,vendor_files=0,vendor_bytes=0)
    sums={}
    with zipfile.ZipFile(opts.out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        def add(name,data,exe=False):
            if name in sums or '\\' in name or '..' in name.split('/'):raise ValueError(name)
            sums[name]=hashlib.sha256(data).hexdigest()
            info=zipfile.ZipInfo('tria-rs/'+name,date_time=(2026,12,15,0,0,0))
            info.create_system=3
            info.external_attr=(0o100755 if exe else 0o100644)<<16
            z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
        for name,p in project():
            if p.is_symlink():raise ValueError(name)
            data=p.read_bytes()
            add(name,data,name.endswith(('.sh','.py')))
            result['project_files']+=1
            result['project_bytes']+=len(data)
            if name.endswith('.rs'):
                result['rust_files']+=1
                result['rust_lines']+=len(data.splitlines())
                result['rust_bytes']+=len(data)
        if opts.vendor:
            add('.cargo/config.toml',CONFIG)
            for name,p in external(opts.vendor):
                data=p.read_bytes()
                add(name,data,os.access(p,os.X_OK))
                result['vendor_files']+=1
                result['vendor_bytes']+=len(data)
        add('BUNDLE.json',(json.dumps(result,indent=2)+'\n').encode())
        add('SHA256SUMS',''.join(f'{v}  {k}\n' for k,v in sorted(sums.items())).encode())
    with zipfile.ZipFile(opts.out) as z:
        if z.testzip() is not None:raise ValueError('CRC failure')
        result['archive_entries']=len(z.namelist())
    result['zip_bytes']=opts.out.stat().st_size
    with opts.out.open('rb') as f:result['sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    main()
