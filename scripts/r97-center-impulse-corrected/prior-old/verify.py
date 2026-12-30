#!/usr/bin/env python3
"""Strict actual R97 targeted native old proof: exact final assertion red only."""
import argparse,hashlib,json,re,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def strict(b):
    def pairs(rows):
        d={}
        for k,v in rows:
            assert k not in d,k
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
E=strict((HERE/'expected.json').read_bytes())
P=strict((HERE/'source-pins.json').read_bytes())
R=strict((HERE/'retained.json').read_bytes())
G=R['groups'];PROFILES=('debug','release')
GROUPS=('r73_impulse_linear_supplement','r73_offcenter_impulse_legacy','r73_offcenter_impulse_desired','r26_joint_wake','r96_external_force_accumulation')
CAPTURES=('versions','source','oracle','fetch',*(f'{p}-{k}'for p in PROFILES for k in ('compile','impulses',*GROUPS)),'verify')
assert len(CAPTURES)==19
SUMMARY=re.compile(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$')
TEST_LINE=re.compile(r'(?m)^test (\S+) \.\.\. (ok|FAILED|ignored)$')
BOOTSTRAP=re.compile(r'(?m)^(?:error\[E\d+\]|error: (?:could not compile|failed to|no matching package|could not find|no test target|invalid value)|fatal:|thread .+ panicked at .*cargo/)')
def state(q):return 'State { velocity: '+str(q['velocity'])+', sleeping: '+str(q['sleeping']).lower()+', timer: '+str(q['timer'])+' }'
def row(c,old=True):
    return ('R97_IMPULSE_ROW case='+c['name']+' role='+c['role']+' constructor_mass='+str(c['constructor_mass'])+' constructor_inv_mass='+str(c['constructor_inv_mass'])+' inv_mass='+str(c['inv_mass'])+' impulse='+str(c['impulse'])+' before='+state(c['before'])+' legacy='+state(c['legacy'])+' actual='+state(c['legacy']if old else c['required'])+' required='+state(c['required'])+' other_before='+str(c['unrelatedWords'])+' other_after='+str(c['unrelatedWords']))
def world_state(v,sleeping,timer):return dict(velocity=v,sleeping=sleeping,timer=timer)
def word(x):return struct.unpack('<I',struct.pack('<f',x))[0]
def world_other(position):
    # Independent authored world_body: box half-extents1, mass .5, identity
    # rotation, zero angular/force/torque/damping, default material .35/.5.
    return list(position)+[word(1.),0,0,0]+[0]*9+[word(2.)]+[word(3.)]*3+[0,0,0,0]+[word(1.)]*3+[word(.35),word(.5)]
W=E['world'];ORIG=world_other(map(word,[1.,2.,3.]))
ORD=world_state(W['ordinaryVelocity'],False,0)
REJ=W['rejectedRequiredState'];OLD_REJ=W['rejectedOldState']
WB='R97_IMPULSE_WORLD_BEFORE case=rejected_step impulse='+str([0x7f000000,0,0])+' before='+state(REJ)+' legacy='+state(OLD_REJ)+' actual='+state(OLD_REJ)+' required='+state(REJ)+' other_before='+str(ORIG)+' other_after='+str(ORIG)
WO='R97_IMPULSE_WORLD_ORDINARY case=ordinary_step impulse='+str(W['ordinaryImpulse'])+' velocity='+str(W['ordinaryVelocity'])+' position='+str(W['ordinaryPositionAfter'])+' point='+state(ORD)+' state='+state(ORD)+' other='+str(world_other(W['ordinaryPositionAfter']))+' contacts=0 triggers=0 control_exact=true'
RED={f"r97_impulse_{r['name']}":('R97_IMPULSE_REQUIRED '+r['name'],state(r['legacy']),state(r['required']))for r in E['cases'] if r['group']=='red'}
RED['r97_impulse_rejected_world']=('R97_IMPULSE_REQUIRED rejected_world',state(OLD_REJ),state(REJ))
HEALTHY=('r97_impulse_retained_ordinary','r97_impulse_retained_roles','r97_impulse_retained_world_ordinary')
NAMES={**dict.fromkeys(RED,'FAILED'),**dict.fromkeys(HEALTHY,'ok')}
RAW=set([row(c)for c in E['cases']]+[WB,WO])
assert len(E['cases'])==26 and len(ORIG)==29 and len(RED)==13 and len(NAMES)==16 and len(RAW)==28
assert E['targetOldRuntime']==dict(namedHealthy=3,namedRed=13,rawCaseRows=26,totalRaw=28,worldRawRows=2)
assert set(G)==set(GROUPS)and sum(len(G[k]['names'])for k in GROUPS)==29 and sum(G[k]['markerCount']for k in GROUPS)==54
assert len(G['r96_external_force_accumulation']['caseHashes'])==34 and len(G['r96_external_force_accumulation']['worldRows'])==2
for k in GROUPS:assert P['baseScope']['files'][G[k]['source']]==G[k]['sourcePin']
def summary(t,names):
    assert not BOOTSTRAP.search(t)
    rows=SUMMARY.findall(t);assert len(rows)==1,rows
    k,a,b,i,m,f=rows[0];pa=sum(v=='ok'for v in names.values());fa=sum(v=='FAILED'for v in names.values())
    assert (k,int(a),int(b),int(i),int(m),int(f))==('FAILED'if fa else'ok',pa,fa,0,0,0),rows
    named=TEST_LINE.findall(t);assert len(named)==len(names)and len({n for n,_ in named})==len(named)and dict(named)==names
    assert re.findall(r'(?m)^running (\d+) tests?$',t)==[str(len(names))]
    return dict(status=k,passed=pa,failed=fa,ignored=0,measured=0,filtered=0,actualNamed=[list(x)for x in named])
def target(t):
    s=summary(t,NAMES)
    lines=[l for l in t.splitlines()if l.startswith('R97_IMPULSE_')]
    assert len(lines)==len(set(lines))==28 and set(lines)==RAW
    assert t.count('panicked at ')==13
    failures=re.findall(r'(?m)^    (r97_impulse_\S+)$',t[t.rfind('\nfailures:\n'):])
    assert len(failures)==13 and set(failures)==set(RED)
    blocks=list(re.finditer(r'(?m)^---- (r97_impulse_\S+) stdout ----$',t))
    assert len(blocks)==len({x[1]for x in blocks})==16 and set(x[1]for x in blocks)==set(NAMES)
    for i,b in enumerate(blocks):
        test=b[1];end=blocks[i+1].start()if i+1<len(blocks)else t.rfind('\nfailures:\n')
        part=t[b.end():end]
        if test in RED:
            msg,left,right=RED[test]
            assert len(re.findall(r"thread '"+re.escape(test)+r"'(?: \(\d+\))? panicked at (?:[^\n]*[/\\])?r97_center_impulse\.rs:\d+:\d+:",part))==1,test
            key='assertion '+chr(96)+'left == right'+chr(96)+' failed: '+msg
            assert part.splitlines().count(key)==1,(test,key)
            m=re.search(re.escape(key)+r'\n\s*left: ([^\n]+)\n\s*right: ([^\n]+)',part)
            assert m and (m[1],m[2])==(left,right),test
            required_row=WB if test=='r97_impulse_rejected_world'else next(row(c)for c in E['cases']if 'r97_impulse_'+c['name']==test)
            assert required_row in part.splitlines(),test
        else:
            assert 'panicked at 'not in part,test
    return dict(summary=s,raw=lines,rowMarkers=26,ordinaryWorldMarkers=1,rejectedWorldBeforeMarkers=1,rejectedWorldAfterMarkers=0,exactFinalAssertionRows=13)
def retained(t,k):
    assert 'panicked at 'not in t
    r=G[k];s=summary(t,dict.fromkeys(r['names'],'ok'))
    lines=t.splitlines();last=next(i for i,l in enumerate(lines)if SUMMARY.fullmatch(l));first=next(i for i,l in enumerate(lines[:last])if l=='successes:')
    output=lines[first:last]
    if k=='r96_external_force_accumulation':
        marks=[l for l in lines if l.startswith('R96_FORCE_')];rows={};world=[]
        assert len(marks)==len(set(marks))==36
        for l in marks:
            m=re.match(r'R96_FORCE_ROW case=(\S+) ',l)
            if m:
                name=m[1];assert name not in rows
                rows[name]=info(l.encode())
            else:
                assert l.startswith('R96_FORCE_WORLD ');world.append(l)
        assert rows==r['caseHashes'] and len(world)==2 and set(world)==set(r['worldRows'])
    else:
        marks=[l for l in lines if l.startswith('R73_IMPULSE_')]
        assert len(marks)==len(set(marks))==len(r['literalRows']) and set(marks)==set(r['literalRows'])
    assert len(marks)==r['markerCount']
    return dict(summary=s,raw=marks,actualStdout=output,scope='new own same-host actual retained tests; R73 literal expectations and historical corrected R96 exact raw line digests joined, no historical archive physical reread')
def log(out,name,status):
    assert (out/(name+'.exit')).read_bytes()==f'{status}\n'.encode() and (out/(name+'.tee.exit')).read_bytes()==b'0\n',(name,status)
    raw=(out/(name+'.log')).read_bytes();assert raw;t=raw.decode();assert not BOOTSTRAP.search(t)
    return t,info(raw)
def projected():
    old=P['baseScope'];f=P['fixture'];assert len(old['files'])==124 and f['path'] not in old['files']
    rows={**old['files'],f['path']:{k:v for k,v in f.items()if k!='path'}}
    b=b''.join(f'{v["mode"]} blob {v["blob"]}\t{n}'.encode()+b'\0'for n,v in sorted(rows.items()))
    q=dict(closure=dict(entries=len(rows),**info(b)),files=rows)
    assert len(rows)==125 and q['closure']==P['projectedCanonicalClosure']
    return q
def verify(out):
    assert P['status']=='bound_exact_accepted_main_and_canonical','unbound cannot claim actual'
    setup={}
    for k in ('versions','source','oracle','fetch'):
        t,h=log(out,k,0);setup[k]=h
        if k=='versions':assert 'rustc 1.101.0'in t and 'cargo 1.101.0'in t and 'Python 3.12.'in t
    assert (out/'oracle.log').read_bytes()==(HERE/'expected.json').read_bytes()
    src=strict((out/'source.log').read_bytes())
    assert src['classification']=='actual_r97_center_impulse_old_exact_focused_source'and src['scope']==projected() and src['chain'][0]['commit']==P['base'] and src['chain'][0]['tree']==P['baseTree'] and src['chain'][0]['parents']==P['baseParents'] and src['chain'][1]['commit']==P['canonical'] and src['chain'][1]['tree']==P['canonicalTree'] and src['chain'][1]['parents']==[P['base']] and src['chain'][2]['parents']==[P['canonical']] and src['threeJsPhysicsCounterpart']is False
    profiles={}
    for p in PROFILES:
        t,h=log(out,p+'-compile',0)
        assert 'Finished'in t and len(re.findall(r'(?m)^\s*Executable .*r97_center_impulse[^\n]*$',t))==1 and 'test result:'not in t
        t,g=log(out,p+'-impulses',101);now=target(t);now['log']=g
        prior={}
        for k in GROUPS:
            t,g=log(out,p+'-'+k,0);prior[k]={**retained(t,k),'log':g}
        assert sum(v['summary']['passed']for v in prior.values())==29 and sum(len(v['raw'])for v in prior.values())==54
        profiles[p]=dict(compile=h,impulses=now,retained=prior)
    assert set(profiles['debug']['impulses']['raw'])==set(profiles['release']['impulses']['raw'])
    for k in GROUPS:assert set(profiles['debug']['retained'][k]['raw'])==set(profiles['release']['retained'][k]['raw'])
    return dict(classification='actual_r97_center_impulse_old_final_assertion_red_and_retained_complete',actualNativeRuntime=True,oldRuntimeRed=26,healthy=6,rawRows=56,retainedNamed=58,retainedLiteralRaw=108,source=src,setup=setup,profiles=profiles,historicalR96Scope=R['history'],threeJsPhysicsCounterpart=False)
def manifest(out):
    files=list(out.iterdir());names={f'{g}.{x}'for g in CAPTURES for x in ('log','exit','tee.exit')}|{'runner.exit','SHA256SUMS'}
    assert len(names)==59 and {p.name for p in files}==names and all(p.is_file()and not p.is_symlink()for p in files)
    rows={}
    for l in (out/'SHA256SUMS').read_text().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.-]+)',l);assert m and m[2]not in rows;rows[m[2]]=m[1]
    assert len(rows)==58 and rows=={p.name:info(p.read_bytes())['sha256']for p in files if p.name!='SHA256SUMS'}
    assert (out/'runner.exit').read_bytes()==(out/'verify.exit').read_bytes()==(out/'verify.tee.exit').read_bytes()==b'0\n'
    r=verify(out);raw=(json.dumps(r,sort_keys=True,indent=2)+'\n').encode();assert raw==(out/'verify.log').read_bytes()
    return dict(classification='actual_r97_old_center_impulse_manifest_hard_join',members=59,manifestRows=58,receipt=info(raw),literalReceiptReplay=True,oldRed=26,healthy=6,raw=56,retainedNamed=58,retainedLiteralRaw=108)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path,nargs='?');ap.add_argument('--manifest',type=Path);a=ap.parse_args()
    assert (a.out is None)!=(a.manifest is None)
    print(json.dumps(manifest(a.manifest)if a.manifest else verify(a.out),sort_keys=True,indent=None if a.manifest else 2))
