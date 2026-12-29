#!/usr/bin/env python3
"""Actual corrected Physics, exact required/retained original raw, and sealed manifest."""
import argparse,hashlib,itertools,json,re,runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'current-pins.json').read_bytes())
O=json.loads((HERE/'prior-old-actual.json').read_bytes())
E=json.loads((HERE/'historical'/'expected.json').read_bytes())
V=runpy.run_path(str(HERE/'verify-prior.py'),run_name='literal_prior_actual')
H=V['H']
info,summary,accum,retained,log=(H[k]for k in ('info','summary','accum','retained','log'))
PROFILES=H['PROFILES'];GROUPS=H['GROUPS']
CAPTURES=('versions','prior','source','oracle','fetch',*(f'{p}-{k}'for p in PROFILES for k in ('compile','forces',*GROUPS)),'verify')
assert len(CAPTURES)==24
NAMES=dict.fromkeys(H['NAMES'],'ok')
assert len(NAMES)==17
RED={r['name']for r in E['rows']if r['red']}
assert len(RED)==12
# Canonical raw model and only a recovered formerly-nonfinite torque lane's
# zero sign may differ. The fixture explicitly records compared canonical zero.
def cases(lines):
    out={}
    for line in lines:
        m=re.match(r'^R96_FORCE_ROW case=(\S+) ',line);assert m and m[1]not in out
        out[m[1]]=line
    return out
OLD=cases(E['rawReferences']['oldRows']);WANT=cases(E['rawReferences']['desiredCanonicalRows'])
assert len(OLD)==len(WANT)==34 and set(OLD)==set(WANT)
assert {k for k in OLD if OLD[k]!=WANT[k]}==RED
def variants(row,line):
    want=row['required'];permit=[i for i,(a,b)in enumerate(zip(row['legacy']['torque'],want['torque'],strict=True))
        if row['recovery'] and a&0x7f800000==0x7f800000 and b==0]
    result=set()
    for choices in itertools.product((0,0x80000000),repeat=len(permit)):
        q={**want,'torque':want['torque'][:]}
        for i,v in zip(permit,choices,strict=True):q['torque'][i]=v
        a=' actual='+accum(want)+' compared='
        assert line.count(a)==1
        result.add(line.replace(a,' actual='+accum(q)+' compared='))
    return result
ALLOWED={r['name']:variants(r,WANT[r['name']])for r in E['rows']}
def target(t):
    s=summary(t,NAMES);assert 'panicked at 'not in t
    raw=[l for l in t.splitlines()if l.startswith('R96_FORCE_')]
    assert len(raw)==len(set(raw))==36
    rows=cases(l for l in raw if l.startswith('R96_FORCE_ROW '))
    assert set(rows)==set(WANT)and all(rows[k]in ALLOWED[k]for k in rows)
    wo=E['rawReferences']['ordinaryWorld'];wr=E['rawReferences']['desiredOnlyRejectedWorld']
    worlds=[l for l in raw if l.startswith('R96_FORCE_WORLD ')]
    assert len(worlds)==2 and set(worlds)=={wo,wr}
    assert {k for k in rows if rows[k]!=OLD[k]}==RED
    return dict(summary=s,raw=raw,cases=rows,canonical=[WANT[k]for k in sorted(rows)],
        changedOldCases=sorted(RED),retainedOldCases=sorted(set(rows)-RED),rowMarkers=34,
        ordinaryWorldMarkers=1,rejectedWorldMarkers=1,recoveredZeroSignOnly=sorted(k for k in rows if rows[k]!=WANT[k]))
