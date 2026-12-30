#!/usr/bin/env python3
"""R99 V3 branch Web continuation: archived V2 actual source/installed, two missing source strict modes only."""
import argparse,hashlib,json,re,runpy,sys
from pathlib import Path
O='scripts/r99-static-branch-glb-web-v3'
R2='scripts/r99-static-branch-glb-web-v2'
ROOT='scripts/r99-corrected-web-v3-root'
RAW='scripts/r99-fresh-web-v3-host/prior-v2-pins.json'
V2='d6205a077d1d6d554e95f022eb1c94cebb3f0fea';V2T='2d46839422a85daba25809d6090639ae76651d60'
EFF='7d5ea823dae4e9b13504e534f7d733b9bc513a86';ET='9a46840a755479ec376ce44d00d0ef32a0ea6b10'
V1='cc209b00adf96bc1c4e0b9d8a8f8db138bfc0e2d';V1T='dacc864d9077902f1788f778b2bea8fd0eff9219'
NORM='916587ac3300eec4c49d3545fce81a18abf43c7e';NORMT='60ae356d5767b4daca8448a2b410e373cda1d6ad'
ORIG='scripts/r99-static-branch-glb-corrected'
V2PREFIX='dist/r99-combined-fresh-web-v2/'
TP='r99-static-branch-glb.types.ts'
HP=dict(bytes=25165,sha256='074a43999de43c9474fbf32da0aab15cabb3c5464ced451bbefc7e4941582d96')
SP=dict(bytes=203944,sha256='3363051cdd7be8accdf412577eb8be632ad2f30659360cb365fa1ce061bc879e')
P2=dict(bytes=4584,sha256='c1e3d4b6b5a4dbc8889ca324219ce5af54f065ecf32ea999e2db595c9f11aa45')
I2=dict(bytes=58318,sha256='542f7845d69b104036a7104ace8577d94541336163fdc9dee91f8f9f0cda60ff')
I1=dict(bytes=46834,sha256='ed02be812112828f90434d5816b9b4690614dee0d3d066118ea50503e7a92eeb')
ROOTFILES={ROOT+'/verify.sh':dict(bytes=5423,sha256='4f7795a36b4dcf0adef8f3e0043a6b836e48416dbc1250bc0d0ff37d3dc7f46c'),
    ROOT+'/v2-actual-ledger.json':dict(bytes=1860,sha256='292d2a23663b32efff057fd34e2391988679de7e151de4247866d4ddfcad32d3'),
    RAW:dict(bytes=15675,sha256='00cb400c1b6980f32612be70cbc38a62d3bdeef5047daf888b81977620e6f0f7')}
