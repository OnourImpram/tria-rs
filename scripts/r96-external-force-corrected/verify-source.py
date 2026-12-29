#!/usr/bin/env python3
"""R96 exact corrected focused source after actual formatter; unbound cannot run."""
import argparse,json,os,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'current-pins.json').read_bytes())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
H=runpy.run_path(str(HERE/'historical'/'verify-source.py'),run_name='literal_old_source_guard')
info,blob,git,txt,snap,commit=(H[k]for k in ('info','blob','git','txt','snap','commit'))
def exact(repo,row):return commit(repo,row['commit'],row['tree'],row['parents'])
def delta(a,b):return sorted(k for k in set(a['files'])|set(b['files'])if a['files'].get(k)!=b['files'].get(k))
def read(repo,n):
    p=repo/n
    assert p.is_file()and not p.is_symlink()and p.resolve()==p,n
    return p.read_bytes()
def scoped_format(rows,pre,norm):
    result={}
    for row in rows:
        n=row['path']
        if n not in pre['files']and n not in norm['files']:continue
        assert n not in result and n in pre['files'] and n in norm['files']
        x,y=pre['files'][n],norm['files'][n]
        assert row['before']==x['sha256']and row['after']==y['sha256']
        assert row['before_bytes']==x['bytes']and row['after_bytes']==y['bytes']
        assert row['before_blob']==x['blob']and row['after_blob']==y['blob']
        assert row['changed']==(x!=y)
        result[n]=dict(before=x,after=y,changed=row['changed'])
    return result
def verify(repo,prior):
    assert P['status']=='bound_exact_formatter_normalized','refuse prospective unbound source'
    base,v1,v3,v4,pre,norm=(P[k]for k in ('acceptedBase','canonicalV1','canonicalV3','canonicalV4','preformat','normalized'))
    old=P['oldHelper']
    chain=[exact(repo,x)for x in (base,v1,v3,v4,pre,norm,old)]
    assert v1['parents']==v3['parents']==v4['parents']==[base['commit']]
    assert pre['parents']==[v4['commit']]and norm['parents']==[pre['commit']]and old['parents']==[v1['commit']]
    head=txt(repo,'rev-parse','HEAD');assert head==os.environ['GITHUB_SHA']
    helper=commit(repo,head,txt(repo,'rev-parse','HEAD^{tree}'),[norm['commit']])
    assert not git(repo,'status','--porcelain','--untracked-files=all')
    oldbase=H['P']['baseScope'];canon=H['projected']()
    assert snap(repo,base['commit'])==oldbase and len(oldbase['files'])==122
    assert canon['closure']==P['canonicalClosure']==O['sourceClosure'] and len(canon['files'])==123
    assert all(snap(repo,x['commit'])==canon for x in (v1,v3,v4,old))
    for a,b in ((v1,v3),(v3,v4)):
        assert git(repo,'diff','--name-status','--no-renames',a['commit'],b['commit']).decode().splitlines()==P['canonicalSiblingDelta']
        assert not git(repo,'diff','--name-status',a['commit'],b['commit'],'--',*H['P']['focus'])
    assert info((prior/'source.log').read_bytes())==O['members']['source.log']
    archived=json.loads((prior/'source.log').read_bytes())
    assert archived['scope']==canon and archived['chain']==[base,v1,old]
    for n,pin in O['ownerFiles'].items():
        b=git(repo,'show',old['commit']+':'+n)
        assert b==(HERE/'historical'/Path(n).name).read_bytes()and dict(blob=blob(b),**info(b))==pin,n
    p=snap(repo,pre['commit']);n=snap(repo,norm['commit'])
    assert p==P['preformatScope']and n==P['normalizedScope']==snap(repo,head)
    assert delta(canon,p)==P['productPaths']==P['allowedProductPaths']
    assert delta(p,n)==P['formatterPaths']
    assert len(p['files'])==len(n['files'])==124
    assert set(p['files'])-set(canon['files'])=={P['expectedNewPath']}and not set(canon['files'])-set(p['files'])
    assert set(p['files'])==set(n['files'])
    fixture=H['P']['fixture']['path']
    assert p['files'][fixture]==canon['files'][fixture]
    assert p['files']['crates/tria-physics/src/lib.rs']==P['ownProductBeforeFormatter']
    for path,row in n['files'].items():
        b=read(repo,path)
        assert b==git(repo,'show',norm['commit']+':'+path)==git(repo,'show',head+':'+path)
        assert dict(mode='100644',blob=blob(b),**info(b))==row,path
    fm=P['formatter'];assert fm['preformat']==pre and fm['normalized']==norm
    for path,pin in fm['rootFiles'].items():
        b=read(repo,path);assert info(b)==pin and b==git(repo,'show',head+':'+path)
    rows=json.loads(read(repo,'scripts/r96-corrected-root/formatter-rows.json'))
    receipt=json.loads(read(repo,'scripts/r96-corrected-root/formatter-receipt.json'))
    assert receipt['preformat']==pre['commit'] and receipt['tree']==pre['tree'] and receipt['helper']==fm['helper']['commit']
    assert len(receipt['commands'])==15 and all(q['status']==0 for q in receipt['commands'])
    assert exact(repo,fm['helper'])==fm['helper'] and fm['helper']['parents']==[pre['commit']]
    scoped=scoped_format(rows,p,n)
    assert scoped==fm['focusedRows'] and sorted(k for k,v in scoped.items()if v['changed'])==P['formatterPaths']
    return dict(classification='actual_r96_external_force_corrected_exact_focused_source',
        chain=[*chain,helper],scope=n,canonicalCarryforward=canon['closure'],productPaths=P['productPaths'],
        formatterPaths=P['formatterPaths'],formatter=fm,historicalNativeRerun=False,threeJsPhysicsCounterpart=False)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('prior',type=Path);a.add_argument('--repo',type=Path,default=Path.cwd());p=a.parse_args()
    print(json.dumps(verify(p.repo.resolve(),p.prior.resolve()),sort_keys=True,indent=2))
