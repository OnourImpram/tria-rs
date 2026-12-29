#!/usr/bin/env python3
"""R96 one fresh current Studio build and genuine browser-only observation; no native test or Web package build."""
from pathlib import Path
from hashlib import sha1,sha256
import argparse,json,os,re,subprocess,sys
D='scripts/r96-studio-import-recovery-corrected-host';TEST='scripts/r96-studio-import-recovery';SOURCE=D+'/source-pins.json';OLD=D+'/old-controls.json'
BASE={'commit':'d7da43f150bd43a88bb3b0325ce34152840814c6','tree':'db55b58e6f302ae1adfcb36ed650deeb72778d31'}
BASE_PARENTS=['0731e1a952ef822f22d5fb06f9b22034133d00d1','7e6af450d0ca9b3cb2981cd956347fc719072e8a']
V1={'commit':'7b95a74b82483605d5a48d68efc9426ca6cbc601','tree':'2d93a058a61005eedf65e9984d922b32a26387ca'}
OLD_HELPER={'commit':'9493710f6c0c87c9ad4273486def7e5ae64c3e49','tree':'3ccb25f3a29cb3d59e25d6f665285d917742f564'}
CANON={'commit':'bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79','tree':'a2e96d9635c45e06477097aca02c879badaf15ec'}
PREFORMAT={'commit':'9b67b4566b882fa39c8d4ab965faa7c73aa503d6','tree':'a9957fe75eb76121aa26b753383ede95e4caadfa'}
NORMALIZED={'commit':'b05e8f90a4636aa6d782eca81d97be64c9bf6cf1','tree':'34b96b47441748cd727ce4971a61f3b81d351295'}
OLD_ORIGIN={'run':52610350970,'job':162798662295,'artifact':18180449775,'attempt':1,'terminal':'success','original':{'bytes':400057,'sha256':'9225340333063fff22684d83a4d82d7c11d89d11de30ceaa05043d072f15ce8a'},'log':{'bytes':144038,'sha256':'d42e3c077b0b875db341a14f86a782a1bfa85ade8f279d7a8afcd4fb177704e8'}}
OLD_CONTROLS={'bytes':55519,'sha256':'8549c67e3e7907f33b435b66cf31e9431b0170c6ef5f9835ea1bdbf965c23c6a'}
OLD_RECEIPT={'bytes':4681,'sha256':'bd9e9f64d0519d533fc3c5135eae2e6a16dfce0348f37c0a4ae20138119a2d77'}
OLD_STUDIO_CLOSURE={'count':301,'sha256':'fc6d6f9702337798f67c9b995e96a28f024a24e850b5b31de9cba105a09bb76d'}
FROZEN={TEST+'/browser.cjs':{'bytes':29528,'sha256':'60538680d57506ae8b035198285ef61e4b0d86509c6227b8577f4778407165b5'},TEST+'/fixtures.json':{'bytes':3969,'sha256':'519dc019cf78967dde6b6c77798138fae91778a81b4595e8306093e3edabcf48'},TEST+'/verify-recovery.py':{'bytes':25350,'sha256':'5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be'}}
HTML='apps/studio/index.html';HTML_PRODUCT={'bytes':170880,'sha256':'ec488e8753b49715f638a8f726f211ca00c3f95a7576f7ae4a4b721c4c376a35'}
OWNERS=set(FROZEN)|{HTML,'apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r75_local_gltf_pair_tests.rs','crates/tria/src/export.rs'}
GPU_FIXTURES={'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs','scripts/r96-gpu-view-depth-fog/verify.py'}
ROOT_EVIDENCE={'scripts/r96-corrected-root/old-scoped-admission.json','scripts/r96-corrected-root/formatter-rows.json','scripts/r96-corrected-root/formatter-receipt.json'}
WIR={'R75Geometry.bin':{'bytes':78,'sha256':'e876dec40fd7f3b7991064d737a04605e414b5dc89869dfded688db4242fd22a'},'r75-embedded.glb':{'bytes':1264,'sha256':'86056c2dc0245990b4bc6cb02f964f784f6405a10c31bb2eec57a426247c3004'},'r75-paired.gltf':{'bytes':1180,'sha256':'030a145c192c96ce65ebbb3e697c10cb05315d543db137998843aa67258a1eb6'}}
ROWS=['local','selected','edited','anchor','missing','timeout','other-tab','export','cancel','wrong','paired','short','short-timeout','dismissed','final'];NO_GLB={'paired','short','short-timeout','dismissed'};NO_BRANCH=NO_GLB|{'local','final'};VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in ROWS for e in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in ROWS if n not in NO_GLB}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in ROWS if n not in NO_BRANCH}|{f'raw/{v}-whole.download.glb'for v in VIEWS}
META={'source-preflight.json','prior-old-controls.json','rustc.txt','cargo.txt','node.txt','npm.txt','wasm-bindgen.txt','pages.build.stdout','pages.build.stderr','pages.build.exit','studio-pages.build.json','Tria-Studio.html','pages-files.json','expected-host.json','origin.json','playwright-package.stdout','playwright-package.stderr','playwright-package.exit','playwright-version.txt','playwright-browser.stdout','playwright-browser.stderr','playwright-browser.exit','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','old-controls-join.json','postflight.json','runner.exit'}
assert len(RAW)==132 and len(META)==32
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(ok,msg):assert ok,msg
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p):need(p.is_file()and not p.is_symlink()and p.resolve()==p,'regular safe file '+str(p));return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def track(r,n):b=read(r/n);need(b==git(r,'show','HEAD:'+n),'exact tracked '+n);return b
def identity(r,p,parents):
 c,t=p['commit'],p['tree'];need(re.fullmatch('[0-9a-f]{40}',c)and re.fullmatch('[0-9a-f]{40}',t),'bound direct identity')
 b=git(r,'cat-file','commit',c);head=b.split(b'\n\n',1)[0].splitlines()
 need(head[0]==b'tree '+t.encode()and [x.decode()[7:]for x in head if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'literal ordered Git lineage '+c)
def listed(r):return git(r,'ls-files','-z').decode().rstrip('\0').split('\0')
def save(p,d):
 with p.open('x',encoding='utf-8')as f:json.dump(d,f,sort_keys=True,indent=2);f.write('\n')
def same(p,d):need(read(p)==(json.dumps(d,sort_keys=True,indent=2)+'\n').encode(),'literal complete receipt '+p.name)
def exact_old(ob):
 need(pair(ob)==OLD_CONTROLS,'exact independent original V1 actual old record');q=strict(ob);src=q['source'];a=q['actualGuardReceiptValue'];m=q['members'];raw=q['raw']
 need(q['schema']=='R96-Studio-independent-old-actual-v1'and q['provider']==OLD_ORIGIN and src['base']==BASE['commit']and src['baseTree']==BASE['tree']and src['canonical']==V1['commit']and (src['commit'],src['tree'])==(OLD_HELPER['commit'],OLD_HELPER['tree']),'actual original V1 Studio terminal success; not aggregate old run')
 need(q['archiveCRC']==150 and q['manifestRows']==149 and len(m)==150 and q['oldBrowserRaw']==132 and q['oldNativeCompiledTests']==0 and q['rawKinds']=={'rgba':30,'json':60,'glbIncludingDownloads':42},'complete original current old visual/data evidence')
 need(q['actualObservedExit']==1 and q['actualFrozenGuardExit']==q['actualRunnerExit']==0 and m['actual.exit']==pair(b'1\n')and m['guard.exit']==m['runner.exit']==pair(b'0\n')and m['actual.stderr']==m['guard.stderr']==pair(b''),'original old expected missing only, genuine successful hard gate')
 need(q['actualGuardReceipt']==m['receipt.json']==OLD_RECEIPT and q['pureReplay']['frozenGuard']['fullActualReceiptLiteral']is True and all(v['exit']==0 for v in q['pureReplay'].values()),'independently replayed literal original old receipt, root and owner actual host log')
 need(a['classification']=='observed_missing_persistent_import_recovery'and a['allExact']is True and a['actualTargetLanes']==0 and a['browserEvidenceFiles']==132 and a['noJs']==2 and a['raw']==m['actual.json']and a['wires']==WIR and set(a['source']['files'])==OWNERS,'old genuine absent UI, original wire/source pin')
 need(q['actualSignals']=={'errors':[],'external':[],'http':[]}and all(x['counts']==[0,0,0,0]and x['hidden']==[True]*4 for x in q['actualNoJS']),'old noJS absence and actual signal health')
 for v,view in zip(a['views'],VIEWS,strict=True):need(v['view']==view and v['actualTarget']is v['desiredRetryDismiss']is False and v['actualChoosers']==7 and v['actualDownloads']==1 and v['atomicFailedLoads']==3 and v['actualNoticeTimeouts']==2 and v['rawFiles']==66 and v['oldHealthyWholeExportAndHistory']is v['rawAtomicSceneAndBranch']is True,'old true healthy flow '+view)
 need(src['literalInputCount']==OLD_STUDIO_CLOSURE['count']and src['literalInputSha256']==OLD_STUDIO_CLOSURE['sha256']and q['priorPages']['same301AllCompilerInputs']is q['priorPages']['exactAll37PhysicalReadAndLiteralPriorSourceSite']is q['priorPages']['oneHostedPreviousPageDownload']is q['priorPages']['noCurrentNativeOrWasmBuild']is True,'old actual prior accepted Pages and no extra native producer')
 need(q['priorPages']['compileOrigin']=={'attempt':1,'job':'build','runId':52600479290}and q['priorPages']['acceptedCheckpoint']=={'bytes':22693,'sha256':'3e46475fa010b6eb5a658ba7c126d50fe4861075b16a48a8f7272b75454ce20b'},'exact prior accepted old built source, separate original actual host')
 need(set(raw)==RAW and raw=={n:v for n,v in m.items()if n.startswith('raw/')}and q['rawBytes']==sum(v['bytes']for v in raw.values()),'all132 original raw digest map')
 return q,raw
def source(r):
 sb=track(r,SOURCE);p=strict(sb);ob=track(r,OLD);old,oraw=exact_old(ob)
 need(p['schema']=='tria-r96-studio-import-recovery-corrected-source-v1'and p['acceptedMain']==BASE and p['canonical']==CANON and p['preformat']==PREFORMAT and p['normalized']==NORMALIZED and p['oldControls']==OLD_CONTROLS and p['frozen']==FROZEN,'final exact source binding, no actual inferred')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(h==os.environ['GITHUB_SHA'],'actual current dedicated helper checkout');identity(r,{'commit':h,'tree':t},[NORMALIZED['commit']]);identity(r,BASE,BASE_PARENTS);identity(r,V1,[BASE['commit']]);identity(r,OLD_HELPER,[V1['commit']]);identity(r,CANON,[BASE['commit']]);identity(r,PREFORMAT,[CANON['commit']]);identity(r,NORMALIZED,[PREFORMAT['commit']])
 delta=git(r,'diff','--name-status','--no-renames',V1['commit'],CANON['commit']).decode().splitlines();need(set(delta)=={'M\t'+n for n in GPU_FIXTURES}and len(delta)==2,'old V1 to effective V4 sibling only unrelated GPU fixture pair')
 need(not git(r,'status','--porcelain','--untracked-files=all'),'dedicated Studio current source stays clean; no Web package generation')
 need(set(p['rootEvidence'])==ROOT_EVIDENCE,'exact whole root admission and formatter receipts')
 for n,v in p['rootEvidence'].items():need(pair(track(r,n))==v,'literal root evidence '+n)
 admission=track(r,'scripts/r96-corrected-root/old-scoped-admission.json');need(OLD_CONTROLS['sha256'].encode()in admission,'whole old admitted Studio exact independent digest')
 old_binding=git(r,'show',OLD_HELPER['commit']+':scripts/r96-studio-import-recovery-old/prior-studio-pages.build.json');need(pair(old_binding)=={'bytes':35835,'sha256':'e7931cf7781110a1e12cf4c56578dd485c0ff90ab47bfb8711833aad65405220'},'exact actual prior Pages binding from original old helper')
 old_inputs=strict(old_binding)['inputs'];need(old_inputs==p['priorStudioInputs']and len(old_inputs['files'])==301 and old_inputs['sha256']==OLD_STUDIO_CLOSURE['sha256'],'exact original prior compiler inputs')
 for n,v in old_inputs['files'].items():
  b=git(r,'show',BASE['commit']+':'+n);need(H(b)==v and b==git(r,'show',V1['commit']+':'+n)==git(r,'show',CANON['commit']+':'+n),'source-only applicable prior Studio actual compiler closure '+n)
 oldowners=old['actualGuardReceiptValue']['source']['files'];need(set(oldowners)==set(p['ownerFiles'])==OWNERS,'exact eight owner source paths')
 for n,v in oldowners.items():
  b=git(r,'show',V1['commit']+':'+n);need(pair(b)==v and b==git(r,'show',OLD_HELPER['commit']+':'+n)==git(r,'show',CANON['commit']+':'+n),'literal old Studio owner path through V4 '+n)
  cur=track(r,n);need(cur==git(r,'show',NORMALIZED['commit']+':'+n)==git(r,'show',PREFORMAT['commit']+':'+n)and pair(cur)==p['ownerFiles'][n],'literal current normalized owner '+n)
  if n==HTML:need(pair(cur)==HTML_PRODUCT,'exact scoped HTML product only')
  else:need(cur==b,'all native and frozen browser fixture paths literal '+n)
 sys.path.insert(0,str(r/'scripts'))
 from artifact_inputs import input_snapshot
 inputs=input_snapshot(r,listed(r),'studio');need(inputs==p['studioInputs'],'complete current actual compiler inputs')
 for n,v in inputs['files'].items():
  b=track(r,n);need(H(b)==v and b==git(r,'show',NORMALIZED['commit']+':'+n),'literal current normalized Studio compiler input '+n)
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>OLD_ORIGIN['run']and attempt>0 and job=='r96-studio-corrected','distinct actual fresh dedicated host')
 host={'commit':h,'tree':t,'buildCommit':h,'buildTree':t,'runId':run,'attempt':attempt,'job':job}
 info={'schema':'tria-r96-studio-corrected-source-preflight-v1','host':host,'acceptedMain':BASE,'canonical':CANON,'preformat':PREFORMAT,'normalized':NORMALIZED,'oldScopeOriginalV1Origin':OLD_ORIGIN,'priorStudioCompilerClosure':OLD_STUDIO_CLOSURE,'priorActualSourceApplicableToEffectiveV4':True,'sameOld301CompilerInputs':True,'sameOldEightOwnerSourceFilesThroughV4':True,'oldControlsPin':pair(ob),'rootEvidence':p['rootEvidence'],'sourcePin':pair(sb),'studioInputCount':len(inputs['files']),'studioInputSha256':inputs['sha256'],'ownerFiles':p['ownerFiles'],'noNativeTestOrWebProducer':True}
 return info,p,old,oraw,ob

