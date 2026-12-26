#!/usr/bin/env python3
"""Exact test-only source lineage and genuine R73 old whole native GPU proof."""
import argparse,json,os,re,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent;V=runpy.run_path(str(H/'verify-r73-gpu-authored-tangent-backface.py'));need=V['need'];sha=V['sha'];row=V['row'];dump=V['dump']
PREFIX='scripts/r73-gpu-authored-tangent-backface-old/'
CRATES=('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text','tria-wgpu')
EXPLICIT=('AGENTS.md','Cargo.toml','Cargo.lock','rust-toolchain.toml','crates/tria-wgpu/Cargo.lock','crates/tria-wgpu/README.md','docs/CPU_AUTHORED_TANGENT_BACKFACE.md','crates/tria-render/tests/r71_authored_tangent_backface.rs')
FIXTURE='crates/tria-wgpu/tests/r73_gpu_authored_tangent_backface.rs'
FIXTURE_SHA='268adb696a1cd30d03c31857c707b2e87b5b50a0dfb0ce2daf98e33a9f1ea188'
GUARD_SHA='55d079a632041fb691ec1058b545a7df440507570a73c0e206fcca18c69c02c4'
HELPERS=('run-lane.sh','verify-old-manifest.py','verify-r73-gpu-authored-tangent-backface.py','self-test-verifier.py','source-and-helper.paths','source-scope.json')
STEMS=('identity-check','source-check','synthetic','gpu','gpu-guard')
def git(src,*a):return subprocess.check_output(['git','-C',str(src),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def source_paths(src,base):
    roots=[f'crates/{n}/src' for n in CRATES]+['crates/tria-wgpu/shaders']
    p=set(git(src,'ls-tree','-r','--name-only',base,'--',*roots).decode().splitlines());p.update(EXPLICIT);p.update(f'crates/{n}/Cargo.toml' for n in CRATES)
    need(FIXTURE not in p and not git(src,'ls-tree','-r','--name-only',base,'--',FIXTURE,PREFIX).strip(),'new test and helper absent from accepted product');return p
def verify(root,source,pins,files):
    identity=(root/'source-identity.txt').read_text();need(identity==(root/'expected-source.txt').read_text() and (root/'identity-check.log').read_bytes()==b'','literal exact source identity')
    v=dict(x.split('=',1) for x in identity.splitlines());keys={'helper','test','testTree','base','baseTree'}
    need(set(v)==keys and all(re.fullmatch(r'[0-9a-f]{40}',x) for x in v.values()),'exact lineage fields');tree=(root/'helper-tree.txt').read_text().strip();g=lambda *a:git(source,*a)
    need(g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}','HEAD^^','HEAD~2^{tree}').decode().splitlines()==[v['helper'],tree,v['test'],v['testTree'],v['base'],v['baseTree']],'direct helper/test/accepted ancestry')
    for c,p in ((v['helper'],v['test']),(v['test'],v['base'])):need([x for x in g('cat-file','-p',c).decode().splitlines() if x.startswith('parent ')]==['parent '+p],'sole exact direct parents')
    scope=json.loads((H/'source-scope.json').read_bytes());need(all(scope[k]==v[k] for k in ('test','testTree','base','baseTree')),'independently bound exact scope lineage')
    product=source_paths(source,v['base']);names=sorted(product|{FIXTURE}|{PREFIX+n for n in HELPERS})
    need((H/'source-and-helper.paths').read_bytes()==('\n'.join(names)+'\n').encode(),'all exact source/helper inventory');rows=[]
    for n in names:
        b=g('show',v['helper']+':'+n);need((source/n).read_bytes()==b,'literal checked source '+n);rows.append(sha(b)+'  '+n+'\n')
        if n in product:need(g('show',v['base']+':'+n)==g('show',v['test']+':'+n)==b,'unchanged exact accepted native product '+n)
        elif n==FIXTURE:need(sha(b)==FIXTURE_SHA and g('show',v['test']+':'+n)==b,'frozen standalone test only')
    pin=pins.read_bytes();need(pin==''.join(rows).encode()==(root/'source-pins.sha256').read_bytes() and (root/'source-check.log').read_text()==''.join(n+': OK\n' for n in names),'actual source pin checks exact')
    need(sha((H/'verify-r73-gpu-authored-tangent-backface.py').read_bytes())==GUARD_SHA,'frozen independent guard')
    need({n:(root/f'{n}.exit').read_bytes() for n in STEMS}=={n:b'101\n' if n=='gpu' else b'0\n' for n in STEMS},'exact actual intended old exits')
    need((root/'synthetic.log').read_text()=='R73_GPU_TANGENT_SYNTHETIC_PASS positives=2 prior_pairs=1 negatives=11; invented evidence only\n','frozen pure classifier controls')
    need((root/'terminal.txt').read_text()=='R73_GPU_TANGENT_OLD gpu=101 guard=0\n','exact intended terminal')
    rust=(root/'rustc.txt').read_text();need(rust.startswith('rustc 1.101.0 ') and 'release: 1.101.0\n' in rust and (root/'cargo.txt').read_text().startswith('cargo 1.101.0 '),'actual pinned toolchain')
    icd=(root/'icd-path.txt').read_text().strip();need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==f'{sha((root/"icd.json").read_bytes())}  {icd}\n','actual software Vulkan descriptor')
    need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual Mesa inventory')
    raw=V['read'](root/'gpu-raw');r=V['verify']((root/'gpu.log').read_text(),101,raw,'old');rb=(root/'gpu-verified.json').read_bytes()
    need(rb==dump(r) and (root/'gpu-guard.log').read_text()=='R73_GPU_TANGENT_INDEPENDENT_PASS old 15 300\n','literal independent actual primary replay')
    raw_paths={'gpu-raw/'+n for n in V['names']()}
    meta={f'{s}.{e}' for s in STEMS for e in ('log','exit')}|{'expected-source.txt','source-identity.txt','helper-tree.txt','source-pins.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','gpu-verified.json','terminal.txt'}
    need((len(raw_paths),len(meta))==(300,22) and set(files)==raw_paths|meta and len(files)==322,'complete actual old evidence inventory')
    return dict(source=v,helperTree=tree,sourcePinsCount=len(names),sourcePinsSha256=sha(pin),nativeProductPaths=len(product),sourceScope=scope,oldRed=15,healthyRows=45,rawCount=300,rawBytes=300*64*64*4,primaryReceiptSha256=sha(rb),manifestMembers=len(files),qualification='Actual old same-backend software Vulkan ordinary static authored TBN scope; no physical GPU, performance, depth readback, or universal pixel claim.')
def main():
    p=argparse.ArgumentParser()
    for n in ('root','source','pins','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/'scope-manifest.json' and not a.out.exists(),'fresh evidence manifest')
    files={}
    try:
        for x in a.root.rglob('*'):
            need(not x.is_symlink(),'no evidence symlink')
            if x.is_dir():continue
            need(x.is_file(),'regular evidence');files[x.relative_to(a.root).as_posix()]=row(x.read_bytes())
        files=dict(sorted(files.items()));r=dict(verified=True,complete=True,proof=verify(a.root,a.source,a.pins,files),files=files)
    except Exception as e:r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print('R73_GPU_TANGENT_OLD_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
