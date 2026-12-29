#!/usr/bin/env python3
"""Fail closed on complete fresh corrected camera runtime and exact archived old controls."""
import importlib.util,json,os,re,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r91_prior_replay',HERE/'verify-prior.py')
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
old,fixed=prior.prepare_old()
old.PRIOR=old.strict(fixed)
old.HERE=prior.CorrectedPriorOnly()
PINS=old.strict((HERE/'current-pins.json').read_bytes())
CAPTURES=['versions','source','oracle','prior','fetch']+[p+'-'+g for p in old.PROFILES for g in ('compile','look-at',*old.GROUPS)]+['verify']
ARTIFACT_NAMES={n+s for n in CAPTURES for s in ('.log','.exit','.tee.exit')}|{'official-source.json','official.stdout','official.stderr','official.exit','runner.exit','SHA256SUMS'}
assert len(CAPTURES)==26 and len(ARTIFACT_NAMES)==84

def canonical_zeros(v):
    return None if v is None else [0 if w&0x7fffffff==0 else w for w in v]

def matrix(line,previous):
    _,fields=old.fields(line,old.MKEYS)
    # Replay every literal legacy trace using the original old parser and
    # archived actual rows. Only the separately parsed current result may change.
    parsed=old.raw_matrix(line.rsplit(' actual=',1)[0]+' actual='+fields['old'])
    name=parsed['name'];e=old.BY[name]
    assert old.normalized_matrix([parsed])==old.normalized_matrix([previous[name]])
    actual=old.opt(fields['actual'],16)
    if e['classification']=='recover':
        assert parsed['old']is None and actual is not None
        assert old.finite_words(actual) and canonical_zeros(actual)==e['required'],name
    else:
        assert actual==previous[name]['actual']==e['required'],name
    return {**parsed,'actual':actual}

def camera(line,previous,matrices):
    prefix,fields=old.fields(line,old.CKEYS)
    name=prefix.removeprefix('R91_LOOK_AT_CAMERA ');assert prefix=='R91_LOOK_AT_CAMERA '+name
    e=old.BY[name]
    if e['classification']!='recover':
        parsed=old.raw_camera(line);assert parsed==previous[name]
        return parsed
    r=dict(name=name);actual=matrices[name]['actual'];assert actual is not None
    for kind in ('perspective','ortho'):
        b=old.snapshot(fields[kind+'_before']);a=old.snapshot(fields[kind+'_after'])
        assert b==previous[name][kind]['before']==previous[name][kind]['after']
        n,s=fields[kind+'_new'],fields[kind+'_set']
        assert n.startswith('Ok(')and n.endswith(')')and s=='Ok(())'
        assert old.snapshot(n[3:-1])==a
        old.check_snapshot(a,kind,[e[k]for k in ('eye','target','up')],actual,e['ray'])
        assert a['projection']==b['projection']
        r[kind]=dict(before=b,after=a,new=a,set='Ok')
    return r

def target(t,previous):
    s=old.summary(t,{n:'ok'for n in old.NAMES},0)
    assert 'panicked at 'not in t and 'R91_LOOK_AT_REQUIRED 'not in t
    prevmat={r['name']:r for r in previous['matrixRows']}
    prevcam={r['name']:r for r in previous['cameraRows']}
    m=[matrix(l,prevmat)for l in t.splitlines()if l.startswith('R91_LOOK_AT ')]
    md={r['name']:r for r in m}
    c=[camera(l,prevcam,md)for l in t.splitlines()if l.startswith('R91_LOOK_AT_CAMERA ')]
    assert len(m)==len(c)==26 and set(md)=={r['name']for r in c}==set(old.BY)
    projection=[l for l in t.splitlines()if l.startswith('R91_LOOK_AT_PROJECTION ')]
    assert projection==[previous['projectionRow']]
    changes=sorted(n for n,r in md.items()if r['actual']!=prevmat[n]['actual'])
    assert changes==sorted(e['name']for e in old.RED.values())
    for n in changes:
        assert md[n]['old']is None and md[n]['actual']is not None
    return dict(summary=s,matrixRows=m,cameraRows=c,projectionRow=projection[0],changedMatrices=changes,retainedMatrixRows=18)

