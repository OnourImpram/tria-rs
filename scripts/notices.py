#!/usr/bin/env python3
"""Collect the licence notices of the crates in the published WebAssembly files.

Without arguments it writes docs/DEPENDENCIES.csv and docs/STUDIO-LICENSES.txt for the Studio.
--web writes packages/tria-web/THIRD_PARTY.txt for the npm package. --web --check compares that
file with the lockfile and the crates, and changes nothing.

The texts come from the crates in the local cargo registry, or from a folder made by cargo
vendor. Missing archive texts use hash-checked, revision-pinned supplements in
scripts/license-sources. An unresolved WebAssembly dependency blocks release.
"""
from pathlib import Path
import argparse,csv,hashlib,html,json,os,re,subprocess,sys,tomllib
from functools import cache
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[1]
TARGET='wasm32-unknown-unknown'
WEB=ROOT/'packages/tria-web/THIRD_PARTY.txt'
WEB_MANIFEST=ROOT/'crates/tria-wasm/Cargo.toml'
FILES=('license','licence','notice','copying','unlicense','copyright')
RUST='THE RUST STANDARD LIBRARY'
# Crates of the standard library that a module for this target contains.
SUPPLEMENTS=ROOT/'scripts/license-sources'
RUST_CRATES=('cfg-if','dlmalloc','hashbrown','memchr','rustc-demangle')
RULE='\n\n'+'='*80+'\n\n'

def locked(*lockfiles):
    """Checksum of every registry package by name and version."""
    found={}
    for f in lockfiles:
        for p in tomllib.loads((ROOT/f).read_text(encoding='utf8'))['package']:
            if 'source' in p:
                assert 'checksum' in p and p['source'].startswith('registry+'),p['name']
                found[p['name'],p['version']]=p['checksum']
    return found

def tree(manifest,*features):
    """Name and version of the crates that end up in the module. Build tools do not."""
    out=subprocess.check_output(['cargo','tree','--locked','--offline','--manifest-path',str(manifest),
        '--target',TARGET,'--prefix','none','--edges','normal,no-proc-macro','--format','{p}',*features],text=True)
    found=set()
    for line in out.splitlines():
        name,version,*rest=line.replace(' (*)','').split(' ')
        # Crates of this repository have a path behind the version.
        if not rest:found.add((name,version.removeprefix('v')))
    return found

def folder(name,version,vendor):
    """Sources of a crate."""
    places=[vendor/f'{name}-{version}'] if vendor else []
    home=Path(os.environ.get('CARGO_HOME',Path.home()/'.cargo'))
    places+=sorted((home/'registry/src').glob(f'*/{name}-{version}'))
    for place in places:
        if (place/'Cargo.toml').is_file():return place
    sys.exit(f'The sources of {name} {version} are not here. Run cargo fetch --locked first.')

def package(place):
    return tomllib.loads((place/'Cargo.toml').read_text(encoding='utf8'))['package']

def texts(place):
    """Every licence file of a crate, also those in a folder such as LICENSES."""
    found=[]
    for f in sorted(place.iterdir()):
        if not f.name.lower().startswith(FILES):continue
        for g in sorted(f.rglob('*')) if f.is_dir() else [f]:
            if g.is_file() and g.suffix not in ('.rs','.toml'):
                body=g.read_text(encoding='utf8',errors='replace').replace('\r\n','\n').strip()
                found.append((g.relative_to(place).as_posix(),body))
    named=package(place).get('license-file')
    if named and not any(name==named for name,_ in found) and (place/named).is_file():
        found.append((named,(place/named).read_text(encoding='utf8',errors='replace').strip()))
    return found

@cache
def supplemental_sources():
    return {(e['crate'],e['version']):e for e in json.loads((SUPPLEMENTS/'sources.json').read_text(encoding='utf8'))}

