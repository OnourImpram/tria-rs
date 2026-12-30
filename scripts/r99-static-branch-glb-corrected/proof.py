#!/usr/bin/env python3
"""R99 bounded static branch GLB current actual proof and admitted old archive replay."""
import argparse,hashlib,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
O='scripts/r99-static-branch-glb-corrected'
B='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6';BT='acf18318eb029c753c62fce635bb7348dee7d4f6'
C='5134efd9b883f93dea8a60bb6629c37dfccf39ee';CT='3c7f7c348218fc70bccb0d522f438f1f5fbedce0'
OLD='a232e404c98605c06f14fa53a438f551a423cea3';OT='d4c227a924414aba084e4178be423a6706bee7ad'
LEDGER='scripts/r99-corrected-root/old-independent-ledger.json'
W='scripts/verify-r99-static-branch-glb.py';F='r99-static-branch-glb.test.mjs';T='r99-static-branch-glb.types.ts'
HOST=Path('/home/runner/work/tria-rs/tria-rs');TEMP=Path('/home/runner/work/_temp')
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
J=lambda v:(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def need(x,m):
    if not x:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rd(p):return load(p.read_bytes())
def dump(p,x):p.write_bytes(J(x))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def identity(r,c,t,parents):
    b=git(r,'cat-file','commit',c);head=b.split(b'\n\n',1)[0].splitlines()
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and head[0]==('tree '+t).encode()and [l[7:].decode()for l in head if l.startswith(b'parent ')]==parents,'exact direct commit tree and ordered parents')
def files(o):
    need(o.is_dir()and not o.is_symlink(),'safe actual evidence directory');d={}
    for p in sorted(o.rglob('*')):
        need(not p.is_symlink(),'no evidence symlink')
        if p.is_file():
            n=p.relative_to(o).as_posix();need(n==PurePosixPath(n).as_posix()and not PurePosixPath(n).is_absolute()and all(x not in ('','.','..')for x in n.split('/'))and chr(92)not in n,'safe evidence member');d[n]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),'distinct evidence paths');return d
def source(r,pre=False):
    p=rd(r/O/'source-pins.json');head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();ch=p['chain']
    need(p['bound'] and ch[-2:]==[[C,CT],[B,BT]],'exact normalized-to-accepted chain')
    identity(r,head,tree,[ch[0][0]])
    for i,(c,t)in enumerate(ch):identity(r,c,t,[ch[i+1][0]]if i+1<len(ch)else p['acceptedMainParents'])
    identity(r,OLD,OT,[C])
    for n,v in p['current'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,ch[0][0],n)==direct(r,head,n),'exact normalized source '+n)
    for n,v in p['rootEvidence'].items():need(M((r/n).read_bytes())==v==M(direct(r,head,n)),'exact root evidence '+n)
    for n,v in p['historicalFiles'].items():need(M((r/O/n).read_bytes())==v==M(direct(r,head,O+'/'+n)),'exact historical proof '+n)
    if pre:need(not git(r,'status','--porcelain','--untracked-files=all'),'pristine native source')
    else:need(set(git(r,'diff','--name-only','HEAD').decode().splitlines())<=set(p['generated']) and not git(r,'ls-files','--others','--exclude-standard'),'only shared Web generated outputs may differ')
    return dict(head=head,tree=tree,normalized=ch[0][0],normalizedTree=ch[0][1],sourcePins=M((r/O/'source-pins.json').read_bytes()),rootEvidence=p['rootEvidence'],current=p['current'])
def historical(r):
    h=rd(r/O/'old-actual.json');p=rd(r/O/'old-source-pins.json')
    need(h['allExact'] and h['rootTerminalAll8Success'] and h['run']==52723094718 and h['independent']==dict(bytes=336783,sha256='4db48313ae20509531ffa506d26f2ce4aca97626600a5f5e0ec75122ec67726d'),'exact independently admitted original')
    need(M((r/O/'old-source-pins.json').read_bytes())==h['source']['sourcePins']==M(direct(r,OLD,'scripts/r99-static-branch-glb-old/source-pins.json')),'literal original source pins')
    need(len(p['fixtures'])==32 and len(p['retained'])==1139 and p['canonical']==C and p['acceptedMain']==B,'exact original source scope')
    for group in ('fixtures','retained'):
        for n,v in p[group].items():
            need(v==M(direct(r,C,n))==M(direct(r,OLD,n))and(group=='fixtures'or v==M(direct(r,B,n))),'literal old canonical/retained '+n)
    b=(r/LEDGER).read_bytes();need(M(b)==dict(bytes=6464,sha256='9d5400b3150f58bdee75b6943714030838641aa1c0d1b8d09bbe3a386f46d43d'),'exact root old admission')
    l=load(b);x=l['scopes']['assets'];need(l['accepted'] and l['allJobsSuccess'] and l['run']==h['run'] and x['accepted'] and x['independent']==h['independent'] and x['artifacts']==h['rootArtifacts'] and x['jobs']==[163173539290,163173539162,163173539298],'root exact independent gate')
    return h,p
