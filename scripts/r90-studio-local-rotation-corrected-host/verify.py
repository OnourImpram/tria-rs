#!/usr/bin/env python3
"""R90 corrected Studio source, one fresh Pages build, and exact old/current raw join."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess

D='scripts/r90-studio-local-rotation-corrected-host'
SOURCE=D+'/source-pins.json'
OLD=D+'/old-controls.json'
M='3701e887bccf1c54a2c3b54ec864ef1f61241652';MT='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
OLD_CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28';OLD_CT='73d5fac380054c2809fd7327fca0712e61f3ec82'
OLD_HELPER='95bb09de5fedb899f2e64a73682ed707231e07da';OLD_HT='a759c33368818ab43eb30d79571332b5d26b06a1'
PREFORMAT={'commit':'3771b95bcc51efad4c6a88eab2d06ba42fd2c7b2','tree':'a7d761950d21e3b604ad7e98f4910a6a811cb217'}
NORMALIZED={'commit':'76c710779c18ab2c6422e6368e3d9e380597da2f','tree':'01f1acd021a6e6d751300c27456b980d553e7eff'}
GUARD='scripts/r90-studio-local-rotation/verify-rotation.py'
GUARD_OLD={'bytes':37677,'sha256':'8e1172ce553e9d27d7c400488efcef6e4c95401f68c75f0fead5a8d2db6c852d'}
GUARD_CURRENT={'bytes':38167,'sha256':'1bdf12d971156aafbfb85c62a19fe024eb138bab3bc864d28c0f1837d70a0802'}
ORIGINAL_PARTIAL={'bytes':50602,'sha256':'f6f95f0f059263e4f8568775a83d220ec7e4a8270b2a061e850a106e5aa71165'}
OLD_GUARD_RECOVERY={'bytes':13803,'sha256':'208a5a6334bd0d21e25c4ad44e7eb9e715a9ac4f72a68fe1791e753dd2b60566'}
OLD_GUARD_REPLAY={'bytes':4355,'sha256':'c41ff874143f919e981ff8216c8920ce733a0524e1b7a031ac4b2c8262e2a4d4'}
OLD_GUARD_PATCH={'bytes':1723,'sha256':'ea9395c0e8efd73c8f789b47d27f62d7cbb7e62e2bb0ba5a2071c5b19c6b9f88'}
NATIVE=('before', 'rotated', 'undo', 'redo', 'restore', 'translated', 'translation-undo', 'scaled', 'scale-undo', 'fresh')
COMMON=['builtin', 'builtin-selected', 'animated', 'animated-selected', 'negative-selected', 'zero-selected', 'zero-hidden', 'zero-parent', 'zero-restored', 'local', 'child', 'parent', 'child-again', 'legacy-draft', 'legacy-translated', 'legacy-undo', 'scale-draft', 'scale-applied', 'scale-undo', 'legacy-rotate-mode', 'legacy-scale-mode', 'legacy-translate-mode', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'fresh', 'fresh-child', 'hidden-parent', 'hidden-child', 'visibility-restored', 'final-child']
DESIRED=['draft-blank', 'denied-blank', 'draft-stale', 'stale-parent', 'reselected', 'draft-valid', 'draft-enter', 'applied', 'undone', 'redone', 'restored-rotation']
DENIALS=['builtin-denied', 'animated-denied', 'negative-source', 'zero-source', 'hidden-singular-descendant', 'active-drag', 'stale-selection', 'stale-after-apply', 'antipodal-applied', 'wrong-id', 'unknown-id', 'wrong-expected', 'no-op', 'antipodal-no-op', 'negative-id', 'fractional-id', 'oversize-id', 'nan-id', 'infinite-id', 'zero-next', 'nonunit-next', 'nan-next', 'infinite-next', 'over-one-rounded', 'zero-expected', 'nonunit-expected', 'nan-expected', 'no-target', 'old-id-after-reimport', 'hidden-ancestor']
WIRES=['r90-local-rotation-'+n+'.glb' for n in ('static','negative','zero','animated')]
OLD_NO_GLB={'builtin','builtin-selected','animated','animated-selected'}
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb')}|{'native/'+n for n in WIRES}|{'native/oracle.json'}
NAMES_BROWSER_OLD={f'raw/{v}-{n}.{s}' for v in ('desktop','mobile')for n in COMMON for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in COMMON if n not in OLD_NO_GLB}
NAMES_BROWSER={f'raw/{v}-{n}.{s}' for v in ('desktop','mobile')for n in COMMON+DESIRED+DENIALS for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in COMMON+DESIRED+DENIALS if n not in OLD_NO_GLB|{'builtin-denied','animated-denied'}}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==35 and len(NAMES_BROWSER_OLD)==184 and len(NAMES_BROWSER)==426 and len(META)==29
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1'}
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
def source(r,clean):
 src=read(r/SOURCE);p=strict(src);ob=read(r/OLD);old=strict(ob)
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls'],'exact tracked owner controls')
 need(p['schema']=='tria-r90-studio-local-rotation-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r90-studio-local-rotation-admitted-old-v1','scope source exact')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']])
 need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact bound normalized/preformat/test-only canonical')
 if n!=f:identity(r,n['commit'],n['tree'],[f['commit']])
 identity(r,f['commit'],f['tree'],[c['commit']]);identity(r,OLD_CANON,OLD_CT,[M])
 need(git(r,'rev-parse',M+'^{tree}').decode().strip()==MT,'exact accepted main')
 if clean:need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source change before Web producer')
 else:
  sys.path.insert(0,str(r/'scripts'))
  from artifact_inputs import WEB_REBUILD_FILES
  changed=set(git(r,'diff','--name-only','-z','HEAD').decode().rstrip('\0').split('\0'))- {''}
  need(changed<=WEB_REBUILD_FILES,'only existing generated Web outputs may differ after shared producer')
 need(old['source']['helper']==OLD_HELPER and old['source']['tree']==OLD_HT and old['source']['canonical']==OLD_CANON and old['source']['canonicalTree']==OLD_CT and old['source']['acceptedMain']==M and old['source']['mainTree']==MT,'exact admitted earlier old source')
 prior=old['provider'];q=old['partialActual'];repair=old['guardRecovery']
 def canonical_json(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
 need(pair(canonical_json(q))==old['originalPartialReceipt']==ORIGINAL_PARTIAL and pair(canonical_json(repair))==old['guardRecoveryReceipt']==OLD_GUARD_RECOVERY,'literal prior independent failure and separate pure recovery receipts')
 need(prior==q['provider'] and prior['checkout']==OLD_HELPER and prior['tree']==OLD_HT and prior['run']==52430028003 and prior['job']==162186884837 and prior['artifact']==18105822804 and prior['original']=={'bytes':3266769,'sha256':'7a07f5016baa4ca064f8c17ce7d86689e66cb8a3be98b8493f4f2f2b474c7c3d'} and prior['decodedLog']=={'bytes':133583,'sha256':'a89f05e7bccea4cdef1c1bb5bfc60e87feb51e6bdc80b5fc284b96f273a68eed'} and prior['wholeConclusion']=='failure' and prior['terminal']['actualHardJoinFailed'] is True,'exact prior original hosted failure, uploaded complete actual evidence')
 need(q['status']=='ACTUAL_ORIGINAL_WHOLE_FAILURE_GUARD_BLOCKED_NOT_ADMITTED' and q['archiveCrc']==239 and q['manifestRows']==238 and q['actualBuiltinZeroIdBothLanes'] is True and q['pureOriginalGuardFailureReplay']['sameFrozenBuiltinIdAssertion'] is True,'original independent failure and complete raw inventory')
 need(repair['originalFailureReceipt']==ORIGINAL_PARTIAL and repair['originalArchive']==prior['original'] and repair['originalWholeConclusion']=='failure' and repair['originalHostedGuardExit']==repair['originalHostedRunnerExit']==1 and repair['originalActualBrowserExit']==1 and repair['originalNativeExit']==0 and repair['all239OriginalMembersLiteral'] is True and repair['noNewNativeBrowserCompileOrProvider'] is True and repair['sameUnmodifiedActualSourceAndBuildProvenance'] is True and repair['exactInverse'] is True and repair['localPositiveIdvalUnchanged'] is True,'separate approved pure original guard repair, not rerun')
 need(old['guardRepair']=={'old':GUARD_OLD,'repaired':GUARD_CURRENT,'patch':OLD_GUARD_PATCH,'pureReceipt':OLD_GUARD_REPLAY,'originalGuardExit':1,'originalHostedHardJoin':False,'pureReplayExit':0,'allEightNegativeControlsDenied':True} and repair['beforeGuard']==GUARD_OLD and repair['afterGuard']==GUARD_CURRENT and repair['guardOnlyPatch']==OLD_GUARD_PATCH and repair['correctedPureReceipt']==OLD_GUARD_REPLAY and pair(repair['pureReplayStdoutUtf8'].encode())==OLD_GUARD_REPLAY and strict(repair['pureReplayStdoutUtf8'].encode())==repair['correctedPureReceiptValue'],'exact original and approved guard-only replay')
 neg=repair['actualDerivedNegativeControls'];need([x['mutation']for x in neg]==['builtinActionBool','builtinPriorBool','builtinActionNegative','builtinWrongId','builtinWrongIndex','builtinIndexBool','builtinWrongName','otherImportedZero'] and all(x['rejected'] is True for x in neg),'eight actual-derived typed denials')
 w=repair['correctedPureReceiptValue'];need(w['classification']=='observed_missing_precise_rotation_controls_retained_healthy' and w['allExact'] is True and w['actualTargetLanes']==0 and w['browserEvidenceFiles']==184 and w['native']['files']==35 and w['noJs']==2 and w['raw']==q['allMembers']['actual.json'] and w['source']['commit']==OLD_HELPER and w['source']['tree']==OLD_HT and w['source']['runId']==prior['run'],'admitted pure complete old scope')
 need(old['all239Members']==q['allMembers'] and len(old['all239Members'])==239 and set(old['retainedRaw'])==NAMES_NATIVE|NAMES_BROWSER_OLD and len(old['retainedRaw'])==219 and all(old['all239Members'][x]==v for x,v in old['retainedRaw'].items()),'prior whole239 and complete retained219 pins')
 need(old['oldGuardReceipt']==q['originalGuardReceiptEmpty']==repair['originalHostedReceipt']==pair(b'') and old['oldGuardStderr']==old['all239Members']['guard.stderr'] and old['oldRuntimeActual']=={'nativeExit':0,'browserExit':1,'oldTargetAbsentBoth':True,'nativeRows':10,'nativeFiles':35,'browserFiles':184,'noJs':2,'newStudioBuild':False,'newWebBuild':False},'prior real old observation and true original guard failure')
 for name,rec in old['frozenCanonicalFiles'].items():
  need(pair(git(r,'show',c['commit']+':'+name))==rec,'canonical actual frozen V1 file '+name)
 need(old['frozenCanonicalFiles'][GUARD]==GUARD_OLD and pair(git(r,'show',f['commit']+':'+GUARD))==GUARD_CURRENT and pair(git(r,'show',n['commit']+':'+GUARD))==GUARD_CURRENT and pair(read(r/GUARD))==GUARD_CURRENT,'separate approved verifier-only recovery overlay in preformat, original canonical unchanged')
 cjs='scripts/r90-studio-local-rotation/rotation-browser.cjs'
 need(pair(git(r,'show',c['commit']+':'+cjs))==pair(git(r,'show',f['commit']+':'+cjs))==pair(git(r,'show',n['commit']+':'+cjs))==pair(read(r/cjs)),'literal unchanged browser fixture')
 need(set(p['ownerFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r90_local_rotation_tests.rs','scripts/r90-studio-local-rotation/rotation-browser.cjs',GUARD},'exact six owner source paths')
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact normalized owner Studio source '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio')
 need(inputs==p['studioInputs'],'complete normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact actual current compile source '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 need(run>prior['run'] and attempt>0 and job=='fresh-web','actual single shared fresh host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r90-studio-corrected-source-preflight-v1','host':host,'normalized':n,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentPureRecoveryAdmitted':True,'oldHostedHardJoinSucceeded':False,'allStudioSourceBytesExact':True},p,old,ob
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
 host=info['host'];origin={'schema':'tria-r90-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r90-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir() and not d.is_symlink() and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==461,'exact current 35 native +426 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n' and read(e/'actual.exit')==b'0\n' and read(e/'guard.exit')==b'0\n' and not read(e/'actual.stderr') and not read(e/'guard.stderr'),'actual native/browser/strict observer zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['schema']=='tria-r90-studio-local-rotation-receipt-v1' and receipt['classification']=='observed_precise_parent_local_rotation' and receipt['allExact'] is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==426 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshNodeIds'];need(len(ids)==8 and ids==sorted(set(ids)) and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshNodeIds'}=={'files':35,'completeCpuRgba':10,'completeSceneJson':10,'completeGlb':10,'exactAuthoredWires':4,'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'antipodalMatrixExact':True,'finiteWorldOverflowAndSingularDescendantWitnesses':True,'completeUndoRedoExact':True,'translationScaleRetained':True},'exact native independent reference result')
 need([v['view']for v in receipt['views']]==['desktop','mobile'] and len(receipt['views'])==2,'genuine both desired viewport lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need(v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds'] and len(v['nativeIds'])==len(v['freshIds'])==4 and v['nativeIds']+v['freshIds']==sorted(set(v['nativeIds']+v['freshIds'])),'actual exact distinct native browser selection IDs')
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'completeRows':73,'rawFiles':213,'typedDenials':30,'rotationOnlyFullJsonBinExact':True,'antipodalNoOp':True,'legacyTranslationScaleGizmoRetained':True,'actualPointerOwnerCancellationRetained':True,'inactiveTabOrderRetained':True,'hiddenSingularDescendantDenial':True},'actual scoped current route '+view)
  need(l['want'] is True and len(l['denials'])==30 and [d['name']for d in l['denials']]==DENIALS and l['downloads']==0,'actual desired typed calls '+view)
 need(o['schema']=='tria-r90-studio-build-origin-v1' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')} and o['source']=={'commit':h['commit'],'tree':h['tree']} and receipt['studio']==a['source']['built']==o['studio'],'actual current fresh origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild'] is True and page['studio']==o['studio'] and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html')) and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'archive actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw']
 need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==219 and all(current[x]==v for x,v in prior.items()),'all219 complete old raw exact, no pixel tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==242,'only intended desired additional raw paths')
 return {'schema':'tria-r90-studio-corrected-old-controls-join-v1','priorOriginal':old['provider'],'priorOriginalFailedIndependentReceipt':old['originalPartialReceipt'],'priorPureGuardRecoveryIndependentReceipt':old['guardRecoveryReceipt'],'priorHostedHardJoinSucceeded':False,'priorPureGuardRecovered':True,'currentRawFiles':461,'literalRetainedNative':35,'literalRetainedBrowser':184,'literalRetainedTotal':219,'newBrowserRaw':242,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r,True);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old)
 save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r90-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r,False)
 need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after shared Web producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all219 old and current461 join')
 postflight=strict(read(e/'postflight.json'))
 need(postflight=={'schema':'tria-r90-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':426,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'}
 actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file() or x.is_symlink()}
 need(set(actual)==expected and len(actual)==491,'exact full corrected artifact inventory 491')
 lines=read(e/'SHA256SUMS').decode().splitlines();sums={}
 for line in lines:
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums) and len(sums)==490 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole490 digest rows')
 print('R90_STUDIO_CORRECTED_HARD_PASS native=35 browser=426 retained=219 new=242 manifest=490 archive=491')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','post','hard']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='post':post(r,e)
 else:hard(r,e)
if __name__=='__main__':main()
