#!/usr/bin/env python3
"""Current R95 XYZ actual native and shared Web proof; original old actual replay only."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,tarfile,traceback
from pathlib import Path,PurePosixPath
O='scripts/r95-xyz-import-corrected'
G='scripts/verify-r95-xyz-import.py'
F='packages/tria-web/test/r95-xyz-import.test.mjs'
T='packages/tria-web/test/r95-xyz-import.types.ts'
GEOM='crates/tria-wasm/src/geometry.rs'
OLD_HELPER='13d5c0e9ad16fde2a9d873ceeb3236c366701212'
OLD_TREE='6079cd90dd5b9ccda58c9077bca73fd6e39859f9'
V1='e0ac98b310f71cc1a9965a564c9c57d208a52043'
V2='7d15aded588f780d98c9562ab13826fd7a444203'
V3='d1d0e15deef285e73ecb1634e075e166db0b77f2'
BASE='0731e1a952ef822f22d5fb06f9b22034133d00d1'
HOST=Path('/home/runner/work/tria-rs/tria-rs')
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def need(x,m):
    if not x:raise ValueError(m)
def unique(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def rd(p):return load(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def git(r,*x):return subprocess.check_output(['git','-C',str(r),*x],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def identity(r,c,t,parent=None):
    b=git(r,'cat-file','commit',c);need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'exact direct commit')
    h=b.split(b'\n\n',1)[0].splitlines();need(h[0]==('tree '+t).encode(),'exact direct tree')
    if parent is not None:need([l for l in h if l.startswith(b'parent ')]==[('parent '+parent).encode()],'exact sole parent')
    need(git(r,'rev-parse',c+'^{tree}').decode().strip()==t,'direct tree')
def safe(n):
    p=PurePosixPath(n);need(p.as_posix()==n and not p.is_absolute()and '\\'not in n and all(x not in ('','.','..')for x in n.split('/')),'unsafe member '+n)
def files(o):
    need(o.is_dir()and not o.is_symlink(),'exact evidence directory');d={}
    for p in sorted(o.rglob('*')):
        need(not p.is_symlink()and p.resolve()==p,'unsafe evidence file')
        if p.is_file():
            n=p.relative_to(o).as_posix();safe(n);d[n]=p.read_bytes()
        else:need(p.is_dir(),'regular evidence only')
    need(len(d)==len({x.casefold()for x in d}),'distinct raw evidence');return d
def mm(d):return {n:M(b)for n,b in d.items()}
def status(r,web,p):
    x=git(r,'status','--porcelain','--untracked-files=all').decode().splitlines()
    need(all(l.startswith(' M ')and l[3:]in p['webGeneratedPaths']for l in x)if web else not x,'only actual current generated Web overlay may differ')
    return x
def source(r,web=False):
    p=rd(r/O/'source-pins.json');need(p['bound'] is True,'normalized final source binding mandatory')
    h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    for k,parent in [('acceptedMain',None),('canonicalV1',BASE),('canonicalV2',V1),('canonicalV3',V2),('oldHelper',V1),('preformat',V3),('normalized',p['preformat']['commit'])]:
        q=p[k];identity(r,q['commit'],q['tree'],parent)
    need([p[k]['commit']for k in ('acceptedMain','canonicalV1','canonicalV2','canonicalV3','oldHelper')]==[BASE,V1,V2,V3,OLD_HELPER],'exact accepted previous + repair ancestry')
    identity(r,h,t,p['normalized']['commit']);need(p['oldHelper']['tree']==OLD_TREE,'exact actual old helper')
    old=rd(r/O/'prior-old-actual.json');need(M((r/O/'prior-old-actual.json').read_bytes())==p['priorOldActual']and old['source']['checkout']==OLD_HELPER and old['source']['checkoutTree']==OLD_TREE and old['originalSharedNodeWholeFailureRetained'] and old['oldXyzScopedActualSuccess'],'exact independent prior old scope and failure retained')
    admission=r/'scripts/r95-corrected-root/old-scoped-admission.json';need(M(admission.read_bytes())==p['rootOldAdmission'],'exact full root old admission')
    original=load(direct(r,OLD_HELPER,'scripts/r95-xyz-import-old/source-pins.json'))
    need(old['source']==dict(checkout=OLD_HELPER,checkoutTree=OLD_TREE,**original),'literal compact admitted original source proof')
    need(original['fixtures']==p['oldFixtures']and original['retained']==p['oldRetained']and original['projection']==p['oldProjection'],'exact actual old source pins')
    for n,v in (p['oldFixtures']|p['oldRetained']).items():
        b=direct(r,V1,n);need(M(b)==v and b==direct(r,V2,n)==direct(r,V3,n),'old literal across both Studio repair rounds '+n)
        if n in p['oldRetained']:need(b==direct(r,BASE,n),'literal original accepted old source '+n)
    fmt=p['formatter'];raw=(r/fmt['rowsPath']).read_bytes()
    need(M(raw)==fmt['rows'] and M((r/fmt['receiptPath']).read_bytes())==fmt['receipt'] and all(type(fmt[k])is int and fmt[k]>0 for k in ('run','job','artifact')),'exact actual formatter rows and receipt')
    fr={x['path']:x for x in load(raw)};need(len(fr)==fmt['rowCount'],'complete actual allowed formatter rows')
    pre=p['preformat']['commit'];norm=p['normalized']['commit']
    need(sorted(git(r,'diff-tree','--no-commit-id','--name-only','-r',V3,pre).decode().splitlines())==p['productPaths'],'exact full root preformat source delta')
    for n,v in p['oldFixtures'].items():
        if n==GEOM:continue
        a=direct(r,V3,n);b=direct(r,pre,n);c=direct(r,norm,n);need(a==b,'all owned and reciprocal frozen fixture preformat exact '+n)
        if a!=c:
            q=fr[n];need(n.endswith('.rs')and q['changed']and (q['before_bytes'],q['before'],q['after_bytes'],q['after'])==(len(a),H(a),len(c),H(c)),'only genuine admitted formatter fixture repair '+n)
    b=direct(r,norm,GEOM);suffix=original['projection']['literalSuffix'].encode();need(b.endswith(suffix) and direct(r,pre,GEOM).endswith(suffix),'all current frozen desired and healthy registrations literal')
    need(set(p['currentInputs'])==set(p['oldFixtures'])|set(p['oldRetained'])|set(p['productPaths']),'complete direct prior/current owner closure')
    for n,v in p['currentInputs'].items():
        b=direct(r,norm,n);need(M(b)==v and b==direct(r,h,n),'literal current normalized Git input '+n)
        if not web or n not in p['webGeneratedPaths']:need((r/n).read_bytes()==b,'literal current normalized disk input '+n)
    return dict(head=h,tree=t,postWeb=web,checkoutStatus=status(r,web,p),**p)
def guard(r):return runpy.run_path(str(r/G),run_name='r95_xyz_corrected_frozen')
def prior(r):return rd(r/O/'prior-old-actual.json')
def original(r,kind,folder):
    p=prior(r);a=p['archives'][kind];d=files(folder)
    need(mm(d)==a['members'] and len(d)==a['crc'],'literal all original actual archive member bytes '+kind)
    need(load(d['manifest.json'])['files']==mm({n:b for n,b in d.items()if n!='manifest.json'}) and load(d['summary.json'])==a['summary'],'literal original manifest and summary '+kind)
    if kind!='setup':
        pin=dict(checkout=OLD_HELPER,checkoutTree=OLD_TREE,**load(direct(r,OLD_HELPER,'scripts/r95-xyz-import-old/source-pins.json')))
        need(load(d['source-pin.json'])==pin,'literal original actual source '+kind)
    return d,a
def raw(d,n):return d[n+'.stdout'],d[n+'.stderr'],int(d[n+'.exit'])
def old_missing(r,d,n,lane):
    b,e,c=raw(d,n);need(c==101,'genuine original compilation failure')
    q=[load(x)for x in b.splitlines()if x];errs=[x['message']for x in q if x.get('reason')=='compiler-message'and x['message']['level']=='error'];path='crates/tria-geometry/tests/r95_xyz_import.rs'if lane=='core'else'crates/tria-wasm/src/geometry/r95_xyz_import_tests.rs'
    code,token,line,msg=('E0432','parse_xyz',2,'unresolved import `tria_geometry::parse_xyz`')if lane=='core'else('E0599','import_xyz',7,'no method named `import_xyz` found for mutable reference `&mut TriaEngine` in the current scope')
    x=direct(r,V1,path);ls=x.splitlines(keepends=True);s=ls[line-1];col=s.index(token.encode())+1;start=sum(map(len,ls[:line-1]))+col-1
    need(len(errs)==1 and errs[0]['code']['code']==code and errs[0]['message']==msg,'sole exact original compiler error')
    sp,=[v for v in errs[0]['spans']if v['is_primary']]
    need(sp['file_name'].endswith(path)or sp['file_name'].endswith(path.removeprefix('crates/tria-wasm/').removeprefix('crates/tria-geometry/')),'exact original source path')
    need((sp['line_start'],sp['line_end'],sp['column_start'],sp['column_end'],sp['byte_start'],sp['byte_end'])==(line,line,col,col+len(token),start,start+len(token))and sp['text']==[dict(text=s.decode().rstrip('\n'),highlight_start=col,highlight_end=col+len(token))],'exact original line, token byte offsets and full diagnostic source')
    need([x.get('success')for x in q if x.get('reason')=='build-finished']==[False]and not any(l.startswith('error:')and'could not compile'not in l for l in e.decode().splitlines()),'sole original failed build')
    v=dict(lane=lane,phase='old-missing',diagnostic=errs[0],stdout=M(b),stderr=M(e));need(v==load(d[n+'.receipt.json']),'exact archived compiler result');return v
def prior_native(r,native,official,tar):
    d,a=original(r,'native',native);ref,b=original(r,'official',official);g=guard(r);old=prior(r);tar=tar.read_bytes()
    need(M(tar)==old['archives']['official-source']['members']['three-0.188.0.tgz'],'same exact one shared official source')
    z,e,c=raw(ref,'oracle');rr=g['official'](z.decode(),e.decode(),c,tar)
    need(rr==load(ref['oracle.receipt.json'])and rr==load(ref['official-join.json'])['receipt']and len(rr['actual']['results'])==3,'genuine prior three official ordinary XYZ positives, no runtime replay')
    rec={};cores=[];raws=[]
    for q in ('debug','release'):
        n=q+'-core-compile';rec[n]=old_missing(r,d,n,'core')
        n=q+'-core-healthy';z,e,c=raw(d,n);v=g['native'](z.decode(),e.decode(),c,'core-healthy');need(v==load(d[n+'.receipt.json']),'exact prior actual core healthy');rec[n]=v;cores.append(v['markers'])
    for f in ('base','assets'):
        for q in ('debug','release'):
            n=f+'-'+q+'-raw-compile';rec[n]=old_missing(r,d,n,'raw')
            n=f+'-'+q+'-raw-healthy';z,e,c=raw(d,n);v=g['native'](z.decode(),e.decode(),c,'raw-healthy');need(v==load(d[n+'.receipt.json']),'exact prior actual raw healthy');rec[n]=v;raws.append(v['markers'])
    need(len(rec)==12 and cores[0]==cores[1]and all(v==raws[0]for v in raws)and load(d['native-join.json'])==dict(allExact=True,sourceRestored=True,coreMissing=2,coreHealthy=2,rawMissing=4,rawHealthy=4,results=rec),'exact original native join')
    return dict(native=a['origin'],official=b['origin'],priorNativeMembers=len(d),priorOfficialMembers=len(ref),priorScopeAllExact=True,officialSource=M(tar),officialReceipt=rr,coreMarkers=cores[0],rawMarkers=raws[0],oldNativeHard=old['actualNativeHard'],oldOfficialHard=old['actualOfficialHard'],newOfficialRuntime=False)
def prior_node(r,node,setup):
    d,a=original(r,'node',node);s,b=original(r,'setup',setup);g=guard(r);old=prior(r);q=old['priorPackage']
    need(load(s['prior-fresh-verified.json'])==q and load(s['setup-join.json'])==dict(allExact=True,prior=q,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False)and load(d['prior-package.json'])==q and load(d['installed-before.json'])==load(d['installed-after.json'])==q['priorPackageFiles'],'exact prior actual one installed package and setup before/after70')
    results={}
    for n in ('source','installed'):
        z,e,c=raw(d,n);v=g['web'](z.decode(),e.decode(),c,'old');need(v==load(d[n+'.receipt.json']),'literal old source/installed TAP+raw');results[n]=v
    for q0 in ('Bundler','NodeNext'):
        for lane in ('source-type','installed-type'):
            n=lane+'-'+q0;z,e,c=raw(d,n);v=g['types'](z.decode(),e.decode(),c,'old');need(v==load(d[n+'.receipt.json']),'exact original strict mode');results[n]=v
    need(results['source']['markers']==results['installed']['markers']and load(d['node-join.json'])==dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=6,actualNamedCases=8,allFourStrictMissingOnly=True,strictModes=['Bundler','NodeNext'],installedBeforeAfterExact=True,newWebBuild=False,newPack=False,results=results),'exact original XYZ scoped actual join')
    return results['source']['markers'],dict(priorNode=a['origin'],priorSetup=b['origin'],nodeMembers=len(d),setupMembers=len(s),priorNodeManifest=M(d['manifest.json']),priorSetupManifest=M(s['manifest.json']),priorActualSharedNodeWholeFailureRetained=True,oldXyzScopedActualSuccess=True,oldSiblingSdkFailure=old['oldSDKFailure'],priorCanonicalArchive=q['priorCanonicalArchive'],priorCanonicalPackage70=True,priorActualOrigin=q['priorActualOrigin'],oldNodeHard=old['actualNodeHard'])
def capture(o,rows,n,argv,cwd):
    argv=list(map(str,argv))
    if rows is None:
        v=subprocess.run(argv,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);b,e,c=v.stdout,v.stderr,v.returncode
        for ext,x in (('.stdout',b),('.stderr',e),('.exit',(str(c)+'\n').encode())):(o/(n+ext)).write_bytes(x)
        dump(o/(n+'.command.json'),dict(argv=argv,cwd=str(cwd),exit=c))
    else:
        b,e,c=raw(rows,n);need(rows[n+'.exit']==(str(c)+'\n').encode()and load(rows[n+'.command.json'])==dict(argv=argv,cwd=str(cwd),exit=c),'exact observed command '+n)
    return b,e,c
def record(o,rows,n,v):
    if rows is None:dump(o/n,v)
    else:need(load(rows[n])==v,'exact replay '+n)
def keys(n):return {n+x for x in ('.stdout','.stderr','.exit','.command.json')}
def tools(r,o,rows,lane):
    want=[('rustc',['rustc','-vV'],b'rustc 1.101.0 ',False),('cargo',['cargo','--version'],b'cargo 1.101.0 ',False)]if lane=='native'else [('typescript-version',['node',r/'packages/tria-web/node_modules/typescript/bin/tsc','--version'],b'Version 6.0.2\n',True)]
    out=set()
    for n,a,p,exact in want:
        b,e,c=capture(o,rows,n,a,r);need(c==0 and not e and (b==p if exact else b.startswith(p)),'actual pinned tool '+n);out|=keys(n)
    return out
def current_native(r,o,rows,old,pin):
    g=guard(r);out=tools(r,o,rows,'native');rec={}
    def observe(n,lane,argv):
        b,e,c=capture(o,rows,n,argv,r);v=g['native'](b.decode(),e.decode(),c,lane);record(o,rows,n+'.receipt.json',v);out.update(keys(n)|{n+'.receipt.json'});rec[n]=v;need(not status(r,False,pin),'clean current complete unprojected source')
        return v['markers']
    core=[];raws=[];newCore=[];newRaw=[]
    for q in ('debug','release'):
        a=['cargo','test','--locked','--manifest-path','crates/tria-geometry/Cargo.toml']+(['--release']if q=='release'else[])
        for lane,fixture,group in [('core-healthy','r95_xyz_import_controls',core),('core-desired','r95_xyz_import',newCore)]:
            group.append(observe(q+'-'+lane,lane,a+['--test',fixture,'--','--show-output','--test-threads=1']))
    for f in ('base','assets'):
        for q in ('debug','release'):
            a=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']+(['--features','assets']if f=='assets'else[])+(['--release']if q=='release'else[])
            for lane,filter0,group in [('raw-healthy','geometry::r95_xyz_import_controls::r95_xyz_raw_existing_pcd_ply_controls',raws),('raw-desired','geometry::r95_xyz_import_tests',newRaw)]:
                group.append(observe(f+'-'+q+'-'+lane,lane,a+[filter0,'--','--show-output','--test-threads=1']))
    need(len(core)==2 and len(raws)==4 and core[0]==core[1]==old['coreMarkers']and all(x==old['rawMarkers']for x in raws),'all six actual current healthy marker groups literal prior')
    need(len(newCore)==2 and newCore[0]==newCore[1] and len(newRaw)==4 and all(v==newRaw[0]for v in newRaw),'all six actual desired cross-profile markers literal')
    cp=newCore[0];rp=newRaw[0];ret=old['rawMarkers']['healthy'];owned=rp['owned']
    need(all(owned[k]==ret[k]for k in ('packets','frame','depth','glb'))and cp['limits']==rp['limits']and all(rp['denials'][k]==cp['denials'][k]for k in cp['denials']),'current exact same-host PCD and prior raw render/depth/GLB and all typed denials')
    packets=g['packet_rows'](owned['packets'])
    for tag in g['TAGS']:
        a=cp['xyz-'+tag];b=old['coreMarkers']['ref-'+tag]
        need(a['packet']==b['packet']==packets[tag].hex() and a['pcd']==b['pcd'],'all current and retained exact PCD native/raw position+RGB/owned bytes')
    for row in old['officialReceipt']['actual']['results']:need(row['positions']==packets[row['case']][20:80].hex(),'prior actual narrow official positions join current exact XYZ')
    return dict(allExact=True,oldNativeAndOfficialActualRetained=True,currentCoreProfiles=2,currentRawProfiles=4,healthy=6,desired=18,failed=0,noTestProjection=True,all36TypedDenials=True,allTenCaps=True,allCurrentNativeProfilesExact=True,oldHealthyRawExact=True,priorOfficialPositionsExact=True,newOfficialRuntime=False,previous=old,results=rec),out
def manifest(o,lane):dump(o/'manifest.json',dict(scope='R95 XYZ corrected '+lane,files=mm({n:b for n,b in files(o).items()if n!='manifest.json'})))
def replay_manifest(o,lane):
    d=files(o);need(load(d['manifest.json'])==dict(scope='R95 XYZ corrected '+lane,files=mm({n:b for n,b in d.items()if n!='manifest.json'})),'exact complete current raw manifest');return d
def run_native(r,o,native,official,tar,verify):
    if verify:
        p=source(r);d=replay_manifest(o,'native');need(load(d['source-pin.json'])==p and not d['final-status.txt'],'exact current actual unprojected source')
        old=prior_native(r,native,official,tar);v,k=current_native(r,o,d,old,p);k|={'source-pin.json','summary.json','manifest.json','final-status.txt','native-join.json'}
        need(set(d)==k and load(d['native-join.json'])==v and load(d['summary.json'])==dict(classification='no_gap_observed',failedGuards=[],lane='native'),'exact complete current native actual and pure joins')
        print('R95 XYZ corrected native actual hard PASS',len(d));return 0
    need(not o.exists()and not o.is_relative_to(r),'fresh isolated current evidence');o.mkdir(parents=True);rc=1
    try:
        p=source(r);dump(o/'source-pin.json',p);old=prior_native(r,native,official,tar);v,_=current_native(r,o,None,old,p);dump(o/'native-join.json',v)
        need(source(r)==p,'literal final current source');dump(o/'summary.json',dict(classification='no_gap_observed',failedGuards=[],lane='native'));rc=0
    except Exception as ex:dump(o/'summary.json',dict(classification='inconclusive',failedGuards=[str(ex)],lane='native',type=type(ex).__name__));(o/'failure-traceback.txt').write_text(traceback.format_exc())
    finally:(o/'final-status.txt').write_bytes(git(r,'status','--porcelain','--untracked-files=all'));manifest(o,'native')
    return rc
def current_web(r,e,node,setup,o,rows,p):
    g=guard(r);old,priorjoin=prior_node(r,node,setup);sdk=(e/'sdk.log').read_bytes();se=(e/'sdk.exit').read_bytes();npm=(e/'npm-consumer.log').read_bytes();ne=(e/'npm-consumer.exit').read_bytes()
    need(se==ne==b'0\n','one actual shared source SDK and canonical package producer success')
    spec=sdk.decode();ins=npm.decode();names=[x[1]for l in spec.splitlines()if (x:=re.fullmatch(r'[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)',l))]
    need(len(names)==len(set(names))==915,'exact current whole 915 source named tests')
    sr=g['web'](spec,'',0,'corrected','spec')
    blocks=[m.group(0)for m in re.finditer(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',ins)]
    need(len(blocks)==72 and sum(len(re.findall(r'(?m)^ok \d+ - [^\n]+$',b))for b in blocks)==547 and all(not re.search(r'(?m)^not ok ',b)for b in blocks),'actual installed72 blocks/547 pass')
    match=[b for b in blocks if 'CPU: R95 retained PCD PLY point controls'in b];need(len(match)==1,'sole owned installed XYZ TAP8 block');pk=g['web'](match[0],'',0,'corrected','tap')
    a,b=sr['markers'],pk['markers'];need(a==b and len(a)==8 and sr['passed']==pk['passed']==8,'all8 actual source and installed raw rows exact')
    controls=lambda rows:[x for x in rows if x['case']=='healthy']
    need(controls(a)==controls(old)and H(C(controls(a)))=='e9b61f5e4560e3539af0c9a0b1dd6208a0ef904d7c3da61de89c956277b9a148'and H(C(old))=='db70a7444bb21342fd9eee6bc265dd439850a11a84510754e06309615ebb5ae6'and H(C(a))=='87cc00892889a69f63ae618fae22fb8883f46b36980a2132600486f0de491543','actual current exact old retained reference and independent projected authored desired')
    prefix='R95_XYZ_WEB ';st=[l.removeprefix(prefix)for l in spec.splitlines()if l.startswith(prefix)];it=[l.removeprefix('# '+prefix)for l in match[0].splitlines()if l.startswith('# '+prefix)];need(st==it and len(st)==8,'literal current logical raw marker texts')
    ar=(e/'npm/tria-rs-web-1.0.0.tgz').read_bytes();report=(e/'npm/web-package-report.json').read_bytes();rp=load(report);em=(e/'sdk-emission.json').read_bytes();emj=load(em);members={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode='r:gz')as t:
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith('package/'),'regular canonical package');n=x.name[8:];safe(n);need(n.casefold()not in {k.casefold()for k in members},'distinct package names');b=t.extractfile(x).read();need(len(b)==x.size,'complete canonical tar extent');members[n]=M(b)
    need(len(members)==70 and rp['archiveBytes']==len(ar)and rp['archiveSha256']==H(ar)and {x['path']:dict(bytes=x['bytes'],sha256=x['sha256'])for x in rp['files']}==members and emj['compiler']==rp['toolchain']['typescript']=='Version 6.0.2','one actual canonical package/report/compiler')
    types=dict(fixtureSha256=H((r/T).read_bytes()),resolutions=['Bundler','NodeNext']);need(all(ins.splitlines().count('Packed strict declarations passed: '+m)==1 for m in types['resolutions']),'actual packed strict both modes and exact fixture')
    witness=dict(sourceFixtureSha256='99219a957065840e459ef0ce624b6978a8fc24f5b06ffcdbe85124482c79a821',installedFixtureSha256='763b54a82b9f1a2bfb67f1796101c15b9d874b5d8dbe23cb73e0860ebe5ec936',literalReplacements=6,inverseExact=True,tests=8,markers=a,markerRowsSha256=H(C(a)),rawMarkerSha256=H('\n'.join(it).encode()),allEightExact=True,retainedOldReferenceExact=True,bothCpuCapableEntries=True,ownedLocalXyzPointGeometry=True,exactOrderedPcdReferenceBytes=True,all36TypedDenials=True,allTenCapCases=True,ordinaryBackingBeforeRawCopy=True,noCoercionOrIdConsumption=True,sourceByteLimit=8388608,physicalLineLimit=4096,pointCountLimit=250000,types=types)
    need(rp['xyzImportWitness']==witness and H((r/F).read_bytes())==witness['sourceFixtureSha256'],'actual canonical packed XYZ witness exact')
    k=tools(r,o,rows,'web');strict={};compiler=r/'packages/tria-web/node_modules/typescript/bin/tsc'
    for mode,module in [('Bundler','ESNext'),('NodeNext','NodeNext')]:
        n='source-type-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[],paths={'@tria-rs/web':[str(r/'packages/tria-web/src/index.ts')],'@tria-rs/web/gpu':[str(r/'packages/tria-web/src/gpu.ts')]}),files=[str(r/T)])
        record(o,rows,n+'.json',cfg);b,e0,c=capture(o,rows,n,['node',compiler,'--project',o/(n+'.json'),'--pretty','false'],r);v=g['types'](b.decode(),e0.decode(),c,'corrected');record(o,rows,n+'.receipt.json',v);k|=keys(n)|{n+'.json',n+'.receipt.json'};strict[mode]=dict(config=M((o/(n+'.json')).read_bytes()),receipt=M((o/(n+'.receipt.json')).read_bytes()),actual=v)
    need(source(r,True)==p,'exact current source after focused declaration-only checks')
    return dict(allExact=True,sourceTests=8,installedTests=8,oldActualWholeSharedNodeFailureRetained=True,oldXyzScopedActualSuccess=True,allEightRawSourceInstalledExact=True,oldHealthyExact=True,markers=a,markerRowsSha256=H(C(a)),sourceRawMarkerSha256=H('\n'.join(st).encode()),installedRawMarkerSha256=H('\n'.join(it).encode()),sourceStrictModes=strict,installedStrictModes=types['resolutions'],installedStrict=types,priorSetup=priorjoin['priorSetup'],priorNode=priorjoin['priorNode'],priorActual=priorjoin,packageMembers=70,canonicalArchive=M(ar),canonicalReport=M(report),sourceFixture=M((r/F).read_bytes()),typeFixture=M((r/T).read_bytes()),sourceSdkLog=M(sdk),sourceSdkExit=M(se),installedNpmLog=M(npm),installedNpmExit=M(ne),installedTap=M(match[0].encode()),sdkEmission=M(em),noNewOwnerBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,allFourStrictPassed=True),k
def run_web(r,e,node,setup,verify):
    o=e/'xyz-import'
    if verify:
        p=source(r,True);d=replay_manifest(o,'web');need(load(d['source-pin.json'])==p,'exact actual current source/generation')
        v,k=current_web(r,e,node,setup,o,d,p);k|={'source-pin.json','xyz-import-join.json','manifest.json'}
        need(set(d)==k and load(d['xyz-import-join.json'])==v,'exact complete current own Web raw hard replay');print('R95 XYZ corrected Web actual hard PASS',len(d));return 0
    need(not o.exists(),'fresh owner evidence only');o.mkdir(parents=True);rc=1
    try:
        p=source(r,True);dump(o/'source-pin.json',p);v,_=current_web(r,e,node,setup,o,None,p);dump(o/'xyz-import-join.json',v);rc=0
    except Exception as ex:dump(o/'failure.json',dict(classification='inconclusive',type=type(ex).__name__,error=str(ex)));(o/'failure-traceback.txt').write_text(traceback.format_exc())
    finally:manifest(o,'web')
    return rc
def main():
    a=argparse.ArgumentParser();a.add_argument('mode',choices=('source','run-native','verify-native','run-web','verify-web'))
    for n in ('repo','out','old-native','old-official','tar','old-node','old-setup','evidence'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve()
    if v.mode=='source':print(json.dumps(source(r),sort_keys=True));return
    if v.mode.endswith('native'):raise SystemExit(run_native(r,v.out.resolve(),v.old_native.resolve(),v.old_official.resolve(),v.tar.resolve(),v.mode.startswith('verify')))
    raise SystemExit(run_web(r,v.evidence.resolve(),v.old_node.resolve(),v.old_setup.resolve(),v.mode.startswith('verify')))
if __name__=='__main__':main()