def guards(r):
    need(M((r/W).read_bytes())==dict(bytes=22906,sha256='180f30e1472abb36c17eac526e9b5c71fa2203b2646b4197607ab4a4a75c7289'),'frozen guard unchanged')
    g=runpy.run_path(str(r/W),run_name='r99_branch_frozen_guard')
    sys.path.insert(0,str(r/'scripts'))
    npm=runpy.run_path(str(r/'scripts/npm_consumer.py'),run_name='pure_r99_branch_observation')
    return g,npm['static_branch_glb_observation']
def original_source(f,p):
    need(load(f['source-pin.json'])==dict(checkout=OLD,checkoutTree=OT,**p),'original exact direct source identity')
def admitted(path,p,count):
    f=files(path);need(len(f)==count and {n:M(b)for n,b in f.items()}==p['members']and load(f['manifest.json'])['files']=={n:M(b)for n,b in f.items()if n!='manifest.json'}and load(f['summary.json'])==p['summary'],'exact original archived raw scope');return f
def capture(o,n,argv,cwd):
    a=list(map(str,argv));v=subprocess.run(a,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for ext,b in (('.stdout',v.stdout),('.stderr',v.stderr),('.exit',(str(v.returncode)+'\n').encode())):(o/(n+ext)).write_bytes(b)
    dump(o/(n+'.command.json'),dict(argv=a,cwd=str(cwd),exit=v.returncode))
    return v.stdout,v.stderr,v.returncode
def cmd(f,n,argv,cwd):
    b,e,c=f[n+'.stdout'],f[n+'.stderr'],int(f[n+'.exit']);need(f[n+'.exit']==(str(c)+'\n').encode()and load(f[n+'.command.json'])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=c),'exact actual archived command '+n);return b,e,c
def names(n):return {n+x for x in ('.stdout','.stderr','.exit','.command.json')}
def toolspec(lane,r):
    if lane=='native':return [('rustc',['rustc','-vV'],b'rustc 1.101.0 ',False),('cargo',['cargo','--version'],b'cargo 1.101.0 ',False)]
    return [('node-version',['node','--version'],b'v24.22.3\n',True),('npm-version',['npm','--version'],b'11.19.1\n',True),('typescript-version',['node',r/'packages/tria-web/node_modules/typescript/bin/tsc','--version'],b'Version 6.0.2\n',True)]
def tools(r,o,lane,f):
    for n,argv,w,exact in toolspec(lane,r):
        b,e,c=cmd(f,n,argv,r)if f is not None else capture(o,n,argv,r);need(c==0 and not e and (b==w if exact else b.startswith(w)),'actual pinned tool '+n)
def native_commands(old=False):
    rows=[]
    for q in ('debug','release'):
        a=['cargo','test','--locked','--manifest-path','crates/tria/Cargo.toml','--no-default-features','--features','assets']+(['--release']if q=='release'else[])
        rows.append((q+'-core-'+('compile'if old else'desired'),'core-desired',a+['--test','r99_static_branch_glb_tests']+(['--no-run','--message-format=json']if old else['--','--nocapture','--test-threads=1'])))
        rows.append((q+'-core-healthy','core-healthy',a+['--test','r99_static_branch_glb_controls','--','--nocapture','--test-threads=1']))
    for desired in (True,False):
        for feature in ('base','assets'):
            for q in ('debug','release'):
                a=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']
                if feature=='assets':a+=['--features','assets']
                if q=='release':a+=['--release']
                n=feature+'-'+q+'-raw-'+('compile'if old and desired else'desired'if desired else'healthy')
                lane='raw-desired'if desired else'raw-healthy'
                a+=['--no-run','--message-format=json']if old and desired else ['r99_static_branch_glb_tests::'if desired else'r99_static_branch_glb_controls::','--','--nocapture','--test-threads=1']
                rows.append((n,lane,a))
    need(len(rows)==12,'exact twelve native selectors')
    return rows
