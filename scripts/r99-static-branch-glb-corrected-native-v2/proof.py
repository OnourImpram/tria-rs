#!/usr/bin/env python3
"""R99 native-only V2 continuation: immutable original partial and 11 missing selectors."""
import argparse,ast,hashlib,json,runpy,struct
from pathlib import Path
O='scripts/r99-static-branch-glb-corrected-native-v2'
ORIGINAL='scripts/r99-static-branch-glb-corrected'
V1='cc209b00adf96bc1c4e0b9d8a8f8db138bfc0e2d';V1T='dacc864d9077902f1788f778b2bea8fd0eff9219'
N='916587ac3300eec4c49d3545fce81a18abf43c7e';NT='60ae356d5767b4daca8448a2b410e373cda1d6ad'
W='scripts/verify-r99-static-branch-glb.py';FIRST='debug-core-desired'
HOST=Path('/home/runner/work/tria-rs/tria-rs')
M=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def old_proof(r):
    path=r/ORIGINAL/'proof.py';b=path.read_bytes()
    need(M(b)==dict(bytes=25165,sha256='074a43999de43c9474fbf32da0aab15cabb3c5464ced451bbefc7e4941582d96'),'original corrected proof literal')
    p=runpy.run_path(str(path),run_name='r99_original_native_proof_only')
    need(b==p['direct'](r,V1,ORIGINAL+'/proof.py'),'literal direct V1 proof')
    return p
def prior_pins(r,p):
    pinpath=r/O/'prior-v1-pins.json';v=p['rd'](pinpath)
    need(v['allExact'] and v['rootOriginalFailureRetained'] and v['originalRoot']==dict(commit=V1,tree=V1T,normalized=N,normalizedTree=NT)and v['partial']['allExact'] and v['partial']['originalWholeJobFailureRetained']and v['partial']['remainingActualSelectors']==11,'exact original failed partial identity')
    need(v['partialReceipt']==dict(bytes=11924,sha256='c216b18b0cf925e3a23dd4bae51eb7a4f5b76feac6fc5a198f8a636bf082b96e') and M(p['J'](v['partial']))==v['partialReceipt'],'exact original independent partial receipt inverse')
    need(v['providerLog']==dict(bytes=100295,sha256='407588b578980cc426ca2c76f2f4ab7a7450ad3ecad14a37805bf103d12dc1c4') and v['originalProviderOutcomes']==dict(oldNative='success',oldOfficial='success',sharedSource='success',observer='failure',upload='success',hard='failure',artifactId=18233490786),'exact original observed terminal log and uploaded partial')
    need(v['partial']['archive']==dict(bytes=74964,sha256='d7b24bacb0e5f26690fc8a9264a0266f6fa9b182286fea4469c28be5d0b9d14d') and v['partial']['run']==52731904390 and v['partial']['job']==163203488374 and v['partial']['artifact']==18233490786,'exact original actual provider archive')
    return v
def v1_source(r,p):
    path=r/ORIGINAL/'source-pins.json';b=path.read_bytes()
    need(M(b)==dict(bytes=203944,sha256='3363051cdd7be8accdf412577eb8be632ad2f30659360cb365fa1ce061bc879e')and b==p['direct'](r,V1,ORIGINAL+'/source-pins.json'),'immutable original corrected source pins')
    q=p['load'](b);ch=q['chain'];need(q['bound'] and ch[0]==[N,NT] and len(q['current'])==1197 and len(q['generated'])==10,'exact original normalized current scope')
    p['identity'](r,V1,V1T,[N])
    for i,(c,t)in enumerate(ch):p['identity'](r,c,t,[ch[i+1][0]]if i+1<len(ch)else q['acceptedMainParents'])
    p['identity'](r,p['OLD'],p['OT'],[p['C']])
    for n,v in q['current'].items():
        a=(r/n).read_bytes();need(M(a)==v and a==p['direct'](r,N,n)==p['direct'](r,V1,n),'exact original normalized current source '+n)
    for n,v in q['generated'].items():
        a=(r/n).read_bytes();need(M(a)==v and a==p['direct'](r,N,n)==p['direct'](r,V1,n),'unchanged prior tracked generated '+n)
    for n,v in q['rootEvidence'].items():need(M((r/n).read_bytes())==v==M(p['direct'](r,V1,n)),'original root evidence literal '+n)
    for n,v in q['historicalFiles'].items():need(M((r/ORIGINAL/n).read_bytes())==v==M(p['direct'](r,V1,ORIGINAL+'/'+n)),'original historical files literal '+n)
    old,_=p['historical'](r)
    return dict(head=V1,tree=V1T,normalized=N,normalizedTree=NT,sourcePins=M(b),rootEvidence=q['rootEvidence'],current=q['current']),old
