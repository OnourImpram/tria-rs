#!/usr/bin/env python3
"""R98 targeted old evidence recovery: original V3 failure retained; only missing selectors."""
import argparse,hashlib,io,json,re,runpy,shutil,struct
from pathlib import Path
ORIGINAL='b1ad7322931e9406515616c0775e513cdc41e2f2'
ORIGINAL_TREE='0baeed6780c149bbf3c62c69b78fe0dbd4545259'
CANONICAL='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'
CANONICAL_TREE='fe6867b98237bd60ed9629ca2531130405c8c418'
ORIG_PATH='scripts/r98-scene-selection-old'
NEW_PATH='scripts/r98-scene-selection-recovery'
FROZEN='scripts/verify-r98-scene-selection.py'
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
HOST=Path('/home/runner/work/tria-rs/tria-rs')
TEMP=Path('/home/runner/work/_temp')
ORIGINAL_GUARD=dict(bytes=22633,sha256='b733ef2a66e42ca1b3e7a552b00da8b5c982aeeb1fabc4d93a9fa84a8467a5a0')
ORIGINAL_PROOF=dict(bytes=22000,sha256='5b0476ed619db8660d89576e36a9165c35658abab974ff46f748b59e5a4046b2')
ORIGINAL_SOURCE=dict(bytes=145868,sha256='0432fe6535c5641a486cdf35f381cd3e7a636455152ce04d56773c6f95ddd592')
def need(x,m):
    if not x:raise ValueError(m)
# This exact projection is code-only, in memory. It never changes the frozen guard or input GLB.
A="""names=(["selected"] if synthetic else[])+[r['name']for r in rows];need([v.get('name','')for v in nodes]==names,'exact exported selected node order/names')"""
B=A.replace("for r in rows];need","for r in rows]+['sun'];need")+"\n    sun=len(nodes)-1;need(nodes[sun]==dict(name='sun',rotation=[-0.4494095,-0.28088093,0.0,0.8480196],extensions={'KHR_lights_punctual':{'light':0}}) and j.get('extensions')=={'KHR_lights_punctual':{'lights':[dict(color=[1.0,0.9444444,0.8666667],intensity=4.5,type='directional')]}} and j.get('extensionsUsed')==(['KHR_materials_unlit']if ordinal!=2 else[])+['KHR_lights_punctual'] and 'extensionsRequired'not in j,'exact preexisting exported sun at final scene root')"
REPL=((A,B),("==[0] and nodes[0].get('children',[])==expected_roots","==[0,sun] and nodes[0].get('children',[])==expected_roots"),("==expected_roots,'native selected scene roots'","==expected_roots+[sun],'native selected scene roots'"))
def guard(r):
    raw=(r/FROZEN).read_bytes();need(M(raw)==ORIGINAL_GUARD,'literal original frozen guard')
    s=raw.decode()
    for a,b in REPL:need(s.count(a)==1,'sole exact forward guard projection');s=s.replace(a,b,1)
    inv=s
    for a,b in reversed(REPL):need(inv.count(b)==1,'sole exact guard inverse');inv=inv.replace(b,a,1)
    need(inv.encode()==raw,'literal original guard inverse exact')
    old=runpy.run_path(str(r/FROZEN),run_name='r98_original_guard')
    ns={'__file__':str(r/FROZEN),'__name__':'r98_recovery_guard'}
    exec(compile(s,str(r/FROZEN),'exec'),ns)
    need(old['verify_fixture']()==ns['verify_fixture'](),'all original fixture observations literal')
    return old,ns,dict(original=M(raw),projected=M(s.encode()),literalReplacementCount=3,inverseExact=True,frozenFixture=old['verify_fixture'](),sunNodeExact=True,sunOnlyFinalRoot=True,remainingAssertionsLiteral=True,noRawMutation=True)
