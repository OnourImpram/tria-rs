#!/usr/bin/env python3
"""R98 current scene-selection actual proof and exact original V3/V4 archived joins."""
import argparse,hashlib,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
O='scripts/r98-scene-selection-corrected'
C='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d';B='461e4883af1b18bb211d16abf94818899ffabd11'
V3='b1ad7322931e9406515616c0775e513cdc41e2f2';V4='a4a288b45451746aaafb639fa430a1732f58f0a2'
W='scripts/verify-r98-scene-selection.py';F='r98-scene-selection.test.mjs';T='r98-scene-selection.types.ts'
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
    need(p['bound']and ch[-2:]==[[C,'fe6867b98237bd60ed9629ca2531130405c8c418'],[B,'c61b7de3ba830896114483296b9b1de8b1bd1b1b']],'exact normalized-to-accepted source chain')
    identity(r,head,tree,[ch[0][0]])
    for i,(c,t)in enumerate(ch):identity(r,c,t,[ch[i+1][0]]if i+1<len(ch)else p['acceptedMainParents'])
    identity(r,V3,'0baeed6780c149bbf3c62c69b78fe0dbd4545259',[C]);identity(r,V4,'c8ccb23542e4a17d3af6e36049de724075f04dea',[V3])
    for n,v in p['current'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,ch[0][0],n)==direct(r,head,n),'exact normalized source '+n)
    for n,v in p['rootEvidence'].items():need(M((r/n).read_bytes())==v==M(direct(r,head,n)),'exact root evidence '+n)
    for n,v in p['historicalFiles'].items():need(M((r/O/n).read_bytes())==v==M(direct(r,head,O+'/'+n)),'exact historical proof pin '+n)
    if pre:need(not git(r,'status','--porcelain','--untracked-files=all'),'pristine current native source')
    else:need(set(git(r,'diff','--name-only','HEAD').decode().splitlines())<=set(p['generated']) and not git(r,'ls-files','--others','--exclude-standard'),'only shared current Web generated outputs may differ')
    return dict(head=head,tree=tree,normalized=ch[0][0],normalizedTree=ch[0][1],sourcePins=M((r/O/'source-pins.json').read_bytes()),rootEvidence=p['rootEvidence'],current=p['current'])
def historical(r):
    h=rd(r/O/'old-actual.json');p=rd(r/O/'old-source-pins.json');q=rd(r/O/'old-recovery-pins.json')
    need(h['allOldScopedAdmitted']and h['originalV3WholeFailureRetained']and h['originalV4WholeFailureRetained']and h['originalWorkflowValidationFailureRetained']==dict(run=52680135748,jobCount=0)and len(p['fixtures'])==42 and len(p['retained'])==824 and p['canonical']==C and p['acceptedMain']==B,'exact admitted old scope and three original whole failures')
    need(M((r/O/'old-source-pins.json').read_bytes())==h['oldSource']==M(direct(r,V3,'scripts/r98-scene-selection-old/source-pins.json')) and M((r/O/'old-recovery-pins.json').read_bytes())==h['oldRecoveryPins']==M(direct(r,V4,'scripts/r98-scene-selection-recovery/prior-pins.json')),'literal historical V3/V4 proof source')
    for group in ('fixtures','retained'):
        for n,v in p[group].items():
            need(v==M(direct(r,C,n))==M(direct(r,V3,n))==M(direct(r,V4,n))and(group=='fixtures'or v==M(direct(r,B,n))),'exact old original fixture/retained '+n)
    a=rd(r/'scripts/r98-corrected-root/old-scoped-admission.json');x=a['lanes']['assets']if 'lanes'in a else a['scopes']['assets']
    need(a['allIndependentScopedOldGatesAdmitted']and x['admitted']and x['recoveryNativeReceipt']==h['nativeIndependent']and x['recoveryNodeReceipt']==h['nodeIndependent']and {k:x['pureNodeSupplement'][k]for k in ('bytes','sha256')}==h['nodePureSupplement']and x['pureNodeSupplement']['fourTypedReceiptsAndNestedAggregate']and x['pureNodeSupplement']['independentPeer'],'root admitted exact scoped prior actual')
    return h,p,q
