#!/usr/bin/env python3
"""R97 corrected VOX actual native and shared Web, exact original evidence retained."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,tarfile,tempfile
from pathlib import Path
O='scripts/r97-vox-import-corrected'
V1='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc';VT='f833a50fee93eec2bcf4474f76c8895723b43ff9'
V2='cfecb17b3c4c1246246ded705afbc1ca6fe83a0e';V2T='0a482557bb92394090fd2ecf6a8dde4b8f73dab9'
C='88ace41b801359808e66e1edaa4e25cb85cf5848';CT='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
A='a6b6d623b1d6700176c7f730949b08021e738544';AT='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
AP=['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2']
HOST=Path('/home/runner/work/tria-rs/tria-rs');TEMP=Path('/home/runner/work/_temp')
F='r97-vox-import.test.mjs';T='r97-vox-import.types.ts'
G='scripts/verify-r97-vox-import.py';Q='scripts/r97-vox-import-expected.json'
OLD='scripts/r97-vox-import-old';TARGET='scripts/r97-vox-old-node-supplement'
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
CJ=lambda v:json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def need(x,m):
    if not x:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate field '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def D(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def git(r,*x):return subprocess.check_output(['git','-C',str(r),*x],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def status(r):return git(r,'status','--porcelain','--untracked-files=all')
def identity(r,c,t,parents):
    b=git(r,'cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode() and [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents,'exact source identity '+c)
def files(o):
    d={}
    for p in sorted(o.rglob('*')):
        need(not p.is_symlink(),'unsafe actual member')
        if p.is_file():d[p.relative_to(o).as_posix()]=p.read_bytes()
    need(len(d)==len({k.casefold()for k in d}),'unique actual raw names')
    return d
def fmap(f):return {n:M(b)for n,b in f.items()}
def match_file(r,n,pin,c):
    b=(r/n).read_bytes();need(M(b)==pin and b==direct(r,c,n),'exact current source '+n)
def isolated(r,o,internal=False):
    need(not o.exists() and (not o.is_relative_to(r) or internal),'new isolated evidence');o.mkdir(parents=True)
def source(r,web=False):
    p=L((r/O/'source-pins.json').read_bytes())
    need(p['bound'] is True,'unbound cannot certify actual')
    head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(head==os.environ['GITHUB_SHA'],'exact current helper head')
    changed=set(git(r,'diff','--name-only','HEAD').decode().splitlines())
    need(not changed if not web else changed<=set(p['generatedPaths']),'only exact shared generated paths may change in current Web')
    identity(r,A,AT,AP);identity(r,C,CT,[A]);identity(r,V1,VT,[C]);identity(r,V2,V2T,[V1])
    pre,norm=p['preformat'],p['normalized']
    identity(r,pre,p['preformatTree'],[C]);identity(r,norm,p['normalizedTree'],[pre]);identity(r,head,tree,[norm])
    for n,v in p['current'].items():match_file(r,n,v,norm);need((r/n).read_bytes()==direct(r,head,n),'exact scoped current helper bytes')
    for n,v in p['canonical'].items():need(M(direct(r,C,n))==v,'exact frozen canonical source '+n)
    for n,v in p['formatterRoot'].items():match_file(r,n,v,head)
    for n in (G,Q,'scripts/r97-vox-import-official.mjs','scripts/r97-vox-import-oracle.py','packages/tria-web/test/'+F,'packages/tria-web/test/'+T):
        need((r/n).read_bytes()==direct(r,C,n),'literal unchanged frozen non-Rust fixture '+n)
    return dict(checkout=head,checkoutTree=tree,**p)
def old_receipts(r):
    b=(r/O/'prior-native-node-official.json').read_bytes();t=(r/O/'prior-targeted-node.json').read_bytes()
    need(M(b)==dict(bytes=38618,sha256='2487d48932a22debdd71a640de771393ae202154c1a0afe92bcd88e2d005718a')and M(t)==dict(bytes=23771,sha256='522d596bc558f5b3314484937ea31c7b19dc46fb93116965dad26e4787e41892'),'independent admitted exact prior original+targeted actual')
    x,y=L(b),L(t)
    need(x['helper']==V1 and x['helperTree']==VT and y['source']==V2 and y['sourceTree']==V2T and x['canonical']==y['canonical']==C and x['lanes']['native']['mandatoryHardSuccess']and x['lanes']['official']['mandatoryHardSuccess']and not x['lanes']['node']['mandatoryHardSuccess']and y['actualHardSuccess']and y['all63RawAnd62ManifestExact']and y['originalSourceAll26LocalExact']and y['originalSharedSetupAll21LocalExact'],'distinct successful native/official/target and original V1 failure')
    need(not y['newSourceRuntime']and not y['newSDKRuntime']and not y['newNativeRuntime']and not y['newOfficialRuntime']and not y['newPack']and not y['newWebBuild'],'prior targeted old current installed/strict only')
    return x,y
def old_proof(r):
    p=direct(r,V1,OLD+'/proof.py');s=direct(r,V1,OLD+'/source-pins.json');d=direct(r,V2,TARGET+'/proof.py')
    need(M(p)==dict(bytes=20955,sha256='89d54d00d04fb57e17a048b37caf3d05adb26db1d0cb94162b48373dcf94b699')and M(s)==dict(bytes=88508,sha256='def4cc96d1787822895d2b6c9aabddbd524a6588302998be8690d9b4aced350f')and M(d)==dict(bytes=21932,sha256='d01dd651518f99116d624acdd69035b7f567f071e2561f3a35ad159ed3d26c1d'),'exact immutable historical owner helper sources')
    def load(raw,name):
        ns=dict(__name__=name,__file__=str(r/O/(name+'.py')));exec(compile(raw,name,'exec'),ns);return ns
    return load(p,'old_vox_proof'),dict(checkout=V1,checkoutTree=VT,**L(s)),load(d,'old_vox_target')
def old_guard(r):
    # The archived compiler diagnostics refer to exact unformatted canonical
    # line/byte coordinates. Construct only those original file bytes from Git;
    # no old checkout execution, build or test.
    with tempfile.TemporaryDirectory(prefix='r97-vox-canonical-pure-')as tmp:
        stage=Path(tmp)
        for n in (G,Q,'crates/tria-geometry/tests/r97_vox_import.rs','crates/tria-wasm/src/geometry/r97_vox_import_tests.rs','packages/tria-web/test/'+T):
            p=stage/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(direct(r,C,n))
        yield runpy.run_path(str(stage/G),run_name='r97_vox_historical_frozen_guard')
def capture_names(n):return {n+x for x in ('.stdout','.stderr','.exit','.command.json')}
def raw(f,n,argv,cwd):
    b,e,c=f[n+'.stdout'],f[n+'.stderr'],int(f[n+'.exit'])
    need(f[n+'.exit']==(str(c)+'\n').encode()and L(f[n+'.command.json'])==dict(argv=list(map(str,argv)),cwd=str(cwd),exit=c),'exact actual command and exit '+n)
    return b,e,c
def cap(o,n,argv,cwd,f=None):
    if f is not None:return raw(f,n,argv,cwd)
    argv=list(map(str,argv));v=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    for ext,b in (('.stdout',v.stdout),('.stderr',v.stderr),('.exit',(str(v.returncode)+'\n').encode())):(o/(n+ext)).write_bytes(b)
    D(o/(n+'.command.json'),dict(argv=argv,cwd=str(cwd),exit=v.returncode));return v.stdout,v.stderr,v.returncode
def archive(o,pins,summary,scope=None):
    f=files(o)
    need(fmap(f)==pins and L(f['manifest.json'])['files']=={n:M(b)for n,b in f.items()if n!='manifest.json'}and L(f['summary.json'])==summary,'all original actual raw members/manifest/summary')
    if scope is not None:need(L(f['manifest.json'])['scope']==scope,'literal original manifest scope')
    return f
def old_native(r,oldn,oldoff,tar):
    x,_=old_receipts(r);p,pin,_=old_proof(r);n=x['lanes']['native'];o=x['lanes']['official']
    f=archive(oldn,n['members'],n['summary'],'R97 actual bounded single-model VOX old native')
    of=archive(oldoff,o['members'],o['summary'],'R97 actual bounded single-model VOX old official')
    need(len(f)==77 and len(of)==18 and L(f['source-pin.json'])==L(of['source-pin.json'])==pin,'exact prior actual native and official original source')
    for name,argv,start,_ in p['toolspec']('native'):
        b,e,c=raw(f,name,argv,HOST);need(c==0 and not e and b.startswith(start),'exact old native pinned tool')
    for name,argv,w,_ in p['toolspec']('node'):
        need(raw(of,name,argv,HOST)==(w,b'',0),'exact old official pinned tool')
    xproj=pin['projection'];g0='crates/tria-wasm/src/geometry.rs';g1='crates/tria-wasm/src/graph.rs'
    need(L(f['native-projection.json'])==dict(pins=xproj,coreChanged=[],compileChanged=[g1],healthyChanged=[g0,g1],inverseExact=True,onlyOtherDesiredRemovedForCompile=True,bothHealthyRetained=True),'exact old reciprocal projection')
    need(f['core-status.txt']==f['final-status.txt']==b'' and f['compile-projection-status.txt']==(' M '+g1+'\n').encode()and f['healthy-projection-status.txt']==(' M '+g0+'\n M '+g1+'\n').encode(),'exact old complete restoration statuses')
    for g in old_guard(r):
        rr={}
        for name,lane,argv,missing in p['commands']():
            b,e,c=raw(f,name,argv,HOST);a=g['missing'if missing else'native'](b.decode(),e.decode(),c,lane)
            need(a==L(f[name+'.receipt.json']),'literal old frozen actual receipt '+name);rr[name]=a
        oldj=dict(allExact=True,sourceRestored=True,coreMissing=2,coreHealthy=2,rawMissing=4,rawHealthy=4,results=rr)
        need(len(rr)==12 and L(f['native-join.json'])==oldj and M(f['native-join.json'])==n['actual']['join'],'all12 previous native raw and actual join')
        cc=[a['markers']for k,a in rr.items()if k.endswith('-core-healthy')];cr=[a['markers']for k,a in rr.items()if k.endswith('-raw-healthy')]
        need(len(cc)==2 and len(cr)==4 and all(v==cc[0]for v in cc)and all(v==cr[0]for v in cr),'all actual previous retained profiles literal')
        b,e,c=raw(of,'oracle',['node',HOST/'scripts/r97-vox-import-official.mjs',TEMP/'r97-vox-official-three/package'],HOST)
        t=tar.read_bytes();a=g['official'](b.decode(),e.decode(),c,t)
        tq=dict(tar=M(t),files=g['OFFICIAL_FILES']);oj=dict(allExact=True,genuinePositiveOnly=True,sharedSource=True,newDownload=False,tar=tq,receipt=a)
        need(len(a['actual']['results'])==7 and L(of['oracle.receipt.json'])==a and L(of['official-tar.json'])==tq and L(of['official-join.json'])==oj and M(of['official-join.json'])==o['actual']['join'],'seven actual prior official exposed-surface positive rows on exact same current shared source')
    return dict(allExact=True,originalNative=n['archive'],originalOfficial=o['archive'],nativeMembers=77,officialMembers=18,exactOldMissing=6,exactOldHealthy=6,originalNativeJoin=n['actual']['join'],originalOfficialJoin=o['actual']['join'],officialPositiveRows=7,noNewOfficialRuntime=True,officialTar=M(t),oldCore=cc[0],oldRaw=cr[0])
def commands():
    rows=[]
    for p in ('debug','release'):
        a=['cargo','test','--locked','--manifest-path','crates/tria-geometry/Cargo.toml']+(['--release']if p=='release'else[])
        for lane,target in (('core-healthy','r97_vox_import_controls'),('core-desired','r97_vox_import')):
            rows.append((p+'-'+lane,lane,a+['--test',target,'--','--show-output','--test-threads=1']))
    for feat in ('base','assets'):
        for p in ('debug','release'):
            a=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']+(['--features','assets']if feat=='assets'else[])+(['--release']if p=='release'else[])
            for lane,selector in (('raw-healthy','geometry::r97_vox_import_controls::r97_vox_raw_existing_ply_surface_controls'),('raw-desired','geometry::r97_vox_import_tests::')):
                rows.append((feat+'-'+p+'-'+lane,lane,a+[selector,'--','--show-output','--test-threads=1']))
    return rows
def native(r,o,oldn,oldoff,tar,pin,f=None):
    prev=old_native(r,oldn,oldoff,tar);g=runpy.run_path(str(r/G),run_name='r97_vox_current_frozen_guard')
    expected={'source-pin.json','summary.json','manifest.json','native-join.json','prior-join.json'}
    def put(n,v):
        if f is None:D(o/n,v)
        else:need(L(f[n])==v,'exact actual receipt '+n)
    put('prior-join.json',prev)
    for name,argv,start in (('rustc',['rustc','-vV'],b'rustc 1.101.0 '),('cargo',['cargo','--version'],b'cargo 1.101.0 ')):
        expected|=capture_names(name);b,e,c=cap(o,name,argv,r,f);need(c==0 and not e and b.startswith(start),'actual pinned tooling')
    rr={}
    for name,lane,argv in commands():
        expected|=capture_names(name)|{name+'.receipt.json'}
        b,e,c=cap(o,name,argv,r,f);a=g['native'](b.decode(),e.decode(),c,lane);put(name+'.receipt.json',a);rr[name]=a
        need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source changed by selector')
    need(len(rr)==12,'exact twelve current native selectors')
    groups={k:[v['markers']for n,v in rr.items()if n.endswith(k)]for k in ('core-healthy','core-desired','raw-healthy','raw-desired')}
    for k,n in (('core-healthy',2),('core-desired',2),('raw-healthy',4),('raw-desired',4)):
        need(len(groups[k])==n and all(x==groups[k][0]for x in groups[k]),'all current same-host profiles literal '+k)
    ch,cd,rh,rd=(groups[k][0]for k in ('core-healthy','core-desired','raw-healthy','raw-desired'))
    need(ch==prev['oldCore'] and rh==prev['oldRaw'],'literal old actual complete retained core/raw')
    for tag in g['TAGS']:
        need(cd['vox-'+tag]['packet']==ch['ref-'+tag]['packet'],'desired complete same-host old PLY packet '+tag)
    need(all(rd['owned'][k]==rh['healthy'][k]for k in ('packets','frame','depth','glb')),'desired current raw same-host actual prior packet/frame/depth/GLB')
    need(all(cd['vox-'+tag]['packet']==dict(v.split(':',1)for v in rd['owned']['packets'].split('|'))[tag]for tag in g['TAGS']),'complete current native core/raw packet parity on same host')
    need(cd['limits']==rd['limits']and cd['denials']['rows']==rd['denials']['rows'],'same typed all43 and caps8 core/raw')
    j=dict(allExact=True,currentCoreHealthy=2,currentCoreDesired=6,currentRawHealthy=4,currentRawDesired=12,currentNamedHealthy=6,currentNamedDesired=18,currentSelectorCount=12,oldNativeAndOfficialActualRetained=True,allElevenPacketsSameHost=True,all43TypedDenials=True,allEightCaps=True,caseRows=groups,prior=prev,results=rr,newOfficialRuntime=False,noProjection=True)
    put('native-join.json',j)
    need(source(r)==pin,'current exact final source')
    if f is not None:need(set(f)==expected,'exact full current native evidence')
    return j

def old_web(r,v1node,target,setup):
    x,y=old_receipts(r);p,pin,t=old_proof(r);n=x['lanes']['node'];old=n['actual']
    f=archive(v1node,n['members'],n['summary'],'R97 actual bounded single-model VOX old node')
    z=archive(target,y['members'],dict(classification='confirmed_guarded_red_targeted_continuation',lane='node-supplement',failedGuards=[]),'R97 VOX targeted actual old installed and four strict mode continuation; original V1 source pure replay only')
    ss=archive(setup,old['sharedSetup']['members'],dict(classification='no_gap_observed',lane='setup',failedGuards=[]))
    q=L(ss['prior-fresh-verified.json']);need(len(f)==26 and len(z)==63 and len(ss)==21 and q==L(f['prior-package.json'])==L(z['prior-package.json']) and L(ss['setup-join.json'])==dict(allExact=True,prior=q,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False),'all immutable original V1/targetedV2/shared setup and prior Web exact')
    need(L(f['source-pin.json'])==pin and L(z['source-pin.json'])['checkout']==V2 and L(z['source-pin.json'])['originalSource']==pin,'exact original and targeted actual source')
    need(L(f['installed-before.json'])==L(z['installed-before.json'])==L(z['installed-after.json'])==q['priorPackageFiles'] and len(q['priorPackageFiles'])==70 and q['priorRawMembers']==109,'literal prior installed package before/after')
    need(z['source-v1-original.stdout']==f['source.stdout']and not f['source.stderr'] and f['source.exit']==b'1\n','actual V1 source raw copied exactly')
    for g in old_guard(r):
        src,sr,template=t['prior_source_projection'](f['source.stdout'],g,old)
        need(src==z['source-v1-projected.stdout']and sr==L(z['source-v1-projected.receipt.json']),'exact four V1 raw split inverse and old frozen source guard')
        ip,ir,meta=t['installed_projection'](z['installed.stdout'],template,g)
        need(z['installed.exit']==b'1\n'and not z['installed.stderr']and ip==z['installed-projected.stdout']and ir==L(z['installed.receipt.json'])and meta==L(z['installed-projection.json'])and sr['markers']==ir['markers']and H(CJ(sr['markers']))==y['oldSourceMarkers'],'literal old actual source/installed all8 and exact both transport inverses')
        for name in ('source-type-Bundler','source-type-NodeNext','installed-type-Bundler','installed-type-NodeNext'):
            a=g['types'](z[name+'.stdout'].decode(),z[name+'.stderr'].decode(),int(z[name+'.exit']),'old')
            need(a==L(z[name+'.receipt.json'])==L(z['node-join.json'])['results'][name]and z[name+'.exit']==b'2\n','sole exact old targeted four TS missing positives')
    j=L(z['node-join.json']);need(M(z['node-join.json'])==y['hard']['join'] and j['allExact']and j['originalV1FailureRetained']and j['actualOldInstalledOnly']and not j['actualSourceRerun']and not j['newPack']and not j['newWebBuild'],'actual prior targeted hard join retained')
    return dict(allExact=True,oldV1Node=n['archive'],oldTargetedNode=y['archive'],oldSharedSetup=old['sharedSetup']['archive'],oldV1Members=26,oldTargetedMembers=63,oldSetupMembers=21,oldTargetedJoin=y['hard']['join'],originalV1FailureRetained=True,targetedV2ActualSuccess=True,oldSourceRerun=False,oldActualSourceInstalledEightLiteral=True,oldFourStrictMissingOnly=True,oldMarkers=sr['markers'],oldMarkerSha256=H(CJ(sr['markers'])))
def pkg_check(b,report):
    entries={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz')as t:
        for p in t:
            n=p.name.removeprefix('package/')
            need(p.isfile()and p.name.startswith('package/')and all(k not in ('','.','..')for k in n.split('/'))and '\\' not in n and n not in entries,'ordinary canonical tar members')
            data=t.extractfile(p).read();need(p.size==len(data),'exact regular file size');entries[n]=M(data)
    need(len(entries)==70==len({n.casefold()for n in entries}) and {x['path']:dict(bytes=x['bytes'],sha256=x['sha256'])for x in report['files']}==entries,'all canonical70 exact consumer package files')
    return entries
def web(r,e,o,setup,v1node,target,compiler,pin,f=None):
    prior=old_web(r,v1node,target,setup);g=runpy.run_path(str(r/G),run_name='r97_vox_current_frozen_guard')
    # Execute only the reviewed pure transport function definition from the
    # exact root-normalized shared consumer, never its main or package stages.
    import ast
    npm=r/'scripts/npm_consumer.py';defs=[x for x in ast.parse(npm.read_text()).body if isinstance(x,ast.FunctionDef)and x.name=='project_vox_marker_transport']
    need(len(defs)==1,'exact single shared VOX transport function');ns=dict(hashlib=hashlib,json=json,re=re)
    exec(compile(ast.Module(body=defs,type_ignores=[]),str(npm),'exec'),ns);project=ns['project_vox_marker_transport']
    expected={'source-pin.json','summary.json','manifest.json','vox-import-join.json','prior-join.json'}
    def put(n,v):
        if f is None:D(o/n,v)
        else:need(L(f[n])==v,'literal exact owner receipt '+n)
    put('prior-join.json',prior)
    def read(n):return(e/n).read_bytes()
    s=read('sdk.log').decode();i=read('npm-consumer.log').decode()
    need(read('sdk.exit')==read('npm-consumer.exit')==b'0\n','current shared actual source and installed producer both success')
    for k,v in (('tests',947),('suites',0),('pass',947),('fail',0),('cancelled',0),('skipped',0),('todo',0)):
        need([x for x in s.splitlines()if x.startswith('ℹ '+k+' ')]==['ℹ '+k+' '+str(v)],'exact current whole source count '+k)
    taps=re.findall(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',i);need(len(taps)==76,'whole current installed TAP76')
    counts=[int(re.findall(r'(?m)^# tests (\d+)$',t)[0])for t in taps]
    need(sum(counts)==579 and counts[-2:]==[8,8]and all(re.findall(r'(?m)^# fail (\d+)$',t)==['0']for t in taps),'actual current whole installed totals579 and own tail8')
    own=[t for t in taps if 'R97_VOX_WEB' in t];need(own==[taps[-1]],'sole explicit VOX installed TAP suite')
    sp,srows,sm=project(s,'spec');ip,irows,im=project(own[0],'tap');a=g['web'](sp,'',0,'corrected','spec');b=g['web'](ip,'',0,'corrected','tap')
    need(a['markers']==b['markers'] and srows==irows and len(srows)==52 and sm['inverseExact']and im['inverseExact']and sm['rawMarkerSha256']==im['rawMarkerSha256'],'literal physical normalized current rows and all frozen actual source/installed logical')
    rows=a['markers'];old=[]
    for c in [x for x in rows if x['case']=='healthy']:
        old.append(c)
        for case in ('owned','caps','denials'):old.append(dict(entry=c['entry'],control=c['control'],case=case+'-absent',types=['undefined','undefined'],errorClass='TypeError',unchanged=True))
    need(old==prior['oldMarkers'] and H(CJ(old))==prior['oldMarkerSha256'],'literal all eight previous actual old healthy/absence controls')
    report=L(read('npm/web-package-report.json'));archive=read('npm/tria-rs-web-1.0.0.tgz');pkg=pkg_check(archive,report);w=report['voxImportWitness'];typ=(r/'packages/tria-web/test'/T)
    need(w['markers']==rows and w['markerRowsSha256']==H(CJ(rows))and w['rawMarkerSha256']==sm['rawMarkerSha256']and w['physicalMarkerRows']==52 and w['sourceFixtureSha256']==H((r/'packages/tria-web/test'/F).read_bytes())and w['installedFixtureSha256']=='4a9f85afe1275e7a5e99e5426d6074f7b62ce00804d69a29cf7d8b3052396268' and w['tests']==8 and w['literalReplacements']==6 and w['inverseExact']and w['allEightExact']and w['retainedOldReferenceExact'],'exact current canonical packed actual VOX witness')
    for n,pv in pkg.items():
        if not n.startswith('dist/'):need(M((r/'packages/tria-web'/n).read_bytes())==pv,'exact current canonical package tracked source/generated '+n)
    need(w['types']==dict(fixtureSha256=H(typ.read_bytes()),resolutions=['Bundler','NodeNext'])and i.splitlines().count('Packed strict declarations passed: Bundler')==i.splitlines().count('Packed strict declarations passed: NodeNext')==1,'canonical current installed strict both modes')
    # Focused source strict only, using the already installed one shared compiler.
    results={}
    expected|=capture_names('typescript-version');bb,ee,cc=cap(o,'typescript-version',['node',compiler,'--version'],r,f);need((bb,ee,cc)==(b'Version 6.0.2\n',b'',0),'already shared compiler exact')
    stage=Path(os.environ['RUNNER_TEMP'])/'r97-vox-corrected-source-types'
    if f is None:isolated(r,stage)
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        n='source-type-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[],paths={'@tria-rs/web':[str(r/'packages/tria-web/src/index.ts')],'@tria-rs/web/gpu':[str(r/'packages/tria-web/src/gpu.ts')]}),files=[str(typ)])
        expected|=capture_names(n)|{n+'.json',n+'.receipt.json'};put(n+'.json',cfg)
        if f is None:D(stage/(n+'.json'),cfg)
        bb,ee,cc=cap(o,n,['node',compiler,'--project',stage/(n+'.json'),'--pretty','false'],stage,f)
        x=g['types'](bb.decode(),ee.decode(),cc,'corrected');put(n+'.receipt.json',x);results[mode]=x
    j=dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,markers=rows,markerRowsSha256=H(CJ(rows)),physicalMarkerRows=52,sourceRawMarkerSha256=sm['rawMarkerSha256'],installedRawMarkerSha256=im['rawMarkerSha256'],sourceProjection=sm,installedProjection=im,allFourStrictPassed=True,sourceStrictModes=['Bundler','NodeNext'],sourceStrict=results,installedStrict=w['types'],archive=M(archive),report=M(read('npm/web-package-report.json')),sdkEmission=M(read('sdk-emission.json')),sdkLog=M(read('sdk.log')),sdkExit=M(read('sdk.exit')),npmConsumerLog=M(read('npm-consumer.log')),npmConsumerExit=M(read('npm-consumer.exit')),sourceFixture=M((r/'packages/tria-web/test'/F).read_bytes()),typeFixture=M(typ.read_bytes()),originalV1FailureRetained=True,targetedV2ActualSuccess=True,priorOld=prior,noNewOwnerWebBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True)
    put('vox-import-join.json',j);need(source(r,True)==pin,'exact final source')
    if f is not None:need(set(f)==expected,'exact complete owner Web raw inventory')
    return j
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify','source'));a.add_argument('--lane',choices=('native','web'))
    for n in ('repo','out','old-native','old-official','tar','evidence','old-setup','old-v1node','old-targeted','compiler'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve();pin=source(r,v.lane=='web')
    if v.action=='source':print(json.dumps(pin,sort_keys=True));return
    need(v.lane and v.out,'explicit lane and raw output');o=v.out.resolve()
    scope='R97 corrected bounded VOX '+v.lane;summary=dict(classification='no_gap_observed',lane=v.lane,failedGuards=[])
    def run(f=None):
        if v.lane=='native':return native(r,o,v.old_native.resolve(),v.old_official.resolve(),v.tar.resolve(),pin,f)
        return web(r,v.evidence.resolve(),o,v.old_setup.resolve(),v.old_v1node.resolve(),v.old_targeted.resolve(),v.compiler.resolve(),pin,f)
    if v.action=='verify':
        f=files(o);need(L(f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'})and L(f['summary.json'])==summary and L(f['source-pin.json'])==pin,'exact current manifest and mandatory successful scope')
        j=run(f);print(json.dumps(dict(allExact=True,lane=v.lane,members=len(f),manifest=M(f['manifest.json']),summary=M(f['summary.json'])),sort_keys=True));return
    isolated(r,o,v.lane=='web');rc=1
    try:D(o/'source-pin.json',pin);run();rc=0
    except Exception as ex:summary=dict(classification='inconclusive',lane=v.lane,failedGuards=[str(ex)],type=type(ex).__name__)
    finally:D(o/'summary.json',summary);D(o/'manifest.json',dict(scope=scope,files=fmap(files(o))))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
