"""R98 actual old/new static face proof; strict raw and Rust harness validation."""
import argparse,json,pathlib,re,hashlib,subprocess,sys
from collections import Counter
P=pathlib.Path(__file__).resolve().parent
U=2**32-1
M=[U]*8
h=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:dict(bytes=len(b),sha256=h(b))
def fail(ok,context):
    if not ok: raise AssertionError(context)
def read_json(path): return json.loads(path.read_bytes())
cases=read_json(P/'expected.json')
retained=read_json(P/'retained.json')
lookup={c['name']:c for c in cases}
assert len(lookup)==len(cases)==15
red={('r98_face_recover_'+c['name']):(c['name'],False) for c in cases if c['mode']=='recover'}
red['r98_face_recover_mixed_sliver']=('integer_sliver',True)
healthy=['r98_face_retain_inexact_some','r98_face_retain_lone_denials','r98_face_retain_mixed_denials','r98_face_retain_nontriangles_and_empty','r98_face_retain_ordinary']
target_names=sorted(set(red)|set(healthy))
assert len(red)==9 and len(target_names)==14
face_keys={(c['name'],False)for c in cases}|{('integer_sliver',True)}|{(c['name'],True)for c in cases if not c['required']}
typed={'line':2,'point':2,'empty':1}
assert len(face_keys)==21 and len(typed)==3
def ray(point,normal): return [7,0x3f800000,*point,*normal]
def expected(c,mixed,mode):
    good=c['oldSome'] if mode=='old' else c['required']
    admitted=good or mixed
    rays=[M.copy()for _ in range(5)]
    p=c['probe']
    if good and p is not None:
        rays[0]=ray(p['center'],p['front'])
        rays[1]=ray(p['center'],p['back'])
    if mixed: rays[4]=ray([0xc0e00000,0xc0e00000,0],[0,0,0x3f800000])
    return dict(name=c['name'],mixed=mixed,oldCross=c['oldCross'],oldSome=c['oldSome'],edgesUsable=c['edgesUsable'],probe=p is not None,status=0 if admitted else 1,body=7 if admitted else U,mesh=1 if admitted else U,after=7+int(admitted),nextBody=7+int(admitted),nextMesh=1+int(admitted),accumulator=0x3c000000,points=c['points'],rays=rays)
def boolean(x):
    fail(x in ('true','false'),'boolean')
    return x=='true'
def raw_face(line):
    f=line.split('|');fail(len(f)==18 and f[0]=='R98_FACE','face field count')
    fail(f[16:]==['source_exact=true','state_exact=true'],'face state/source')
    x=dict(name=f[1],mixed=boolean(f[2]),oldCross=json.loads(f[3]),oldSome=boolean(f[4]),edgesUsable=boolean(f[5]),probe=boolean(f[6]),status=int(f[7]),body=int(f[8]),mesh=int(f[9]),after=int(f[10]),nextBody=int(f[11]),nextMesh=int(f[12]),accumulator=int(f[13]),points=json.loads(f[14]),rays=json.loads(f[15]))
    return x
def raw_typed(line):
    f=line.split('|');fail(len(f)==9 and f[0]=='R98_FACE_TYPED'and f[7:]==['source_exact=true','state_exact=true'],'typed fields')
    fail(f[1] in typed,'typed name')
    fail([int(x)for x in f[2:7]]==[typed[f[1]],U,7,7,1],'typed exact denial')
    return f[1]
def compare_face(x,mode):
    e=expected(lookup[x['name']],x['mixed'],mode)
    for k in e:
        if k!='rays': fail(x[k]==e[k],(mode,x['name'],x['mixed'],k,x[k],e[k]))
    fail(isinstance(x['rays'],list)and len(x['rays'])==5,'five actual ray rows')
    for a,b in zip(x['rays'],e['rays'],strict=True):
        fail(isinstance(a,list) and len(a)==len(b)==8 and all(type(v)is int and 0<=v<=U for v in a),'raw ray words')
        # A unit normal zero component has no sign contract for a recovered
        # face. For old successful normals this model compares numeric zeros,
        # while the corrected join below requires the complete raw old bits.
        fail(a[:5]==b[:5] and all(x==y or (x==0x80000000 and y==0)for x,y in zip(a[5:],b[5:],strict=True)),(mode,x['name'],a,b))
def marker_lines(stdout,prefix):
    result=[]
    for line in stdout.splitlines():
        if prefix not in line: continue
        start=line.find(prefix)
        base=line[:start]
        fail(base=='' or bool(re.fullmatch(r'test [A-Za-z0-9_:]+ \.\.\. ',base)),('marker lead',base))
        result.append(line[start:])
    return result
