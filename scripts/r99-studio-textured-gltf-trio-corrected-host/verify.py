#!/usr/bin/env python3
"""R99 one fresh Studio producer, exact old independent public digest proof, no historical runtime."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,json,os,re,subprocess,sys
D='scripts/r99-studio-textured-gltf-trio-corrected-host';T='scripts/r99-studio-textured-gltf-trio';SOURCE=D+'/source-pins.json'
OLD_SEAL=D+'/old-actual-public.json';OLD_PIN={"bytes":48749,"sha256":"d07e85f3a687689b01395888d15fedf728bc804ca1f71bce812427b037fcd3be"}
M='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6';MT='acf18318eb029c753c62fce635bb7348dee7d4f6'
CANON='5134efd9b883f93dea8a60bb6629c37dfccf39ee';CT='3c7f7c348218fc70bccb0d522f438f1f5fbedce0'
OLD='a232e404c98605c06f14fa53a438f551a423cea3';OT='d4c227a924414aba084e4178be423a6706bee7ad'
PREFORMAT={'commit':'5d7bdfbb168c8b0b55fd1bcde1d4882b918f6f8a','tree':'34fb58c68ab913917b7b955696ef1093b0f9e289'};NORMALIZED={'commit':'916587ac3300eec4c49d3545fce81a18abf43c7e','tree':'60ae356d5767b4daca8448a2b410e373cda1d6ad'}
ROOT='scripts/r99-corrected-root/';ROOT_ADMISSION=ROOT+'old-independent-ledger.json'
WHOLE_OLD={'bytes':6464,'sha256':'9d5400b3150f58bdee75b6943714030838641aa1c0d1b8d09bbe3a386f46d43d'}
NATIVE_SOURCE='apps/studio/src/r99_textured_gltf_trio_tests.rs';DESIRED_SOURCE='apps/studio/src/r99_textured_gltf_trio_desired_tests.rs';DESIRED_TEMPLATE=T+'/desired-native.rs.txt'
FROZEN={"apps/studio/src/r99_textured_gltf_trio_tests.rs":{"bytes":13477,"sha256":"0de35cc4269f2bf6429a24b18a8e11152fb815edd2a8b25bf4b83f7781c45454"},"scripts/r99-studio-textured-gltf-trio/browser.cjs":{"bytes":42326,"sha256":"38bfaa7177da1596905b8e97a3ad55d529af658a6b73386d68dec04140061de8"},"scripts/r99-studio-textured-gltf-trio/desired-native.rs.txt":{"bytes":4159,"sha256":"87b5faad6c8ea1eb4aa79cd19db76ac00b01fb5796b44e390ec852838dc45b75"},"scripts/r99-studio-textured-gltf-trio/fixtures.json":{"bytes":9024,"sha256":"0bd5f6c4518827c5f0661d117918ecbf765438f9246b321c82d729b9bb7a72bd"},"scripts/r99-studio-textured-gltf-trio/verify.py":{"bytes":37470,"sha256":"407741a4ea812125be09539cea3692609c7807f81fd3536588a2c40851e07c7a"}}
OWNER_PREFORMAT={"apps/studio/index.html":{"bytes":181511,"sha256":"f4e4fd76ae7b731ddc5e08a1aa8d67ef586953b3b94c17905980c8b047847bce"},"apps/studio/src/browser.rs":{"bytes":36836,"sha256":"b74ac18f9eb417d9af28a4db003735f17316b921be818119f8ab4f063ca74115"},"apps/studio/src/lib.rs":{"bytes":131964,"sha256":"de6a7611a8ae5aed0d8e18e2f6f6d77b666b1ea4d5b90059bb43aa1326864c80"},"apps/studio/src/r99_textured_gltf_trio_desired_tests.rs":{"bytes":4159,"sha256":"87b5faad6c8ea1eb4aa79cd19db76ac00b01fb5796b44e390ec852838dc45b75"},"crates/tria-assets/src/gltf/mod.rs":{"bytes":51242,"sha256":"04ab83c1a5196fa3b1b51b5d95849faa1ea7efe6965140181b08becd40c92d5b"},"crates/tria-assets/src/lib.rs":{"bytes":6168,"sha256":"e950d5d0e76d2d28c12cc64efbde5c02cd657c32748cfd66a1c5a26712a3a828"}}
OWNER=set(FROZEN)|set(OWNER_PREFORMAT)
NATIVE_CMD=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r99_textured_gltf_trio_tests::','--','--nocapture','--test-threads=1']
NEW_CMD=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r99_textured_gltf_trio_desired_tests::r99_native_textured_trio_desired_complete_scope','--','--exact','--nocapture','--test-threads=1']
VIEWS=('desktop','mobile')
OLD_ROWS='local selected edited anchor legacy-triple legacy-image legacy-cancel legacy-pair legacy-embedded legacy-json legacy-glb-denied final-static selected2 edited2 anchor2'.split()
DENIALS='count-two duplicate-role oversized wrong-name case-name short-bin truncated-png unused-png mime-conflict uri-path uri-percent uri-url duplicate-image malformed-json'.split()
TARGET_ROWS=DENIALS+'target-timeout target-cancel stale-edited trio-first trio-second trio-json trio-glb-denied'.split()
TEXTURED=set('legacy-pair legacy-embedded legacy-json legacy-glb-denied trio-first trio-second trio-json trio-glb-denied'.split())
UNSELECTED=TEXTURED|{'local','final-static'}
def browser_paths(rows,desired):
 return ({f'raw/{v}-{n}.{e}'for v in VIEWS for n in rows for e in ('rgba','json','tree.json','packet.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in rows if n not in TEXTURED}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in rows if n not in UNSELECTED}|{f'raw/{v}-{n}.download.json'for v in VIEWS for n in (('legacy','trio')if desired else ('legacy',))})
OLD_RAW=browser_paths(OLD_ROWS,False);RAW=browser_paths(OLD_ROWS+TARGET_ROWS,True)
OLD_NATIVE={'native/'+n for n in ('r99-textured-trio.gltf','r99-textured-pair.gltf','r99-textured-embedded.gltf','R99Geometry.bin','R99Texture.png','old-denial.txt')}|{f'native/{n}.{e}'for n in ('direct-external','direct-embedded')for e in ('rgba','depth')}|{f'native/{n}.{e}'for n in ('old-pair','old-embedded','old-before','old-after')for e in ('rgba','depth','json','tree.json','omissions.txt')}
NATIVE=OLD_NATIVE|{f'native/{n}.{e}'for n in ('desired-reference','desired-trio','desired-before','desired-after')for e in ('rgba','depth','json','tree.json','omissions.txt')}|{'native/desired-denials.json'}
OLD_META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','prior-binding-origin.json','studio-pages.build.json','expected-host.json','origin.json','native-origin.json','native.log','native.exit','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit'}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','native.log','native.exit','native-origin.json','native-desired.log','native-desired.exit','native-desired-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(OLD_RAW)==162 and len(RAW)==400 and len(OLD_NATIVE)==30 and len(NATIVE)==51 and len(OLD_META)==21 and len(META)==31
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
 b=tracked(r,OLD_SEAL);need(pair(b)==OLD_PIN,'exact admitted old public projection');q=strict(b)
 need(q['schema']=='tria-r99-studio-old-admitted-public-projection-v1'and q['originalWholeOutcome']=='success'and q['oldTargetMissingOnly']is q['originalFreshNativeAndReusedPriorStudio']is True,'actual old whole success and genuine missing trio only')
 p=q['originalProvider'];need(p['run']==52723094718 and p['job']==163173539151 and p['artifact']==18229805447 and p['terminal']=='success'and p['host']['commit']==OLD and p['host']['tree']==OT and p['archive']=={'bytes':519382,'sha256':'050357b363c8b94273f034bd7587885e36c4f1ee8a7832f934b4d88032721afe'}and p['log']=={'bytes':224002,'sha256':'1308a3fcf92db059972646184f5dabdecbf8259df18144f47ea3d30b3dd6fb9a'}and p['hardLogExact']is p['uploadIdNumericGateExact']is True,'exact original actual success, archive and terminal log')
 need(q['originalIndependentlyAdmitted']=={'bytes':6981,'sha256':'8373e0c9e1834804429694b712267da8fdaee2e45a06d6e245329a17a806ceae'},'exact independently admitted actual receipt')
 need(q['originalArchiveCRC']==214 and q['originalManifestRows']==213 and set(q['originalMembers'])==OLD_RAW|OLD_NATIVE|OLD_META|{'SHA256SUMS'}and len(q['originalMembers'])==214,'complete original member/manifest inventory')
 raw={n:v for n,v in q['originalMembers'].items()if n.startswith(('raw/','native/'))};need(set(raw)==OLD_RAW|OLD_NATIVE and len(raw)==q['totalRaw']==192 and q['native']=={'nativeReferenceTests':2,'nativeDesiredTests':0,'rawFiles':30}and q['noJs']==2,'all exact originally admitted raw controls')
 need(q['originalOldFrozenGuardReceipt']==q['originalMembers']['receipt.json']=={'bytes':34828,'sha256':'310140c8a9a66f2dfe391dc07565c3541a679f9553d5f395aca5238fd9a9e139'}and q['originalNativeAndReceiptLiteralProviderLog']is True,'original frozen semantic/hosted literal receipt')
 for l,v in zip(q['actualBrowser'],VIEWS,strict=True):need(l['view']==v and l['actualTarget']is False and l['rows']==15 and l['files']==81 and l['actualChoosers']==7 and l['actualDownloads']==1 and l['oldLiteralAtomic']is True and l['desiredDenials']==0 and l['staleRedoRetained']is False,'original real browser controls '+v)
 s=q['originalNativeSource'];need(s['host']==p['host']and s['canonical']=={'commit':CANON,'tree':CT,'parent':M}and s['nativeCompilerClosure']=={'count':324,'sha256':'0054d50a83a20bb3f8bb3a1b664b1433a00a541f571ddcefbac152d0ff32ae9b'}and s['priorCompilerClosure']=={'count':318,'sha256':'1ed3ca2782dfc32041416685e5e8e18dd59e662420f8511bd48879bceb22f6f9'}and s['frozen']==FROZEN and s['literalPriorAndCurrentCompilerInputs']is True,'complete old source closures and literal fixture')
 need(q['originalPriorPages']['actualPriorTar']=={'bytes':4423680,'sha256':'663125e3e0ecaa236e3fb3b641b7314e7521a7857008a15b5e3c88243eb2c0c0'}and len(q['originalPriorPages']['files'])==37 and q['originalPriorBinding']['binding']=={'bytes':37892,'sha256':'d5705f8286a6301d7e15f4d4140785fd46c28c780cf8623d166168890b0ba4b9'},'old actual hosted adopted previous Pages, distinct from current fresh build')
 need(q['publicDigestProjectionOnly']is q['originalOuterZipNotRereadOnCorrectedHost']is q['noOldRuntimeRepeated']is True,'no prior original physical reread/no historical runtime here')
 return q,raw
def source(r):
 info=tracked(r,SOURCE);p=strict(info);q,raw=exact_old(r);h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 need(p['schema']=='tria-r99-studio-corrected-source-v1'and p['status']=='BOUND_SOURCE_NO_ACTUAL'and p['normalized']==NORMALIZED and p['preformat']==PREFORMAT and p['canonical']=={'commit':CANON,'tree':CT}and p['acceptedMain']=={'commit':M,'tree':MT}and h==os.environ['GITHUB_SHA'],'exact corrected source identities')
 identity(r,h,t,[NORMALIZED['commit']]);identity(r,NORMALIZED['commit'],NORMALIZED['tree'],[PREFORMAT['commit']]);identity(r,PREFORMAT['commit'],PREFORMAT['tree'],[CANON]);identity(r,CANON,CT,[M]);identity(r,OLD,OT,[CANON]);identity(r,M,MT,['461e4883af1b18bb211d16abf94818899ffabd11','098b16a45be88902898a82ba35cb9a5962af7d13'])
 need(H(git(r,'show',OLD+':scripts/r99-old-root/helper-pins.sha256'))=='81048bb87fa407d1575fa8be2a12901947ed6a968a40835f4dbbaac2482bd9d6'and pair(git(r,'show',OLD+':scripts/r99-studio-textured-gltf-trio-old/source-pins.json'))==q['originalNativeSource']['sourcePin'],'exact original hosted helper source')
 for n,x in FROZEN.items():
  old=git(r,'show',CANON+':'+n);need(pair(old)==x and old==git(r,'show',PREFORMAT['commit']+':'+n),'literal original frozen preformat '+n)
  if n!=NATIVE_SOURCE:need(old==tracked(r,n)==git(r,'show',NORMALIZED['commit']+':'+n),'literal non-Rust normalized frozen '+n)
 need(git(r,'show',PREFORMAT['commit']+':'+DESIRED_SOURCE)==git(r,'show',CANON+':'+DESIRED_TEMPLATE),'literal frozen desired native source materialization before normalization')
 for n,x in OWNER_PREFORMAT.items():need(pair(git(r,'show',PREFORMAT['commit']+':'+n))==x,'exact peer-reviewed owner preformat product '+n)
 need(p['oldProjection']==OLD_PIN and p['oldIndependent']==q['originalIndependentlyAdmitted']and p['wholeOldAdmission']==WHOLE_OLD and pair(tracked(r,ROOT_ADMISSION))==WHOLE_OLD,'exact admitted old root/owner')
 need(set(p['rootEvidence'])=={ROOT+'verify.sh',ROOT_ADMISSION,ROOT+'formatter-receipt.json',ROOT+'formatter-rows.json',ROOT+'formatter-origin.json'},'exact root format and admission evidence family')
 for n,x in p['rootEvidence'].items():need(pair(tracked(r,n))==x,'exact root admitted evidence '+n)
 ledger=strict(tracked(r,ROOT_ADMISSION));owner=ledger['scopes']['studio']
 need(ledger['accepted']is ledger['allJobsSuccess']is owner['accepted']is True and ledger['run']==52723094718 and ledger['canonical']=={'commit':CANON,'tree':CT}and ledger['oldHelper']=={'commit':OLD,'tree':OT}and owner['independent']==q['originalIndependentlyAdmitted']and owner['jobs']==[163173539151]and owner['artifacts']==[{'id':18229805447,'name':'r99-old-studio-textured-gltf-trio',**q['originalProvider']['archive']}],'exact whole root previous original Studio scope identity and independent receipt')
 need(not git(r,'status','--porcelain','--untracked-files=no')and set(p['ownerFiles'])==OWNER,'clean complete immutable normalized owner scope')
 for n,x in p['ownerFiles'].items():
  b=tracked(r,n);need(pair(b)==x and b==git(r,'show',NORMALIZED['commit']+':'+n),'exact current normalized owner '+n)
 sys.path.insert(0,str(r/'scripts'));from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0')),'studio');need(inputs==p['studioInputs'],'complete current normalized compiler closure')
 for n,x in inputs['files'].items():
  b=tracked(r,n);need(H(b)==x and b==git(r,'show',NORMALIZED['commit']+':'+n),'literal all current compiler source '+n)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>52723094718 and attempt>0 and job=='r99-studio-corrected','genuine separate current actual host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 record={'schema':'tria-r99-studio-corrected-source-preflight-v1','host':host,'normalized':NORMALIZED,'preformat':PREFORMAT,'canonical':p['canonical'],'acceptedMain':p['acceptedMain'],'ownerFiles':p['ownerFiles'],'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'sourcePin':pair(info),'rootEvidence':p['rootEvidence'],'wholeOldAdmission':WHOLE_OLD,'oldProjection':OLD_PIN,'oldIndependent':q['originalIndependentlyAdmitted'],'oldSuccessAdmitted':True,'allStudioSourceBytesExact':True}
 return record,p,q,raw
def prior_controls(r):
 q,raw=exact_old(r)
 return {'schema':'tria-r99-studio-corrected-prior-controls-v1','originalProvider':q['originalProvider'],'originalIndependent':q['originalIndependentlyAdmitted'],'originalArchiveCRC':214,'originalManifestRows':213,'originalFrozenReceipt':q['originalOldFrozenGuardReceipt'],'originalNativeRaw':30,'originalBrowserRaw':162,'originalOldMissingOnly':True,'fullOldPublicProjection':OLD_PIN,'originalOuterNotRereadInThisHost':True,'noOldRuntimeRepeated':True,'raw':raw}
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
 host=info['host'];origin={'schema':'tria-r99-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 save(e/'expected-host.json',host);save(e/'origin.json',origin);save(e/'pages-files.json',{'schema':'tria-r99-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True})
 with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
def native(r,e):
 info,p,*_=source(r);host=info['host'];need(strict(read(e/'expected-host.json'))==host and strict(read(e/'source-preflight.json'))==info,'same native current source')
 files={n.relative_to(e).as_posix():pair(read(n))for n in (e/'native').iterdir()};need(set(files)==NATIVE and read(e/'native.exit')==b'0\n'and read(e/'native-desired.exit')==b'0\n','actual 51 native raw and both zero')
 l=read(e/'native.log');need(l.count(b'R99_TRIO_NATIVE_REFERENCE resolver=2 embedded_resolver=0 triangles=4 texture=2x2 nearest=1 paired=1 embedded=1')==1 and l.count(b'R99_TRIO_NATIVE_OLD_GAP pair_denied=1 single_missing=1 retained_anchor=1')==1 and l.count(b'R99_TRIO_NATIVE_SHOT ')==4 and l.count(b'test result: ok. 2 passed; 0 failed;')==1,'actual two literal existing native reference tests')
 n=read(e/'native-desired.log');need(n.count(b'R99_TRIO_NATIVE_DENIAL ')==21 and n.count(b'R99_TRIO_NATIVE_SHOT ')==4 and n.count(b'R99_TRIO_NATIVE_DESIRED positive=1 embedded=1 denied=21 retained_anchor=1')==1 and n.count(b'test result: ok. 1 passed; 0 failed;')==1 and b'r99_textured_gltf_trio_desired_tests::r99_native_textured_trio_desired_complete_scope'in n,'actual exact one desired test with 21 real typed denials')
 save(e/'native-origin.json',{'schema':'tria-r99-native-reference-origin-v1','host':host,'nativeCompilerClosure':p['studioInputs'],'nativeTestSource':p['ownerFiles'][NATIVE_SOURCE],'command':NATIVE_CMD,'existingReferenceOnly':True,'actualCurrentRuntime':True,'raw':{k:files[k]for k in sorted(OLD_NATIVE)}})
 save(e/'native-desired-origin.json',{'schema':'tria-r99-native-textured-direct-origin-v1','host':host,'command':NEW_CMD,'source':p['ownerFiles'][DESIRED_SOURCE],'frozenTemplate':FROZEN[DESIRED_TEMPLATE],'log':pair(n),'exit':0,'exact21Denials':True,'sameCompilerTargetAsReference':True,'raw':{k:files[k]for k in sorted(NATIVE-OLD_NATIVE)}})
def corrected_receipt(e,info):
 need(all(read(e/n)==b'0\n'for n in ('native.exit','native-desired.exit','actual.exit','guard.exit'))and not read(e/'actual.stderr')and not read(e/'guard.stderr'),'actual desired native/browser/guard zero')
 need(b'release: 1.101.0\n'in read(e/'rustc.txt')and read(e/'node.txt')==b'v24.22.3\n'and read(e/'npm.txt')==b'11.19.1\n'and read(e/'wasm-bindgen.txt')==b'wasm-bindgen 0.2.105\n'and read(e/'pure.log')==b'R99 parser-only exact authored PNG, typed geometry and literal companion wires; no native/browser claim\n','actual tools and authored source parser')
 h=strict(read(e/'expected-host.json'));o=strict(read(e/'origin.json'));a=strict(read(e/'actual.json'));receipt=strict(read(e/'receipt.json'))
 need(h==info['host']and {k:a['source'][k]for k in h}==h and a['source']==receipt['source']and a['targetPassed']is True and receipt['actualTargetLanes']==2 and receipt['allExact']is True and a['schema']=='tria-r99-studio-textured-gltf-trio-v1'and receipt['classification']=='observed_textured_gltf_trio'and a['playwright']=='1.62.1'and a['signals']=={'errors':[],'external':[],'http':[]},'actual current independent desired guard')
 need(receipt['rawFiles']==451 and receipt['browser']['rawFiles']==400 and receipt['native']['nativeRawFiles']==51 and receipt['native']['nativeReferenceTests']==2 and receipt['native']['nativeDesiredTests']==1 and receipt['native']['desiredDenied']==21 and receipt['native']['oldTrueNegative']is True and receipt['noJs']==2 and len(a['noJs'])==2 and len(a['lanes'])==len(receipt['browser']['views'])==2,'complete51 native,400 browser and 21 desired real typed denials')
 for l,v,view,nojs in zip(a['lanes'],receipt['browser']['views'],VIEWS,a['noJs'],strict=True):
  need(l['view']==v['view']==view and l['want']is v['actualTarget']is True and list(l['caps'])==OLD_ROWS+TARGET_ROWS and v['rows']==36 and v['files']==200 and v['actualChoosers']==25 and v['actualDownloads']==2 and v['oldLiteralAtomic']is v['staleRedoRetained']is True and v['desiredDenials']==14,'actual full current desired desktop/mobile '+view)
  need(l['actions']['legacy-triple']['reads']==[]and l['actions']['legacy-image']['reads']==[{'name':'r99-textured-trio.gltf','bytes':1276}]and all(l['actions'][n]['reads']==[]for n in ('count-two','duplicate-role','oversized'))and l['actions']['staleEvidence']['chooserDeltaBusy']==0,'real literal old denial and preflight/held route '+view)
  need(nojs['view']==view and nojs['counts']==[1,1,1]and nojs['hidden']==[True,True,True]and nojs['button']=={'disabled':True,'tabIndex':-1,'aria':'true'}and nojs['skipHidden']is True,'actual safe noJS '+view)
 need(o['schema']=='tria-r99-studio-build-origin-v1'and o['mode']=='fresh_for_observation'and o['source']=={'commit':h['commit'],'tree':h['tree']}and o['compileOrigin']=={k:h[k]for k in ('runId','attempt','job')}and a['source']['built']==receipt['studio']==o['studio'],'actual sole fresh sourced Studio')
 page=strict(read(e/'pages-files.json'));need(page['host']==h and page['oneFreshBuild']is True and len(page['files'])==37 and page['studio']==o['studio']and page['files']['studio/index.html']==pair(read(e/'Tria-Studio.html'))and o['studio']['bindingSha256']==H(read(e/'studio-pages.build.json')),'actual all37 fresh output/binding joins')
 return receipt
def join(r,e):
 info,p,q,prior=source(r);need(strict(read(e/'source-preflight.json'))==info and strict(read(e/'prior-old-controls.json'))==prior_controls(r),'exact current source and old original admitted digest evidence')
 receipt=corrected_receipt(e,info);actual={n.relative_to(e).as_posix():pair(read(n))for d in ('native','raw')for n in (e/d).iterdir()};need(set(actual)==NATIVE|RAW and len(actual)==451,'complete current451 raw')
 need({n:actual['native/'+n]for n in receipt['native']['raw']}==receipt['native']['raw']and {n:actual['raw/'+n]for n in receipt['browser']['raw']}==receipt['browser']['raw']and set(receipt['native']['raw'])=={n[7:]for n in NATIVE}and set(receipt['browser']['raw'])=={n[4:]for n in RAW},'all current frozen guard member raw exact')
 diffs={n:{'old':prior[n],'current':actual[n]}for n in prior if prior[n]!=actual[n]}
 if diffs:print(json.dumps({'oldCurrentRawDifferences':diffs},sort_keys=True),file=sys.stderr);need(False,'old/current same-lane raw difference, no tolerance')
 ni=strict(read(e/'native-origin.json'));np=strict(read(e/'native-desired-origin.json'));need(ni['host']==np['host']==info['host']and ni['command']==NATIVE_CMD and np['command']==NEW_CMD and ni['raw']=={n:actual[n]for n in OLD_NATIVE}and np['raw']=={n:actual[n]for n in NATIVE-OLD_NATIVE}and ni['nativeCompilerClosure']==p['studioInputs']and ni['actualCurrentRuntime']is True and np['source']==p['ownerFiles'][DESIRED_SOURCE]and np['log']==pair(read(e/'native-desired.log'))and np['exit']==0 and np['sameCompilerTargetAsReference']is True and np['exact21Denials']is True,'fresh2 reference plus1 actual desired native source')
 current={'schema':'tria-r99-studio-corrected-old-controls-join-v1','originalOldSuccessAdmitted':True,'priorOldPublicProjection':OLD_PIN,'originalIndependent':q['originalIndependentlyAdmitted'],'originalPhysicalZipNotRereadOnThisHost':True,'currentNativeLiteral':30,'currentBrowserLiteral':162,'currentTotalLiteral':192,'newRawPaths':259,'newNativeRaw':21,'newBrowserRaw':238,'allRetainedLiteral':True,'noTolerance':True,'currentRaw':actual,'newNativeDirectActual':True}
 post={'schema':'tria-r99-studio-corrected-postflight-v1','source':info,'observedReceipt':pair(read(e/'receipt.json')),'newNativeDesiredOrigin':pair(read(e/'native-desired-origin.json')),'priorControls':pair(read(e/'prior-old-controls.json')),'currentNativeRaw':51,'currentBrowserRaw':400,'allRetainedLiteral':True,'sameSourceAndFreshStudio':True}
 return current,post
def post(r,e):
 current,record=join(r,e);save(e/'old-controls-join.json',current);save(e/'postflight.json',{**record,'oldJoin':pair(read(e/'old-controls-join.json'))})
def hard(r,e):
 current,record=join(r,e);need(strict(read(e/'old-controls-join.json'))==current and strict(read(e/'postflight.json'))=={**record,'oldJoin':pair(read(e/'old-controls-join.json'))}and read(e/'runner.exit')==b'0\n','complete exact corrected postflight')
 expected=NATIVE|RAW|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()}
 need(set(actual)==expected and len(actual)==483,'complete current archive483')
 sums={}
 for line in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',line);need(m and m[2]not in sums,'unique current manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==482 and list(sums)==sorted(sums) and all(H(read(actual[n]))==h for n,h in sums.items()),'actual entire482 manifest')
 print('R99_STUDIO_CORRECTED_HARD_PASS native=51 browser=400 literal=192 new_raw=259 native_reference_tests=2 native_desired_tests=1 desired_denials=21 archive=483 manifest=482 no_old_physical_reread=1')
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
 print('R99_STUDIO_STRICT_HARD_PASS fmt/native-clippy/wasm-clippy=0/0/0 manifest=10 archive=11')
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('pre','binding','native','post','hard','strict'))
 for n in ('root','evidence','pages'):p.add_argument('--'+n,type=Path,required=n in ('root','evidence'))
 a=p.parse_args();r=a.root.resolve();e=a.evidence.resolve()
 if a.mode in ('pre','post','hard'):{'pre':pre,'post':post,'hard':hard}[a.mode](r,e)
 elif a.mode=='binding':need(a.pages is not None,'fresh Pages path');binding(r,a.pages.resolve(),e)
 elif a.mode=='native':native(r,e)
 else:strict_hard(r,e)
if __name__=='__main__':main()