def old_compile(r,raw,lane):
    b,e,rc=raw;need(rc==101,'original actual missing method exit')
    path,symbol=('crates/tria/tests/r99_static_branch_glb_tests.rs','visible_static_branch_bounded')if lane=='core-desired'else('crates/tria-wasm/src/r99_static_branch_glb_tests.rs','export_scene_glb_branch')
    source=direct(r,C,path);found=[]
    for line in b.decode().splitlines():
        if not line.startswith('{'):continue
        j=load(line)
        if j.get('reason')!='compiler-message' or j['message']['level']!='error':continue
        m=j['message'];need(isinstance(m.get('code'),dict)and m['code']['code']=='E0599'and symbol in m['message'],'sole original missing E0599')
        spans=[s for s in m['spans']if s['is_primary']];need(len(spans)==1,'sole primary error');s=spans[0];p=s['file_name'].replace(chr(92),'/')
        need(p in (path,path.split('/',2)[2])or p.endswith('/'+path),'exact original fixture source')
        literal=source[s['byte_start']:s['byte_end']].decode()
        need(literal==symbol and s['line_start']==source[:s['byte_start']].count(b'\n')+1,'exact original unformatted primary source bytes')
        found.append(dict(symbol=symbol,code='E0599',file=s['file_name'],byteStart=s['byte_start'],byteEnd=s['byte_end'],line=s['line_start'],column=s['column_start'],literal=literal,message=m['message']))
    need(len(found)==1 and b'test result:'not in b,'only intended original old red')
    return dict(actualExit=101,classification='confirmed_guarded_red',diagnostics=found)
def old_native(r,g,h,p,path):
    f=admitted(path,h['archives']['asset-native.zip'],77);original_source(f,p)
    j=load(f['native-join.json']);need(j['allExact'] and j['sourceRestored'] and [j[k]for k in ('coreMissing','coreHealthy','rawMissing','rawHealthy')]==[2,2,4,4]and not f['core-status.txt']and not f['final-status.txt'],'original native fully restored')
    rec={}
    for n,lane,argv in native_commands(True):
        raw=cmd(f,n,argv,HOST)
        v=old_compile(r,raw,lane)if lane.endswith('desired')else g['native'](raw[0].decode(),raw[1].decode(),raw[2],lane,'old')
        need(v==load(f[n+'.receipt.json'])==j['results'][n]==h['nativeResults'][n],'original six compile and six actual healthy exact '+n)
        if lane.endswith('healthy'):rec[n]=v
    need(len(rec)==6,'six genuine old native healthy selectors')
    return rec
def old_official(r,g,h,p,path,tar):
    f=admitted(path,h['archives']['asset-official.zip'],18);original_source(f,p)
    raw=cmd(f,'oracle',['node',HOST/'scripts/r99-static-branch-glb-official.mjs',TEMP/'r99-branch-official-three/package'],HOST)
    a=g['official'](raw[0].decode(),raw[1].decode(),raw[2]);j=load(f['official-join.json'])
    expected=h['official'];need(a==load(f['oracle.receipt.json'])==j['receipt']and j['allExact']and j['genuinePositiveOnly']and j['sharedSource']and not j['newDownload'],'original genuine two positive r188 references')
    need(j['tar']==load(f['official-tar.json'])==dict(tar=expected['sharedTar'],files=expected['sourcePins']),'original actual official exact source map')
    b=tar.read_bytes();need(M(b)==expected['sharedTar'],'one exact shared actual r188 source')
    with tarfile.open(tar,'r:gz')as z:
        need(len(z.getnames())==len(set(z.getnames())),'distinct literal official source tar')
        for n,v in expected['sourcePins'].items():
            t=z.getmember(n);need(t.isfile()and M(z.extractfile(t).read())==v,'same immutable official '+n)
    return dict(allExact=True,oldOfficialActual=expected['actualNarrowPositive'],sourceTar=M(b),sourceFiles=expected['sourcePins'],originalTwoPositive=a,noNewOfficialRuntime=True)
def common_wires(v):
    return [x for x in v['wires']if x['tag']in ('plain','texture')and x['field']in ('glb','rgba','depth')]
