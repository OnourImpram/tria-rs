#!/usr/bin/env python3
"""Require exact V2 lineage, direct normalized focus, actual formatter and old V1 raw join."""
import argparse,hashlib,json,os,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'current-pins.json').read_bytes())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
C=json.loads((HERE/'old-v1-to-v2-carry.json').read_bytes())
H=runpy.run_path(str(HERE/'historical'/'verify-source.py'))
V=runpy.run_path(str(HERE/'verify-prior.py'))
info,blob,git,text,snap,commit=(H[k]for k in ('info','blob','git','text','snap','commit'))
def exact(repo,entry):
    return commit(repo,entry['commit'],entry['tree'],entry['parents'])
def delta(a,b):
    assert set(a['files'])==set(b['files'])
    return sorted(k for k in a['files']if a['files'][k]!=b['files'][k])
def read(repo,n):
    p=repo/n;assert p.is_file()and not p.is_symlink()and p.resolve()==p,n
    return p.read_bytes()
def verify(repo,prior,head=None):
    assert P['status']=='bound_exact_formatter_normalized','refuse unbound prospective helper'
    base,v1,v2=(P[k]for k in ('acceptedBase','canonicalV1','canonicalV2'))
    pre,norm=(P[k]for k in ('preformat','normalized'))
    chain=[exact(repo,x)for x in (base,v1,v2,pre,norm)]
    assert v1['parents']==[base['commit']]and v2['parents']==[v1['commit']]and pre['parents']==[v2['commit']]and norm['parents']==[pre['commit']]
    current=text(repo,'rev-parse','HEAD');tree=text(repo,'rev-parse','HEAD^{tree}')
    assert current==(head if head is not None else os.environ['GITHUB_SHA'])
    chain.append(commit(repo,current,tree,[norm['commit']]))
    assert not git(repo,'status','--porcelain','--untracked-files=all')
    old=O['original'];chain.append(commit(repo,old['helper'],old['helperTree'],[v1['commit']]))
    a,b=H['projected']()
    assert snap(repo,base['commit'])==a
    assert snap(repo,v1['commit'])==snap(repo,v2['commit'])==snap(repo,old['helper'])==C['selectedSource']==b==O['source']['scope']
    assert not git(repo,'diff','--name-status',v1['commit'],v2['commit'],'--',*H['P']['focus'])
    assert git(repo,'diff','--name-status','--no-renames',v1['commit'],v2['commit']).decode().splitlines()==C['exactCrossOwnerChanges']
    for n,pin in O['ownerFiles'].items():
        q=git(repo,'show',old['helper']+':'+n)
        assert q==(HERE/'historical'/Path(n).name).read_bytes()and {'blob':blob(q),**info(q)}==pin,n
    p=snap(repo,pre['commit']);n=snap(repo,norm['commit'])
    assert p==P['preformatScope']and n==P['normalizedScope']and n==snap(repo,current)
    assert delta(b,p)==P['productPaths']and delta(p,n)==P['formatterPaths']
    assert len(n['files'])==76 and 'crates/tria-math/src/curve.rs' in P['productPaths']
    fixture=H['P']['fixture']['path']
    assert p['files'][fixture]==b['files'][fixture]
    for path,v in n['files'].items():
        q=read(repo,path);assert q==git(repo,'show',norm['commit']+':'+path)==git(repo,'show',current+':'+path)
        assert {'mode':'100644','blob':blob(q),**info(q)}==v,path
    for path,pin in P['formatter']['rootFiles'].items():
        q=read(repo,path);assert info(q)==pin and q==git(repo,'show',current+':'+path)
    for path,row in P['formatter']['focusedRows'].items():
        assert {'before':p['files'][path],'after':n['files'][path]}==row,path
    assert set(P['formatter']['focusedRows'])==set(P['formatterPaths'])
    join=V['verify'](prior)
    return dict(classification='actual_r94_plane_corrected_exact_focused_source',chain=chain,scope=n,canonicalCarryforward=P['canonicalScope'],productPaths=P['productPaths'],formatterPaths=P['formatterPaths'],formatter=P['formatter'],prior=join,historicalNativeRerun=False)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('prior',type=Path);ap.add_argument('--repo',type=Path,default=Path.cwd());a=ap.parse_args()
    print(json.dumps(verify(a.repo.resolve(),a.prior.resolve()),sort_keys=True,indent=2))
if __name__=='__main__':main()
