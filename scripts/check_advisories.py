#!/usr/bin/env python3
"""Offline, version-only triage against a local RustSec advisory-db GitHub ZIP."""
import argparse,hashlib,json,subprocess,tempfile,tomllib,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
MATCHER=r'''
use semver::{Version,VersionReq};
use std::io;
fn main() {
    for line in io::stdin().lines() {
        let s=line.unwrap();
        let mut fields=s.split('\t');
        let version=Version::parse(fields.next().unwrap()).unwrap();
        let excluded=fields.any(|r|VersionReq::parse(r).unwrap().matches(&version));
        println!("{}", if excluded { "excluded" } else { "review" });
    }
}
'''
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('db',type=Path)
    parser.add_argument('--report',type=Path,default=ROOT/'dist/advisories.json')
    opts=parser.parse_args()
    packages=set()
    for name in ('Cargo.lock','apps/studio/Cargo.lock','apps/showcase-game/Cargo.lock','crates/tria-wgpu/Cargo.lock','crates/tria-wasm/Cargo.lock'):
        for p in tomllib.loads((ROOT/name).read_text())['package']:
            if 'source' in p:packages.add((p['name'],p['version']))
    dbbytes=opts.db.read_bytes()
    if len(dbbytes)>(32<<20):raise ValueError('Unexpected database size')
    rows=[]
    patterns=[]
    with zipfile.ZipFile(opts.db) as z:
        revision=z.comment.decode('ascii')
        entries=[f for f in z.namelist() if '/crates/' in f and '/RUSTSEC-' in f and f.endswith('.md')]
        if not entries or sum(z.getinfo(f).file_size for f in entries)>50<<20:
            raise ValueError('Unexpected database format')
        for path in sorted(entries):
            text=z.read(path).decode('utf8').split('```toml',1)[1].split('```',1)[0]
            entry=tomllib.loads(text)
            a=entry['advisory']
            if a.get('withdrawn'):continue
            for name,version in sorted(packages):
                if name!=a['package']:continue
                v=entry['versions']
                rules=v.get('patched',[])+v.get('unaffected',[])
                if any('\n' in s or '\t' in s for s in rules):raise ValueError(a['id'])
                patterns.append('\t'.join([version,*rules]))
                rows.append(dict(id=a['id'],crate=name,version=version,
                                 kind=a.get('informational','advisory'),excluded_ranges=rules))
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        (base/'src').mkdir()
        (base/'src/main.rs').write_text(MATCHER)
        (base/'Cargo.toml').write_text('[package]\nname="tria-range-check"\nversion="0.0.0"\nedition="2024"\n[dependencies]\nsemver="=1.0.28"\n')
        statuses=subprocess.check_output(['cargo','run','--offline','--quiet','--manifest-path',str(base/'Cargo.toml')],
              input='\n'.join(patterns)+'\n',text=True,cwd=ROOT).splitlines()
    for row,s in zip(rows,statuses,strict=True):
        row['outcome']=s
    report=dict(source='https://github.com/RustSec/advisory-db',revision=revision,
                zip_sha256=hashlib.sha256(dbbytes).hexdigest(),entries=len(entries),registry_packages=len(packages),
                review=[r for r in rows if r['outcome']=='review'],comparisons=rows)
    opts.report.parent.mkdir(exist_ok=True,parents=True)
    opts.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(len(entries),'records,',len(packages),'package versions,',len(rows),'applicable name/version pairs')
    print(report['review'])
    return int(any(r['kind']!='unmaintained' for r in report['review']))
if __name__=='__main__':
    raise SystemExit(main())
