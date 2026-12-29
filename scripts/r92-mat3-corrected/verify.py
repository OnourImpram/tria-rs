#!/usr/bin/env python3
"""Fail closed on actual corrected R92 runtime and exact retained V1 proof."""
import importlib.util,json,os,re,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r92_prior_replay',HERE/'verify-prior.py')
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
old=prior.prepare_old();PINS=old.strict((HERE/'current-pins.json').read_bytes())
CAPTURES=['versions','source','oracle','prior','fetch']+[p+'-'+g for p in old.PROFILES for g in ('compile','mat3',*old.GROUPS)]+['verify']
ARTIFACT_NAMES={n+s for n in CAPTURES for s in ('.log','.exit','.tee.exit')}|{'official-source.json','official.stdout','official.stderr','official.exit','runner.exit','SHA256SUMS'}
assert len(CAPTURES)==30 and len(ARTIFACT_NAMES)==96

def finite_words(v):return isinstance(v,list)and all(w&0x7f800000!=0x7f800000 for w in v)
def row(line,previous):
    prefix,x=old.fields(line,old.FIELDS);name=prefix.removeprefix(old.PREFIX);assert prefix==old.PREFIX+name and name in previous
    e=old.BY[name];p=previous[name]
    r={'name':name,'input':old.arr(x['input'],9),'det':old.word(int(x['det'])),'old_det':old.word(int(x['old_det'])),'old':old.parse_outcome(x['old']),'actual':old.parse_outcome(x['actual']),'model':old.arr(x['model'],16),'normal':old.parse_outcome(x['normal']),'decorated_model':old.arr(x['decorated_model'],16),'decorated_normal':old.parse_outcome(x['decorated_normal'])}
    assert {k:v for k,v in r.items()if k not in ('actual','normal','decorated_normal')}=={k:v for k,v in p.items()if k not in ('actual','normal','decorated_normal')}
    assert r['input']==e['input'] and r['det']==r['old_det']==e['old']['det'] and r['old']==e['old']['inverse']
    assert r['normal']==r['decorated_normal']==old.transpose(r['actual'])
    if e['classification']=='recover':
        assert not finite_words(p['actual']) and finite_words(r['actual']) and old.zero_canonical(r['actual'])==e['required'],name
    else:
        assert r==p and r['actual']==e['required'],name
    return r

def target(t,previous):
    s=old.summary(t,{n:'ok'for n in old.NAMES},0)
    assert 'panicked at 'not in t and 'R92_MAT3_INVERSE_REQUIRED 'not in t
    lines=[l for l in t.splitlines()if l.startswith('R92_')];assert len(lines)==28 and all(l.startswith(old.PREFIX)for l in lines)
    pr={r['name']:r for r in previous['rows']};assert set(pr)==set(old.BY)
    rows=[row(l,pr)for l in lines];md={r['name']:r for r in rows};assert len(rows)==len(md)==28 and set(md)==set(pr)
    changes=sorted(n for n,r in md.items()if r['actual']!=pr[n]['actual'])
    assert changes==sorted(e['name']for e in old.RED.values())
    assert sum(finite_words(r['actual'])for r in rows)==19 and not any(isinstance(r['actual'],list)and not finite_words(r['actual'])for r in rows)
    return dict(summary=s,rows=rows,changedInverses=changes,recovered=11,retainedFiniteRows=8,retainedTypedDenialRows=9,normalRoutes=56)