def guards(r):
    sys.path.insert(0,str(r/'scripts'))
    npm=runpy.run_path(str(r/'scripts/npm_consumer.py'),run_name='pure_r98_scene_observation')
    g=npm['scene_selection_guard']()
    need(M((r/W).read_bytes())==dict(bytes=22633,sha256='b733ef2a66e42ca1b3e7a552b00da8b5c982aeeb1fabc4d93a9fa84a8467a5a0'),'frozen guard unchanged')
    return g,npm['scene_selection_observation']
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
def raw_native_argv(q,core,desired,old=False):
    a=['cargo','test','--locked','--manifest-path','crates/tria/Cargo.toml'if core else'crates/tria-wasm/Cargo.toml']+([]if core else['--lib'])+['--no-default-features','--features','assets']+(['--release']if q=='release'else[])
    if core:a+=['--test','r98_gltf_scene_selection_tests'if desired else'r98_gltf_scene_selection_controls']
    if old and desired:return a+['--no-run','--message-format=json']
    if not core:a+=['models::r98_scene_selection_tests::'if desired else'models::r98_scene_selection_controls::']
    return a+['--','--nocapture','--test-threads=1']
def old_compile(r,g,raw,core):
    b,e,rc=raw;need(rc==101,'original actual missing API exit')
    file,expected=(g['CORE_FILE'],g['OLD_CORE'])if core else(g['RAW_FILE'],g['OLD_RAW']);source=direct(r,C,file);rows=[]
    for l in b.decode().splitlines():
        if not l.startswith('{'):continue
        j=load(l)
        if j.get('reason')!='compiler-message':continue
        m=j['message']
        if m.get('level')!='error':continue
        c=m.get('code');need(isinstance(c,dict)and c.get('code')in set(expected.values()),'only exact original coded diagnostics')
        spans=[p for p in m['spans']if p['is_primary']];need(len(spans)==1,'sole original primary');p=spans[0];path=p['file_name'].replace(chr(92),'/')
        need(path in (file,file.split('/',2)[2])or path.endswith('/'+file),'exact historical original source path')
        first,last=p['byte_start'],p['byte_end'];literal=source[first:last].decode();hit=[n for n in expected if literal==n or literal.endswith('::'+n)]
        need(len(hit)==1 and hit[0]in m['message']and expected[hit[0]]==c['code'],'exact old historical primary byte symbol')
        rows.append(dict(symbol=hit[0],code=c['code'],file=p['file_name'],byteStart=first,byteEnd=last,line=p['line_start'],column=p['column_start'],literal=literal,message=m['message']))
    need(len(rows)==len(expected)and {v['symbol']:v['code']for v in rows}==expected and b'test result:'not in b,'only exact historical missing APIs, no fake runtime')
    return dict(classification='confirmed_guarded_red',actualExit=rc,diagnostics=sorted(rows,key=lambda x:x['byteStart']))
