#!/usr/bin/env python3
"""R97 corrected actual: exact archived original old runtime, current desired and adjacent retained native."""
import argparse,hashlib,json,re,runpy,stat,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'prior-old/verify.py'),run_name='r97_immutable_original_guard')
info,strict=OLD['info'],OLD['strict']
E=OLD['E'];P=OLD['P'];R=OLD['R'];PROFILES=OLD['PROFILES'];GROUPS=OLD['GROUPS']
PIN=strict((HERE/'prior-origin.json').read_bytes())
C=strict((HERE/'current-source.json').read_bytes())
CAPTURES=('versions','source','oracle','prior','fetch',*(f'{p}-{k}'for p in PROFILES for k in ('compile','impulses',*GROUPS)),'verify')
assert len(CAPTURES)==20
class Member:
    def __init__(self,raw,name=''):self.raw,self.name=raw,name
    def __truediv__(self,k):return Member(self.raw,k)
    def iterdir(self):return [Member(self.raw,k)for k in sorted(self.raw)]
    def read_bytes(self):return self.raw[self.name]
    def read_text(self):return self.read_bytes().decode()
    def is_file(self):return self.name in self.raw
    def is_symlink(self):return False
def bytes_file(p):
    assert p.is_file() and not p.is_symlink();return p.read_bytes()
def prior(archive):
    assert PIN['schema']=='tria-r97-center-impulse-original-old-actual-pin-v1'
    assert (PIN['run'],PIN['job'],PIN['artifact'])==(52651776346,162938523485,18199327707)
    assert PIN['originalProviderSuccess'] is PIN['originalOldRuntimeNotRepeated'] is True
    assert PIN['archive']==dict(bytes=69049,sha256='674abfa536025646270d5ce156df8e1da429257f3bdc83137f397cba0424d3cc')
    assert PIN['terminalLog']==dict(bytes=880436,sha256='759b47be1124c4df6872fa0d702edce9662ce2553fca902937b52c3d322794c0')
    assert PIN['originalIndependentReceipt']==dict(bytes=153381,sha256='bae2638f32c968fb73307eed17fbf9dca68bf4ff40d59732efc978a7c2f90db8')
    assert info(bytes_file(archive))==PIN['archive']
    assert {p.name:info(bytes_file(p))for p in (HERE/'prior-old').iterdir()}==PIN['ownerFiles']
    raw={}
    with zipfile.ZipFile(archive)as z:
        ii=z.infolist()
        assert len(ii)==len({x.filename.casefold()for x in ii})==59
        for x in ii:
            n=x.filename
            assert re.fullmatch(r'[A-Za-z0-9_.-]+',n) and n not in ('.','..') and n not in raw
            assert not x.is_dir() and not x.flag_bits&1 and stat.S_IFMT(x.external_attr>>16)in(0,stat.S_IFREG)
            raw[n]=z.read(x)
        assert z.testzip() is None
    assert {n:info(b)for n,b in raw.items()}==PIN['members']
    assert OLD['manifest'](Member(raw))==PIN['originalHardGate']
    recon=OLD['strict'](raw['verify.log'])
    assert recon['source']['chain']==PIN['source'] and recon['source']['scope']['closure']==PIN['scope']
    assert recon['oldRuntimeRed']==26 and recon['healthy']==6 and recon['rawRows']==56 and recon['retainedNamed']==58 and recon['retainedLiteralRaw']==108
    assert info(raw['verify.log'])==PIN['originalHardGate']['receipt']
    # This is the original old verifier, including every genuine final failing
    # assertion and healthy control. No old native commands are executed here.
    return recon,dict(classification='original_actual_old_archive_literal_guard_replayed',archive=PIN['archive'],providerRun=PIN['run'],providerJob=PIN['job'],providerArtifact=PIN['artifact'],terminalLog=PIN['terminalLog'],members=59,manifestRows=58,oldHard=PIN['originalHardGate'],oldRuntimeRepeated=False,originalIndependentReceipt=PIN['originalIndependentReceipt'],originalSource=PIN['source'],scope=PIN['scope'])