def verify(root,prior_root,official_tar):
    historical,prior_summary=prior.replay(prior_root,official_tar)
    s,sh=old.log(root,'source',0);src=old.strict(s)
    assert PINS['status']=='bound_exact_normalized_current' and src['classification']=='actual_corrected_exact_normalized_focused_source'and src['actualHostedSource']is True
    assert src['current']==PINS and src['focusedClosure']==PINS['normalizedFocused']['closure']and src['focusedFiles']==PINS['normalizedFocused']['files']
    assert src['historicalOldHelper']==prior.ORIGIN['helper']and src['historicalOldHelperTree']==prior.ORIGIN['helperTree'] and src['historicalV1ActualScopeCarriedToV2SourceOnly']is True
    assert re.fullmatch('[0-9a-f]{40}',src['helper'])and re.fullmatch('[0-9a-f]{40}',src['helperTree'])
    if 'GITHUB_SHA'in os.environ:assert src['helper']==os.environ['GITHUB_SHA']
    v,vh=old.log(root,'versions',0)
    assert 'rustc 1.101.0 'in v and 'cargo 1.101.0 'in v and 'rustfmt 'in v and 'clippy 'in v and re.search(r'^v24\.22\.3$',v,re.M)and re.search(r'^Python 3\.\d+\.\d+',v,re.M)
    _,oh=old.log(root,'oracle',0);assert (root/'oracle.log').read_bytes()==(HERE/'old/expected.json').read_bytes()==(prior_root/'oracle.log').read_bytes()
    _,ph=old.log(root,'prior',0);assert (root/'prior.log').read_bytes()==(json.dumps(prior_summary,sort_keys=True,indent=2)+'\n').encode()
    _,fh=old.log(root,'fetch',0);profiles={}
    for p in old.PROFILES:
        t,h=old.log(root,p+'-compile',0);assert 'Executable tests/r92_mat3_inverse.rs'in t and not old.SUMMARY.search(t)
        t0,h0=old.log(root,p+'-mat3',0);row=target(t0,historical['profiles'][p]['mat3'])
        groups={}
        for g in old.GROUPS:
            t,gh=old.log(root,p+'-'+g,0);ob=old.retained(t,g,p);prev=historical['profiles'][p]['retained'][g]
            assert ob['summary']==prev['summary'] and ob['priorRaw']==prev['priorRaw']
            assert list(map(old.norm_marker,ob['raw']))==list(map(old.norm_marker,prev['raw']))
            if g=='v04':assert ob['currentSourceNamed']is prev['currentSourceNamed']is True
            groups[g]=dict(log=gh,exit=0,**ob)
        assert sum(g['summary']['passed']for g in groups.values())==94 and sum(len(g['raw'])for g in groups.values())==152
        profiles[p]=dict(compile=h,mat3=dict(log=h0,exit=0,**row),retained=groups)
    a,b=[profiles[p]['mat3']for p in old.PROFILES]
    assert {r['name']:r for r in a['rows']}=={r['name']:r for r in b['rows']}
    official=old.official(root);assert official==historical['official']
    for n in ('official-source.json','official.exit','official.stderr','official.stdout'):assert (root/n).read_bytes()==(prior_root/n).read_bytes()
    return dict(classification='actual_r92_mat3_inverse_corrected_runtime_and_exact_retained_complete',source=src,setup=dict(source=sh,versions=vh,oracle=oh,prior=ph,fetch=fh),actualRuntimePass=26,actualRuntimeFail=0,actualRecoveredInverses=22,actualRetainedFiniteRows=16,actualRetainedTypedDenialRows=18,actualRawRows=56,actualRawNormalRoutes=112,actualNonfiniteSuccessfulInverseRows=0,actualRetainedNamed=188,actualPriorNamed=174,actualCurrentSourceV04Named=14,actualPriorNativeRawRows=304,profiles=profiles,official=official,priorOrigin=prior.ORIGIN,priorReplay=prior_summary,actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False,wholePriorRunOtherScopeFailurePreserved=True)
def receipt_bytes(root,prior_root,official_tar):return(json.dumps(verify(root,prior_root,official_tar),sort_keys=True,indent=2)+'\n').encode()
def manifest(root,prior_root,official_tar):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==96 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed;listed[m[2]]=m[1]
    assert len(listed)==95 and listed=={n:old.info(b)['sha256']for n,b in raw.items()if n!='SHA256SUMS'}
    assert raw['runner.exit']==raw['verify.exit']==raw['verify.tee.exit']==b'0\n'
    assert raw['verify.log']==receipt_bytes(root,prior_root,official_tar)
    return dict(manifestRows=95,artifactMembers=96,literalReceiptReplay=True,receipt=old.info(raw['verify.log']),allExpectationsVerified=True,priorWholeRunOtherScopeFailurePreserved=True)
if __name__=='__main__':
    if len(sys.argv)==4:sys.stdout.buffer.write(receipt_bytes(*map(Path,sys.argv[1:])))
    else:
        assert len(sys.argv)==5 and sys.argv[1]=='--manifest'
        print(json.dumps(manifest(*map(Path,sys.argv[2:])),sort_keys=True))