def verify(root,prior_root,official_tar):
    historical,prior_summary=prior.replay(prior_root,official_tar)
    s,sh=old.log(root,'source',0);src=old.strict(s)
    assert PINS['status']=='bound_exact_normalized_current'
    assert src['classification']=='actual_corrected_exact_normalized_focused_source'and src['actualHostedSource']is True
    assert src['current']==PINS and src['focusedClosure']==PINS['normalizedFocused']['closure']and src['focusedFiles']==PINS['normalizedFocused']['files']
    assert src['historicalOldHelper']==prior.ORIGIN['helper']and src['historicalOldHelperTree']==prior.ORIGIN['helperTree']
    assert re.fullmatch('[0-9a-f]{40}',src['helper'])and re.fullmatch('[0-9a-f]{40}',src['helperTree'])
    if 'GITHUB_SHA'in os.environ:assert src['helper']==os.environ['GITHUB_SHA']
    v,vh=old.log(root,'versions',0)
    assert 'rustc 1.101.0 'in v and 'cargo 1.101.0 'in v and 'rustfmt 'in v and 'clippy 'in v
    assert re.search(r'^v24\.22\.3$',v,re.M)and re.search(r'^Python 3\.\d+\.\d+',v,re.M)
    _,oh=old.log(root,'oracle',0)
    assert (root/'oracle.log').read_bytes()==(HERE/'old/expected.json').read_bytes()==(prior_root/'oracle.log').read_bytes()
    _,ph=old.log(root,'prior',0)
    assert (root/'prior.log').read_bytes()==(json.dumps(prior_summary,sort_keys=True,indent=2)+'\n').encode()
    _,fh=old.log(root,'fetch',0);profiles={}
    for p in old.PROFILES:
        t,h=old.log(root,p+'-compile',0);assert 'Executable tests/r91_look_at.rs' in t and not old.SUMMARY.search(t)
        t0,h0=old.log(root,p+'-look-at',0);row=target(t0,historical['profiles'][p]['lookAt'])
        groups={}
        for g in old.GROUPS:
            t,gh=old.log(root,p+'-'+g,0);observed=old.retained(t,g,p)
            previous=historical['profiles'][p]['retained'][g]
            assert observed['summary']==previous['summary']and observed['priorRaw']==previous['priorRaw']
            assert sorted(map(old.norm_marker,observed['raw']))==sorted(map(old.norm_marker,previous['raw']))
            groups[g]=dict(log=gh,exit=0,**observed)
        assert sum(g['summary']['passed']for g in groups.values())==76
        assert sum(len(g['raw'])for g in groups.values())==99
        profiles[p]=dict(compile=h,lookAt=dict(log=h0,exit=0,**row),retained=groups)
    a,b=[profiles[p]['lookAt']for p in old.PROFILES]
    assert old.normalized_matrix(a['matrixRows'])==old.normalized_matrix(b['matrixRows'])
    assert {r['name']:r for r in a['cameraRows']}=={r['name']:r for r in b['cameraRows']}
    assert a['projectionRow']==b['projectionRow']
    official=old.official(root)
    assert official==historical['official']
    for n in ('official-source.json','official.exit','official.stderr','official.stdout'):
        assert (root/n).read_bytes()==(prior_root/n).read_bytes()
    return dict(classification='actual_r91_look_at_corrected_runtime_and_exact_retained_complete',source=src,setup=dict(source=sh,versions=vh,oracle=oh,prior=ph,fetch=fh),
      actualRuntimePass=22,actualRuntimeFail=0,actualRecoveredMatrices=16,actualRetainedMatrixRows=36,actualRawMatrixRows=52,actualRawCameraRows=52,actualRawProjectionRows=2,
      actualRetained=152,actualPriorNativeNamed=98,actualPriorNativeRawRows=198,actualCameraSourceNamed=54,profiles=profiles,official=official,
      priorOriginalFailurePreserved=True,priorOrigin=prior.ORIGIN,priorReplay=prior_summary,actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False)

def receipt_bytes(root,prior_root,official_tar):
    return (json.dumps(verify(root,prior_root,official_tar),sort_keys=True,indent=2)+'\n').encode()

def manifest(root,prior_root,official_tar):
    entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==84 and {p.name for p in entries}==ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed
        listed[m[2]]=m[1]
    assert len(listed)==83 and listed=={k:old.info(v)['sha256']for k,v in raw.items()if k!='SHA256SUMS'}
    assert raw['runner.exit']==raw['verify.exit']==raw['verify.tee.exit']==b'0\n'
    assert raw['verify.log']==receipt_bytes(root,prior_root,official_tar)
    return dict(manifestRows=83,artifactMembers=84,literalReceiptReplay=True,receipt=old.info(raw['verify.log']),allExpectationsVerified=True,priorOriginalFailurePreserved=True)

if __name__=='__main__':
    if len(sys.argv)==4:sys.stdout.buffer.write(receipt_bytes(*map(Path,sys.argv[1:])))
    else:
        assert len(sys.argv)==5 and sys.argv[1]=='--manifest'
        print(json.dumps(manifest(*map(Path,sys.argv[2:])),sort_keys=True))