def emit(o):return (json.dumps(o,sort_keys=True,indent=2)+'\n').encode()
def check_setup(out):
    assert C['status']=='bound_exact_normalized_and_formatter','unbound cannot certify actual'
    setup={}
    for k in ('versions','source','oracle','prior','fetch'):
        t,h=OLD['log'](out,k,0);setup[k]=h
        if k=='versions':assert 'rustc 1.101.0'in t and 'cargo 1.101.0'in t and 'Python 3.12.'in t
    assert (out/'oracle.log').read_bytes()==(HERE/'prior-old/expected.json').read_bytes()
    s=strict((out/'source.log').read_bytes())
    assert s['classification']=='actual_r97_center_impulse_corrected_exact_focused_source' and s['scope']==C['normalizedScope'] and s['canonicalScope']==C['canonicalScope']['closure'] and s['preformatScope']==C['preformatScope']['closure']
    assert s['chain'][:-1]==C['chain'] and s['chain'][-1]['parents']==[C['chain'][-1]['commit']] and s['formatter']==C['formatter'] and s['fixtureTokens']==C['fixtureTokens'] and s['threeJsPhysicsCounterpart'] is False
    return s,setup
def desired_target(t):
    names=dict.fromkeys(OLD['NAMES'],'ok');s=OLD['summary'](t,names)
    assert 'panicked at ' not in t and '\nfailures:\n' not in t
    rows={c['name']:OLD['row'](c,False)for c in E['cases']}
    WB=OLD['WB'].replace(' actual='+OLD['state'](OLD['OLD_REJ']),' actual='+OLD['state'](OLD['REJ']),1)
    WA='R97_IMPULSE_WORLD_AFTER case=rejected_step state='+OLD['state'](OLD['REJ'])+' other='+str(OLD['ORIG'])+' contacts=0 triggers=0 control_exact=true'
    expected=set(rows.values())|{WB,WA,OLD['WO']}
    lines=[l for l in t.splitlines()if l.startswith('R97_IMPULSE_')]
    assert E['targetCorrectedRuntime']==dict(namedPassed=16,rawCaseRows=26,totalRaw=29,worldRawRows=3)
    assert len(lines)==len(set(lines))==29 and set(lines)==expected
    blocks=list(re.finditer(r'(?m)^---- (r97_impulse_\S+) stdout ----$',t))
    assert len(blocks)==len({b[1]for b in blocks})==16 and set(b[1]for b in blocks)==set(names)
    for i,b in enumerate(blocks):
        part=t[b.end():blocks[i+1].start()if i+1<len(blocks)else t.rfind('\nsuccesses:\n')]
        marks={l for l in part.splitlines()if l.startswith('R97_IMPULSE_')}
        if b[1]=='r97_impulse_rejected_world':want={WB,WA}
        elif b[1]=='r97_impulse_retained_world_ordinary':want={OLD['WO']}
        elif b[1].startswith('r97_impulse_retained_'):
            group='ordinary' if b[1]=='r97_impulse_retained_ordinary' else 'roles'
            want={rows[c['name']]for c in E['cases'] if c['group']==group}
        else:want={rows[b[1].removeprefix('r97_impulse_')]}
        assert marks==want,(b[1],marks,want)
    return dict(summary=s,raw=lines,rowMarkers=26,ordinaryWorldMarkers=1,rejectedWorldBeforeMarkers=1,rejectedWorldAfterMarkers=1,actualExpectedPass=16)
