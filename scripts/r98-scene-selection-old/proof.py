#!/usr/bin/env python3
"""R98 authored glTF scene selection guarded old actual, source-only bind, pure archived replay."""
import argparse,hashlib,io,json,os,re,runpy,shutil,subprocess,tarfile
from pathlib import Path
G='crates/tria-wasm/src/models.rs'
O='scripts/r98-scene-selection-old'
F='r98-scene-selection.test.mjs'
T='r98-scene-selection.types.ts'
P='scripts/r98-sdk-world-matrix-old/verify_prior_fresh.py'
OTHER_G='crates/tria-wasm/src/graph.rs'
OWN=b'#[cfg(test)]\nmod r98_scene_selection_tests;\n'
OTHER=b'#[cfg(test)]\nmod r98_world_matrix_tests;\n'
OWN_APP=b'\n#[cfg(test)]\nmod r98_scene_selection_controls;\n\n'+OWN
OTHER_APP=b'\n#[cfg(test)]\nmod r98_world_matrix_controls;\n\n'+OTHER
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
COMPILE_STATUS=(' M '+OTHER_G+'\n').encode()
HEALTHY_STATUS=''.join(' M '+n+'\n' for n in sorted([G,OTHER_G])).encode()
ROUTES=[('"../src/index.ts"','"@tria-rs/web"'),('"../src/gpu.ts"','"@tria-rs/web/gpu"'),('"../wasm/tria_wasm.js"','"@tria-rs/web/wasm/tria_wasm.js"'),('"../wasm/tria_wasm_gpu.js"','"@tria-rs/web/wasm/tria_wasm_gpu.js"'),('"../wasm/tria_wasm_bg.wasm"','"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),('"../wasm/tria_wasm_gpu_bg.wasm"','"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"')]
def need(x,m):
    if not x:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p):return load(p.read_bytes())
def dump(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def git(r,*x):return subprocess.check_output(['git','-C',str(r),*x])
def direct(r,c,n):return git(r,'show',c+':'+n)
def status(r):return git(r,'status','--porcelain','--untracked-files=all')
def identity(r,c,t,parents):
    b=git(r,'cat-file','commit',c)
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'exact direct commit identity')
    h=b.split(b'\n\n',1)[0].splitlines();need([l for l in h if l.startswith(b'tree ')]==[('tree '+t).encode()]and [l for l in h if l.startswith(b'parent ')]==[('parent '+p).encode()for p in parents],'ordered literal tree/parents')
    need(git(r,'rev-parse',c+'^{tree}').decode().strip()==t,'direct commit tree')
def files(o):
    d={}
    for p in sorted(o.rglob('*')):
        need(not p.is_symlink(),'unsafe evidence path')
        if p.is_file():d[p.relative_to(o).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),'distinct evidence names')
    return d
def rawmap(o):return {n:M(b)for n,b in files(o).items()}
def isolated(r,o):
    need(not o.exists() and not o.is_relative_to(r),'new isolated raw output')
    o.mkdir(parents=True)
def source(r):
    p=read(r/O/'source-pins.json');head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    c,t,base,bt=(p[k]for k in ('canonical','canonicalTree','acceptedMain','acceptedMainTree'))
    need(p['bound']is True and not status(r),'final source only clean bound')
    identity(r,head,tree,[c]);identity(r,c,t,[base]);identity(r,base,bt,p['acceptedMainParents'])
    for n,v in p['fixtures'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,c,n)==direct(r,head,n),'exact frozen canonical '+n)
    for n,v in p['retained'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,base,n)==direct(r,c,n)==direct(r,head,n),'exact retained source '+n)
    b=(r/G).read_bytes();other=(r/OTHER_G).read_bytes();old=direct(r,base,G);old_other=direct(r,base,OTHER_G)
    need(b==old+OWN_APP and other==old_other+OTHER_APP and b==direct(r,c,G)==direct(r,head,G) and other==direct(r,c,OTHER_G)==direct(r,head,OTHER_G) and b.count(OWN)==other.count(OTHER)==1,'literal reciprocal desired and healthy registrations')
    cp=other.replace(OTHER,b'',1);off=other.index(OTHER);hp=b.replace(OWN,b'',1);off2=b.index(OWN)
    need(cp[:off]+OTHER+cp[off:]==other and hp[:off2]+OWN+hp[off2:]==b and b'mod r98_scene_selection_controls;' in hp and b'mod r98_world_matrix_controls;' in cp,'exact inverse, both healthy and all prior registrations literal')
    need(p['projection']==dict(baseModels=M(old),baseGraph=M(old_other),canonicalModels=M(b),canonicalGraph=M(other),compileModels=M(b),compileGraph=M(cp),healthyModels=M(hp),healthyGraph=M(cp),otherDesired=OTHER.decode(),ownDesired=OWN.decode(),modelsSuffix=OWN_APP.decode(),graphSuffix=OTHER_APP.decode()),'exact reciprocal two-file projected pins')
    need(M((r/P).read_bytes())==p['priorVerifier'] and (r/P).read_bytes()==direct(r,head,P),'shared exact one prior verifier')
    s=(r/'scripts/r98-sdk-world-matrix-old/prior-r97-main-pins.json').read_bytes()
    need(M(s)==p['priorPins'] and s==direct(r,head,'scripts/r98-sdk-world-matrix-old/prior-r97-main-pins.json'),'same exact accepted main prior SDK public pins')
    q=(r/'scripts/r98-old-root/main-independent-ledger.json').read_bytes();need(M(q)==p['acceptedMainActualQuality'],'exact accepted main root public ledger')
    return dict(checkout=head,checkoutTree=tree,**p)