def old_native(r,g,h,p,q,v3,v4):
    a=admitted(v3,q['originals']['native'],23);b=admitted(v4,h['v4']['native'],49)
    source3=dict(checkout=V3,checkoutTree=h['originalV3Tree'],**p)
    source4=dict(checkout=V4,checkoutTree=h['originalV4Tree'],original=V3,originalTree=h['originalV3Tree'],originalSource=source3,allScopedSourceLiteral=True)
    need(load(a['source-pin.json'])==source3 and load(b['source-pin.json'])==source4 and load(b['guard-projection.json'])==q['guardProjection']and not a['final-status.txt']and not b['final-status.txt'],'exact original direct scopes and final restoration')
    rec=load(b['native-join.json']);prior=load(b['prior-native-replay.json']);need(rec['allExact']and rec['originalWholeFailureRetained']and rec['originalDebugCoreReusedPurely']and rec['currentCommands']==6 and rec['originalAndCurrentNativeCommands']==8 and rec['sourceRestored']and prior['originalWholeFailureRetained']and prior['originalHealthyPureReplay']and prior['originalCompileReceiptLiteral']and prior['tamper']==q['partialActualExact']['native']['tamper'],'exact admitted split old current native')
    controls={}
    for core in (True,False):
        for profile in ('debug','release'):
            for desired in (True,False):
                n=(profile+'-core-'if core else 'assets-'+profile+'-raw-')+('compile'if desired else'healthy')
                f=a if core and profile=='debug'else b;argv=raw_native_argv(profile,core,desired,True);raw=cmd(f,n,argv,HOST)
                x=old_compile(r,g,raw,core)if desired else g['native'](raw[0].decode(),raw[1].decode(),raw[2],('core'if core else'raw')+'-healthy','old')
                if f is a:
                    need(x==prior['results'][n]==q['partialActualExact']['native']['results'][n],'exact old V3 debug pure replay and prior admission')
                    if desired:need(x==load(a[n+'.receipt.json']),'exact old original compile receipt')
                else:need(x==load(b[n+'.receipt.json'])==rec['results'][n],'exact V4 six old actual receipts')
                if not desired:controls[n]=x
    need(len(controls)==4,'all four prior native healthy exact')
    return controls
def old_official(r,g,q,prior,tar):
    f=admitted(prior,q['originals']['official'],18);x=q['originalOfficialAdmitted'];raw=cmd(f,'oracle',['node',HOST/'scripts/r98-scene-selection-official.mjs',TEMP/'r98-scene-official-three/package'],HOST)
    a=g['official'](raw[0].decode(),raw[1].decode(),raw[2]);need(a==load(f['oracle.receipt.json'])==x['officialJoin']['receipt']and load(f['official-join.json'])==x['officialJoin'],'original actual positive official preserved')
    b=tar.read_bytes();need(M(b)==x['tar'],'one exact shared actual source')
    with tarfile.open(tar,'r:gz')as z:
        need(len(z.getnames())==len(set(z.getnames())),'distinct literal official source tar')
        for n,v in x['officialJoin']['tar']['files'].items():
            t=z.getmember(n);need(t.isfile()and M(z.extractfile(t).read())==v,'same exact shared r188 source '+n)
    return dict(allExact=True,oldOfficialActual=x['actualOfficial'],sourceTar=M(b),sourceFiles=x['officialJoin']['tar']['files'],originalTwoPositive=a,noNewOfficialRuntime=True)
def toolspec(lane,r):
    if lane=='native':return [('rustc',['rustc','-vV'],b'rustc 1.101.0 ',False),('cargo',['cargo','--version'],b'cargo 1.101.0 ',False)]
    return [('node-version',['node','--version'],b'v24.22.3\n',True),('npm-version',['npm','--version'],b'11.19.1\n',True),('typescript-version',['node',r/'packages/tria-web/node_modules/typescript/bin/tsc','--version'],b'Version 6.0.2\n',True)]
def tools(r,o,lane,f):
    for n,argv,w,exact in toolspec(lane,r):
        b,e,c=cmd(f,n,argv,r)if f is not None else capture(o,n,argv,r);need(c==0 and not e and (b==w if exact else b.startswith(w)),'actual pinned tool '+n)
