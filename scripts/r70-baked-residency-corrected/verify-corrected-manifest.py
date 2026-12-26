#!/usr/bin/env python3
"""Complete corrected native evidence and exact source/old/current raw join."""
import argparse,hashlib,json,os,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent;P=runpy.run_path(str(H/'verify-r70-baked-residency.py'));O=runpy.run_path(str(H/'replay-old.py'));R=runpy.run_path(str(H/'verify-retained-r69.py'));S=runpy.run_path(str(H/'verify-r70-baked-shared.py'));need=P['need'];sha=P['sha']
PREFIX='scripts/r70-baked-residency-corrected/'
AUX='crates/tria-wgpu/tests/r70_baked_residency_same_frame.rs'
FIXTURE='crates/tria-wgpu/src/r70_baked_level_zero_residency_tests.rs'
CRATES=('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text','tria-wgpu')
EXPLICIT=('AGENTS.md','Cargo.toml','Cargo.lock','rust-toolchain.toml','crates/tria-wgpu/Cargo.lock','crates/tria-wgpu/README.md','docs/GPU_BAKED_LIGHTMAPS.md','crates/tria-wgpu/tests/r69_gpu_baked_lightmap_desired.rs','crates/tria-wgpu/tests/r69_gpu_baked_lightmap_legacy.rs','crates/tria-wgpu/tests/r69_gpu_baked_lightmap_supplement.rs','crates/tria-wgpu/tests/r69_gpu_baked_lightmap_support/mod.rs')
HELPERS=('run-lane.sh','verify-corrected-manifest.py','verify-r70-baked-residency.py','self-test-verifier.py','replay-old.py','verify-r70-baked-shared.py','verify-retained-r69.py','verify-r69-gpu-baked-lightmap.py','verify-r69-baked-supplement.py','r69-accepted-raw-hashes.json','source-and-helper.paths')
STEMS=('identity-check','source-check','synthetic','prior-guard','gpu','guard','r69pure','r69cpu','r69gpu','r69supplement','r69legacy','r69guard','shared','shared-guard')
def git(source,*a):return subprocess.check_output(['git','-C',str(source),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+'\n').encode()
def file_row(b):return dict(bytes=len(b),sha256=sha(b))
def source_paths(source,product):
    roots=[f'crates/{n}/src' for n in CRATES]+['crates/tria-wgpu/shaders'];p=set(git(source,'ls-tree','-r','--name-only',product,'--',*roots).decode().splitlines());p.update(EXPLICIT);p.update(f'crates/{n}/Cargo.toml' for n in CRATES);need(FIXTURE in p and AUX not in p and not git(source,'ls-tree','-r','--name-only',product,'--',AUX,PREFIX).strip(),'frozen native product fixture, helper-only auxiliary and scripts');return p
def verify(root,source,pins,files):
    identity=(root/'source-identity.txt').read_text();need(identity==(root/'expected-source.txt').read_text() and (root/'identity-check.log').read_bytes()==b'','literal exact source identity');v=dict(x.split('=',1) for x in identity.splitlines());need(set(v)=={'helper','product','productTree'} and all(len(x)==40 for x in v.values()),'exact source identity fields');tree=(root/'helper-tree.txt').read_text().strip();g=lambda *a:git(source,*a)
    need(g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}').decode().splitlines()==[v['helper'],tree,v['product'],v['productTree']],'direct helper and normalized product parent');need([x for x in g('cat-file','-p',v['helper']).decode().splitlines() if x.startswith('parent ')]==['parent '+v['product']],'sole product parent')
    product=source_paths(source,v['product']);names=sorted(product|{AUX}|{PREFIX+n for n in HELPERS});need((H/'source-and-helper.paths').read_bytes()==('\n'.join(names)+'\n').encode(),'exact native product and helper inventory');ls=[]
    for n in names:
        cur=g('show',v['helper']+':'+n);need((source/n).read_bytes()==cur,'exact checked bytes '+n);ls.append(sha(cur)+'  '+n+'\n');
        if n in product:need(g('show',v['product']+':'+n)==cur,'no helper changes to native product '+n)
    pin=pins.read_bytes();need(pin==''.join(ls).encode()==(root/'source-pins.sha256').read_bytes() and (root/'source-check.log').read_text()==''.join(n+': OK\n' for n in names),'all current pinned source rows exact')
    need(sha((H/'verify-r70-baked-residency.py').read_bytes())=='41975fbc2f5c9bbb1274af1f5dea7be760d1e69e29f5bf196a0a34d173a195a5','frozen primary guard')
    need(sha((H/'r69-accepted-raw-hashes.json').read_bytes())=='44a129a17779f09cd2c52abb998b12106f5a081a174cecdb18dec66f0929d99f','exact retained accepted R69 complete raw map')
    need(all((root/(n+'.exit')).read_bytes()==b'0\n' for n in STEMS),'all actual current exits zero')
    need((root/'synthetic.log').read_text()=='R70_BAKED_MIP_SYNTHETIC_PASS positives=2 negatives=8; invented evidence only\n','frozen pure parser controls')
    need((root/'terminal.txt').read_text()=='R70_BAKED_CORRECTED gpu=0 guard=0 r69pure=0 r69cpu=0 r69gpu=0 r69supplement=0 r69legacy=0 r69guard=0 shared=0 shared-guard=0\n','literal all actual terminal exits')
    rustc=(root/'rustc.txt').read_text();need(rustc.startswith('rustc 1.101.0 ') and 'release: 1.101.0\n' in rustc and (root/'cargo.txt').read_text().startswith('cargo 1.101.0 '),'actual exact toolchain');icd=(root/'icd-path.txt').read_text().strip();need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==f'{sha((root/"icd.json").read_bytes())}  {icd}\n','actual software Vulkan ICD')
    need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual Mesa package inventory')
    old=O['verify'](root/'prior');need((root/'prior-replayed.json').read_bytes()==dump(old) and (root/'prior-guard.log').read_text()=='R70_OLD_EXACT_REPLAY_PASS 8 180 202\n','literal original independent old replay')
    oldraw=P['read'](root/'prior/raw');raw=P['read'](root/'raw');current=P['verify']((root/'gpu.log').read_text(),0,raw,'corrected');need(oldraw==raw,'all180 complete old/current RGBA exact');current['priorReceiptSha256']=O['OLD_PRIMARY'];current['all180PriorExact']=True;need((root/'verified.json').read_bytes()==dump(current) and (root/'guard.log').read_text()=='R70_BAKED_MIP_INDEPENDENT_PASS corrected 0 180\n','literal actual corrected primary replay')
    retained=R['verify'](root);need((root/'r69-verified.json').read_bytes()==dump(retained) and (root/'r69guard.log').read_text()=='R70_RETAINED_R69_PASS 429\n','literal retained full replay')
    shared=S['verify']((root/'shared.log').read_text(),0,root/'shared-raw','corrected');need((root/'shared-verified.json').read_bytes()==dump(shared) and (root/'shared-guard.log').read_text()=='R70_SHARED_INDEPENDENT_PASS corrected 27\n','literal shared-Arc auxiliary replay')
    prior={'prior/'+n for n in json.loads((root/'prior/scope-manifest.json').read_bytes())['files']}|{'prior/scope-manifest.json'}
    raw_paths={'raw/'+n for n in P['names']()}|{'shared-raw/'+n for n in S['names']()}|{('r69-'+('supplement-raw' if k=='supplement' else k+'-raw')+'/'+n) for k,group in retained['raw'].items() for n in group}
    meta={f'{s}.{e}' for s in STEMS for e in ('log','exit')}|{'expected-source.txt','source-identity.txt','helper-tree.txt','source-pins.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','verified.json','prior-replayed.json','r69-verified.json','shared-verified.json','terminal.txt'}
    need((len(prior),len(raw_paths),len(meta))==(203,636,43) and set(files)==prior|raw_paths|meta,'complete exact actual evidence inventory')
    return dict(source=v,helperTree=tree,sourcePinsCount=len(names),sourcePinsSha256=sha(pin),nativeProductPaths=len(product),oldRed=8,currentRed=0,priorRaw=180,exactCurrentRaw=180,retainedR69Raw=429,sharedRaw=27,wholeRawFiles=816,manifestMembers=len(files),primaryReceiptSha256=sha((root/'verified.json').read_bytes()),retainedReceiptSha256=sha((root/'r69-verified.json').read_bytes()),sharedReceiptSha256=sha((root/'shared-verified.json').read_bytes()),qualification='Actual same-backend native software Vulkan complete pixels and logical texture descriptors; no physical VRAM or speed claim.')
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
    a.out.write_bytes(dump(r));print('R70_BAKED_CORRECTED_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
