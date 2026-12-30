#!/usr/bin/env python3
"""R97 focused old physics source identity, unbound templates cannot certify actual."""
import argparse, hashlib, json, os, re, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'source-pins.json').read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(repo,*a):
    return subprocess.check_output(['git','-C',str(repo),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def txt(repo,*a):return git(repo,*a).decode().strip()
def commit(repo,c,t,parents=None):
    assert re.fullmatch(r'[0-9a-f]{40}',c) and re.fullmatch(r'[0-9a-f]{40}',t)
    b=git(repo,'cat-file','commit',c);assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
    hdr=b.split(b'\n\n',1)[0].splitlines();assert hdr[0]==b'tree '+t.encode()
    q=[x[7:].decode()for x in hdr if x.startswith(b'parent ')]
    if parents is not None:assert q==parents
    return dict(commit=c,tree=t,parents=q)
def snap(repo,ref):
    raw=git(repo,'ls-tree','-r','-z',ref,'--',*P['focus']);rows={}
    for row in raw.rstrip(b'\0').split(b'\0'):
        a,n=row.split(b'\t');mode,typ,oid=a.decode().split();path=n.decode()
        assert mode=='100644' and typ=='blob' and path not in rows
        b=git(repo,'show',ref+':'+path);assert blob(b)==oid
        rows[path]=dict(mode=mode,blob=oid,**info(b))
    return dict(closure=dict(entries=len(rows),**info(raw)),files=rows)
def projected():
    old=P['baseScope'];f=P['fixture'];assert len(old['files'])==124 and f['path'] not in old['files']
    rows={**old['files'],f['path']:{k:v for k,v in f.items()if k!='path'}}
    raw=b''.join(f'{v["mode"]} blob {v["blob"]}\t{n}'.encode()+b'\0'for n,v in sorted(rows.items()))
    result=dict(closure=dict(entries=len(rows),**info(raw)),files=rows)
    assert len(rows)==125 and result['closure']==P['projectedCanonicalClosure']
    return result
def check_file(repo,n,v,ref):
    b=git(repo,'show',ref+':'+n);p=repo/n
    assert p.is_file() and not p.is_symlink() and p.read_bytes()==b and dict(mode='100644',blob=blob(b),**info(b))==v,n
def predict(repo,fixture=None):
    base=commit(repo,P['base'],P['baseTree'],P['baseParents']);assert txt(repo,'rev-parse','HEAD')==base['commit']
    assert not git(repo,'status','--porcelain','--untracked-files=all')
    assert snap(repo,base['commit'])==P['baseScope']
    for n,v in P['baseScope']['files'].items():check_file(repo,n,v,base['commit'])
    if fixture is not None:
        f=P['fixture'];b=fixture.read_bytes();assert dict(mode='100644',blob=blob(b),**info(b))=={k:v for k,v in f.items()if k!='path'}
    return dict(classification='PREDICTED_SCOPE_ONLY_NO_ACTUAL_OR_MAIN_ADMISSION',base=base,baseScope=P['baseScope']['closure'],canonicalScope=projected()['closure'])
def verify(repo):
    assert P['status']=='bound_exact_accepted_main_and_canonical','unbound cannot claim actual'
    base=commit(repo,P['base'],P['baseTree'],P['baseParents'])
    canonical=commit(repo,P['canonical'],P['canonicalTree'],[base['commit']])
    head=txt(repo,'rev-parse','HEAD');assert head==os.environ['GITHUB_SHA']
    helper=commit(repo,head,txt(repo,'rev-parse','HEAD^{tree}'),[canonical['commit']])
    assert not git(repo,'status','--porcelain','--untracked-files=no')
    wanted=projected()
    assert snap(repo,base['commit'])==P['baseScope'] and snap(repo,canonical['commit'])==snap(repo,head)==wanted
    assert git(repo,'diff','--name-status',base['commit'],canonical['commit'],'--',*P['focus']).decode().splitlines()==['A\t'+P['fixture']['path']]
    for n,v in wanted['files'].items():
        check_file(repo,n,v,head)
        assert git(repo,'show',canonical['commit']+':'+n)==git(repo,'show',head+':'+n)
    return dict(classification='actual_r97_center_impulse_old_exact_focused_source',chain=[base,canonical,helper],scope=wanted,threeJsPhysicsCounterpart=False,priorScope='current same-host retained R73/R26/R96 controls from exact accepted source; historical R96 compact raw pins joined, no historical original archive reread')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--predict',action='store_true');a.add_argument('--repo',type=Path,default=Path.cwd());a.add_argument('--fixture',type=Path);p=a.parse_args()
    assert p.predict or p.fixture is None
    print(json.dumps(predict(p.repo.resolve(),p.fixture)if p.predict else verify(p.repo.resolve()),sort_keys=True,indent=2))
