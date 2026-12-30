#!/usr/bin/env python3
"""R97 VOX old continuation: immutable source V1, only installed old + four type modes."""
import argparse,hashlib,json,os,re,runpy,shutil,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
V1='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc'
VT='f833a50fee93eec2bcf4474f76c8895723b43ff9'
C='88ace41b801359808e66e1edaa4e25cb85cf5848';CT='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
A='a6b6d623b1d6700176c7f730949b08021e738544';AT='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
AP=['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2']
O='scripts/r97-vox-import-old';SDK='scripts/r97-sdk-part-batch-old';NEW='scripts/r97-vox-old-node-supplement'
HOST=Path('/home/runner/work/tria-rs/tria-rs');TEMP=Path('/home/runner/work/_temp')
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(x):
        d={}
        for k,v in x:need(k not in d,'duplicate key '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def D(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def CJSON(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def identity(r,c,t,parents):
    b=git(r,'cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode()and [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents,'exact literal commit/tree/parents '+c)
def files(p):
    out={}
    for x in sorted(p.rglob('*')):
        need(not x.is_symlink(),'unsafe archive path')
        if x.is_file():out[x.relative_to(p).as_posix()]=x.read_bytes()
    need(len(out)==len({n.casefold()for n in out}),'distinct casefold raw paths')
    return out
def map_raw(f):return {n:M(b)for n,b in f.items()}
def isolated(r,p):
    need(not p.exists()and not p.is_relative_to(r),'new isolated evidence '+str(p));p.mkdir(parents=True)
def original_receipt():
    b=(HERE/'prior-v1-pins.json').read_bytes();need(M(b)==dict(bytes=38618,sha256='2487d48932a22debdd71a640de771393ae202154c1a0afe92bcd88e2d005718a'),'exact independently admitted original scoped receipt')
    q=L(b);need(q['helper']==V1 and q['helperTree']==VT and q['canonical']==C and q['canonicalTree']==CT and q['priorMain']==A and q['retained']==511 and q['fixtures']==15 and q['localNewRuntime']is q['localNewProvider']is False,'exact original source and independent scope')
    nn=q['lanes']['node'];need(nn['run']==52651776346 and nn['job']==162938523789 and nn['artifact']==18199781337 and nn['wholeSuccess']is nn['mandatoryHardSuccess']is False and q['lanes']['native']['mandatoryHardSuccess']is q['lanes']['official']['mandatoryHardSuccess']is True,'exact original failures and admitted native/official retained')
    need(nn['actual']['sourceFrozenGuardPurePassed'] and nn['actual']['inverseRawExact']and nn['actual']['sourceActualExit']==1 and nn['actual']['sourceHealthy']==2 and nn['actual']['sourceIntendedMissing']==6 and nn['actual']['installedNodeActual']is False and nn['actual']['strictModesActual']==0,'exact original actual scope not completed')
    return q
def source(r,allow_v1_audit=False):
    head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    identity(r,A,AT,AP);identity(r,C,CT,[A]);identity(r,V1,VT,[C])
    if allow_v1_audit:need(head==V1 and tree==VT,'exact original source pure preflight only')
    else:
        need(head==os.environ['GITHUB_SHA'],'exact new root-provided helper HEAD')
        identity(r,head,tree,[V1])
    need(not git(r,'status','--porcelain','--untracked-files=all'),'clean tracked source')
    def literal(n,c=V1):
        b=(r/n).read_bytes();need(b==direct(r,c,n)==direct(r,head,n),'literal original helper/source '+n);return b
    original_proof=literal(O+'/proof.py');need(M(original_proof)==dict(bytes=20955,sha256='89d54d00d04fb57e17a048b37caf3d05adb26db1d0cb94162b48373dcf94b699'),'exact published old owner proof')
    old=literal(O+'/source-pins.json');need(M(old)==dict(bytes=88508,sha256='def4cc96d1787822895d2b6c9aabddbd524a6588302998be8690d9b4aced350f'),'exact published original source pins')
    pin=L(old);need(pin['canonical']==C and pin['canonicalTree']==CT and pin['acceptedMain']==A and pin['acceptedMainTree']==AT and len(pin['retained'])==511 and len(pin['fixtures'])==15,'exact original focused source counts')
    for n,v in pin['fixtures'].items():
        b=literal(n,C);need(M(b)==v,'exact all frozen fixture bytes '+n)
    for n,v in pin['retained'].items():
        b=literal(n,A);need(M(b)==v,'all retained source exact '+n)
    for n,v in ((SDK+'/verify_prior_fresh.py',pin['priorVerifier']),(SDK+'/prior-r96-main-sdk-independent.json',pin['acceptedMainSdkIndependent']),('scripts/r97-old-root/main-independent-ledger.json',pin['acceptedMainActualQuality'])):
        need(M(literal(n))==v,'literal original prior source pins '+n)
    return dict(checkout=head,checkoutTree=tree,originalV1=V1,originalV1Tree=VT,canonical=C,canonicalTree=CT,acceptedMain=A,acceptedMainTree=AT,originalSource=dict(checkout=V1,checkoutTree=VT,**pin),allFocusedLiteral=True,originalProof=M(original_proof),originalSourcePins=M(old))
def historical(f,n,argv,cwd):
    b,e,c=f[n+'.stdout'],f[n+'.stderr'],int(f[n+'.exit'])
    need(f[n+'.exit']==(str(c)+'\n').encode()and L(f[n+'.command.json'])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=c),'exact original command and exit '+n)
    return b,e,c
def prior_source_projection(raw,g,q):
    need(M(raw)==q['sourceRaw'],'exact V1 actual raw Source stdout')
    try:g['web'](raw.decode(),'',1,'old')
    except json.JSONDecodeError as ex:need(str(ex)=='Unterminated string starting at: line 1 column 64 (char 63)','exact reproduced original frozen parser rejection')
    else:raise ValueError('original V1 rejection absent')
    joins=q['fourLiteralTransportJoins'];need([x['index']for x in joins]==[7,20,24,27],'exact four historically observed fragment positions')
    lines=raw.splitlines(keepends=True);out=[];inverse=[];i=0;by={x['index']:x for x in joins}
    while i<len(lines):
        l=lines[i]
        if i not in by:out.append(l);inverse.append(l);i+=1;continue
        x=by[i];n=lines[i+1]
        need(M(l)==x['prefix']and M(n)==x['continuation'] and l.startswith(b'# R97_VOX_WEB_PART ') and n.startswith(b'# ') and l.endswith(b'\n')and n.endswith(b'\n'),'exact original two raw fragments')
        try:L(l[len(b'# R97_VOX_WEB_PART '):-1])
        except json.JSONDecodeError:pass
        else:raise ValueError('complete original row may not be joined')
        p=l[:-1]+n[2:];d=L(p[len(b'# R97_VOX_WEB_PART '):])
        need(M(p)==x['joined'] and (d['entry'],d['tag'],d['case'])==(x['entry'],x['tag'],'healthy') and len(p)<60002,'exact completed original logical row')
        inverse.extend((p[:len(l)-1]+b'\n',b'# '+p[len(l)-1:]));out.append(p);i+=2
    b=b''.join(out)
    need(b''.join(inverse)==raw and M(b)==q['pureProjection'],'literal four-join reversible old source projection')
    receipt=g['web'](b.decode(),'',1,'old')
    need(receipt['passed']==2 and receipt['failed']==6 and H(CJSON(receipt['markers']))==q['markerDigest'],'all eight frozen old source logical assertions')
    template=b.splitlines(keepends=True)
    need(template[0]==b'TAP version 13\n' and len(template)>=32 and all(x.startswith((b'# R97_VOX_WEB_PART ',b'# R97_VOX_WEB ')) for x in template[1:31]) and template[31].startswith(b'# Subtest: '),'exact original thirty marker rows and reporter prefix')
    return b,receipt,template[1:31]
def installed_projection(raw,template,g):
    # Every fragment must be a literal prefix of the one admitted source row.
    # Complete rows cannot absorb another row. No wildcard string reconstruction,
    # no changes outside the exact 30 marker lines, and inverse reconstructs raw bytes.
    need(len(raw)<1024*1024 and len(template)==30,'bounded old installed reporter extent')
    lines=raw.splitlines(keepends=True)
    need(lines and lines[0]==b'TAP version 13\n','exact actual TAP start')
    out=[lines[0]];inverse=[lines[0]];i=1;joins=[]
    for want in template:
        root=b'# R97_VOX_WEB_PART 'if want.startswith(b'# R97_VOX_WEB_PART ')else b'# R97_VOX_WEB '
        need(want.startswith(root) and want.endswith(b'\n')and len(want)<60002,'exact bounded immutable template')
        obj=L(want[len(root):-1]);body=want[2:-1];pos=0;fragments=[]
        while pos<len(body):
            need(i<len(lines) and len(fragments)<128,'bounded complete reporter fragmentation')
            line=lines[i];need(line.startswith(b'# ')and line.endswith(b'\n') and len(line)>3,'exact single nonempty adjacent comment fragment')
            if not fragments:need(line.startswith(root),'complete intended marker prefix before JSON')
            else:need(not line.startswith((b'# R97_VOX_WEB',b'# Subtest:',b'# tests ',b'# fail ',b'# pass ')),'no other marker or TAP protocol continuation')
            frag=line[2:-1];need(body[pos:].startswith(frag),'exact next literal admitted source marker bytes')
            start=pos;pos+=len(frag);i+=1;fragments.append(dict(start=start,end=pos,raw=M(line)))
            if pos<len(body):
                try:L(body[len(root)-2:pos])
                except json.JSONDecodeError:pass
                else:raise ValueError('cannot join after complete JSON')
            inverse.append(b'# '+body[start:pos]+b'\n')
        need(pos==len(body),'no extra actual transport bytes');out.append(want)
        if len(fragments)>1:joins.append(dict(entry=obj['entry'],case=obj['case'],tag=obj.get('tag'),joined=M(want),fragments=fragments))
    tail=lines[i:];need(tail and tail[0].startswith(b'# Subtest: '),'exact suffix begins after thirty markers')
    for line in tail:
        if line.startswith(b'# '):need(re.match(rb'# (?:Subtest: |tests |suites |pass |fail |cancelled |skipped |todo |duration_ms )',line) is not None,'no extra marker or continuation in unchanged TAP suffix')
    out.extend(tail);inverse.extend(tail);p=b''.join(out)
    need(b''.join(inverse)==raw,'exact inverse whole installed actual raw stream')
    receipt=g['web'](p.decode(),'',1,'old')
    return p,receipt,dict(original=M(raw),projection=M(p),inverseExact=True,transportOnly=True,fragments=joins,immutableSourceTemplateRows=30,sourceTemplateSha256=H(b''.join(template)))
def prior_inputs(r,prior,v1node,v1setup,src):
    rec=original_receipt();n=rec['lanes']['node'];q=n['actual'];f=files(v1node);ss=files(v1setup)
    need(len(f)==26 and map_raw(f)==n['members'] and L(f['manifest.json'])==dict(scope='R97 actual bounded single-model VOX old node',files={k:M(b)for k,b in f.items()if k!='manifest.json'}) and L(f['summary.json'])==n['summary'] and L(f['source-pin.json'])==src['originalSource'],'all26 exact immutable V1 partial, original inconclusive and source')
    need(len(ss)==21 and map_raw(ss)==q['sharedSetup']['members'] and L(ss['manifest.json'])['files']=={k:M(b)for k,b in ss.items()if k!='manifest.json'}and L(ss['summary.json'])==dict(classification='no_gap_observed',lane='setup',failedGuards=[]),'all21 exact actual V1 shared setup')
    vv=runpy.run_path(str(r/SDK/'verify_prior_fresh.py'),run_name='r97_vox_original_prior')['verify'](r,prior)
    need(L(f['prior-package.json'])==L(ss['prior-fresh-verified.json'])==vv and L(ss['setup-join.json'])==dict(allExact=True,prior=vv,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False),'same exact prior Web109 and package70 and actual old setup')
    need(vv['allExact'] and vv['priorRawMembers']==109 and len(vv['priorPackageFiles'])==70 and L(f['installed-before.json'])==vv['priorPackageFiles'] and not vv['newWebBuild']and not vv['newPack'],'prior V1 installation actual accepted before source only')
    base=runpy.run_path(str(r/O/'proof.py'),run_name='r97_vox_original_proof');g=base['guard'](r)
    fixture=r/'packages/tria-web/test'/base['F'];typ=r/'packages/tria-web/test'/base['T'];b=fixture.read_bytes();inst=b.decode()
    for a,v in base['ROUTES']:need(inst.count(a)==1,'one source route');inst=inst.replace(a,v)
    inverse=inst
    for a,v in reversed(base['ROUTES']):need(inverse.count(v)==1,'one installed route');inverse=inverse.replace(v,a)
    adapt=dict(source=M(b),installed=M(inst.encode()),literalReplacements=6,inverseExact=True,typeFixture=M(typ.read_bytes()))
    need(inverse.encode()==b and L(f['fixture-adaptation.json'])==adapt,'exact original fixture six route inverse')
    for name,argv,cwd,v in (
        ('node-version',['node','--version'],HOST,b'v24.22.3\n'),('npm-version',['npm','--version'],HOST,b'11.19.1\n'),
        ('typescript-version',['node',TEMP/'r97-old-ts/node_modules/typescript/bin/tsc','--version'],HOST,b'Version 6.0.2\n')):
        need(historical(f,name,argv,cwd)==(v,b'',0),'actual original pinned tool '+name)
    _,err,rc=historical(f,'install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--package-lock=false',TEMP/'r97-prior-web-original/dist/r96-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz'],TEMP/'r97-vox-import-installed/consumer')
    need(not err and rc==0,'original actual install only before partial')
    raw,err,rc=historical(f,'source',['node','--test','--test-reporter=tap',HOST/'packages/tria-web/test'/base['F']],HOST)
    need(not err and rc==1,'original genuine old source result')
    projected,receipt,template=prior_source_projection(raw,g,q)
    need(not any(k.startswith(('installed.','source-type-','installed-type-'))for k in f),'never pretend absent original installed and TS actual outputs')
    origin=dict(originalWholeFailureRetained=True,originalObserverFailureRetained=True,originalMandatoryHardFailureRetained=True,originalArchive=n['archive'],originalArtifact=n['artifact'],originalJob=n['job'],originalRun=n['run'],originalMembers=26,originalSummary=n['summary'],originalSourceRaw=M(raw),sourceV1PureProjection=M(projected),sourceV1FrozenGuardReplayed=True,originalSourceRerun=False,originalInstalledExecuted=False,originalStrictExecuted=0,sourceRows=H(CJSON(receipt['markers'])),originalFourJoins=q['fourLiteralTransportJoins'],sourceInverseExact=True,oldSharedSetupExact=True,oldSetupArchive=q['sharedSetup']['archive'],oldSetupArtifact=q['sharedSetup']['artifact'],oldSetupMembers=21,priorAcceptedMainPackageExact=True,priorActualWebMembers=109,priorCanonicalPackageMembers=70)
    return vv,base,g,adapt,inst.encode(),typ,raw,projected,receipt,template,origin
def execute(v,verify=False):
    r=v.repo.resolve();o=v.out.resolve();prior=v.prior.resolve();setup=v.v1setup.resolve();node=v.v1node.resolve();compiler_dir=v.compiler_dir.resolve();stage=v.stage.resolve();consumer=stage/'consumer';compiler=compiler_dir/'node_modules/typescript/bin/tsc'
    src=source(r);q,base,g,adapt,inst,typ,raw,projected,sr,template,origin=prior_inputs(r,prior,node,setup,src)
    f=files(o)if verify else None
    expected={'source-pin.json','summary.json','manifest.json','prior-package.json','fixture-adaptation.json','installed-before.json','installed-after.json','node-join.json','source-v1-original.stdout','source-v1-projected.stdout','source-v1-origin.json','source-v1-projected.receipt.json','installed-projection.json','installed-projected.stdout'}
    def save(n,b):
        if f is not None:need(f[n]==b,'exact archived literal '+n)
        else:(o/n).write_bytes(b)
    def savej(n,x):
        if f is not None:need(L(f[n])==x,'exact archived receipt '+n)
        else:D(o/n,x)
    def ca(n,argv,cwd):
        expected.update(base['capture_names'](n))
        return base['cmd_raw'](f,n,argv,cwd)if f is not None else base['capture'](o,n,argv,cwd)
    for n,x in (('source-pin.json',src),('prior-package.json',q),('fixture-adaptation.json',adapt),('source-v1-origin.json',origin),('source-v1-projected.receipt.json',sr)):savej(n,x)
    save('source-v1-original.stdout',raw);save('source-v1-projected.stdout',projected)
    for n,argv,w in (('node-version',['node','--version'],b'v24.22.3\n'),('npm-version',['npm','--version'],b'11.19.1\n')):
        b,e,c=ca(n,argv,r);need((b,e,c)==(w,b'',0),'exact pinned tool '+n)
    if not verify:
        isolated(r,compiler_dir)
        for n in ('package.json','package-lock.json'):shutil.copyfile(r/'packages/tria-web'/n,compiler_dir/n)
    _,_,c=ca('compiler-install',['npm','ci','--ignore-scripts','--no-audit','--no-fund'],compiler_dir);need(c==0,'one current locked compiler install, no Web build')
    b,e,c=ca('typescript-version',['node',compiler,'--version'],r);need((b,e,c)==(b'Version 6.0.2\n',b'',0),'exact locked compiler version')
    if not verify:
        isolated(r,stage);consumer.mkdir();(consumer/'package.json').write_text('{"name":"r97-vox-old-consumer","version":"1.0.0","private":true,"type":"module"}\n')
    archive=prior/'dist/r96-combined-fresh-web/npm/tria-rs-web-1.0.0.tgz'
    _,e,c=ca('install',['npm','install','--offline','--ignore-scripts','--no-audit','--no-fund','--package-lock=false',archive],consumer);need(c==0 and not e,'one current exact old package only')
    ip=consumer/'node_modules/@tria-rs/web';before=map_raw(files(ip))if not verify else L(f['installed-before.json'])
    need(before==q['priorPackageFiles'],'all70 exact installed before current targeted observation');savej('installed-before.json',before)
    if not verify:(consumer/base['F']).write_bytes(inst);shutil.copyfile(typ,consumer/base['T'])
    b,e,c=ca('installed',['node','--test','--test-reporter=tap',base['F']],consumer);need(c==1 and not e,'genuine installed old actual only')
    p,a,pin=installed_projection(b,template,g);need(a['markers']==sr['markers'],'all eight actual logical markers match original archived source')
    save('installed-projected.stdout',p);savej('installed-projection.json',pin)
    results={'source':sr}
    def report(n,v):
        expected.add(n+'.receipt.json');savej(n+'.receipt.json',v);results[n]=v
    report('installed',a)
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        for lane,cwd,fixture in (('source-type',compiler_dir,typ),('installed-type',consumer,consumer/base['T'])):
            n=lane+'-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[]),files=[str(fixture)])
            if lane=='source-type':cfg['compilerOptions']['paths']={'@tria-rs/web':[str(r/'packages/tria-web/src/index.ts')],'@tria-rs/web/gpu':[str(r/'packages/tria-web/src/gpu.ts')]}
            expected.add(n+'.json');savej(n+'.json',cfg)
            if not verify:D(cwd/(n+'.json'),cfg)
            b,e,c=ca(n,['node',compiler,'--project',cwd/(n+'.json'),'--pretty','false'],cwd);report(n,g['types'](b.decode(),e.decode(),c,'old'))
    after=map_raw(files(ip))if not verify else L(f['installed-after.json']);need(before==after and len(results)==6 and source(r)==src,'all70 source and package unchanged');savej('installed-after.json',after)
    j=dict(allExact=True,sourceV1ArchivedActualPureReplay=True,actualOldInstalledOnly=True,actualSourceRerun=False,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,actualNamedCases=8,allFourStrictMissingOnly=True,strictModes=['Bundler','NodeNext'],installedBeforeAfterExact=True,newWebBuild=False,newPack=False,newSDKNodeRuntime=False,newNativeRuntime=False,newOfficialRuntime=False,originalV1FailureRetained=True,currentLockedCompilerInstalls=1,currentOldPackageInstalls=1,sourceOrigin=origin,installedProjection=pin,results=results)
    savej('node-join.json',j)
    if verify:need(set(f)==expected,'exact full supplemental actual raw member inventory')
    return j,len(expected)
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify','preflight'))
    for n in ('repo','out','prior','v1node','v1setup','compiler-dir','stage'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve()
    if v.action=='preflight':
        src=source(r,True);q,*_,origin=prior_inputs(r,v.prior.resolve(),v.v1node.resolve(),v.v1setup.resolve(),src);print(json.dumps(dict(allExact=True,scope='original archive pure preflight',originalSource=origin,priorPackageMembers=len(q['priorPackageFiles']),noRuntime=True),sort_keys=True));return
    o=v.out.resolve();summary=dict(classification='confirmed_guarded_red_targeted_continuation',lane='node-supplement',failedGuards=[])
    if v.action=='verify':
        f=files(o);need(L(f['manifest.json'])==dict(scope='R97 VOX targeted actual old installed and four strict mode continuation; original V1 source pure replay only',files={k:M(b)for k,b in f.items()if k!='manifest.json'}) and L(f['summary.json'])==summary,'complete exact supplemental actual manifest and success')
        j,count=execute(v,True);need(count==len(f),'complete exact current capture count')
        print(json.dumps(dict(allExact=True,rawMembers=count,manifest=M(f['manifest.json']),summary=M(f['summary.json']),join=M(f['node-join.json']),originalSourceV1FailureRetained=True,actualOldInstalledAndFourStrictOnly=True),sort_keys=True));return
    isolated(r,o);rc=1
    try:j,count=execute(v);rc=0
    except Exception as ex:summary=dict(classification='inconclusive',lane='node-supplement',failedGuards=[str(ex)],type=type(ex).__name__)
    finally:
        D(o/'summary.json',summary);D(o/'manifest.json',dict(scope='R97 VOX targeted actual old installed and four strict mode continuation; original V1 source pure replay only',files=map_raw(files(o))))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
