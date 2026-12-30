"""R98 old authoritative static GLB export readiness: prior committed Pages WASM and one fresh native reference."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,io,json,os,re,subprocess,sys,tarfile,zipfile,stat
BASE='461e4883af1b18bb211d16abf94818899ffabd11';BASE_TREE='c61b7de3ba830896114483296b9b1de8b1bd1b1b'
BASE_PARENTS=['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4'];PR_RUN=52670077463
CANON='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d';CANON_TREE='fe6867b98237bd60ed9629ca2531130405c8c418'
D='scripts/r98-studio-glb-readiness-old';T='scripts/r98-studio-glb-readiness';SOURCE=D+'/source-pins.json';PRIOR=D+'/prior-pages-proof.json';LEDGER='scripts/r98-old-root/main-independent-ledger.json'
INPUT={'count':309,'sha256':'dcf43fad577d0fec2ca6a3557a3a53d2f3d856ab395ad582e7e29a76cb44bfe9'}
ADDED_INPUTS={"apps/studio/src/r98_glb_readiness_tests.rs":"a0fd51d538c90a13493ca603fe00ac6d1516df2ea3ae5ef2e75fd2ee70b319a3","crates/tria-render/src/r98_static_frustum_tests.rs":"39902208bcc8d851957ec447159bdf22cd463106127d7d3228221e5e36a285c5","crates/tria-render/tests/r98_static_frustum_support/dense.rs":"5c4e100eed0dc8605a0443f5330c5f48753809681b601b54cbe5bf6e36bb9c9f","crates/tria-scene/src/scene/r98_world_matrix_controls.rs":"a164a3a98638ef92330f0253f31411bd0c986bd9f4a32bd63b73012a1e71191a","crates/tria-scene/src/scene/r98_world_matrix_tests.rs":"462b9cc386f94d1868f73e08e6fb4e31acad447b2c94f8eba2ff90ca9d9ffc60"}
INPUT_SUFFIXES={"apps/studio/src/lib.rs":"\n#[cfg(test)]\nmod r98_glb_readiness_tests;\n","crates/tria-render/src/raster.rs":"\n#[cfg(test)]\n#[path = \"r98_static_frustum_tests.rs\"]\nmod r98_static_frustum_tests;\n","crates/tria-scene/src/scene.rs":"\n#[cfg(test)]\nmod r98_world_matrix_controls;\n\n#[cfg(test)]\nmod r98_world_matrix_tests;\n"}
CURRENT_INPUT={"count":314,"sha256":"3275f3bee80fd67b476b80d97ddfe3b95f6eec761669e722a19b7813851d6b23"}
BINDING={'bytes':36764,'sha256':'54d6e892ad994b374a37964f240faaee545cfd6dbb8878373478390e88d1afd5'}
BROWSER_ORIGINAL={'id':18207698719,'bytes':170763029,'sha256':'50120bc54e23490dfeceb796ffabda95da34ba806ee5b4c2628a0a75b9169d0c'}
DEPLOY_ORIGINAL={'id':18207698723,'bytes':2918523,'sha256':'e43403b84741ce57e045220bd0a65df64ae3a29a174ed1e65a2b20c5693db0a6'}
FIXTURE='apps/studio/src/r98_glb_readiness_tests.rs';LIB='apps/studio/src/lib.rs'
SUFFIX=b'\n#[cfg(test)]\nmod r98_glb_readiness_tests;\n'
PRODUCT={'apps/studio/index.html',LIB,'apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-extras/src/history.rs'}
ADJACENT={'scripts/r74-studio-static-glb/static-glb-browser.cjs','scripts/r74-studio-static-glb/verify-static-glb.py','scripts/r96-studio-import-recovery/browser.cjs','scripts/r96-studio-import-recovery/verify-recovery.py','scripts/r96-studio-import-recovery/fixtures.json','scripts/r97-studio-history-preview/browser.cjs','scripts/r97-studio-history-preview/verify-history-preview.py','scripts/r97-studio-history-preview/fixtures.json','apps/studio/src/r97_history_preview_tests.rs'}
FROZEN={FIXTURE,T+'/browser.cjs',T+'/fixtures.json',T+'/verify.py',T+'/desired-native.rs.txt'}
NATIVE_COMMAND=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r98_glb_readiness_tests::','--','--nocapture','--test-threads=1']
BROWSERS='builtin-before builtin-after local whole-before whole-after right-selected right-hidden left-selected all-hidden hidden-before hidden-after invalid-import problem-before problem-after cancelled undo-last undo-first redo-first redo-last shown shown-before shown-after fresh animated-before animated-after paired-before paired-after reopened'.split()
NATIVE_ROWS='initial right-hidden all-hidden undo-last undo-first redo-first redo-last shown fresh'.split()
READY=set('local whole-before whole-after right-selected right-hidden left-selected undo-last undo-first redo-first shown shown-before shown-after fresh reopened'.split());BRANCH=set('right-selected left-selected undo-last undo-first redo-first shown shown-before shown-after'.split())
CASES='static one-hidden undo-last-hidden active-layer-ready layer-filtered-stale inherited-hidden-stale empty-first-ready'.split()
VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in BROWSERS for e in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in READY}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in BRANCH}|{f'raw/{v}-{n}.download.glb'for v in VIEWS for n in ('whole','shown')}
NATIVE={f'native/{n}.{e}'for n in NATIVE_ROWS for e in ('rgba','json','tree.json')}|{f'native/{n}.glb'for n in NATIVE_ROWS if n not in ('all-hidden','redo-last')}|{f'native/case-{n}.glb'for n in CASES}|{f'native/authored-{n}'for n in ('static.glb','animated.glb','paired.gltf','companion.bin')}
META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','prior-binding-origin.json','studio-pages.build.json','expected-host.json','origin.json','native-origin.json','native.log','native.exit','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit'}
assert len(BROWSERS)==28 and len(NATIVE_ROWS)==9 and len(RAW)==216 and len(NATIVE)==45 and len(META)==21
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(v,m):assert v,m
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(p):need(p.is_file()and not p.is_symlink()and p.resolve()==p,'exact regular '+str(p));return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def track(r,n):b=read(r/n);need(b==git(r,'show','HEAD:'+n),'exact tracked '+n);return b
def raw_commit(r,c,t,parents):
 b=git(r,'cat-file','commit',c);head=b.split(b'\n\n',1)[0].splitlines()
 need(head[0]==b'tree '+t.encode() and [x.decode()[7:]for x in head if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'exact raw commit '+c)
def save(p,d):
 with p.open('x',encoding='utf-8')as f:json.dump(d,f,sort_keys=True,indent=2);f.write('\n')
def same(p,d):need(read(p)==(json.dumps(d,sort_keys=True,indent=2)+'\n').encode(),'literal receipt '+p.name)
def file_pair(p):
 need(p.is_file()and not p.is_symlink()and p.resolve()==p,'regular archived input')
 h=sha256();n=0
 with p.open('rb')as f:
  while (b:=f.read(1024*1024)):h.update(b);n+=len(b)
 return {'bytes':n,'sha256':h.hexdigest()}
def source(a):
 r,b=(x.resolve()for x in (a.root,a.base));need(r!=b and not git(r,'status','--porcelain','--untracked-files=no')and not git(b,'status','--porcelain','--untracked-files=all'),'distinct clean current tests/prior build source')
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(c==os.environ['GITHUB_SHA'],'actual helper source');raw_commit(r,c,t,[CANON]);raw_commit(r,CANON,CANON_TREE,[BASE]);raw_commit(b,BASE,BASE_TREE,BASE_PARENTS)
 need(git(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASE_TREE],'exact accepted build source')
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>PR_RUN and attempt>0 and job=='r98-studio-old','fresh old reference host, distinct from prior Pages')
 pinb=track(r,SOURCE);pin=strict(pinb);need(pin['schema']=='tria-r98-studio-old-source-pins-v1' and pin['acceptedMain']=={'commit':BASE,'tree':BASE_TREE}and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}and pin['priorCompilerClosure']==INPUT and pin['nativeCompilerClosure']==CURRENT_INPUT and pin['integratedTestInputs']==ADDED_INPUTS and pin['integratedCfgSuffixes']==INPUT_SUFFIXES and pin['noPriorStudioOrWebBuild']is True,'exact bound source pins')
 need(set(pin['product'])==PRODUCT and set(pin['adjacent'])==ADJACENT and set(pin['frozen'])==FROZEN,'exact relevant source paths')
 need(pair(track(r,LEDGER))==pin['rootLedger'],'exact root admitted main ledger projection')
 for n,x in pin['frozen'].items():bb=track(r,n);need(pair(bb)==x and bb==git(r,'show',CANON+':'+n),'literal frozen owner path '+n)
 for n,x in {**pin['product'],**pin['adjacent']}.items():
  bb=track(b,n);need(pair(bb)==x and bb==git(b,'show',BASE+':'+n),'literal accepted previous source')
  want=bb+SUFFIX if n==LIB else bb;need(track(r,n)==want==git(r,'show',CANON+':'+n),'only literal cfg suffix; unchanged products and adjacent controls')
 pri=track(r,PRIOR);pr=strict(pri)
 need(pair(pri)==pin['priorProof']and pr['schema']=='tria-r98-prior-accepted-r97-pages-public-proof-v1'and pr['source']==pin['acceptedMain']and pr['run']==PR_RUN and pr['build']=='success'and pr['deploy']=='success','prior accepted public source projection')
 need(pr['sourceClosure']==INPUT and pr['actual']=={"allLiveLiteral":True,"archiveCRC":7431,"hostedDistinctScopes":36,"hostedFrozenGuards":35,"liveFiles":37,"localAllHistoricalGuardReplayNotClaimed":True,"localNewR97ArchivedPureGuardExact":True,"manifestRows":7344,"manifests":33,"newR97Raw":581,"priorPRRawLiteralDigestMatches":6829,"priorPrOriginalNotReread":True,"pureTests":75},'complete exact admitted R97 actual scoped proof')
 need(pair(pri)=={"bytes":175238,"sha256":"ae5c11d24f6b015f9cbab918d206f90b5adefd068d38f39a7d8d22d8bad1c337"} and pr['browserArtifact']==BROWSER_ORIGINAL and pr['deploymentArtifact']==DEPLOY_ORIGINAL and pr['priorStudioBinding']==BINDING and pr['buildJob']==162998955370 and pr['deployJob']==163009042225,'exact public projection and provider prior identities')
 need(pr['publicProjectionOnly']is True and pr['originalIndependentReceiptsNotRereadOnHost']is True and pr['priorDeploymentOuterZipNotRereadOnHost']is True,'scope of prior evidence')
 need(len(pr['pages'])==37 and len(pr['r74StudioRaw'])==65 and len(pr['r96StudioRaw'])==132 and len(pr['r97StudioRaw'])==581,'prior deployed and three actual raw scopes')
 for k,n in [('r74StudioRaw','studio-static-glb'),('r96StudioRaw','studio-import-recovery'),('r97StudioRaw','studio-history-preview')]:
  need(all(q.startswith('pages-browser-evidence/'+n+'/raw/')or q.startswith('pages-browser-evidence/'+n+'/native/')for q in pr[k]),'exact retained scope '+k)
 live=pr['live'];need(set(live)==set(pr['pages'])and len(live)==37,'all37 previously actual live rows')
 for n,x in live.items():need(x['body']==x['expected']==pr['pages'][n]and x['status']==200 and x['finalUrl']=='https://onourimpram.github.io/tria-rs/'+n,'prior live literal public URL')
 sys.path.insert(0,str(b/'scripts'))
 from artifact_inputs import input_snapshot
 listed=lambda z:git(z,'ls-files','-z').decode().rstrip('\0').split('\0')
 ip=input_snapshot(b,listed(b),'studio');cip=input_snapshot(r,listed(r),'studio')
 need(len(ip['files'])==INPUT['count']and ip['sha256']==INPUT['sha256']and len(cip['files'])==CURRENT_INPUT['count'] and cip['sha256']==CURRENT_INPUT['sha256'] and set(cip['files'])==set(ip['files'])|set(ADDED_INPUTS),'only five integrated test-source closure additions')
 changed=[n for n in ip['files']if ip['files'][n]!=cip['files'][n]];need(changed==sorted(INPUT_SUFFIXES),'only three exact registered cfg suffixes')
 for n,h in ip['files'].items():
  bb0=track(b,n);need(H(bb0)==h,'complete exact prior compiler input')
  want=bb0+INPUT_SUFFIXES.get(n,'').encode();need(track(r,n)==want==git(r,'show',CANON+':'+n)and H(want)==cip['files'][n],'complete actual native selected compiler input')
 for n,h in ADDED_INPUTS.items():need(H(track(r,n))==cip['files'][n]==h and track(r,n)==git(r,'show',CANON+':'+n),'exact registered/integrated test source '+n)
 host={'commit':c,'tree':t,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':run,'attempt':attempt,'job':job}
 info={'schema':'tria-r98-studio-old-source-preflight-v1','host':host,'canonical':pin['canonical'],'acceptedMain':pin['acceptedMain'],'priorCompilerClosure':INPUT,'nativeCompilerClosure':pin['nativeCompilerClosure'],'frozen':pin['frozen'],'sourcePin':pair(pinb),'priorProofPin':pair(pri),'rootLedger':pin['rootLedger'],'literalPrior309AndCurrent314CompilerInputs':True,'integratedTestInputs':ADDED_INPUTS,'integratedCfgSuffixes':INPUT_SUFFIXES,'noPriorStudioOrWebBuild':True}
 return r,b,info,pr,pri,ip,host
def prior_binding(a,pr,ip):
 p=a.binding_archive.resolve();need(file_pair(p)=={k:BROWSER_ORIGINAL[k]for k in ('bytes','sha256')},'exact original previous browser ZIP compressed identity, retrieved once; no bulk extraction')
 with zipfile.ZipFile(p)as z:
  ii=z.infolist();need(len(ii)==len({x.filename for x in ii})==len({x.filename.casefold()for x in ii})==7431,'exact previous archive directory inventory; previous root full CRC already admitted, no claim second full stream')
  x=z.getinfo('studio-pages.build.json');need(not x.is_dir()and not x.flag_bits&1 and stat.S_IFMT(x.external_attr>>16)in(0,stat.S_IFREG)and x.file_size==BINDING['bytes'],'regular exact prior binding only')
  bb=z.read(x)
 need(pair(bb)==BINDING==pr['priorStudioBinding'],'actual exact previous binding')
 bind=strict(bb);need(bind['inputs']==ip and bind['kind']=='studio'and bind['mode']=='fresh_build'and bind['outputs']=={'dist/Tria-Studio.html':pr['priorStudio']['sha256']}and bind['embedded_wasm_sha256']==pr['priorStudio']['embeddedWasmSha256'],'actual authoritative prior compiler source/output')
 return bind,bb,{'schema':'tria-r98-prior-main-binding-origin-v1','originalBrowserArtifact':BROWSER_ORIGINAL,'readOnlyBindingMember':'studio-pages.build.json','binding':pair(bb),'originalCompressedBytesVerified':True,'bulkExtractionExecuted':False,'currentRuntimeOrCompilationExecuted':False}
def prior_tar(a,b,pr,binding,bb,host):
 p=a.pages.resolve();download=a.download.resolve();need({x.name for x in download.iterdir()}=={'artifact.tar'},'exact one prior extracted provider artifact')
 raw=read(download/'artifact.tar');need(pair(raw)==pr['deploymentTar']=={'bytes':4423680,'sha256':'c60538a9266d5d13d41e15f985889845b0ecbfabd6bf01a4a05c66e41b87e915'},'exact previous accepted deployment inner TAR')
 files={};dirs=set();seen=set()
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as z:
  for x in z:
   n=x.name;need(not n.startswith('/') and '\\'not in n and '..'not in PurePosixPath(n).parts,'safe path')
   if n.startswith('./'):n=n[2:]
   n=n.removesuffix('/')
   if n in ('','.'):need(x.isdir()and '.'not in seen,'single root dir');seen.add('.');dirs.add('.');continue
   need(n==PurePosixPath(n).as_posix() and n not in seen and not x.issym() and not x.islnk(),'safe unique path');seen.add(n)
   if x.isdir():need(x.size==0,'empty dir');dirs.add(n);continue
   need(x.isfile(),'regular member');f=z.extractfile(x);need(f is not None,'actual member');b0=f.read();need(len(b0)==x.size,'full member');files[n]=b0
 need(len(files)==37 and {n:pair(v)for n,v in files.items()}==pr['pages']and dirs=={'.','assets','examples','migration','recipes','studio'},'actual prior TAR full37 exact')
 if a.phase=='pre':
  need(not p.exists(),'fresh prior extraction only');p.mkdir()
  for n,v in files.items():q=p/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(v)
 else:need({x.relative_to(p).as_posix()for x in p.rglob('*')if x.is_file()or x.is_symlink()}==set(files),'exact prior site remains')
 for n,v in files.items():need(read(p/n)==v,'literal actual prior file '+n)
 from artifact_inputs import verify_binding
 from package import validate_studio,STUDIO,project
 from build_pages import collect_pages_static,validate_landing,verify_output
 names={n for n,_ in project(b)};static=collect_pages_static(b,names);need(len(static)==35 and validate_landing(static)==set(files),'exact35 static source files')
 verify_output(static,p,validate_landing(static));verify_binding(b,names,'studio',binding,{STUDIO:p/'studio/index.html'})
 studio=files['studio/index.html'];embedded=validate_studio(p/'studio/index.html');need(embedded==binding['embedded_wasm_sha256'],'complete embedded prior WASM')
 built={**pair(studio),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':INPUT['count'],'inputSha256':INPUT['sha256']};need(built==pr['priorStudio'],'actual prior exact source binding')
 origin={'schema':'tria-r98-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':PR_RUN,'attempt':1,'job':'build'},'studio':built}
 pages={'schema':'tria-r98-studio-old-prior-pages-files-v1','host':host,'actualPriorTar':pair(raw),'files':{n:pair(v)for n,v in files.items()},'directories':sorted(dirs),'priorStudio':built,'exact35StaticSourceFiles':True,'noPriorStudioOrWebBuild':True}
 return origin,pages
def current(a,info,host,origin):
 E=a.evidence.resolve();need(read(E/'native.exit')==b'0\n'and read(E/'actual.exit')==b'1\n'and read(E/'guard.exit')==b'0\n'and not read(E/'actual.stderr')and not read(E/'guard.stderr'),'actual native healthy zero and browser expected exit1 only; guard zero')
 need(read(E/'node.txt')==b'v24.22.3\n'and read(E/'npm.txt')==b'11.19.1\n'and read(E/'pure.log')==b'R98 exact authored GLB/animation/paired wires and frozen ordered six-reason browser/native inventory: pure PASS; no product/native/browser execution.\n','actual pinned tools and pure fixture smoke')
 x=strict(read(E/'actual.json'));receipt=strict(read(E/'receipt.json'));nl=read(E/'native.log')
 need(x['schema']=='tria-r98-studio-glb-readiness-v1'and x['targetPassed']is False and x['playwright']=='1.62.1'and x['signals']=={'errors':[],'external':[],'http':[]},'actual old absent only, no unexpected errors/network')
 need(receipt['schema']=='tria-r98-studio-glb-readiness-independent-v1'and receipt['result']=='old'and receipt['actualTargetPassed'] is False and receipt['rawFiles']==261 and receipt['rawBrowserFiles']==216 and receipt['native']['rawFiles']==45 and receipt['native']['cases']==23 and receipt['native']['rows']==9 and receipt['desiredNativeLog'] is None and receipt['noJs']==2,'complete frozen old native and browser exact guard')
 need({k:x['source'][k]for k in host}==host and x['source']==receipt['source']and receipt['built']==origin['studio']and receipt['wires']==x['wires'],'actual prior build versus current observer and exact four authored wires')
 need(len(x['lanes'])==len(receipt['lanes'])==2 and len(x['noJs'])==2,'actual both lanes')
 for l,v,view in zip(x['lanes'],receipt['lanes'],VIEWS,strict=True):
  need(l['view']==v['view']==view and l['want'] is v['nativeReadiness'] is False and list(l['caps'])==BROWSERS and v['rows']==28 and v['rawFiles']==108 and v['actualDeniedActivations']==5 and v['actualWholeDownloads']==2 and v['busyUIOnly'] is v['oldLegacyAndNoMutation'] is True and l['downloadCount']==2,'full healthy old reference '+view)
  need(all(row['state']['target']['method'] is False and row['state']['target']['readbacks'] is None for row in l['caps'].values()),'genuine old absent exact readiness API and specific status '+view)
  need(l['ids']==v['ids']and l['freshIds']==v['freshIds'],'actual native browser identities')
 for v,view in zip(x['noJs'],VIEWS,strict=True):need(v['view']==view and v['treeHidden'] is v['skipHidden'] is True,'actual no-JS legacy unready '+view)
 need(nl.count(b'R98_GLB_NATIVE_CASE ')==23 and nl.count(b'R98_GLB_NATIVE_SHOT ')==9 and len(re.findall(rb'test result: ok\. 2 passed; 0 failed;',nl))==1,'genuine native two reference tests and twenty-three cases, nine rendered rows')
 seen={n.relative_to(E).as_posix():pair(read(n))for k in ('raw','native')for n in (E/k).iterdir()}
 need(set(seen)==RAW|NATIVE and len(RAW)==216 and len(NATIVE)==45,'complete261 current native/browser raw')
 need({n:seen['raw/'+n]for n in receipt['rawBrowser']}==receipt['rawBrowser'] and set(receipt['rawBrowser'])=={n.removeprefix('raw/')for n in RAW} and {n:seen['native/'+n]for n in receipt['native']['raw']}==receipt['native']['raw'] and set(receipt['native']['raw'])=={n.removeprefix('native/')for n in NATIVE},'direct bytes frozen guard map complete')
 return {'schema':'tria-r98-studio-old-postflight-v1','source':info,'oldObservationReceipt':pair(read(E/'receipt.json')),'nativeLog':pair(nl),'browserRaw':216,'nativeRaw':45,'nativeExistingReferenceOnly':True,'actualCurrentDesktopMobile':True,'expectedMissingOnly':True,'noPriorStudioOrWebBuild':True,'raw':seen}
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=('pre','post','hard'))
 for n in ('root','base','download','pages','evidence','binding-archive'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();E=a.evidence.resolve();r,b,info,pr,pri,ip,host=source(a);binding,bb,binding_origin=prior_binding(a,pr,ip);origin,pages=prior_tar(a,b,pr,binding,bb,host)
 native_origin={'schema':'tria-r98-native-reference-origin-v1','host':host,'canonical':info['canonical'],'source':info['nativeCompilerClosure'],'nativeTestSource':info['frozen'][FIXTURE],'command':NATIVE_COMMAND,'existingReadinessReferenceOnly':True}
 vals={'source-preflight.json':info,'origin.json':origin,'prior-pages-files.json':pages,'prior-binding-origin.json':binding_origin,'expected-host.json':host,'native-origin.json':native_origin}
 for n,v in vals.items():
  if a.phase=='pre':save(E/n,v)
  else:same(E/n,v)
 for n,v in [('prior-pages-proof.json',pri),('studio-pages.build.json',bb)]:
  if a.phase=='pre':(E/n).write_bytes(v)
  else:need(read(E/n)==v,'literal prior projection and exact original binding')
 if a.phase=='pre':return
 post=current(a,info,host,origin)
 if a.phase=='post':save(E/'postflight.json',post);return
 same(E/'postflight.json',post);need(read(E/'runner.exit')==b'0\n','successful complete old runner')
 expected=RAW|NATIVE|META|{'SHA256SUMS'};actual={x.relative_to(E).as_posix():x for x in E.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==283,'complete artifact283')
 sums={}
 for l in read(E/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==282 and list(sums)==sorted(sums)and all(H(read(actual[n]))==h for n,h in sums.items()),'full282 manifest SHA')
 print('R98_STUDIO_OLD_HARD_PASS browser=216 native=45 archive=283 manifest=282 actual_prior_pages=37 native_reference_tests=2 no_prior_studio_or_web_build=1')
if __name__=='__main__':main()
