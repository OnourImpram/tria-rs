#!/usr/bin/env python3
"""Build packages/tria-web/wasm, or tell whether it was built from the current sources.

The compiled modules are committed, so they can fall behind the Rust code without any test
noticing. --build rebuilds the CPU and the GPU module, collects the licence notices of their
crates and records their sources, which is all there is to do after a change. Without
arguments the record is checked. --update only records, for modules that were built by hand.

--build needs the wasm32-unknown-unknown target and wasm-bindgen-cli 0.2.105, on PATH or
named by WASM_BINDGEN.
"""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CRATE=ROOT/'crates/tria-wasm'
WASM=ROOT/'packages/tria-web/wasm'
STAMP=WASM/'SOURCES.sha256'
# Made by notices.py from the same lockfile, so they grow old together with the modules.
NOTICES=[WASM.parent/name for name in ('THIRD_PARTY.txt','LICENSE-MIT','LICENSE-APACHE')]
TARGET='wasm32-unknown-unknown'
# Output name, cargo profile and extra arguments. The first one is what CPU users download.
MODULES=[('tria_wasm','release',[]),('tria_wasm_gpu','gpu',['--features','gpu,assets'])]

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
    files={ROOT/'Cargo.toml',CRATE/'Cargo.lock'}
    for manifest in crates(CRATE/'Cargo.toml',set()):
        files.add(manifest)
        # tria-wgpu keeps its WGSL next to src.
        for folder in ('src','shaders'):
            files.update(p for p in (manifest.parent/folder).rglob('*') if p.is_file())
    files.update(p for p in WASM.iterdir() if p!=STAMP)
    files.update(p for p in NOTICES if p.is_file())
    # Line ends differ between checkouts, so text is compared without them.
    def digest(p):
        data=p.read_bytes()
        return hashlib.sha256(data if p.suffix=='.wasm' else data.replace(b'\r\n',b'\n')).hexdigest()
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(files)}

def build():
    bindgen=os.environ.get('WASM_BINDGEN','wasm-bindgen')
    wanted=re.search(r'^wasm-bindgen = "=([\d.]+)"',(CRATE/'Cargo.toml').read_text(encoding='utf8'),re.M)[1]
    try:have=subprocess.check_output([bindgen,'--version'],text=True).split()[-1]
    except OSError:have='none'
    if have!=wanted:sys.exit(f'wasm-bindgen {wanted} is needed and {bindgen} is {have}. Install wasm-bindgen-cli {wanted} or set WASM_BINDGEN.')
    manifest=['--manifest-path',str(CRATE/'Cargo.toml'),'--locked']
    # Paths of this machine do not belong in a published file.
    env={**os.environ,'RUSTFLAGS':f'-C target-feature=+simd128 --remap-path-prefix={ROOT}=/tria --remap-path-prefix={Path.home()}=/home'}
    env.pop('CARGO_ENCODED_RUSTFLAGS',None)
    target=Path(json.loads(subprocess.check_output(['cargo','metadata',*manifest,'--format-version','1','--no-deps']))['target_directory'])
    for name,profile,extra in MODULES:
        subprocess.run(['cargo','build',*manifest,'--lib','--target',TARGET,'--profile',profile,*extra],check=True,env=env)
        subprocess.run([bindgen,'--target','web','--out-dir',str(WASM),'--out-name',name,str(target/TARGET/profile/'tria_wasm.wasm')],check=True)
    subprocess.run([sys.executable,str(ROOT/'scripts/notices.py'),'--web'],check=True)

def update():
    now=digests()
    STAMP.write_text(''.join(f'{h}  {name}\n' for name,h in now.items()),encoding='utf8',newline='\n')
    print('Recorded',len(now),'files')
    for name,_,_ in MODULES:
        print(f'{name}_bg.wasm',(WASM/f'{name}_bg.wasm').stat().st_size,'bytes')

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--build',action='store_true',help='Rebuild both modules and record their sources')
    p.add_argument('--update',action='store_true',help='Record the current sources as built')
    opts=p.parse_args()
    if opts.build:build()
    if opts.build or opts.update:
        update();return 0
    missing=[p.name for p in NOTICES if not p.is_file()]
    if missing:sys.exit('The web package has no '+', '.join(missing)+'. Run scripts/notices.py --web.')
    if not STAMP.is_file():
        sys.exit(f'{STAMP.relative_to(ROOT)} is missing, so nobody knows which sources the modules have. Run with --build.')
    now=digests()
    old=dict(reversed(line.split('  ',1)) for line in STAMP.read_text(encoding='utf8').splitlines())
    changed=sorted(n for n in old.keys()|now.keys() if old.get(n)!=now.get(n))
    if changed:
        sys.exit('The web package is older than its sources. Run with --build. Changed: '+', '.join(changed[:8])+(f' and {len(changed)-8} more' if len(changed)>8 else ''))
    print('The web package matches',len(now),'source files');return 0

if __name__=='__main__':
    sys.exit(main())