def guard(r):return runpy.run_path(str(r/'scripts/verify-r98-scene-selection.py'),run_name='r98_scene_frozen_guard')
def capture(o,n,argv,cwd):
    argv=list(map(str,argv));v=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for ext,b in (('.stdout',v.stdout),('.stderr',v.stderr),('.exit',(str(v.returncode)+'\n').encode())):(o/(n+ext)).write_bytes(b)
    dump(o/(n+'.command.json'),dict(argv=argv,cwd=str(cwd),exit=v.returncode))
    return v.stdout,v.stderr,v.returncode
def cmd_raw(f,n,argv,cwd):
    b,e,c=f[n+'.stdout'],f[n+'.stderr'],int(f[n+'.exit'])
    need(f[n+'.exit']==(str(c)+'\n').encode() and load(f[n+'.command.json'])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=c),'exact observed command/exit '+n)
    return b,e,c
def capture_names(n):return {n+x for x in ('.stdout','.stderr','.exit','.command.json')}
def toolspec(lane):
    if lane=='native':return [('rustc',['rustc','-vV'],b'rustc 1.101.0 ',False),('cargo',['cargo','--version'],b'cargo 1.101.0 ',False)]
    return [('node-version',['node','--version'],b'v24.22.3\n',True),('npm-version',['npm','--version'],b'11.19.1\n',True)]
def check_tools(r,o,lane,f=None):
    for n,argv,w,exact in toolspec(lane):
        b,e,c=cmd_raw(f,n,argv,r)if f is not None else capture(o,n,argv,r)
        need(c==0 and not e and (b==w if exact else b.startswith(w)),'actual pinned tool '+n)
def receipt(g,lane,raw,missing=False):
    b,e,c=raw
    return g['native'](b.decode(),e.decode(),c,lane,'old')
def commands():
    rows=[]
    for q in ('debug','release'):
        a=['cargo','test','--locked','--manifest-path','crates/tria/Cargo.toml','--no-default-features','--features','assets']+(['--release']if q=='release'else[])
        rows.extend([(q+'-core-compile','core-desired',a+['--test','r98_gltf_scene_selection_tests','--no-run','--message-format=json'],True),
                     (q+'-core-healthy','core-healthy',a+['--test','r98_gltf_scene_selection_controls','--','--nocapture','--test-threads=1'],False)])
    for q in ('debug','release'):
        a=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features','--features','assets']+(['--release']if q=='release'else[])
        rows.append(('assets-'+q+'-raw-compile','raw-desired',a+['--no-run','--message-format=json'],True))
    for q in ('debug','release'):
        a=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features','--features','assets']+(['--release']if q=='release'else[])
        rows.append(('assets-'+q+'-raw-healthy','raw-healthy',a+['models::r98_scene_selection_controls::','--','--nocapture','--test-threads=1'],False))
    return rows
