#!/usr/bin/env python3
"""R93 corrected Studio exact source, sole fresh Pages build and admitted genuine old raw join."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess
D='scripts/r93-studio-frame-group-corrected-host';SOURCE=D+'/source-pins.json';OLD=D+'/old-controls.json'
M='5bfa7b5177bfd65b0f041a8860b88cca199b2974';MT='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
OLD_CANON='da298ef4f01571925a1e71f38a782f47030ff03f';OLD_CT='545014c84392f1eb0de5906ec31ccf88ab3a7e4e'
OLD_HELPER='afc3f194aa4f3c960c468c6716180bd9888e31b7';OLD_HT='d3f9b018ba1d721499a5c71622fb824c04caaed2'
PREFORMAT={'commit':'3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b','tree':'9a88416d696a8870c6d2370b924a192014511809'};NORMALIZED={'commit':'08f95888fa998e71b53ec1f8126ebb83161a8c0d','tree':'c11579e969636ab19bb39c03b2a3ba5d9b100351'}
GUARD='scripts/r93-studio-frame-group/verify-frame-group.py';CJS='scripts/r93-studio-frame-group/browser.cjs';NATIVE_SOURCE='apps/studio/src/r93_frame_group_tests.rs'
OLD_ACTUAL_RECEIPT={'bytes': 268048, 'sha256': '31e89e651a9095a2ce38897a325551f359871386f25883c6e6ea96e664ebd293'}
OLD_WHOLE_RECEIPT={'bytes': 3517, 'sha256': 'ed0951c8894f90d2b2840495935c4317352fcbb450c41f4f2b7a917ee86336bb'}
OLD_CONTROLS={'bytes': 371545, 'sha256': '3f6441cb8fe5084dc115b1d18a4794c3031aa7af3a053b87bdf726dcd0bb4439'}
OLD_AUDITOR_REPAIR={'bytes': 1094, 'sha256': 'a9a586ec4ba84119edca86f9e69daf3f92b3a3e8eb231dd65b2a06cc9d8f9e49'}
NATIVE=['whole', 'hidden', 'child-prepared', 'child-framed', 'child-returned', 'group-prepared', 'reference-framed', 'reference-restored', 'empty', 'group-hidden', 'group-visible-restored', 'fresh']
COMMON=['builtin', 'builtin-selected', 'local', 'outlier-selected', 'outlier-hidden', 'group-default', 'child', 'child-prepared', 'child-framed', 'child-returned', 'group-prepared', 'group-folded', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'group-unfolded', 'left-hidden', 'nested-hidden', 'empty-visible-group', 'group-visible-restored', 'empty-selected', 'group-hide', 'group-hidden', 'group-hide-undo', 'fresh']
DESIRED=['builtin-denied', 'no-selection-denied', 'hidden-outlier-denied', 'leaf-denied', 'stale-denied', 'unknown-denied', 'negative-denied', 'fraction-denied', 'unsafe-denied', 'nan-denied', 'infinite-denied', 'active-drag-denied', 'group-framed', 'repeat-denied', 'legacy-active-denied', 'group-returned', 'group-framed-reset', 'reset-after-group', 'group-reprepared', 'all-hidden-denied', 'empty-denied', 'hidden-group-denied', 'group-framed-fresh']
DENIALS=['builtin-denied', 'no-selection-denied', 'hidden-outlier-denied', 'leaf-denied', 'stale-denied', 'unknown-denied', 'negative-denied', 'fraction-denied', 'unsafe-denied', 'nan-denied', 'infinite-denied', 'active-drag-denied', 'repeat-denied', 'legacy-active-denied', 'all-hidden-denied', 'empty-denied', 'hidden-group-denied']
WIRE={'r93-frame-group.glb':{'bytes':2100,'sha256':'d0f0b5bc6e9d81c7e9089e9ea4d06ec5ed6901848f11a0e0874f5c2ada859e1b'}}
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb','tree.json')}|{'native/'+n for n in WIRE}|{'native/oracle.json'}
def browser_names(rows):
 return {f'raw/{v}-{n}.{s}'for v in ('desktop','mobile')for n in rows for s in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in rows if not n.startswith('builtin')}
NAMES_BROWSER_OLD=browser_names(COMMON);NAMES_BROWSER=browser_names(COMMON+DESIRED)
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==50 and len(NAMES_BROWSER_OLD)==204 and len(NAMES_BROWSER)==386 and len(META)==29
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
def exact_old(old):
 q=old['priorIndependentActual'];prior=old['provider'];cj=lambda x:(json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
 need(pair(cj(q))==old['priorIndependentActualReceipt']==OLD_ACTUAL_RECEIPT,'literal independent complete old scope')
 wb=old['priorWholeAdmissionRaw'].encode();whole=strict(wb);need(pair(wb)==old['priorWholeIndependentActualReceipt']==OLD_WHOLE_RECEIPT,'literal root whole admission')
 need(whole['schema']=='tria-r93-whole-old-admission-v1' and whole['acceptedMain']==M and whole['canonical']==OLD_CANON and whole['canonicalTree']==OLD_CT and whole['helper']==OLD_HELPER and whole['helperTree']==OLD_HT and whole['run']==52502667841,'actual exact whole old source and run')
 need(whole['rootGuard']=='37e399d7d3acaaa02564015a628074e3008af6bbfb05cb94ac82b56f4388d58a' and whole['helperManifest']=='73c56fcf8c9b5640db1ead5653267da9fabbd683db2286e0536b63cbe233924c' and whole['all8ActualSuccess']is whole['allSixIndependentActual']is True and whole['allOriginalArtifacts']==12,'whole genuine scope admission only')
 need(len(whole['jobs'])==8 and {j['id']for j in whole['jobs']}=={162428264714,162428265114,162428265129,162428265229,162428265484,162428590108,162428590128,162428590211} and all(j['status']=='completed'and j['conclusion']=='success'for j in whole['jobs']) and len(whole['scopes'])==6,'all8 actual provider terminal success')
 need(next(x for x in whole['scopes']if x['name']=='studio')['receiptSha256']==OLD_ACTUAL_RECEIPT['sha256'] and next(x for x in whole['scopes']if x['name']=='studio')['receiptBytes']==OLD_ACTUAL_RECEIPT['bytes'],'exact scope admitted separately')
 rb=old['independentAuditorTransportRepairRaw'].encode();rep=strict(rb);need(pair(rb)==old['independentAuditorTransportRepair']==OLD_AUDITOR_REPAIR and rep['onlyExactFirstMarkerPrefixAndOrderedRows']is rep['originalFrozenGuardAndHardReplayAlreadyPassedBeforeFailure']is rep['noSourceOrThresholdChange']is True and rep['actualRuntimeReexecuted']is False,'original independent audit parser-only issue preserved, not a provider failure')
 need(q['classification']=='R93_STUDIO_SCOPED_GENUINE_OLD_ACTUAL_COMPLETE_PASS' and q['genuineOldComplete']is q['currentArchivedNative50Browser204RawComplete']is q['oldMissingGroupCameraUiAndNativeApiActual']is q['hostedManifestAll273OrderedExact']is True and q['actualNativeBrowserRerunByAuditor']is False and q['wholeRunAdmissionNotClaimed']is True and q['nativeRawCount']==50 and q['browserRawCount']==204 and q['crc']==274 and q['manifestRows']==273,'actual independent scope success distinct whole')
 need(prior=={'run':52502667841,'job':162428265229,'artifact':18136277690,'wholeConclusion':'success','scopeConclusion':'success','original':{'bytes':2888767,'sha256':'632a8d5e6b31393db0741398b7be160c5c0388e1f0791c6e376e569ae5911a56'},'log':{'bytes':161340,'sha256':'de908273df166b32dcc7d08afb1b42eb1eac86d6c3861f073533d94b50220e16'}} and q['archive']==prior['original'] and q['provider']=={'run':prior['run'],'job':prior['job'],'artifact':prior['artifact'],'attempt':1,'log':prior['log'],'scopeConclusion':'success','wholeRunConclusionNotClaimed':True},'exact original actual provider/log')
 need(q['source']['acceptedMain']==M and q['source']['canonical']==OLD_CANON and q['source']['helper']==OLD_HELPER and q['source']['tree']==OLD_HT,'prior actual source')
 proof=q['sourceProof'];need(proof['source']['canonical']=={'commit':OLD_CANON,'tree':OLD_CT,'parent':M} and proof['source']['acceptedBase']=={'commit':M,'tree':MT} and proof['actualPriorNativeOrBrowserReused']is False and proof['newStudioOrWebWasmBuild']is False and proof['actualPriorTarRead']is proof['exact37Files']is proof['exact35SourceStaticFiles']is True,'prior exact accepted deployed Studio reused, old observations fresh')
 need(old['acceptedInputs']=={'count':288,'sha256':'daac89eb5555481497cd1b2af5dce272990e62e85723a3ad3d1580aec031de65'} and old['canonicalInputs']==q['source']['compilerClosure']=={'count':289,'sha256':'941fbe76e5fc6a72681d6e87388d4fd7aa21d20285799a92d99ba43c844a8258'},'prior compiler closures exact')
 w=q['frozenReceipt'];need(pair(cj(w))==q['frozenOriginalGuardReceiptLiteral']=={'bytes':4639,'sha256':'925c279ebf0f91c2db58d1e3ccd55023095357830f94c43fd5372e7e34f12446'},'literal old frozen guard')
 need(w['classification']=='observed_missing_group_camera_frame' and w['allExact']is True and w['actualTargetLanes']==2 and w['browserEvidenceFiles']==204 and w['noJs']==2 and w['source']['commit']==OLD_HELPER and w['source']['runId']==prior['run'],'genuine old native and desktop/mobile observations')
 for v,view in zip(w['views'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':False,'retainedDirectMeshFrameReturn':True,'retainedHierarchyVisibilityGesture':True,'visibleGroupBoundsFit':False,'cameraOnlyFullDocumentGlbTreeExact':False,'pausedReturnFullRawExact':False,'actualTypedDenials':0,'rawFiles':102},'genuine old lacking group camera only '+view)
 need(q['hardOriginalPureReplay']=='R93_STUDIO_OLD_HARD_PASS actualMissingGroupCameraFrame native50 browser204 archive274 manifest273 priorActualStudioNoRebuild\n','mandatory original hosted hard gate exact')
 m={n:{'bytes':x['bytes'],'sha256':x['sha256']}for n,x in q['members'].items()};need(m==old['all274Members'] and len(m)==274,'all original274 archive members')
 raw=old['retainedRaw'];need(set(raw)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(raw)==254 and all(m[n]==x for n,x in raw.items()),'all254 complete old raw exact')
 need(old['oldRuntimeActual']=={'nativeExit':0,'browserExit':1,'guardExit':0,'runnerExit':0,'oldTargetAbsentBoth':True,'nativeRows':12,'nativeFiles':50,'browserFiles':204,'noJs':2,'newStudioBuild':False,'newWebBuild':False} and q['exitCodes']=={'native.exit':'0\n','actual.exit':'1\n','guard.exit':'0\n','runner.exit':'0\n'},'actual exit distinctions')
 return q,prior
def source(r,clean):
 src=read(r/SOURCE);p=strict(src);ob=read(r/OLD);old=strict(ob)
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls']==OLD_CONTROLS,'literal tracked old controls')
 need(p['schema']=='tria-r93-studio-frame-group-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r93-studio-frame-group-admitted-old-v1','exact source scope')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']]);need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact normalized/preformat/canonical')
 if n!=f:identity(r,n['commit'],n['tree'],[f['commit']])
 identity(r,f['commit'],f['tree'],[OLD_CANON]);identity(r,OLD_CANON,OLD_CT,[M]);identity(r,OLD_HELPER,OLD_HT,[OLD_CANON]);identity(r,M,MT,['c7e8fea3f25f7da723e5d6bace0705e51477e938','b1bc95a59b5ed1236f87f0302bf8b9237f093f79'])
 if clean:need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source change before Web producer')
 else:
  sys.path.insert(0,str(r/'scripts'))
  from artifact_inputs import WEB_REBUILD_FILES
  changed=set(git(r,'diff','--name-only','-z','HEAD').decode().rstrip('\0').split('\0'))- {''}
  need(changed<=WEB_REBUILD_FILES,'only existing generated Web outputs may differ after shared producer')
 q,prior=exact_old(old)
 need(old['frozenCanonicalFiles']==p['frozenCanonicalFiles'],'exact frozen owner test pins')
 for name,rec in old['frozenCanonicalFiles'].items():need(pair(git(r,'show',OLD_CANON+':'+name))==rec,'canonical frozen '+name)
 for name in (GUARD,CJS):need(pair(git(r,'show',OLD_CANON+':'+name))==pair(git(r,'show',f['commit']+':'+name))==pair(git(r,'show',n['commit']+':'+name))==pair(read(r/name)),'literal unchanged browser and guard '+name)
 need(git(r,'show',f['commit']+':'+NATIVE_SOURCE)==git(r,'show',OLD_CANON+':'+NATIVE_SOURCE),'preformat frozen native fixture literal')
 need(set(p['ownerFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs',NATIVE_SOURCE,CJS,GUARD},'exact six owner source paths')
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact current normalized owner '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio');need(inputs==p['studioInputs'],'complete current normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'literal current compiler input '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>prior['run'] and attempt>0 and job=='fresh-web','actual single fresh current host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r93-studio-corrected-source-preflight-v1','host':host,'normalized':n,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentAdmitted':True,'oldHostedHardJoinSucceeded':True,'oldIndependentAuditParserRepairPreserved':True,'oldWholeActualSuccess':True,'allStudioSourceBytesExact':True},p,old,ob
def pre(r,e):
 info,p,old,ob=source(r,True);save(e/'source-preflight.json',info)
 with (e/'prior-old-controls.json').open('xb')as f:f.write(ob)
def binding(r,pages,e):
 info,p,old,ob=source(r,True)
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
 host=info['host'];origin={'schema':'tria-r93-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r93-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,old,ob=source(r,True);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'native actual same fresh owner source');N=e/'native'
 need({x.relative_to(e).as_posix()for x in N.iterdir()}==NAMES_NATIVE and read(e/'native.exit')==b'0\n','actual complete native50')
 rows=read(e/'native.stdout').decode().splitlines();need([l.split('R93_FRAME_GROUP_NATIVE ',1)[1]for l in rows if 'R93_FRAME_GROUP_NATIVE 'in l]==NATIVE,'actual native all twelve row markers')
 ob=read(N/'oracle.json');need([l.split('R93_FRAME_GROUP_CONTROL ',1)[1].encode()for l in rows if 'R93_FRAME_GROUP_CONTROL 'in l]==[ob] and sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1,'actual native reference oracle/selected test')
 o=strict(ob);need(o['rows']==NATIVE and all(o[k]is True for k in ('nativeReferenceOnly','actualDirectMeshFrameReturn','meshlessGroupDirectDenied','hiddenAndOutsideExcluded','allGroupVerticesInside','cameraOnlyDocumentGlbTreeExact','fullReferenceRestoreExact','visibilityUndoAndFreshExact')),'native camera/visibility/history/GLB reference truth')
 f={x.name:pair(read(x))for x in N.iterdir()};need({k:f[k]for k in WIRE}==WIRE and len(f)==50,'literal authored GLB and full native50')
 ids=o['ids']+o['freshIds'];need(len(ids)==18 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'independent native fresh identities')
 save(e/'native-origin.json',{'schema':'tria-r93-native-frame-group-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}})
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir()and not d.is_symlink()and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==436,'exact current 50 native +386 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n'and read(e/'actual.exit')==b'0\n'and read(e/'guard.exit')==b'0\n'and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual native/browser/strict guard zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['classification']=='observed_meshless_group_camera_frame'and receipt['allExact']is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==386 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['schema']=='tria-r93-studio-frame-group-v1'and a['targetPassed']is True and a['signals']=={'errors':[],'external':[],'http':[]}and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshNodeIds'];need(len(ids)==18 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshNodeIds'}=={'files':50,'completeCpuRgba':12,'nativeReferenceOnly':True,'actualDirectMeshFrameReturn':True,'meshlessGroupDirectDenied':True,'hiddenAndOutsideExcluded':True,'allGroupVerticesInside':True,'cameraOnlyDocumentGlbTreeExact':True,'fullReferenceRestoreExact':True,'visibilityUndoAndFreshExact':True},'exact native independent reference')
 need(len(receipt['views'])==len(a['lanes'])==2,'genuine desktop/mobile desired lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'retainedDirectMeshFrameReturn':True,'retainedHierarchyVisibilityGesture':True,'visibleGroupBoundsFit':True,'cameraOnlyFullDocumentGlbTreeExact':True,'pausedReturnFullRawExact':True,'actualTypedDenials':17,'rawFiles':193},'exact desired group camera guard '+view)
  ids=l['ids']+l['freshIds'];need(len(ids)==18 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids)and v['nativeIds']==l['ids']and v['freshIds']==l['freshIds'],'actual stable browser IDs '+view)
  need(l['view']==view and l['want']is True and set(l['caps'])==set(COMMON+DESIRED)and l['downloads']==0 and l['oldDirectGroupDenied']is True and [d['name']for d in l['denials']]==DENIALS,'actual complete desired rows and seventeen typed denials '+view)
  for k in ('groupFrame','groupReturn','groupFrameReset','groupFrameFresh','legacyFrame','legacyReturn','fold','unfold'):
   q=l['actions'][k];need(q['rect']['w']>=44 and q['rect']['h']>=44 and q['event']['trusted']is True and q['activation']==('keyboard'if view=='desktop'else'touch'),'actual trusted reachable action '+view+' '+k)
 need(o['schema']=='tria-r93-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and o['source']=={'commit':h['commit'],'tree':h['tree']}and receipt['studio']==a['source']['built']==o['studio'],'actual current single fresh Studio origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild']is True and page['studio']==o['studio']and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw'];need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==254 and all(current[n]==x for n,x in prior.items()),'all254 complete genuine old raw literal, no tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==182,'only desired additional raw182')
 return {'schema':'tria-r93-studio-corrected-old-controls-join-v1','priorOriginal':old['provider'],'priorIndependentActualReceipt':old['priorIndependentActualReceipt'],'priorWholeIndependentActualReceipt':old['priorWholeIndependentActualReceipt'],'priorHostedHardJoinSucceeded':True,'priorIndependentAuditParserRepairPreserved':True,'currentRawFiles':436,'literalRetainedNative':50,'literalRetainedBrowser':204,'literalRetainedTotal':254,'newBrowserRaw':182,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r,True);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old);save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r93-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r,False);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after shared Web producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all254 old and current436 join')
 need(strict(read(e/'postflight.json'))=={'schema':'tria-r93-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':386,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==466,'exact full corrected artifact inventory 466')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums)and len(sums)==465 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole465 digest rows')
 print('R93_STUDIO_CORRECTED_HARD_PASS native=50 browser=386 retained=254 new=182 manifest=465 archive=466')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','native','post','hard']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='native':native(r,e)
 elif x.mode=='post':post(r,e)
 else:hard(r,e)
if __name__=='__main__':main()