def harness(stdout,stderr,names,failed,filtered):
    fail(stdout.count('running '+str(len(names))+' tests')==1 or (len(names)==1 and stdout.count('running 1 test')==1),'actual test count')
    observed=re.findall(r'(?m)^test ([A-Za-z0-9_:]+) \.\.\. ',stdout)
    fail(sorted(observed)==sorted(names) and len(observed)==len(names),('actual named test set',observed,names))
    summary=re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$',stdout)
    fail(summary==[('FAILED' if failed else 'ok',str(len(names)-len(failed)),str(len(failed)),'0','0',str(filtered))],('actual test summary',summary))
    if failed:
        final=re.findall(r'(?m)^failures:\n((?:    [A-Za-z0-9_:]+\n)+)',stdout)
        fail(len(final)==1 and sorted(x.strip()for x in final[0].splitlines())==sorted(failed),'actual terminal named failures')
    else: fail('panicked at' not in stderr and 'failures:' not in stdout,'unexpected failed test')
    fail(not re.search(r'(?m)^error(?:\[E\d+\])?: (?!test failed, to rerun pass)',stderr),'unexpected compiler/process diagnostic')
    return dict(names=observed,summary=summary[0])
def target(stdout,stderr,rc,mode):
    wanted=sorted(red)if mode=='old'else []
    fail(rc==(101 if wanted else 0),'actual target exit')
    stats=harness(stdout,stderr,target_names,wanted,0)
    actual=marker_lines(stdout,'R98_FACE')
    fail(len(actual)==24,'complete actual raw row count')
    seen=set();seen_typed=set()
    for line in actual:
        if line.startswith('R98_FACE_TYPED|'):
            key=raw_typed(line);fail(key not in seen_typed,'duplicate typed');seen_typed.add(key)
        else:
            x=raw_face(line);key=(x['name'],x['mixed']);fail(key in face_keys and key not in seen,'face row coverage');seen.add(key)
            compare_face(x,mode)
    fail(seen==face_keys and seen_typed==set(typed),'complete actual raw keys')
    panic=re.findall(r"(?m)^thread '([A-Za-z0-9_:]+)'(?: \([0-9]+\))? panicked at ([^\n]+):([0-9]+):([0-9]+):\n([^\n]+)",stderr)
    if mode=='old':
        fail(len(panic)==9 and stderr.count('panicked at')==9,'nine final actual panics')
        seen=set()
        for name,path,line,col,msg in panic:
            fail(name in red and name not in seen,'named final panic');seen.add(name)
            c,m=red[name]
            fail(path.replace('\\','/').endswith('crates/tria-physics/tests/r98_collider_face_admission.rs')and line=='380'and col=='5','exact preformat final assertion site')
            fail(msg==f'R98 required static face admission: {c} mixed={str(m).lower()}','exact final panic reason')
        fail(seen==set(red),'all named final red')
    else: fail(not panic and 'panicked at' not in stderr,'corrected no panic')
    return dict(**stats,raw=actual,panics=[list(x)for x in panic],exit=rc)
def join(old,current):
    oldmap={};currentmap={}
    def keyed(dst,raw):
        for line in raw:
            if line.startswith('R98_FACE_TYPED|'): dst[('typed',raw_typed(line))]=line
            else:
                x=raw_face(line);dst[(x['name'],x['mixed'])]=line
    keyed(oldmap,old['raw']);keyed(currentmap,current['raw'])
    fail(set(oldmap)==set(currentmap),'exact key join')
    changed=set(red.values())
    fail(len(changed)==9,'nine expected updated rows')
    for key in oldmap:
        if key not in changed:
            fail(currentmap[key]==oldmap[key],('literal old retained row',key))
            continue
        a,b=raw_face(oldmap[key]),raw_face(currentmap[key])
        for k in ['name','mixed','oldCross','oldSome','edgesUsable','probe','accumulator','points']:
            fail(a[k]==b[k],('immutable input/legacy witness',key,k))
        fail(oldmap[key]!=currentmap[key],('genuine recovery row',key))
        if a['mixed']: fail(a['rays'][4]==b['rays'][4],'existing healthy component literal')
    return dict(changed=sorted([list(k)for k in changed]),retainedCount=len(oldmap)-len(changed))
