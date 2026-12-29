#!/usr/bin/env python3
"""R94 corrected Studio exact source, sole fresh Pages build, genuine V1 old raw + V2 hosted pure admission."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess
D='scripts/r94-studio-selected-branch-glb-corrected-host';SOURCE=D+'/source-pins.json';OLD=D+'/old-controls.json'
M='3b525c95b7b272b73f0997abf4ec4d05ad6b2012';MT='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
V1='d3a90af81661d5ac10ca9b97020cd17813b21905';V1T='2d1863b594547b0ccc7e087f597107ce52704a9c'
OLD_CANON='47822bead80a53b0fcc87c689fd6da8e2aef0507';OLD_CT='007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2'
OLD_HELPER='2ed0851f086b6244fce3dbefab9ddbe9a65bbe33';OLD_HT='ad44865967da05d7140455ae8ad9968d3deb127c'
SUPP='c7fa74f547561ffe374492d1af94459e6081290e';SUPPT='fd1f89a54a89d3f88d7565b1e16631c1029a2cd4'
PREFORMAT={'commit':'0552894606e4dd8cc866a47a5c5e21cd0e2738ab','tree':'59cc6a500eb202373ddf4483c1d78708afc41c65'};NORMALIZED={'commit':'e00163c1a66841b53da345f77080dd4bcaa7f4b2','tree':'11523de2f607d22a468859e495087d206b6a9c2e'}
GUARD='scripts/r94-studio-selected-branch-glb/verify-selected-branch.py';CJS='scripts/r94-studio-selected-branch-glb/browser.cjs';NATIVE_SOURCE='apps/studio/src/r94_selected_branch_glb_tests.rs'
V1_GUARD={'bytes':29217,'sha256':'32fe6985f53d42e5914f132aaed7137bfa5e4debc47aabf99d089f38d5a7720b'}
V2_GUARD={'bytes':29215,'sha256':'cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c'}
OLD_ACTUAL_RECEIPT={'bytes':52443,'sha256':'dd8f7e6e3a87331d80b20f0e6d8876e304dc060213c1bdb461120fdbab2278f2'}
OLD_WHOLE_RECEIPT={'bytes':2386,'sha256':'674072850f765ce0491fd50424c604332464bb14fc2b9b6d5939d829be313e3f'}
OLD_CONTROLS={'bytes':112472,'sha256':'5f7f73db70ef46a93ddc9fb9ec202d5730b2ef4119b17a335eabf827beb00146'}
OLD_REPLAY={'bytes':4704,'sha256':'d003aebf9804de47c5e743bea97efbb929ec5c00138e9e3e82a7fcd2ca28e620'}
NATIVE=['whole','hidden','module','module-framed','module-returned','deep','empty','module-restored','fresh']
COMMON=['builtin','builtin-selected','local','hidden-selected','hidden','module','whole-download','module-folded','module-unfolded','module-framed','module-returned','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','deep','empty','peer-selected','peer-tombstoned','peer-undone','module-restored','module-redo-hidden','fresh','fresh-selected','animated','animated-selected']
DESIRED=['builtin-denied','no-selection-denied','hidden-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','module-download','active-drag-denied','deep-download','empty-denied','tombstone-denied','restored-download','prior-id-denied','animated-denied','reopened','reopened-selected']
DENIALS=['builtin-denied','no-selection-denied','hidden-denied','stale-denied','unknown-denied','negative-denied','fraction-denied','unsafe-denied','nan-denied','infinite-denied','active-drag-denied','empty-denied','tombstone-denied','prior-id-denied','animated-denied']
WIRE={'r94-selected-branch.glb':{'bytes':2640,'sha256':'cc5dab5920fbe841de169e7a3ec0b180432e6143e2701fa143086ef5a6700256'}}
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb','tree.json')}|{'native/'+n for n in WIRE}|{'native/oracle.json','native/module-reference.glb','native/deep-reference.glb','native/module-all-reference.glb'}
NO_GLB={'builtin','builtin-selected','builtin-denied','animated','animated-selected','animated-denied'}
def browser_names(rows,downloads):
 return {f'raw/{v}-{n}.{s}'for v in ('desktop','mobile')for n in rows for s in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in rows if n not in NO_GLB}|{f'raw/{v}-{n}.download.glb'for v in ('desktop','mobile')for n in downloads}
NAMES_BROWSER_OLD=browser_names(COMMON,['whole']);NAMES_BROWSER=browser_names(COMMON+DESIRED,['whole','module-download','deep-download','restored-download'])
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==41 and len(NAMES_BROWSER_OLD)==202 and len(NAMES_BROWSER)==364 and len(META)==29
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
 qb=old['priorIndependentActualRaw'].encode();q=strict(qb);prior=old['priorV1Original'];supp=old['priorV2Actual']
 need(pair(qb)==old['priorIndependentActualReceipt']==OLD_ACTUAL_RECEIPT,'exact independent archived V1/V2 old admission')
 wb=old['wholeOldAdmissionRaw'].encode();whole=strict(wb);need(pair(wb)==old['wholeOldAdmissionPin']==OLD_WHOLE_RECEIPT,'literal root whole admission')
 need(whole['schema']==1 and whole['acceptedMain']==M and whole['v1']=={'canonical':V1,'helper':OLD_HELPER,'run':52535583091,'whole':'5 success / 3 failure; original failures preserved'} and whole['v2']=={'canonical':OLD_CANON,'tree':OLD_CT,'helper':SUPP,'run':52538755939,'whole':'3 targeted success; no GPU/CPU/Plane/PLY runtime repeated','exactCorrections':['SDK 3 qualified fixture calls only','Studio verifier one escaped-close removal only']},'exact old whole V1 failure and V2 targeted success')
 need(len(whole['scopes'])==6 and next(v for v in whole['scopes']if v['name']=='Studio')=={'name':'Studio','actual':'V1 original raw; V2 hosted archive-only supplement','receiptSha256':OLD_ACTUAL_RECEIPT['sha256']},'all six admitted, distinct Studio actual')
 need(q['schema']=='tria-r94-studio-old-archived-hosted-independent-actual-PASS-v1' and q['originalFailureAndEmptyReceiptPreserved']is q['originalActualAll263CRCAnd262ManifestReread']is q['priorMainActualDeployment37DirectReread']is q['newActualPureReplayByteExactBothPriorIndependentLocal']is q['actualHostedPreflightReconstructedByteExact']is q['actualHostedSupplementReconstructedByteExact']is True and q['originalNative41']==41 and q['originalBrowser202']==202,'genuine old raw and hosted archive-only correction admitted')
 need(prior==q['originalActual']=={'artifact':18149738559,'artifactUploadOutcome':'success','hardGateOutcome':'failure','job':162539901302,'log':{'bytes':135815,'sha256':'d9546b8b9d61c539edc5171b9a1364798326db1d354021f98e80fe4b028bc4a4'},'observerWorkflowOutcome':'failure','original':{'bytes':3123438,'sha256':'6185197ad40ac81327412c9827b54d8c7ef07171030c20d209dcfc47a343d174'},'originalJobConclusion':'failure','run':52535583091},'exact V1 original failed provider')
 need(supp==q['provider'] and supp['run']==52538755939 and supp['job']==162550740573 and supp['artifact']==18152212341 and supp['archive']=={'bytes':6544,'sha256':'4c1968b5e09781c429717af5c43ac46ce2a4a170dcfc4a87083807d0490b030d'} and supp['log']=={'bytes':106073,'sha256':'d50cdbdb7644ff7ce4f9c6b5ce4b32b320fc68ef717b1253b01bf71e5aa4c02e'} and supp['conclusion']=='success' and supp['currentActualTerminalHardPass']is supp['all7ActualArchiveMembersCRC']is True and supp['manifestRows']==6,'exact actual V2 pure hosted terminal')
 sb=old['priorV2HostedSupplementRaw'].encode();s=strict(sb);rb=old['priorV2PureReplayRaw'].encode();w=strict(rb)
 need(pair(sb)==old['priorV2HostedSupplementPin']==q['actualNewMembers']['supplemental.json'] and s==q['actualHostedResult'] and pair(rb)==old['priorV2PureReplayPin']==q['newActualPureReplay']==q['actualNewMembers']['replay.json']==OLD_REPLAY and w==s['actualGuardResult'],'literal actual hosted replay and result')
 need(s['actualPureReplayExit']==0 and s['actualPureReplayStderrEmpty']is s['noCurrentNativeBrowserBuild']is s['actualOldMissingFeatureAndHealthyWholeControls']is s['exactTwoByteInverse']is True and s['currentHosted']=={'attempt':1,'commit':SUPP,'job':'r94-studio-old-archived','runId':supp['run'],'tree':SUPPT} and s['originalVerifier']==V1_GUARD and s['correctedVerifier']==V2_GUARD,'same archived observations, exact two-byte verifier correction only')
 need(s['originalStatuses']==old['priorV1Statuses']=={'native':0,'browser':1,'guard':1,'runner':1,'originalJobFailure':True,'receiptEmpty':True} and old['priorV2Statuses']=={'replay':0,'runner':0,'jobSuccess':True,'noNativeBrowserBuild':True},'original failure and empty receipt remain distinct')
 need(q['source']['canonical']==OLD_CANON and q['source']['canonicalTree']==OLD_CT and q['source']['canonicalParent']==V1 and q['source']['originalHelper']==OLD_HELPER and q['source']['originalHelperTree']==OLD_HT and q['source']['helper']==SUPP and q['source']['tree']==SUPPT and q['source']['base']==M and q['source']['baseTree']==MT and q['source']['all293LiteralOriginalCurrent']is True,'prior source exact')
 need(w['classification']=='observed_missing_selected_branch_glb' and w['allExact']is True and w['actualTargetLanes']==2 and w['browserEvidenceFiles']==202 and w['noJs']==2 and w['source']['commit']==OLD_HELPER and w['source']['runId']==prior['run'] and w['source']['buildCommit']==M and w['source']['built']['inputCount']==292,'actual old absence plus admitted prior whole')
 for v,view in zip(w['views'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':False,'wholeDownloadRetained':True,'selectedBranchDownloadExact':False,'selectedReimportExact':False,'noSceneCameraHistoryMutation':False,'actualTypedDenials':0,'rawFiles':101},'old actual no selected export '+view)
 need(w['native']['files']==41 and w['native']['completeCpuRgba']==9 and w['native']['wholeAndReducedReferences']is w['native']['ancestorShellWorldPlacement']is True,'old genuine native reference')
 m=q['originalActualAllMembers'];new=q['actualNewMembers'];raw=old['retainedRaw']
 need(len(m)==263 and len(new)==7 and m['receipt.json']==pair(b'') and all(m[x]==pair(b'1\n')for x in ('actual.exit','guard.exit','runner.exit')) and m['native.exit']==pair(b'0\n') and all(new[x]==pair(b'0\n')for x in ('replay.exit','runner.exit')) and new['replay.stderr']==pair(b''),'old archive exact complete failure and V2 seven evidence')
 need(set(raw)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(raw)==243 and all(m[n]==x for n,x in raw.items()) and old['oldRawComplete']is old['oldV1OriginalFailurePreserved']is True,'all243 complete old raw exact')
 return q,prior,supp
def source(r):
 src=read(r/SOURCE);p=strict(src);ob=read(r/OLD);old=strict(ob)
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls']==OLD_CONTROLS,'literal tracked old controls')
 need(p['schema']=='tria-r94-studio-selected-branch-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r94-studio-selected-branch-admitted-old-v1-v2','exact source scope')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']]);need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact normalized/preformat/effective canonical')
 if n!=f:identity(r,n['commit'],n['tree'],[f['commit']])
 identity(r,f['commit'],f['tree'],[OLD_CANON]);identity(r,OLD_CANON,OLD_CT,[V1]);identity(r,V1,V1T,[M]);identity(r,OLD_HELPER,OLD_HT,[V1]);identity(r,SUPP,SUPPT,[OLD_CANON]);identity(r,M,MT,['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49'])
 need(not git(r,'status','--porcelain','--untracked-files=no'),'standalone Studio source stays clean throughout')
 q,prior,supp=exact_old(old)
 old_guard=git(r,'show',V1+':'+GUARD);new_guard=git(r,'show',OLD_CANON+':'+GUARD)
 need(pair(old_guard)==V1_GUARD and pair(new_guard)==V2_GUARD and old_guard==git(r,'show',OLD_HELPER+':'+GUARD) and new_guard==git(r,'show',SUPP+':'+GUARD),'exact historical failed and archived corrected guard blobs')
 need(old_guard.count(rb"([A-Za-z0-9+/=]+)'\)\)")==1 and old_guard.replace(rb"([A-Za-z0-9+/=]+)'\)\)",rb"([A-Za-z0-9+/=]+)'\)",1)==new_guard,'exact two-byte provenance regex inverse')
 need(old['frozenCanonicalFiles']==p['frozenCanonicalFiles'],'exact frozen owner test pins')
 for name,rec in old['frozenCanonicalFiles'].items():need(pair(git(r,'show',OLD_CANON+':'+name))==rec,'canonical frozen '+name)
 for name in (GUARD,CJS):need(pair(git(r,'show',OLD_CANON+':'+name))==pair(git(r,'show',f['commit']+':'+name))==pair(git(r,'show',n['commit']+':'+name))==pair(read(r/name)),'literal unchanged effective browser/guard '+name)
 need(git(r,'show',f['commit']+':'+NATIVE_SOURCE)==git(r,'show',OLD_CANON+':'+NATIVE_SOURCE),'preformat frozen native fixture literal')
 need(set(p['ownerFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs',NATIVE_SOURCE,CJS,GUARD},'exact seven owner source paths')
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact current normalized owner '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio');need(inputs==p['studioInputs'],'complete current normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'literal current compiler input '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>supp['run'] and attempt>0 and job=='r94-studio-corrected','actual single fresh current host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r94-studio-corrected-source-preflight-v1','host':host,'normalized':n,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentAdmitted':True,'originalV1FailureAndEmptyReceiptPreserved':True,'priorV2ActualArchiveOnlySuccess':True,'allStudioSourceBytesExact':True},p,old,ob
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
 host=info['host'];origin={'schema':'tria-r94-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r94-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,old,ob=source(r);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'native actual same fresh owner source');N=e/'native'
 need({x.relative_to(e).as_posix()for x in N.iterdir()}==NAMES_NATIVE and read(e/'native.exit')==b'0\n','actual complete native41')
 rows=read(e/'native.stdout').decode().splitlines();need([l.split('R94_BRANCH_GLB_NATIVE ',1)[1]for l in rows if 'R94_BRANCH_GLB_NATIVE 'in l]==NATIVE,'actual native all nine row markers')
 ob=read(N/'oracle.json');need([l.split('R94_BRANCH_GLB_CONTROL ',1)[1].encode()for l in rows if 'R94_BRANCH_GLB_CONTROL 'in l]==[ob] and sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1,'actual native reference oracle/selected test')
 o=strict(ob);need(o['schema']=='tria-r94-native-branch-glb-reference-v1'and o['rows']==NATIVE and all(o[k]is True for k in ('nativeReferenceOnly','actualWholeIncludesOutside','independentReducedModuleAndLeaf','ancestorShellsWorldPlacement','existingGroupFrameReturn','actualUndoFreshWholeExact','animatedWholeDenied')),'native whole/independent reduced hierarchy reference')
 f={x.name:pair(read(x))for x in N.iterdir()};need({k:f[k]for k in WIRE}==WIRE and len(f)==41,'literal authored GLB and full native41')
 ids=o['ids']+o['freshIds'];need(len(ids)==20 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'independent native fresh identities')
 save(e/'native-origin.json',{'schema':'tria-r94-native-branch-glb-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}})
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir()and not d.is_symlink()and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==405,'exact current 41 native +364 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n'and read(e/'actual.exit')==b'0\n'and read(e/'guard.exit')==b'0\n'and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual native/browser/strict guard zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['classification']=='observed_selected_visible_static_branch_glb'and receipt['allExact']is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==364 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['schema']=='tria-r94-studio-selected-branch-glb-v1'and a['targetPassed']is True and a['signals']=={'errors':[],'external':[],'http':[]}and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshNodeIds'];need(len(ids)==20 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshNodeIds'}=={'files':41,'completeCpuRgba':9,'wholeAndReducedReferences':True,'ancestorShellWorldPlacement':True},'exact native independent reference')
 need(len(receipt['views'])==len(a['lanes'])==2,'genuine desktop/mobile desired lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'wholeDownloadRetained':True,'selectedBranchDownloadExact':True,'selectedReimportExact':True,'noSceneCameraHistoryMutation':True,'actualTypedDenials':15,'rawFiles':182},'exact desired selected branch guard '+view)
  ids=l['ids']+l['freshIds'];need(len(ids)==20 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids)and v['nativeIds']==l['ids']and v['freshIds']==l['freshIds'],'actual stable browser IDs '+view)
  need(l['view']==view and l['want']is True and set(l['caps'])==set(COMMON+DESIRED)and l['downloadCount']==len(l['downloads'])==4 and [d['name']for d in l['denials']]==DENIALS and l['reopened']['reexportExact']is True,'actual complete desired rows, four downloads, fifteen typed denials '+view)
  for d in l['downloads'][1:]:
   q=d['action'];need(q['rect']['w']>=44 and q['rect']['h']>=44 and q['event']['trusted'] is True and q['activation']==('keyboard'if view=='desktop'else'touch')and d['exactRepeatedNative']is True and q['serialAfter']==q['serialBefore'],'actual trusted reachable selected export without frame '+view)
 need(o['schema']=='tria-r94-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and o['source']=={'commit':h['commit'],'tree':h['tree']}and receipt['studio']==a['source']['built']==o['studio'],'actual current single fresh Studio origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild']is True and page['studio']==o['studio']and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw'];need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==243 and all(current[n]==x for n,x in prior.items()),'all243 complete genuine old raw literal, no tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==162,'only desired additional raw162')
 return {'schema':'tria-r94-studio-corrected-old-controls-join-v1','priorV1Original':old['priorV1Original'],'priorV2Actual':old['priorV2Actual'],'priorIndependentActualReceipt':old['priorIndependentActualReceipt'],'priorWholeIndependentActualReceipt':old['wholeOldAdmissionPin'],'priorV1OriginalFailurePreserved':True,'priorV2HostedArchiveOnlySuccess':True,'currentRawFiles':405,'literalRetainedNative':41,'literalRetainedBrowser':202,'literalRetainedTotal':243,'newBrowserRaw':162,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old);save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r94-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after its sole producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all243 old and current405 join')
 need(strict(read(e/'postflight.json'))=={'schema':'tria-r94-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':364,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==435,'exact full corrected artifact inventory 435')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums)and len(sums)==434 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole434 digest rows')
 print('R94_STUDIO_CORRECTED_HARD_PASS native=41 browser=364 retained=243 new=162 manifest=434 archive=435')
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
 print('R94_STUDIO_STRICT_HARD_PASS fmt/native-clippy/wasm-clippy=0/0/0 manifest=10 archive=11')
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