def source(r,P,pins):
    git=P['git'];direct=P['direct'];head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not P['status'](r),'clean current targeted helper')
    P['identity'](r,head,tree,[ORIGINAL]);P['identity'](r,ORIGINAL,ORIGINAL_TREE,[CANONICAL])
    raw=(r/ORIG_PATH/'source-pins.json').read_bytes();need(M(raw)==ORIGINAL_SOURCE and raw==direct(r,ORIGINAL,ORIG_PATH+'/source-pins.json'),'exact original scoped source pin')
    q=P['load'](raw);base=q['acceptedMain'];P['identity'](r,CANONICAL,CANONICAL_TREE,[base]);P['identity'](r,base,q['acceptedMainTree'],q['acceptedMainParents'])
    need(len(q['fixtures'])==42 and len(q['retained'])==824,'complete exact canonical owned closure')
    for group,old in (('fixtures',False),('retained',True)):
        for n,v in q[group].items():
            b=(r/n).read_bytes();need(M(b)==v and b==direct(r,CANONICAL,n)==direct(r,ORIGINAL,n)and(not old or b==direct(r,base,n)),'literal frozen source '+n)
    for n,v in pins['historicalHelperFiles'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,ORIGINAL,n),'literal original helper '+n)
    need(M((r/FROZEN).read_bytes())==ORIGINAL_GUARD and M((r/ORIG_PATH/'proof.py').read_bytes())==ORIGINAL_PROOF,'original guard and proof unchanged')
    return dict(checkout=head,checkoutTree=tree,original=ORIGINAL,originalTree=ORIGINAL_TREE,originalSource=dict(checkout=ORIGINAL,checkoutTree=ORIGINAL_TREE,**q),allScopedSourceLiteral=True)
def original_map(P,pins,lane,f):
    p=pins['originals'][lane]
    need({n:M(b)for n,b in f.items()}==p['members'] and P['load'](f['manifest.json'])['files']=={n:M(b)for n,b in f.items()if n!='manifest.json'},'exact complete original V3 '+lane)
    need(P['load'](f['summary.json'])==p['summary'],'original conclusion retained '+lane)
    return p
def reject(call,message):
    try:call()
    except ValueError as e:need(str(e)==message,'exact original guard rejection, not other error')
    else:raise ValueError('original guard unexpectedly accepted')
def glbs_native(f):
    for l in f['debug-core-healthy.stdout'].decode().splitlines():
        m=re.search(r'R98_SCENE_CORE_BYTES (\S+) (\d+) glb ([0-9a-f]+)$',l)
        if m:yield int(m[2]),bytes.fromhex(m[3]),False
def glbs_web(f):
    for l in f['source.stdout'].decode().splitlines():
        if 'R98_SCENE_BYTES 'in l:
            q=json.loads(l.split('R98_SCENE_BYTES ',1)[1]);yield {'control':1,'first':0,'empty':2}[q['path'][0]],bytes.fromhex(q['glbHex']),True
def tamper(g,rows):
    count=0;actual=0
    for ordinal,raw,synthetic in rows:
        actual+=1;n,t=struct.unpack_from('<I4s',raw,12);j=g['L'](raw[20:20+n]);tail=raw[20+n:]
        need(g['glb'](raw,ordinal,synthetic)==M(raw),'no mutation of actual original GLB')
        def encode(q):
            b=json.dumps(q,separators=(',',':'),ensure_ascii=True).encode();b+=b' '*((-len(b))%4)
            return struct.pack('<4sII',b'glTF',2,20+len(b)+len(tail))+struct.pack('<I4s',len(b),b'JSON')+b+tail
        need(g['glb'](encode(j),ordinal,synthetic)==M(encode(j)),'synthetic structural baseline only')
        ops=[lambda q:q['nodes'].pop(),lambda q:q['nodes'].append(dict(name='sun')),lambda q:q['nodes'][-1].update(name='other'),lambda q:q['nodes'][-1].update(mesh=0),lambda q:q['nodes'][-1]['rotation'].__setitem__(0,0.0),lambda q:q['nodes'][-1]['extensions']['KHR_lights_punctual'].update(light=1),lambda q:q['extensions']['KHR_lights_punctual']['lights'][0].update(intensity=4.0),lambda q:q['extensions']['KHR_lights_punctual']['lights'].append(dict(type='directional')),lambda q:q['scenes'][0]['nodes'].pop(),lambda q:q['scenes'][0]['nodes'].append(len(q['nodes'])-1),lambda q:q.update(extensionsRequired=['KHR_lights_punctual'])]
        if ordinal!=2:ops += [lambda q:q['nodes'][1 if synthetic else 0].update(name='unselected'),lambda q:q['materials'][0]['pbrMetallicRoughness'].update(baseColorFactor=[1,1,1,1])]
        for op in ops:
            w=g['L'](raw[20:20+n]);op(w)
            try:g['glb'](encode(w),ordinal,synthetic)
            except ValueError:count+=1
            else:raise ValueError('tamper accepted')
        need(g['glb'](raw,ordinal,synthetic)==M(raw),'original exact after synthetic denials')
    need(actual==3 and count==37,'exact 3 original rows and 37 structural tamper denials')
    return dict(actualRows=actual,syntheticTamperDenials=count,originalRawUnchanged=True)