def capture(out,base):
    raw=[(out/(base+'.'+kind)).read_bytes()for kind in ['stdout','stderr','status']]
    fail(re.fullmatch(rb'(?:0|[1-9][0-9]*)\n',raw[2])is not None,'real process status form')
    return raw[0].decode(),raw[1].decode(),int(raw[2]),dict(zip(['stdout','stderr','status'],map(pin,raw)))
def prefix_for(expect):
    if expect['test'].startswith('r65'): return 'R65_RAY_ALL_'
    if expect['test'].startswith('r69'): return 'R69_MESH_'
    if expect['test'].startswith('r74'): return 'R74_MESH_SWEEP_'
    return 'R98_NEVER_EXPECTED_MARKER'
def files_expected():
    names=['fetch']
    for profile in ['debug','release']:
        names.extend([profile+'.compile',profile+'.target'])
        names.extend(profile+'.retained'+str(i)for i in range(len(retained)))
    return {n+'.'+k for n in names for k in ['stdout','stderr','status']}|{'source.actual.json'}
def verify(out,mode,prior=None):
    fail(set(p.name for p in out.iterdir() if p.is_file())==files_expected() or set(p.name for p in out.iterdir() if p.is_file())==files_expected()|{'verify.actual.json','manifest.sha256'},'exact capture inventory')
    fetch=capture(out,'fetch');fail(fetch[2]==0,'actual locked fetch')
    source=read_json(out/'source.actual.json')
    pin_source=read_json(P/'source-pins.json')
    fail(source['canonical']==pin_source['canonical'] and source['sourcePinSHA']==h((P/'source-pins.json').read_bytes()),'actual focused source pin')
    result=dict(mode=mode,source=source,fetch=fetch[3],profiles={})
    for profile in ['debug','release']:
        compile=capture(out,profile+'.compile')
        fail(compile[2]==0 and 'Finished ' in compile[1]and 'Executable ' in compile[1] and 'test result:' not in compile[0],'actual compile-only target, no execution')
        live=capture(out,profile+'.target');t=target(*live[:3],mode)
        t['captures']=live[3]
        p=dict(compile=compile[3],target=t,retained=[])
        for i,expect in enumerate(retained):
            a=capture(out,profile+'.retained'+str(i));fail(a[2]==0,'retained actual status')
            stats=harness(a[0],a[1],expect['names'],[],expect['filtered'])
            markers=marker_lines(a[0],prefix_for(expect))
            fail(Counter(markers)==Counter(expect['markers']),'literal retained source marker rows')
            p['retained'].append(dict(test=expect['test'],filter=expect['filter'],**stats,raw=markers,captures=a[3]))
        if prior is not None:
            old=prior['profiles'][profile]
            p['oldCurrentJoin']=join(old['target'],t)
            for x,y in zip(p['retained'],old['retained'],strict=True):
                fail(x['test']==y['test'] and x['filter']==y['filter']and x['names']==y['names']and x['summary']==y['summary'] and x['raw']==y['raw'],'same-host retained exact raw')
        result['profiles'][profile]=p
    return result
def manifest(out):
    paths=sorted(files_expected()|{'verify.actual.json'})
    return ''.join(h((out/p).read_bytes())+'  '+p+'\n'for p in paths).encode()
def main():
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['old','corrected']);a.add_argument('out',type=pathlib.Path);a.add_argument('--prior',type=pathlib.Path);a.add_argument('--hard',action='store_true');ns=a.parse_args()
    prior=read_json(ns.prior) if ns.prior else None
    fail((ns.mode=='corrected')==(prior is not None),'mode/prior binding')
    result=verify(ns.out,ns.mode,prior)
    proof=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    if ns.hard:
        actual_source=subprocess.check_output([sys.executable,'-B',str(P/'verify-source.py')])
        fail(actual_source==(ns.out/'source.actual.json').read_bytes(),'literal source hard replay')
        fail(proof==(ns.out/'verify.actual.json').read_bytes(),'literal hard replay result')
        fail(manifest(ns.out)==(ns.out/'manifest.sha256').read_bytes(),'literal complete manifest')
        fail(set(p.name for p in ns.out.iterdir())==files_expected()|{'verify.actual.json','manifest.sha256'},'hard complete exact directory')
    else:
        (ns.out/'verify.actual.json').write_bytes(proof)
        (ns.out/'manifest.sha256').write_bytes(manifest(ns.out))
    print('R98_FACE_PROOF_PASS',ns.mode,2,len(target_names),len(red)if ns.mode=='old'else 0,24,10,63,len(files_expected())+2)
if __name__=='__main__': main()
