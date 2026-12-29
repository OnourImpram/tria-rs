#!/usr/bin/env python3
"""Strict old source/model/runtime/retained/manifest verifier. No synthetic evidence accepted."""
import argparse,hashlib,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
E=json.loads((HERE/'expected.json').read_bytes());P=json.loads((HERE/'source-pins.json').read_bytes());R=json.loads((HERE/'retained.json').read_bytes())
PROFILES=('debug','release')
GROUPS=('r73_offcenter_impulse_legacy','r73_offcenter_impulse_desired','r73_impulse_linear_supplement','r26_joint_wake','r19_capsule_inertia','r16_mass_admission','r9_sleep_audit')
CAPTURES=('versions','source','oracle','fetch',*(f'{p}-{k}'for p in PROFILES for k in ('compile','forces',*GROUPS)),'verify')
assert len(CAPTURES)==23
SUMMARY=re.compile(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$')
TEST_LINE=re.compile(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored)$')
BOOTSTRAP=re.compile(r'(?m)^(?:error\[E\d+\]|error: (?:could not compile|failed to|no matching package|could not find|no test target|invalid value)|fatal:|thread .+ panicked at .*cargo/)')
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def accum(q):return 'Accum { force: '+str(q['force'])+', torque: '+str(q['torque'])+', sleeping: '+str(q['sleeping']).lower()+', timer: '+str(q['timer'])+' }'
RED={f"r96_force_{r['name']}":('R96_FORCE_REQUIRED '+r['name'],accum(r['legacy']),accum(r['required']))for r in E['rows'] if r['red']}
HEALTHY=('r96_force_retained_ordinary','r96_force_retained_signed_zero','r96_force_retained_fixed_roles','r96_force_retained_input_denials','r96_force_retained_world_ordinary_step')
NAMES={**dict.fromkeys(RED,'FAILED'),**dict.fromkeys(HEALTHY,'ok')}
RAW=set(E['rawReferences']['oldRows']+[E['rawReferences']['ordinaryWorld']])
assert len(RED)==12 and len(NAMES)==17 and len(RAW)==35 and E['oldRed']==12 and E['recoveryRows']==6
assert len(R)==7 and sum(len(R[k]['names'])for k in GROUPS)==28 and sum(len(R[k]['literalRows'])for k in GROUPS)==18
def summary(t,names):
    assert not BOOTSTRAP.search(t)
    rows=SUMMARY.findall(t);assert len(rows)==1,rows
    k,a,b,i,m,f=rows[0];pa=sum(v=='ok'for v in names.values());fa=sum(v=='FAILED'for v in names.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if fa else'ok',pa,fa,0,0,0),rows
    named=TEST_LINE.findall(t);assert len(named)==len(names)and len({n for n,_ in named})==len(named)and dict(named)==names
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(names))]
    return dict(status=k,passed=pa,failed=fa,ignored=0,measured=0,filtered=0,actualNamed=[list(x)for x in named])
