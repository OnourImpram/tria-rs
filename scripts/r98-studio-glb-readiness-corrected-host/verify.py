#!/usr/bin/env python3
"""R98 standalone corrected Studio: one fresh producer, exact original admitted old digest projection; no prior physical restore or runtime."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,subprocess,sys
D='scripts/r98-studio-glb-readiness-corrected-host';T='scripts/r98-studio-glb-readiness';SOURCE=D+'/source-pins.json'
OLD_SEAL=D+'/old-actual-public.json';OLD_PIN={"bytes":55183,"sha256":"7bfa990034985a939ea3633efc58b629963314ef5ba78771304def08a1b6f272"}
M='461e4883af1b18bb211d16abf94818899ffabd11';MT='c61b7de3ba830896114483296b9b1de8b1bd1b1b'
CANON='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d';CT='fe6867b98237bd60ed9629ca2531130405c8c418'
OLD='b1ad7322931e9406515616c0775e513cdc41e2f2';OT='0baeed6780c149bbf3c62c69b78fe0dbd4545259'
PREFORMAT={'commit':'09ec79a7e7a31827deeb7fd10734a077d6dc114d','tree':'889fb9d78fcaca9afcf0f37de17dff8bf5d75aff'};NORMALIZED={'commit':'5fee9f68b38a902ae0ed2933a1c351d7836522eb','tree':'bb8a84331cca8269332ab41798222d20caa60cdb'}
ROOT_ADMISSION='scripts/r98-corrected-root/old-scoped-admission.json';WHOLE_OLD={'bytes':6545,'sha256':'a1037cf4999182540b6e9a7cf92073b5c2950d5f4872e5b278113e227415a294'}
CJS=T+'/browser.cjs';GUARD=T+'/verify.py';FIXTURE=T+'/fixtures.json';NATIVE_SOURCE='apps/studio/src/r98_glb_readiness_tests.rs';DESIRED_TEMPLATE=T+'/desired-native.rs.txt';DESIRED_SOURCE='apps/studio/src/r98_glb_readiness_desired_tests.rs'
FROZEN={"apps/studio/src/r98_glb_readiness_tests.rs":{"bytes":19580,"sha256":"a0fd51d538c90a13493ca603fe00ac6d1516df2ea3ae5ef2e75fd2ee70b319a3"},"scripts/r98-studio-glb-readiness/browser.cjs":{"bytes":33780,"sha256":"be952222f36f681beec1d2c502b4fce7d6bad11e1b35442812a332c20310223a"},"scripts/r98-studio-glb-readiness/desired-native.rs.txt":{"bytes":1248,"sha256":"7ff89e34727cca3cff633dccfefacd6c6302e50ac3f2279bc55ff7841f2919af"},"scripts/r98-studio-glb-readiness/fixtures.json":{"bytes":12516,"sha256":"4b0b0634e60e08390f8338ed95572149138b92fe453917013e7bfdff066c17eb"},"scripts/r98-studio-glb-readiness/verify.py":{"bytes":38224,"sha256":"ef8349f8c1234ccad46d58ec436ed917bc81f9008434749e335931af7ce17c79"}}
OWNER={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria-extras/src/history.rs','crates/tria/src/export.rs',DESIRED_SOURCE,*FROZEN}
NATIVE_CMD=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r98_glb_readiness_tests::','--','--nocapture','--test-threads=1']
NEW_CMD=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r98_glb_readiness_desired_tests::r98_native_desired_exact_glb_export_readiness_reasons','--','--exact','--nocapture','--test-threads=1']
BROWSERS='builtin-before builtin-after local whole-before whole-after right-selected right-hidden left-selected all-hidden hidden-before hidden-after invalid-import problem-before problem-after cancelled undo-last undo-first redo-first redo-last shown shown-before shown-after fresh animated-before animated-after paired-before paired-after reopened'.split()
NATIVE_ROWS='initial right-hidden all-hidden undo-last undo-first redo-first redo-last shown fresh'.split()
READY=set('local whole-before whole-after right-selected right-hidden left-selected undo-last undo-first redo-first shown shown-before shown-after fresh reopened'.split());BRANCH=set('right-selected left-selected undo-last undo-first redo-first shown shown-before shown-after'.split())
CASES='static one-hidden undo-last-hidden active-layer-ready layer-filtered-stale inherited-hidden-stale empty-first-ready'.split()
VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in BROWSERS for e in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in READY}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in BRANCH}|{f'raw/{v}-{n}.download.glb'for v in VIEWS for n in ('whole','shown')}
NATIVE={f'native/{n}.{e}'for n in NATIVE_ROWS for e in ('rgba','json','tree.json')}|{f'native/{n}.glb'for n in NATIVE_ROWS if n not in ('all-hidden','redo-last')}|{f'native/case-{n}.glb'for n in CASES}|{f'native/authored-{n}'for n in ('static.glb','animated.glb','paired.gltf','companion.bin')}
OLD_META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','prior-binding-origin.json','studio-pages.build.json','expected-host.json','origin.json','native-origin.json','native.log','native.exit','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit'}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.log','native.exit','native-origin.json','native-desired.log','native-desired.exit','native-desired-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(RAW)==216 and len(NATIVE)==45 and len(OLD_META)==21 and len(META)==31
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
def exact_old(r):
 b=tracked(r,OLD_SEAL);need(pair(b)==OLD_PIN,'exact public minimized old admitted digest projection');q=strict(b)
 need(q['schema']=='tria-r98-studio-old-admitted-public-projection-v1'and q['originalWholeOutcome']=='success'and q['oldTargetMissingOnly'] is True and q['originalFreshNativeAndReusedPriorStudio'] is True,'genuine independently admitted old scope')
 p=q['originalProvider'];need(p['run']==52680421024 and p['job']==163032897260 and p['artifact']==18210823980 and p['terminal']=='success'and p['host']['commit']==OLD and p['host']['tree']==OT and p['archive']=={'bytes':2995453,'sha256':'e7f12ee60a32ff63d8713427f5fdcdd243506acf2b28993f1f8a9b41ddc32806'}and p['log']=={'bytes':246304,'sha256':'0ed92798aa0659b2e7f100712ec2ba908aec2ee0086f6932c1b2d4aaba0049d4'}and p['hardLogExact'] is p['uploadIdNumericGateExact'] is True and p['actualV2ZeroJobsControlPlaneFailureNotOverwritten']==52680135748,'exact original successful provider and separate zero-job failure')
 need(q['originalIndependentlyAdmitted']=={"directSourceJoin":{"bytes":38778,"sha256":"2e954b113850aa46a27b9794caaa8de847d3a26558196ef1de4c71ad15d1cea7"},"final":{"bytes":973,"sha256":"83535e7d72d84f638e960e90fb983a02cc3dc2ac2feb7b5484c883bd1c9d5c93"},"full":{"bytes":129037,"sha256":"f379fadfae9107eccc6f988b4a9f379c0af5c8141982a023879c949e8677728c"}},'exact independent owner receipt trio')
 need(q['originalArchiveCRC']==283 and q['originalManifestRows']==282 and len(q['originalMembers'])==283 and set(q['originalMembers'])==RAW|NATIVE|OLD_META|{'SHA256SUMS'},'all originally admitted members and checksum inventory')
 raw={n:x for n,x in q['originalMembers'].items()if n.startswith(('native/','raw/'))};need(set(raw)==NATIVE|RAW and len(raw)==q['totalRaw']==261 and q['native']=={'cases':23,'rows':9,'rawFiles':45}and q['noJs']==2,'exact old native/browser complete raw')
 need(q['originalOldFrozenGuardReceipt']==q['originalMembers']['receipt.json']=={'bytes':42931,'sha256':'073a9475a3e01d61e6be2d1fbfc04048eaf01e8388b4927e8a14a86ec71d9c8a'}and q['originalNativeAndReceiptLiteralProviderLog']is True,'old unchanged frozen semantic replay and actual log')
 for l,v in zip(q['actualBrowser'],VIEWS,strict=True):need(l['view']==v and l['nativeReadiness']is False and l['rows']==28 and l['rawFiles']==108 and l['actualDeniedActivations']==5 and l['actualWholeDownloads']==2 and l['busyUIOnly']is l['oldLegacyAndNoMutation']is True,'old actual healthy and absent '+v)
 s=q['originalNativeSource'];need(s['host']==p['host']and s['canonical']=={'commit':CANON,'tree':CT,'parent':M}and s['nativeCompilerClosure']=={'count':314,'sha256':'3275f3bee80fd67b476b80d97ddfe3b95f6eec761669e722a19b7813851d6b23'}and s['priorCompilerClosure']=={'count':309,'sha256':'dcf43fad577d0fec2ca6a3557a3a53d2f3d856ab395ad582e7e29a76cb44bfe9'}and s['frozen']==FROZEN and s['literalPrior309AndCurrent314CompilerInputs']is True,'original exact compiler closures and five fixtures')
 need(q['publicDigestProjectionOnly']is q['originalOuterZipNotRereadOnCorrectedHost']is q['noOldRuntimeRepeated']is True,'no new old archive reread or old runtime')
 return q,raw
def source(r):
 info=tracked(r,SOURCE);p=strict(info);q,raw=exact_old(r);h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 need(p['schema']=='tria-r98-studio-corrected-source-v1'and p['status']=='BOUND_SOURCE_NO_ACTUAL'and p['normalized']==NORMALIZED and p['preformat']==PREFORMAT and p['canonical']=={'commit':CANON,'tree':CT}and p['acceptedMain']=={'commit':M,'tree':MT}and h==os.environ['GITHUB_SHA'],'exact corrected source identities')
 identity(r,h,t,[NORMALIZED['commit']]);identity(r,NORMALIZED['commit'],NORMALIZED['tree'],[PREFORMAT['commit']]);identity(r,PREFORMAT['commit'],PREFORMAT['tree'],[CANON])
 identity(r,CANON,CT,[M]);identity(r,OLD,OT,[CANON]);identity(r,M,MT,['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4'])
 need(H(git(r,'show',OLD+':scripts/r98-old-root/helper-pins.sha256'))=='5098118e6555eb466659f6916e736f661c0bb71dd9863f4320dd0c9c4665429b' and pair(git(r,'show',OLD+':scripts/r98-studio-glb-readiness-old/source-pins.json'))==q['originalNativeSource']['sourcePin'],'exact original helper and old source')
 for n,x in FROZEN.items():
  old=git(r,'show',CANON+':'+n);need(pair(old)==x and old==git(r,'show',PREFORMAT['commit']+':'+n),'exact admitted frozen preformat '+n)
  if n!=NATIVE_SOURCE:need(old==tracked(r,n)==git(r,'show',NORMALIZED['commit']+':'+n),'literal frozen normalized '+n)
 need(git(r,'show',PREFORMAT['commit']+':'+DESIRED_SOURCE)==git(r,'show',CANON+':'+DESIRED_TEMPLATE),'exact separately frozen desired native test copied before formatting')
 need(p['oldProjection']==OLD_PIN and p['oldIndependent']==q['originalIndependentlyAdmitted']and p['wholeOldAdmission']==WHOLE_OLD and pair(tracked(r,ROOT_ADMISSION))==WHOLE_OLD,'exact whole-old root admission and owner original receipts')
 need(not git(r,'status','--porcelain','--untracked-files=no')and set(p['ownerFiles'])==OWNER,'clean complete current owner source')
 for n,x in p['ownerFiles'].items():
  b=tracked(r,n);need(pair(b)==x and b==git(r,'show',NORMALIZED['commit']+':'+n),'exact current normalized owner '+n)
 sys.path.insert(0,str(r/'scripts'));from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0')),'studio');need(inputs==p['studioInputs'],'complete current normalized compiler closure')
 for n,x in inputs['files'].items():
  b=tracked(r,n);need(H(b)==x and b==git(r,'show',NORMALIZED['commit']+':'+n),'literal current compiler '+n)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>52680421024 and attempt>0 and job=='r98-studio-corrected','actual standalone fresh current host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 record={'schema':'tria-r98-studio-corrected-source-preflight-v1','host':host,'normalized':NORMALIZED,'preformat':PREFORMAT,'canonical':p['canonical'],'acceptedMain':p['acceptedMain'],'ownerFiles':p['ownerFiles'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'sourcePin':pair(info),'wholeOldAdmission':WHOLE_OLD,'oldProjection':OLD_PIN,'oldIndependent':q['originalIndependentlyAdmitted'],'oldSuccessAdmitted':True,'allStudioSourceBytesExact':True}
 return record,p,q,raw
def prior_controls(r):
 q,raw=exact_old(r)
 return {'schema':'tria-r98-studio-corrected-prior-controls-v1','originalProvider':q['originalProvider'],'originalIndependent':q['originalIndependentlyAdmitted'],'originalArchiveCRC':283,'originalManifestRows':282,'originalFrozenReceipt':q['originalOldFrozenGuardReceipt'],'originalNativeRaw':45,'originalBrowserRaw':216,'originalOldMissingOnly':True,'fullOldPublicProjection':OLD_PIN,'originalOuterNotRereadInThisHost':True,'noOldRuntimeRepeated':True,'raw':raw}
def pre(r,e):
 info,*_=source(r);save(e/'source-preflight.json',info);save(e/'prior-old-controls.json',prior_controls(r))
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
 host=info['host'];origin={'schema':'tria-r98-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin);save(e/'pages-files.json',{'schema':'tria-r98-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,*_=source(r);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'native same fresh current owner')
 files={n.relative_to(e).as_posix():pair(read(n))for n in (e/'native').iterdir()};need(set(files)==NATIVE and read(e/'native.exit')==b'0\n'and read(e/'native-desired.exit')==b'0\n','actual fresh native45 and new focused native test zero')
 l=read(e/'native.log');need(l.count(b'R98_GLB_NATIVE_CASE ')==23 and l.count(b'R98_GLB_NATIVE_SHOT ')==9 and l.count(b'test result: ok. 2 passed; 0 failed;')==1,'actual two unchanged native tests 23 cases and nine rows')
 n=read(e/'native-desired.log');need(n.count(b'R98_GLB_NATIVE_DESIRED ')==23 and n.count(b'test result: ok. 1 passed; 0 failed;')==1 and b'r98_glb_readiness_desired_tests::r98_native_desired_exact_glb_export_readiness_reasons' in n,'actual exact desired native typed 23 cases')
 save(e/'native-origin.json',{'schema':'tria-r98-native-reference-origin-v1','host':host,'nativeCompilerClosure':p['studioInputs'],'nativeTestSource':p['ownerFiles'][NATIVE_SOURCE],'command':NATIVE_CMD,'existingReadinessReferenceOnly':True,'actualCurrentRuntime':True,'raw':files})
 save(e/'native-desired-origin.json',{'schema':'tria-r98-native-readiness-direct-origin-v1','host':host,'command':NEW_CMD,'source':p['ownerFiles'][DESIRED_SOURCE],'frozenTemplate':FROZEN[DESIRED_TEMPLATE],'log':pair(n),'exit':0,'exact23Reasons':True,'sameCompilerTargetAsReference':True})
def corrected_receipt(e,info):
 need(all(read(e/n)==b'0\n'for n in ('native.exit','native-desired.exit','actual.exit','guard.exit'))and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual fresh desired native/browser/guard zero')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));a=strict(read(e/'actual.json'));receipt=strict(read(e/'receipt.json'))
 need(h==info['host']and {k:a['source'][k]for k in h}==h and a['source']==receipt['source']and a['targetPassed']is receipt['actualTargetPassed']is True and a['schema']=='tria-r98-studio-glb-readiness-v1'and receipt['schema']=='tria-r98-studio-glb-readiness-independent-v1'and receipt['result']=='desired'and a['playwright']=='1.62.1'and a['signals']==receipt['signals']=={'errors':[],'external':[],'http':[]},'actual current observed desired, exact frozen guard')
 need(receipt['rawFiles']==261 and receipt['rawBrowserFiles']==216 and receipt['native']['rawFiles']==45 and receipt['native']['rows']==9 and receipt['native']['cases']==23 and receipt['desiredNativeLog']==pair(read(e/'native-desired.log'))and receipt['noJs']==2 and len(a['noJs'])==2 and len(a['lanes'])==len(receipt['lanes'])==2,'complete current native reference and typed 23 reasons, both browser lanes')
 for l,v,view,nojs in zip(a['lanes'],receipt['lanes'],VIEWS,a['noJs'],strict=True):
  need(l['view']==v['view']==view and l['want']is v['nativeReadiness']is True and list(l['caps'])==BROWSERS and v['rows']==28 and v['rawFiles']==108 and v['actualDeniedActivations']==5 and v['actualWholeDownloads']==2 and v['busyUIOnly']is v['oldLegacyAndNoMutation']is True and l['downloadCount']==2,'actual fresh actionable readiness and existing healthy native/browser '+view)
  need(l['ids']==v['ids']and l['freshIds']==v['freshIds']and all(x['state']['target']['method']is True and len(x['state']['target']['readbacks'])==4 for x in l['caps'].values()),'actual native repeated exact reason in every row '+view)
  need(nojs['view']==view and nojs['treeHidden']is nojs['skipHidden']is True and nojs['button']['disabled']is False and nojs['button']['aria']=='true','actual legacy no-JS safe control '+view)
 need(o['schema']=='tria-r98-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['source']=={'commit':h['commit'],'tree':h['tree']}and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and a['source']['built']==receipt['built']==o['studio'],'actual current sole fresh Studio origin')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild']is True and len(page['files'])==37 and page['studio']==o['studio']and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'all current fresh output joins')
 return receipt
def join(r,e):
 info,p,q,prior=source(r);need(strict(read(e/'source-preflight.json'))==info and strict(read(e/'prior-old-controls.json'))==prior_controls(r),'same exact source plus admitted old raw digest map')
 receipt=corrected_receipt(e,info);actual={n.relative_to(e).as_posix():pair(read(n))for d in ('native','raw')for n in (e/d).iterdir()};need(set(actual)==NATIVE|RAW and len(actual)==261,'full current 261 raw')
 need({n:actual['native/'+n]for n in receipt['native']['raw']}==receipt['native']['raw']and {n:actual['raw/'+n]for n in receipt['rawBrowser']}==receipt['rawBrowser']and set(receipt['native']['raw'])=={n[7:]for n in NATIVE}and set(receipt['rawBrowser'])=={n[4:]for n in RAW},'all current frozen guard member raw exact')
 diffs={n:{'old':prior[n],'current':actual[n]}for n in prior if prior[n]!=actual[n]}
 if diffs:print(json.dumps({'oldCurrentRawDifferences':diffs},sort_keys=True),file=sys.stderr);need(False,'old/current same-lane full raw difference; no tolerance or equivalence claim')
 ni=strict(read(e/'native-origin.json'));np=strict(read(e/'native-desired-origin.json'));need(ni['host']==np['host']==info['host']and ni['command']==NATIVE_CMD and np['command']==NEW_CMD and ni['raw']=={n:actual[n]for n in NATIVE}and ni['nativeCompilerClosure']==p['studioInputs']and ni['actualCurrentRuntime']is True and np['source']==p['ownerFiles'][DESIRED_SOURCE]and np['log']==pair(read(e/'native-desired.log'))and np['exit']==0 and np['sameCompilerTargetAsReference']is True and np['exact23Reasons']is True,'fresh current two-reference tests and one new typed readiness actual source')
 current={'schema':'tria-r98-studio-corrected-old-controls-join-v1','originalOldSuccessAdmitted':True,'originalZeroJobControlPlaneFailureRetained':52680135748,'priorOldPublicProjection':OLD_PIN,'originalIndependent':q['originalIndependentlyAdmitted'],'originalPhysicalZipNotRereadOnThisHost':True,'currentNativeLiteral':45,'currentBrowserLiteral':216,'currentTotalLiteral':261,'newRawPaths':0,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':actual,'newNativeDirectActual':True}
 post={'schema':'tria-r98-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'newNativeDesiredOrigin':pair(read(e/'native-desired-origin.json')),'priorControls':pair(read(e/'prior-old-controls.json')),'currentNativeRaw':45,'currentBrowserRaw':216,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True}
 return current,post
def post(r,e):
 current,record=join(r,e);save(e/'old-controls-join.json',current);save(e/'postflight.json',{**record,'oldJoin':pair(read(e/'old-controls-join.json'))})
def hard(r,e):
 current,record=join(r,e);need(strict(read(e/'old-controls-join.json'))==current and strict(read(e/'postflight.json'))=={**record,'oldJoin':pair(read(e/'old-controls-join.json'))}and read(e/'runner.exit')==b'0\n','complete exact corrected postflight')
 expected=NATIVE|RAW|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()}
 need(set(actual)==expected and len(actual)==293,'complete current archive293')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m and m[2]not in sums,'unique current manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==292 and list(sums)==sorted(sums) and all(H(read(actual[n]))==h for n,h in sums.items()),'actual entire292 manifest')
 print('R98_STUDIO_CORRECTED_HARD_PASS native=45 browser=216 literal=261 new_raw=0 native_reference_tests=2 native_desired_tests=1 desired_cases=23 archive=293 manifest=292 no_old_physical_reread=1')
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
 print('R98_STUDIO_STRICT_HARD_PASS fmt/native-clippy/wasm-clippy=0/0/0 manifest=10 archive=11')
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('pre','binding','native','post','hard','strict'))
 for n in ('root','evidence','pages'):p.add_argument('--'+n,type=Path,required=n in ('root','evidence'))
 a=p.parse_args();r=a.root.resolve();e=a.evidence.resolve()
 if a.mode in ('pre','post','hard'):{'pre':pre,'post':post,'hard':hard}[a.mode](r,e)
 elif a.mode=='binding':need(a.pages is not None,'fresh Pages path');binding(r,a.pages.resolve(),e)
 elif a.mode=='native':native(r,e)
 else:strict_hard(r,e)
if __name__=='__main__':main()
