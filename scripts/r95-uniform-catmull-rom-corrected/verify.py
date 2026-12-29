#!/usr/bin/env python3
"""Actual corrected current uniform curve and complete original old raw/retention joins."""
import argparse,ast,json,re,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'historical'/'verify.py'))
SRC=runpy.run_path(str(HERE/'verify-source.py'))
P=json.loads((HERE/'current-pins.json').read_bytes())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
PROFILES,GROUPS,CONSUMERS,CAPTURES,info,log,summary,norm_marker=(OLD[k]for k in ('PROFILES','GROUPS','CONSUMERS','CAPTURES','info','log','summary','norm_marker'))
NAMES=dict.fromkeys(OLD['NAMES'],'ok')
EXPECTED={q['name']:q for q in OLD['E']['rows']}
def by_name(lines):
    d={}
    for l in lines:
        if l.startswith('R95_CURVE_POINT '):n=l.split(' ',2)[1]
        elif l.startswith('R95_CURVE_SAMPLES '):n='samples'
        elif l.startswith('R95_CURVE_TUBE '):n='tube'
        elif l.startswith('R95_CURVE_TYPED '):n='typed'
        else:raise AssertionError(l)
        assert n not in d;d[n]=l
    assert len(d)==41 and set(d)==set(EXPECTED)|{'samples','tube','typed'}
    return d
def target(t,prior_raw):
    s=summary(t,NAMES);assert 'panicked at 'not in t and s['passed']==17 and s['failed']==0
    found=[l for l in t.splitlines()if l.startswith('R95_CURVE_')]
    prior=by_name(prior_raw);now=by_name(found);changed=set()
    for name,q in EXPECTED.items():
        assert prior[name]==OLD['RAW'][name]
        prefix=prior[name].rsplit(' actual=',1)[0]
        required=q['required'];legacy=q['legacy']
        m=re.fullmatch(re.escape(prefix)+r' actual=(\[.*?\]) compared=(\[.*?\]) required=(\[.*?\])',now[name])
        assert m,name
        actual,compared,want=map(ast.literal_eval,m.groups())
        assert len(actual)==len(compared)==len(want)==3 and all(type(x)is int and 0<=x<=0xffffffff for r in (actual,compared,want) for x in r)
        assert compared==want==required and all(actual[i]==required[i] or(legacy[i]&0x7f800000==0x7f800000 and required[i]==0 and actual[i]==0x80000000)for i in range(3)),name
        if now[name]!=prior[name]:changed.add(name)
        assert (name in changed) is q['red']
    for name in ('samples','tube'):
        if name=='samples':
            assert prior[name]==OLD['RAW'][name]
            expected=OLD['sample_words'](False)
        else:
            expected=OLD['tube_reference'](prior[name])
        prefix=prior[name].rsplit(' actual=',1)[0]
        assert now[name]==prefix+' actual='+expected+' required='+expected,name
        assert now[name]!=prior[name];changed.add(name)
    assert now['typed']==prior['typed']==OLD['RAW']['typed']
    assert len(changed)==13 and changed=={n for n,q in EXPECTED.items()if q['red']}|{'samples','tube'}
    return dict(summary=s,raw=found,changed=sorted(changed),retainedRows=28,pointRows=38,samples=1,tube=1,typed=1)
def verify(out,prior,repo):
    current=SRC['verify'](repo,prior)
    assert (out/'source.log').read_bytes()==(json.dumps(current,sort_keys=True,indent=2)+'\n').encode()
    setup={}
    for g in ('versions','source','oracle','fetch'):
        t,h=log(out,g,0);setup[g]=h
        if g=='versions':assert 'rustc 1.101.0'in t and 'cargo 1.101.0'in t and 'v24.22.3'in t and 'Python 3.12.'in t
    assert (out/'oracle.log').read_bytes()==(HERE/'historical'/'expected.json').read_bytes()
    pr=json.loads((prior/'verify.log').read_bytes());assert info((prior/'verify.log').read_bytes())==O['ownerReceipt']
    profiles={}
    for p in PROFILES:
        t,h=log(out,p+'-compile',0);assert 'Finished'in t and len(re.findall(r'(?m)^\s*Executable .*r95_uniform_catmull_rom[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,p+'-curve',0);now=target(t,pr['profiles'][p]['curve']['raw']);now['log']=g
        groups={}
        for k in GROUPS:
            t,g=log(out,p+'-'+k,0);v=OLD['retained'](t,p,k);prev=pr['profiles'][p]['retained'][k]
            assert v['summary']==prev['summary']and list(map(norm_marker,v['raw']))==list(map(norm_marker,prev['raw'])),(p,k)
            groups[k]={**v,'log':g,'literalOldR95':v['raw']==prev['raw'],'oldR95Log':prev['log']}
        assert sum(v['summary']['passed']for v in groups.values())==150 and sum(len(v['raw'])for v in groups.values())==249
        consumers={}
        for k in CONSUMERS:
            t,g=log(out,p+'-'+k,0);v=OLD['consumer_retained'](t,k);prev=pr['profiles'][p]['consumers'][k]
            assert v['summary']==prev['summary']and v['raw']==prev['raw'],(p,k)
            consumers[k]={**v,'log':g,'literalOldR95':True,'oldR95Log':prev['log']}
        assert sum(v['summary']['passed']for v in consumers.values())==17 and sum(len(v['raw'])for v in consumers.values())==653
        profiles[p]=dict(compile=h,curve=now,retained=groups,consumers=consumers)
    assert profiles['debug']['curve']['raw']==profiles['release']['curve']['raw']
    for k in GROUPS:assert list(map(norm_marker,profiles['debug']['retained'][k]['raw']))==list(map(norm_marker,profiles['release']['retained'][k]['raw']))
    for k in CONSUMERS:assert profiles['debug']['consumers'][k]['raw']==profiles['release']['consumers'][k]['raw']
    official=OLD['official'](out);assert official==pr['official']
    for k in ('official.stdout','official.stderr','official.exit','official-source.json'):assert (out/k).read_bytes()==(prior/k).read_bytes()
    return dict(classification='actual_r95_uniform_catmull_rom_corrected_desired_and_retained_complete',actualNativeRuntime=True,actualRuntimePass=34,actualRuntimeFail=0,changedRows=26,retainedRows=56,rawRows=82,retainedNamed=334,retainedRaw=1804,source=current,setup=setup,profiles=profiles,official=official,historicalNativeRerun=False)
def manifest(out,prior,repo):
    names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'official.stdout','official.stderr','official.exit','official-source.json','runner.exit','SHA256SUMS'}
    files=list(out.iterdir());assert len(names)==147 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==146 and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    got=verify(out,prior,repo);raw=(json.dumps(got,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r95_corrected_manifest_hard_join',members=147,manifestRows=146,receipt=info(raw),literalReceiptReplay=True,actualPass=34,actualFail=0,changed=26,raw=82,retainedNamed=334,retainedRaw=1804)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('prior',type=Path);ap.add_argument('--manifest',action='store_true');ap.add_argument('--repo',type=Path,default=Path.cwd());a=ap.parse_args()
    print(json.dumps(manifest(a.out,a.prior,a.repo.resolve())if a.manifest else verify(a.out,a.prior,a.repo.resolve()),sort_keys=True,indent=None if a.manifest else 2))
