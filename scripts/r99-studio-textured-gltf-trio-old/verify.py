"""R99 genuine historical deployed source and one fresh selected native reference. No provider/download/build by this verifier."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,io,json,os,re,subprocess,sys,tarfile,zipfile,stat
BASE='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6';BASE_TREE='acf18318eb029c753c62fce635bb7348dee7d4f6';BASE_PARENTS=['461e4883af1b18bb211d16abf94818899ffabd11','098b16a45be88902898a82ba35cb9a5962af7d13'];PR_RUN=52704164308
CANON='5134efd9b883f93dea8a60bb6629c37dfccf39ee';CANON_TREE='3c7f7c348218fc70bccb0d522f438f1f5fbedce0'
D='scripts/r99-studio-textured-gltf-trio-old';T='scripts/r99-studio-textured-gltf-trio';SOURCE=D+'/source-pins.json';PRIOR=D+'/prior-pages-proof.json';LEDGER='scripts/r99-old-root/main-independent-ledger.json'
INPUT={"count":318,"sha256":"1ed3ca2782dfc32041416685e5e8e18dd59e662420f8511bd48879bceb22f6f9"};BINDING={"bytes":37892,"sha256":"d5705f8286a6301d7e15f4d4140785fd46c28c780cf8623d166168890b0ba4b9"};BROWSER_ORIGINAL={"bytes":173758232,"id":18221982523,"sha256":"be21dec1e2a22123f4f0e4207f9a246c2ed59aa32f99eb124284e0fff222c375"};DEPLOY_ORIGINAL={"bytes":2917623,"id":18222457692,"sha256":"243d3e96a4c950a7ea6cb776ddc3cb962edee04842fb81abb8f6bf365ecacc2e"}
PRIOR_PIN={'bytes':235598,'sha256':'bd7ec42a5a4b3987544b7598b63f55e5043e673a12bf5190486c37c08555e212'}
CURRENT_INPUT={"count":324,"sha256":"0054d50a83a20bb3f8bb3a1b664b1433a00a541f571ddcefbac152d0ff32ae9b"}
ADDED_INPUTS={"apps/studio/src/r99_textured_gltf_trio_tests.rs":"0de35cc4269f2bf6429a24b18a8e11152fb815edd2a8b25bf4b83f7781c45454","crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs":"c0400fedfdf00b4f791c96bec5273278854880abd0b60dc13d9c8538d7929764","crates/tria-render/src/r99_local_light_list_tests.rs":"d111d43e20a1265e7259337d95fe3d5b0c357c4602cfc4abc88f0a392b7b95f5","crates/tria-render/tests/r99_local_light_list_support/mod.rs":"e8730a97389c7077f0a89480aa83bf6eec94cc189e00a5a7f4deb5f911c92bfc","crates/tria-scene/src/scene/r99_hierarchy_controls.rs":"5b49a662858b2440884184e664e7fc025e1389685a4e46f426ad9a552386532f","crates/tria-scene/src/scene/r99_hierarchy_tests.rs":"79574cd7ff5030171a0700163124f3e03ccc1287926d0d2cb1786271d2c13b18"}
CFG_EDITS={"apps/studio/src/lib.rs":{"afterSha256":"1e6e68e648292be1369b582cff661ab6611698a57354578bb984639fbd03cacc","beforeSha256":"25dae7d16202f9a75876bfc173dc57d54ad5d655da9ce3d7a4fe6bcc34428dab","insertions":[{"literal":"\n#[cfg(test)]\nmod r99_textured_gltf_trio_tests;\n","oldOffset":129363}]},"crates/tria-geometry/src/bvh/closest_surface.rs":{"afterSha256":"f313b7aa2af97cf96103b8cc8fee97b74e17515ed45e36c463835cfa9a186fd9","beforeSha256":"39ec4f32f3481db9b53741957956bacaaea3ae5f63eb9abedbb727c0d3813cbe","insertions":[{"literal":"#[cfg(test)]\nstd::thread_local! {\n    static R99_PROJECTION_COUNT: core::cell::Cell<usize> = const { core::cell::Cell::new(0) };\n}\n\n","oldOffset":10123},{"literal":"    #[cfg(test)]\n    R99_PROJECTION_COUNT.with(|count| count.set(count.get() + 1));\n","oldOffset":10203},{"literal":"\n#[cfg(test)]\n#[path = \"r99_closest_surface_pruning_tests.rs\"]\nmod r99_closest_surface_pruning_tests;\n","oldOffset":21376}]},"crates/tria-render/src/raster.rs":{"afterSha256":"68cc847bb6bb8d60827aa3349df7aa6bf25513b8ea903c607f67602a7dd6ebb8","beforeSha256":"6547163c78faed297e5875cdb6d35bdce2b7b3a1114257830593899875984d79","insertions":[{"literal":"        #[cfg(test)]\n        if TRACK_LOCAL {\n            r99_local_light_list_tests::visit(0);\n        }\n","oldOffset":66576},{"literal":"        #[cfg(test)]\n        if TRACK_LOCAL {\n            r99_local_light_list_tests::visit(1);\n        }\n","oldOffset":67697},{"literal":"                #[cfg(test)]\n                if TRACK_LOCAL {\n                    r99_local_light_list_tests::visit(2);\n                }\n","oldOffset":67916},{"literal":"\n#[cfg(test)]\n#[path = \"r99_local_light_list_tests.rs\"]\nmod r99_local_light_list_tests;\n","oldOffset":298568}]},"crates/tria-scene/src/scene.rs":{"afterSha256":"84418b7b4c436a7a59205211aecc0112242b5e8d2f7c31ff1a1a4d79a59bc1f5","beforeSha256":"c9bdbb4b48328180be58f805d9f079a351b87d5826b4ae03f5db589aa35c1a7c","insertions":[{"literal":"\n#[cfg(test)]\nmod r99_hierarchy_controls;\n\n#[cfg(test)]\nmod r99_hierarchy_tests;\n","oldOffset":38926}]}}
FIXTURE='apps/studio/src/r99_textured_gltf_trio_tests.rs';LIB='apps/studio/src/lib.rs';SUFFIX=b'\n#[cfg(test)]\nmod r99_textured_gltf_trio_tests;\n'
PRODUCT=set(["apps/studio/index.html","apps/studio/src/lib.rs","apps/studio/src/browser.rs","crates/tria/src/export.rs","crates/tria/src/import.rs","crates/tria-assets/src/lib.rs","crates/tria-assets/src/gltf/mod.rs","crates/tria-assets/src/gltf/raw.rs","crates/tria-assets/src/gltf/material.rs"]);ADJACENT=set(["scripts/r75-studio-local-pair/pair-browser.cjs","scripts/r75-studio-local-pair/verify-pair.py","apps/studio/src/r75_local_gltf_pair_tests.rs","scripts/r96-studio-import-recovery/browser.cjs","scripts/r96-studio-import-recovery/verify-recovery.py","scripts/r96-studio-import-recovery/fixtures.json","scripts/r97-studio-history-preview/browser.cjs","scripts/r97-studio-history-preview/verify-history-preview.py","scripts/r97-studio-history-preview/fixtures.json","apps/studio/src/r97_history_preview_tests.rs","scripts/r98-studio-glb-readiness/browser.cjs","scripts/r98-studio-glb-readiness/verify.py","scripts/r98-studio-glb-readiness/fixtures.json","scripts/r98-studio-glb-readiness/desired-native.rs.txt","apps/studio/src/r98_glb_readiness_tests.rs","apps/studio/src/r98_glb_readiness_desired_tests.rs"])
FROZEN={FIXTURE,T+'/browser.cjs',T+'/fixtures.json',T+'/verify.py',T+'/desired-native.rs.txt'}
NATIVE_COMMAND=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r99_textured_gltf_trio_tests::','--','--nocapture','--test-threads=1']
BROWSERS='local selected edited anchor legacy-triple legacy-image legacy-cancel legacy-pair legacy-embedded legacy-json legacy-glb-denied final-static selected2 edited2 anchor2'.split()
TEXTURED={'legacy-pair','legacy-embedded','legacy-json','legacy-glb-denied'};UNSELECTED=TEXTURED|{'local','final-static'}
VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in BROWSERS for e in ('rgba','json','tree.json','packet.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in BROWSERS if n not in TEXTURED}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in BROWSERS if n not in UNSELECTED}|{f'raw/{v}-legacy.download.json'for v in VIEWS}
NATIVE={'native/'+n for n in ('r99-textured-trio.gltf','r99-textured-pair.gltf','r99-textured-embedded.gltf','R99Geometry.bin','R99Texture.png','old-denial.txt')}|{f'native/{n}.{e}'for n in ('direct-external','direct-embedded')for e in ('rgba','depth')}|{f'native/{n}.{e}'for n in ('old-pair','old-embedded','old-before','old-after')for e in ('rgba','depth','json','tree.json','omissions.txt')}
META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','prior-binding-origin.json','studio-pages.build.json','expected-host.json','origin.json','native-origin.json','native.log','native.exit','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit'}
assert len(RAW)==162 and len(NATIVE)==30 and len(META)==21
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
def cfg_forward_inverse(before,edit):
 if edit is None:return before
 need(set(edit)=={'beforeSha256','afterSha256','insertions'}and H(before)==edit['beforeSha256'],'exact original compiler file for admitted cfg edits')
 parts=[];past=0;added=0;inverse=[]
 for v in edit['insertions']:
  need(set(v)=={'oldOffset','literal'}and type(v['oldOffset'])is int and past<=v['oldOffset']<=len(before)and isinstance(v['literal'],str),'exact admitted strictly ordered byte offsets')
  off=v['oldOffset'];literal=v['literal'].encode()
  need(literal and literal.lstrip().startswith(b'#[cfg(test)]')and (not inverse or off>past),'only exact nonempty literal cfg(test) insertion')
  parts.extend((before[past:off],literal));inverse.append((off+added,literal));added+=len(literal);past=off
 parts.append(before[past:]);after=b''.join(parts);need(H(after)==edit['afterSha256'],'exact admitted cfg forward SHA')
 rev=after
 for off,literal in reversed(inverse):
  need(rev[off:off+len(literal)]==literal,'literal inverse insertion span');rev=rev[:off]+rev[off+len(literal):]
 need(rev==before,'exact complete cfg inverse')
 return after
def source(a):
 r,b=(x.resolve()for x in (a.root,a.base));need(r!=b and not git(r,'status','--porcelain','--untracked-files=no')and not git(b,'status','--porcelain','--untracked-files=all'),'distinct clean current tests/prior build source')
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(c==os.environ['GITHUB_SHA'],'actual helper source');raw_commit(r,c,t,[CANON]);raw_commit(r,CANON,CANON_TREE,[BASE]);raw_commit(b,BASE,BASE_TREE,BASE_PARENTS)
 need(git(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASE_TREE],'exact admitted prior main checkout')
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>PR_RUN and attempt>0 and job=='r99-studio-old','separate actual current observer')
 pinb=track(r,SOURCE);pin=strict(pinb)
 need(pin['schema']=='tria-r99-studio-old-source-pins-v1'and pin['acceptedMain']==dict(commit=BASE,tree=BASE_TREE)and pin['canonical']==dict(commit=CANON,tree=CANON_TREE,parent=BASE)and pin['priorCompilerClosure']==INPUT and pin['noPriorStudioOrWebBuild']is True,'exact bound source')
 adds=pin['integratedTestInputs'];edits=pin['integratedCfgEdits'];livec=pin['nativeCompilerClosure'];need(adds==ADDED_INPUTS and edits==CFG_EDITS and livec==CURRENT_INPUT and adds[FIXTURE]==pin['frozen'][FIXTURE]['sha256']and edits[LIB]['insertions']==[{'oldOffset':129363,'literal':SUFFIX.decode()}],'exact root-approved six additions, four instrumented cfg files, old318/current324 and own suffix')
 need(set(pin['product'])==PRODUCT and set(pin['adjacent'])==ADJACENT and set(pin['frozen'])==FROZEN and pair(track(r,LEDGER))==pin['rootLedger'],'all exact prior/own and root pins')
 for n,x in pin['frozen'].items():
  bb=track(r,n);need(pair(bb)==x and bb==git(r,'show',CANON+':'+n),'literal frozen owner path '+n)
 for n,x in {**pin['product'],**pin['adjacent']}.items():
  bb=track(b,n);need(pair(bb)==x and bb==git(b,'show',BASE+':'+n),'literal prior accepted source')
  want=bb+SUFFIX if n==LIB else bb;need(track(r,n)==want==git(r,'show',CANON+':'+n),'only registration suffix, retained product and adjacent '+n)
 pri=track(r,PRIOR);pr=strict(pri);need(pair(pri)==pin['priorProof']==PRIOR_PIN,'exact admitted public prior projection')
 need(pr['schema']=='tria-r99-prior-accepted-r98-pages-public-proof-v1'and pr['source']==pin['acceptedMain']and pr['run']==PR_RUN and pr['buildJob']==163110470644 and pr['deployJob']==163119383209 and pr['build']==pr['deploy']=='success','exact prior accepted origin')
 need(pr['sourceClosure']==INPUT and pr['browserArtifact']==BROWSER_ORIGINAL and pr['deploymentArtifact']==DEPLOY_ORIGINAL and pr['priorStudioBinding']==BINDING,'exact prior artifact and closure identity')
 need(pr['actual']=={"allLiveLiteral":True,"archiveCRC":7712,"hostedDistinctScopes":37,"hostedFrozenGuards":35,"liveFiles":37,"manifestRows":7624,"manifests":34,"newR98Raw":261,"priorMainFullReceiptAdmitted":True,"priorPRRawLiteralDigestMatches":7090,"priorPrOriginalNotReread":True,"pureTests":76,"rootCurlFollowedRedirects":True,"rootHttpFinalStatusAndUrlNotCaptured":True},'complete exact prior archived/hosted/live scoped evidence')
 need(pr['publicProjectionOnly']is pr['originalIndependentReceiptsNotRereadOnHost']is pr['priorDeploymentOuterZipNotRereadOnHost']is pr['priorBrowserOriginalWillBeRestoredForBindingOnly']is True,'precise prior physical reread limits')
 counts={'r75':66,'r96':132,'r97':581,'r98':261};scopes={'r75':'studio-local-pair','r96':'studio-import-recovery','r97':'studio-history-preview','r98':'studio-glb-readiness'}
 need(set(pr['retainedRaw'])==set(counts)and len(pr['pages'])==37,'prior exact retained scopes and site')
 for k,n in scopes.items():need(len(pr['retainedRaw'][k])==counts[k]and all(x.startswith('pages-browser-evidence/'+n+'/raw/')or x.startswith('pages-browser-evidence/'+n+'/native/')for x in pr['retainedRaw'][k]),'exact admitted prior raw scope '+k)
 need(set(pr['live'])==set(pr['pages'])and len(pr['live'])==37,'all37 prior actual root live files')
 for n,x in pr['live'].items():need(x['expected']==x['actual']==pr['pages'][n]and x['rootCurlExit']==0 and x['literalMatch']is True and x['requestedURL']=='https://onourimpram.github.io/tria-rs/'+n,'prior actual requested URL, literal physical bytes, no HTTP final status claim')
 sys.path.insert(0,str(b/'scripts'));from artifact_inputs import input_snapshot
 listed=lambda z:git(z,'ls-files','-z').decode().rstrip('\0').split('\0')
 ip=input_snapshot(b,listed(b),'studio');cip=input_snapshot(r,listed(r),'studio')
 need(len(ip['files'])==INPUT['count']and ip['sha256']==INPUT['sha256']and len(cip['files'])==livec['count']and cip['sha256']==livec['sha256']and set(cip['files'])==set(ip['files'])|set(adds),'exact final integrated current reference closure')
 need([n for n in ip['files']if ip['files'][n]!=cip['files'][n]]==sorted(edits),'only exact four root-approved integrated cfg test-instrumentation files')
 for n,h in ip['files'].items():
  bb=track(b,n);need(H(bb)==h,'literal entire prior compiler closure '+n);want=cfg_forward_inverse(bb,edits.get(n));need(track(r,n)==want==git(r,'show',CANON+':'+n)and H(want)==cip['files'][n],'exact final current compiler source and literal cfg inverse '+n)
 for n,h in adds.items():need(H(track(r,n))==cip['files'][n]==h and track(r,n)==git(r,'show',CANON+':'+n),'exact root-approved integrated test input '+n)
 host=dict(commit=c,tree=t,buildCommit=BASE,buildTree=BASE_TREE,runId=run,attempt=attempt,job=job)
 info=dict(schema='tria-r99-studio-old-source-preflight-v1',host=host,canonical=pin['canonical'],acceptedMain=pin['acceptedMain'],priorCompilerClosure=INPUT,nativeCompilerClosure=livec,frozen=pin['frozen'],sourcePin=pair(pinb),priorProofPin=pair(pri),rootLedger=pin['rootLedger'],literalPriorAndCurrentCompilerInputs=True,integratedTestInputs=adds,integratedCfgEdits=edits,noPriorStudioOrWebBuild=True)
 return r,b,info,pr,pri,ip,host
def prior_binding(a,pr,ip):
 p=a.binding_archive.resolve();need(file_pair(p)=={k:BROWSER_ORIGINAL[k]for k in ('bytes','sha256')},'exact original previous browser ZIP compressed identity, retrieved once; no bulk extraction')
 with zipfile.ZipFile(p)as z:
  ii=z.infolist();need(len(ii)==len({x.filename for x in ii})==len({x.filename.casefold()for x in ii})==7712,'exact previous archive directory inventory; previous root full CRC already admitted, no claim second full stream')
  x=z.getinfo('studio-pages.build.json');need(not x.is_dir()and not x.flag_bits&1 and stat.S_IFMT(x.external_attr>>16)in(0,stat.S_IFREG)and x.file_size==BINDING['bytes'],'regular exact prior binding only')
  bb=z.read(x)
 need(pair(bb)==BINDING==pr['priorStudioBinding'],'actual exact previous binding')
 bind=strict(bb);need(bind['inputs']==ip and bind['kind']=='studio'and bind['mode']=='fresh_build'and bind['outputs']=={'dist/Tria-Studio.html':pr['priorStudio']['sha256']}and bind['embedded_wasm_sha256']==pr['priorStudio']['embeddedWasmSha256'],'actual authoritative prior compiler source/output')
 return bind,bb,{'schema':'tria-r99-prior-main-binding-origin-v1','originalBrowserArtifact':BROWSER_ORIGINAL,'readOnlyBindingMember':'studio-pages.build.json','binding':pair(bb),'originalCompressedBytesVerified':True,'bulkExtractionExecuted':False,'currentRuntimeOrCompilationExecuted':False}
def prior_tar(a,b,pr,binding,bb,host):
 p=a.pages.resolve();download=a.download.resolve();need({x.name for x in download.iterdir()}=={'artifact.tar'},'exact one prior extracted provider artifact')
 raw=read(download/'artifact.tar');need(pair(raw)==pr['deploymentTar']=={'bytes':4423680,'sha256':'663125e3e0ecaa236e3fb3b641b7314e7521a7857008a15b5e3c88243eb2c0c0'},'exact previous accepted deployment inner TAR')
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
 origin={'schema':'tria-r99-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':PR_RUN,'attempt':1,'job':'build'},'studio':built}
 pages={'schema':'tria-r99-studio-old-prior-pages-files-v1','host':host,'actualPriorTar':pair(raw),'files':{n:pair(v)for n,v in files.items()},'directories':sorted(dirs),'priorStudio':built,'exact35StaticSourceFiles':True,'noPriorStudioOrWebBuild':True}
 return origin,pages


def current(a,info,host,origin):
 E=a.evidence.resolve();need(read(E/'native.exit')==b'0\n'and read(E/'actual.exit')==b'1\n'and read(E/'guard.exit')==b'0\n'and not read(E/'actual.stderr')and not read(E/'guard.stderr'),'true old target missing exit1 only, native and guard zero')
 need(read(E/'node.txt')==b'v24.22.3\n'and read(E/'npm.txt')==b'11.19.1\n'and read(E/'pure.log')==b'R99 parser-only exact authored PNG, typed geometry and literal companion wires; no native/browser claim\n','exact tools and pure fixture parser')
 x=strict(read(E/'actual.json'));receipt=strict(read(E/'receipt.json'));nl=read(E/'native.log')
 need(x['schema']=='tria-r99-studio-textured-gltf-trio-v1'and x['targetPassed']is False and x['playwright']=='1.62.1'and x['signals']=={'errors':[],'external':[],'http':[]},'actual missing old dedicated UI/native only')
 need(receipt['classification']=='observed_missing_textured_gltf_trio'and receipt['actualTargetLanes']==0 and receipt['rawFiles']==192 and receipt['native']['nativeRawFiles']==30 and receipt['native']['nativeReferenceTests']==2 and receipt['native']['nativeDesiredTests']==0 and receipt['browser']['rawFiles']==162 and receipt['noJs']==2 and receipt['allExact']is True,'complete frozen independent native+browser guard')
 need({k:x['source'][k]for k in host}==host and x['source']==receipt['source']and receipt['studio']==origin['studio'],'exact current source and prior deployed origin')
 need(len(x['lanes'])==len(receipt['browser']['views'])==len(x['noJs'])==2,'two actual browser lanes/noJs')
 for l,v,view in zip(x['lanes'],receipt['browser']['views'],VIEWS,strict=True):
  need(l['view']==v['view']==view and l['want']is v['actualTarget']is False and list(l['caps'])==BROWSERS and v['rows']==15 and v['files']==81 and v['actualChoosers']==7 and v['actualDownloads']==1 and v['oldLiteralAtomic']is True,'complete actual old controls '+view)
  need(l['actions']['legacy-triple']['reads']==[]and l['actions']['legacy-image']['reads']==[{'name':'r99-textured-trio.gltf','bytes':1276}]and all(row['state']['trio']['method']is False and row['state']['trio']['counts']==[0,0,0]for row in l['caps'].values()),'true dedicated absence and actual legacy rejection')
 need(nl.count(b'R99_TRIO_NATIVE_REFERENCE resolver=2 embedded_resolver=0 triangles=4 texture=2x2 nearest=1 paired=1 embedded=1')==1 and nl.count(b'R99_TRIO_NATIVE_OLD_GAP pair_denied=1 single_missing=1 retained_anchor=1')==1 and len(re.findall(rb'test result: ok\. 2 passed; 0 failed;',nl))==1,'actual native reference and genuine legacy gap')
 seen={n.relative_to(E).as_posix():pair(read(n))for k in ('raw','native')for n in (E/k).iterdir()}
 need(set(seen)==RAW|NATIVE and len(seen)==192,'complete current raw inventory')
 need({n:seen['raw/'+n]for n in receipt['browser']['raw']}==receipt['browser']['raw']and set(receipt['browser']['raw'])=={n.removeprefix('raw/')for n in RAW}and {n:seen['native/'+n]for n in receipt['native']['raw']}==receipt['native']['raw']and set(receipt['native']['raw'])=={n.removeprefix('native/')for n in NATIVE},'literal physical independent guard map')
 return dict(schema='tria-r99-studio-old-postflight-v1',source=info,oldObservationReceipt=pair(read(E/'receipt.json')),nativeLog=pair(nl),browserRaw=162,nativeRaw=30,nativeExistingReferenceOnly=True,actualCurrentDesktopMobile=True,expectedMissingOnly=True,noPriorStudioOrWebBuild=True,raw=seen)
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=('pre','post','hard'))
 for n in ('root','base','download','pages','evidence','binding-archive'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();E=a.evidence.resolve();r,b,info,pr,pri,ip,host=source(a);binding,bb,binding_origin=prior_binding(a,pr,ip);origin,pages=prior_tar(a,b,pr,binding,bb,host)
 native_origin=dict(schema='tria-r99-native-reference-origin-v1',host=host,canonical=info['canonical'],source=info['nativeCompilerClosure'],nativeTestSource=info['frozen'][FIXTURE],command=NATIVE_COMMAND,existingReferenceOnly=True)
 vals={'source-preflight.json':info,'origin.json':origin,'prior-pages-files.json':pages,'prior-binding-origin.json':binding_origin,'expected-host.json':host,'native-origin.json':native_origin}
 for n,v in vals.items():
  if a.phase=='pre':save(E/n,v)
  else:same(E/n,v)
 for n,v in [('prior-pages-proof.json',pri),('studio-pages.build.json',bb)]:
  if a.phase=='pre':(E/n).write_bytes(v)
  else:need(read(E/n)==v,'literal prior projection and binding')
 if a.phase=='pre':return
 post=current(a,info,host,origin)
 if a.phase=='post':save(E/'postflight.json',post);return
 same(E/'postflight.json',post);need(read(E/'runner.exit')==b'0\n','successful complete old runner')
 expected=RAW|NATIVE|META|{'SHA256SUMS'};actual={x.relative_to(E).as_posix():x for x in E.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==214,'complete214 artifact')
 sums={}
 for l in read(E/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==213 and list(sums)==sorted(sums)and all(H(read(actual[n]))==h for n,h in sums.items()),'full213 manifest SHA')
 print('R99_STUDIO_OLD_HARD_PASS browser=162 native=30 archive=214 manifest=213 actual_prior_pages=37 native_reference_tests=2 no_prior_studio_or_web_build=1')
if __name__=='__main__':main()
