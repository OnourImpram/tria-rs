#!/usr/bin/env python3
"""Exact normalized R99 closest-surface source; no source mutation or native execution."""
import hashlib,json,os,pathlib,subprocess
P=pathlib.Path(__file__).resolve().parent
R=pathlib.Path.cwd()
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:dict(bytes=len(b),sha256=H(b))
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
BASE='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6'
BASE_TREE='acf18318eb029c753c62fce635bb7348dee7d4f6'
CANON='5134efd9b883f93dea8a60bb6629c37dfccf39ee'
CANON_TREE='3c7f7c348218fc70bccb0d522f438f1f5fbedce0'
OLD_HELPER='a232e404c98605c06f14fa53a438f551a423cea3'
OLD_TREE='d4c227a924414aba084e4178be423a6706bee7ad'
OLD_OWNER='scripts/r99-closest-surface-pruning-old'
PRODUCT='crates/tria-geometry/src/bvh/closest_surface.rs'
FIXTURE='crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs'
OLD_SOURCE_PIN={'bytes':63097,'sha256':'c9e9cc95df39437356cee5b3105f7a57934c46836b40b618e0c430564e7d5074'}
OLD_VERIFIER_PIN={'bytes':10084,'sha256':'7841340fc4ccf833cfdaf2033f4cf74a3dd4e3eea06da29d7f47821be6c6189d'}
PRODUCT_PIN={'path':PRODUCT,'mode':'100644','bytes':22862,'sha256':'1f4d1489039271eff4b313838bd1e850cee496e7cdc3faa45d175008142ed5a8','blob':'91ed90a23ed58aa4949028d4d9eac106cd911e6f'}
ROOT_NAMES={'verify.sh','formatter-rows.json','formatter-receipt.json','old-independent-ledger.json','product-preformat-map.json'}
def need(c,msg):
    if not c:raise AssertionError(msg)
env=os.environ|dict(GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0')
def git(*a):return subprocess.check_output(['git',*a],cwd=R,env=env)
def identity(ref,tree,parents):
    b=git('cat-file','commit',ref);lines=b.split(b'\n\n',1)[0].splitlines()
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==ref and lines[0]==b'tree '+tree.encode() and [x[7:].decode()for x in lines if x.startswith(b'parent ')]==parents,'exact Git identity '+ref)
    return dict(commit=ref,tree=tree,parents=parents,raw=pin(b))
def selected(n):
    return n in ('Cargo.toml','Cargo.lock','rust-toolchain.toml')or n.startswith(('crates/tria-geometry/','crates/tria-math/','scripts/r99-closest-surface-pruning/'))
def rows(ref,disk=False):
    out=[]
    for x in git('ls-tree','-rz',ref).decode().strip('\0').split('\0'):
        meta,n=x.split('\t',1);mode,kind,bid=meta.split()
        if not selected(n):continue
        b=git('show',ref+':'+n)
        need(kind=='blob' and mode in ('100644','100755') and blob(b)==bid,'exact focused Git blob '+n)
        if disk:
            p=R/n;need(p.is_file()and not p.is_symlink()and p.resolve()==p and p.read_bytes()==b and bool(p.stat().st_mode&0o111)==(mode=='100755'),'exact focused disk/mode '+n)
        out.append(dict(path=n,mode=mode,blob=bid,**pin(b)))
    return sorted(out,key=lambda x:x['path'])
def by_path(rows):return {r['path']:r for r in rows}
def delta(a,b):
    aa=by_path(a);bb=by_path(b);need(set(aa)==set(bb),'same complete focused source closure')
    return sorted(n for n in aa if aa[n]!=bb[n])
def old_source():
    b=(P/'prior-source-pins.json').read_bytes();v=(P/'prior-verify.py').read_bytes()
    need(pin(b)==OLD_SOURCE_PIN and pin(v)==OLD_VERIFIER_PIN,'exact previously admitted old owner bytes')
    need(b==git('show',OLD_HELPER+':'+OLD_OWNER+'/source-pins.json') and v==git('show',OLD_HELPER+':'+OLD_OWNER+'/verify.py'),'actual old helper source object, not relabelled')
    old=json.loads(b)
    need(old['base']==BASE and old['baseTree']==BASE_TREE and old['canonical']==CANON and old['canonicalTree']==CANON_TREE,'old canonical/source anchor')
    need(rows(BASE)==old['baseRows'] and rows(CANON)==old['currentRows']==rows(OLD_HELPER),'exact all old focused source114/117')
    return old
