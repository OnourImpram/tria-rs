#!/usr/bin/env python3
"""Exact corrected candidate source, old artifact and actual full evidence join."""
import argparse,json,os,re,runpy,subprocess,sys,tempfile
from pathlib import Path
H=Path(__file__).resolve().parent;V=runpy.run_path(str(H/'verify-r73-gpu-authored-tangent-backface.py'));need=V['need'];sha=V['sha'];row=V['row'];dump=V['dump']
PREFIX='scripts/r73-gpu-authored-tangent-backface-corrected/'
STEMS=('identity-check','source-check','synthetic','old-replay','gpu','gpu-guard','lib','wave0','r55','r55-private','r69','r69-supp','r72-cpu','r72-gpu','retained')
def git(src,*a):return subprocess.check_output(['git','-C',str(src),*a],env={**os.environ,'GIT_SHALLOW_FILE':'/dev/null'})
def verify(root,source,old_source,files):
    identity=(root/'source-identity.txt').read_text();need(identity==(root/'expected-source.txt').read_text() and (root/'identity-check.log').read_bytes()==b'','literal direct source identity')
    v=dict(x.split('=',1) for x in identity.splitlines());need(set(v)=={'helper','product','productTree','test','testTree','base','baseTree'} and all(re.fullmatch(r'[0-9a-f]{40}',x) for x in v.values()),'exact source fields')
    scope=json.loads((H/'source-scope.json').read_bytes());need(all(scope[k]==v[k] for k in ('product','productTree','test','testTree','base','baseTree')),'bound source scope')
    tree=(root/'helper-tree.txt').read_text().strip();g=lambda *a:git(source,*a)
    need(g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD~1^{tree}','HEAD^^','HEAD~2^{tree}','HEAD^^^','HEAD~3^{tree}').decode().splitlines()==[v['helper'],tree,v['product'],v['productTree'],v['test'],v['testTree'],v['base'],v['baseTree']],'direct helper/product/test/accepted lineage')
    for a,b in ((v['helper'],v['product']),(v['product'],v['test']),(v['test'],v['base'])):need([x for x in g('cat-file','-p',a).decode().splitlines() if x.startswith('parent ')]==['parent '+b],'sole direct parent')
    names=(H/'source-and-helper.paths').read_text().splitlines();need(names==sorted(set(names)) and len(names)==scope['sourcePinCount'],'exact source pin inventory')
    rows=[]
    for n in names:
        b=g('show',v['helper']+':'+n);need((source/n).read_bytes()==b,'literal current tracked '+n);rows.append(sha(b)+'  '+n+'\n')
        if not n.startswith(PREFIX):need(g('show',v['product']+':'+n)==b,'exact normalized product '+n)
    pin=(H/'source-and-helper.sha256').read_bytes();need(pin==''.join(rows).encode()==(root/'source-pins.sha256').read_bytes() and (root/'source-check.log').read_text()==''.join(n+': OK\n' for n in names),'actual source pin checks')
    for n in scope['retainedSource']:
        need(n in names and g('show',v['base']+':'+n)==g('show',v['product']+':'+n),'literal accepted retained fixture '+n)
    need({n:(root/(n+'.exit')).read_bytes() for n in STEMS}=={n:b'0\n' for n in STEMS},'all actual zero exit')
    need((root/'terminal.txt').read_text()=='R73_GPU_TANGENT_CORRECTED gpu=0 guard=0 retained=0\n','exact actual terminal')
    need((root/'synthetic.log').read_text()=='R73_GPU_TANGENT_SYNTHETIC_PASS positives=2 prior_pairs=1 negatives=11; invented evidence only\n','frozen synthetic controls')
    rust=(root/'rustc.txt').read_text();need(rust.startswith('rustc 1.101.0 ') and 'release: 1.101.0\n' in rust and (root/'cargo.txt').read_text().startswith('cargo 1.101.0 '),'pinned actual toolchain')
    icd=(root/'icd-path.txt').read_text().strip();need(icd.startswith('/usr/share/vulkan/icd.d/lvp_icd') and icd.endswith('.json') and (root/'icd.sha256').read_text()==f'{sha((root/"icd.json").read_bytes())}  {icd}\n','actual software Vulkan descriptor')
    need(all(k in (root/'mesa.txt').read_text() for k in ('mesa-vulkan-drivers','libvulkan1','libgl1-mesa-dri')),'actual Mesa inventory')
    # Independently replay actual same old members, frozen old and corrected primary.
    prior=root/'prior';old_manifest=(prior/'scope-manifest.json').read_bytes();need(sha(old_manifest)=='88de9e63e31e5dd3f77f672a2f246f2a693d4ca0e7ff905519eec5a4f9555049','exact accepted old manifest')
    oldfiles={n.removeprefix('prior/'):r for n,r in files.items() if n.startswith('prior/') and n!='prior/scope-manifest.json'}
    om=json.loads(old_manifest);need(oldfiles==om['files'],'all322 accepted old members exact')
    oldguard=runpy.run_path(str(old_source/'scripts/r73-gpu-authored-tangent-backface-old/verify-old-manifest.py'));oldproof=oldguard['verify'](prior,old_source,old_source/'scripts/r73-gpu-authored-tangent-backface-old/source-and-helper.sha256',oldfiles);need(oldproof==om['proof'],'literal old manifest replay')
    oldraw=V['read'](prior/'gpu-raw');oldreceipt=(prior/'gpu-verified.json').read_bytes();need(sha(oldreceipt)=='f4eeee1b124cf3648b80c38933d1eb0d0950fb7e16d421ecd232bfc731a9b6cf','exact historical old primary')
    r=V['verify']((root/'gpu.log').read_text(),0,V['read'](root/'gpu-raw'),'corrected');r.update(V['compare_prior'](oldraw,json.loads(oldreceipt),V['read'](root/'gpu-raw'),r));r['priorReceiptSha256']=sha(oldreceipt)
    rb=(root/'gpu-verified.json').read_bytes();need(rb==dump(r) and (root/'gpu-guard.log').read_text()=='R73_GPU_TANGENT_INDEPENDENT_PASS corrected 0 300\n','literal corrected primary complete replay')
    with tempfile.TemporaryDirectory() as temp:
        rr=Path(temp)/'retained.json';q=subprocess.run([sys.executable,'-B',str(H/'verify-retained.py'),'--root',str(root),'--out',str(rr)],capture_output=True,check=True)
        need(rr.read_bytes()==(root/'retained-verified.json').read_bytes() and q.stdout==(root/'retained.log').read_bytes(),'literal retained complete replay')
    # All original old payload, corrected buffers and retained images, plus exact metadata.
    raw_counts={'prior/':323,'gpu-raw/':300,'r55-raw/':72,'r69-raw/':273,'r69-supp-raw/':36,'r72-cpu-raw/':31,'r72-gpu-raw/':93}
    for n,c in raw_counts.items():need(sum(k.startswith(n) for k in files)==c,'complete evidence inventory '+n)
    meta={f'{s}.{e}' for s in STEMS for e in ('log','exit')}|{'expected-source.txt','source-identity.txt','helper-tree.txt','source-pins.sha256','icd-path.txt','icd.sha256','icd.json','rustc.txt','cargo.txt','mesa.txt','gpu-verified.json','old-replayed.json','retained-verified.json','terminal.txt'}
    need({n for n in files if not any(n.startswith(p) for p in raw_counts)}==meta and len(meta)==44 and len(files)==1172,'complete metadata and actual raw manifest')
    return dict(source=v,helperTree=tree,sourcePinsCount=len(names),sourcePinsSha256=sha(pin),oldPrimarySha256=sha(oldreceipt),correctedPrimarySha256=sha(rb),retainedReceiptSha256=sha((root/'retained-verified.json').read_bytes()),changed=30,unchanged=270,rawCompleteCounts=raw_counts,manifestMembers=len(files),qualification='Actual same-backend software Vulkan exact scoped primary and retained current controls; no physical GPU or performance claim.')
def main():
    p=argparse.ArgumentParser()
    for n in ('root','source','old-source','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();need(a.root.is_dir() and not a.root.is_symlink() and a.out==a.root/'scope-manifest.json' and not a.out.exists(),'fresh evidence')
    files={}
    try:
        for x in a.root.rglob('*'):
            need(not x.is_symlink(),'no evidence symlink')
            if x.is_dir():continue
            need(x.is_file(),'regular evidence');files[x.relative_to(a.root).as_posix()]=row(x.read_bytes())
        files=dict(sorted(files.items()));r=dict(verified=True,complete=True,proof=verify(a.root,a.source,a.old_source,files),files=files)
    except Exception as e:r=dict(verified=False,complete=False,error=str(e),files=files)
    a.out.write_bytes(dump(r));print('R73_GPU_TANGENT_CORRECTED_MANIFEST',r['verified'],len(files));return 0 if r['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