def source(r,p):
    head,tree=p['git'](r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    p['identity'](r,head,tree,[V1]);need(not p['git'](r,'status','--porcelain','--untracked-files=all'),'pristine current native supplement source')
    before,h=v1_source(r,p)
    for n in before['current']:need((r/n).read_bytes()==p['direct'](r,head,n),'no normalized source edits in V2 '+n)
    # The new root wrapper owns global V2 added-path/CI and helper-manifest closure.
    for n in (O+'/proof.py',O+'/prior-v1-pins.json'):
        need((r/n).read_bytes()==p['direct'](r,head,n),'exact new committed V2 proof '+n)
    return dict(head=head,tree=tree,parent=V1,parentTree=V1T,normalized=N,normalizedTree=NT,originalCurrentSource=before,priorPins=M((r/O/'prior-v1-pins.json').read_bytes()),oldActual=h['independent']),before,h
def replace_guard(raw):
    before=raw.decode()
    pairs=(
        ("want=[0,0,.6,.8]if name=='selected'and variant in ('shear','singular')","want=[0,.6,.8,0]if name=='selected'and variant in ('shear','singular')"),
        ("len(j.get('images',[]))==int(textured)and len(j.get('textures',[]))==int(textured)","len(j.get('images',[]))==int(textured and 'green' in names)and len(j.get('textures',[]))==int(textured and 'green' in names)"),
    )
    after=before
    for a,b in pairs:
        need(after.count(a)==1 and after.count(b)==0,'one literal exact observer predicate')
        after=after.replace(a,b,1)
    inv=after
    for a,b in reversed(pairs):
        need(inv.count(b)==1,'unique literal inverse')
        inv=inv.replace(b,a,1)
    need(inv.encode()==raw,'exact frozen guard inverse');ast.parse(after)
    return after.encode(),pairs
def glb_bin(g,b):
    return g['parse_glb'](b)
def mutate_glb(g,b,change):
    j,bin=glb_bin(g,b);change(j)
    payload=json.dumps(j,separators=(',',':'),ensure_ascii=True).encode()
    payload+=b' '*((-len(payload))%4)
    return struct.pack('<4sII',b'glTF',2,28+len(payload)+len(bin))+struct.pack('<I4s',len(payload),b'JSON')+payload+struct.pack('<I4s',len(bin),b'BIN\0')+bin
def selected(j):
    return next(n for n in j['nodes']if n['name']=='selected')
def projected(r,p,v):
    f=r/W;b=f.read_bytes()
    need(M(b)==v['partial']['originalFrozenGuard']==dict(bytes=22906,sha256='180f30e1472abb36c17eac526e9b5c71fa2203b2646b4197607ab4a4a75c7289') and b==p['direct'](r,V1,W)==p['direct'](r,N,W),'original frozen guard exact')
    for key,n in (('quat','crates/tria-math/src/quat.rs'),('writer','crates/tria/src/export.rs'),('desired','crates/tria/tests/r99_static_branch_glb_tests.rs'),('support','crates/tria/tests/support/r99_static_branch_glb.rs')):
        need(M((r/n).read_bytes())==v['partial']['sourceClauses'][key] and (r/n).read_bytes()==p['direct'](r,N,n),'exact original authored source derivation '+key)
    q=(r/'crates/tria-math/src/quat.rs').read_text();ex=(r/'crates/tria/src/export.rs').read_text();t=(r/'crates/tria/tests/r99_static_branch_glb_tests.rs').read_text();s=(r/'crates/tria/tests/support/r99_static_branch_glb.rs').read_text()
    need('pub const fn new(w: f32, x: f32, y: f32, z: f32) -> Self'in q and '[q.x, q.y, q.z, q.w]'in ex and '.set_rotation(Quat::new(0., 0., 3., 4.));'in t,'scalar-first authoring and literal existing export order')
    w,x,y,z=0,0,3,4;length=(w*w+x*x+y*y+z*z)**.5;want=[x/length,y/length,z/length,w/length]
    need(want==[0,.6,.8,0]==v['partial']['derivedQuaternion'],'independent exact normalized quaternion')
    need('green.texture = Some(Arc::new('in s and 's.attach(gr, g, green).unwrap();'in s and 's.attach(red_a, g, red).unwrap();'in s and 'let leaf = bounded(&f.stage, f.red_a, CAP).unwrap();'in t and 'assert_eq!(leaf, legacy(&f.stage, f.red_a));'in t,'independent exact leaf resource exclusion')
    z,_=replace_guard(b);need(M(z)==v['partial']['projectedGuard']==dict(bytes=22948,sha256='3739997146a923d91b94fa4eadd88faaf271458270d32fefa25cadfe42f1a204'),'two exact literal changes only')
    g0=runpy.run_path(str(f),run_name='r99_frozen_original_observer')
    g={'__name__':'exact_projected_native_only','__file__':str(f)};exec(compile(z,str(f),'exec'),g)
    return g0,g
def replay_v1(r,p,v,g0,g,before,h,f):
    q=v['partial'];need(len(f)==17 and {n:M(b)for n,b in f.items()}==q['members'],'all17 immutable original actual V1 members')
    need(p['load'](f['manifest.json'])==dict(scope='R99 current bounded static branch GLB native',files={n:M(b)for n,b in f.items()if n!='manifest.json'})and p['load'](f['summary.json'])==q['originalSummary'] and p['load'](f['source-pin.json'])==before,'literal original failure, manifest and source-before')
    need('source-after.json'not in f and FIRST+'.receipt.json'not in f,'original stopped before after-source and observer receipt; no false old result')
    p['tools'](HOST,None,'native',f)
    a=next(argv for n,_,argv in p['native_commands']()if n==FIRST);so,se,rc=p['cmd'](f,FIRST,a,HOST)
    need(rc==0 and p['load'](f[FIRST+'.command.json'])==q['actualCommand'],'actual V1 first native selector exit0')
    try:g0['native'](so.decode(),se.decode(),rc,'core-desired','corrected')
    except ValueError as e:need(str(e)=='retained local quaternion, no matrix flatten','exact original failure reproduced')
    else:raise AssertionError('original frozen guard unexpectedly passed')
    wires={};fails={}
    for line in so.decode().splitlines():
        if 'R99_BRANCH_BYTES 'not in line:continue
        _,tag,field,he=line[line.index('R99_BRANCH_BYTES '):].split(' ',3);b=bytes.fromhex(he)
        need((tag,field)not in wires,'unique original complete wire');wires[tag,field]=b
        if field in ('rgba','depth'):continue
        variant=field if field!='glb'else tag if tag in ('leaf','permissive','promoted')else'chart'
        try:g0['glb'](b,variant,tag=='texture')
        except ValueError as e:fails[tag+':'+field]=str(e)
    need(fails==q['originalPerWireFailures']and len(fails)==5,'only exact five originally mistaken wire expectations')
    for tag in ('plain','texture'):
        for field in ('shear','singular'):
            b=wires[tag,field];j,_=glb_bin(g,b);n=selected(j)
            need(M(b)==q['actualSelectedQuatWires'][tag+':'+field]and n['rotation']==q['derivedQuaternion']and 'matrix'not in n,'literal actual normalized scalar-first quaternion')
    leaf=wires['texture','leaf'];need(leaf==wires['plain','leaf']and M(leaf)==q['actualLeafLiteral'],'literal actual excluded texture leaf')
    lj,_=glb_bin(g,leaf);need([n['name']for n in lj['nodes']]==['ancestor','selected','red-a']and not lj.get('images')and not lj.get('textures'),'no unrelated image resources')
    rec=g['native'](so.decode(),se.decode(),rc,'core-desired','corrected')
    need(rec==q['currentFirstDebugCore']and len(rec['names'])==3 and len(rec['wires'])==15 and len(rec['capWitnesses'])==7 and len(rec['markers'])==18,'complete actual V1 first debug core3, all15 wires, seven caps and eighteen markers')
    old_native=p['load'](f['old-native-healthy.json']);old_official=p['load'](f['old-official-join.json'])
    need(old_native=={n:a for n,a in h['nativeResults'].items()if n.endswith('healthy')}and len(old_native)==6 and all(p['common_wires'](a)==p['common_wires'](rec)for a in old_native.values()),'exact already observed V1 six original native healthy joins')
    x=h['official']
    need(old_official['allExact']and old_official['noNewOfficialRuntime']and old_official['oldOfficialActual']==x['actualNarrowPositive']and old_official['sourceTar']==x['sharedTar']and old_official['sourceFiles']==x['sourcePins'],'exact already observed V1 old official reference/tar joins')
    # The original old official raw stdout had already been replayed in V1.
    # Here the sealed parsed actual output rows are checked, not a claimed
    # second old raw stdout reread or any new r188 execution.
    ref=old_official['originalTwoPositive']
    rows=''.join('R99_BRANCH_OFFICIAL '+json.dumps(a,separators=(',',':'))+'\n'for a in ref['outputs'])
    need(g['official'](rows,'',0)==ref,'literal embedded original parsed official positives; no old runtime')
    cases=[
        ('wrong scalar/order quaternion','plain','shear',lambda j:selected(j).__setitem__('rotation',[0,0,.6,.8])),
        ('wrong axis quaternion','texture','singular',lambda j:selected(j).__setitem__('rotation',[.6,0,.8,0])),
        ('matrix flatten not admitted','plain','shear',lambda j:selected(j).__setitem__('matrix',[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1])),
        ('wrong scale remains denied','texture','singular',lambda j:selected(j).__setitem__('scale',[1,0,1])),
        ('excluded leaf image remains denied','texture','leaf',lambda j:j.__setitem__('images',[{'mimeType':'image/png','bufferView':0}])),
        ('excluded leaf texture remains denied','texture','leaf',lambda j:j.__setitem__('textures',[{'source':0,'sampler':0}])),
        ('missing required green texture remains denied','texture','glb',lambda j:j.__setitem__('textures',[])),
    ]
    bad=[]
    for title,tag,field,fn in cases:
        b=mutate_glb(g,wires[tag,field],fn)
        try:g['glb'](b,'chart'if field=='glb'else field,tag=='texture')
        except (ValueError,KeyError,IndexError)as ex:bad.append(dict(case=title,error=str(ex),rejected=True))
        else:raise AssertionError(title)
    need(bad==q['tamper']and len(bad)==7,'all seven exact fail-closed pure negative controls')
    return dict(allExact=True,originalRun=q['run'],originalJob=q['job'],originalArtifact=q['artifact'],originalArchive=q['archive'],originalProviderLog=v['providerLog'],originalProviderOutcomes=v['originalProviderOutcomes'],originalWholeJobFailureRetained=True,originalSummary=q['originalSummary'],originalSourceBefore=q['sourcePin'],originalSourceAfterAbsent=True,originalObserverReceiptAbsent=True,originalActualCommand=q['actualCommand'],originalActualCompilerAndCargoExit0=True,originalFirstSelector=FIRST,originalActualRaw=M(so),originalActualStderr=M(se),allOriginal17Members=q['members'],originalFirstActualReceipt=rec,oldNativeHealthy=old_native,oldOfficialActual=old_official,oldNativeAndOfficialAlreadyJoinedInV1=True,noNewOldArchivesOrRuntime=True,originalFrozenGuard=q['originalFrozenGuard'],projectedGuard=q['projectedGuard'],exactLiteralInverse=True,originalPerWireFailures=fails,negativeControls=bad)
def native(r,o,p,v,g0,g,sp,before,h,prior,f=None):
    old=replay_v1(r,p,v,g0,g,before,h,prior)
    def put(n,x):
        if f is None:p['dump'](o/n,x)
        else:need(p['load'](f[n])==x,'exact archived V2 '+n)
    put('prior-v1-replay.json',old);p['tools'](r,o,'native',f)
    expected={'source-pin.json','prior-v1-replay.json','native-join.json','summary.json','manifest.json','source-after.json'}|set().union(*(p['names'](n)for n,_,_,_ in p['toolspec']('native',r)))
    rec={FIRST:old['originalFirstActualReceipt']};missing=[]
    for n,lane,argv in p['native_commands']():
        if n==FIRST:continue
        missing.append(n);raw=p['cmd'](f,n,argv,r)if f is not None else p['capture'](o,n,argv,r)
        x=g['native'](raw[0].decode(),raw[1].decode(),raw[2],lane,'corrected')
        rec[n]=x;put(n+'.receipt.json',x);expected|=p['names'](n)|{n+'.receipt.json'}
        if lane.endswith('healthy'):need(x==old['oldNativeHealthy'][n],'current actual retained old same-profile '+n)
        need(not p['git'](r,'status','--porcelain','--untracked-files=all'),'current V2 source unchanged every selector')
    need(len(missing)==11 and len(rec)==12 and FIRST not in missing,'only remaining11 actual selectors, one separately archived successful first')
    for lane in ('core-desired','core-healthy','raw-desired','raw-healthy'):
        rows=[rec[n]for n,l,a in p['native_commands']()if l==lane]
        need(len(rows)==(2 if lane.startswith('core')else 4)and all(x==rows[0]for x in rows),'exact combined current profile wires and markers '+lane)
    need(all(p['common_wires'](x)==p['common_wires'](rec[FIRST])for x in rec.values()),'exact all combined native core/raw common GLB/RGBA/depth')
    need(sum(len(x['names'])for k,x in rec.items()if k.endswith('healthy'))==8 and sum(len(x['names'])for k,x in rec.items()if k.endswith('desired'))==14,'actual combined eight healthy plus fourteen desired')
    need(source(r,p)[0]==sp,'complete unchanged current V2 normalized source');put('source-after.json',sp)
    j=dict(allExact=True,originalV1WholeFailureRetained=True,firstActualV1ReusedPurely=True,firstSelectorReexecuted=False,actualV2Commands=11,combinedActualCommands=12,healthyTests=8,desiredTests=14,originalSourceAfterAbsent=True,allOldHealthyRawExact=True,allCommonNativeWiresExact=True,noOldRuntimeRepeated=True,noNewOfficialRuntime=True,noSourceProjection=True,oldOfficialActual=old['oldOfficialActual'],priorV1Replay=M(p['J'](old)),currentSelectors=missing,previousSelector=FIRST,results=rec)
    put('native-join.json',j)
    if f is not None:need(set(f)==expected and len(f)==69,'exact complete V2 native continuation members')
    return j
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('source','run','verify'))
    for n in ('repo','out','prior'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve();p=old_proof(r);pin=prior_pins(r,p);sp,before,h=source(r,p);g0,g=projected(r,p,pin)
    if v.action=='source':print(json.dumps(dict(allExact=True,source=sp['originalCurrentSource']['sourcePins'],prior=sp['priorPins'],originalParent=sp['parent']),sort_keys=True));return
    o=v.out.resolve();prior=p['files'](v.prior.resolve());cls=dict(classification='no_gap_observed',lane='native-v2',failedGuards=[]);scope='R99 corrected bounded static branch GLB native V2 targeted continuation'
    def call(f=None):return native(r,o,p,pin,g0,g,sp,before,h,prior,f)
    if v.action=='verify':
        f=p['files'](o);need(p['load'](f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'})and p['load'](f['summary.json'])==cls and p['load'](f['source-pin.json'])==sp,'exact manifested actual V2 scope')
        call(f);print(json.dumps(dict(allExact=True,lane='native-v2',rawMembers=len(f),manifest=M(f['manifest.json']),originalActualReused=1,newActualSelectors=11),sort_keys=True));return
    need(not o.exists()and not o.is_relative_to(r),'new isolated actual output');o.mkdir(parents=True);rc=1;summary=cls
    try:p['dump'](o/'source-pin.json',sp);call();rc=0
    except Exception as ex:summary=dict(classification='inconclusive',lane='native-v2',failedGuards=[str(ex)],type=type(ex).__name__)
    finally:p['dump'](o/'summary.json',summary);p['dump'](o/'manifest.json',dict(scope=scope,files={n:M(b)for n,b in p['files'](o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