def native(r,o,h,p,g,sp,prior,official,tar,f=None):
    old=old_native(r,g,h,p,prior);off=old_official(r,g,h,p,official,tar)
    def put(n,v):
        if f is None:dump(o/n,v)
        else:need(load(f[n])==v,'exact archived '+n)
    put('old-native-healthy.json',old);put('old-official-join.json',off);tools(r,o,'native',f)
    expected={'source-pin.json','old-native-healthy.json','old-official-join.json','native-join.json','summary.json','manifest.json','source-after.json'}|set().union(*(names(n)for n,_,_,_ in toolspec('native',r)));rec={}
    core={};raws={}
    for n,lane,argv in native_commands():
        raw=cmd(f,n,argv,r)if f is not None else capture(o,n,argv,r)
        x=g['native'](raw[0].decode(),raw[1].decode(),raw[2],lane,'corrected')
        rec[n]=x;put(n+'.receipt.json',x);expected|=names(n)|{n+'.receipt.json'}
        if lane.endswith('healthy'):need(x==old[n],'exact retained old same-host healthy '+n)
        (core if lane.startswith('core')else raws).setdefault(lane,[]).append(x)
        need(not git(r,'status','--porcelain','--untracked-files=all'),'source unchanged throughout current selector; no projection')
    for collection in (core,raws):
        for lane,rows in collection.items():need(all(v==rows[0]for v in rows),'exact same-lane current profile wires and markers '+lane)
    both=[v for v in rec.values()]
    need(all(common_wires(v)==common_wires(both[0])for v in both),'all current core/raw common GLB/RGBA/depth same-host literal')
    need(sum(len(v['names'])for k,v in rec.items()if k.endswith('healthy'))==8 and sum(len(v['names'])for k,v in rec.items()if k.endswith('desired'))==14,'exact current eight healthy and fourteen desired tests')
    need(source(r,True)==sp,'complete unchanged normalized source');put('source-after.json',sp)
    v=dict(allExact=True,currentCommands=12,healthyTests=8,desiredTests=14,oldScopedActualSuccess=True,noOldRuntimeRepeated=True,noSourceProjection=True,allOldHealthyRawExact=True,allCommonNativeWiresExact=True,oldOfficialActual=off,results=rec)
    put('native-join.json',v)
    if f is not None:need(set(f)==expected,'all current actual native members')
    return v
def old_node(r,g,h,p,path,setup):
    f=admitted(path,h['archives']['asset-node.zip'],58);ss=admitted(setup,h['archives']['shared-setup.zip'],21);original_source(f,p)
    q=load(f['prior-package.json']);need(q==load(ss['prior-fresh-verified.json'])and q==h['priorSetup']and len(q['priorPackageFiles'])==70 and load(f['installed-before.json'])==load(f['installed-after.json'])==q['priorPackageFiles']and load(ss['setup-join.json'])==dict(allExact=True,prior=q,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False),'exact original shared accepted main package and actual install70')
    pkg=HOST/'packages/tria-web';stage=TEMP/'r99-branch-installed';consumer=stage/'consumer';compiler=TEMP/'r99-old-ts/node_modules/typescript/bin/tsc';j=load(f['node-join.json'])
    need(load(f['fixture-adaptation.json'])==h['oldAdaptation'],'exact original six-route inverse and unchanged strict fixture')
    results={}
    for n,cwd,fixture in (('source',HOST,pkg/'test'/F),('installed',consumer,F)):
        raw=cmd(f,n,['node','--test','--test-reporter=tap',fixture],cwd)
        results[n]=g['web'](raw[0].decode(),raw[1].decode(),raw[2],'old','tap')
    old=results['source'];need(old==results['installed']and old['markerRowsSha256']=='3bbdc8fba486c30fb3c2121c26110b913a951627ba5acea6d639b5470741af1f'and old['physicalRows']==12 and old['passed']==2,'actual original 2 healthy +6 missing and all12 physical equal')
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        for lane,cwd,fixture in (('source-type',stage,pkg/'test'/T),('installed-type',consumer,consumer/T)):
            n=lane+'-'+mode
            cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[]),files=[str(fixture)])
            if lane=='source-type':cfg['compilerOptions']['paths']={'@tria-rs/web':[str(pkg/'src/index.ts')],'@tria-rs/web/gpu':[str(pkg/'src/gpu.ts')]}
            need(load(f[n+'.json'])==cfg,'exact original actual strict config '+n)
            raw=cmd(f,n,['node',compiler,'--project',cwd/(n+'.json'),'--pretty','false'],cwd)
            results[n]=g['types'](raw[0].decode(),raw[1].decode(),raw[2],'old')
    need(results==j['results']and all(v==load(f[k+'.receipt.json'])for k,v in results.items())and j['allExact'] and j['allFourStrictMissingOnly']and j['installedBeforeAfterExact']and not j['newWebBuild']and not j['newPack'],'all genuine original old scope and strict four missing only')
    return dict(allExact=True,originalNode=h['archives']['asset-node.zip']['artifact'],originalSharedSetup=h['archives']['shared-setup.zip']['artifact'],independent=h['independent'],oldScopedActualSuccess=True,allFourOldStrictMissingOnly=True,oldPriorOriginal70Retained=True,oldSourceMarkerRowsSha256=old['markerRowsSha256'],originalRawSource=M(f['source.stdout']),originalRawSourceExit=M(f['source.exit']),originalRawInstalled=M(f['installed.stdout']),originalRawInstalledExit=M(f['installed.exit']),sourceAndInstalledOld8Exact=True,noOldRuntimeRepeated=True),f