def replay_native(r,P,old,g,pins,f):
    p=original_map(P,pins,'native',f);need(len(f)==23 and P['load'](f['source-pin.json'])==dict(checkout=ORIGINAL,checkoutTree=ORIGINAL_TREE,**P['read'](r/ORIG_PATH/'source-pins.json')),'original source pin')
    P['check_tools'](HOST,None,'native',f);need(f['core-status.txt']==f['final-status.txt']==b'','unaltered original status')
    rows=P['commands']()[:2];results={}
    for name,kind,argv,_ in rows:
        b,e,c=P['cmd_raw'](f,name,argv,HOST);args=(b.decode(),e.decode(),c,kind,'old')
        if name=='debug-core-compile':
            a=old['native'](*args);need(a==P['load'](f[name+'.receipt.json']),'exact original three missing diagnostics')
        else:
            reject(lambda:old['native'](*args),'exact exported selected node order/names');a=g['native'](*args)
        results[name]=a
    return dict(allExact=True,original=p['artifact'],originalWholeFailureRetained=True,originalSummary=p['summary'],originalCompileReceiptLiteral=True,originalHealthyPureReplay=True,actualMissingCount=1,actualHealthyCount=1,results=results,tamper=tamper(g,glbs_native(f)))
def replay_node(r,P,old,g,pins,f,setup,q):
    p=original_map(P,pins,'node',f);s=original_map(P,pins,'setup',setup)
    need(len(f)==26 and len(setup)==21 and P['load'](f['source-pin.json'])==dict(checkout=ORIGINAL,checkoutTree=ORIGINAL_TREE,**P['read'](r/ORIG_PATH/'source-pins.json')),'literal prior source pin')
    need(P['load'](f['prior-package.json'])==q==P['load'](setup['prior-fresh-verified.json'])and P['load'](f['installed-before.json'])==q['priorPackageFiles'],'same actual old prior package')
    need(P['load'](setup['setup-join.json'])==dict(allExact=True,prior=q,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False),'exact actual shared setup join')
    comp=TEMP/'r98-old-ts/node_modules/typescript/bin/tsc';consumer=TEMP/'r98-scene-selection-installed/consumer'
    for x in (f,setup):
        P['check_tools'](HOST,None,'node',x);b,e,c=P['cmd_raw'](x,'typescript-version',['node',comp,'--version'],HOST);need(c==0 and b==b'Version 6.0.2\n'and not e,'actual old locked compiler')
    b,e,c=P['cmd_raw'](setup,'compiler-install',['npm','ci','--ignore-scripts','--no-audit','--no-fund'],TEMP/'r98-old-ts');need(c==0,'actual original one locked compiler install')
    b,e,c=P['cmd_raw'](f,'install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--package-lock=false',TEMP/'r98-prior-web-original'/q['priorPackageArchivePath']],consumer);need(c==0,'original actual install before failed guard, not installed runtime')
    b,e,c=P['cmd_raw'](f,'source',['node','--test','--test-reporter=tap',HOST/'packages/tria-web/test'/P['F']],HOST);args=(b.decode(),e.decode(),c,'old','tap')
    reject(lambda:old['web'](*args),'exact exported selected node order/names');a=g['web'](*args)
    return dict(allExact=True,original=p['artifact'],originalSetup=s['artifact'],originalWholeFailureRetained=True,originalSummary=p['summary'],originalSourcePureReplay=True,originalSourceReceipt=a,originalInstalledRuntimeMissing=True,originalFourStrictMissing=True,actualOriginalPackage70=True,tamper=tamper(g,glbs_web(f)))
