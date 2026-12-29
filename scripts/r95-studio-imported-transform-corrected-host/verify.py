#!/usr/bin/env python3
"""R95 corrected Studio exact current source, sole fresh Studio build and V3 genuine old raw; V1/V2 failures kept."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess
D='scripts/r95-studio-imported-transform-corrected-host';SOURCE=D+'/source-pins.json';OLD=D+'/old-controls.json'
M='0731e1a952ef822f22d5fb06f9b22034133d00d1';MT='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'
V1='e0ac98b310f71cc1a9965a564c9c57d208a52043';V1T='fbc1d1b15370dd1ee43030f994654a14009f5b40'
V2='7d15aded588f780d98c9562ab13826fd7a444203';V2T='c26c92f4cf0bc4837676e65caf8d18ca364766fb'
OLD_CANON='d1d0e15deef285e73ecb1634e075e166db0b77f2';OLD_CT='b51b12e7bb92079ed8352d8c01a7ec896a3c7f57'
V1_HELPER='13d5c0e9ad16fde2a9d873ceeb3236c366701212';V1_HT='6079cd90dd5b9ccda58c9077bca73fd6e39859f9'
V2_HELPER='daa1a12d56d78009c2781d1594fbd1bf81953bc1';V2_HT='da9176d35a59c3f445711509f03bcc579fc4bc6a'
OLD_HELPER='d0de762f8ced66cd083b36417182868f9f67f68e';OLD_HT='12e3b561c6834ddb40afabe0c73d4371d81f6d56'
PREFORMAT={'commit':'ec0b4e36683425f7389351e8a9380bb0fb081468','tree':'3c5d10305b62da9ebfcb57a9b0a1df0ef2df635b'};NORMALIZED={'commit':'bfae96e64d42de842e57aca5f409b1b2f1ca1697','tree':'395df1fc5e709a960ad18cbec401bad2360fab70'}
GUARD='scripts/r95-studio-imported-transform/verify-imported-transform.py';CJS='scripts/r95-studio-imported-transform/browser.cjs';NATIVE_SOURCE='apps/studio/src/r95_restore_imported_transform_tests.rs'
OLD_CONTROLS={'bytes':142708,'sha256':'0ef9d0d56ef9c287b82c833ef1be1e3d302628f1f304757faf29128c70940524'}
OLD_GUARD_RECEIPT={'bytes':7346,'sha256':'2f538cd462c7992ed7e46fdf4636de2616e48dd98419512ce45383d2cde1feb1'}
ROOT_ADMISSION='scripts/r95-corrected-root/old-scoped-admission.json';WHOLE_OLD={'bytes':3303,'sha256':'64d6240eb5ab03db7e49d6980664123afe55fbab357c3e467d334e77300e98e0'}
FROZEN={NATIVE_SOURCE:{'bytes':21108,'sha256':'dc8df2dc4c5c87c68a99e25b8486f6cfd3f793ed40620acc172ad7de8b703c72'},CJS:{'bytes':49127,'sha256':'e2fc437d6183c79638fa9209d53cb2230d718734deb6e31db1aec65790720a61'},GUARD:{'bytes':40789,'sha256':'eac38fbb8894e97001a5a535e4ed6556cc4120fe9b427bf118677a9df79fd3d0'}}
NATIVE=['selected', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'ready', 'reference-restored', 'reference-undo', 'reference-redo', 'returned', 'fresh', 'singular-edited']
COMMON=['builtin', 'builtin-selected', 'local', 'selected', 'translation-draft', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'hidden-selected', 'hidden', 'renamed', 'material', 'peer-selected', 'peer-edited', 'parent-selected', 'parent-framed', 'ready', 'ready-whole', 'ready-branch', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'manual-restored', 'manual-whole', 'manual-branch', 'manual-undone', 'returned', 'peer-tombstoned', 'peer-undone', 'fresh', 'fresh-selected', 'negative-selected', 'zero-selected', 'singular-selected', 'singular-hidden', 'singular-target', 'singular-gizmo-ready', 'singular-gizmo-held', 'singular-gizmo-committed', 'singular-edited', 'animated', 'animated-selected']
DENIALS=['builtin-denied', 'no-selection-denied', 'unchanged-redo', 'hidden-denied', 'stale-id', 'drag-denied', 'unknown-id', 'negative-id', 'fraction-id', 'unsafe-id', 'nan-id', 'inf-id', 'rounded-translation', 'rounded-scale', 'rounded-quaternion', 'stale-tuple', 'nan-value', 'infinite-value', 'huge-value', 'zero-scale', 'zero-quaternion', 'unchanged-restored', 'antipodal-noop', 'tombstone-denied', 'prior-id-denied', 'negative-source', 'zero-source', 'hidden-singular-denied', 'animated-denied']
EXTRA=['restored', 'restored-whole', 'restored-branch', 'restore-undo', 'restore-redo', 'antipode-other', 'antipode-current', 'antipode-undone', 'restore-undone']
NO_GLB=['animated', 'animated-denied', 'animated-selected', 'builtin', 'builtin-denied', 'builtin-selected']
WIRE={'r95-restore-negative.glb': {'bytes': 2196, 'sha256': '1ca98ff6863718ef5e43ad073d6890c706e9b237f04cb2029dee576f07f0b72d'}, 'r95-restore-singular.glb': {'bytes': 2208, 'sha256': '4bd466e546f00dc843e687372ef04c77bc0a9e54b240d376633929206bd6b9ad'}, 'r95-restore-static.glb': {'bytes': 2196, 'sha256': 'baa65ec92297dbad15665eeed292ed6266dbedbca008d0a5782aeaf3465aa566'}, 'r95-restore-zero.glb': {'bytes': 2192, 'sha256': '1f63177ad5dd8fcb849d36232387c35913f573e68f686b7a498afb1a57d3c48a'}}
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb','tree.json')}|{'native/'+n for n in WIRE}|{'native/oracle.json','native/ready-branch.glb','native/restored-branch.glb'}
def browser_names(rows,downloads):
 return {f'raw/{v}-{n}.{s}'for v in ('desktop','mobile')for n in rows for s in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in rows if n not in NO_GLB}|{f'raw/{v}-{n}.download.glb'for v in ('desktop','mobile')for n in downloads}
OLD_DOWNLOADS=['ready-whole','ready-branch','manual-whole','manual-branch']
NAMES_BROWSER_OLD=browser_names(COMMON,OLD_DOWNLOADS);NAMES_BROWSER=browser_names(COMMON+DENIALS+EXTRA,OLD_DOWNLOADS+['restored-whole','restored-branch'])
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==59 and len(NAMES_BROWSER_OLD)==360 and len(NAMES_BROWSER)==664 and len(META)==29
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)};ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1'}
def need(ok,msg):
 if not ok:raise AssertionError(msg)
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env=ENV)
def read(path):
 need(path.is_file() and not path.is_symlink() and path.resolve()==path,'regular exact file '+str(path));return path.read_bytes()
def save(path,d):
 with path.open('x',encoding='utf-8')as f:json.dump(d,f,sort_keys=True,indent=2);f.write('\n')
def identity(r,sha,tree,parents):
 need(re.fullmatch('[0-9a-f]{40}',sha) and re.fullmatch('[0-9a-f]{40}',tree),'bound actual source SHA')
 b=git(r,'cat-file','commit',sha);head=b.split(b'\n\n',1)[0].splitlines()
 need(head[0]==b'tree '+tree.encode() and [x.decode()[7:]for x in head if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==sha,'raw exact ordered parent '+sha)
def listed(r):return set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'))
def exact_old(q):
 p=q['provider'];r=q['actualReceipt'];m=q['members'];v=q['hostedOriginalV1V2Failures']
 need(q['schema']=='tria-r95-studio-old-v3-independent-actual-v1' and p['run']==52583018801 and p['job']==162704575069 and p['artifact']==18171511076 and p['conclusion']=='success' and p['source']==OLD_HELPER and p['tree']==OLD_HT and p['canonical']==OLD_CANON and p['canonicalTree']==OLD_CT,'genuine final V3 provider actual')
 need(p['archive']=={'bytes':5714102,'sha256':'9fc46c3b61d058fc2dfdee338d287f6250e54b24f92fe404e20c5db2f1e45e95'} and p['log']=={'bytes':178649,'sha256':'bc937d1bbcb27f4f9a406254f2483b2817605eb232aefa5c94608472d170ae6f'},'exact old current original and terminal log')
 need(q['archiveCRC']==441 and q['manifestRows']==440 and len(m)==441 and q['nativeRawFiles']==59 and q['browserRawFiles']==360 and q['actualCompleteBrowserLanes']==2 and q['actualNativeFresh'] is q['actualBrowserFresh'] is q['missingApiAndControlBothLanes'] is q['oldManualAndCameraAndExportsRetained'] is q['all440HostedChecksumLines'] is q['actualObserveAndUploadAndMandatoryHardSucceeded'] is True,'complete V3 fresh native/browser, real missing feature only')
 need(q['actualLegacyDownloads']==8 and q['actualNewTypedDenials']==0 and q['frozenActualReceiptLiteralReplay'] is q['originalLogsBothExact'] is q['physicalV1V2OriginalReread'] is q['priorR94PagesDirectOriginalOuterAndTarReread'] is True,'actual prior raw and prior source verified')
 need(q['frozenActualReceipt']==m['receipt.json']==OLD_GUARD_RECEIPT and q['nativeOrigin']==m['native-origin.json'] and r['classification']=='observed_missing_restore_imported_transform' and r['allExact'] is True and r['source']['commit']==OLD_HELPER and r['source']['tree']==OLD_HT and r['source']['buildCommit']==M and r['source']['buildTree']==MT and r['source']['runId']==p['run'] and r['raw']==m['actual.json'] and r['browserEvidenceFiles']==360,'exact frozen actual old guard and origin')
 need(r['native']['files']==59 and r['native']['completeCpuRgba']==13 and r['native']['oneExistingHistoryCommand'] is r['native']['nonDyadicExactPromoted'] is r['native']['hiddenSingularReference'] is True,'complete old native reference')
 for x,view in zip(r['views'],('desktop','mobile'),strict=True):
  need(x['view']==view and x['actualTarget'] is x['nonDyadicF64Readback'] is x['oneRestoreUndoRedoExact'] is False and x['oldManualReferenceExact'] is x['cameraAndExportsRetained'] is True and x['actualTypedDenials']==0 and x['actualDownloads']==4 and x['rawFiles']==180,'true absent old and healthy controls '+view)
 need(v['originalV1ActualFailedProvider']['run']==52577234163 and v['originalV1ActualFailedProvider']['source']==V1_HELPER and v['originalV1ActualFailedProvider']['conclusion']=='failure' and v['originalV2ActualFailedProvider']['run']==52580461044 and v['originalV2ActualFailedProvider']['source']==V2_HELPER and v['originalV2ActualFailedProvider']['conclusion']=='failure','original two failed runs never reclassified')
 need(v['V1AndV2NoCompleteBrowserLane'] is v['V1Native59AndPriorDesktop46LiteralThroughV2'] is v['V2AdditionalRenamed4Actual'] is v['oldNativeRawNotReusedForCurrentObservation'] is True,'V1/V2 partial distinct, no substituted current native')
 vv=q['variantIndependent'];need(q['variantIndependentReceipt']=={'bytes':50651,'sha256':'42ffa193d19bbc143ebaebd20ed73473f121b62456b4e19bcce341612bbed17b'},'exact independently compared variant receipt')
 need(vv['comparisonRowsLiteralActual'] is True and len(vv['rows'])==109 and vv['counts']=={'literal':37,'exact-typed-GLB-JSON-and-complete-BIN-except-target-material-flag':26,'exact-typed-JSON-except-target-material-flag':23,'full-pixel-raw-measurement':23},'prior corrected fixture 109 precise comparisons retained, not all literal')
 need(sum(x[1] for x in vv['pixels'])==28 and len(vv['pixels'])==23 and sum(x[1]!=0 for x in vv['pixels'])==4 and all(m[n]==x['current'] for n,x in vv['rows'].items()),'prior measured full raw pixel differences retained, no blanket tolerance')
 need(all(m[x]==pair(b'0\n')for x in ('native.exit','guard.exit','runner.exit')) and m['actual.exit']==pair(b'1\n') and m['actual.stderr']==m['guard.stderr']==pair(b''),'actual old observer expected exit1 and exact successful guard')
 raw={n:x for n,x in m.items() if n.startswith(('native/','raw/'))}
 need(set(raw)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(raw)==419,'all fresh V3 raw exact retained map')
 return p,raw
def lineage(r,n,f,c):
 identity(r,n['commit'],n['tree'],[f['commit']]);identity(r,f['commit'],f['tree'],[OLD_CANON]);identity(r,OLD_CANON,OLD_CT,[V2]);identity(r,V2,V2T,[V1]);identity(r,V1,V1T,[M])
 identity(r,V1_HELPER,V1_HT,[V1]);identity(r,V2_HELPER,V2_HT,[V2]);identity(r,OLD_HELPER,OLD_HT,[OLD_CANON]);identity(r,M,MT,['3b525c95b7b272b73f0997abf4ec4d05ad6b2012','91f0577899ab085e36129fde8802df24066a8734'])
 for name,pin in FROZEN.items():
  b=git(r,'show',OLD_CANON+':'+name)
  need(pair(b)==pin and b==git(r,'show',OLD_HELPER+':'+name)==git(r,'show',f['commit']+':'+name),'exact actual old and preformat frozen '+name)
  if name!=NATIVE_SOURCE:need(b==git(r,'show',n['commit']+':'+name),'literal normalized fixture '+name)
 need(H(git(r,'show',V1_HELPER+':scripts/r95-old-root/helper-pins.sha256'))=='53b0d6fa2ef35a50732e38abeab818a31dfa42ed6099046995ddffb480b383c6' and H(git(r,'show',V2_HELPER+':scripts/r95-old-v2-root/helper-pins.sha256'))=='71afe7de11a28dbe7ae9f0c6ceecbf52f81ef1e9e6720376286274c6e6bb82d7' and H(git(r,'show',OLD_HELPER+':scripts/r95-old-v3-root/helper-pins.sha256'))=='a555d49d332e81a5b8b58d9b0658f14fc62b80ff1bc47a2e5bdd36d73e22628a','actual all prior helper manifests exact')
def whole_old(data):
 need(pair(data)==WHOLE_OLD,'exact full six-scope old root admission')
 q=strict(data)
 need(q['base']=={'commit':M,'tree':MT} and q['effectiveCanonical']=={'commit':OLD_CANON,'tree':OLD_CT},'exact accepted/effective old source')
 need(q['v1']=={'run':52577234163,'canonical':V1,'helper':V1_HELPER,'providerSuccess':6,'providerFailure':2} and q['v2']=={'run':52580461044,'canonical':V2,'helper':V2_HELPER,'providerSuccess':1,'providerFailure':1} and q['v3']=={'run':52583018801,'canonical':OLD_CANON,'helper':OLD_HELPER,'providerSuccess':1,'providerFailure':0},'precise whole old provider outcomes, earlier failures retained')
 need(set(q['scope'])=={'CPU','GPU','Math','XYZ','SDK','Studio'} and all(x['admitted']is True for x in q['scope'].values()),'all six old scopes admitted')
 st=q['scope']['Studio']
 need(st['v1FailedPartial']==18169830566 and st['v2FailedPartial']==18169202674 and st['v3Job']==162704575069 and st['v3Actual']==18171511076 and st['v3Independent']==OLD_CONTROLS['sha256'] and st['frozenReceipt']==OLD_GUARD_RECEIPT['sha256'],'root scoped Studio exact join')
 return q
def source(r):
 src=read(r/SOURCE);p=strict(src);ob=read(r/OLD);old=strict(ob)
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls']==OLD_CONTROLS,'literal tracked old controls')
 need(p['schema']=='tria-r95-studio-imported-transform-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and p['frozenCanonicalFiles']==FROZEN,'exact source scope')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']]);need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact normalized/preformat/effective canonical')
 lineage(r,n,f,c);prior,_=exact_old(old)
 wa=read(r/ROOT_ADMISSION);need(wa==git(r,'show','HEAD:'+ROOT_ADMISSION) and p['wholeOldAdmission']==WHOLE_OLD,'exact tracked root old admission');whole_old(wa)
 need(not git(r,'status','--porcelain','--untracked-files=no'),'standalone Studio source stays clean throughout')
 need(set(p['ownerFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs',NATIVE_SOURCE,CJS,GUARD},'exact seven owner source paths')
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact current normalized owner '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio');need(inputs==p['studioInputs'],'complete current normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'literal current compiler input '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>prior['run'] and attempt>0 and job=='r95-studio-corrected','actual single fresh current host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r95-studio-corrected-source-preflight-v1','host':host,'normalized':n,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'wholeOldAdmissionPin':pair(wa),'oldV3ActualIndependentAdmitted':True,'originalV1AndV2FailuresPreserved':True,'variant109ExactAccounted':True,'allStudioSourceBytesExact':True},p,old,ob
def pre(r,e):
 info,p,old,ob=source(r);save(e/'source-preflight.json',info)
 with (e/'prior-old-controls.json').open('xb')as f:f.write(ob)
def binding(r,pages,e):
 info,p,old,ob=source(r)
 need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same source before and after sole fresh Pages build')
 from artifact_inputs import verify_binding
 from build_pages import collect_pages_static,validate_landing,verify_output
 from package import project,validate_studio,STUDIO
 names={n for n,_ in project(r)};need(read(e/'pages.build.exit')==b'0\n','actual one builder zero')
 bb=read(e/'studio-pages.build.json');record=strict(bb);studio=pages/'studio/index.html';sb=read(studio)
 verify_binding(r,names,'studio',record,{STUDIO:studio})
 static=collect_pages_static(r,names);verify_output(static,pages,validate_landing(static))
 need(len(static)==35 and record['mode']=='fresh_build' and record['inputs']==p['studioInputs'],'fresh actual immutable source binding')
 embedded=validate_studio(studio);need(embedded==record['embedded_wasm_sha256'],'literal actual embedded WASM')
 rows={x.relative_to(pages).as_posix():pair(read(x))for x in sorted(pages.rglob('*')) if x.is_file()}
 need(len(rows)==37 and rows['.nojekyll']==pair(b'') and all(rows[n]==pair(b)for n,b in static.items()),'actual all37 Pages source/static/Studio bytes')
 built={**pair(sb),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(record['inputs']['files']),'inputSha256':record['inputs']['sha256']}
 out=read(e/'pages.build.stdout').decode();last=out.rfind('\n{');need(last>=0,'actual build receipt stdout')
 receipt=strict(out[last+1:]);need(receipt=={'files':37,'static_files':35,'studio_bytes':built['bytes'],'studio_sha256':built['sha256'],'studio_embedded_wasm_sha256':embedded,'studio_binding_sha256':H(bb)},'actual sole fresh build receipt exact')
 host=info['host'];origin={'schema':'tria-r95-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r95-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,old,ob=source(r);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'native actual same fresh owner source');N=e/'native'
 need({x.relative_to(e).as_posix()for x in N.iterdir()}==NAMES_NATIVE and read(e/'native.exit')==b'0\n','actual complete native59')
 rows=read(e/'native.stdout').decode().splitlines();need([l.split('R95_IMPORTED_TRANSFORM_NATIVE ',1)[1]for l in rows if 'R95_IMPORTED_TRANSFORM_NATIVE 'in l]==NATIVE,'actual native all thirteen row markers')
 ob=read(N/'oracle.json');need([l.split('R95_IMPORTED_TRANSFORM_CONTROL ',1)[1].encode()for l in rows if 'R95_IMPORTED_TRANSFORM_CONTROL 'in l]==[ob] and sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1,'actual native reference oracle/selected test')
 o=strict(ob);need({k:v for k,v in o.items()if k not in ('ids','freshIds','singularIds','original','edited')}=={'schema':'tria-r95-native-imported-transform-reference-v1','rows':NATIVE,'viewport':[128,96],'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'unrelatedEditsRetained':True,'cameraSlotRetained':True,'hiddenSingularWitness':True,'freshIdsExact':True},'complete native genuine manual reference')
 f={x.name:pair(read(x))for x in N.iterdir()};need({k:f[k]for k in WIRE}==WIRE and len(f)==59,'literal four authored V3 GLBs and full native59')
 ids=o['ids']+o['freshIds']+o['singularIds'];need(len(o['ids'])==len(o['freshIds'])==len(o['singularIds'])==5 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'independent native fresh identities')
 save(e/'native-origin.json',{'schema':'tria-r95-native-imported-transform-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}})
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir()and not d.is_symlink()and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==723,'exact current 59 native +664 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n'and read(e/'actual.exit')==b'0\n'and read(e/'guard.exit')==b'0\n'and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual native/browser/strict guard zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h and receipt['source']==a['source'],'same actual fresh source identity')
 need(receipt['classification']=='observed_restore_imported_transform'and receipt['allExact']is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==664 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['schema']=='tria-r95-studio-imported-transform-v1'and a['targetPassed']is True and a['signals']=={'errors':[],'external':[],'http':[]}and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshIds'];need(len(ids)==5 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshIds'}=={'files':59,'completeCpuRgba':13,'nonDyadicExactPromoted':True,'oneExistingHistoryCommand':True,'hiddenSingularReference':True},'exact native independent reference')
 need(len(receipt['views'])==len(a['lanes'])==2,'genuine desktop/mobile desired lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds','crossNativeBrowserWholeAuthoredExactSyntheticSunOnly')}=={'view':view,'actualTarget':True,'nonDyadicF64Readback':True,'oneRestoreUndoRedoExact':True,'oldManualReferenceExact':True,'cameraAndExportsRetained':True,'actualTypedDenials':len(DENIALS),'rawFiles':332,'actualDownloads':6},'exact desired restore guard '+view)
  ids=l['ids']+l['freshIds']+l['singularIds'];need(len(ids)==15 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids)and v['nativeIds']==l['ids']and v['freshIds']==l['freshIds'],'actual stable browser IDs '+view)
  need(l['view']==view and l['want']is True and set(l['caps'])==set(COMMON+DENIALS+EXTRA)and l['downloadCount']==len(l['downloads'])==6 and [d['name']for d in l['denials']]==DENIALS,'actual complete desired rows, six downloads, twenty-nine typed denials '+view)
  q=l['actions']['restore'];need(q['rect']['w']>=44 and q['rect']['h']>=44 and q['id']=='restore-imported-transform' and q['event']['trusted'] is True and q['activation']==('keyboard'if view=='desktop'else'touch')and q['serialAfter']>q['serialBefore'],'actual trusted reachable restore and render '+view)
  need(set(v['crossNativeBrowserWholeAuthoredExactSyntheticSunOnly'])==set(l['crossWhole'])=={'ready','manual','restored'} and all(x['authoredJsonAndCompleteBinExact'] is True and x['excludedField']=='last synthetic sun rotation only' for x in v['crossNativeBrowserWholeAuthoredExactSyntheticSunOnly'].values()),'exact independent cross-lane authored JSON/BIN, only explicit sun comparison '+view)
 need(o['schema']=='tria-r95-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and o['source']=={'commit':h['commit'],'tree':h['tree']}and receipt['studio']==a['source']['built']==o['studio'],'actual current single fresh Studio origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild'] is True and page['studio']==o['studio']and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior,raw=exact_old(old);need(set(raw)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(raw)==419 and all(current[n]==x for n,x in raw.items()),'all419 genuine V3 old raw literal, no tolerance')
 new=set(current)-set(raw);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==304,'only desired additional raw304')
 return {'schema':'tria-r95-studio-corrected-old-controls-join-v1','priorV3Actual':prior,'priorV3IndependentActualReceipt':OLD_CONTROLS,'priorWholeIndependentAdmission':WHOLE_OLD,'priorV1AndV2FailuresPreserved':True,'priorVariant109ExactAccounted':True,'currentRawFiles':723,'literalRetainedNative':59,'literalRetainedBrowser':360,'literalRetainedTotal':419,'newBrowserRaw':304,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old);save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r95-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after its sole producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all419 V3 old and current723 join')
 need(strict(read(e/'postflight.json'))=={'schema':'tria-r95-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':664,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==753,'exact full corrected artifact inventory 753')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums)and len(sums)==752 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole752 digest rows')
 print('R95_STUDIO_CORRECTED_HARD_PASS native=59 browser=664 retained=419 new=304 manifest=752 archive=753')
def strict_hard(r,e):
 info,p,old,ob=source(r)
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
 print('R95_STUDIO_STRICT_HARD_PASS fmt/native-clippy/wasm-clippy=0/0/0 manifest=10 archive=11')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','native','post','hard','strict']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='native':native(r,e)
 elif x.mode=='post':post(r,e)
 elif x.mode=='hard':hard(r,e)
 else:strict_hard(r,e)
if __name__=='__main__':main()