def formatter_rows(raw,pre,norm):
    allrows=json.loads(raw);need(isinstance(allrows,list),'root actual formatter row list')
    d={}
    for row in allrows:
        n=row['path'];need(n not in d,'unique actual formatter path')
        d[n]=row
    p=by_path(pre);q=by_path(norm);changed=delta(pre,norm)
    selected_rows=[]
    for n in sorted(set(d)&set(p)):
        f=d[n];a=p[n];b=q[n]
        need(f['before']==a['sha256'] and f['after']==b['sha256'] and f['before_bytes']==a['bytes'] and f['after_bytes']==b['bytes'] and f['before_blob']==a['blob'] and f['after_blob']==b['blob'] and f['changed']==(a!=b),'literal actual formatter focus '+n)
        selected_rows.append(f)
    need(set(changed)=={x['path']for x in selected_rows if x['changed']} and set(changed)<={PRODUCT,FIXTURE},'no other formatter changes to owning source')
    need({PRODUCT,FIXTURE}<=set(d),'actual formatter includes product and frozen fixture')
    return selected_rows
def verify():
    mr=(P/'source-pins.json').read_bytes();m=json.loads(mr)
    need(m['status']=='BOUND' and m['schema']=='r99-closest-surface-corrected-source-v1','unbound corrected source fails closed')
    old=old_source();base=m['acceptedMain'];c=m['canonical'];prior=m['oldHelper'];pre=m['preformat'];norm=m['normalized']
    need(base['commit']==BASE and base['tree']==BASE_TREE and c==dict(commit=CANON,tree=CANON_TREE,parent=BASE)and prior==dict(commit=OLD_HELPER,tree=OLD_TREE,parent=CANON),'exact admitted lineage')
    bi=identity(BASE,BASE_TREE,base['parents']);ci=identity(CANON,CANON_TREE,[BASE]);oi=identity(OLD_HELPER,OLD_TREE,[CANON])
    pi=identity(pre['commit'],pre['tree'],[CANON]);ni=identity(norm['commit'],norm['tree'],[pre['commit']])
    head=git('rev-parse','HEAD').decode().strip();need(head==os.environ.get('GITHUB_SHA') and not git('status','--porcelain','--untracked-files=all'),'clean exact hosted helper')
    hi=identity(head,git('rev-parse','HEAD^{tree}').decode().strip(),[norm['commit']])
    root=R/'scripts/r99-corrected-root';ev=m['rootEvidence'];need(ROOT_NAMES<=set(ev),'all root original admission, product and formatter evidence pins')
    for n,p in ev.items():
        need(pathlib.Path(n).name==n and pin((root/n).read_bytes())==p,'literal actual root evidence '+n)
    can=rows(CANON);pr=rows(pre['commit']);no=rows(norm['commit'],True)
    need(can==old['currentRows'] and len(can)==len(pr)==len(no)==117 and rows(head,True)==no,'exact complete focused current Git/disk source')
    need(pr==m['preformatRows'] and no==m['normalizedRows'] and delta(can,pr)==[PRODUCT] and by_path(pr)[PRODUCT]==PRODUCT_PIN==m['productPreformat'],'sole exact approved product preformat edit')
    need(formatter_rows((root/'formatter-rows.json').read_bytes(),pr,no)==m['formatterFocusedRows'],'all exact formatter focused rows')
    need((P/'retained.json').read_bytes()==git('show',OLD_HELPER+':'+OLD_OWNER+'/retained.json') and (P/'retained-oracle.py').read_bytes()==git('show',OLD_HELPER+':'+OLD_OWNER+'/retained-oracle.py'),'literal old adjacent models')
    return dict(schema=m['schema'],base=bi,canonical=ci,oldHelper=oi,preformat=pi,normalized=ni,helper=hi,baseRows=len(old['baseRows']),canonicalRows=len(can),preformatRows=len(pr),normalizedRows=len(no),focusedBytes=sum(x['bytes']for x in no),preformatFocusedDelta=delta(can,pr),formatterFocusedDelta=delta(pr,no),formatterFocusedRows=m['formatterFocusedRows'],rootEvidence=ev,sourcePinSHA=H(mr),priorSourcePinSHA=OLD_SOURCE_PIN['sha256'])
if __name__=='__main__':print(json.dumps(verify(),indent=2,sort_keys=True))