def native_result(r,o,g,pin,f=None):
    x=pin['projection'];b=(r/G).read_bytes();other=(r/OTHER_G).read_bytes();cp=other.replace(OTHER,b'',1);hp=b.replace(OWN,b'',1)
    need(M(b)==x['canonicalModels']==x['compileModels'] and M(other)==x['canonicalGraph'] and M(cp)==x['compileGraph']==x['healthyGraph'] and M(hp)==x['healthyModels'],'exact two-file source and projection before observation')
    rec={};expected={'source-pin.json','summary.json','manifest.json','native-join.json','native-projection.json','core-status.txt','compile-projection-status.txt','healthy-projection-status.txt','final-status.txt'}
    expected|=set().union(*(capture_names(n)for n,_,_,_ in toolspec('native')))
    projection=dict(pins=x,coreChanged=[],compileChanged=[OTHER_G],healthyChanged=[G,OTHER_G],inverseExact=True,onlyOtherDesiredRemovedForCompile=True,bothHealthyRetained=True)
    if f is None:dump(o/'native-projection.json',projection)
    else:need(load(f['native-projection.json'])==projection,'archived exact projection record')
    stage='core'
    def projected(stage):
        return {'core':(b,other,b''),'compile':(b,cp,COMPILE_STATUS),'healthy':(hp,cp,HEALTHY_STATUS)}[stage]
    try:
        for name,lane,argv,missing in commands():
            new='core'if name.endswith(('-core-compile','-core-healthy'))else 'compile'if missing else'healthy'
            if new!=stage and f is None:
                if new=='compile':(r/OTHER_G).write_bytes(cp)
                elif new=='healthy':(r/G).write_bytes(hp)
                else:raise ValueError('invalid projection transition')
            stage=new;want_g,want_graph,want=projected(stage)
            ss=stage+('-projection-status.txt'if stage!='core'else'-status.txt')
            if f is None:
                need(status(r)==want and (r/G).read_bytes()==want_g and (r/OTHER_G).read_bytes()==want_graph,'exact tracked and literal source scope before selector')
                (o/ss).write_bytes(want)
                raw=capture(o,name,argv,r)
            else:need(f[ss]==want,'archived exact projection status');raw=cmd_raw(f,name,argv,r)
            a=receipt(g,lane,raw,missing);expected|=capture_names(name)|{name+'.receipt.json'}
            if f is None:
                dump(o/(name+'.receipt.json'),a)
                need(status(r)==want and (r/G).read_bytes()==want_g and (r/OTHER_G).read_bytes()==want_graph,'exact source scope throughout selector')
            else:need(load(f[name+'.receipt.json'])==a,'archived exact frozen guard receipt '+name)
            rec[name]=a
    finally:
        if f is None:
            (r/G).write_bytes(b);(r/OTHER_G).write_bytes(other);(o/'final-status.txt').write_bytes(status(r))
    need(not status(r) and source(r)==pin,'literal complete final two-file restoration')
    if f is not None:need(not f['final-status.txt'],'archived final restoration')
    core=[dict(markers=a['markers'],raw=a['raw'])for n,a in rec.items()if n.endswith('-core-healthy')]
    raw=[dict(markers=a['markers'],raw=a['raw'])for n,a in rec.items()if n.endswith('-raw-healthy')]
    need(len(rec)==8 and len(core)==2 and all(v==core[0]for v in core) and len(raw)==2 and all(v==raw[0]for v in raw),'all actual retained old markers literal across profiles')
    v=dict(allExact=True,sourceRestored=True,coreMissing=2,coreHealthy=2,rawMissing=2,rawHealthy=2,results=rec)
    if f is None:dump(o/'native-join.json',v)
    else:need(load(f['native-join.json'])==v and set(f)==expected,'exact complete native archive and pure join')
    return v
def shared(r,prior,setup):
    v=runpy.run_path(str(r/P),run_name='r98_scene_prior_verifier')['verify'](r,prior)
    s=files(setup);need(load(s['manifest.json'])['files']=={n:M(b)for n,b in s.items()if n!='manifest.json'}and load(s['summary.json'])==dict(classification='no_gap_observed',lane='setup',failedGuards=[])and load(s['prior-fresh-verified.json'])==v,'one shared prior setup exact actual inventory')
    need(load(s['setup-join.json'])==dict(allExact=True,prior=v,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False),'exact shared setup join')
    need(v['acceptedMainCanonicalIdentityExact'] and v['priorRawMembers']==2 and v['diagnosticsDirectoryMembers']==281 and len(v['priorPackageFiles'])==70 and v['priorCounts']==dict(sdkTests=947,installedTests=579,installedTapBlocks=76,strictTypeFixtures=66,witnesses=78,rawMarkerGroups=64,compilerInputs=413,compilerOutputs=11,stampRows=424,emitted=30) and v['priorOrdinaryActualComplete'] and v['priorHistoricalWholeFailureRetained'] and v['noFreshPriorWebBuild'] and v['noPriorPack'],'exact prior admitted MAIN counts and historical failure')
    return v
