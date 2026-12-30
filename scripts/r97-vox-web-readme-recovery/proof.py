#!/usr/bin/env python3
"""R97 targeted VOX README-only current package and missing source strict proof; no Web rebuild."""
import argparse,ast,hashlib,io,json,os,re,runpy,subprocess,tarfile
from pathlib import Path,PurePosixPath
O='scripts/r97-vox-web-readme-recovery';OR='scripts/r97-vox-import-corrected';G='scripts/verify-r97-vox-import.py';F='r97-vox-import.test.mjs';T='r97-vox-import.types.ts';README='packages/tria-web/README.md'
V1='e572a186d3a8c88f6d804f8b448c4b9e2800e6d5';V1T='35eb85b094e30f932aa916135ee92622cb93c264';N='f447f072e4205781967159376e2f8c1a2da1924d';NT='1a5bed471fcd28d43770f49044103bb993b0f2b7';EFFECTIVE='e4760976fdd1ffe126d759d6f55fd2e0c08f6777';ET='a818436f37d4db42755967e772f1793c11203c9d';PREFIX='dist/r97-combined-fresh-web/'
OLDREADME=dict(bytes=123643,sha256='3f2726b34700cd8124d3718384e5b7f505acb23f5ecb39bf2fbe91056d8e28c5');NEWREADME=dict(bytes=123915,sha256='eea82a68bee9cea754e0ac8cb1218660118c1c29e7a4d5f1d3738ed0f6cb7f03')
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));CJ=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate key '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def D(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def git(r,*x):return subprocess.check_output(['git','-C',str(r),*x],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def identity(r,c,t,parents):
    b=git(r,'cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines();need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode()and [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents,'exact Git identity '+c)
def safe(n):return not PurePosixPath(n).is_absolute()and not set(n.split('/'))&{'','.','..'}and '\\' not in n
def files(p):
    d={}
    for n in sorted(p.rglob('*')):
        need(not n.is_symlink(),'unsafe member '+str(n))
        if n.is_file():d[n.relative_to(p).as_posix()]=n.read_bytes()
    need(len(d)==len({n.casefold()for n in d})and all(safe(n)for n in d),'unique safe actual members');return d
def fmap(f):return {n:M(b)for n,b in f.items()}
def prior(r,expanded):
    rec=(r/O/'prior-web-v1-partial.json').read_bytes();need(M(rec)==dict(bytes=42341,sha256='6a662d8c0e731712f8595ab2a099e93b210296febff3dd080ba501f1fa108269'),'exact independently admitted partial receipt');q=L(rec)
    need(q['classification']=='PARTIAL_ONLY_original_whole_web_failed_readme'and q['provider']==dict(run=52657915662,job=162958748633,artifact=18201674030,conclusion='failure',archive=dict(bytes=7132736,sha256='884105666068e84ffdf84fb5de1b67dc1f348feb2f62ab8ca5994833f532256c'),log=dict(bytes=6556686,sha256='dcb4aa79f8d936b476a45650ff5eec390a58c5d57168a28d25c429def251aee9')),'exact original failed whole provider')
    f=files(expanded);need(len(f)==56 and fmap(f)==q['archive']['allRawMembers'],'all56 literal original archive raw members, no new prior runtime');get=lambda n:f[PREFIX+n]
    old=L(get('vox-import/prior-join.json'));pin=L(get('vox-import/source-pin.json'));summ=L(get('vox-import/summary.json'));manifest=L(get('vox-import/manifest.json'))
    oldf={n.removeprefix(PREFIX+'vox-import/'):b for n,b in f.items()if n.startswith(PREFIX+'vox-import/')};need(set(oldf)=={'prior-join.json','source-pin.json','summary.json','manifest.json'} and manifest==dict(scope='R97 corrected bounded VOX web',files={n:M(b)for n,b in oldf.items()if n!='manifest.json'})and summ==q['archive']['ownerSummary']==dict(classification='inconclusive',failedGuards=['current shared actual source and installed producer both success'],lane='web',type='ValueError'),'exact original owner partial failure and archived missing joins')
    need(pin==dict(checkout=V1,checkoutTree=V1T,**L((r/OR/'source-pins.json').read_bytes()))and M(get('vox-import/source-pin.json'))==q['source']['sourcePin'],'exact original owner source pin')
    need(old['allExact']and old['originalV1FailureRetained']and old['targetedV2ActualSuccess']and old['oldActualSourceInstalledEightLiteral']and old['oldFourStrictMissingOnly']and not old['oldSourceRerun']and H(CJ(old['oldMarkers']))==old['oldMarkerSha256']==q['prior']['priorMarkerSHA']=='ca06e5de161ee314356eef4ad17f683bbc5ff0c0369b609fbb06e0c676994d6a'and M(get('vox-import/prior-join.json'))==q['prior']['priorJoin'],'exact old source/targeted/shared prior hard from original archived actual and independent seal')
    # Required prior historical artifacts independent receipts still literal; no duplicate prior download in recovery.
    p=runpy.run_path(str(r/OR/'proof.py'),run_name='r97_vox_immutable_prior');oldraw,oldtarget=p['old_receipts'](r);oldn=oldraw['lanes']['node']
    need(old['oldV1Node']==oldn['archive']==q['prior']['priorV1']and old['oldTargetedNode']==oldtarget['archive']==q['prior']['priorTargeted']and old['oldSharedSetup']==oldn['actual']['sharedSetup']['archive']==q['prior']['priorSetup']and old['oldTargetedJoin']==oldtarget['hard']['join']and old['oldV1Members']==26 and old['oldTargetedMembers']==63 and old['oldSetupMembers']==21,'exact separately admitted historical originals')
    return q,f,old,pin

def source(r,pin):
    head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(head==os.environ['GITHUB_SHA'],'exact current helper HEAD');identity(r,V1,V1T,[N]);identity(r,EFFECTIVE,ET,[N]);identity(r,head,tree,[V1,EFFECTIVE]);identity(r,N,NT,[pin['preformat']]);need(git(r,'diff','--name-status','--no-renames',N,EFFECTIVE)==b'M\t'+README.encode()+b'\n','sole README-only effective child')
    need(M(direct(r,N,README))==OLDREADME and M(direct(r,EFFECTIVE,README))==NEWREADME and M((r/README).read_bytes())==NEWREADME,'exact README-only correction')
    root='scripts/r97-web-readme-recovery/verify.sh';need(H((r/root).read_bytes())=='1c520f3efc879e0f8b5321593733eaef2a8dc20771016c7a9d5b8c8c806a46e1','exact root recovery wrapper')
    need(len(pin['current'])==529 and len(pin['canonical'])==526 and len(pin['generatedPaths'])==10,'exact retained source count')
    for n,x in pin['current'].items():
        b=direct(r,N,n);need(M(b)==x,'literal original normalized '+n)
        want=direct(r,EFFECTIVE,n);need(want==b if n!=README else M(want)==NEWREADME,'only README differs from original normalized '+n)
        need((r/n).read_bytes()==want==direct(r,head,n),'literal current focused source '+n)
    for n,x in pin['canonical'].items():need(M(direct(r,pin['canonicalCommit'],n))==x,'literal original frozen canonical '+n)
    for n,x in pin['formatterRoot'].items():need(M((r/n).read_bytes())==x and (r/n).read_bytes()==direct(r,V1,n)==direct(r,head,n),'literal original root evidence '+n)
    for n in (G,'scripts/r97-vox-import-expected.json','scripts/r97-vox-import-oracle.py','scripts/r97-vox-import-official.mjs','packages/tria-web/test/'+F,'packages/tria-web/test/'+T):need((r/n).read_bytes()==direct(r,pin['canonicalCommit'],n),'literal unchanged frozen fixture '+n)
    changed=git(r,'diff','--name-only','HEAD').decode().splitlines();need(set(changed)==set(pin['generatedPaths'])and not git(r,'ls-files','--others','--exclude-standard'),'only actual hydrated ten prior generated paths, no new product change')
    return dict(helper=head,tree=tree,effective=EFFECTIVE,effectiveTree=ET,original=V1,originalTree=V1T,normalized=N,normalizedTree=NT,focusedCurrent=529,frozenCanonical=526,originalPin=M((r/OR/'source-pins.json').read_bytes()),readmeBefore=OLDREADME,readmeAfter=NEWREADME)

def project(r):
    q=r/'scripts/npm_consumer.py';need(q.read_bytes()==direct(r,V1,'scripts/npm_consumer.py'),'literal original permanent transport source');defs=[x for x in ast.parse(q.read_text()).body if isinstance(x,ast.FunctionDef)and x.name=='project_vox_marker_transport'];need(len(defs)==1,'exact single pure projection');ns=dict(hashlib=hashlib,json=json,re=re);exec(compile(ast.Module(body=defs,type_ignores=[]),str(q),'exec'),ns);return ns['project_vox_marker_transport']
def original_scope(r,q,f,old):
    get=lambda n:f[PREFIX+n];s=get('sdk.log').decode();i=get('npm-consumer.log').decode();g=runpy.run_path(str(r/G),run_name='r97_vox_frozen_recovery_guard');names=[a+': R97 '+b for a in g['ENTRIES']for b in g['TITLES']]
    need(get('sdk.exit')==b'1\n'and get('npm-consumer.exit')==b'0\n','immutable original whole source fail / canonical success')
    for k,v in (('tests',947),('suites',0),('pass',946),('fail',1),('cancelled',0),('skipped',0),('todo',0)):need([n for n in s.splitlines()if n.startswith('ℹ '+k+' ')]==[f'ℹ {k} {v}'],'literal original whole source outcomes')
    body,tail=s.split('✖ failing tests:\n',1);passes=re.findall(r'(?m)^\s*✔ (.+?) \([0-9.eE+-]+ms\)$',body);failures=re.findall(r'(?m)^\s*✖ (.+?) \([0-9.eE+-]+ms\)$',body)
    need(len(passes)==946 and H(CJ(passes))==q['actual']['wholeSource']['allPassingNameDigest']and failures==['every TypeScript block of the README compiles']and [n for n in passes if n in names]==names,'all actual original passing names including eight VOX and sole README failure')
    need(re.findall(r'block40\.ts\((\d+),(\d+)\): error (TS\d+): ([^\\]+)\\n',tail)==[tuple(x)for x in q['actual']['wholeSource']['failureOnlyExactReadmeDiagnostics']]*2,'exact original failure literal diagnostics')
    prov=project(r);sp,ph,sm=prov(s,'spec');taps=re.findall(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',i);counts=[int(re.findall(r'(?m)^# tests (\d+)$',t)[0])for t in taps];need(len(taps)==76 and sum(counts)==579 and counts[-2:]==[8,8]and [t for t in taps if 'R97_VOX_WEB'in t]==[taps[-1]],'exact actual previous installed579/76 and own eight')
    ip,ih,im=prov(taps[-1],'tap');rows=g['web_logical_markers'](sp,'spec');b=g['web'](ip,'',0,'corrected','tap');need(sm==q['actual']['ownSource']['transport']and im==q['actual']['ownInstalled']['transport']and ph==ih and rows==b['markers']and len(ph)==52 and H(CJ(rows))==q['actual']['markerRowsSHA']and sm['rawMarkerSha256']==im['rawMarkerSha256']==q['actual']['rawMarkerSHA'],'literal original scoped positive physical/logical source and genuine installed guard; original source whole exit remains 1')
    report=L(get('npm/web-package-report.json'));w=report['voxImportWitness'];need(w['markers']==rows and w['types']==q['actual']['ownInstalledStrict']and w['rawMarkerSha256']==sm['rawMarkerSha256'],'actual prior canonical own witness and installed strict modes')
    oldproj=[]
    for row in [v for v in rows if v['case']=='healthy']:
        oldproj.append(row)
        for case in ('owned','caps','denials'):oldproj.append(dict(entry=row['entry'],control=row['control'],case=case+'-absent',types=['undefined','undefined'],errorClass='TypeError',unchanged=True))
    need(oldproj==old['oldMarkers'],'literal old controls retained in original actual current scope')
    return g,prov,rows,ph,sm,w

def tar_members(b):
    f={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
        for m in t:
            n=m.name.removeprefix('package/');need(m.isfile()and m.name.startswith('package/')and safe(n)and n not in f,'safe unique ordinary package');d=t.extractfile(m).read();need(len(d)==m.size,'exact regular file extent');f[n]=d
    need(len(f)==70==len({n.casefold()for n in f}),'exact canonical70 package');return f

def package(r,e,consumer,q,f,pin):
    old=tar_members(f[PREFIX+'npm/tria-rs-web-1.0.0.tgz']);b=(e/'npm/tria-rs-web-1.0.0.tgz').read_bytes();cur=tar_members(b);m=fmap(cur);orig=fmap(old);changed=sorted(n for n in m if m[n]!=orig[n]);need(set(m)==set(orig)and changed==['README.md']and orig==q['canonical']['members']and M(old['README.md'])==OLDREADME and M(cur['README.md'])==NEWREADME and cur['README.md']==(r/README).read_bytes(),'exact new corrected package 69 old literal + new README only')
    actual=(e/'package-recovery.json').read_bytes();p=L(actual);gen={n:f[n]for n in q['canonical']['all10Generated']};need(p==dict(allExact=True,scope='R97 README-only exact repackage and isolated install',source={k:pin[k]for k in ('helper','tree','effective','effectiveTree')},priorArchive=q['canonical']['archive'],priorReport=q['canonical']['report'],archive=M(b),priorMembers=orig,currentMembers=m,changedMembers=['README.md'],readmeBefore=OLDREADME,readmeAfter=NEWREADME,installedBefore=m,installedInventorySha256=p['installedInventorySha256'],generated=fmap(gen),emission=q['canonical']['emission'],noNewWasmBuild=True,noNewTypeScriptEmission=True,actualSinglePack=True,actualSingleOfflineInstall=True,preservedPriorInstalled579Actual=True),'literal one shared package recovery receipt')
    need(p['installedInventorySha256']==H(CJ([[n,d['sha256']]for n,d in sorted(m.items())])),'exact current installed inventory digest')
    for n,data in gen.items():need((r/n).read_bytes()==data and M(data)==q['canonical']['all10Generated'][n],'exact prior actual generated bytes '+n)
    for n,data in cur.items():
        if n.startswith('dist/'):need((r/'packages/tria-web'/n).read_bytes()==data,'literal prior actual hydrated emission '+n)
    need(files(consumer/'node_modules/@tria-rs/web')==cur,'exact current shared installed package after/before owner')
    return p,M(actual),m

def fixture(r):
    orig=(r/'packages/tria-web/test'/F).read_bytes();repl=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),(b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),(b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'))
    b=orig
    for a,c in repl:need(b.count(a)==1 and c not in b,'literal six fixture routes');b=b.replace(a,c,1)
    inv=b
    for a,c in reversed(repl):need(inv.count(c)==1,'literal replacement inverse');inv=inv.replace(c,a,1)
    need(inv==orig and H(orig)=='e614fed65864730409c2afcf985822eb8b306f90c1ca04dcd4a3c67a9e9dff8b'and H(b)=='4a9f85afe1275e7a5e99e5426d6074f7b62ce00804d69a29cf7d8b3052396268','literal exact canonical focused installed fixture')
    return b,dict(source=M(orig),installed=M(b),literalReplacements=6,inverseExact=True)

def observe(r,e,o,expanded,consumer,compiler,f=None):
    q,orig,old,op=prior(r,expanded);pin=source(r,op);g,prov,rows,physical,sm,w=original_scope(r,q,orig,old);pkg,packagepin,m=package(r,e,consumer,q,orig,pin);fx,adapt=fixture(r)
    expected={'source-pin.json','manifest.json','summary.json','vox-import-join.json','fixture-adaptation.json','installed-before.json','installed-after.json','installed-projected.stdout','installed-projection.json','installed.receipt.json'}
    def put(n,v):
        if f is None:D(o/n,v)
        else:need(L(f[n])==v,'exact actual receipt '+n)
    def putraw(n,v):
        if f is None:(o/n).write_bytes(v)
        else:need(f[n]==v,'exact actual projected raw '+n)
    def cap(n,argv,cwd):
        argv=list(map(str,argv));expected.update(n+x for x in ('.stdout','.stderr','.exit','.command.json'))
        if f is None:
            v=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);b,e,c=v.stdout,v.stderr,v.returncode
            for s,data in (('.stdout',b),('.stderr',e),('.exit',(str(c)+'\n').encode())):(o/(n+s)).write_bytes(data)
            put(n+'.command.json',dict(argv=argv,cwd=str(cwd),exit=c))
        else:
            b,e,c=f[n+'.stdout'],f[n+'.stderr'],int(f[n+'.exit']);need(f[n+'.exit']==(str(c)+'\n').encode(),'exact original command exit');put(n+'.command.json',dict(argv=argv,cwd=str(cwd),exit=c))
        return b,e,c
    put('source-pin.json',pin);put('fixture-adaptation.json',adapt);put('installed-before.json',m)
    if f is None:need(not (consumer/F).exists(),'new isolated own adapted consumer fixture');(consumer/F).write_bytes(fx)
    need((consumer/F).read_bytes()==fx,'exact focused installed fixture on new package')
    b,err,rc=cap('installed',['node','--test','--test-reporter=tap',F],consumer);need(rc==0 and not err,'actual current new installed8 success')
    ip,ih,im=prov(b.decode(),'tap');a=g['web'](ip,'',rc,'corrected','tap');need(a['markers']==rows and ih==physical and len(ih)==52 and im['rawMarkerSha256']==sm['rawMarkerSha256'],'actual current installed all52 raw/all8 logical match original current source and original installed literal')
    putraw('installed-projected.stdout',ip.encode());put('installed-projection.json',im);put('installed.receipt.json',a)
    bb,ee,cc=cap('typescript-version',['node',compiler,'--version'],r);need((bb,ee,cc)==(b'Version 6.0.2\n',b'',0),'already shared one locked compiler version')
    stage=Path(os.environ['RUNNER_TEMP'])/'r97-vox-recovery-source-types';typ=r/'packages/tria-web/test'/T
    if f is None:need(not stage.exists(),'new focused source config stage');stage.mkdir()
    results={}
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        n='source-type-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[],paths={'@tria-rs/web':[str(r/'packages/tria-web/src/index.ts')],'@tria-rs/web/gpu':[str(r/'packages/tria-web/src/gpu.ts')]}),files=[str(typ)])
        expected.update({n+'.json',n+'.receipt.json'});put(n+'.json',cfg)
        if f is None:D(stage/(n+'.json'),cfg)
        need(L((stage/(n+'.json')).read_bytes())==cfg,'exact focused source config')
        bb,ee,cc=cap(n,['node',compiler,'--project',stage/(n+'.json'),'--pretty','false'],stage);v=g['types'](bb.decode(),ee.decode(),cc,'corrected');put(n+'.receipt.json',v);results[mode]=v
    need(package(r,e,consumer,q,orig,pin)==(pkg,packagepin,m)and source(r,op)==pin,'exact current package and source after actual owner');put('installed-after.json',m)
    get=lambda n:orig[PREFIX+n]
    j=dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,markers=rows,markerRowsSha256=H(CJ(rows)),physicalMarkerRows=52,sourceRawMarkerSha256=sm['rawMarkerSha256'],installedRawMarkerSha256=im['rawMarkerSha256'],sourceProjection=sm,installedProjection=im,allFourStrictPassed=True,sourceStrictModes=['Bundler','NodeNext'],sourceStrict=results,installedStrict=w['types'],archive=pkg['archive'],originalArchive=q['canonical']['archive'],originalReport=q['canonical']['report'],packageRecovery=packagepin,sdkEmission=M(get('sdk-emission.json')),sdkLog=M(get('sdk.log')),sdkExit=M(get('sdk.exit')),installedLog=M(b),installedExit=M(b'0\n'),sourceFixture=adapt['source'],typeFixture=M(typ.read_bytes()),originalV1FailureRetained=True,targetedV2ActualSuccess=True,priorOld=old,noNewOwnerWebBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,originalWholeWebV1FailureRetained=True,sourceActualRunV1=True,sourceActualWholeExit=1,sourceActualWholePassed=946,sourceActualWholeFailed=1,noNewOwnerSourceRuntime=True,currentReadmeRecovery=True,originalInstalledStrictCarriedExact=True,noNewInstalledStrictRuntime=True,actualCurrentInstalled8=True,originalCanonical579Retained=True)
    put('vox-import-join.json',j)
    if f is not None:need(set(f)==expected,'exact complete current recovery owner raw member inventory')
    return j

def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify'))
    for n in ('repo','evidence','out','prior','consumer','compiler'):a.add_argument('--'+n,type=Path,required=True)
    v=a.parse_args();r,e,o,priorpath,consumer,compiler=(getattr(v,k).resolve()for k in ('repo','evidence','out','prior','consumer','compiler'));scope='R97 targeted VOX README-only recovery: prior current source archived, current installed8 and missing focused source strict';good=dict(classification='no_gap_observed_scoped_recovery',lane='vox-web-recovery',failedGuards=[])
    if v.action=='verify':
        f=files(o);need(L(f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'})and L(f['summary.json'])==good,'actual current hard successful scoped recovery');observe(r,e,o,priorpath,consumer,compiler,f);print(json.dumps(dict(allExact=True,lane='vox-web-recovery',members=len(f),manifest=M(f['manifest.json']),summary=M(f['summary.json'])),sort_keys=True));return
    need(not o.exists(),'new isolated current owner evidence');o.mkdir(parents=True);summary=good;rc=1
    try:observe(r,e,o,priorpath,consumer,compiler);rc=0
    except Exception as ex:summary=dict(classification='inconclusive',lane='vox-web-recovery',failedGuards=[str(ex)],type=type(ex).__name__)
    finally:D(o/'summary.json',summary);D(o/'manifest.json',dict(scope=scope,files=fmap(files(o))))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
