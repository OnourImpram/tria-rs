#!/usr/bin/env python3
"""R89 corrected Studio source, one fresh Pages build, and exact old/current raw join."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess

D='scripts/r89-studio-local-scale-corrected-host'
SOURCE=D+'/source-pins.json'
OLD=D+'/old-controls.json'
M='6ed7ff8397fcfb49ac061867947e83d28545a8fa';MT='44542958b40ee8b7e568b28ce1d5b079bb2ef201'
OLD_CANON='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8';OLD_CT='a138bd11f7e29c1367d6334f38cf85deaedae2f7'
OLD_HELPER='a861301a0fb3d143109fa5d3ec4f92cbc939e6a4';OLD_HT='05f0d329b3b661a0cd688f1262d217ed5490f5a7'
PREFORMAT={'commit':'6b340d4ee74f9d0097dcd62edd864ec7e601d2c7','tree':'3300cbbf66c3a91f10fef434c15ce70a05235cc8'}
FORMATTED_V1={'commit':'9daa6348d09721a5ddeb38f68c4fcae11f565c62','tree':'5c453b746fa07a1f0628af83652980dfc6c01550'}
NORMALIZED={'commit':'d60b65b47bbbe375428fbf4fb1bb555793285b6c','tree':'8be8c8f30de706397113b7b48e51dd4a33bb1dbf'}
FIRST_FRESH_FAILURE='scripts/r89-corrected-root/fresh-v1-failure.json'
FIRST_FRESH_FAILURE_PAIR={'bytes':8793,'sha256':'a6b56394401be1e90503f02a9f9813aee17eac16358a80f62d17333e3c95d1d6'}
FIRST_FRESH_FAILED_HELPER='903cb3d8632b032103a713687e43dacdd8941578'
FIRST_FRESH_FAILED_TREE='2d936c9924f8fb22f6cb8522942e2b5770235490'
GUARD='scripts/r89-studio-local-scale/verify-scale.py'
GUARD_OLD={'bytes':37466,'sha256':'9dcd4bcb0876058efdd4f47d692e47885c4107010447bb1559b081fbdb743adc'}
GUARD_CURRENT={'bytes':37624,'sha256':'c356e0dbd13aefdccf7401f9254753bfce68fc4a742cb01de934f3e07b23c28d'}
ADMITTED_OLD={'bytes':56943,'sha256':'f7681816bfdee991e9c001661bb300d579a0230f709adc9f37d5f2e6633c2cc0'}
OLD_GUARD_REPLAY={'bytes':4405,'sha256':'4549784033c5f0a6753c750464da876b6d10e772982af236548de7bdfb3b62fb'}
OLD_GUARD_PATCH={'bytes':4356,'sha256':'5ab2c80e6f20f4175f90b2803dffbee11407a67df156b329375434eb5b27cbc4'}
NATIVE=('before','scaled','undo','redo','restore','translated','translation-undo','translation-redo','translation-restore','clear','fresh')
COMMON=['builtin','builtin-selected','animated','animated-selected','negative-selected','zero-selected','local','child','parent','child-again','legacy-draft','legacy-translated','legacy-undo','legacy-redo','legacy-restore','legacy-scale-mode','legacy-translate-mode','gizmo-ready','gizmo-held','gizmo-cancelled','gizmo-hidden','fresh','fresh-child','grand-selected','grand-hidden','grand-hidden-parent','grand-restored','hidden-parent','hidden-child','visibility-restored','final-child']
DESIRED=['draft-blank','denied-blank','draft-stale','stale-parent','reselected','draft-valid','draft-enter','applied','undone','redone','restored-scale']
DENIALS=['builtin-denied','animated-denied','negative-source','zero-source','active-drag','stale-selection','stale-after-apply','wrong-id','unknown-id','wrong-expected','no-op','rounded-no-op','negative-id','fractional-id','oversize-id','nan-id','infinite-id','zero-next','negative-next','negative-zero-next','nan-next','infinite-next','underflow-next','overflow-next','tiny-inverse','descendant-overflow','zero-expected','nan-expected','no-target','old-id-after-reimport','hidden-descendant-overflow','hidden-ancestor']
WIRES=['r89-local-scale-'+n+'.glb' for n in ('static','negative','zero','animated')]
OLD_NO_GLB={'builtin','builtin-selected','animated','animated-selected'}
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb')}|{'native/'+n for n in WIRES}|{'native/oracle.json'}
NAMES_BROWSER_OLD={f'raw/{v}-{n}.{s}' for v in ('desktop','mobile')for n in COMMON for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in COMMON if n not in OLD_NO_GLB}
NAMES_BROWSER={f'raw/{v}-{n}.{s}' for v in ('desktop','mobile')for n in COMMON+DESIRED+DENIALS for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in COMMON+DESIRED+DENIALS if n not in OLD_NO_GLB|{'builtin-denied','animated-denied'}}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==38 and len(NAMES_BROWSER_OLD)==178 and len(NAMES_BROWSER)==432 and len(META)==29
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
 need(p['schema']=='tria-r89-studio-local-scale-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r89-studio-local-scale-admitted-old-v1','scope source exact')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']])
 need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact bound normalized/preformat/test-only canonical')
 v1=p['formattedV1'];need(v1==FORMATTED_V1 and p['firstCorrectedV1Failure']==FIRST_FRESH_FAILURE_PAIR,'exact historical formatter V1 and failed partial source pin')
 identity(r,n['commit'],n['tree'],[v1['commit']]);identity(r,v1['commit'],v1['tree'],[f['commit']]);identity(r,FIRST_FRESH_FAILED_HELPER,FIRST_FRESH_FAILED_TREE,[v1['commit']])
 fail=read(r/FIRST_FRESH_FAILURE);need(pair(fail)==FIRST_FRESH_FAILURE_PAIR and fail==git(r,'show','HEAD:'+FIRST_FRESH_FAILURE),'exact independent first corrected partial receipt')
 x=strict(fail);need(x['schema']=='tria-r89-independent-first-corrected-studio-skipped-v1' and x['provider']['immutableHelper']==FIRST_FRESH_FAILED_HELPER and x['provider']['tree']==FIRST_FRESH_FAILED_TREE and x['provider']['run']==52410332349 and x['provider']['job']==162120517625 and x['provider']['artifact']==18097707136 and x['provider']['conclusion']=='failure' and x['scope']=={'studioObserver':'skipped','studioUpload':'failure_no_files','studioHardJoin':'failure','freshWebBuild':'skipped','currentStudioRuntimePerformed':False,'currentWebRuntimePerformed':False,'priorOldStudioIndependentAdmissionUnchanged':True} and x['all10CrcInheritedLiteral'] is True,'prior V1 no current Studio or Web observation, not reusable')
 identity(r,f['commit'],f['tree'],[c['commit']]);identity(r,OLD_CANON,OLD_CT,[M])
 need(git(r,'rev-parse',M+'^{tree}').decode().strip()==MT,'exact accepted main')
 if clean:need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source change before Web producer')
 need(old['source']['helper']==OLD_HELPER and old['source']['tree']==OLD_HT and old['source']['canonical']==OLD_CANON and old['source']['canonicalTree']==OLD_CT and old['source']['acceptedMain']==M and old['source']['mainTree']==MT,'exact admitted earlier old source')
 prior=old['provider']
 need(prior['run']==52404577821 and prior['job']==162101242755 and prior['artifact']==18095797656 and prior['attempt']==1 and prior['original']=={'bytes':3261989,'sha256':'0fa512537084f64db56e8a419116e66e6844a53fe8a20c5c90b781e135a73c67'} and prior['decodedLog']=={'bytes':154217,'sha256':'b8448a6574640f3adb5e62957602aed3018517559b663eb6f0699326403a965a'} and prior['all235ArchiveManifestRowsIndependentExact'] is True and prior['all235TerminalManifestRows'] is False and prior['confirmedConclusion'].startswith('failure'),'exact prior original hosted failure, uploaded complete actual evidence')
 need(old['independentReceipt']==ADMITTED_OLD and old['guardRepair']=={'old':GUARD_OLD,'repaired':GUARD_CURRENT,'patch':OLD_GUARD_PATCH,'pureReceipt':OLD_GUARD_REPLAY,'originalGuardExit':1,'originalHostedHardJoin':False,'pureReplayExit':0,'allNineNegativeControlsDenied':True},'independent pure recovery of original actual data not hosted success')
 need(len(old['all236Members'])==236 and set(old['retainedRaw'])==NAMES_NATIVE|NAMES_BROWSER_OLD and len(old['retainedRaw'])==216 and all(old['all236Members'][x]==v for x,v in old['retainedRaw'].items()),'prior whole236 and complete retained216 pins')
 need(old['oldGuardReceipt']==pair(b'') and old['oldGuardStderr']==old['all236Members']['guard.stderr'] and old['oldRuntimeActual']=={'nativeExit':0,'browserExit':1,'oldTargetAbsentBoth':True,'nativeRows':11,'nativeFiles':38,'browserFiles':178,'noJs':2,'newStudioBuild':False,'newWebBuild':False},'prior real old observation and true original guard failure')
 for name,rec in old['frozenCanonicalFiles'].items():
  need(pair(git(r,'show',c['commit']+':'+name))==rec,'canonical actual frozen V1 file '+name)
 need(old['frozenCanonicalFiles'][GUARD]==GUARD_OLD and pair(git(r,'show',f['commit']+':'+GUARD))==GUARD_CURRENT and pair(git(r,'show',n['commit']+':'+GUARD))==GUARD_CURRENT and pair(read(r/GUARD))==GUARD_CURRENT,'separate approved verifier-only recovery overlay in preformat, original canonical unchanged')
 cjs='scripts/r89-studio-local-scale/scale-browser.cjs'
 need(pair(git(r,'show',c['commit']+':'+cjs))==pair(git(r,'show',f['commit']+':'+cjs))==pair(git(r,'show',n['commit']+':'+cjs))==pair(read(r/cjs)),'literal unchanged browser fixture')
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',v1['commit']+':'+name)==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact normalized owner Studio source '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio')
 need(inputs==p['studioInputs'],'complete normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',v1['commit']+':'+name)==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact actual current compile source '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 need(run>52410332349 and run>prior['run'] and attempt>0 and job=='fresh-web','actual single shared fresh host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r89-studio-corrected-source-preflight-v1','host':host,'normalized':n,'formattedV1':v1,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'firstCorrectedV1Failure':FIRST_FRESH_FAILURE_PAIR,'firstCorrectedV1NoProducerRuntime':True,'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentPureRecoveryAdmitted':True,'oldHostedHardJoinSucceeded':False,'allStudioSourceBytesExact':True},p,old,ob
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
 host=info['host'];origin={'schema':'tria-r89-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r89-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir() and not d.is_symlink() and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==470,'exact current 38 native +432 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n' and read(e/'actual.exit')==b'0\n' and read(e/'guard.exit')==b'0\n' and not read(e/'actual.stderr') and not read(e/'guard.stderr'),'actual native/browser/strict observer zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['schema']=='tria-r89-studio-local-scale-receipt-v1' and receipt['classification']=='observed_positive_parent_local_scale' and receipt['allExact'] is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==432 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshNodeIds'];need(len(ids)==8 and ids==sorted(set(ids)) and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshNodeIds'}=={'files':38,'completeCpuRgba':11,'completeSceneJson':11,'completeGlb':11,'exactAuthoredWires':4,'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'completeSubtreeEdgeWitnesses':True,'translationRetained':True,'completeUndoRedoExact':True,'exactUnrelatedDocumentAndBindings':True},'exact native previous independent reference result')
 need([v['view']for v in receipt['views']]==['desktop','mobile'] and len(receipt['views'])==2,'genuine both desired viewport lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need(v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds'] and len(v['nativeIds'])==len(v['freshIds'])==4 and v['nativeIds']+v['freshIds']==sorted(set(v['nativeIds']+v['freshIds'])),'actual exact distinct native browser selection IDs')
  need({k:x for k,x in v.items()if k not in ('nativeIds','freshIds')}=={'view':view,'actualTarget':True,'completeRows':74,'rawFiles':216,'actualTypedDenials':32,'nativeHistoryExact':True,'legacyTranslationGizmoHistoryRetained':True,'actualPointerOwnerCancellationRetained':True,'scaleOnlyFullJsonBinExact':True,'subtreeAndHiddenDescendantDenials':True,'staleDraftReset':True,'inactiveTabOrderRetained':True},'actual scoped current route '+view)
  need(l['want'] is True and len(l['denials'])==32 and [d['name']for d in l['denials']]==DENIALS and l['downloads']==0,'actual desired typed calls '+view)
 need(o['schema']=='tria-r89-studio-build-origin-v1' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')} and o['source']=={'commit':h['commit'],'tree':h['tree']} and receipt['studio']==a['source']['built']==o['studio'],'actual current fresh origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild'] is True and page['studio']==o['studio'] and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html')) and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'archive actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw']
 need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==216 and all(current[x]==v for x,v in prior.items()),'all216 complete old raw exact, no pixel tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==254,'only intended desired additional raw paths')
 return {'schema':'tria-r89-studio-corrected-old-controls-join-v1','priorOriginal':old['provider'],'priorIndependentReceipt':old['independentReceipt'],'priorHostedHardJoinSucceeded':False,'priorPureGuardRecovered':True,'currentRawFiles':470,'literalRetainedNative':38,'literalRetainedBrowser':178,'literalRetainedTotal':216,'newBrowserRaw':254,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r,True);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old)
 save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r89-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r,False)
 need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after shared Web producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all216 old and current470 join')
 postflight=strict(read(e/'postflight.json'))
 need(postflight=={'schema':'tria-r89-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':432,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'}
 actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file() or x.is_symlink()}
 need(set(actual)==expected and len(actual)==500,'exact full corrected artifact inventory 500')
 lines=read(e/'SHA256SUMS').decode().splitlines();sums={}
 for line in lines:
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums) and len(sums)==499 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole499 digest rows')
 print('R89_STUDIO_CORRECTED_HARD_PASS native=38 browser=432 retained=216 new=254 manifest=499 archive=500')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','post','hard']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='post':post(r,e)
 else:hard(r,e)
if __name__=='__main__':main()