def native(r,o,h,p,q,g,sp,v3,v4,official,tar,f=None):
    old=old_native(r,g,h,p,q,v3,v4);off=old_official(r,g,q,official,tar)
    def put(n,v):
        if f is None:dump(o/n,v)
        else:need(load(f[n])==v,'exact archived '+n)
    put('old-native-healthy.json',old);put('old-official-join.json',off);tools(r,o,'native',f)
    expected={'source-pin.json','old-native-healthy.json','old-official-join.json','native-join.json','summary.json','manifest.json','source-after.json'}|set().union(*(names(n)for n,_,_,_ in toolspec('native',r)));rec={}
    for core in (True,False):
        for profile in ('debug','release'):
            for desired in (False,True):
                n=(profile+'-core-'if core else'assets-'+profile+'-raw-')+('desired'if desired else'healthy');argv=raw_native_argv(profile,core,desired)
                raw=cmd(f,n,argv,r)if f is not None else capture(o,n,argv,r);x=g['native'](raw[0].decode(),raw[1].decode(),raw[2],('core'if core else'raw')+('-desired'if desired else'-healthy'),'corrected')
                if not desired:need({k:x[k]for k in ('markers','raw')}=={k:old[n][k]for k in ('markers','raw')},'literal actual old retained healthy raw same profile')
                rec[n]=x;put(n+'.receipt.json',x);expected|=names(n)|{n+'.receipt.json'}
                need(not git(r,'status','--porcelain','--untracked-files=all'),'source unchanged every selector, no projection')
    for k in ('core','raw'):
        for desired in ('healthy','desired'):
            a=rec['debug-core-'+desired]if k=='core'else rec['assets-debug-raw-'+desired];b=rec['release-core-'+desired]if k=='core'else rec['assets-release-raw-'+desired]
            need(a==b,'exact same-lane current profile raw and markers')
    need(source(r,True)==sp,'complete unchanged normalized source');put('source-after.json',sp)
    v=dict(allExact=True,currentCommands=8,healthyTests=8,desiredTests=12,oldV3WholeFailureRetained=True,oldV4WholeFailureRetained=True,oldScopedActualSuccess=True,noOldRuntimeRepeated=True,noSourceProjection=True,allOldHealthyRawExact=True,oldOfficialActual=off,results=rec)
    put('native-join.json',v)
    if f is not None:need(set(f)==expected,'all current actual native members')
    return v
def old_node(r,g,h,p,q,v3,v4,setup):
    a=admitted(v3,q['originals']['node'],26);b=admitted(v4,h['v4']['node'],59);s=admitted(setup,q['originals']['setup'],21)
    source3=dict(checkout=V3,checkoutTree=h['originalV3Tree'],**p);source4=dict(checkout=V4,checkoutTree=h['originalV4Tree'],original=V3,originalTree=h['originalV3Tree'],originalSource=source3,allScopedSourceLiteral=True)
    need(load(a['source-pin.json'])==source3 and load(b['source-pin.json'])==source4 and load(b['guard-projection.json'])==q['guardProjection'],'exact V3+V4 historical source')
    prior=load(a['prior-package.json']);need(prior==load(b['prior-package.json'])==load(s['prior-fresh-verified.json'])and len(prior['priorPackageFiles'])==70 and load(a['installed-before.json'])==load(b['installed-before.json'])==load(b['installed-after.json'])==prior['priorPackageFiles']and load(s['setup-join.json'])['allExact'],'one exact historical previous actual package70/setup')
    source=g['web'](a['source.stdout'].decode(),a['source.stderr'].decode(),int(a['source.exit']),'old','tap');inst=g['web'](b['installed.stdout'].decode(),b['installed.stderr'].decode(),int(b['installed.exit']),'old','tap')
    j=load(b['node-join.json']);pr=load(b['prior-node-replay.json'])
    need(source==inst==pr['originalSourceReceipt']==load(b['installed.receipt.json'])==j['results']['installed']and source['markerRowsSha256']==q['partialActualExact']['node']['sourceMarkerRowsSha256'],'exact actual old source and targeted installed eight/three physical')
    rec={'installed':inst}
    for mode in ('Bundler','NodeNext'):
        for lane in ('source-type','installed-type'):
            n=lane+'-'+mode;x=g['types'](b[n+'.stdout'].decode(),b[n+'.stderr'].decode(),int(b[n+'.exit']),'old')
            # Preserve original V4 terminal failure and apply only its independently
            # admitted tuple/list JSON transport inverse to the actual two diagnostics.
            need(all(type(v)is tuple for v in x['diagnostics'])and len(x['diagnostics'])==2,'literal original typed tuple shape')
            y={**x,'diagnostics':[list(v)for v in x['diagnostics']]};inv={**y,'diagnostics':[tuple(v)for v in y['diagnostics']]}
            need(inv==x and y!=x and J(y)==J(x)==b[n+'.receipt.json']and y==j['results'][n],'exact original four actual strict transport')
            rec[n]=x
    a0={**j,'results':rec};need(a0!=j and J(a0)==b['node-join.json']and load(J(a0))==j and j['originalWholeFailureRetained']and j['originalSourceActualReusedPurely']and j['noSourceNodeRepeat']and j['currentInstalled8Actual']and j['allFourStrictMissingOnly']and j['installedBeforeAfterExact'],'literal original aggregate JSON transport only')
    return dict(allExact=True,originalV3=q['originals']['node']['artifact'],originalV4=h['v4']['node']['artifact'],originalSharedSetup=q['originals']['setup']['artifact'],nativeIndependent=h['nativeIndependent'],nodeIndependent=h['nodeIndependent'],pureSupplement=h['nodePureSupplement'],originalV3WholeFailureRetained=True,originalV4WholeFailureRetained=True,allFourStrictMissingOnly=True,oldPriorOriginal70Retained=True,oldSourceMarkerRowsSha256=source['markerRowsSha256'],originalRawSource=M(a['source.stdout']),originalRawSourceExit=M(a['source.exit']),originalRawInstalled=M(b['installed.stdout']),originalRawInstalledExit=M(b['installed.exit']),sourceAndInstalledOld8Exact=True,noOldRuntimeRepeated=True),a