def native(r,o,P,old,g,pins,src,prev,f=None):
    prior=replay_native(r,P,old,g,pins,P['files'](prev));x=src['originalSource']['projection'];models=r/P['G'];graph=r/P['OTHER_G'];b=models.read_bytes();other=graph.read_bytes();cp=other.replace(P['OTHER'],b'',1);hp=b.replace(P['OWN'],b'',1)
    need(M(b)==x['canonicalModels']==x['compileModels'] and M(other)==x['canonicalGraph'] and M(cp)==x['compileGraph']==x['healthyGraph'] and M(hp)==x['healthyModels'],'exact reciprocal desired-only projection')
    expected={'source-pin.json','guard-projection.json','prior-native-replay.json','native-projection.json','core-status.txt','compile-projection-status.txt','healthy-projection-status.txt','final-status.txt','native-join.json','summary.json','manifest.json'}
    expected|=set().union(*(P['capture_names'](n)for n,_,_,_ in P['toolspec']('native')))
    def put(n,a):
        if f is None:P['dump'](o/n,a)
        else:need(P['load'](f[n])==a,'exact archived '+n)
    need(prior['results']==pins['partialActualExact']['native']['results'] and prior['tamper']==pins['partialActualExact']['native']['tamper'],'exact preadmitted original native replay');put('prior-native-replay.json',prior);put('native-projection.json',dict(pins=x,coreChanged=[],compileChanged=[P['OTHER_G']],healthyChanged=[P['G'],P['OTHER_G']],inverseExact=True))
    P['check_tools'](r,o,'native',f);rec={};stage='core'
    try:
        for name,lane,argv,missing in P['commands']()[2:]:
            new='core'if name.endswith(('-core-compile','-core-healthy'))else'compile'if missing else'healthy'
            if new!=stage and f is None:
                if new=='compile':graph.write_bytes(cp)
                elif new=='healthy':models.write_bytes(hp)
                else:raise ValueError('invalid phase')
            stage=new;want_a,want_b,want={'core':(b,other,b''),'compile':(b,cp,P['COMPILE_STATUS']),'healthy':(hp,cp,P['HEALTHY_STATUS'])}[stage]
            ss=stage+('-projection-status.txt'if stage!='core'else'-status.txt')
            def scope():need(P['status'](r)==want and models.read_bytes()==want_a and graph.read_bytes()==want_b,'exact source projection')
            if f is None:
                scope();(o/ss).write_bytes(want);raw=P['capture'](o,name,argv,r)
            else:need(f[ss]==want,'archived phase');raw=P['cmd_raw'](f,name,argv,r)
            a=g['native'](raw[0].decode(),raw[1].decode(),raw[2],lane,'old');put(name+'.receipt.json',a);expected|=P['capture_names'](name)|{name+'.receipt.json'};rec[name]=a
            if f is None:scope()
    finally:
        if f is None:models.write_bytes(b);graph.write_bytes(other);(o/'final-status.txt').write_bytes(P['status'](r))
    need(source(r,P,pins)==src and (f is None or not f['final-status.txt']),'exact final source restoration')
    def control(v):return {k:v[k]for k in ('markers','raw')}
    need(len(rec)==6 and control(rec['release-core-healthy'])==control(prior['results']['debug-core-healthy']) and control(rec['assets-debug-raw-healthy'])==control(rec['assets-release-raw-healthy']),'exact old healthy cross profile')
    a=dict(allExact=True,originalWholeFailureRetained=True,originalDebugCoreReusedPurely=True,noDebugCoreRuntimeRepeated=True,currentCommands=6,originalAndCurrentNativeCommands=8,coreMissing=2,coreHealthy=2,rawMissing=2,rawHealthy=2,sourceRestored=True,original=prior['original'],results=rec)
    put('native-join.json',a)
    if f is not None:need(set(f)==expected,'exact complete targeted native archive')
    return a