TRANSPORT=dict(bytes=3734,sha256='66d3f6bed0bbfe81ca52d7c3619e32b306a3560a1a0298e93e25344d1e1e4e12')
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
D=lambda v:H(json.dumps(v,sort_keys=True,separators=(',',':')).encode())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def source(r,q,hydrated=True):
    head,tree=q['git'](r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    q['identity'](r,head,tree,[V2]);q['identity'](r,V2,V2T,[EFF]);q['identity'](r,EFF,ET,[NORM]);q['identity'](r,V1,V1T,[NORM])
    def hist(n,v,c=V2):
        b=(r/n).read_bytes();need(M(b)==v and b==q['direct'](r,c,n)==q['direct'](r,head,n),'literal historical '+n);return b
    hist(ORIG+'/proof.py',HP)
    old=q['load'](hist(ORIG+'/source-pins.json',SP))
    p=q['load'](hist(R2+'/source-pins.json',P2))
    d=q['load'](hist(R2+'/prior-v1-actual.json',I1))
    hist(R2+'/proof.py',dict(bytes=22404,sha256='6b9ed046dffd3becb5debc35e702dce4d17ca20cb0cd3e670b69adb7636c5b32'))
    need(p['effective']==EFF and p['effectiveTree']==ET and p['normalized']==NORM and p['normalizedTree']==NORMT and
         p['originalHelper']==V1 and p['originalPins']==SP and p['priorV1Actual']==I1,'original exact V2 source-only binding retained')
    ch=old['chain'];need(ch[0]==[NORM,NORMT]and len(old['current'])==1197 and len(old['generated'])==10,'exact original selected closure')
    for i,(c,t)in enumerate(ch):q['identity'](r,c,t,[ch[i+1][0]]if i+1<len(ch)else old['acceptedMainParents'])
    current=dict(old['current'])
    for n,v in p['changed'].items():need(v['before']==current[n],'original selected row delta');current[n]=v['after']
    current.update(p['added'])
    need(len(current)==1198 and D(current)==p['currentMapSha256']=='c5641cba4773594fd218a959a37104a52bed61d0cc3864625bf0873f6ee4c42c','exact complete V2 effective1198 selected scope')
    for n,v in current.items():
        b=(r/n).read_bytes();need(M(b)==v and b==q['direct'](r,EFF,n)==q['direct'](r,V2,n)==q['direct'](r,head,n),'unchanged effective source '+n)
    for n,v in {**p['rootV2Evidence'],**p['literalHistoricalFiles']}.items():hist(n,v)
    for n,v in ROOTFILES.items():need(M((r/n).read_bytes())==v==M(q['direct'](r,head,n)),'exact V3 root ledger/map '+n)
    need(M((r/O/'transport.py').read_bytes())==TRANSPORT==M(q['direct'](r,head,O+'/transport.py')),'exact approved reversible archive-only transport implementation')
    if hydrated:
        need(set(q['git'](r,'diff','--name-only','HEAD').decode().splitlines())==set(d['generated'])and
             all(M((r/n).read_bytes())==v for n,v in d['generated'].items()),'exact ten original actual generated carried only')
    else:
        need(not q['git'](r,'status','--porcelain','--untracked-files=all')and
             all(M((r/n).read_bytes())==v for n,v in old['generated'].items()),'exact clean pre-hydration generated')
    need(not q['git'](r,'ls-files','--others','--exclude-standard'),'no unrelated untracked source')
    h,_=q['historical'](r)
    need(h['allExact']and h['rootTerminalAll8Success']and len(h['priorSetup']['priorPackageFiles'])==70 and
         h['archives']['asset-node.zip']['rawMembers']==58 and h['archives']['shared-setup.zip']['rawMembers']==21 and
         h['archives']['asset-node.zip']['summary']==dict(classification='confirmed_guarded_red',failedGuards=[],lane='node'),
         'old independently admitted original guarded-red scope retained by exact digest')
    old_origin=dict(allExact=True,oldScopedActualSuccess=True,run=h['run'],independent=h['independent'],
        originalOldNode=h['archives']['asset-node.zip']['artifact'],originalOldSetup=h['archives']['shared-setup.zip']['artifact'],
        priorOldDigestCarryOnly=True,historicalOldRawNotReread=True,noOldRuntimeRepeated=True,oldPriorOriginal70Retained=True,
        allFourOldStrictMissingOnly=True,oldSourcePins=h['source']['sourcePins'])
    return dict(allExact=True,head=head,tree=tree,originalWebV2Helper=V2,originalWebV2Tree=V2T,effective=EFF,effectiveTree=ET,
        normalized=NORM,normalizedTree=NORMT,originalV2SourcePins=P2,originalV1SourcePins=SP,
        currentSourceCount=len(current),currentMapSha256=D(current),generatedTenCarriedExact=hydrated,
        originalV1WholeFailureRetained=True,originalV2WholeFailureRetained=True,
        rootV3Evidence=ROOTFILES,oldScopedOrigin=old_origin),old_origin,d
def statuses(s):
    lines=s.decode().splitlines()
    for k,v in (('tests',983),('suites',0),('pass',983),('fail',0),('cancelled',0),('skipped',0),('todo',0)):
        need([l for l in lines if l.startswith('ℹ '+k+' ')]==['ℹ '+k+' '+str(v)],'actual original V2 full source statuses '+k)
    rows=[m[1]for l in lines if(m:=re.fullmatch(r'^[ \t]*✔ (.+?) \([0-9.eE+-]+ms\)$',l))]
    need(len(rows)==983,'actual all983 source names')
    return rows
def archived(r,q,g,observe,s,d):
    pin=q['rd'](r/RAW);ledger=q['rd'](r/ROOT/'v2-actual-ledger.json')
    need(ledger['independent']['asset']==I2 and ledger['original']['conclusion']==pin['conclusion']=='failure'
         and [pin[k]for k in ('run','job','helper','tree')]==[52737205249,163221177479,V2,V2T]
         and pin['artifact']==ledger['original']['artifact']and pin['providerLog']==ledger['original']['log']
         and pin['canonicalArchive']==ledger['canonicalArchive']and pin['originalReportPresent']is ledger['originalReportPresent']is False,
         'exact root admitted original V2 actual partial, never whole success')
    old=s/'original-v2-shared';f=q['files'](old)
    expected={n.removeprefix(V2PREFIX):v for n,v in pin['archiveMembers'].items()if n.startswith(V2PREFIX)}
    need(len(expected)==63 and {n:M(b)for n,b in f.items()}==expected,'all 63 exact original V2 shared raw members')
    need(len(pin['archiveMembers'])==73 and all(M((r/n).read_bytes())==v==d['generated'][n]for n,v in pin['archiveMembers'].items()if n.startswith('packages/tria-web/wasm/')),'all ten literal original generated and 73 complete original member map')
    need(f['sdk.exit']==f['sdk-tee.exit']==f['npm-consumer-tee.exit']==b'0\n'and f['npm-consumer.exit']==b'1\n'
         and 'npm/web-package-report.json'not in f and not any(n.startswith(('static-branch-glb/','hierarchy-snapshot/'))for n in f),
         'original source exit0, original npm whole exit1, original report and owner focused modes never completed')
    sdk,npm=f['sdk.log'],f['npm-consumer.log'];names=statuses(sdk)
    need([n for n in names if n in g['TITLES']]==g['TITLES'],'all eight genuine original V2 source names')
    blocks=re.findall(rb'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',npm)
    need(len(blocks)==81 and npm.splitlines().count(b'TAP version 13')==81 and [b for b in blocks if b'# R99_BRANCH_WEB 'in b]==[blocks[-1]],'all original 81 TAP blocks and distinct final branch8')
    counts=[]
    for b in blocks:
        ls=b.decode().splitlines();c=int(re.search(rb'(?m)^# tests (\d+)$',b)[1]);counts.append(c)
        for k,v in (('tests',c),('pass',c),('fail',0),('suites',0),('cancelled',0),('skipped',0),('todo',0)):
            need([l for l in ls if l.startswith('# '+k+' ')]==['# '+k+' '+str(v)],'actual original installed outcomes')
        need([int(x)for x in re.findall(rb'(?m)^ok (\d+) - [^\n]+$',b)]==list(range(1,c+1))and not re.search(rb'(?m)^not ok ',b),'all actual original named installed positive')
    need(counts==pin['installed']['counts']and sum(counts)==615 and counts[-3:]==[8,4,8]and
         npm.splitlines().count(b'Packed strict declarations passed: Bundler')==npm.splitlines().count(b'Packed strict declarations passed: NodeNext')==1,
         'actual all615 installed and both original packed declaration modes')
    try:observe(blocks[-1].decode(),'tap')
    except json.JSONDecodeError as e:need(e.pos==66 and e.msg=='Unterminated string starting at','original frozen observer refusal reproduced')
    else:raise ValueError('original rejected TAP must remain rejected')
    t=runpy.run_path(str(r/O/'transport.py'),run_name='pure_exact_archived_transport')
    projected,projection=t['project'](blocks[-1],sdk)
    ls=npm.splitlines();sl=sdk.splitlines();tr=pin['transport']
    need(M(ls[tr['firstLineOneBased']-1])==tr['firstRaw']and M(ls[tr['secondLineOneBased']-1])==tr['secondRaw']
         and M(sl[tr['sourceLineOneBased']-1])==tr['sourceMarker']
         and M(ls[tr['firstLineOneBased']-1]+ls[tr['secondLineOneBased']-1].removeprefix(b'# '))==tr['projectedTap']and tr['inverseExact'],
         'original root exact global line/transport pins joined to block projection')
    a=observe(sdk.decode(),'spec');b=observe(projected.decode(),'tap')
    need(a==b and a['rawMarkerSha256']==d['sourceAssetObservation']['rawMarkerSha256']=='4740a025fbab9d666cddc744f52c449b3389cce64060c36a9a136fa819670e8e'
         and a['rawPhysicalMarkerSha256']==d['sourceAssetObservation']['rawPhysicalMarkerSha256']=='20693f55ed29495baefb1e0d1879f3f692e16941f9d405d69961cf6164776f65'
         and len(a['markers'])==len(a['rawGroups'])==8 and a['physicalMarkerRows']==25
         and t['payloads'](projected,True)==t['payloads'](sdk,False)==t['payloads'](f['original-v1-shared/sdk.log'],False),
         'all original V1 source and V2 genuine source+installed 8/25 literal before new focused strict')
    ar=q['rd'](s/'archived-witnesses.json');rep=q['rd'](s/'supplemental-package-report.json');w=ar['witnesses']['staticBranchGlbWitness']
    need(w==rep['staticBranchGlbWitness']and all(w[k]==v for k,v in a.items())and w['tests']==8 and w['literalReplacements']==6 and w['inverseExact']
         and w['sourceFixtureSha256']=='595840b109f1d73ca420526e2dad98be9ba4f60dff3a5fb111a186bc71cce250'
         and w['installedFixtureSha256']=='d70f5a4b17ea5b270f2320bd8f7fe615c5718fd0cc30d030d52c6f56cff7f4f7',
         'exact archived original actual witness and distinct new composed report')
    tp=H((r/'packages/tria-web/test'/TP).read_bytes())
    need(tp==w['sourceTypeFixtureSha256']==w['installedTypeFixtureSha256']=='8fa587a47bf160848fe05d0afed760caffc6e93094d0148377097e1b70ed20df'
         and w['types']==ar['strictTypes'][TP]==dict(fixtureSha256=tp,resolutions=['Bundler','NodeNext'])and w['typeLiteralReplacements']==0 and w['typeInverseExact'],
         'original V2 actual both installed strict modes for exact own fixture')
    need(ar['packageArchive']==M(f['npm/tria-rs-web-1.0.0.tgz'])==pin['canonicalArchive']and len(ar['packageFiles'])==70 and
         rep['evidenceProvenance'] and len([k for k in ar['witnesses']if k.endswith('Witness')])==81 and
         len([k for k in rep if k.endswith('Witness')])==83,'distinct supplemental report, original archive and actual + reconstructed witness counts')
    origin=dict(allExact=True,run=pin['run'],job=pin['job'],artifact=pin['artifact'],log=pin['providerLog'],rawMap=ROOTFILES[RAW],
                independentAssetPartial=I2,originalV2WholeFailureRetained=True,originalV2StandardReportAbsent=True,
                sourceTests=983,installedTests=615,installedTapBlocks=81,originalSourceExit=0,originalConsumerExit=1,
                sourceActualRunV2=True,installedActualRunV2=True,originalV2InstalledBothStrictModesCarriedExact=True,
                originalV1SourceAndV2SourceInstalledAllEight25Exact=True,exactTwoLineTransportInverse=True,
                rawMarkerSha256=a['rawMarkerSha256'],rawPhysicalMarkerSha256=a['rawPhysicalMarkerSha256'])
    return a,b,w,blocks[-1],projected,projection,origin,old
def join(r,q,g,observe,s,o,work,sp,old_origin,d,f=None):
    names=q['names'];expected={'source-pin.json','source-after.json','old-origin.json','prior-v2-origin.json','transport-receipt.json',
      'source.receipt.json','installed.receipt.json','installed-canonical.original.stdout','installed-canonical.projected.stdout',
      'static-branch-glb-join.json','summary.json','manifest.json'}
    def put(n,v):
        if f is None:q['dump'](o/n,v)
        else:need(q['load'](f[n])==v,'exact archived current '+n)
    def raw(n,b):
        if f is None:(o/n).write_bytes(b)
        else:need(f[n]==b,'exact archived raw '+n)
    a,b,w,original,projected,tr,origin,old=archived(r,q,g,observe,s,d)
    put('old-origin.json',old_origin);put('prior-v2-origin.json',origin);put('transport-receipt.json',tr)
    put('source.receipt.json',a);put('installed.receipt.json',b);raw('installed-canonical.original.stdout',original);raw('installed-canonical.projected.stdout',projected)
    if f is None:need(not work.exists()and not work.is_relative_to(r),'new isolated current focused strict work');work.mkdir(parents=True)
    pkg=r/'packages/tria-web';fixture=pkg/'test'/TP;compiler=pkg/'node_modules/typescript/bin/tsc';modes={}
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        n='source-type-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,
          module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[],
          paths={'@tria-rs/web':[str(pkg/'src/index.ts')],'@tria-rs/web/gpu':[str(pkg/'src/gpu.ts')]}),files=[str(fixture)])
        expected|=names(n)|{n+'.json',n+'.receipt.json'};put(n+'.json',cfg)
        if f is None:q['dump'](work/(n+'.json'),cfg)
        args=['node',compiler,'--project',work/(n+'.json'),'--pretty','false']
        raw0=q['cmd'](f,n,args,work)if f is not None else q['capture'](o,n,args,work)
        modes[mode]=g['types'](raw0[0].decode(),raw0[1].decode(),raw0[2],'corrected');put(n+'.receipt.json',modes[mode])
    need(source(r,q)[0]==sp,'unchanged exact source after only two genuinely new source strict commands');put('source-after.json',sp)
    prior_names={'originalSourceSdkLog':'sdk.log','originalSourceSdkExit':'sdk.exit','originalInstalledNpmLog':'npm-consumer.log',
       'originalInstalledNpmExit':'npm-consumer.exit','canonicalArchive':'npm/tria-rs-web-1.0.0.tgz','sdkEmission':'sdk-emission.json','originalV2Adoption':'adoption.json'}
    pr={k:M((old/n).read_bytes())for k,n in prior_names.items()}
    v=dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,sourceAndInstalledAllEightExact=True,
      allFourCurrentStrictPassed=True,originalWebV1WholeFailureRetained=True,originalWebV2WholeFailureRetained=True,
      originalWebV2ReportAbsentRetained=True,originalV1SourceAndV2SourceInstalledAllEight25Exact=True,exactTwoLineTransportInverse=True,
      oldScopedActualSuccess=True,allFourOldStrictMissingOnly=True,oldPriorOriginal70Retained=True,historicalOldRawNotReread=True,
      priorOldDigestCarryOnly=True,noNewSourceRuntime=True,noNewInstalledRuntime=True,noNewPack=True,noNewWasmBuild=True,
      noNewOwnerCompilerInstall=True,noNewOwnerBuild=True,noNewOwnerPack=True,sourceActualRunV2=True,installedActualRunV2=True,originalV2InstalledBothStrictModesCarriedExact=True,
      noNewInstalledStrictRuntime=True,noNewFocusedSourceRuntime=True,source=a,installed=b,currentCanonicalWitness=w,currentSupplementalReportWitness=w,
      sourceStrictModes=modes,installedStrict=w['types'],originalV2Origin=origin,transportProjection=tr,
      archivedWitnessReceipt=M((s/'archived-witnesses.json').read_bytes()),supplementalReport=M((s/'supplemental-package-report.json').read_bytes()),
      commonJoin=M((s/'common-join.json').read_bytes()),sharedAdoption=M((s/'adoption.json').read_bytes()),**pr)
    put('static-branch-glb-join.json',v)
    if f is not None:need(set(f)==expected,'exact complete current V3 owner raw inventory, only two new strict mode commands')
    return v
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('source','run','verify'))
    for n in ('repo','suite','out','work'):p.add_argument('--'+n,type=Path,required=n=='repo')
    v=p.parse_args();r=v.repo.resolve();pf=r/ORIG/'proof.py';need(M(pf.read_bytes())==HP,'original exact owner proof')
    q=runpy.run_path(str(pf),run_name='pure_original_branch_historical')
    sp,old,d=source(r,q,v.action!='source')
    if v.action=='source':print(json.dumps(sp,sort_keys=True));return
    g,observe=q['guards'](r);o=v.out.resolve();s=v.suite.resolve();work=v.work.resolve()
    cls=dict(classification='no_gap_observed',lane='web',failedGuards=[]);scope='R99 V3 branch Web original V2 actual raw plus two new focused source strict modes'
    def call(f=None):return join(r,q,g,observe,s,o,work,sp,old,d,f)
    if v.action=='verify':
        f=q['files'](o);need(q['load'](f['summary.json'])==cls and q['load'](f['source-pin.json'])==sp and
          q['load'](f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'}),'actual complete V3 scoped raw manifest')
        call(f);print(json.dumps(dict(allExact=True,lane='web',rawMembers=len(f),manifest=M(f['manifest.json'])),sort_keys=True));return
    need(not o.exists()and o.is_relative_to(s),'new isolated V3 owner evidence');o.mkdir(parents=True);rc=1;summary=cls
    try:q['dump'](o/'source-pin.json',sp);call();rc=0
    except Exception as e:summary=dict(classification='inconclusive',lane='web',failedGuards=[str(e)],type=type(e).__name__)
    finally:q['dump'](o/'summary.json',summary);q['dump'](o/'manifest.json',dict(scope=scope,files={n:M(b)for n,b in q['files'](o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
