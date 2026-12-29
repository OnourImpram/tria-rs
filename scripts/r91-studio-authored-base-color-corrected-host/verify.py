#!/usr/bin/env python3
"""R91 corrected Studio immutable source, sole fresh Pages build, genuine old/native raw join."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess

D='scripts/r91-studio-authored-base-color-corrected-host'
SOURCE=D+'/source-pins.json'
OLD=D+'/old-controls.json'
M='eee52470ff5aa435c6b93271e918ae0a86987125';MT='81e16a1d91f1b251d0292625295209d85ab0b5db'
OLD_CANON='dee476c85ab76c98053fdf0529093257949a8a63';OLD_CT='e01d3a1850afb16f3da15b0e9f7fc6e1f38e4361'
OLD_HELPER='67bdbee1b16b13e76da2ea9a3a717171727bb6de';OLD_HT='fcc93d357c44ec9d3c31e7750c0f2530857bb063'
PREFORMAT={'commit':'a5901c41ca44644df596aa4f90c440eb9e766b1a','tree':'7123f3254fcf1cea20ce711161fbf3f1a0985809'}
NORMALIZED={'commit':'0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb','tree':'7d0d16e693e654b9d43104a35dd1425d287dbabe'}
GUARD='scripts/r91-studio-authored-base-color/verify.py'
OLD_ACTUAL_RECEIPT={'bytes': 85675, 'sha256': 'ec12a66da0ec8050d13d29071583313fac5f80866fb8703bf538d4bb89e9bed1'}
OLD_CONTROLS={'bytes': 162785, 'sha256': '929bfd44326bde0aba9942f98208cabe7f5344e67b1719e4156c7ffc8f1db422'}
NATIVE=['before', 'roughness-edited', 'roughness-undo', 'roughness-redo', 'roughness-restored', 'temporary', 'temporary-reset', 'reference-edited', 'reference-undo', 'reference-redo', 'fresh']
COMMON=['builtin', 'builtin-selected', 'animated', 'animated-selected', 'unsupported', 'multi', 'unlit', 'texture', 'local', 'shared-a', 'shared-b', 'selected', 'roughness-draft', 'roughness-edited', 'roughness-undo', 'roughness-redo', 'roughness-restored', 'temporary', 'temporary-reset', 'gizmo-ready', 'gizmo-held', 'gizmo-cancelled', 'gizmo-hidden', 'fresh', 'fresh-selected', 'hidden-root', 'hidden-unique', 'visibility-restored', 'hidden-shared', 'remaining-shared', 'restored-shared']
DESIRED=['draft-blank', 'denied-blank', 'draft-stale', 'stale-shared', 'reselected', 'draft-valid', 'draft-enter', 'applied', 'undone', 'redone', 'restored-color']
DENIALS=['builtin-denied', 'animated-denied', 'multi-denied', 'unlit-denied', 'texture-denied', 'no-target', 'shared-a-denied', 'shared-b-denied', 'temporary-denied', 'active-drag', 'stale-selection', 'stale-after-apply', 'wrong-id', 'unknown-id', 'wrong-expected', 'rounded-stale-expected', 'no-op', 'rounded-noop', 'negative-id', 'fractional-id', 'oversize-id', 'nan-id', 'infinite-id', 'negative-next', 'over-one-next', 'negative-rounded-zero', 'over-one-rounded', 'nan-next', 'infinite-next', 'negative-expected', 'over-one-expected', 'nan-expected', 'prior-id', 'hidden-ancestor', 'deleted-shared', 'detached-share-denied']
WIRES=['r91-base-color.glb', 'r91-animated.glb', 'r91-unsupported.glb']
EMPTY_ASSET=['animated', 'animated-denied', 'animated-selected', 'builtin', 'builtin-denied', 'builtin-selected']
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb')}|{'native/'+n for n in WIRES}|{'native/oracle.json'}
def browser_names(rows,labels):
 return {f'raw/{v}-{n}.{s}'for v in ('desktop','mobile')for n in rows for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in rows if n not in EMPTY_ASSET}|{f'raw/{v}-{label}-download.{s}'for v in ('desktop','mobile')for label in labels for s in ('json','glb')}
NAMES_BROWSER_OLD=browser_names(COMMON,['before'])
NAMES_BROWSER=browser_names(COMMON+DESIRED+DENIALS,['before','edited'])
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==37 and len(NAMES_BROWSER_OLD)==182 and len(NAMES_BROWSER)==464 and len(META)==29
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
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls']==OLD_CONTROLS,'literal tracked old controls')
 need(p['schema']=='tria-r91-studio-authored-base-color-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r91-studio-authored-base-color-admitted-old-v1','exact source scope')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']])
 need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact bound normalized/preformat/test-only canonical')
 if n!=f:identity(r,n['commit'],n['tree'],[f['commit']])
 identity(r,f['commit'],f['tree'],[OLD_CANON]);identity(r,OLD_CANON,OLD_CT,[M]);identity(r,M,MT,['3701e887bccf1c54a2c3b54ec864ef1f61241652','8b219d538de098965c47531c257fe683dde733d5'])
 if clean:need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source change before Web producer')
 else:
  sys.path.insert(0,str(r/'scripts'))
  from artifact_inputs import WEB_REBUILD_FILES
  changed=set(git(r,'diff','--name-only','-z','HEAD').decode().rstrip('\0').split('\0'))- {''}
  need(changed<=WEB_REBUILD_FILES,'only existing generated Web outputs may differ after shared producer')
 q=old['priorIndependentActual'];prior=old['provider']
 cj=lambda x:(json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
 need(pair(cj(q))==old['priorIndependentActualReceipt']==OLD_ACTUAL_RECEIPT and q['schema']=='tria-r91-studio-old-independent-actual-v1' and q['status']=='ACTUAL_OLD_INDEPENDENT_PASS','literal independent old observation receipt')
 need(prior==q['provider'] and prior=={'run':52452975914,'job':162263337811,'artifact':18116750927,'wholeConclusion':'success','original':{'bytes':5311328,'sha256':'7867ef09e1a8645fed3410eff9421c34dccba80913edb518cf87d45e99e95604'},'log':{'bytes':153955,'sha256':'a363c6576d27c41786bf9b6fefbeb06a1b4d94f48b3ec714c2f6216f474a82bd'}},'actual prior original success')
 z=q['source'];need(old['source']==z and z['checkout']==OLD_HELPER and z['tree']==OLD_HT and z['canonical']=={'commit':OLD_CANON,'tree':OLD_CT,'parent':M} and z['acceptedBase']=={'commit':M,'tree':MT},'prior actual source/canonical')
 need(z['acceptedStudioInputs']=={'count':282,'sha256':'a8394d2cb3482f717e98c56975e8914c1e4ec7be46995f0d8e8396c965dae8d7'} and z['canonicalStudioInputs']=={'count':283,'sha256':'d63a8afeae6d8360c7b8715586949add4d7fb1f720cb7a2a3b2db5a2c730a06c'},'prior full source closures')
 need(q['crc']==239 and q['manifest']==238 and q['nativeFiles']==37 and q['browserFiles']==182 and q['completeRaw']==219 and q['nativeExit']==q['guardExit']==q['runnerExit']==0 and q['browserObservedExpectedMissingExit']==1,'genuine old exit and inventory')
 need(all(q[k] is True for k in ('genuineNewNativeReferenceObservation','genuineNewBrowserOldObservations','actualDesiredNewApiDenialsNotRun','bothOldLanesHealthyAndNewMethodsAbsent','pureFrozenReplayByteExact','ownerMandatoryHardReplayByteExact','parserOnlyReplayByteExact','noRuntimeOrProviderRepeated')),'actual observation and pure independent replay exact')
 po=q['priorOrigin']
 need(po['run']==52445763157 and po['buildJob']==162239487381 and po['deployJob']==162247963944 and po['artifact']==18113717651 and po['original']=={'bytes':2882737,'sha256':'b812bd22e9620866fcdf42a0baecce7b41f5b60a3480f59fd19e2187ce7333d8'} and po['tar']=={'bytes':4341760,'sha256':'8fdbdba8bacb9c72ef72e0e23db48aa2102a6a12cf9815dad1d33a6c8f93656f'} and len(po['all37'])==37 and po['directOriginalAndHostedDownloadDigestExact'] and po['newStudioOrWebWasmBuild'] is False,'prior deployed actual provenance, no rebuild')
 w=q['guardReceiptValue'];need(w['classification']=='observed_missing_selected_authored_base_color' and w['allExact'] is True and w['actualTargetLanes']==2 and w['browserEvidenceFiles']==182 and w['native']['files']==37 and w['noJs']==2 and w['raw']==q['currentMembers']['actual.json'] and w['source']['commit']==OLD_HELPER and w['source']['tree']==OLD_HT and w['source']['runId']==prior['run'],'genuine complete old scoped guard')
 need(w['views']==[{'view':v,'actualTarget':False,'completeRows':31,'rawFiles':91,'typedDenials':0,'retainedHealthy':True,'completeMaterialOnlyEdit':False,'nativeUndoRedoExact':False}for v in ('desktop','mobile')],'no desired API fabricated in old')
 need(old['all239Members']==q['currentMembers'] and len(old['all239Members'])==239 and set(old['retainedRaw'])==NAMES_NATIVE|NAMES_BROWSER_OLD and len(old['retainedRaw'])==219 and old['retainedRaw']=={**q['nativeRaw'],**q['browserRaw']} and all(old['all239Members'][x]==v for x,v in old['retainedRaw'].items()),'full old actual digest set, complete retained219')
 need(old['oldRuntimeActual']=={'nativeExit':0,'browserExit':1,'guardExit':0,'runnerExit':0,'oldTargetAbsentBoth':True,'nativeRows':11,'nativeFiles':37,'browserFiles':182,'noJs':2,'newStudioBuild':False,'newWebBuild':False},'real old runtime scoped outcome')
 need(old['frozenCanonicalFiles']==z['frozenFixturePins'],'exact frozen canonical file pins')
 for name,rec in old['frozenCanonicalFiles'].items():need(pair(git(r,'show',OLD_CANON+':'+name))==rec,'canonical frozen '+name)
 for name in (GUARD,'scripts/r91-studio-authored-base-color/browser.cjs'):
  need(pair(git(r,'show',OLD_CANON+':'+name))==pair(git(r,'show',f['commit']+':'+name))==pair(git(r,'show',n['commit']+':'+name))==pair(read(r/name)),'literal unchanged browser and guard '+name)
 need(set(p['ownerFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r91_authored_base_color_tests.rs','scripts/r91-studio-authored-base-color/browser.cjs',GUARD},'exact six owner source paths')
 for name,rec in p['ownerFiles'].items():
  b=read(r/name);need(pair(b)==rec and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'exact current normalized owner '+name)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio')
 need(inputs==p['studioInputs'],'complete current normalized Studio compiler closure')
 for name,d in inputs['files'].items():
  b=read(r/name);need(H(b)==d and b==git(r,'show',n['commit']+':'+name)==git(r,'show','HEAD:'+name),'literal current compiler input '+name)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 need(run>prior['run'] and attempt>0 and job=='fresh-web','actual single fresh current host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 return {'schema':'tria-r91-studio-corrected-source-preflight-v1','host':host,'normalized':n,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentAdmitted':True,'oldHostedHardJoinSucceeded':True,'allStudioSourceBytesExact':True},p,old,ob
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
 host=info['host'];origin={'schema':'tria-r91-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r91-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir() and not d.is_symlink() and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==501,'exact current 37 native +464 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n' and read(e/'actual.exit')==b'0\n' and read(e/'guard.exit')==b'0\n' and not read(e/'actual.stderr') and not read(e/'guard.stderr'),'actual native/browser/strict guard zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['classification']=='observed_selected_authored_base_color' and receipt['allExact'] is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==464 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['schema']=='tria-r91-studio-authored-base-color-v1' and a['targetPassed'] is True and a['signals']=={'errors':[],'external':[],'http':[]} and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshNodeIds'];need(len(ids)==8 and ids==sorted(set(ids)) and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshNodeIds'}=={'files':37,'completeCpuRgba':11,'nativeReferenceOnly':True,'oldRoughnessHistoryExact':True,'completeMaterialOnlyEdit':True,'completeUndoRedoExact':True},'exact native independent reference')
 need(len(receipt['views'])==len(a['lanes'])==2,'genuine desktop/mobile desired lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need(v=={'view':view,'actualTarget':True,'completeRows':78,'rawFiles':232,'typedDenials':36,'retainedHealthy':True,'completeMaterialOnlyEdit':True,'nativeUndoRedoExact':True},'exact new desired scoped guard '+view)
  need(l['view']==view and l['want'] is True and len(l['denials'])==36 and [d['name']for d in l['denials']]==DENIALS and l['downloadCount']==4,'actual typed denials and real downloads '+view)
 need(o['schema']=='tria-r91-studio-build-origin-v1' and o['mode']=='fresh_for_observation' and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')} and o['source']=={'commit':h['commit'],'tree':h['tree']} and receipt['studio']==a['source']['built']==o['studio'],'actual current single fresh Studio origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild'] is True and page['studio']==o['studio'] and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html')) and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw']
 need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==219 and all(current[x]==v for x,v in prior.items()),'all219 complete old raw literal, no tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==282,'only desired additional raw paths')
 return {'schema':'tria-r91-studio-corrected-old-controls-join-v1','priorOriginal':old['provider'],'priorIndependentActualReceipt':old['priorIndependentActualReceipt'],'priorHostedHardJoinSucceeded':True,'currentRawFiles':501,'literalRetainedNative':37,'literalRetainedBrowser':182,'literalRetainedTotal':219,'newBrowserRaw':282,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r,True);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old)
 save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r91-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r,False)
 need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after shared Web producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all219 old and current501 join')
 postflight=strict(read(e/'postflight.json'))
 need(postflight=={'schema':'tria-r91-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':464,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'}
 actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file() or x.is_symlink()}
 need(set(actual)==expected and len(actual)==531,'exact full corrected artifact inventory 531')
 lines=read(e/'SHA256SUMS').decode().splitlines();sums={}
 for line in lines:
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums) and len(sums)==530 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole530 digest rows')
 print('R91_STUDIO_CORRECTED_HARD_PASS native=37 browser=464 retained=219 new=282 manifest=530 archive=531')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','post','hard']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='post':post(r,e)
 else:hard(r,e)
if __name__=='__main__':main()
