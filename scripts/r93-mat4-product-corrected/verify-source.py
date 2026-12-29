#!/usr/bin/env python3
"""Bound current normalized complete focused source and original old archived replay."""
import hashlib,json,os,re,runpy,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'current-pins.json').read_bytes());OLD=json.loads((HERE/'old/source-pins.json').read_bytes())
q=runpy.run_path(str(HERE/'old/verify-source.py'));commit=q['commit'];snap=q['snap'];git=q['git'];text=q['text'];info=q['info'];blob=q['blob']
def verify(repo,prior,official):
    assert P['status']=='bound_exact_normalized_and_formatter'
    base,bt,can,ct,pre,pt,n,nt=(P[k]for k in ('base','baseTree','canonical','canonicalTree','preformat','preformatTree','normalized','normalizedTree'))
    assert all(re.fullmatch('[0-9a-f]{40}',x)for x in (base,bt,can,ct,pre,pt,n,nt))
    assert [base,bt,can,ct]==[OLD[k]for k in ('acceptedBase','acceptedBaseTree','canonical','canonicalTree')]
    commit(repo,base,bt);commit(repo,can,ct,base);commit(repo,pre,pt,can);commit(repo,n,nt,pre)
    head=text(repo,'rev-parse','HEAD');ht=text(repo,'rev-parse','HEAD^{tree}');assert head==os.environ['GITHUB_SHA'];commit(repo,head,ht,n)
    assert not git(repo,'status','--porcelain','--untracked-files=no')
    prior_src=q['preflight'](repo);assert prior_src==P['focusedCanonical']==snap(repo,can)
    pf=snap(repo,pre);nf=snap(repo,n);assert pf==P['focusedPreformat']and nf==P['focusedNormalized']==snap(repo,head)
    assert set(prior_src['files'])==set(pf['files'])==set(nf['files'])and len(nf['files'])==75
    expected=P['expectedOwnProduct'];assert {k:v for k,v in expected.items()if k!='path'}==pf['files'][expected['path']]
    product={k for k,v in pf['files'].items()if v!=prior_src['files'][k]};assert product==set(P['focusedProductPaths'])and product<=set(P['focusedAllowedProductPaths'])and expected['path']in product
    fdelta={k for k,v in nf['files'].items()if v!=pf['files'][k]}
    assert fdelta==set(P['focusedFormatterPaths'])
    rows=P['formatterRows'];receipt=P['formatterReceipt']
    assert info((HERE/'formatter-receipt.json').read_bytes())==receipt['receipt']
    assert info((HERE/'formatter-rows.json').read_bytes())==receipt['rows']
    # Root binds exact actual formatter row and receipt bytes, including
    # per-file raw before/after pins. No inferred rewrite passes this join.
    actual=json.loads((HERE/'formatter-rows.json').read_bytes())
    assert rows==actual
    actual_by={r['path']:r for r in rows};assert len(actual_by)==len(rows)
    assert fdelta<=set(actual_by)
    for k in actual_by.keys()&set(nf['files']):
        r=actual_by[k];x=pf['files'][k];y=nf['files'][k]
        assert r['before']==x['sha256'] and r['before_bytes']==x['bytes'] and r['before_blob']==x['blob']
        assert r['after']==y['sha256']and r['after_bytes']==y['bytes']and r['after_blob']==y['blob'] and r['changed']==(x!=y)
    assert P['formatterFocusedRows']==[actual_by[k]for k in sorted(set(actual_by)&set(nf['files']))]
    for k,v in nf['files'].items():
        b=git(repo,'show',n+':'+k);p=repo/k;assert p.is_file()and not p.is_symlink()and p.read_bytes()==b==git(repo,'show',head+':'+k)
        assert {**info(b),'blob':blob(b),'mode':v['mode']}==v
    old_origin=json.loads((HERE/'prior-origin.json').read_bytes())
    commit(repo,old_origin['helper'],old_origin['helperTree'],can)
    assert snap(repo,old_origin['helper'])==prior_src
    _,replay=runpy.run_path(str(HERE/'verify-prior.py'))['replay'](prior,official)
    return dict(classification='actual_current_exact_focused_source_and_old_archived_replay',actualHostedSource=True,helper=head,helperTree=ht,current=P,focusedClosure=nf['closure'],focusedFiles=nf['files'],priorReplay=replay,historicalNativeRerun=False)
if __name__=='__main__':
    assert len(sys.argv)==3
    print(json.dumps(verify(Path.cwd().resolve(),Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