def node(r,o,P,old,g,pins,src,prev,setup,prior,ts,stage,f=None):
    q=P['shared'](r,prior,setup);priorf=P['files'](prev);pr=replay_node(r,P,old,g,pins,priorf,P['files'](setup),q);pkg=r/'packages/tria-web';consumer=stage/'consumer'
    expected={'source-pin.json','guard-projection.json','prior-node-replay.json','prior-package.json','fixture-adaptation.json','installed-before.json','installed-after.json','node-join.json','summary.json','manifest.json'}|set().union(*(P['capture_names'](n)for n,_,_,_ in P['toolspec']('node')))
    def put(n,a):
        if f is None:P['dump'](o/n,a)
        else:need(P['load'](f[n])==a,'exact archived '+n)
    def cap(n,a,cwd):
        expected.update(P['capture_names'](n));return P['capture'](o,n,a,cwd)if f is None else P['cmd_raw'](f,n,a,cwd)
    need(pr['originalSourceReceipt']['markerRowsSha256']==pins['partialActualExact']['node']['sourceMarkerRowsSha256'] and pr['tamper']==pins['partialActualExact']['node']['tamper'],'exact preadmitted original source replay');put('prior-node-replay.json',pr);put('prior-package.json',q);P['check_tools'](r,o,'node',f)
    if f is None:
        P['isolated'](r,ts)
        for n in ('package.json','package-lock.json'):shutil.copyfile(pkg/n,ts/n)
    _,_,c=cap('compiler-install',['npm','ci','--ignore-scripts','--no-audit','--no-fund'],ts);need(c==0,'actual new locked compiler hydration on new runner only')
    comp=ts/'node_modules/typescript/bin/tsc';b,e,c=cap('typescript-version',['node',comp,'--version'],r);need(c==0 and b==b'Version 6.0.2\n'and not e,'actual pinned compiler')
    original=(pkg/'test'/P['F']).read_bytes();installed=original.decode()
    for a,b in P['ROUTES']:need(installed.count(a)==1,'literal route');installed=installed.replace(a,b,1)
    inv=installed
    for a,b in reversed(P['ROUTES']):need(inv.count(b)==1,'literal inverse');inv=inv.replace(b,a,1)
    need(inv.encode()==original,'exact six-route inverse')
    typed=(pkg/'test'/P['T']).read_bytes();a=b'"../src/gpu.ts"';b=b'"@tria-rs/web/gpu"';need(typed.count(a)==1,'one literal TS route');it=typed.replace(a,b);need(it.count(b)==1 and it.replace(b,a)==typed,'exact TS inverse')
    adapt=dict(source=M(original),installed=M(installed.encode()),literalReplacements=6,inverseExact=True,typeFixture=M(typed),installedTypeFixture=M(it),literalTypeReplacements=1,typeInverseExact=True)
    need(adapt==P['load'](priorf['fixture-adaptation.json']),'exact original prior fixture adaptation');put('fixture-adaptation.json',adapt)
    if f is None:
        P['isolated'](r,stage);consumer.mkdir();(consumer/'package.json').write_text('{"name":"r98-scene-selection-recovery-consumer","version":"1.0.0","private":true,"type":"module"}\n')
    archive=prior/q['priorPackageArchivePath'];need(M(archive.read_bytes())==q['priorArchive'],'exact prior actual package tar')
    _,_,c=cap('install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--package-lock=false',archive],consumer);need(c==0,'actual isolated prior install')
    ip=consumer/'node_modules/@tria-rs/web';before=P['rawmap'](ip)if f is None else P['load'](f['installed-before.json']);need(before==q['priorPackageFiles'],'literal all70');put('installed-before.json',before)
    if f is None:(consumer/P['F']).write_text(installed);(consumer/P['T']).write_bytes(it)
    rec={}
    def result(n,a):expected.add(n+'.receipt.json');put(n+'.receipt.json',a);rec[n]=a
    b,e,c=cap('installed',['node','--test','--test-reporter=tap',P['F']],consumer);a=g['web'](b.decode(),e.decode(),c,'old','tap');need(a==pr['originalSourceReceipt'],'new actual installed markers exactly original actual source');result('installed',a)
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        for lane,cwd,fixture in (('source-type',stage,pkg/'test'/P['T']),('installed-type',consumer,consumer/P['T'])):
            n=lane+'-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[]),files=[str(fixture)])
            if lane=='source-type':cfg['compilerOptions']['paths']={'@tria-rs/web':[str(pkg/'src/index.ts')],'@tria-rs/web/gpu':[str(pkg/'src/gpu.ts')]}
            expected.add(n+'.json')
            if f is None:P['dump'](cwd/(n+'.json'),cfg)
            put(n+'.json',cfg);b,e,c=cap(n,['node',comp,'--project',cwd/(n+'.json'),'--pretty','false'],cwd);result(n,g['types'](b.decode(),e.decode(),c,'old'))
    after=P['rawmap'](ip)if f is None else P['load'](f['installed-after.json']);need(after==before and len(rec)==5 and source(r,P,pins)==src,'no package/source mutation');put('installed-after.json',after)
    a=dict(allExact=True,originalWholeFailureRetained=True,originalSourceActualReusedPurely=True,noSourceNodeRepeat=True,currentInstalled8Actual=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,allFourStrictMissingOnly=True,strictModes=['Bundler','NodeNext'],newWebBuild=False,newPack=False,newLockedCompilerForNewRunner=True,original=pr['original'],originalSetup=pr['originalSetup'],installedBeforeAfterExact=True,results=rec)
    put('node-join.json',a)
    if f is not None:need(set(f)==expected,'exact complete targeted Node archive')
    return a
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify'));a.add_argument('--lane',choices=('native','node'),required=True)
    for n in ('repo','out','previous','setup','prior','compiler-dir','stage'):a.add_argument('--'+n,type=Path,required=n in ('repo','out','previous'))
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();P=runpy.run_path(str(r/ORIG_PATH/'proof.py'),run_name='r98_original_proof');pins=P['read'](r/NEW_PATH/'prior-pins.json');src=source(r,P,pins);old,g,projection=guard(r);need(projection==pins['guardProjection'] and pins['originalOfficialAdmitted']['allExact'] and pins['originalOfficialAdmitted']['originalAndProjectedOfficialLiteral'] and pins['originalOfficialAdmitted']['noNewOfficialRuntime'],'exact authorized projection and original official admitted separately')
    cls=dict(classification='confirmed_guarded_red',lane=v.lane,failedGuards=[])
    def call(f=None):
        if v.lane=='native':return native(r,o,P,old,g,pins,src,v.previous.resolve(),f)
        return node(r,o,P,old,g,pins,src,v.previous.resolve(),v.setup.resolve(),v.prior.resolve(),v.compiler_dir.resolve(),v.stage.resolve(),f)
    scope='R98 targeted old scene selection recovery '+v.lane
    if v.action=='verify':
        f=P['files'](o);need(P['load'](f['summary.json'])==cls and P['load'](f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'}) and P['load'](f['source-pin.json'])==src and P['load'](f['guard-projection.json'])==projection,'exact manifested targeted actual')
        call(f);print(json.dumps(dict(allExact=True,lane=v.lane,rawMembers=len(f),manifest=M(f['manifest.json']),originalV3FailureRetained=True),sort_keys=True));return
    P['isolated'](r,o);rc=1;summary=cls
    try:P['dump'](o/'source-pin.json',src);P['dump'](o/'guard-projection.json',projection);call();rc=0
    except Exception as e:summary=dict(classification='inconclusive',lane=v.lane,failedGuards=[str(e)],type=type(e).__name__)
    finally:P['dump'](o/'summary.json',summary);P['dump'](o/'manifest.json',dict(scope=scope,files={n:M(b)for n,b in P['files'](o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
