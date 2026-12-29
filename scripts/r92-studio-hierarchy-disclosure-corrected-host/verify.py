#!/usr/bin/env python3
"""R92 corrected Studio exact source, sole fresh Pages build and admitted old V2 raw join."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,sys,subprocess
D='scripts/r92-studio-hierarchy-disclosure-corrected-host';SOURCE=D+'/source-pins.json';OLD=D+'/old-controls.json'
M='c7e8fea3f25f7da723e5d6bace0705e51477e938';MT='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'
OLD_CANON='d6c2759fecc70320cc7bdc379a10a1a08e05f797';OLD_CT='0b739c16001e50cd5afcc187ed6bfce886ecacb8'
OLD_HELPER='bae60b53f01c1d119ab7345e659752534b848c3c';OLD_HT='a18be6a18c85ec7bf95d6bee90bb73d8d054aaaf'
V1_CANON='6fa18a528349902be0112bae40bcda8cfa517d0a';V1_CT='5efb9162115d33554ab0dbb077ab8cc842a6c008';V1_HELPER='b464b6826b63b1f19c767d162246a8854de896ed';V1_HT='5b6674a83b6d40a07000afb5c79204f9d4d8a54d'
PREFORMAT={'commit':'036feecfc4a1b3cf7fd43d2291bbb44d9c8d7389','tree':'b0391d3e93968875385edafc25b37316f1fcfc0b'};NORMALIZED={'commit':'89e33ade523c23ad17bd229116fc4e3b187abe44','tree':'d1301d8f498b53ce85dc319356cc100c7bd6440e'}
GUARD='scripts/r92-studio-hierarchy-disclosure/verify.py';CJS='scripts/r92-studio-hierarchy-disclosure/browser.cjs';NATIVE_SOURCE='apps/studio/src/r92_hierarchy_disclosure_tests.rs'
OLD_ACTUAL_RECEIPT={'bytes':122695,'sha256':'6f33c0382fa3a55b573f5beabddd3b6e6c543e20223738d0ceffc6a647b7d7a5'}
OLD_WHOLE_RECEIPT={'bytes':207643,'sha256':'87575cf27ea4fa29738fea950e854745771ca597ca7ecbbbeee132960cd13d5d'}
OLD_CONTROLS={'bytes':182905,'sha256':'0824cf4b147abf07890be88e156ad61117e684edbd5cfca7dd7f0b8181e7ddd5'}
NATIVE=['local','branch','deep','clear','hidden-in-place','visibility-restored','deleted','restored','fresh']
COMMON=['builtin','local','root-focus','left-root','right-root','right-child','left-child','find-none','find-query','find-first','find-next','find-wrap','selected-deep','cleared','branch-selected','visibility-hidden','visibility-restored','deleted','restored','fresh']
DESIRED=['branch-open','leaf-focus','parent-focus','branch-collapsed','deep-parent','deep-child','fold-selected','unfold-selected','two-folds']
WIRE={'r92-hierarchy-disclosure.glb':{'bytes':2228,'sha256':'e72aa56cefd3f583f23260d4c340bb72d0fb7f991f018f5af7fae8216388918d'}}
NAMES_NATIVE={'native/'+f'{n}.{s}' for n in NATIVE for s in ('rgba','json','glb','tree.json')}|{'native/'+n for n in WIRE}|{'native/oracle.json'}
def browser_names(rows):
 return {f'raw/{v}-{n}.{s}'for v in ('desktop','mobile')for n in rows for s in ('rgba','json')}|{f'raw/{v}-{n}.glb'for v in ('desktop','mobile')for n in rows if n!='builtin'}|{f'raw/{v}-before-download.{s}'for v in ('desktop','mobile')for s in ('json','glb')}
NAMES_BROWSER_OLD=browser_names(COMMON);NAMES_BROWSER=browser_names(COMMON+DESIRED)
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(NAMES_NATIVE)==38 and len(NAMES_BROWSER_OLD)==122 and len(NAMES_BROWSER)==176 and len(META)==29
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
 need(pair(cj(q))==old['priorIndependentActualReceipt']==OLD_ACTUAL_RECEIPT and old['priorWholeIndependentActualReceipt']==OLD_WHOLE_RECEIPT,'literal independent complete V2 old and whole provenance receipts')
 need(q['classification']=='independent R92 V2 scoped Studio actual old complete' and q['scopeProviderSuccess']is True and q['actualNativeBrowserRerunByAuditor']is False and q['native38']is q['browser122']is True and q['manifestRows']==179,'actual V2 scoped complete old, no auditor runtime')
 need(prior=={'run':52478970109,'job':162348531234,'artifact':18127446060,'wholeConclusion':'success','original':{'bytes':1719571,'sha256':'a51d36dd3a14527fc9cd4cc2cc48ba52ebdfd48599447ddce77e2d2c1f71bd88'},'log':{'bytes':156881,'sha256':'30b64265d1d42c923c725714f56d215db83b4d29b38600c247dbd55e67b1b4a9'}} and [q[k]for k in ('run','job','artifact','archive','providerLog')]==[prior['run'],prior['job'],prior['artifact'],prior['original'],prior['log']],'exact actual old provider success and originals')
 need(q['source']=={'acceptedMain':M,'canonical':OLD_CANON,'helper':OLD_HELPER,'tree':OLD_HT},'prior actual source and V2 canonical')
 proof=q['sourceProof'];need(proof['source']['canonical']=={'commit':OLD_CANON,'tree':OLD_CT,'parent':M} and proof['source']['acceptedBase']=={'commit':M,'tree':MT} and proof['actualPriorNativeOrBrowserReused']is False and proof['newStudioOrWebWasmBuild']is False and proof['actualPriorTarRead']is proof['exact37Files']is proof['exact35SourceStaticFiles']is True,'prior exact accepted main physical Studio reuse only, actual old desktop/native fresh')
 need(old['acceptedInputs']=={'count':284,'sha256':'83ae5c3ef0ca230b1009e2c60be9617c2a92f130d33be6dc31f5eab03ce3b607'} and old['canonicalInputs']=={'count':285,'sha256':'9f69e3e1d7c91178b569b4ecc276bd7ed9b77db71355f12d2aff63148be27277'},'prior complete compiler closures')
 w=q['frozenReceipt'];need(pair(cj(w))==q['frozenOriginalGuardReceiptLiteral']=={'bytes':5854,'sha256':'be3383885907a2705275004cc4ed497a530a5c1ad47f13cad5d87176c708f6d6'},'literal strict old guard actual')
 need(w['classification']=='observed_missing_hierarchy_disclosure' and w['allExact']is True and w['actualTargetLanes']==2 and w['browserEvidenceFiles']==122 and w['noJs']==2 and w['source']['commit']==OLD_HELPER and w['source']['runId']==prior['run'],'complete actual old native and two desktop/mobile lanes')
 for v,view in zip(w['views'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeRowIds','freshIds')}=={'view':view,'actualTarget':False,'retainedHealthy':True,'actualDepth20':False,'unfoldedAncestorFind':False,'viewOnlyRgbaDocumentGlbSerialExact':True,'nativeSelectionOnActivationOnly':True,'visibilityAndTombstoneUndoExact':True,'twoIndependentFolds':False,'freshAllExpanded':True,'rawFiles':61},'genuine old missing disclosure only '+view)
 need(q['hardOriginalPureReplay']=='R92_STUDIO_OLD_V2_PRIOR_PARTIAL_RAW_EXACT native38 desktop38 retained76 actualFreshBothLanes\nR92_STUDIO_OLD_HARD_PASS actualMissingDisclosure native38 browser122 archive180 manifest179 priorActualStudioNoRebuild\n','actual old mandatory hosted output independently replayed')
 m={n:{'bytes':x['bytes'],'sha256':x['sha256']}for n,x in q['members'].items()};need(m==old['all180Members'] and len(m)==180,'all original old180 archive members')
 raw=old['retainedRaw'];need(set(raw)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(raw)==160 and raw=={**q['rawPriorV1ExactlyRetained76'],**q['rawPreviouslyMissing84']} and all(m[n]==x for n,x in raw.items()),'all160 complete actual old V2 raw exact')
 need(old['oldRuntimeActual']=={'nativeExit':0,'browserExit':1,'guardExit':0,'runnerExit':0,'oldTargetAbsentBoth':True,'nativeRows':9,'nativeFiles':38,'browserFiles':122,'noJs':2,'newStudioBuild':False,'newWebBuild':False,'priorV1ReobservedRaw76':76,'priorV1Missing84Observed':84},'actual old exit distinction')
 fail=q['V1OriginalFailurePreserved'];prior1=old['oldV1Failure'];need(prior1==proof['priorR92V1PartialFailure'] and prior1['provider']==fail['provider'] and fail['provider']['wholeConclusion']=='failure' and fail['exitCodes']=={'actualBrowser':2,'guard':1,'native':0,'runner':1} and prior1['rawFilesReobservationExact']==76 and prior1['noCompleteOldAdmission']is True and len(fail['members'])==96,'original V1 failure remains failed, never complete old evidence')
 need(len(q['rawPriorV1ExactlyRetained76'])==76 and len(q['rawPreviouslyMissing84'])==84 and not(set(q['rawPriorV1ExactlyRetained76'])&set(q['rawPreviouslyMissing84'])),'actual V2 corrected fixture reobserved76 and collected missing84')
 return q,prior
def source(r,clean):
 src=read(r/SOURCE);p=strict(src);ob=read(r/OLD);old=strict(ob)
 need(src==git(r,'show','HEAD:'+SOURCE) and ob==git(r,'show','HEAD:'+OLD) and pair(ob)==p['oldControls']==OLD_CONTROLS,'literal tracked old controls')
 need(p['schema']=='tria-r92-studio-hierarchy-disclosure-corrected-source-v1' and p['status']=='BOUND_SOURCE_NO_ACTUAL' and p['acceptedMain']=={'commit':M,'tree':MT} and old['schema']=='tria-r92-studio-hierarchy-disclosure-admitted-old-v2','exact source scope')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();n,f,c=(p[k]for k in ('normalized','preformat','canonical'))
 need(h==os.environ['GITHUB_SHA'],'actual helper checkout');identity(r,h,t,[n['commit']]);need(n==NORMALIZED and f==PREFORMAT and c=={'commit':OLD_CANON,'tree':OLD_CT},'exact normalized/preformat/canonical V2')
 if n!=f:identity(r,n['commit'],n['tree'],[f['commit']])
 identity(r,f['commit'],f['tree'],[OLD_CANON]);identity(r,OLD_CANON,OLD_CT,[M]);identity(r,V1_CANON,V1_CT,[M]);identity(r,OLD_HELPER,OLD_HT,[OLD_CANON]);identity(r,V1_HELPER,V1_HT,[V1_CANON]);identity(r,M,MT,['eee52470ff5aa435c6b93271e918ae0a86987125','7dfe9a0bd74b144a79edbb3879b4bf93457d2342'])
 if clean:need(not git(r,'status','--porcelain','--untracked-files=no'),'no tracked source change before Web producer')
 else:
  sys.path.insert(0,str(r/'scripts'))
  from artifact_inputs import WEB_REBUILD_FILES
  changed=set(git(r,'diff','--name-only','-z','HEAD').decode().rstrip('\0').split('\0'))- {''}
  need(changed<=WEB_REBUILD_FILES,'only existing generated Web outputs may differ after shared producer')
 q,prior=exact_old(old)
 need(old['frozenCanonicalFiles']==p['frozenCanonicalFiles'],'exact V2 frozen owner test pins')
 for name,rec in old['frozenCanonicalFiles'].items():need(pair(git(r,'show',OLD_CANON+':'+name))==rec,'canonical V2 frozen '+name)
 for name in (GUARD,CJS):need(pair(git(r,'show',OLD_CANON+':'+name))==pair(git(r,'show',f['commit']+':'+name))==pair(git(r,'show',n['commit']+':'+name))==pair(read(r/name)),'literal unchanged V2 browser and guard '+name)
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
 return {'schema':'tria-r92-studio-corrected-source-preflight-v1','host':host,'normalized':n,'preformat':f,'canonical':c,'acceptedMain':p['acceptedMain'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'sourcePin':pair(src),'oldControlsPin':pair(ob),'oldActualIndependentAdmitted':True,'oldHostedHardJoinSucceeded':True,'oldV1FailurePreserved':True,'allStudioSourceBytesExact':True},p,old,ob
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
 host=info['host'];origin={'schema':'tria-r92-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin)
 save(e/'pages-files.json',{'schema':'tria-r92-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,old,ob=source(r,True);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'native actual same fresh owner source');N=e/'native'
 need({x.relative_to(e).as_posix()for x in N.iterdir()}==NAMES_NATIVE and read(e/'native.exit')==b'0\n','actual complete native38')
 rows=read(e/'native.stdout').decode().splitlines();need([l.split('R92_HIERARCHY_DISCLOSURE_NATIVE ',1)[1]for l in rows if 'R92_HIERARCHY_DISCLOSURE_NATIVE 'in l]==NATIVE,'actual native all nine row markers')
 ob=read(N/'oracle.json');need([l.split('R92_HIERARCHY_DISCLOSURE_CONTROL ',1)[1].encode()for l in rows if 'R92_HIERARCHY_DISCLOSURE_CONTROL 'in l]==[ob] and sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1,'actual native reference oracle/selected test')
 o=strict(ob);need(o['rows']==NATIVE and all(o[k]is True for k in ('nativeReferenceOnly','actualParentDepth20','legacyCappedDepth17','selectionExportExact','visibilityAndTombstoneUndoExact','freshSceneExact')),'native read-only tree/old history/GLB truth')
 f={x.name:pair(read(x))for x in N.iterdir()};need({k:f[k]for k in WIRE}==WIRE and len(f)==38,'literal authored GLB and full native38')
 ids=o['ids']+o['freshIds'];need(len(ids)==52 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'independent native fresh identities')
 save(e/'native-origin.json',{'schema':'tria-r92-native-hierarchy-disclosure-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}})
def collect_raw(e):
 dirs=[e/'native',e/'raw'];out={}
 for d in dirs:
  need(d.is_dir()and not d.is_symlink()and d.resolve()==d,'current raw directory')
  for x in d.iterdir():out[x.relative_to(e).as_posix()]=pair(read(x))
 need(set(out)==NAMES_NATIVE|NAMES_BROWSER and len(out)==214,'exact current 38 native +176 browser raw')
 return out
def corrected_receipt(e,info):
 need(read(e/'native.exit')==b'0\n'and read(e/'actual.exit')==b'0\n'and read(e/'guard.exit')==b'0\n'and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual native/browser/strict guard zero, no errors')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));raw=read(e/'actual.json');a=strict(raw);receipt=strict(read(e/'receipt.json'))
 need(h==info['host'] and {k:receipt['source'][k]for k in h}==h and {k:a['source'][k]for k in h}==h,'same actual fresh source identity')
 need(receipt['classification']=='observed_view_only_hierarchy_disclosure'and receipt['allExact']is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==176 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact corrected frozen guard receipt')
 need(a['schema']=='tria-r92-studio-hierarchy-disclosure-v1'and a['targetPassed']is True and a['signals']=={'errors':[],'external':[],'http':[]}and a['playwright']=='1.62.1','actual genuine desired browser')
 n=receipt['native'];ids=n['freshNodeIds'];need(len(ids)==52 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids),'actual independent native stable IDs')
 need({k:v for k,v in n.items()if k!='freshNodeIds'}=={'files':38,'completeCpuRgba':9,'nativeReferenceOnly':True,'trueDepth20':True,'legacyDepth17':True,'selectionExportsExact':True,'visibilityAndTombstoneUndoExact':True},'exact native independent reference')
 need(len(receipt['views'])==len(a['lanes'])==2,'genuine desktop/mobile desired lanes')
 for v,l,view in zip(receipt['views'],a['lanes'],('desktop','mobile'),strict=True):
  need({k:x for k,x in v.items()if k not in ('nativeRowIds','freshIds')}=={'view':view,'actualTarget':True,'retainedHealthy':True,'actualDepth20':True,'unfoldedAncestorFind':True,'viewOnlyRgbaDocumentGlbSerialExact':True,'nativeSelectionOnActivationOnly':True,'visibilityAndTombstoneUndoExact':True,'twoIndependentFolds':True,'freshAllExpanded':True,'rawFiles':88},'exact desired view-only guard '+view)
  ids=l['ids']+l['freshIds'];need(len(ids)==52 and ids==sorted(set(ids))and all(type(x)is int and 0<x<2**53 for x in ids)and v['nativeRowIds']==l['ids']and v['freshIds']==l['freshIds'],'actual stable browser IDs '+view)
  need(l['view']==view and l['want']is True and set(l['caps'])==set(COMMON+DESIRED)and l['downloadCount']==2 and len(l['downloads'])==2 and l['actions']['clear']['rect']['height']>=44 and all(l['actions'][k]['rect']['height']>=44 for k in ('fold','unfold','foldAgain')),'actual rows and desktop/mobile 44px targets and downloads '+view)
 need(o['schema']=='tria-r92-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and o['source']=={'commit':h['commit'],'tree':h['tree']}and receipt['studio']==a['source']['built']==o['studio'],'actual current single fresh Studio origin join')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild']is True and page['studio']==o['studio']and len(page['files'])==37 and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'actual fresh output joins')
 return receipt
def old_join(e,old):
 current=collect_raw(e);prior=old['retainedRaw'];need(set(prior)==NAMES_NATIVE|NAMES_BROWSER_OLD and len(prior)==160 and all(current[n]==x for n,x in prior.items()),'all160 complete V2 old raw literal, no tolerance')
 new=set(current)-set(prior);need(new==NAMES_BROWSER-NAMES_BROWSER_OLD and len(new)==54,'only desired additional raw54')
 return {'schema':'tria-r92-studio-corrected-old-controls-join-v1','priorOriginal':old['provider'],'priorIndependentActualReceipt':old['priorIndependentActualReceipt'],'priorWholeIndependentActualReceipt':old['priorWholeIndependentActualReceipt'],'priorHostedHardJoinSucceeded':True,'priorV1OriginalFailurePreserved':True,'currentRawFiles':214,'literalRetainedNative':38,'literalRetainedBrowser':122,'literalRetainedTotal':160,'newBrowserRaw':54,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':current,'newRaw':{n:current[n]for n in sorted(new)}}
def post(r,e):
 info,p,old,ob=source(r,True);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'same immutable source post-observation')
 rec=corrected_receipt(e,info);join=old_join(e,old);save(e/'old-controls-join.json',join)
 save(e/'postflight.json',{'schema':'tria-r92-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':rec['browserEvidenceFiles'],'allRetainedLiteral':True,'sameSourceAndFreshStudio':True})
def hard(r,e):
 info,p,old,ob=source(r,False);need(strict(read(e/'source-preflight.json'))==info and read(e/'prior-old-controls.json')==ob,'Studio source exact after shared Web producer')
 rec=corrected_receipt(e,info);need(strict(read(e/'old-controls-join.json'))==old_join(e,old),'same all160 old and current214 join')
 need(strict(read(e/'postflight.json'))=={'schema':'tria-r92-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'oldJoin':pair(read(e/'old-controls-join.json')),'browserRaw':176,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True},'exact completed postflight')
 need(read(e/'runner.exit')==b'0\n','actual complete observer zero')
 expected=NAMES_NATIVE|NAMES_BROWSER|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==244,'exact full corrected artifact inventory 244')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m is not None and m[2]not in sums,'unique full manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'} and list(sums)==sorted(sums)and len(sums)==243 and all(H(read(actual[n]))==v for n,v in sums.items()),'actual whole243 digest rows')
 print('R92_STUDIO_CORRECTED_HARD_PASS native=38 browser=176 retained=160 new=54 manifest=243 archive=244')
def main():
 a=argparse.ArgumentParser();a.add_argument('mode',choices=['pre','binding','native','post','hard']);a.add_argument('--root',type=Path,required=True);a.add_argument('--evidence',type=Path,required=True);a.add_argument('--pages',type=Path)
 x=a.parse_args();r=x.root.resolve();e=x.evidence.resolve()
 if x.mode=='pre':pre(r,e)
 elif x.mode=='binding':need(x.pages is not None,'actual Pages path');binding(r,x.pages.resolve(),e)
 elif x.mode=='native':native(r,e)
 elif x.mode=='post':post(r,e)
 else:hard(r,e)
if __name__=='__main__':main()