def changed(old,current):
    def by_case(lines):
        d={}
        for l in lines:
            if l.startswith('R97_IMPULSE_ROW '):
                k='row:'+re.search(r' case=(\S+) ',l)[1]
            else:k=l.split(' ',1)[0]
            assert k not in d,k;d[k]=l
        return d
    a,b=by_case(old),by_case(current)
    assert len(a)==28 and len(b)==29 and set(b)-set(a)=={'R97_IMPULSE_WORLD_AFTER'} and set(a)<=set(b)
    changed={n:dict(old=info(a[n].encode()),current=info(b[n].encode()))for n in a if a[n]!=b[n]}
    exact={n:info(a[n].encode())for n in a if a[n]==b[n]}
    red={'row:'+c['name']for c in E['cases']if c['group']=='red'}
    assert len(red)==12 and set(changed)==red|{'R97_IMPULSE_WORLD_BEFORE'} and len(exact)==15
    assert {n for n in exact if n.startswith('row:')}=={'row:'+c['name']for c in E['cases']if c['group']!='red'}
    return dict(changed=changed,literal=exact,new={'R97_IMPULSE_WORLD_AFTER':info(b['R97_IMPULSE_WORLD_AFTER'].encode())},numericChanged=12,rejectedWorldChanged=1,literalCaseRows=14,literalOrdinaryWorldRow=1)
def verify(out,archive):
    old,oldpin=prior(archive);src,setup=check_setup(out)
    assert (out/'prior.log').read_bytes()==emit(oldpin)
    profiles={}
    for p in PROFILES:
        t,h=OLD['log'](out,p+'-compile',0)
        assert 'Finished'in t and len(re.findall(r'(?m)^\s*Executable .*r97_center_impulse[^\n]*$',t))==1 and 'test result:'not in t
        t,g=OLD['log'](out,p+'-impulses',0);now=desired_target(t);now['log']=g
        delta=changed(old['profiles'][p]['impulses']['raw'],now['raw'])
        retained={}
        for k in GROUPS:
            t,g=OLD['log'](out,p+'-'+k,0);r=OLD['retained'](t,k);prev=old['profiles'][p]['retained'][k]
            assert r=={n:prev[n]for n in r},(p,k)
            retained[k]={**r,'log':g}
        assert sum(v['summary']['passed']for v in retained.values())==29 and sum(len(v['raw'])for v in retained.values())==54
        profiles[p]=dict(compile=h,impulses=now,retained=retained,originalOldToCurrent=delta)
    assert set(profiles['debug']['impulses']['raw'])==set(profiles['release']['impulses']['raw'])
    for k in GROUPS:assert set(profiles['debug']['retained'][k]['raw'])==set(profiles['release']['retained'][k]['raw'])
    return dict(classification='actual_r97_center_impulse_corrected_and_retained_complete',originalOld=oldpin,actualNativeRuntime=True,actualNamedPassed=32,actualRawRows=58,oldNamedRedNowPass=26,changedNumericRows=24,rejectedWorldBeforeChanged=2,newRejectedWorldAfter=2,literalCurrentOldRows=30,retainedNamed=58,retainedLiteralRaw=108,source=src,setup=setup,profiles=profiles,threeJsPhysicsCounterpart=False)
def manifest(out,archive):
    files=list(out.iterdir());names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'runner.exit','SHA256SUMS'}
    assert len(names)==62 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==61 and list(rows)==sorted(rows) and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    r=verify(out,archive);raw=emit(r);assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r97_center_impulse_corrected_manifest_hard_join',members=62,manifestRows=61,receipt=info(raw),literalReceiptReplay=True,originalActualOldReplayed=True,actualPassed=32,oldRedNowPass=26,raw=58,retainedNamed=58,retainedLiteralRaw=108,exactOldCurrentChanged=26,exactOldCurrentLiteral=30,newRejectedWorldAfter=2)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path,nargs='?');ap.add_argument('--manifest',type=Path);ap.add_argument('--prior',type=Path,required=True);a=ap.parse_args()
    if a.out is None and a.manifest is None:print(emit(prior(a.prior)[1]).decode(),end='')
    else:
        assert (a.out is None)!=(a.manifest is None)
        print(json.dumps(manifest(a.manifest,a.prior)if a.manifest else verify(a.out,a.prior),sort_keys=True,indent=None if a.manifest else 2))