def build_data(r,pages,e,info,p):
 from artifact_inputs import verify_binding
 from build_pages import collect_pages_static,validate_landing,verify_output
 from package import project,validate_studio,STUDIO
 for n,v in [('node.txt',b'v24.22.3\n'),('npm.txt',b'11.19.1\n'),('wasm-bindgen.txt',b'wasm-bindgen 0.2.105\n'),('pages.build.exit',b'0\n')]:need(read(e/n)==v,'actual pinned command '+n)
 need(b'release: 1.101.0\n' in read(e/'rustc.txt')and b'cargo 1.101.0 'in read(e/'cargo.txt'),'actual pinned Rust builder tools')
 names={n for n,_ in project(r)};bb=read(e/'studio-pages.build.json');record=strict(bb);studio=pages/'studio/index.html';sb=read(studio)
 verify_binding(r,names,'studio',record,{STUDIO:studio});static=collect_pages_static(r,names);verify_output(static,pages,validate_landing(static))
 need(len(static)==35 and record['mode']=='fresh_build'and record['inputs']==p['studioInputs'],'fresh immutable compiler binding')
 embedded=validate_studio(studio);need(embedded==record['embedded_wasm_sha256'],'exact embedded current real WASM')
 rows={x.relative_to(pages).as_posix():pair(read(x))for x in sorted(pages.rglob('*'))if x.is_file()or x.is_symlink()};need(len(rows)==37 and rows['.nojekyll']==pair(b'')and all(rows[n]==pair(b)for n,b in static.items()),'all37 actual current Pages physical bytes')
 built={**pair(sb),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(record['inputs']['files']),'inputSha256':record['inputs']['sha256']}
 out=read(e/'pages.build.stdout');last=out.rfind(b'\n{');raw=out[last+1:]if last>=0 else out;receipt=strict(raw);need(receipt=={'files':37,'static_files':35,'studio_bytes':built['bytes'],'studio_sha256':built['sha256'],'studio_embedded_wasm_sha256':embedded,'studio_binding_sha256':H(bb)},'actual sole fresh builder terminal receipt, no second producer')
 host=info['host'];origin={'schema':'tria-r96-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'compileOrigin':{k:host[k]for k in ('runId','attempt','job')},'studio':built}
 pf={'schema':'tria-r96-studio-corrected-pages-files-v1','host':host,'files':rows,'studio':built,'buildReceipt':receipt,'oneFreshBuild':True}
 return host,origin,pf,sb

def observed(e,info,origin,oraw):
 for n in ('playwright-package.exit','playwright-browser.exit','actual.exit','guard.exit'):need(read(e/n)==b'0\n','actual successful '+n)
 need(read(e/'playwright-version.txt')==b'1.62.1\n'and read(e/'actual.stderr')==read(e/'guard.stderr')==b''and read(e/'pure.log')==b'R96 parser-only: exact authored paired-wire binary and unsafe IDs; no browser or product claim.\n','pinned actual observer, no unexpected errors')
 data=read(e/'actual.json');a=strict(data);receipt=strict(read(e/'receipt.json'));host=info['host']
 need(a['schema']=='tria-r96-studio-import-recovery-v1'and a['targetPassed']is True and a['playwright']=='1.62.1'and a['signals']=={'errors':[],'external':[],'http':[]},'actual desired both lanes, no unexpected network/errors')
 need(receipt['classification']=='observed_persistent_local_import_recovery'and receipt['allExact']is True and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==132 and receipt['noJs']==2 and receipt['raw']==pair(data)and a['source']==receipt['source']and {k:a['source'][k]for k in host}==host and receipt['studio']==origin['studio']and a['wires']==receipt['wires']==WIR,'actual exact current frozen desired raw receipt and current fresh host')
 need(receipt['fixtureSource']==FROZEN[TEST+'/fixtures.json']and receipt['source']['files']==info['ownerFiles']and receipt['source']['origin']==pair(read(e/'origin.json')),'all eight actual current observer source/fixture/producer pins')
 for l,v,view in zip(a['lanes'],receipt['views'],VIEWS,strict=True):
  need(l['view']==v['view']==view and l['want']is v['actualTarget']is v['desiredRetryDismiss']is True and list(l['caps'])==ROWS and l['chooserCount']==v['actualChoosers']==7 and l['downloadCount']==v['actualDownloads']==1 and v['atomicFailedLoads']==3 and v['actualNoticeTimeouts']==2 and v['rawFiles']==66 and v['oldHealthyWholeExportAndHistory']is v['rawAtomicSceneAndBranch']is True,'current actual healthy, new recovery and all66 raw '+view)
  need(all(x['state']['target']['counts']==[1,1,1,1]for x in l['caps'].values()) and l['actions']['dismiss']['id']=='dismiss-local-import'and all(l['actions'][n]['action']['id']=='retry-local-import'for n in ('cancel','wrong','paired')),'actual new controls and real chooser/cancel/retry/dismiss '+view)
  need(all(l['actions'][n]['action']['event']['trusted']is True for n in ('cancel','wrong','paired')) and l['actions']['dismiss']['event']['trusted']is True,'actual trusted recovery actions '+view)
  need(v['nativeIds']==l['ids']and v['freshPairIds']==l['fresh']and v['freshFinalIds']==l['last'],'same native actual current IDs '+view)
  ids=l['ids']+l['fresh']+l['last'];need(len(ids)==6 and ids==sorted(set(ids))and all(type(i)is int and 0<i<2**53 for i in ids),'actual fresh node identity '+view)
 for n,view in zip(a['noJs'],VIEWS,strict=True):need(n['view']==view and n['counts']==[1,1,1,1]and n['hidden']==[True]*4,'actual noJS all four hidden '+view)
 raw={x.relative_to(e).as_posix():pair(read(x))for x in (e/'raw').iterdir()};need(set(raw)==RAW and raw==oraw,'all132 actual current raw byte digests literal to independently admitted V1 old, no tolerance')
 join={'schema':'tria-r96-studio-corrected-old-controls-join-v1','oldActualOrigin':OLD_ORIGIN,'oldIndependentReceipt':OLD_CONTROLS,'oldActualGuard':OLD_RECEIPT,'currentHost':host,'currentActualGuard':pair(read(e/'receipt.json')),'oldRawCount':132,'currentRawCount':132,'literalRetainedRaw':132,'newRawPaths':0,'completeActualCurrentDesktopMobile':True,'actualCurrentRecoveryControls':True,'oldOriginalRawZipNotRereadOnHost':True,'oldOriginalActualNotRepeated':True,'raw':raw}
 post={'schema':'tria-r96-studio-corrected-postflight-v1','source':info,'currentGuard':pair(read(e/'receipt.json')),'all132RetainedLiteral':True,'actualCurrentDesiredLanes':2,'noNativeTestOrWebProducer':True}
 return join,post

def main():
 ap=argparse.ArgumentParser();ap.add_argument('phase',choices=('pre','binding','post','hard'))
 for n in ('root','evidence','pages'):ap.add_argument('--'+n,type=Path,required=True)
 a=ap.parse_args();r,e,pages=(x.resolve()for x in (a.root,a.evidence,a.pages));info,p,old,oraw,ob=source(r)
 if a.phase=='pre':save(e/'source-preflight.json',info);(e/'prior-old-controls.json').write_bytes(ob);return
 same(e/'source-preflight.json',info);need(read(e/'prior-old-controls.json')==ob,'literal independent old original receipt copy');host,origin,pf,sb=build_data(r,pages,e,info,p)
 vals={'expected-host.json':host,'origin.json':origin,'pages-files.json':pf}
 if a.phase=='binding':
  for n,v in vals.items():save(e/n,v)
  with (e/'Tria-Studio.html').open('xb')as f:f.write(sb)
  return
 for n,v in vals.items():same(e/n,v)
 need(read(e/'Tria-Studio.html')==sb,'literal actual built Studio archived');join,post=observed(e,info,origin,oraw)
 if a.phase=='post':save(e/'old-controls-join.json',join);save(e/'postflight.json',post);return
 same(e/'old-controls-join.json',join);same(e/'postflight.json',post);need(read(e/'runner.exit')==b'0\n','actual complete browser owner')
 expected=RAW|META|{'SHA256SUMS'};actual={x.relative_to(e).as_posix():x for x in e.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==165,'full165 actual archive inventory');sums={}
 for l in read(e/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==164 and list(sums)==sorted(sums)and all(H(read(actual[n]))==v for n,v in sums.items()),'full164 actual SHA manifest')
 print('R96_STUDIO_CORRECTED_HARD_PASS browser=132 native=0 retained=132 new_raw_paths=0 manifest=164 archive=165 one_fresh_studio=1 actual_target_lanes=2')
if __name__=='__main__':main()