def verify(out,prior):
    assert P['status']=='bound_exact_formatter_normalized','unbound cannot claim actual'
    setup={}
    for k in ('versions','prior','source','oracle','fetch'):
        t,h=log(out,k,0);setup[k]=h
        if k=='versions':assert 'rustc 1.101.0'in t and 'cargo 1.101.0'in t and 'Python 3.12.'in t
    p=V['verify'](prior)
    assert (json.dumps(p,sort_keys=True,indent=2)+'\n').encode()==(out/'prior.log').read_bytes()
    assert (out/'oracle.log').read_bytes()==(HERE/'historical'/'expected.json').read_bytes()
    src=json.loads((out/'source.log').read_bytes())
    assert src['classification']=='actual_r96_external_force_corrected_exact_focused_source'and src['scope']==P['normalizedScope']
    assert src['canonicalCarryforward']==P['canonicalClosure']and len(src['scope']['files'])==124
    assert src['productPaths']==P['productPaths']and src['formatterPaths']==P['formatterPaths']and src['formatter']==P['formatter']
    assert src['chain'][:-1]==[P[k]for k in ('acceptedBase','canonicalV1','canonicalV3','canonicalV4','preformat','normalized','oldHelper')]
    assert src['chain'][-1]['parents']==[P['normalized']['commit']]
    assert src['historicalNativeRerun']is False and src['threeJsPhysicsCounterpart']is False
    old=json.loads((prior/'verify.log').read_bytes());profiles={}
    for profile in PROFILES:
        t,h=log(out,profile+'-compile',0)
        assert 'Finished'in t and len(re.findall(r'(?m)^\s*Executable .*r96_external_force_accumulation[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,profile+'-forces',0);now=target(t);now['log']=g
        oldforce=old['profiles'][profile]['forces']
        assert set(oldforce['raw'])==H['RAW']
        assert all(now['cases'][k]==OLD[k]for k in set(OLD)-RED)
        assert E['rawReferences']['ordinaryWorld'] in oldforce['raw'] and E['rawReferences']['ordinaryWorld']in now['raw']
        assert E['rawReferences']['desiredOnlyRejectedWorld']not in oldforce['raw']
        prior_controls={}
        for k in GROUPS:
            t,g=log(out,profile+'-'+k,0);n=retained(t,k);o=old['profiles'][profile]['retained'][k]
            assert n['summary']==o['summary'] and set(n['raw'])==set(o['raw'])
            # Compare complete actual stdout content, not timing, compile paths
            # or a claimed same physical host across the two provider runs.
            assert n['actualStdout']==o['actualStdout'],(profile,k)
            prior_controls[k]={**n,'log':g,'historicalV1ActualStdoutLiteral':True}
        assert sum(x['summary']['passed']for x in prior_controls.values())==28
        assert sum(len(x['raw'])for x in prior_controls.values())==18
        profiles[profile]=dict(compile=h,forces=now,retained=prior_controls)
    assert profiles['debug']['forces']['canonical']==profiles['release']['forces']['canonical']
    assert all(set(profiles['debug']['retained'][k]['raw'])==set(profiles['release']['retained'][k]['raw'])for k in GROUPS)
    return dict(classification='actual_r96_external_force_corrected_and_original_old_retained_complete',
        actualNativeRuntime=True,desiredNamed=34,changedOldRows=24,retainedOwnRaw=46,correctedRaw=72,
        retainedNamed=56,retainedLiteralRaw=36,historicalNativeRerun=False,source=src,setup=setup,
        prior=p,profiles=profiles,threeJsPhysicsCounterpart=False)
def manifest(out,prior):
    files=list(out.iterdir());names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'runner.exit','SHA256SUMS'}
    assert len(names)==74 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==73 and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    r=verify(out,prior);raw=(json.dumps(r,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r96_corrected_external_force_manifest_hard_join',members=74,manifestRows=73,
        receipt=info(raw),literalReceiptReplay=True,desiredNamed=34,changedOldRows=24,retainedOwnRaw=46,
        correctedRaw=72,retainedNamed=56,retainedLiteralRaw=36,historicalNativeRerun=False)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('out',type=Path,nargs='?');a.add_argument('--manifest',type=Path);a.add_argument('--prior',type=Path,required=True);p=a.parse_args()
    assert (p.out is None)!=(p.manifest is None)
    print(json.dumps(manifest(p.manifest,p.prior)if p.manifest else verify(p.out,p.prior),sort_keys=True,indent=None if p.manifest else 2))
