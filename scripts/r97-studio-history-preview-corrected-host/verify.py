#!/usr/bin/env python3
"""R97 standalone Studio desired preview: sole fresh producer, complete prior actual raw, original failure retained."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,base64,gzip,json,os,re,stat,subprocess,sys,zipfile
D='scripts/r97-studio-history-preview-corrected-host';T='scripts/r97-studio-history-preview';SOURCE=D+'/source-pins.json'
V1_SEAL=D+'/old-v1-independent.json.gzip64';V2_SEAL=D+'/old-targeted-independent.json.gzip64'
V1_PIN={'bytes':87262,'sha256':'5b68cd5369d96c174787e8898718fd6747c099ced001ebae107206c2f06093af'}
V2_PIN={'bytes':232207,'sha256':'d8715ebbcca41e3679e6738bdd25e15fbb771ae4872757a064ecd928a7435121'}
V1_ZIP={'bytes':2989977,'sha256':'b4b1c6eeb4a5a6e7940443a55e48ee3335b144edf28ebb56965ace43b407cb57'}
V2_ZIP={'bytes':3791697,'sha256':'088eeee48599d6deee7c0c7f9edfbfb29749e471a47579ec463b7c734c9c93bf'}
V2_FROZEN_RECEIPT={'bytes':88952,'sha256':'b2d849969e321a1a48b8606d2cc19e2230667cc74790487104493a8377ace355'}
M='a6b6d623b1d6700176c7f730949b08021e738544';MT='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
CANON='88ace41b801359808e66e1edaa4e25cb85cf5848';CT='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
V1='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc';V1T='f833a50fee93eec2bcf4474f76c8895723b43ff9'
V2='cfecb17b3c4c1246246ded705afbc1ca6fe83a0e';V2T='0a482557bb92394090fd2ecf6a8dde4b8f73dab9'
PREFORMAT={'commit':'82e4c3c9fbce80db66112ffd624cdabd6d0e5c8a','tree':'0b2003d2af47ccfda1d714dbef289820063f4e00'};NORMALIZED={'commit':'f447f072e4205781967159376e2f8c1a2da1924d','tree':'1a5bed471fcd28d43770f49044103bb993b0f2b7'}
ROOT_ADMISSION='scripts/r97-corrected-root/old-scoped-admission.json';WHOLE_OLD={'bytes':5261,'sha256':'0408e167a9a1bb979ecc8ebe87dba41235a958cfe224b844e1565714b1c40b8f'}
CJS=T+'/browser.cjs';GUARD=T+'/verify-history-preview.py';FIXTURE=T+'/fixtures.json';NATIVE_SOURCE='apps/studio/src/r97_history_preview_tests.rs'
OLD_BROWSER={'bytes':39623,'sha256':'1c5775d0404644a02f90a70a92117c47c7280d54678f16f8fe998082be1f8e98'}
FROZEN={CJS:{'bytes':40060,'sha256':'833b1e9cd6e8fbbc174bb5d4ce47608b6361be08044bc61c14cd0334dd3c9398'},GUARD:{'bytes':40053,'sha256':'1e12851cee9242b3e447be006cdeb8235c9ccfdd4249bb3af55d0ba55912b934'},FIXTURE:{'bytes':2072,'sha256':'351717b09b0a4a387398d715a833d93d6d5eb269cbfd62ce2c2437744b20f3b8'},NATIVE_SOURCE:{'bytes':11486,'sha256':'96a64952ff5e2b745809d232430cbe8670b54211fc95ce0eb622f883183646b0'}}
OWNER={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria-extras/src/history.rs','crates/tria-extras/src/lib.rs','crates/tria/src/export.rs',*FROZEN}
NATIVE_CMD=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r97_history_preview_tests::','--','--nocapture','--test-threads=1']
NEW_CMD=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','tests::r97_history_preview_readback_is_authoritative_and_nonmutating','--','--exact','--nocapture','--test-threads=1']
NEW_MARKER=b'R97_HISTORY_PREVIEW_NATIVE six_categories=1 coalesced=1 batch=1 cap=2 rejected=1 failed_undo_redo=1 readonly=1'
BROWSERS='builtin local selected draft translated renamed right-selected hidden left-again material undo-material undo-visibility redo-visibility undo-before-branch framed returned override-on override-off readback tab-only exported cancelled rejected denied unchanged-draft unchanged-apply branch empty-redo tombstone undo-tombstone-cleared undo-tombstone undo-branch undo-name undo-all empty-undo redo-translate redo-name redo-branch redo-tombstone fresh fresh-selected gizmo-ready gizmo-held gizmo-cancelled gizmo-hidden gizmo-ready2 gizmo-held2 gizmo-committed gizmo-hidden2 gizmo-undone switched'.split()
NATIVE_ROWS='initial translated named hidden material undo-material undo-visibility redo-visibility undo-before-branch read-only branch empty-redo tombstone undo-tombstone undo-branch undo-name undo-all empty-undo redo-translate redo-name redo-branch redo-tombstone fresh'.split()
NO_GLB={'builtin','switched'};NO_BRANCH=NO_GLB|{'local','hidden','tombstone','undo-tombstone-cleared','redo-tombstone','fresh','gizmo-held','gizmo-held2'}
VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in BROWSERS for e in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in BROWSERS if n not in NO_GLB}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in BROWSERS if n not in NO_BRANCH}|{f'raw/{v}-whole.download.glb'for v in VIEWS}
NATIVE={f'native/{n}.{e}'for n in NATIVE_ROWS for e in ('rgba','json','tree.json','glb')}|{'native/authored.glb'}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.log','native.exit','native-origin.json','native-preview.log','native-preview.exit','native-preview-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(RAW)==488 and len(NATIVE)==93 and len(META)==31
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(ok,msg):assert ok,msg
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def read(p):need(p.is_file()and not p.is_symlink()and p.resolve()==p,'exact regular '+str(p));return p.read_bytes()
def tracked(r,n):b=read(r/n);need(b==git(r,'show','HEAD:'+n),'exact tracked '+n);return b
def save(p,v):
 with p.open('x',encoding='utf-8')as f:json.dump(v,f,sort_keys=True,indent=2);f.write('\n')
def identity(r,c,t,parents):
 b=git(r,'cat-file','commit',c);head=b.split(b'\n\n',1)[0].splitlines();need(head[0]==b'tree '+t.encode()and [x[7:].decode()for x in head if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'raw exact commit '+c)
def old_seal(r,n,p):
 raw=tracked(r,n);need(len(raw)<50000,'bounded encoded prior scope')
 b=gzip.decompress(base64.b64decode(raw,validate=True));need(pair(b)==p,'exact prior independent actual receipt')
 return strict(b)
def exact_old(r):
 q=old_seal(r,V1_SEAL,V1_PIN);v=old_seal(r,V2_SEAL,V2_PIN)
 need(q['schema']=='tria-r97-studio-old-v1-independent-partial-v1' and q['runId']==52651776346 and q['jobId']==162938523132 and q['artifactId']==18199342595 and q['artifact']==V1_ZIP and q['jobLog']=={'bytes':152782,'sha256':'9c51089a285eff7c43073d66bd59367e669620b40cb245aab77a0a998053bf8f'},'exact original failed provider identities')
 need(q['archiveCRC']==490 and q['manifestRows']==489 and len(q['members'])==490 and q['source']['host']['commit']==V1 and q['source']['host']['tree']==V1T and q['oldTargetCompleteActualNotAdmitted']is True and q['oldNativeOnlyAdmitted']is True and q['nativeSemanticFrozenPurePass']is True and q['nativeTestPasses']==2 and q['exit']=={'native':0,'browser':2,'guard':1,'runner':1}and q['provider']['wholeJobOutcome']=='failure'and q['actualJsonEmpty']is q['frozenReceiptEmpty']is True,'prior V1 failure and genuine native-only scope')
 need(v['schema']=='tria-r97-studio-old-targeted-v2-independent-actual-v1' and v['runId']==52654358953 and v['jobId']==162947065012 and v['artifactId']==18201200773 and v['artifact']==V2_ZIP and v['jobLog']=={'bytes':341908,'sha256':'552b080ee985c394f45bf3aec14b4b4cac7cc5a4ca9d27022a7f3bfa7b68ec7b'},'exact actual targeted successful provider identities')
 need(v['archiveCRC']==604 and v['manifestRows']==603 and len(v['members'])==604 and v['source']['host']['commit']==V2 and v['source']['host']['tree']==V2T and v['source']['actualBrowserObserver']=={'path':'scripts/r97-studio-history-preview-old-v2/browser.cjs',**FROZEN[CJS]}and v['actualGuardReceipt']==v['members']['receipt.json']==V2_FROZEN_RECEIPT,'exact targeted observer and frozen old receipt')
 need(v['rawSemanticFrozenPureReplayByteExact']is v['observerUploadHardActualSuccess']is v['originalV1WholeFailureNotRelabelled']is v['priorBrowserRawLiteral376']is v['mobileDisabledHistoryActualTrustedTouch']is True and v['nativeReusedRaw']==93 and v['browserRaw']==488 and v['newBrowserCount']==112 and v['noJs']==2 and v['actualPriorDeployedFiles']==37,'complete targeted actual scope independently admitted')
 need(v['originalV1Reuse']['originalArchive']==V1_ZIP and v['originalV1Reuse']['originalIndependentSeal']==V1_PIN and v['originalV1Reuse']['originalWholeOutcome']=='failure' and v['nativeOrigin']==q['nativeOrigin'] and v['originalV1Reuse']['nativeRuntimeRepeated']is False,'actual original native and failure carried, not relabelled')
 a={n:x for n,x in q['members'].items()if n.startswith(('native/','raw/'))};b={n:x for n,x in v['members'].items()if n.startswith(('native/','raw/'))}
 need(len(a)==469 and len(b)==581 and set(b)==RAW|NATIVE and {n:b[n]for n in a}==a and len(set(b)-set(a))==112,'exact original partial, targeted full and all prior literal')
 need(v['actualGuard']['actualTargetPassed']is False and v['actualGuard']['result']=='old'and v['actualGuard']['rawFiles']==581 and v['actualGuard']['native']['rawFiles']==93 and v['actualGuard']['rawBrowserFiles']==488 and v['actualGuard']['signals']=={'errors':[],'external':[],'http':[]}and [x['view']for x in v['actualGuard']['lanes']]==list(VIEWS) and all(x['rows']==51 and x['rawFiles']==244 and x['actualPreview']is False and x['legacyAndNonmutation']is True for x in v['actualGuard']['lanes']),'genuine complete old browser missing only preview, healthy reference')
 return q,v,b
def source(r):
 info=tracked(r,SOURCE);p=strict(info);q,v,raw=exact_old(r);h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 need(p['schema']=='tria-r97-studio-corrected-source-v1'and p['status']=='BOUND_SOURCE_NO_ACTUAL'and p['normalized']==NORMALIZED and p['preformat']==PREFORMAT and p['canonical']=={'commit':CANON,'tree':CT}and p['acceptedMain']=={'commit':M,'tree':MT}and h==os.environ['GITHUB_SHA'],'exact corrected source identities')
 identity(r,h,t,[NORMALIZED['commit']]);identity(r,NORMALIZED['commit'],NORMALIZED['tree'],[PREFORMAT['commit']]);identity(r,PREFORMAT['commit'],PREFORMAT['tree'],[CANON])
 identity(r,CANON,CT,[M]);identity(r,V1,V1T,[CANON]);identity(r,V2,V2T,[V1]);identity(r,M,MT,['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2'])
 need(H(git(r,'show',V1+':scripts/r97-old-root/helper-pins.sha256'))=='054c71816b844d4a354e56b4bcc94680866555cab66ab37d91220cf1dfdd916a' and H(git(r,'show',V2+':scripts/r97-old-targeted-root/helper-pins.sha256'))=='5a413f071eaed9614aa870e7467deca2f6964a82e543066f74a70bd7d62f23db','exact original and targeted helper manifests')
 need(pair(git(r,'show',CANON+':'+CJS))==OLD_BROWSER and pair(git(r,'show',V2+':scripts/r97-studio-history-preview-old-v2/browser.cjs'))==FROZEN[CJS] and git(r,'show',V2+':scripts/r97-studio-history-preview-old-v2/browser.cjs')==git(r,'show',PREFORMAT['commit']+':'+CJS),'only explicitly admitted V2 observer transport')
 for n,x in FROZEN.items():
  old=git(r,'show',(PREFORMAT['commit']if n==CJS else CANON)+':'+n);need(pair(old)==x and old==git(r,'show',PREFORMAT['commit']+':'+n),'exact admitted frozen preformat '+n)
  if n!=NATIVE_SOURCE:need(old==tracked(r,n)==git(r,'show',NORMALIZED['commit']+':'+n),'literal frozen normalized '+n)
 need(p['oldV1']==V1_PIN and p['oldTargeted']==V2_PIN and p['wholeOldAdmission']==WHOLE_OLD and pair(tracked(r,ROOT_ADMISSION))==WHOLE_OLD,'exact old all-scope root admission and owner receipts')
 need(not git(r,'status','--porcelain','--untracked-files=no')and set(p['ownerFiles'])==OWNER,'clean complete current owner source')
 for n,x in p['ownerFiles'].items():
  b=tracked(r,n);need(pair(b)==x and b==git(r,'show',NORMALIZED['commit']+':'+n),'exact current normalized owner '+n)
 sys.path.insert(0,str(r/'scripts'));from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0')),'studio');need(inputs==p['studioInputs'],'complete current normalized compiler closure')
 for n,x in inputs['files'].items():
  b=tracked(r,n);need(H(b)==x and b==git(r,'show',NORMALIZED['commit']+':'+n),'literal current compiler '+n)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>52654358953 and attempt>0 and job=='r97-studio-corrected','actual standalone fresh current host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 record={'schema':'tria-r97-studio-corrected-source-preflight-v1','host':host,'normalized':NORMALIZED,'preformat':PREFORMAT,'canonical':p['canonical'],'acceptedMain':p['acceptedMain'],'ownerFiles':p['ownerFiles'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'sourcePin':pair(info),'wholeOldAdmission':WHOLE_OLD,'oldV1Independent':V1_PIN,'oldTargetedIndependent':V2_PIN,'originalV1FailureRetained':True,'targetedV2OldAdmitted':True,'allStudioSourceBytesExact':True}
 return record,p,q,v,raw
def prior_archive(path,pin,contents,full):
 need(pair(read(path))==pin,'exact original compressed provider artifact')
 if not full:return
 with zipfile.ZipFile(path)as z:
  ii=z.infolist();need(len(ii)==len({x.filename.casefold()for x in ii})==len(contents)and set(x.filename for x in ii)==set(contents),'complete exact original archive inventory')
  for x in ii:
   n=x.filename;need(n==PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in PurePosixPath(n).parts and not x.is_dir()and not x.flag_bits&1 and stat.S_IFMT(x.external_attr>>16)in(0,stat.S_IFREG),'safe exact prior regular member')
   need(pair(z.read(x))==contents[n],'original complete raw CRC SHA '+n)
  sums={}
  for l in z.read('SHA256SUMS').decode().splitlines():
   m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact original manifest');sums[m[2]]=m[1]
  need(len(sums)==len(contents)-1 and list(sums)==sorted(sums)and sums=={n:x['sha256']for n,x in contents.items()if n!='SHA256SUMS'},'complete exact original manifest')
def prior_controls(r,a,b,full=False):
 q,v,raw=exact_old(r);prior_archive(a,V1_ZIP,q['members'],full);prior_archive(b,V2_ZIP,v['members'],full)
 return {'schema':'tria-r97-studio-corrected-prior-controls-v1','originalFailedRun':q['runId'],'originalFailedJob':q['jobId'],'originalFailedArtifact':q['artifactId'],'originalFailedZip':V1_ZIP,'originalIndependent':V1_PIN,'originalWholeOutcome':'failure','originalBrowserExit':2,'originalGuardExit':1,'originalArchiveCRC':490,'originalManifestRows':489,'originalPartialBrowserRaw':376,'originalActualBrowserIncomplete':True,'targetedSuccessfulRun':v['runId'],'targetedSuccessfulJob':v['jobId'],'targetedSuccessfulArtifact':v['artifactId'],'targetedSuccessfulZip':V2_ZIP,'targetedIndependent':V2_PIN,'targetedFrozenReceipt':V2_FROZEN_RECEIPT,'targetedArchiveCRC':604,'targetedManifestRows':603,'targetedActualBrowserRaw':488,'targetedOriginalNativeReused':93,'targetedNewBrowserRaw':112,'targetedOldMissingOnly':True,'bothOriginalCompressedVerified':True,'bothFullOriginalCRCAndManifestsVerifiedPreflight':True,'noOldRuntimeRepeated':True,'raw':raw}
def pre(r,e,a,b):
 info,*_=source(r);save(e/'source-preflight.json',info);save(e/'prior-old-controls.json',prior_controls(r,a,b,True))
def binding(r,pages,e):
 info,p,*_=source(r);need(strict(read(e/'source-preflight.json'))==info,'same source before and after sole fresh Pages build')
 from artifact_inputs import verify_binding
 from build_pages import collect_pages_static,validate_landing,verify_output
 from package import project,validate_studio,STUDIO
 names={n for n,_ in project(r)};need(read(e/'pages.build.exit')==b'0\n','actual one builder zero')
 bb=read(e/'studio-pages.build.json');record=strict(bb);studio=pages/'studio/index.html';sb=read(studio)
 verify_binding(r,names,'studio',record,{STUDIO:studio})
 static=collect_pages_static(r,names);verify_output(static,pages,validate_landing(static))
 need(len(static)==35 and record['mode']=='fresh_build'and record['inputs']==p['studioInputs'],'fresh actual immutable source binding')
 embedded=validate_studio(studio);need(embedded==record['embedded_wasm_sha256'],'literal actual embedded WASM')
 rows={x.relative_to(pages).as_posix():pair(read(x))for x in sorted(pages.rglob('*'))if x.is_file()}
 need(len(rows)==37 and rows['.nojekyll']==pair(b'')and all(rows[n]==pair(b)for n,b in static.items()),'all37 current Pages bytes')
 built={**pair(sb),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(record['inputs']['files']),'inputSha256':record['inputs']['sha256']}
 out=read(e/'pages.build.stdout').decode();last=out.rfind('\n{');need(last>=0,'actual build receipt stdout')
 receipt=strict(out[last+1:]);need(receipt=={'files':37,'static_files':35,'studio_bytes':built['bytes'],'studio_sha256':built['sha256'],'studio_embedded_wasm_sha256':embedded,'studio_binding_sha256':H(bb)},'actual sole fresh build receipt')
 host=info['host'];origin={'schema':'tria-r97-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin);save(e/'pages-files.json',{'schema':'tria-r97-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,*_=source(r);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'native same fresh current owner')
 files={n.relative_to(e).as_posix():pair(read(n))for n in (e/'native').iterdir()};need(set(files)==NATIVE and read(e/'native.exit')==b'0\n'and read(e/'native-preview.exit')==b'0\n','actual fresh native93 and new focused native test zero')
 l=read(e/'native.log');m=re.findall(rb'R97_HISTORY_NATIVE ([a-z-]+) \d+ \d+$',l,re.M);need([x.decode()for x in m]==NATIVE_ROWS and l.count(b'R97_HISTORY_NATIVE_CAP coalesced=1 batch=1 cap=2 rejected=1 reset=0')==1 and l.count(b'test result: ok. 2 passed; 0 failed;')==1,'actual two unchanged native tests')
 n=read(e/'native-preview.log');need(n.count(NEW_MARKER)==1 and n.count(b'test result: ok. 1 passed; 0 failed;')==1 and b'tests::r97_history_preview_readback_is_authoritative_and_nonmutating' in n,'actual new native direct readback six categories')
 save(e/'native-origin.json',{'schema':'tria-r97-native-reference-origin-v1','host':host,'nativeCompilerClosure':p['studioInputs'],'nativeTestSource':p['ownerFiles'][NATIVE_SOURCE],'command':NATIVE_CMD,'existingHistoryReferenceOnly':True,'actualCurrentRuntime':True,'raw':files})
 save(e/'native-preview-origin.json',{'schema':'tria-r97-native-preview-direct-origin-v1','host':host,'command':NEW_CMD,'source':p['ownerFiles']['apps/studio/src/lib.rs'],'log':pair(n),'exit':0,'sixCategoriesBatchCoalescingCapFailureReadOnly':True,'sameCompilerTargetAsReference':True})
def corrected_receipt(e,info):
 need(all(read(e/n)==b'0\n'for n in ('native.exit','native-preview.exit','actual.exit','guard.exit'))and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual desired fresh native/browser/guard zero')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));a=strict(read(e/'actual.json'));receipt=strict(read(e/'receipt.json'))
 need(h==info['host']and {k:a['source'][k]for k in h}==h and a['source']==receipt['source']and a['targetPassed']is receipt['actualTargetPassed']is True and a['schema']=='tria-r97-studio-history-preview-v1'and receipt['schema']=='tria-r97-history-preview-independent-v1'and receipt['result']=='desired'and a['playwright']=='1.62.1'and a['signals']==receipt['signals']=={'errors':[],'external':[],'http':[]},'actual current observed desired, exact frozen guard')
 need(receipt['rawFiles']==581 and receipt['rawBrowserFiles']==488 and receipt['native']['rawFiles']==93 and receipt['native']['rows']==23 and receipt['native']['boundedBatchCoalesceAndFailure']is True and receipt['noJs']==2 and len(a['noJs'])==2 and len(a['lanes'])==len(receipt['lanes'])==2,'actual complete both current lanes and native reference')
 for l,v,view,nojs in zip(a['lanes'],receipt['lanes'],VIEWS,a['noJs'],strict=True):
  need(l['view']==v['view']==view and l['want']is v['actualPreview']is True and list(l['caps'])==BROWSERS and v['rows']==51 and v['rawFiles']==244 and v['allCommittedCounts']is v['legacyAndNonmutation']is True and len(l['downloads'])==1,'actual full current history preview plus legacy '+view)
  need(l['ids']==v['ids']and l['freshIds']==v['freshIds']and all(x['state']['target']['count']==1 and x['state']['target']['method']is True and len(x['state']['target']['allReadbacks'])==4 for x in l['caps'].values()),'actual native preview repeated, all rows '+view)
  need(nojs['view']==view and nojs['count']==1 and nojs['hidden']is nojs['treeHidden']is nojs['skipHidden']is True,'actual new region hidden no-JS '+view)
  for key,id in (('emptyRedo','redo-edit'),('emptyUndo','undo-edit')):
   q=l['actions'][key];x=q['event'];need(x['id']==id and x['trusted']is True and x['detail']==(0 if view=='desktop'else 1) and (view=='desktop'or x['pointerType']=='touch')and q['serialBefore']==q['serialAfter'],'real unavailable Undo/Redo focusable nonmutating')
 need(o['schema']=='tria-r97-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['source']=={'commit':h['commit'],'tree':h['tree']}and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and a['source']['built']==receipt['built']==o['studio'],'actual current sole fresh Studio origin')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild']is True and len(page['files'])==37 and page['studio']==o['studio']and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'all current fresh output joins')
 return receipt
def join(r,e,a,b):
 info,p,q,v,prior=source(r);need(strict(read(e/'source-preflight.json'))==info and strict(read(e/'prior-old-controls.json'))==prior_controls(r,a,b),'same source plus exact immutable two prior original archives')
 receipt=corrected_receipt(e,info);actual={n.relative_to(e).as_posix():pair(read(n))for d in ('native','raw')for n in (e/d).iterdir()};need(set(actual)==NATIVE|RAW and len(actual)==581,'full current 581 raw')
 need({n:actual['native/'+n]for n in receipt['native']['raw']}==receipt['native']['raw']and {n:actual['raw/'+n]for n in receipt['rawBrowser']}==receipt['rawBrowser']and set(receipt['native']['raw'])=={n[7:]for n in NATIVE}and set(receipt['rawBrowser'])=={n[4:]for n in RAW},'all current frozen guard member raw exact')
 diffs={n:{'old':prior[n],'current':actual[n]}for n in prior if prior[n]!=actual[n]}
 if diffs:print(json.dumps({'oldCurrentRawDifferences':diffs},sort_keys=True),file=sys.stderr);need(False,'old/current same-lane full raw difference; no tolerance or equivalence claim')
 ni=strict(read(e/'native-origin.json'));np=strict(read(e/'native-preview-origin.json'));need(ni['host']==np['host']==info['host']and ni['command']==NATIVE_CMD and np['command']==NEW_CMD and ni['raw']=={n:actual[n]for n in NATIVE}and ni['nativeCompilerClosure']==p['studioInputs']and ni['actualCurrentRuntime']is True and np['source']==p['ownerFiles']['apps/studio/src/lib.rs']and np['log']==pair(read(e/'native-preview.log'))and np['exit']==0 and np['sameCompilerTargetAsReference']is True,'fresh current two-reference tests and new native preview test source/origin')
 current={'schema':'tria-r97-studio-corrected-old-controls-join-v1','originalV1FailurePreserved':True,'oldTargetedV2CompleteActual':True,'priorV1Independent':V1_PIN,'priorTargetedV2Independent':V2_PIN,'currentNativeLiteral':93,'currentBrowserLiteral':488,'currentTotalLiteral':581,'newRawPaths':0,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':actual,'newNativeDirectActual':True}
 post={'schema':'tria-r97-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'newNativePreviewOrigin':pair(read(e/'native-preview-origin.json')),'priorControls':pair(read(e/'prior-old-controls.json')),'currentNativeRaw':93,'currentBrowserRaw':488,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True}
 return current,post
def post(r,e,a,b):
 current,record=join(r,e,a,b);save(e/'old-controls-join.json',current);save(e/'postflight.json',{**record,'oldJoin':pair(read(e/'old-controls-join.json'))})
def hard(r,e,a,b):
 current,record=join(r,e,a,b);need(strict(read(e/'old-controls-join.json'))==current and strict(read(e/'postflight.json'))=={**record,'oldJoin':pair(read(e/'old-controls-join.json'))}and read(e/'runner.exit')==b'0\n','complete exact corrected postflight')
 expected=NATIVE|RAW|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()}
 need(set(actual)==expected and len(actual)==613,'complete current archive613')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m and m[2]not in sums,'unique current manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==612 and list(sums)==sorted(sums)and all(H(read(actual[n]))==v for n,v in sums.items()),'actual entire612 manifest')
 print('R97_STUDIO_CORRECTED_HARD_PASS native=93 browser=488 literal=581 new_raw=0 native_reference_tests=2 native_preview_tests=1 archive=613 manifest=612 original_V1_failure_retained=1 targeted_V2_old_pass=1')
def strict_hard(r,e):
 source(r)
 expected={'studio-check-commands.txt'}|{f'{n}{suffix}'for n in ('studio-fmt','studio-clippy','studio-wasm-clippy')for suffix in ('.log','.exit','-tee.exit')}
 actual={x.name:x for x in e.iterdir()};need(len(actual)==11 and set(actual)==expected|{'SHA256SUMS'},'exact standalone Studio strict archive11')
 commands=(
  'cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check\n'
  'cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings\n'
  'cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings\n')
 need(read(e/'studio-check-commands.txt')==commands.encode(),'exact actual documented strict commands')
 for n in ('studio-fmt','studio-clippy','studio-wasm-clippy'):
  need(read(e/(n+'.exit'))==read(e/(n+'-tee.exit'))==b'0\n','actual strict cargo/tee zero '+n)
  b=read(e/(n+'.log'))
  if n!='studio-fmt':need(b'Finished ' in b and b'error:' not in b,'actual strict Clippy terminal '+n)
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'strict unique manifest')
  sums[m[2]]=m[1]
 need(set(sums)==expected and list(sums)==sorted(sums) and all(H(read(actual[n]))==v for n,v in sums.items()),'all10 current standalone strict raw SHA')
 print('R97_STUDIO_STRICT_HARD_PASS fmt/native-clippy/wasm-clippy=0/0/0 manifest=10 archive=11')
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('pre','binding','native','post','hard','strict'))
 for n in ('root','evidence','pages','old-v1','old-v2'):p.add_argument('--'+n,type=Path,required=n in ('root','evidence'))
 a=p.parse_args();r=a.root.resolve();e=a.evidence.resolve()
 if a.mode in ('pre','post','hard'):
  need(a.old_v1 is not None and a.old_v2 is not None,'exact original two prior archives');x=a.old_v1.resolve();y=a.old_v2.resolve();{'pre':pre,'post':post,'hard':hard}[a.mode](r,e,x,y)
 elif a.mode=='binding':need(a.pages is not None,'fresh Pages path');binding(r,a.pages.resolve(),e)
 elif a.mode=='native':native(r,e)
 else:strict_hard(r,e)
if __name__=='__main__':main()