def target(t):
    s=summary(t,NAMES);lines=[l for l in t.splitlines()if l.startswith('R96_FORCE_')]
    assert len(lines)==len(set(lines))==35 and set(lines)==RAW
    assert t.count('panicked at ')==12
    failures=re.findall(r'(?m)^    (r96_force_\S+)$',t[t.rfind('\nfailures:\n'):]);assert len(failures)==12 and set(failures)==set(RED)
    for test,(msg,left,right)in RED.items():
        assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r96_external_force_accumulation\.rs:\d+:\d+:",t))==1,test
        key='assertion '+chr(96)+'left == right'+chr(96)+' failed: '+msg
        assert t.splitlines().count(key)==1,(test,key)
        m=re.search(re.escape(key)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',t)
        assert m and (m[1],m[2])==(left,right),test
    return dict(summary=s,raw=lines,rowMarkers=34,ordinaryWorldMarkers=1,rejectedWorldMarkers=0,exactFinalAssertionRows=12)
def retained(t,k):
    assert 'panicked at 'not in t
    r=R[k];s=summary(t,dict.fromkeys(r['names'],'ok'))
    lines=t.splitlines();last=next(i for i,l in enumerate(lines)if SUMMARY.fullmatch(l));first=next(i for i,l in enumerate(lines[:last])if l=='successes:')
    # Retain every actual stdout section line, including complete human numeric
    # observations. Neither timings nor these observations are predicted as a
    # historical archive match; corrected proof compares same-profile raw.
    output=lines[first:last]
    marks=[l for l in lines if l.startswith('R73_IMPULSE_')]
    assert len(marks)==len(set(marks))==len(r['literalRows']) and set(marks)==set(r['literalRows'])
    return dict(summary=s,raw=marks,actualStdout=output,scope='same-host accepted frozen source; literal R73 data from admitted independent authored expectation strings; full actual observations retained, no historical runtime archive reread')
def log(out,name,status):
    assert (out/(name+'.exit')).read_bytes()==f'{status}\n'.encode() and (out/(name+'.tee.exit')).read_bytes()==b'0\n',(name,status)
    raw=(out/(name+'.log')).read_bytes();assert raw;t=raw.decode();assert not BOOTSTRAP.search(t)
    return t,info(raw)
def verify(out):
    assert P['status']=='bound_exact_accepted_main_and_canonical','unbound cannot claim actual'
    setup={}
    for k in ('versions','source','oracle','fetch'):
        t,h=log(out,k,0);setup[k]=h
        if k=='versions':assert 'rustc 1.101.0'in t and 'cargo 1.101.0'in t and 'Python 3.12.'in t
    assert (out/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    src=json.loads((out/'source.log').read_bytes())
    assert src['classification']=='actual_r96_external_force_old_exact_focused_source'and src['scope']['closure']==P['projectedCanonicalClosure'] and len(src['scope']['files'])==123 and src['chain'][0]['commit']==P['base'] and src['chain'][1]['commit']==P['canonical'] and src['threeJsPhysicsCounterpart']is False
    profiles={}
    for p in PROFILES:
        t,h=log(out,p+'-compile',0)
        assert 'Finished'in t and len(re.findall(r'(?m)^\s*Executable .*r96_external_force_accumulation[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,p+'-forces',101);now=target(t);now['log']=g
        prior={}
        for k in GROUPS:
            t,g=log(out,p+'-'+k,0);prior[k]={**retained(t,k),'log':g}
        assert sum(v['summary']['passed']for v in prior.values())==28 and sum(len(v['raw'])for v in prior.values())==18
        profiles[p]=dict(compile=h,forces=now,retained=prior)
    assert set(profiles['debug']['forces']['raw'])==set(profiles['release']['forces']['raw'])
    for k in GROUPS:assert set(profiles['debug']['retained'][k]['raw'])==set(profiles['release']['retained'][k]['raw'])
    return dict(classification='actual_r96_external_force_old_final_assertion_red_and_retained_complete',actualNativeRuntime=True,oldRuntimeRed=24,healthy=10,rawRows=70,retainedNamed=56,retainedLiteralRaw=36,source=src,setup=setup,profiles=profiles,threeJsPhysicsCounterpart=False)
def manifest(out):
    files=list(out.iterdir());names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'runner.exit','SHA256SUMS'}
    assert len(names)==71 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==70 and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    r=verify(out);raw=(json.dumps(r,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r96_old_external_force_manifest_hard_join',members=71,manifestRows=70,receipt=info(raw),literalReceiptReplay=True,oldRed=24,healthy=10,raw=70,retainedNamed=56,retainedLiteralRaw=36)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path,nargs='?');ap.add_argument('--manifest',type=Path);a=ap.parse_args()
    assert (a.out is None)!=(a.manifest is None)
    print(json.dumps(manifest(a.manifest)if a.manifest else verify(a.out),sort_keys=True,indent=None if a.manifest else 2))