def notice_texts(place,name,version,checksum):
    """Prefer archive texts; otherwise use a reviewed supplement for that exact archive only."""
    supplied=texts(place)
    if supplied:return supplied
    entry=supplemental_sources().get((name,version))
    if entry is None:return []
    if entry['registry_sha256']!=checksum or entry['license']!=package(place)['license']:
        raise ValueError(f'Supplement does not match the locked {name} {version} archive')
    found=[]
    for file,source in sorted(entry['files'].items()):
        data=(SUPPLEMENTS/f'{name}-{version}'/file).read_bytes()
        if hashlib.sha256(data).hexdigest()!=source['sha256']:
            raise ValueError(f'Changed supplemental text: {name} {version} / {file}')
        attribution=source.get('note','from the upstream source revision')
        found.append((f"{file} ({attribution}; {source['url']})",
                      data.decode('utf8').replace('\r\n','\n').strip()))
    return found

class Notices:
    """Texts with the crates that supply them. Texts that differ in spacing alone are one."""
    def __init__(self):
        self.bodies={}
        self.users=defaultdict(list)
    def add(self,user,body):
        key=' '.join(body.split())
        self.bodies.setdefault(key,body)
        self.users[key].append(user)
    def blocks(self):
        return ['\n'.join(self.users[key])+'\n\n'+body for key,body in self.bodies.items()]

def rust_section():
    """Notices of the standard library from the documentation of the toolchain, if installed."""
    sysroot=Path(subprocess.check_output(['rustc','--print','sysroot'],text=True).strip())
    docs=sysroot/'share/doc/rust'
    page=docs/'COPYRIGHT-library.html'
    if not page.is_file():return None
    version=subprocess.check_output(['rustc','--version'],text=True).strip()
    notices=Notices()
    for name in ('MIT','Apache-2.0','Unicode-3.0'):
        notices.add(f'Rust Standard Library / {name}.txt',(docs/f'licenses/{name}.txt').read_text(encoding='utf8').strip())
    index=[]
    for title,part in re.findall(r'<h3>\W*([\w.+-]+)</h3>(.*?)(?=<h3>|\Z)',page.read_text(encoding='utf8'),re.S):
        if title.rpartition('-')[0] not in RUST_CRATES:continue
        license=re.search(r'License:</b>\s*(.*?)</p>',part,re.S)[1]
        index.append(f'{title} | {html.unescape(license).strip()}')
        for file,body in re.findall(r'<summary><code>(.*?)</code></summary>\s*<pre>(.*?)</pre>',part,re.S):
            notices.add(f'{title} / {html.unescape(file)}',html.unescape(body).strip('\n').rstrip())
    tables=re.search(r'core/src/unicode</code>.*?Copyright:</b>\s*(.*?)</p>',page.read_text(encoding='utf8'),re.S)[1]
    head=(f'{RUST}\n\nFrom {version}. MIT OR Apache-2.0, Unicode-3.0 for its Unicode tables.\n'
        'Copyright: The Rust Project Developers (see https://thanks.rust-lang.org).\n'
        f'Unicode tables: Copyright {html.unescape(tables)}\n\n'
        'It contains these crates, some in more versions than one module uses:\n\n'+'\n'.join(index))
    return RULE.join([head,*notices.blocks()])

def web(vendor):
    """The part of THIRD_PARTY.txt about crates, and the crates without a text."""
    sums=locked('crates/tria-wasm/Cargo.lock')
    cpu=tree(WEB_MANIFEST)
    gpu=tree(WEB_MANIFEST,'--features','gpu,assets')
    index,notices,missing=[],Notices(),[]
    for name,version in sorted(cpu|gpu):
        place=folder(name,version,vendor)
        p=package(place)
        key=f'{name} {version}'
        modules='both modules' if (name,version) in cpu else 'GPU module'
        index.append(f"{key} | {p['license']} | {modules} | {p.get('repository','')} | sha256 {sums[name,version]}")
        found=notice_texts(place,name,version,sums[name,version])
        for file,body in found:notices.add(f'{key} / {file}',body)
        if not found:missing.append(f"{key} | {p['license']} | {', '.join(p.get('authors',[])) or 'no authors named'} | {p.get('repository','')}")
    head=['THIRD-PARTY SOFTWARE IN @tria-rs/web\n\n'
        'Tria.rs itself is MIT OR Apache-2.0, see LICENSE-MIT and LICENSE-APACHE.\n'
        'The WebAssembly files contain the crates below and the Rust standard library, whose\n'
        'notices are at the end. Made by scripts/notices.py --web from Cargo.lock and the\n'
        'published crates. Not every crate leaves code in the files.',
        'CRATES\n\nname and version | licence | file | repository | checksum on crates.io\n\n'+'\n'.join(index)]
    if missing:
        head.append('CRATES WITHOUT A LICENCE TEXT\n\nThese name their licence and supply no text. The repository has it.\n\n'+'\n'.join(missing))
    head.append('NOTICES\n\nFrom the published crates or the pinned supplemental sources named below each crate.')
    return RULE.join([*head,*notices.blocks()])+RULE,missing,len(index)