def current_web(r,s,observe):
    for n in ('sdk','sdk-tee','npm-consumer','npm-consumer-tee','tsc','tsc-tee'):need((s/(n+'.exit')).read_bytes()==b'0\n','actual same current shared producer exit '+n)
    sdk=(s/'sdk.log').read_text();npm=(s/'npm-consumer.log').read_text();sl=sdk.splitlines()
    for k,v in (('tests',979),('suites',0),('pass',979),('fail',0),('cancelled',0),('skipped',0),('todo',0)):need([l for l in sl if l.startswith('ℹ '+k+' ')]==['ℹ '+k+' '+str(v)],'exact full current source count '+k)
    blocks=re.findall(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',npm);ours=[b for b in blocks if '# R99_BRANCH_WEB 'in b];need(len(blocks)==80 and len(ours)==1,'one exact branch canonical TAP block among80')
    block=ours[0];a=observe(sdk,'spec');b=observe(block,'tap');need(a==b,'all current eight logical and25 complete physical rows source/installed literal')
    rep=rd(s/'npm/web-package-report.json');w=rep['staticBranchGlbWitness'];need(all(w[k]==v for k,v in a.items())and w['tests']==8 and w['literalReplacements']==6 and w['inverseExact']and w['sourceFixtureSha256']==H((r/'packages/tria-web/test'/F).read_bytes())=='595840b109f1d73ca420526e2dad98be9ba4f60dff3a5fb111a186bc71cce250' and w['installedFixtureSha256']=='d70f5a4b17ea5b270f2320bd8f7fe615c5718fd0cc30d030d52c6f56cff7f4f7','actual canonical own exact witness')
    ts=(r/'packages/tria-web/test'/T).read_bytes();tp=H(ts)
    need(tp=='8fa587a47bf160848fe05d0afed760caffc6e93094d0148377097e1b70ed20df'and w['sourceTypeFixtureSha256']==w['installedTypeFixtureSha256']==tp and w['typeLiteralReplacements']==0 and w['typeInverseExact']and w['types']==dict(fixtureSha256=tp,resolutions=['Bundler','NodeNext']),'current exact canonical installed strict fixture and both actual modes')
    rows={x['path']:dict(bytes=x['bytes'],sha256=x['sha256'])for x in rep['files']};pm={}
    with tarfile.open(s/'npm/tria-rs-web-1.0.0.tgz','r:gz')as z:
        for m in z:
            n=m.name.removeprefix('package/');need(m.isfile()and m.name.startswith('package/')and PurePosixPath(n).as_posix()==n and not PurePosixPath(n).is_absolute()and all(x not in ('','.','..')for x in n.split('/'))and n.casefold()not in {x.casefold()for x in pm},'safe distinct canonical member');raw=z.extractfile(m).read();need(M(raw)==rows[n]and raw==(r/'packages/tria-web'/n).read_bytes(),'actual canonical archive/working package exact '+n);pm[n]=M(raw)
    need(len(pm)==len(rows)==len(rep['files'])==70 and pm==rows,'actual all70 canonical members')
    return a,b,block.encode(),w
def producer(s):
    ns={'sourceSdkLog':'sdk.log','sourceSdkExit':'sdk.exit','installedNpmLog':'npm-consumer.log','installedNpmExit':'npm-consumer.exit','canonicalArchive':'npm/tria-rs-web-1.0.0.tgz','canonicalReport':'npm/web-package-report.json','sdkEmission':'sdk-emission.json'}
    return {k:M((s/n).read_bytes())for k,n in ns.items()}
def web_join(r,o,g,observe,sp,old,a0,s,work,f=None):
    expected={'source-pin.json','old-node-origin.json','prior-old-source.stdout','prior-old-source.exit','source.receipt.json','installed.receipt.json','installed-canonical.stdout','static-branch-glb-join.json','summary.json','manifest.json','source-after.json'}|set().union(*(names(n)for n,_,_,_ in toolspec('web',r)))
    def put(n,v):
        if f is None:dump(o/n,v)
        else:need(load(f[n])==v,'exact archived '+n)
    def raw(n,b):
        if f is None:(o/n).write_bytes(b)
        else:need(f[n]==b,'exact archived raw '+n)
    put('old-node-origin.json',old);raw('prior-old-source.stdout',a0['source.stdout']);raw('prior-old-source.exit',a0['source.exit'])
    a,b,block,w=current_web(r,s,observe);put('source.receipt.json',a);put('installed.receipt.json',b);raw('installed-canonical.stdout',block)
    if f is None:need(not work.exists()and not work.is_relative_to(r),'new isolated focused strict work');work.mkdir(parents=True)
    tools(r,o,'web',f);pkg=r/'packages/tria-web';fixture=pkg/'test'/T;compiler=pkg/'node_modules/typescript/bin/tsc';modes={}
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        n='source-type-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[],paths={'@tria-rs/web':[str(pkg/'src/index.ts')],'@tria-rs/web/gpu':[str(pkg/'src/gpu.ts')]}),files=[str(fixture)])
        expected|=names(n)|{n+'.json',n+'.receipt.json'};put(n+'.json',cfg)
        if f is None:dump(work/(n+'.json'),cfg)
        args=['node',compiler,'--project',work/(n+'.json'),'--pretty','false'];raw0=cmd(f,n,args,work)if f is not None else capture(o,n,args,work);modes[mode]=g['types'](raw0[0].decode(),raw0[1].decode(),raw0[2],'corrected');put(n+'.receipt.json',modes[mode])
    need(source(r)==sp,'exact unchanged current source except shared generated');put('source-after.json',sp)
    v=dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,sourceAndInstalledAllEightExact=True,oldScopedActualSuccess=True,allFourOldStrictMissingOnly=True,allFourCurrentStrictPassed=True,oldPriorOriginal70Retained=True,source=a,installed=b,currentCanonicalWitness=w,sourceStrictModes=modes,installedStrict=w['types'],oldNoBuildOrPack=True,noNewOwnerWebBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,noNewFocusedSourceRuntime=True,**producer(s));put('static-branch-glb-join.json',v)
    if f is not None:need(set(f)==expected,'exact complete current branch Web owner raw archive')
    return v
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify','source'));a.add_argument('--lane',choices=('native','web'),required=True)
    for n in ('repo','out','old','old-official','current-official','old-setup','suite','work'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve();sp=source(r,v.lane=='native');h,p=historical(r);g,observe=guards(r)
    if v.action=='source':print(json.dumps(dict(allExact=True,source=sp['sourcePins'],old=h['independent']),sort_keys=True));return
    o=v.out.resolve();cls=dict(classification='no_gap_observed',lane=v.lane,failedGuards=[]);scope='R99 current bounded static branch GLB '+v.lane
    def call(f=None):
        if v.lane=='native':return native(r,o,h,p,g,sp,v.old.resolve(),v.old_official.resolve(),v.current_official.resolve(),f)
        old,a0=old_node(r,g,h,p,v.old.resolve(),v.old_setup.resolve())
        return web_join(r,o,g,observe,sp,old,a0,v.suite.resolve(),v.work.resolve(),f)
    if v.action=='verify':
        f=files(o);need(load(f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'})and load(f['summary.json'])==cls and load(f['source-pin.json'])==sp,'exact current manifested actual scope');call(f);print(json.dumps(dict(allExact=True,lane=v.lane,rawMembers=len(f),manifest=M(f['manifest.json'])),sort_keys=True));return
    need(not o.exists()and (not o.is_relative_to(r)if v.lane=='native'else o.is_relative_to(v.suite.resolve())),'new isolated raw evidence');o.mkdir(parents=True);rc=1;summary=cls
    try:dump(o/'source-pin.json',sp);call();rc=0
    except Exception as e:summary=dict(classification='inconclusive',lane=v.lane,failedGuards=[str(e)],type=type(e).__name__)
    finally:dump(o/'summary.json',summary);dump(o/'manifest.json',dict(scope=scope,files={n:M(b)for n,b in files(o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
