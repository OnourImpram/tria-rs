#!/usr/bin/env python3
"""Actual corrected R93 native finite matrix composition, all old raw and retained joins."""
import ast,json,os,re,runpy,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'current-pins.json').read_bytes())
prior_module=runpy.run_path(str(HERE/'verify-prior.py'))
old=prior_module['prepare_old']()
EXPECTED=old.EXPECTED
def expected_current():
    rows=dict(old.RAW)
    changed=set()
    for r in EXPECTED['direct']:
        if r['classification']!='recover':continue
        n=r['name'];key=('PRODUCT',n);required=old.words(r['required'])
        rows[key]=old.marker('R93_MAT4_PRODUCT',n,[('lhs',old.words(r['lhs'])),('rhs',old.words(r['rhs'])),('legacy',old.words(r['legacy'])),('actual',required),('operator',required),('required',required)])
        changed.add(key)
    for r in EXPECTED['world']:
        if r['classification']!='recover':continue
        n=r['name'];key=('WORLD',n);a=old.auth(r['authored'])
        rows[key]=old.marker('R93_MAT4_WORLD',n,[('authored_before',a),('authored_after',a),('rev_same','true'),*old.world_fields(r['required'])]);changed.add(key)
    for r in EXPECTED['duplicate']:
        if r['classification']!='recover':continue
        n=r['name'];key=('DUPLICATE',n);v=r['required']
        rows[key]=old.marker('R93_MAT4_DUPLICATE',n,[('authored_before',old.auth(r['authoredBefore'])),('before_world',old.world(r['beforeWorld'])),('mapping',old.result(v['mapping'],old.pairs)),('authored_after',old.auth(v['authored'])),('after_world',old.world(v['world'])),('revision_changed',old.boolean(v['revisionChanged'])),('roots',old.arr(v['roots'])),('len',old.integer(v['len']))]);changed.add(key)
    assert len(rows)==22 and len(changed)==9 and {k for k,v in rows.items()if old.RAW[k]!=v}==changed
    return rows,changed
ROWS,CHANGED=expected_current()
DIRECT={r['name']:r for r in EXPECTED['direct']}
def key(line):
    m=re.match(r'R93_MAT4_(PRODUCT|WORLD|DUPLICATE) ([a-zA-Z0-9_]+) ',line)
    assert m
    return m[1],m[2]
def normalize_recovered_zero(line):
    k=key(line)
    if k not in CHANGED or k[0]!='PRODUCT':return line
    r=DIRECT[k[1]]
    m=re.fullmatch(r'R93_MAT4_PRODUCT (\w+) lhs=(\[.*?\]) rhs=(\[.*?\]) legacy=(\[.*?\]) actual=(\[.*?\]) operator=(\[.*?\]) required=(\[.*?\])',line)
    assert m
    a,b,legacy,actual,operator,required=[ast.literal_eval(x)for x in m.groups()[1:]]
    for v in (a,b,legacy,actual,operator,required):old.words(v)
    assert a==r['lhs']and b==r['rhs']and legacy==r['legacy']and required==r['required']and actual==operator
    # Exactly the fixture's policy: ONLY a formerly nonfinite cell which
    # recovered to zero has unspecified sign. All ordinary finite words in
    # the same matrix and all other result/diagnostic words remain literal.
    normalized=[0 if i in r['oldNonfiniteSlots']and value&0x7fffffff==0 else value for i,value in enumerate(actual)]
    assert normalized==required
    return old.marker('R93_MAT4_PRODUCT',k[1],[('lhs',old.words(a)),('rhs',old.words(b)),('legacy',old.words(legacy)),('actual',old.words(normalized)),('operator',old.words(normalized)),('required',old.words(required))])
def target(t,prior):
    assert not old.BOOTSTRAP_ERROR.search(t)and 'panicked at 'not in t and not re.search(r'R93_MAT4_(?:PRODUCT|WORLD|DUPLICATE)_REQUIRED ',t)
    summary=old.summary(t,dict.fromkeys(old.NAMES,'ok'))
    raw=[l for l in t.splitlines()if l.startswith('R93_')];assert len(raw)==len(set(raw))==22
    rows={key(l):l for l in raw};assert set(rows)==set(ROWS)
    assert all(normalize_recovered_zero(l)==ROWS[k]for k,l in rows.items())
    prev={key(l):l for l in prior['raw']};assert set(prev)==set(rows)and prev==old.RAW
    delta={k for k,l in rows.items()if l!=prev[k]};assert delta==CHANGED
    return dict(summary=summary,raw=raw,directRows=16,worldRows=4,duplicateRows=2,changed=[list(k)for k in sorted(delta)],retainedLiteral=13)