def write_web(vendor,check):
    crates,missing,count=web(vendor)
    if missing:
        sys.exit('Missing licence texts (review exact upstream sources): '+', '.join(missing))
    old=WEB.read_text(encoding='utf8') if WEB.is_file() else ''
    before,_,kept=old.partition(RUST)
    if check:
        if before!=crates or not kept:
            sys.exit(f'{WEB.relative_to(ROOT)} does not match the crates. Run scripts/notices.py --web.')
        print(WEB.relative_to(ROOT),'matches',count,'crates')
        return
    # A toolchain with the minimal profile has no documentation, so the old part stays.
    rust=rust_section() or (RUST+kept.rstrip('\n') if kept else None)
    if rust is None:
        sys.exit('The notices of the standard library are missing. Run rustup component add rust-docs.')
    WEB.write_text(crates+rust+'\n',encoding='utf8',newline='\n')
    for name in ('LICENSE-MIT','LICENSE-APACHE'):
        (WEB.parent/name).write_bytes((ROOT/name).read_bytes())
    print(WEB.relative_to(ROOT),WEB.stat().st_size,'bytes,',count,'crates')
    for line in missing:print('No licence text:',line)

def studio(vendor):
    sums=locked('Cargo.lock','crates/tria-wgpu/Cargo.lock','apps/studio/Cargo.lock')
    wasm=tree(ROOT/'apps/studio/Cargo.toml')
    rows=[['crate','version','declared_license','registry_sha256','studio_wasm_normal_tree','repository']]
    index,notices=[],Notices()
    for (name,version),checksum in sorted(sums.items()):
        place=folder(name,version,vendor)
        p=package(place)
        rows.append([name,version,p['license'],checksum,int((name,version) in wasm),p.get('repository','')])
        if (name,version) not in wasm:continue
        key=f'{name} v{version}'
        index.append(key+' | '+p['license']+' | '+p.get('repository',''))
        for file,body in notice_texts(place,name,version,checksum):notices.add(key+' / '+file,body)
    # Written last, so a crate that is missing leaves the files alone.
    with (ROOT/'docs/DEPENDENCIES.csv').open('w',encoding='utf8',newline='') as stream:
        csv.writer(stream,lineterminator='\n').writerows(rows)
    version=tomllib.loads((ROOT/'Cargo.toml').read_text(encoding='utf8'))['workspace']['package']['version']
    data=['Tria.rs Studio · '+version,(ROOT/'LICENSE-MIT').read_text(encoding='utf8').strip(),
          (ROOT/'LICENSE-APACHE').read_text(encoding='utf8').strip(),
          'NORMAL DEPENDENCY TREE FOR WASM\n'+'\n'.join(index),
          'SUPPLIED PACKAGE NOTICES\nIdentical license texts are grouped by package. Consult the source bundle for individual files and package metadata.']
    data+=notices.blocks()
    (ROOT/'docs/STUDIO-LICENSES.txt').write_text('\n\n'.join(data)+'\n',encoding='utf8',newline='\n')
    print(len(sums),'registry packages,',len(index),'in normal Wasm tree,',len(notices.bodies),'distinct notice texts')

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('vendor',nargs='?',type=Path,help='Folder made by cargo vendor --versioned-dirs')
    p.add_argument('--web',action='store_true',help='Write the notices of the npm package')
    p.add_argument('--check',action='store_true',help='With --web, compare instead of writing')
    opts=p.parse_args()
    if opts.check and not opts.web:p.error('--check needs --web')
    if opts.web:write_web(opts.vendor,opts.check)
    else:studio(opts.vendor)

if __name__=='__main__':
    main()
