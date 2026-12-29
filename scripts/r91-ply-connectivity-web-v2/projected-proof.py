#!/usr/bin/env python3
"""R91 scoped corrected PLY actual proof, one shared Web/pack producer."""
import argparse,hashlib,io,json,os,re,runpy,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path('scripts/r91-ply-connectivity-corrected');ROOT_GUARD=Path('scripts/r91-corrected-root/verify.sh');HOST=Path('/home/runner/work/tria-rs/tria-rs');OLD_WORK=Path('/home/runner/work/_temp/r91-ply-old-native-work')
F=Path('packages/tria-web/test/r91-ply-connectivity.test.mjs');G=Path('scripts/verify-r91-ply-connectivity.py')
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));C=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode();J=lambda v:(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(rows):
        d={}
        for k,v in rows:need(k not in d,'duplicate JSON '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def mm(d):return {n:M(b)for n,b in sorted(d.items())}
def safe(n):
    p=PurePosixPath(n);need(not p.is_absolute()and p.as_posix()==n and '\\'not in n and all(x not in ('','.','..')for x in n.split('/')),'safe evidence path '+n)
def files(p):
    d={}
    for x in sorted(p.rglob('*')):
        need(not x.is_symlink()and x.resolve()==x,'regular exact evidence')
        if x.is_file():n=x.relative_to(p).as_posix();safe(n);d[n]=x.read_bytes()
        else:need(x.is_dir(),'regular evidence directory')
    need(len(d)==len({n.casefold()for n in d}),'distinct evidence names');return d
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def status(r,web):
    s=git(r,'status','--porcelain=v1','--untracked-files=all').decode().splitlines();known=set(L((r/HERE/'source-pins.json').read_bytes())['webGeneratedPaths'])
    need(all(x.startswith(' M ')and x[3:]in known for x in s)if web else not s,'only known generated Web output may differ; native clean')
    return s
def source(r,web=False):
    p=L((r/HERE/'source-pins.json').read_bytes());need(p['status']=='BOUND','never execute unbound owner helper')
    names=('acceptedMain','canonical','preformat','normalized');vs=[p[k]for k in names];need(all(re.fullmatch('[0-9a-f]{40}',v[k])for v in vs for k in ('commit','tree')),'all exact source identities')
    h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();chain=[v['commit']for v in vs]+[h]
    for v in vs:need(git(r,'rev-parse',v['commit']+'^{tree}').decode().strip()==v['tree'],'literal source tree')
    for a,b in zip(chain,chain[1:]):need(git(r,'show','-s','--format=%P',b).decode().strip()==a,'sole exact source lineage')
    f=p['formatter'];need(type(f['run'])is int and type(f['artifact'])is int and all(re.fullmatch('[0-9a-f]{64}',f[k])for k in ('receiptSha256','rowsSha256'))and H((r/f['rowsPath']).read_bytes())==f['rowsSha256'],'admitted exact root formatter rows')
    base,can,pre,norm=chain[:4];need(set(p['canonicalFixtures'])==set(p['normalizedFixtures'])and len(p['canonicalFixtures'])==4,'exact frozen four fixture origin and normalized digest')
    for n,v in p['canonicalFixtures'].items():need(M(direct(r,can,n))==v and direct(r,pre,n)==direct(r,can,n),'literal original fixture before formatter')
    for n,v in p['normalizedFixtures'].items():need(M(direct(r,norm,n))==v and direct(r,norm,n)==direct(r,h,n)==(r/n).read_bytes(),'exact admitted formatted fixture')
    need(set(p['currentInputs'])==set(p['oldRetainedInputs'])|set(p['canonicalFixtures'])|set(p['productPaths']),'complete owner input closure')
    for n,v in p['oldRetainedInputs'].items():need(M(direct(r,base,n))==v and direct(r,base,n)==direct(r,can,n),'exact previous old input')
    for n,v in p['currentInputs'].items():
        b=direct(r,norm,n);need(M(b)==v and b==direct(r,h,n),'exact normalized current input '+n)
        if not web or n not in p['webGeneratedPaths']:need((r/n).read_bytes()==b,'literal current source '+n)
    need(M((r/HERE/'prior-pins.json').read_bytes())==p['priorPins'] and M((r/HERE/'prior-proof.py').read_bytes())==p['priorProof'],'literal exact previous original raw scope and approved pure comparison source')
    return dict(head=h,tree=t,postWeb=web,checkoutStatus=status(r,web),**p)
def setup(r):
    o=runpy.run_path(str(r/HERE/'prior-proof.py'),run_name='r91_ply_pure_prior');g=runpy.run_path(str(r/G),run_name='r91_ply_frozen_guard');p=L((r/HERE/'prior-pins.json').read_bytes());return o,g,p
def prior_archive(p,kind,folder):
    d=files(folder);need(mm(d)==p['origin'][kind]['members'],'literal all admitted old expanded members '+kind)
    if kind=='setup':need(L(d['manifest.json'])['files']==mm({n:b for n,b in d.items()if n!='manifest.json'}),'exact old setup manifest')
    else:need(L(d['manifest.json'])==dict(lane=kind,files=mm({n:b for n,b in d.items()if n!='manifest.json'}))and d['final-status.txt']==b''and L(d['source-pin.json'])==p['source'],'exact old source and raw manifest '+kind)
    return d
def prior_native(r,o,g,p,folder,official,tar):
    old=prior_archive(p,'native',folder);ref=prior_archive(p,'official',official)
    def trap(*a,**kw):raise AssertionError('old runtime not authorized')
    glob=o['native_result'].__globals__;prev_guard,prev_capture=glob['guard'],glob['capture'];glob['guard']=lambda _:g;glob['capture']=trap
    try:v,keys=o['native_result'](HOST,folder,OLD_WORK,old)
    finally:glob['guard']=prev_guard;glob['capture']=prev_capture
    keys.update(('source-pin.json','summary.json','manifest.json','final-status.txt'));need(set(old)==keys and v==p['nativeActual']and L(old['summary.json'])==dict(lane='native',classification='confirmed_guarded_red',failedGuards=[],**v),'exact complete prior native raw archived replay via sanctioned JSON byte comparison')
    b=tar.read_bytes();need(M(b)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'single shared exact current r188 tar')
    reference=g['official'](ref['oracle.stdout'].decode(),ref['oracle.stderr'].decode(),int(ref['oracle.exit']),b);need(J(reference)==ref['oracle.receipt.json']and L(ref['official-source.json'])==reference['source'] and L(ref['summary.json'])==dict(lane='official',classification='official_positive_reference',failedGuards=[],actualPositive=3,source=reference['source'],noMalformedOrStripOrRendererParity=True),'genuine old official positive replay, immutable source and fixture, no new official runtime')
    return old,dict(allExact=True,oldNativeOriginalProviderFailureRetained=True,oldNativeProducerComplete=True,oldSupplementalPureReplay=True,oldNative=p['origin']['native']['archive'],oldOfficial=p['origin']['official']['archive'],oldIndependent=p['independentActual'],native=v,official=reference,newOfficialRuntime=False,newOldRuntime=False)
def prior_node(o,g,p,node,setupfolder):
    old=prior_archive(p,'node',node);s=prior_archive(p,'setup',setupfolder);q=p['priorWebShared'];need(L(s['prior-fresh-verified.json'])==q and L(s['setup-join.json'])==dict(allExact=True,prior=q,compiler='Version 6.0.2',oneLockedInstall=True,newWebBuild=False,newPack=False)and L(s['summary.json'])==dict(lane='setup',classification='no_gap_observed',failedGuards=[]),'old genuine shared setup and prior99/70')
    need(L(old['prior-package.json'])==q and L(old['installed-before.json'])==q['priorPackageFiles']==L(old['installed-after.json']) and L(old['shared-setup-join.json'])==dict(source=dict(bytes=8842,sha256=p['source']['priorSharedVerifierSha256']),allSharedSetupExact=True,setupMembers=mm(s),prior=q),'exact old mounted package before/after and shared source')
    rows={}
    for n in ('source','installed'):
        v=g['web'](old[n+'.stdout'].decode(),old[n+'.stderr'].decode(),int(old[n+'.exit']),'old','tap');need(J(v)==old[n+'.receipt.json'],'literal old actual source/installed proof '+n);rows[n]=v
    need(rows['source']['markers']==rows['installed']['markers'] and rows['source']['names']==rows['installed']['names'] and H(C(rows['source']['markers']))==p['oldNodeRowsDigest'],'full84 actual old raw source/installed identity')
    need(L(old['node-join.json'])==dict(allExact=True,sourceAndInstalledHealthy=2,sourceAndInstalledIntentionalRed=4,actualRawMarkers=84,oldMalformedAcceptedPerSourceOrInstalled=56,installedBeforeAfterExact=True,sharedPriorVerified=True,noNewAbi=True,noFocusedTypeFixture=True,newWebBuild=False,newPack=False,results=rows),'literal exact original old Node join')
    return rows['source']['markers'],dict(allExact=True,oldNode=p['origin']['node']['archive'],oldSetup=p['origin']['setup']['archive'],oldIndependent=p['independentActual'],oldSourceInstalledRawDigest=p['oldNodeRowsDigest'],oldActualSourceAndInstalledEach=dict(passed=2,failed=4,oldMalformedAccepted=56),priorPackageMembers=70,priorRawMembers=99,oldNativeOriginalProviderFailureRetained=True,newOldRuntime=False)
def exact_receipt(o,rows,name,v):
    b=J(v)
    if rows is None:(o/name).write_bytes(b)
    else:need(rows[name]==b,'exact canonical current receipt '+name)
    return M(b)
def native_result(r,out,work,oldfolder,official,tar,rows):
    o,g,p=setup(r);old,pr=prior_native(r,o,g,p,oldfolder,official,tar);keys=set(o['check_tools'](r,out,rows,'native'));exact_receipt(out,rows,'prior-join.json',pr);keys.add('prior-join.json');all_current={};summaries={}
    for profile in ('debug','release'):
        folder=out/profile
        if rows is None:folder.mkdir()
        rr=None if rows is None else files(folder);results={};digests={}
        for suite in o['SUITES']:
            a,b,c=o['execute_or_replay'](r,folder,rr,suite,o['argv'](profile,suite,work));v=g['native'](a.decode(),b.decode(),c,'corrected')if suite=='r91_ply_connectivity'else o['retained'](a,b,c,suite);digests[suite]=exact_receipt(folder,rr,suite+'.receipt.json',v);results[suite]=v;prior=L(old[profile+'/'+suite+'.receipt.json'])
            if suite!='r91_ply_connectivity':need(v['names']==prior['names']and v['rawMarkers']==prior['rawMarkers'],'all actual old retained named/raw exact '+suite)
            else:
                need(v['passed']==3 and v['failed']==0 and v['oldMissing']==0,'all three genuine corrected native tests')
                for k in ('R91_PLY_HEALTHY','R91_PLY_ATTRIBUTES','R91_PLY_RETAINED_DENIAL'):need(v['markers'][k]==prior['markers'][k],'literal exact native healthy and prior errors '+k)
                for n,desired in v['markers']['R91_PLY_DESIRED'].items():need(all(desired[k]==prior['markers']['R91_PLY_DESIRED'][n][k]for k in ('case','wire','legacy_packet')),'exact old malformed wire and unbounded packet retained '+n)
            keys.update(profile+'/'+suite+x for x in ('.stdout','.stderr','.exit','.command.json','.receipt.json'))
        need(sum(results[n]['passed']for n in o['RET'])==31,'all existing retained native tests');all_current[profile]=results;summaries[profile]=digests
    for suite in o['RET']:need(all_current['debug'][suite]['names']==all_current['release'][suite]['names']and all_current['debug'][suite]['rawMarkers']==all_current['release'][suite]['rawMarkers'],'literal retained across profiles')
    a,b=(all_current[x]['r91_ply_connectivity']for x in ('debug','release'));need(a['markers']==b['markers']and a['names']==b['names'],'complete current40 raw across native profiles')
    comp=dict(allExact=True,priorPerProfile=dict(passed=32,failed=2,oldMissing=14),currentPerProfile=dict(passed=34,failed=0,retainedPassed=31,currentPassed=3,currentMissing=0),profiles=summaries,oldNativeOriginalProviderFailureRetained=True,legacyMalformedPacketExact=True,allRetainedNamesAndRawExact=True,allCurrentMarkersExactAcrossProfiles=True,newOfficialRuntime=False,newOldRuntime=False)
    exact_receipt(out,rows,'native-comparison.json',comp);keys.add('native-comparison.json');return comp,keys
def project_source_spec(raw):
    # Supplemental verifier-only scope projection. Keep full original logs immutable.
    # First validate the complete shared source suite and exact other-owner names.
    need(raw.endswith(b'\n')and b'\r'not in raw,'literal complete source spec newline transport')
    lines=raw.decode().splitlines(keepends=True);need(''.join(lines).encode()==raw,'literal source spec decode inverse')
    names=[];r91=[];others=[]
    sdk_titles=('existing parallel authored part getters and exact pixels','one aligned owned part packet includes hidden and zero-mask parts','live attachment edits preserve old owned snapshots','strict primitive caps stale IDs and malformed packet ownership')
    ply_titles=('retained PLY typed connectivity and ordinary geometry','wrapper malformed selected connectivity is atomic','raw malformed selected connectivity is atomic')
    entries=('CPU','GPU-capable CPU')
    sdk_names=[e+': R91 '+t for e in entries for t in sdk_titles];ply_names=[e+': R91 '+t for e in entries for t in ply_titles]
    for i,line in enumerate(lines):
        m=re.fullmatch(r'[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)\n',line)
        if m is None:continue
        n=m[1];names.append(n)
        if re.fullmatch(r'(?:CPU|GPU-capable CPU): R91 .+',n):
            r91.append(n)
            if n in sdk_names:others.append((i,n,line))
    for k,v in (('tests',851),('suites',0),('pass',851),('fail',0),('cancelled',0),('skipped',0),('todo',0)):
        prefix='ℹ '+k+' ';need([t for t in lines if t.startswith(prefix)]==[prefix+str(v)+'\n'],'exact full source actual outcome '+k)
    need(len(names)==len(set(names))==851 and r91==sdk_names+ply_names and [n for _,n,_ in others]==sdk_names and len(others)==8,'exact all851 source named and ordered14 shared R91 successes')
    prior=[n for n in names if n not in r91];need(len(prior)==837 and H(C(prior))=='151bbf638e3997f47c4c39a1d31b30f8ebea0388d00e0269bd74eefcbb710a2e','literal all837 previous named source outcomes')
    skip={i for i,_,_ in others};kept=[line for i,line in enumerate(lines)if i not in skip];inverse=kept.copy()
    for i,n,line in others:inverse.insert(i,line)
    projected=''.join(kept);need(''.join(inverse).encode()==raw and len(skip)==8 and len(lines)==len(kept)+8,'remove only eight exact foreign success lines; inverse bytes exact')
    return projected,dict(original=M(raw),projected=M(projected.encode()),inverse=M(''.join(inverse).encode()),all851Named=True,prior837NamedSha256=H(C(prior)),ordered14Names=r91,removedOnlyExactOtherOwnerSuccessLines=[dict(index=i,name=n,line=line,raw=M(line.encode()))for i,n,line in others],rawOriginalUnmodified=True)
def current_web(r,e,node,setupfolder):
    o,g,p=setup(r);old,pr=prior_node(o,g,p,node,setupfolder);sdk=(e/'sdk.log').read_bytes();se=(e/'sdk.exit').read_bytes();npm=(e/'npm-consumer.log').read_bytes();ne=(e/'npm-consumer.exit').read_bytes();need(se==ne==b'0\n','actual one source SDK and canonical package process success')
    projected,spec_projection=project_source_spec(sdk);source_rows=g['web'](projected,'',0,'corrected','spec')
    blocks=[m.group(0)for m in re.finditer(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',npm.decode())if 'CPU: R91 retained PLY typed connectivity and ordinary geometry' in m.group(0)];need(len(blocks)==1,'only one actual packed PLY six-test TAP block');packed=g['web'](blocks[0],'',0,'corrected','tap');a,b=source_rows['markers'],packed['markers'];need(a==b and source_rows['names']==packed['names']and len(a)==84,'literal actual current source and packed rows')
    def projection(rows,kinds):return [x for x in rows if x['case']in kinds]
    ret=projection(a,('healthy','retained-denial','control'));term=[{k:x[k]for k in ('entry','route','packet','frame','glb','scene')}for x in a if x['case']=='terminal'];ids=[{k:x[k]for k in ('entry','route','name','wire')}for x in a if x['case']=='desired'];need(ret==projection(old,('healthy','retained-denial','control')) and term==[{k:x[k]for k in ('entry','route','packet','frame','glb','scene')}for x in old if x['case']=='terminal']and ids==[{k:x[k]for k in ('entry','route','name','wire')}for x in old if x['case']=='desired'],'all literal old retained and desired wire identities')
    need([H(C(x))for x in (ret,term,ids)]==[p['retainedRowsDigest'],p['terminalSeedDigest'],p['desiredIdentityDigest']],'exact independently admitted raw old digest projections')
    ar=(e/'npm/tria-rs-web-1.0.0.tgz').read_bytes();report=(e/'npm/web-package-report.json').read_bytes();rp=L(report);em=(e/'sdk-emission.json').read_bytes();members={}
    with tarfile.open(fileobj=io.BytesIO(ar),mode='r:gz')as t:
        for x in t:
            safe(x.name);need(x.isfile()and x.name.startswith('package/'),'canonical regular package member');n=x.name[8:];need(n.casefold()not in {k.casefold()for k in members},'distinct package member');v=t.extractfile(x).read();need(len(v)==x.size,'exact tar extent');members[n]=M(v)
    need(len(members)==70 and rp['archiveBytes']==len(ar)and rp['archiveSha256']==H(ar)and {x['path']:dict(bytes=x['bytes'],sha256=x['sha256'])for x in rp['files']}==members,'exact current package70 and report')
    w=rp['plyConnectivityWitness'];want=dict(sourceFixtureSha256='b5e736f4979851226c434d079569a6725168c75810fb5aba330be46ae69ef0f5',installedFixtureSha256='8f6c5188ae69fc3840dfb87d835ade7ba34aa53af25ee668fa995e96ed5ceb4c',literalReplacements=6,inverseExact=True,tests=6,markers=a,markerRowsSha256=H(C(a)),all84Exact=True,actualRetainedOldExact=True,desiredTypedDenials=56,atomicNoIdConsumed=True,bothCpuCapableEntries=True,noNewAbiOrTypeFixture=True);need(w==want,'literal canonical package installed witness')
    return dict(allExact=True,sourceSpecProjection=spec_projection,sourceTests=6,installedTests=6,currentRawRows=84,oldMalformedAcceptedPerRun=56,currentTypedDenialsPerRun=56,atomicNoIdConsumed=True,priorActualRetainedExact=True,priorNode=pr,ownerFixture=M((r/F).read_bytes()),sourceSdkLog=M(sdk),sourceSdkExit=M(se),installedNpmLog=M(npm),installedNpmExit=M(ne),installedTap=M(blocks[0].encode()),canonicalArchive=M(ar),canonicalReport=M(report),sdkEmission=M(em),packageMembers=70,rawRows=a,rawRowsSha256=H(C(a)),noNewAbi=True,noFocusedTypeFixture=True,newWebRuntimeByOwner=False,newPackByOwner=False)
def run_native(r,o,w,native,official,tar,verify):
    if verify:
        rows=files(o);need(L(rows['manifest.json'])==dict(lane='native',files=mm({n:b for n,b in rows.items()if n!='manifest.json'}))and rows['final-status.txt']==b'','exact complete current archive manifest');p=source(r);need(L(rows['source-pin.json'])==p,'exact current source');v,keys=native_result(r,o,w,native,official,tar,rows);keys.update(('source-pin.json','summary.json','manifest.json','final-status.txt'));need(set(rows)==keys and L(rows['summary.json'])==dict(classification='no_gap_observed',lane='native',failedGuards=[],**v),'complete corrected actual hard join');print('R91 PLY corrected native PASS',len(rows));return 0
    need(not o.exists()and not w.exists()and not o.is_relative_to(r)and not w.is_relative_to(r),'isolated current native evidence/work');o.mkdir(parents=True);rc=1
    try:
        p=source(r);(o/'source-pin.json').write_bytes(J(p));v,_=native_result(r,o,w,native,official,tar,None);need(not status(r,False),'clean after native');(o/'summary.json').write_bytes(J(dict(classification='no_gap_observed',lane='native',failedGuards=[],**v)));rc=0
    except Exception as ex:(o/'summary.json').write_bytes(J(dict(classification='inconclusive',lane='native',error=str(ex),type=type(ex).__name__)))
    finally:(o/'final-status.txt').write_bytes(git(r,'status','--porcelain=v1','--untracked-files=all'));(o/'manifest.json').write_bytes(J(dict(lane='native',files=mm({n:b for n,b in files(o).items()if n!='manifest.json'}))))
    print((o/'summary.json').read_text(),end='');return rc
def run_web(r,e,node,setupfolder,verify):
    o=e/'ply-connectivity'
    if verify:
        p=source(r,True);v=current_web(r,e,node,setupfolder);data={'source-pin.json':J(p),'ply-connectivity-join.json':J(v)}
        rows=files(o);need(rows==data|{'manifest.json':J(dict(lane='web',files=mm(data)))},'exact current canonical Web owner mandatory join');print('R91 PLY corrected shared Web PASS',len(rows));return
    need(not o.exists(),'fresh owner Web evidence');o.mkdir(parents=True)
    try:
        p=source(r,True);(o/'source-pin.json').write_bytes(J(p));v=current_web(r,e,node,setupfolder);(o/'ply-connectivity-join.json').write_bytes(J(v));print('R91 PLY actual current shared Web observer PASS')
    except Exception as ex:
        (o/'failure.json').write_bytes(J(dict(classification='inconclusive',error=str(ex),type=type(ex).__name__)));raise
    finally:(o/'manifest.json').write_bytes(J(dict(lane='web',files=mm({n:b for n,b in files(o).items()if n!='manifest.json'}))))
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('source','run-native','verify-native','run-web','verify-web'))
    for n in ('repo','out','work','old-native','old-official','tar','evidence','old-node','old-setup'):p.add_argument('--'+n,type=Path,required=n=='repo')
    a=p.parse_args();r=a.repo.resolve()
    if a.mode=='source':print(json.dumps(source(r),sort_keys=True));return
    if a.mode.endswith('native'):sys.exit(run_native(r,a.out.resolve(),a.work.resolve(),a.old_native.resolve(),a.old_official.resolve(),a.tar.resolve(),a.mode=='verify-native'))
    run_web(r,a.evidence.resolve(),a.old_node.resolve(),a.old_setup.resolve(),a.mode=='verify-web')
if __name__=='__main__':main()