def node_result(r,o,g,pin,prior,setup,compiler_dir,stage,f=None):
    q=shared(r,prior,setup);compiler=compiler_dir/'node_modules/typescript/bin/tsc';pkg=r/'packages/tria-web';consumer=stage/'consumer';source_fixture=(pkg/'test'/F).read_bytes();b=source_fixture.decode();installed=b
    for a,v in ROUTES:need(installed.count(a)==1,'one literal route');installed=installed.replace(a,v)
    inverse=installed
    for a,v in reversed(ROUTES):need(inverse.count(v)==1,'one literal inverse');inverse=inverse.replace(v,a)
    need(inverse.encode()==source_fixture,'exact six-route inverse')
    typed=(pkg/'test'/T).read_bytes();old_type=b'"../src/gpu.ts"';new_type=b'"@tria-rs/web/gpu"';need(typed.count(old_type)==1,'one literal strict fixture import');installed_type=typed.replace(old_type,new_type);need(installed_type.count(new_type)==1 and installed_type.replace(new_type,old_type)==typed,'exact one strict route inverse')
    adapt=dict(source=M(source_fixture),installed=M(installed.encode()),literalReplacements=6,inverseExact=True,typeFixture=M(typed),installedTypeFixture=M(installed_type),literalTypeReplacements=1,typeInverseExact=True)
    expected={'source-pin.json','summary.json','manifest.json','prior-package.json','fixture-adaptation.json','installed-before.json','installed-after.json','node-join.json'}
    expected|=set().union(*(capture_names(n)for n,_,_,_ in toolspec('node')))
    def cap(n,a,cwd):
        expected.update(capture_names(n));return capture(o,n,a,cwd)if f is None else cmd_raw(f,n,a,cwd)
    b,e,c=cap('typescript-version',['node',compiler,'--version'],r);need(c==0 and not e and b==b'Version 6.0.2\n','same one locked compiler')
    if f is None:
        dump(o/'prior-package.json',q);dump(o/'fixture-adaptation.json',adapt)
        isolated(r,stage);consumer.mkdir();(consumer/'package.json').write_text('{"name":"r98-scene-selection-old-consumer","version":"1.0.0","private":true,"type":"module"}\n')
    else:need(load(f['prior-package.json'])==q and load(f['fixture-adaptation.json'])==adapt,'archived exact prior and fixture inverse')
    archive=prior/q['priorPackageArchivePath'];need(M(archive.read_bytes())==q['priorArchive'],'exact selected prior archive')
    _,_,c=cap('install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--package-lock=false',archive],consumer);need(c==0,'one actual isolated installation of prior canonical archive')
    ip=consumer/'node_modules/@tria-rs/web';before=rawmap(ip)if f is None else load(f['installed-before.json'])
    need(before==q['priorPackageFiles'],'complete exact installed70 before')
    if f is None:dump(o/'installed-before.json',before);(consumer/F).write_bytes(installed.encode());(consumer/T).write_bytes(installed_type)
    results={}
    def report(n,a):
        expected.add(n+'.receipt.json')
        if f is None:dump(o/(n+'.receipt.json'),a)
        else:need(load(f[n+'.receipt.json'])==a,'archived exact frozen receipt '+n)
        results[n]=a
    for n,cwd,fixture in (('source',r,pkg/'test'/F),('installed',consumer,F)):
        b,e,c=cap(n,['node','--test','--test-reporter=tap',fixture],cwd)
        report(n,g['web'](b.decode(),e.decode(),c,'old','tap'))
    need(results['source']==results['installed'],'literal all8 logical and three complete actual raw Web rows across old source/installed')
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        for lane,cwd,fixture in (('source-type',stage,pkg/'test'/T),('installed-type',consumer,consumer/T)):
            n=lane+'-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[]),files=[str(fixture)])
            if lane=='source-type':cfg['compilerOptions']['paths']={'@tria-rs/web':[str(pkg/'src/index.ts')],'@tria-rs/web/gpu':[str(pkg/'src/gpu.ts')]}
            expected.add(n+'.json')
            if f is None:dump(cwd/(n+'.json'),cfg);dump(o/(n+'.json'),cfg)
            else:need(load(f[n+'.json'])==cfg,'actual exact strict source/installed config')
            b,e,c=cap(n,['node',compiler,'--project',cwd/(n+'.json'),'--pretty','false'],cwd)
            report(n,g['types'](b.decode(),e.decode(),c,'old'))
    after=rawmap(ip)if f is None else load(f['installed-after.json'])
    need(before==after and len(results)==6 and source(r)==pin,'all70 literal no package or canonical source mutation')
    v=dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,actualNamedCases=8,allFourStrictMissingOnly=True,strictModes=['Bundler','NodeNext'],installedBeforeAfterExact=True,newWebBuild=False,newPack=False,results=results)
    if f is None:dump(o/'installed-after.json',after);dump(o/'node-join.json',v)
    else:need(load(f['node-join.json'])==v and set(f)==expected,'exact complete Node archive and pure join')
    return v