def verify(root,prior_dir,official_tar):
    prior,replay=prior_module['replay'](prior_dir,official_tar)
    t,sh=old.log(root,'source',0);src=old.strict(t)
    assert P['status']=='bound_exact_normalized_and_formatter'
    assert src['classification']=='actual_current_exact_focused_source_and_old_archived_replay'and src['actualHostedSource']is True and src['current']==P and src['priorReplay']==replay and src['historicalNativeRerun']is False
    assert src['focusedClosure']==P['focusedNormalized']['closure']and src['focusedFiles']==P['focusedNormalized']['files']
    if 'GITHUB_SHA'in os.environ:assert src['helper']==os.environ['GITHUB_SHA']
    assert re.fullmatch('[0-9a-f]{40}',src['helper'])and re.fullmatch('[0-9a-f]{40}',src['helperTree'])
    # Re-read exact current immutable source and old archived replay without
    # native or official reexecution, to join post-run checkout bytes.
    expected_source=runpy.run_path(str(HERE/'verify-source.py'))['verify'](Path.cwd().resolve(),prior_dir,official_tar)
    assert src==expected_source
    v,vh=old.log(root,'versions',0);assert 'rustc 1.101.0 'in v and 'cargo 1.101.0 'in v and 'rustfmt 'in v and 'clippy 'in v
    assert re.search(r'^v24\.22\.3$',v,re.M)and re.search(r'^Python 3\.\d+\.\d+',v,re.M)
    _,oh=old.log(root,'oracle',0);assert(root/'oracle.log').read_bytes()==(HERE/'old/expected.json').read_bytes()
    _,fh=old.log(root,'fetch',0);profiles={}
    for p in old.PROFILES:
        t,h=old.log(root,p+'-compile',0);assert 'Executable tests/r93_mat4_product.rs'in t and not old.SUMMARY.search(t)
        tt,th=old.log(root,p+'-mat4',0);row=target(tt,prior['profiles'][p]['mat4'])
        groups={}
        for group in old.GROUPS:
            t,gh=old.log(root,p+'-'+group,0);rr=old.retained(t,group,p);prev=prior['profiles'][p]['retained'][group]
            assert rr['summary']==prev['summary']and list(map(old.norm_marker,rr['raw']))==list(map(old.norm_marker,prev['raw']))
            groups[group]=dict(log=gh,exit=0,**rr)
        assert sum(g['summary']['passed']for g in groups.values())==123 and sum(len(g['raw'])for g in groups.values())==180
        profiles[p]=dict(compile=h,mat4=dict(log=th,exit=0,**row),retained=groups)
    aa=profiles['debug']['mat4']['raw'];bb=profiles['release']['mat4']['raw']
    assert {normalize_recovered_zero(l)for l in aa}=={normalize_recovered_zero(l)for l in bb}
    off=old.official(root)
    assert off==prior['official']
    for n in ('official-source.json','official.stdout','official.stderr','official.exit'):assert (root/n).read_bytes()==(prior_dir/n).read_bytes()
    return dict(classification='actual_r93_mat4_corrected_runtime_and_full_retained_complete',source=src,setup=dict(source=sh,versions=vh,oracle=oh,fetch=fh),profiles=profiles,actualRuntimePass=26,actualRuntimeFail=0,actualRawRows=44,actualDirectRows=32,actualWorldRows=8,actualDuplicateRows=4,actualChangedRows=18,actualRetainedLiteralRows=26,actualRetainedNamed=246,actualPriorNativeRawRows=360,official=off,prior=replay,actualNativeRuntime=True,oracleRuntime=False,historicalNativeRerun=False)
def receipt_bytes(root,prior,official):return(json.dumps(verify(root,prior,official),sort_keys=True,indent=2)+'\n').encode()
def manifest(root,prior,official):
    entries=list(root.iterdir());assert len(entries)==len(old.ARTIFACT_NAMES)==123 and {p.name for p in entries}==old.ARTIFACT_NAMES
    assert all(p.is_file()and not p.is_symlink()for p in entries)
    raw={p.name:p.read_bytes()for p in entries};listed={}
    for line in raw['SHA256SUMS'].decode('ascii').splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)',line);assert m and m[2]not in listed;listed[m[2]]=m[1]
    assert len(listed)==122 and listed=={k:old.info(v)['sha256']for k,v in raw.items()if k!='SHA256SUMS'}
    assert raw['runner.exit']==raw['verify.exit']==raw['verify.tee.exit']==b'0\n'
    assert raw['verify.log']==receipt_bytes(root,prior,official)
    return dict(manifestRows=122,artifactMembers=123,literalReceiptReplay=True,receipt=old.info(raw['verify.log']),allExpectationsVerified=True)
if __name__=='__main__':
    if len(sys.argv)==4:sys.stdout.buffer.write(receipt_bytes(*map(Path,sys.argv[1:])))
    else:
        assert len(sys.argv)==5 and sys.argv[1]=='--manifest'
        print(json.dumps(manifest(*map(Path,sys.argv[2:])),sort_keys=True))
