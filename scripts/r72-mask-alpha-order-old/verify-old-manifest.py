#!/usr/bin/env python3
"""Exact test-only native closure and actual CPU/GPU old MASK proof, including full raw inventory."""
import argparse,json,os,re,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent;V=runpy.run_path(str(H/'verify-r72-mask-alpha-order.py'));need=V['need'];sha=V['sha']
PREFIX='scripts/r72-mask-alpha-order-old/'
CRATES=('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text','tria-wgpu')
EXPLICIT=('AGENTS.md','Cargo.toml','Cargo.lock','rust-toolchain.toml','crates/tria-wgpu/Cargo.lock','crates/tria-wgpu/README.md')
FIXTURE='crates/tria-wgpu/tests/r72_varying_mask_alpha_order.rs'
FIXTURE_SHA='5758c110a01e87990f8921014134a35a65dcdf2a9e224267671e3a6248ae25c5'
GUARD_SHA='7183f0b1f44cad2561f90d8cc3c1c14217615641ac34441fcdecd1372b424c83'
HELPERS=tuple(PREFIX+n for n in ('run-lane.sh','verify-old-manifest.py','verify-r72-mask-alpha-order.py','self-test-verifier.py','source-and-helper.paths'))
STEMS=('identity-check','source-check','synthetic','cpu','cpu-guard','gpu','gpu-guard')
def dump(r):return (json.dumps(r,sort_keys=True,indent=2)+'\n').encode()
def file_row(b):return dict(bytes=len(b),sha256=sha(b))
def git(source,*a):return subprocess.check_output(['git','-C',str(source),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def source_paths(source,base):
    roots=[f'crates/{n}/src' for n in CRATES]+['crates/tria-wgpu/shaders'];p=set(git(source,'ls-tree','-r','--name-only',base,'--',*roots).decode().splitlines());p.update(EXPLICIT);p.update(f'crates/{n}/Cargo.toml' for n in CRATES);need(FIXTURE not in p and not p&set(HELPERS),'exact native product closure');return p
def verify(root,source,pins,files):
    expected=(root/'expected-source.txt').read_text();actual=(root/'source-identity.txt').read_text();keys=('helper','test','testTree','base','baseTree');ls=actual.splitlines();need(actual==expected and actual.endswith('\n') and len(ls)==5 and all(x.startswith(k+'=') and re.fullmatch(r'[0-9a-f]{40}',x.split('=',1)[1]) for k,x in zip(keys,ls)),'exact source identity');need((root/'identity-check.log').read_bytes()==b'','literal identity match');v=dict(x.split('=',1) for x in ls);helper_tree=(root/'helper-tree.txt').read_text().strip();g=lambda *a:git(source,*a)
    need(re.fullmatch(r'[0-9a-f]{40}',helper_tree) and g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}','HEAD^^','HEAD~2^{tree}').decode().splitlines()==[v['helper'],helper_tree,v['test'],v['testTree'],v['base'],v['baseTree']],'direct helper/test/accepted identities')
    need(v['baseTree']=='29e5caf04d22921650b47f0b8840fa7924159c11','exact accepted R71 release V2 product tree');need(not g('ls-tree','-r','--name-only',v['base'],'--',FIXTURE,PREFIX).strip(),'fixture and helper absent at base')
    for c,p in ((v['helper'],v['test']),(v['test'],v['base'])):need([l for l in g('cat-file','-p',c).decode().splitlines() if l.startswith('parent ')]==['parent '+p],'sole direct source parent')
    product=source_paths(source,v['base']);names=sorted(product|{FIXTURE}|set(HELPERS));b=pins.read_bytes();need((H/'source-and-helper.paths').read_bytes()==('\n'.join(names)+'\n').encode(),'exact source and helper inventory');expected_pins=[]
    for n in names:
        current=g('show',v['helper']+':'+n);need((source/n).read_bytes()==current,'exact checked source bytes '+n);expected_pins.append(sha(current)+'  '+n+'\n')
        if n==FIXTURE:need(sha(current)==FIXTURE_SHA and g('show',v['test']+':'+n)==current,'frozen independent test-only fixture')
        elif n in product:need(g('show',v['base']+':'+n)==current==g('show',v['test']+':'+n),'unchanged exact native product '+n)
    need(b==''.join(expected_pins).encode()==(root/'source-pins.sha256').read_bytes() and (root/'source-check.log').read_text()==''.join(n+': OK\n' for n in names),'all actual source checks exact');need(sha((H/'verify-r72-mask-alpha-order.py').read_bytes())==GUARD_SHA,'frozen independent guard')
    raw_names={'cpu-raw/'+n for n in V['names']('cpu')}|{'gpu-raw/'+n for n in V['names']('gpu')};meta={f'{s}.{e}' for s in STEMS for e in ('log','exit')}|{'expected-source.txt','source-identity.txt','helper-tree.txt','source-pins.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','cpu-verified.json','gpu-verified.json','terminal.txt'}
    need(len(raw_names)==124 and len(meta)==27 and set(files)==raw_names|meta and len(files)==151,'complete actual CPU/GPU evidence inventory')
    need({n:(root/f'{n}.exit').read_text() for n in STEMS}=={n:'101\n' if n=='gpu' else '0\n' for n in STEMS},'actual expected guarded old exits');need((root/'synthetic.log').read_text()=='R72_MASK_SYNTHETIC_PASS positives=4 prior_pairs=2 negatives=10; invented evidence only\n','frozen pure evidence controls');need((root/'terminal.txt').read_text()=='R72_MASK_ORDER_OLD cpu=0 cpuguard=0 gpu=101 gpuguard=0\n','exact actual terminal')
    rustc,cargo=(root/'rustc.txt').read_text(),(root/'cargo.txt').read_text();need(rustc.startswith('rustc 1.101.0 ') and 'release: 1.101.0\n' in rustc and cargo.startswith('cargo 1.101.0 '),'actual exact toolchain');icd=(root/'icd-path.txt').read_text().strip();need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==f'{sha((root/"icd.json").read_bytes())}  {icd}\n','actual software Vulkan ICD descriptor');need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual Mesa inventory')
    results={}
    for scope,rc,count,red in (('cpu',0,31,0),('gpu',101,93,6)):
        raw=V['read'](root/f'{scope}-raw',scope);r=V['verify']((root/f'{scope}.log').read_text(),rc,raw,scope,'old');need((root/f'{scope}-verified.json').read_bytes()==dump(r) and (root/f'{scope}-guard.log').read_text()==f'R72_MASK_INDEPENDENT_PASS {scope} old {red} {count}\n','literal independent actual '+scope);results[scope]=dict(rawCount=count,rawBytes=sum(map(len,raw.values())),oldRed=red,primaryReceiptSha256=sha((root/f'{scope}-verified.json').read_bytes()))
    return dict(source=v,helperTree=helper_tree,sourcePinsCount=len(names),sourcePinsSha256=sha(b),nativeProductPaths=len(product),scopes=results,completeRawCount=124,completeRawBytes=124*96*96*4,qualification='Actual native software Vulkan and CPU same-backend exact MASK images, not physical GPU or performance.')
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
    a.out.write_bytes(dump(r));print('R72_MASK_ORDER_OLD_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