OFFICIAL_FILES={
    'package/examples/jsm/loaders/GLTFLoader.js':dict(bytes=119952,sha256='717f702725ebd3b22b5af22f89695b6389b4e0d9c8b5c30ac2a1031f1ed4a671'),
    'package/examples/jsm/utils/BufferGeometryUtils.js':dict(bytes=41512,sha256='fd5a27dce7880979e264b79395d35f123a86835a9ef5b90dc5b4db697abc40c6'),
    'package/examples/jsm/utils/SkeletonUtils.js':dict(bytes=11535,sha256='b1632a703206c3d830de9fcbe515696770d04b71a15ee6b50afa6d2c3298c86f'),
    'package/build/three.module.js':dict(bytes=675006,sha256='39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'),
    'package/build/three.core.js':dict(bytes=1500994,sha256='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'),
    'package/package.json':dict(bytes=3818,sha256='6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196'),
}
def official_result(r,o,g,pin,tar,stage,f=None):
    b=tar.read_bytes();need(M(b)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'exact one shared immutable r188 tar')
    pins=OFFICIAL_FILES;expected={'source-pin.json','summary.json','manifest.json','official-tar.json','oracle.receipt.json','official-join.json'}|capture_names('oracle')
    expected|=set().union(*(capture_names(n)for n,_,_,_ in toolspec('node')))
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
        need(len(t.getnames())==len(set(t.getnames())),'distinct exact official sources')
        if f is None:isolated(r,stage)
        for n,v in pins.items():
            m=t.getmember(n);need(m.isfile(),'exact regular selected r188 source');raw=t.extractfile(m).read();need(M(raw)==v,'selected literal source')
            if f is None:p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    argv=['node',r/'scripts/r98-scene-selection-official.mjs',stage/'package']
    raw=capture(o,'oracle',argv,r)if f is None else cmd_raw(f,'oracle',argv,r)
    a=g['official'](raw[0].decode(),raw[1].decode(),raw[2]);q=dict(tar=M(b),files=pins)
    v=dict(allExact=True,genuinePositiveOnly=True,sharedSource=True,newDownload=False,tar=q,receipt=a)
    if f is None:dump(o/'official-tar.json',q);dump(o/'oracle.receipt.json',a);dump(o/'official-join.json',v)
    else:need(load(f['official-tar.json'])==q and load(f['oracle.receipt.json'])==a and load(f['official-join.json'])==v and set(f)==expected,'exact complete official archive and pure join')
    need(source(r)==pin,'canonical source unchanged')
    return v
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify','source'));a.add_argument('--lane',choices=('native','node','official'))
    for n in ('repo','out','prior','setup','compiler-dir','stage','tar'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve();pin=source(r)
    if v.action=='source':print(json.dumps(pin,sort_keys=True));return
    need(v.lane is not None and v.out is not None,'required exact lane/output');o=v.out.resolve();g=guard(r);need(g["verify_fixture"]()["allExact"],"exact independent fixture bytes")
    cls='official_positive_reference'if v.lane=='official'else'confirmed_guarded_red';summary=dict(classification=cls,lane=v.lane,failedGuards=[])
    def call(f=None):
        check_tools(r,o,v.lane,f)
        if v.lane=='native':return native_result(r,o,g,pin,f)
        if v.lane=='node':return node_result(r,o,g,pin,v.prior.resolve(),v.setup.resolve(),v.compiler_dir.resolve(),v.stage.resolve(),f)
        return official_result(r,o,g,pin,v.tar.resolve(),v.stage.resolve(),f)
    if v.action=='verify':
        f=files(o);need(load(f['manifest.json'])==dict(scope='R98 actual authored glTF scene selection old '+v.lane,files={n:M(b)for n,b in f.items()if n!='manifest.json'})and load(f['summary.json'])==summary and load(f['source-pin.json'])==pin,'exact complete manifested original actual scope')
        call(f);print(json.dumps(dict(allExact=True,lane=v.lane,rawMembers=len(f),manifest=M(f['manifest.json']),summary=M(f['summary.json'])),sort_keys=True));return
    isolated(r,o);rc=1
    try:dump(o/'source-pin.json',pin);call();rc=0
    except Exception as ex:summary=dict(classification='inconclusive',lane=v.lane,failedGuards=[str(ex)],type=type(ex).__name__)
    finally:
        dump(o/'summary.json',summary);dump(o/'manifest.json',dict(scope='R98 actual authored glTF scene selection old '+v.lane,files={n:M(b)for n,b in files(o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
