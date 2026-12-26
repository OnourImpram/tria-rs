#!/usr/bin/env python3
"""Complete actual corrected R72 native proof: immutable old, current full RGBA, retained GPU and strict source controls."""
import argparse,json,os,re,runpy,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
V=runpy.run_path(str(H/'verify-r72-mask-alpha-order.py'));O=runpy.run_path(str(H/'replay-r72-old.py'));R=runpy.run_path(str(H/'verify-retained.py'));need=V['need'];sha=V['sha']
PREFIX='scripts/r72-mask-alpha-order-corrected/'
CRATES=('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text','tria-wgpu')
EXPLICIT=('AGENTS.md','Cargo.toml','Cargo.lock','rust-toolchain.toml','crates/tria-wgpu/Cargo.lock','crates/tria-wgpu/README.md','docs/GPU_MASK_ALPHA_THRESHOLD.md','crates/tria-wgpu/tests/r72_varying_mask_alpha_order.rs','crates/tria-wgpu/tests/r19_exact_alpha_gpu.rs','crates/tria-wgpu/tests/wave0_webgl2_spike.rs')
HELPERS=('run-lane.sh','verify-corrected-manifest.py','verify-r72-mask-alpha-order.py','self-test-verifier.py','replay-r72-old.py','verify-retained.py','retained-inventory.json','normalized-scope.json','source-and-helper.paths')
STEMS=('identity-check','source-check','synthetic','prior-guard','cpu','cpu-guard','gpu','gpu-guard','r19','lib','wave0','retained-guard')
GUARD_SHA='7183f0b1f44cad2561f90d8cc3c1c14217615641ac34441fcdecd1372b424c83'
def git(source,*a):return subprocess.check_output(['git','-C',str(source),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def source_paths(source,product):
    roots=[f'crates/{n}/src' for n in CRATES]+['crates/tria-wgpu/shaders'];p=set(git(source,'ls-tree','-r','--name-only',product,'--',*roots).decode().splitlines());p.update(EXPLICIT);p.update(f'crates/{n}/Cargo.toml' for n in CRATES)
    need(not git(source,'ls-tree','-r','--name-only',product,'--',PREFIX).strip(),'helper-only scripts absent from product');return p
def verify(root,source,pins,files):
    identity=(root/'source-identity.txt').read_text();need(identity==(root/'expected-source.txt').read_text() and (root/'identity-check.log').read_bytes()==b'','literal source identity');v=dict(x.split('=',1) for x in identity.splitlines())
    need(set(v)=={'helper','product','productTree'} and all(re.fullmatch(r'[0-9a-f]{40}',x) for x in v.values()),'exact source identity fields');tree=(root/'helper-tree.txt').read_text().strip();g=lambda *a:git(source,*a)
    need(g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}').decode().splitlines()==[v['helper'],tree,v['product'],v['productTree']],'exact helper/normalized product')
    need([x for x in g('cat-file','-p',v['helper']).decode().splitlines() if x.startswith('parent ')]==['parent '+v['product']],'sole direct product parent')
    norm=json.loads((H/'normalized-scope.json').read_bytes());need(norm['product']==v['product'] and norm['productTree']==v['productTree'] and norm['oldTest']==O['SOURCE']['test'],'independently normalized scope source pins')
    alias=norm['v1SourceAlias']
    need(alias==dict(priorProduct='6a3780d0ab6e2833c5ecc208707b63fa663c771c',priorTree='5ff561ed33390800b1a9ad3131e17ce6afd556ae',paths=213,unchanged=212,changed='crates/tria-assets/src/image_decoders.rs',priorSha256='dd22002a59a35256b127eed18361067d2472f983904d506bdb4a5c252570e7fd',currentSha256='57b03a226f82757221e71ed5a380eb5fce897d0ee8ebe8ca0f802b75a852008c',u8EquivalentCases=256),'exact independently bound V2 alias')
    need(sha((source/alias['changed']).read_bytes())==alias['currentSha256'],'literal V2 asset source')
    product=source_paths(source,v['product']);names=sorted(product|{PREFIX+n for n in HELPERS});need((H/'source-and-helper.paths').read_bytes()==('\n'.join(names)+'\n').encode(),'exact native source/helper inventory');rows=[]
    for n in names:
        cur=g('show',v['helper']+':'+n);need((source/n).read_bytes()==cur,'exact checked bytes '+n);rows.append(sha(cur)+'  '+n+'\n')
        if n in product:need(g('show',v['product']+':'+n)==cur,'helper unchanged normalized product '+n)
    for n,r in norm['exactScopeFiles'].items():need(n in product and row((source/n).read_bytes())==r,'exact normalized scope file '+n)
    pin=pins.read_bytes();need(pin==''.join(rows).encode()==(root/'source-pins.sha256').read_bytes() and (root/'source-check.log').read_text()==''.join(n+': OK\n' for n in names),'all actual source pin checks exact')
    need(sha((H/'verify-r72-mask-alpha-order.py').read_bytes())==GUARD_SHA,'frozen primary guard')
    need(all((root/f'{n}.exit').read_bytes()==b'0\n' for n in STEMS),'all actual corrected and retained selected exits zero')
    need((root/'synthetic.log').read_text()=='R72_MASK_SYNTHETIC_PASS positives=4 prior_pairs=2 negatives=10; invented evidence only\n','frozen synthetic controls')
    need((root/'terminal.txt').read_text()=='R72_MASK_ORDER_CORRECTED cpu=0 cpuguard=0 gpu=0 gpuguard=0 r19=0 lib=0 wave0=0 retainedguard=0\n','exact all selected terminal')
    rustc=(root/'rustc.txt').read_text();need(rustc.startswith('rustc 1.101.0 ') and 'release: 1.101.0\n' in rustc and (root/'cargo.txt').read_text().startswith('cargo 1.101.0 '),'actual pinned toolchain');icd=(root/'icd-path.txt').read_text().strip()
    need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==f'{sha((root/"icd.json").read_bytes())}  {icd}\n','actual software Vulkan ICD')
    need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual Mesa inventory')
    old=O['verify'](root/'prior');need((root/'prior-replayed.json').read_bytes()==dump(old) and (root/'prior-guard.log').read_text()=='R72_MASK_OLD_EXACT_REPLAY_PASS 6 124 151\n','literal independently replayed old actual')
    scopes={}
    for scope,count,changes in (('cpu',31,0),('gpu',93,6)):
        oldraw=V['read'](root/f'prior/{scope}-raw',scope);oldb=(root/f'prior/{scope}-verified.json').read_bytes();oldreceipt=json.loads(oldb)
        raw=V['read'](root/f'{scope}-raw',scope);r=V['verify']((root/f'{scope}.log').read_text(),0,raw,scope,'corrected')
        r.update(V['prior_compare'](oldraw,oldreceipt,raw,r));r['priorReceiptSha256']=sha(oldb)
        need(r['rawCount']==count and r['changedRawCount']==changes and r['unchangedRawCount']==count-changes,'exact corrected full inventory '+scope)
        rb=(root/f'{scope}-verified.json').read_bytes();need(rb==dump(r) and (root/f'{scope}-guard.log').read_text()==f'R72_MASK_INDEPENDENT_PASS {scope} corrected 0 {count}\n','literal independently replayed corrected '+scope)
        scopes[scope]=dict(rawCount=count,oldRed=0 if scope=='cpu' else 6,currentRed=0,changedRawCount=changes,unchangedRawCount=count-changes,primaryReceiptSha256=sha(rb),priorReceiptSha256=sha(oldb))
    retained=R['verify'](root,source);need((root/'retained-verified.json').read_bytes()==dump(retained) and (root/'retained-guard.log').read_text()=='R72_MASK_RETAINED_PASS r19=4 comparisons=85 lib=63 ignored=40 wave0=10 tier1=24\n','literal retained actual strict proof')
    prior={'prior/'+n for n in json.loads((root/'prior/scope-manifest.json').read_bytes())['files']}|{'prior/scope-manifest.json'}
    raw_paths={'cpu-raw/'+n for n in V['names']('cpu')}|{'gpu-raw/'+n for n in V['names']('gpu')}
    meta={f'{s}.{e}' for s in STEMS for e in ('log','exit')}|{'expected-source.txt','source-identity.txt','helper-tree.txt','source-pins.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','cpu-verified.json','gpu-verified.json','prior-replayed.json','retained-verified.json','terminal.txt'}
    need((len(prior),len(raw_paths),len(meta))==(152,124,39) and set(files)==prior|raw_paths|meta and len(files)==315,'complete exact original/current/retained evidence inventory')
    return dict(source=v,helperTree=tree,normalizedScope=norm,sourcePinsCount=len(names),sourcePinsSha256=sha(pin),nativeProductPaths=len(product),prior=old,scopes=scopes,wholeRawFiles=248,wholeRawBytes=9142272,changedCurrentRaw=6,unchangedCurrentRaw=118,retainedComparisons=85,retainedStrictReceiptSha256=sha((root/'retained-verified.json').read_bytes()),manifestMembers=len(files),qualification='Actual native software Vulkan and CPU exact scoped MASK images; prior old retained unchanged and current six intended endpoint changes. No physical GPU or speed claim.')
def main():
    p=argparse.ArgumentParser()
    for n in ('root','source','pins','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/'scope-manifest.json' and not a.out.exists(),'fresh actual manifest');files={}
    try:
        for x in a.root.rglob('*'):
            need(not x.is_symlink(),'no evidence symlink')
            if x.is_dir():continue
            need(x.is_file(),'regular evidence');files[x.relative_to(a.root).as_posix()]=row(x.read_bytes())
        files=dict(sorted(files.items()));r=dict(verified=True,complete=True,proof=verify(a.root,a.source,a.pins,files),files=files)
    except Exception as e:r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print('R72_MASK_ORDER_CORRECTED_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
