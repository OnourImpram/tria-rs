#!/usr/bin/env python3
"""Complete actual R71 corrected and retained R70 proof, exact current product and immutable prior evidence."""
import argparse,json,os,re,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
P=runpy.run_path(str(H/'verify-r71-shared-views.py'));R=runpy.run_path(str(H/'verify-r70-baked-residency.py'));O=runpy.run_path(str(H/'replay-r71-old.py'));O70=runpy.run_path(str(H/'replay-r70-old.py'));need=P['need'];sha=P['sha']
PREFIX='scripts/r71-shared-view-corrected/'
CRATES=('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text','tria-wgpu')
EXPLICIT=('AGENTS.md','Cargo.toml','Cargo.lock','rust-toolchain.toml','crates/tria-wgpu/Cargo.lock','crates/tria-wgpu/README.md','docs/GPU_BAKED_LIGHTMAPS.md')
HELPERS=('run-lane.sh','verify-corrected-manifest.py','verify-r71-shared-views.py','self-test-verifier.py','replay-r71-old.py','verify-r70-baked-residency.py','replay-r70-old.py','source-and-helper.paths')
STEMS=('identity-check','source-check','synthetic','prior-guard','r70-prior-guard','gpu','guard','r70-gpu','r70-guard')
def git(source,*a):return subprocess.check_output(['git','-C',str(source),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+'\n').encode()
def file_row(b):return dict(bytes=len(b),sha256=sha(b))
def source_paths(source,product):
    roots=[f'crates/{n}/src' for n in CRATES]+['crates/tria-wgpu/shaders'];p=set(git(source,'ls-tree','-r','--name-only',product,'--',*roots).decode().splitlines());p.update(EXPLICIT);p.update(f'crates/{n}/Cargo.toml' for n in CRATES)
    need({'crates/tria-wgpu/src/r71_shared_texture_view_tests.rs','crates/tria-wgpu/src/r70_baked_level_zero_residency_tests.rs'}<=p and not git(source,'ls-tree','-r','--name-only',product,'--',PREFIX).strip(),'frozen native fixtures and helper-only scripts');return p
def verify(root,source,pins,files):
    identity=(root/'source-identity.txt').read_text();need(identity==(root/'expected-source.txt').read_text() and (root/'identity-check.log').read_bytes()==b'','literal exact source identity');v=dict(x.split('=',1) for x in identity.splitlines());need(set(v)=={'helper','product','productTree'} and all(re.fullmatch(r'[0-9a-f]{40}',x) for x in v.values()),'exact source identity fields');tree=(root/'helper-tree.txt').read_text().strip();g=lambda *a:git(source,*a)
    need(g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}').decode().splitlines()==[v['helper'],tree,v['product'],v['productTree']],'direct exact helper/product');need([x for x in g('cat-file','-p',v['helper']).decode().splitlines() if x.startswith('parent ')]==['parent '+v['product']],'sole product parent')
    product=source_paths(source,v['product']);names=sorted(product|{PREFIX+n for n in HELPERS});need((H/'source-and-helper.paths').read_bytes()==('\n'.join(names)+'\n').encode(),'exact native product and helper inventory');rows=[]
    for n in names:
        cur=g('show',v['helper']+':'+n);need((source/n).read_bytes()==cur,'exact checked bytes '+n);rows.append(sha(cur)+'  '+n+'\n')
        if n in product:need(g('show',v['product']+':'+n)==cur,'no helper change to current product '+n)
    pin=pins.read_bytes();need(pin==''.join(rows).encode()==(root/'source-pins.sha256').read_bytes() and (root/'source-check.log').read_text()==''.join(n+': OK\n' for n in names),'all current pinned source rows exact')
    need(sha((H/'verify-r71-shared-views.py').read_bytes())=='9f118370a4f8b80bba4a2a3da91a9b7b8ec7bfe83d4fba8fcf96528f133e6183' and sha((H/'verify-r70-baked-residency.py').read_bytes())=='41975fbc2f5c9bbb1274af1f5dea7be760d1e69e29f5bf196a0a34d173a195a5','frozen two primary guards')
    need(all((root/(n+'.exit')).read_bytes()==b'0\n' for n in STEMS),'all actual current selected exits zero')
    need((root/'synthetic.log').read_text()=='R71_SHARED_VIEW_SYNTHETIC_PASS positives=2 negatives=8; invented evidence only\n','frozen pure parser controls')
    need((root/'terminal.txt').read_text()=='R71_SHARED_VIEW_CORRECTED gpu=0 guard=0 r70gpu=0 r70guard=0\n','literal all actual terminal exits')
    rustc=(root/'rustc.txt').read_text();need(rustc.startswith('rustc 1.101.0 ') and 'release: 1.101.0\n' in rustc and (root/'cargo.txt').read_text().startswith('cargo 1.101.0 '),'actual exact toolchain');icd=(root/'icd-path.txt').read_text().strip();need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==f'{sha((root/"icd.json").read_bytes())}  {icd}\n','actual software Vulkan ICD')
    need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual Mesa inventory')
    old=O['verify'](root/'prior');old70=O70['verify'](root/'r70-prior');need((root/'prior-replayed.json').read_bytes()==dump(old) and (root/'prior-guard.log').read_text()=='R71_OLD_EXACT_REPLAY_PASS 9 66 88\n','literal original R71 replay');need((root/'r70-prior-replayed.json').read_bytes()==dump(old70) and (root/'r70-prior-guard.log').read_text()=='R70_OLD_EXACT_REPLAY_PASS 8 180 202\n','literal original R70 replay')
    oldraw=P['read'](root/'prior/raw');raw=P['read'](root/'raw');current=P['verify']((root/'gpu.log').read_text(),0,raw,'corrected');need(oldraw==raw,'all66 complete exact old/current RGBA');current['priorReceiptSha256']=O['OLD_PRIMARY'];current['all66PriorExact']=True;need((root/'verified.json').read_bytes()==dump(current) and (root/'guard.log').read_text()=='R71_SHARED_VIEW_INDEPENDENT_PASS corrected 0 66\n','literal corrected R71 replay')
    oldraw70=R['read'](root/'r70-prior/raw');raw70=R['read'](root/'r70-raw');current70=R['verify']((root/'r70-gpu.log').read_text(),0,raw70,'corrected');need(oldraw70==raw70,'all180 exact retained R70 old/current RGBA');current70['priorReceiptSha256']=O70['OLD_PRIMARY'];current70['all180PriorExact']=True;need((root/'r70-verified.json').read_bytes()==dump(current70) and (root/'r70-guard.log').read_text()=='R70_BAKED_MIP_INDEPENDENT_PASS corrected 0 180\n','literal retained R70 replay')
    prior={'prior/'+n for n in json.loads((root/'prior/scope-manifest.json').read_bytes())['files']}|{'prior/scope-manifest.json'};prior70={'r70-prior/'+n for n in json.loads((root/'r70-prior/scope-manifest.json').read_bytes())['files']}|{'r70-prior/scope-manifest.json'};raw_paths={'raw/'+n for n in P['names']()}|{'r70-raw/'+n for n in R['names']()};meta={f'{s}.{e}' for s in STEMS for e in ('log','exit')}|{'expected-source.txt','source-identity.txt','helper-tree.txt','source-pins.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','verified.json','prior-replayed.json','r70-verified.json','r70-prior-replayed.json','terminal.txt'}
    need((len(prior),len(prior70),len(raw_paths),len(meta))==(89,203,246,33) and set(files)==prior|prior70|raw_paths|meta and len(files)==571,'complete exact actual evidence inventory')
    return dict(source=v,helperTree=tree,sourcePinsCount=len(names),sourcePinsSha256=sha(pin),nativeProductPaths=len(product),oldRed=9,currentRed=0,exactCurrentRaw=66,retainedR70Raw=180,wholeRawFiles=492,manifestMembers=len(files),primaryReceiptSha256=sha((root/'verified.json').read_bytes()),retainedR70ReceiptSha256=sha((root/'r70-verified.json').read_bytes()),qualification='Actual same-backend software Vulkan complete pixels and logical texture descriptors/uploads; no physical VRAM or speed claim.')
def main():
    p=argparse.ArgumentParser()
    for n in ('root','source','pins','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/'scope-manifest.json' and not a.out.exists(),'fresh actual manifest');files={}
    try:
        for x in a.root.rglob('*'):
            need(not x.is_symlink(),'no evidence symlink')
            if x.is_dir():continue
            need(x.is_file(),'regular evidence');files[x.relative_to(a.root).as_posix()]=file_row(x.read_bytes())
        files=dict(sorted(files.items()));r=dict(verified=True,complete=True,proof=verify(a.root,a.source,a.pins,files),files=files)
    except Exception as e:r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print('R71_SHARED_VIEW_CORRECTED_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
