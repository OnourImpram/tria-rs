#!/usr/bin/env python3
"""Current R95 exact V3 lineage, normalized focused source, formatter and original genuine old archive."""
import argparse,json,os,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'current-pins.json').read_bytes())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
H=runpy.run_path(str(HERE/'historical'/'verify-source.py'))
V=runpy.run_path(str(HERE/'verify-prior.py'))
info,blob,git,text,snap,commit=(H[k]for k in ('info','blob','git','text','snap','commit'))
def exact(repo,row):
    return commit(repo,row['commit'],row['tree'],row['parents'])
def delta(a,b):
    return sorted(k for k in set(a['files'])|set(b['files'])if a['files'].get(k)!=b['files'].get(k))
def read(repo,n):
    p=repo/n;assert p.is_file()and not p.is_symlink()and p.resolve()==p,n
    return p.read_bytes()
def verify(repo,prior):
    assert P['status']=='bound_exact_formatter_normalized','refuse unbound prospective helper'
    base,v1,v2,v3,pre,norm=(P[k]for k in ('acceptedBase','canonicalV1','canonicalV2','canonicalV3','preformat','normalized'))
    chain=[exact(repo,x)for x in (base,v1,v2,v3,pre,norm)]
    assert all(b['parents']==[a['commit']]for a,b in zip((base,v1,v2,v3,pre),(v1,v2,v3,pre,norm),strict=True))
    head=text(repo,'rev-parse','HEAD');assert head==os.environ['GITHUB_SHA']
    chain.append(commit(repo,head,text(repo,'rev-parse','HEAD^{tree}'),[norm['commit']]))
    old=O['original'];chain.append(commit(repo,old['helper'],old['helperTree'],[v1['commit']]))
    assert not git(repo,'status','--porcelain','--untracked-files=all')
    a,b=H['projected']()
    assert snap(repo,base['commit'])==a
    assert all(snap(repo,k)==b for k in (v1['commit'],v2['commit'],v3['commit'],old['helper']))
    assert b==P['canonicalScope']==O['source']['scope']and len(b['files'])==79
    for x,y,changes in ((v1,v2,P['v2Changes']),(v2,v3,P['v3Changes'])):
        assert git(repo,'diff','--name-status','--no-renames',x['commit'],y['commit']).decode().splitlines()==changes
        assert not git(repo,'diff','--name-status',x['commit'],y['commit'],'--',*H['P']['focus'])
    for n,pin in O['ownerFiles'].items():
        q=git(repo,'show',old['helper']+':'+n)
        assert q==(HERE/'historical'/Path(n).name).read_bytes()and {'blob':blob(q),**info(q)}==pin,n
    p=snap(repo,pre['commit']);n=snap(repo,norm['commit'])
    assert p==P['preformatScope']and n==P['normalizedScope']==snap(repo,head)
    assert delta(b,p)==P['productPaths']and delta(p,n)==P['formatterPaths']
    assert set(P['productPaths'])==set(P['allowedProductPaths']) and len(p['files'])==len(n['files'])==80
    assert set(p['files'])-set(b['files'])=={'crates/tria-geometry/src/xyz.rs'} and not set(b['files'])-set(p['files'])
    assert set(p['files'])==set(n['files'])
    fixture=H['P']['fixture']['path'];assert p['files'][fixture]==b['files'][fixture]
    assert p['files']['crates/tria-math/src/curve.rs']==P['ownProductBeforeFormatter']
    for path,v in n['files'].items():
        q=read(repo,path);assert q==git(repo,'show',norm['commit']+':'+path)==git(repo,'show',head+':'+path)
        assert {'mode':'100644','blob':blob(q),**info(q)}==v,path
    for path,pin in P['formatter']['rootFiles'].items():
        q=read(repo,path);assert info(q)==pin and q==git(repo,'show',head+':'+path)
    for path,row in P['formatter']['focusedRows'].items():assert {'before':p['files'][path],'after':n['files'][path]}==row,path
    assert set(P['formatter']['focusedRows'])==set(P['formatterPaths'])
    join=V['verify'](prior)
    return dict(classification='actual_r95_uniform_catmull_rom_corrected_exact_focused_source',chain=chain,scope=n,canonicalCarryforward=P['canonicalScope'],productPaths=P['productPaths'],formatterPaths=P['formatterPaths'],formatter=P['formatter'],prior=join,historicalNativeRerun=False)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('prior',type=Path);ap.add_argument('--repo',type=Path,default=Path.cwd());a=ap.parse_args()
    print(json.dumps(verify(a.repo.resolve(),a.prior.resolve()),sort_keys=True,indent=2))
