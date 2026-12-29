#!/usr/bin/env python3
"""Strict current desired and entire original admitted old Plane raw/retained joins."""
import argparse,json,re,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'historical'/'verify.py'))
SRC=runpy.run_path(str(HERE/'verify-source.py'))
P=json.loads((HERE/'current-pins.json').read_bytes())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
PROFILES,GROUPS,CAPTURES,info,log,summary,norm_marker=(OLD[k]for k in ('PROFILES','GROUPS','CAPTURES','info','log','summary','norm_marker'))
def current_expected():
    expected={};changed=set()
    for name,line in OLD['RAW'].items():
        head,tail=line.rsplit(' actual=',1)
        actual,required=tail.rsplit(' required=',1)
        assert head.endswith(' legacy='+actual),name
        expected[name]=head+' actual='+required+' required='+required
        if expected[name]!=line:changed.add(name)
    assert len(expected)==47 and len(changed)==11
    return expected,changed,{n:'ok'for n in OLD['NAMES']}
RAW,CHANGED,NAMES=current_expected()
def rows(t):
    found=[l for l in t.splitlines()if l.startswith('R94_PLANE_')]
    by_name={l.split(' ',2)[1]:l for l in found}
    assert len(found)==len(by_name)==47 and len(set(found))==47
    return found,by_name
def target(t,prior_raw):
    s=summary(t,NAMES)
    assert 'panicked at 'not in t and not re.search(r'R94_PLANE_(?:CTOR|DISTANCE|RAY)_REQUIRED ',t)
    found,by_name=rows(t);assert by_name==RAW
    prior_found,prior=rows('\n'.join(prior_raw))
    assert prior==OLD['RAW'] and set(prior)==set(by_name)
    changed={k for k in by_name if prior[k]!=by_name[k]}
    assert changed==CHANGED and len(changed)==11 and len(by_name)-len(changed)==36
    return dict(summary=s,raw=found,changed=sorted(changed),retainedRows=36,ctor=10,new=5,distance=14,ray=18)
def verify(out,prior,repo):
    current_source=SRC['verify'](repo,prior)
    assert (out/'source.log').read_bytes()==(json.dumps(current_source,sort_keys=True,indent=2)+'\n').encode()
    setup={}
    for g in ('versions','source','oracle','fetch'):
        t,d=log(out,g,0);setup[g]=d
        if g=='versions':assert 'rustc 1.101.0' in t and 'cargo 1.101.0' in t and 'v24.22.3' in t and 'Python 3.12.' in t
    assert (out/'oracle.log').read_bytes()==(HERE/'historical'/'expected.json').read_bytes()
    prior_receipt=json.loads((prior/'verify.log').read_bytes())
    assert info((prior/'verify.log').read_bytes())==O['ownerReceipt']
    profiles={}
    for p in PROFILES:
        t,d=log(out,p+'-compile',0)
        assert 'Finished' in t and len(re.findall(r'(?m)^\s*Executable .*r94_plane_finite[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,p+'-plane',0)
        now=target(t,prior_receipt['profiles'][p]['plane']['raw']);now['log']=g
        groups={}
        for k in GROUPS:
            t,g=log(out,p+'-'+k,0)
            v=OLD['retained'](t,p,k)
            prev=prior_receipt['profiles'][p]['retained'][k]
            assert v['summary']==prev['summary'] and list(map(norm_marker,v['raw']))==list(map(norm_marker,prev['raw'])),(p,k,'original admitted old actual retained')
            groups[k]={**v,'log':g,'oldLog':prev['log'],'literalOld':v['raw']==prev['raw']}
        assert sum(v['summary']['passed']for v in groups.values())==136 and sum(len(v['raw'])for v in groups.values())==202
        profiles[p]={'compile':d,'plane':now,'retained':groups}
    assert profiles['debug']['plane']['raw']==profiles['release']['plane']['raw']
    for k in GROUPS:
        assert list(map(norm_marker,profiles['debug']['retained'][k]['raw']))==list(map(norm_marker,profiles['release']['retained'][k]['raw']))
    official=OLD['official'](out)
    assert official==prior_receipt['official']
    for n in ('official-source.json','official.stdout','official.stderr','official.exit'):
        assert (out/n).read_bytes()==(prior/n).read_bytes(),n
    return dict(classification='actual_r94_plane_corrected_runtime_and_retained_complete',actualNativeRuntime=True,actualRuntimePass=28,actualRuntimeFail=0,rawRows=94,changedRows=22,unchangedRows=72,retainedNamed=272,retainedRaw=404,source=current_source,setup=setup,profiles=profiles,official=official,historicalNativeRerun=False)
def manifest(out,prior,repo):
    names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'official.stdout','official.stderr','official.exit','official-source.json','runner.exit','SHA256SUMS'}
    files=list(out.iterdir());assert len(names)==129 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    stored={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in stored;d,n=m.groups();stored[n]=d
    assert len(stored)==128 and stored=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    actual=verify(out,prior,repo);raw=(json.dumps(actual,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r94_plane_corrected_manifest_hard_join',members=129,manifestRows=128,receipt=info(raw),literalReceiptReplay=True,passed=28,failed=0,raw=94,changed=22,unchanged=72,retainedNamed=272,retainedRaw=404)
def selftest(prior):
    prior_join=SRC['V']['verify'](prior)
    assert prior_join['oldRuntimeRed']==22
    raw=json.loads((prior/'verify.log').read_bytes())['profiles']['debug']['plane']['raw']
    good='running 14 tests\n'+'\n'.join(f'test {n} ... ok'for n in NAMES)+'\n'+'\n'.join(RAW.values())+'\ntest result: ok. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n'
    assert target(good,raw)['summary']['passed']==14
    name=next(iter(CHANGED));line=RAW[name]
    bad=[good.replace(line+'\n','',1),good+line,good.replace(line,OLD['RAW'][name],1),good.replace('14 passed','13 passed',1),good+'\nerror[E0599]: missing\n',good+'\nthread x panicked at x\n',good.replace('test '+next(iter(NAMES))+' ... ok','test '+next(iter(NAMES))+' ... FAILED',1)]
    for t in bad:
        try:target(t,raw)
        except AssertionError:pass
        else:raise AssertionError('tampered synthetic corrected accepted')
    try:target(good,raw[:-1])
    except AssertionError:pass
    else:raise AssertionError('missing original raw accepted')
    return dict(classification='pure_archive_replay_and_synthetic_validator_not_runtime',prior=prior_join['oldOwnerReceipt'],rawRows=47,changed=11,unchanged=36,negative=8)
def main():
    a=argparse.ArgumentParser();a.add_argument('out',type=Path,nargs='?');a.add_argument('--manifest',type=Path);a.add_argument('--self-test',action='store_true');a.add_argument('--prior',type=Path,required=True);a.add_argument('--repo',type=Path,default=Path.cwd());p=a.parse_args()
    prior=p.prior.resolve();repo=p.repo.resolve()
    if p.self_test:assert p.out is None and p.manifest is None;r=selftest(prior)
    else:
        assert (p.out is None)!=(p.manifest is None)
        r=manifest(p.manifest.resolve(),prior,repo)if p.manifest else verify(p.out.resolve(),prior,repo)
    print(json.dumps(r,sort_keys=True,indent=None if p.manifest else 2))
if __name__=='__main__':main()