def current_web(r,s,observe):
    for n in ('sdk','sdk-tee','npm-consumer','npm-consumer-tee','tsc','tsc-tee'):need((s/(n+'.exit')).read_bytes()==b'0\n','actual same current shared producer exit '+n)
    sdk=(s/'sdk.log').read_text();npm=(s/'npm-consumer.log').read_text();sl=sdk.splitlines()
    for k,v in (('tests',963),('suites',0),('pass',963),('fail',0),('cancelled',0),('skipped',0),('todo',0)):need([l for l in sl if l.startswith('ℹ '+k+' ')]==['ℹ '+k+' '+str(v)],'exact full current source count '+k)
    blocks=re.findall(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',npm);ours=[b for b in blocks if '# R98_SCENE_WEB 'in b];need(len(blocks)==78 and len(ours)==1,'one exact scene-selection canonical TAP block among78')
    block=ours[0];a=observe(sdk,'spec');b=observe(block,'tap');need(a==b,'all current eight logical and13 complete physical rows source/installed literal')
    rep=rd(s/'npm/web-package-report.json');w=rep['sceneSelectionWitness'];need(all(w[k]==v for k,v in a.items())and w['tests']==8 and w['literalReplacements']==6 and w['inverseExact']and w['sourceFixtureSha256']==H((r/'packages/tria-web/test'/F).read_bytes())=='2c61a46f2fd774cae61f62cfad29a6b1e0cb2846632686e1efdabde10ecc3bb0'and w['installedFixtureSha256']=='9aa290b3fe0e48abdfb5bca31fe4522b97da931b44cec9d28737bc5f96fc1570','actual canonical own exact witness')
    ts=(r/'packages/tria-web/test'/T).read_bytes();it=ts.replace(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"',1)
    need(ts.count(b'"../src/gpu.ts"')==1 and it.count(b'"@tria-rs/web/gpu"')==1 and it.replace(b'"@tria-rs/web/gpu"',b'"../src/gpu.ts"',1)==ts and w['sourceTypeFixtureSha256']==H(ts)and w['installedTypeFixtureSha256']==H(it)and w['typeLiteralReplacements']==1 and w['typeInverseExact']and w['types']==dict(fixtureSha256=H(it),resolutions=['Bundler','NodeNext']),'current exact canonical installed strict fixture route and two actual modes')
    rows={x['path']:dict(bytes=x['bytes'],sha256=x['sha256'])for x in rep['files']};pm={}
    with tarfile.open(s/'npm/tria-rs-web-1.0.0.tgz','r:gz')as z:
        for m in z:
            n=m.name.removeprefix('package/');need(m.isfile()and m.name.startswith('package/')and PurePosixPath(n).as_posix()==n and not PurePosixPath(n).is_absolute()and all(x not in ('','.','..')for x in n.split('/'))and n.casefold()not in {x.casefold()for x in pm},'safe distinct canonical member');raw=z.extractfile(m).read();need(M(raw)==rows[n]and raw==(r/'packages/tria-web'/n).read_bytes(),'actual canonical archive/working package exact '+n);pm[n]=M(raw)
    need(len(pm)==len(rows)==len(rep['files'])==70 and pm==rows,'actual all70 canonical members')
    return a,b,block.encode(),w
def producer(s):
    ns={'sourceSdkLog':'sdk.log','sourceSdkExit':'sdk.exit','installedNpmLog':'npm-consumer.log','installedNpmExit':'npm-consumer.exit','canonicalArchive':'npm/tria-rs-web-1.0.0.tgz','canonicalReport':'npm/web-package-report.json','sdkEmission':'sdk-emission.json'}
    return {k:M((s/n).read_bytes())for k,n in ns.items()}
def web(r,o,h,p,q,g,observe,sp,v3,v4,setup,s,work,f=None):
    old,a0=old_node(r,g,h,p,q,v3,v4,setup);return web_join(r,o,g,observe,sp,old,a0,s,work,f)
def web_join(r,o,g,observe,sp,old,a0,s,work,f=None):
    expected={'source-pin.json','old-node-origin.json','prior-old-source.stdout','prior-old-source.exit','source.receipt.json','installed.receipt.json','installed-canonical.stdout','scene-selection-join.json','summary.json','manifest.json','source-after.json'}|set().union(*(names(n)for n,_,_,_ in toolspec('web',r)))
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
    v=dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,sourceAndInstalledAllEightExact=True,oldScopedActualSuccess=True,oldV3WholeFailureRetained=True,oldV4WholeFailureRetained=True,oldPureTupleListSupplementAdmitted=True,allFourOldStrictMissingOnly=True,allFourCurrentStrictPassed=True,oldPriorOriginal70Retained=True,source=a,installed=b,currentCanonicalWitness=w,sourceStrictModes=modes,installedStrict=w['types'],oldNoBuildOrPack=True,noNewOwnerWebBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,noNewFocusedSourceRuntime=True,**producer(s));put('scene-selection-join.json',v)
    if f is not None:need(set(f)==expected,'exact complete current scene Web owner raw archive')
    return v
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify'));a.add_argument('--lane',choices=('native','web'),required=True)
    for n in ('repo','out','old-v3','old-v4','old-official','current-official','old-setup','suite','work'):a.add_argument('--'+n,type=Path,required=n in ('repo','out','old-v3','old-v4'))
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();sp=source(r,v.lane=='native');h,p,q=historical(r);g,observe=guards(r)
    cls=dict(classification='no_gap_observed',lane=v.lane,failedGuards=[]);scope='R98 current authored glTF scene selection '+v.lane
    def call(f=None):
        if v.lane=='native':return native(r,o,h,p,q,g,sp,v.old_v3.resolve(),v.old_v4.resolve(),v.old_official.resolve(),v.current_official.resolve(),f)
        return web(r,o,h,p,q,g,observe,sp,v.old_v3.resolve(),v.old_v4.resolve(),v.old_setup.resolve(),v.suite.resolve(),v.work.resolve(),f)
    if v.action=='verify':
        f=files(o);need(load(f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'})and load(f['summary.json'])==cls and load(f['source-pin.json'])==sp,'exact current manifested original observed scope');call(f);print(json.dumps(dict(allExact=True,lane=v.lane,rawMembers=len(f),manifest=M(f['manifest.json'])),sort_keys=True));return
    need(not o.exists()and (not o.is_relative_to(r)if v.lane=='native'else o.is_relative_to(v.suite.resolve())),'new isolated raw evidence');o.mkdir(parents=True);rc=1;summary=cls
    try:dump(o/'source-pin.json',sp);call();rc=0
    except Exception as e:summary=dict(classification='inconclusive',lane=v.lane,failedGuards=[str(e)],type=type(e).__name__)
    finally:dump(o/'summary.json',summary);dump(o/'manifest.json',dict(scope=scope,files={n:M(b)for n,b in files(o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
