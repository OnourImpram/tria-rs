"""R97 old authoritative edit-history preview: prior committed Pages WASM and one fresh native reference."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,io,json,os,re,subprocess,sys,tarfile,zipfile,stat
BASE='a6b6d623b1d6700176c7f730949b08021e738544';BASE_TREE='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
BASE_PARENTS=['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2'];PR_RUN=52642260118
CANON='88ace41b801359808e66e1edaa4e25cb85cf5848';CANON_TREE='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
V1_HELPER='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc';V1_HELPER_TREE='f833a50fee93eec2bcf4474f76c8895723b43ff9';V1_RUN=52651776346;V1_JOB_ID=162938523132;V1_ART=18199342595
D2='scripts/r97-studio-history-preview-old-v2';V2_BROWSER=D2+'/browser.cjs';V1_SEAL=D2+'/prior-v1-partial.json'
V1_ZIP={'bytes':2989977,'sha256':'b4b1c6eeb4a5a6e7940443a55e48ee3335b144edf28ebb56965ace43b407cb57'}
V1_SEAL_PIN={'bytes':87262,'sha256':'5b68cd5369d96c174787e8898718fd6747c099ced001ebae107206c2f06093af'}
V2_BROWSER_PIN={'bytes':40060,'sha256':'833b1e9cd6e8fbbc174bb5d4ce47608b6361be08044bc61c14cd0334dd3c9398'}
D='scripts/r97-studio-history-preview-old';T='scripts/r97-studio-history-preview';SOURCE=D+'/source-pins.json';PRIOR=D+'/prior-pages-proof.json';LEDGER='scripts/r97-old-root/main-independent-ledger.json'
INPUT={'count':305,'sha256':'a946b9bdb93ec597a98cf0b1161255e53b70cf5a441c96035b0d47d117d90187'}
BINDING={'bytes':36298,'sha256':'3de3c8e062355a08548ebf2343efde4a351b6d81c58fa3465b99aa7e0894231f'}
BROWSER_ORIGINAL={'id':18195883410,'bytes':166950370,'sha256':'feac8ebd0d52b48830900fae89d1e9c6b1ab05788fb173d21b7b50e4d52de16d'}
DEPLOY_ORIGINAL={'id':18197790074,'bytes':2914316,'sha256':'0c88c3145805dabbc019b46e91263aea4fac63bc70e3c6588eba0b2dd4396e05'}
FIXTURE='apps/studio/src/r97_history_preview_tests.rs';LIB='apps/studio/src/lib.rs'
SUFFIX=b'\n#[cfg(test)]\nmod r97_history_preview_tests;\n'
PRODUCT={'apps/studio/index.html',LIB,'apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-extras/src/history.rs'}
ADJACENT={'scripts/r71-studio-edit-actions/edit-actions-browser.cjs','scripts/r71-studio-edit-actions/verify-edit-actions.py','scripts/r96-studio-import-recovery/browser.cjs','scripts/r96-studio-import-recovery/verify-recovery.py','scripts/r96-studio-import-recovery/fixtures.json'}
FROZEN={FIXTURE,T+'/browser.cjs',T+'/fixtures.json',T+'/verify-history-preview.py'}
NATIVE_COMMAND=['cargo','test','--locked','--manifest-path','apps/studio/Cargo.toml','--lib','r97_history_preview_tests::','--','--nocapture','--test-threads=1']
BROWSERS='builtin local selected draft translated renamed right-selected hidden left-again material undo-material undo-visibility redo-visibility undo-before-branch framed returned override-on override-off readback tab-only exported cancelled rejected denied unchanged-draft unchanged-apply branch empty-redo tombstone undo-tombstone-cleared undo-tombstone undo-branch undo-name undo-all empty-undo redo-translate redo-name redo-branch redo-tombstone fresh fresh-selected gizmo-ready gizmo-held gizmo-cancelled gizmo-hidden gizmo-ready2 gizmo-held2 gizmo-committed gizmo-hidden2 gizmo-undone switched'.split()
NATIVE_ROWS='initial translated named hidden material undo-material undo-visibility redo-visibility undo-before-branch read-only branch empty-redo tombstone undo-tombstone undo-branch undo-name undo-all empty-undo redo-translate redo-name redo-branch redo-tombstone fresh'.split()
NO_GLB={'builtin','switched'};NO_BRANCH=NO_GLB|{'local','hidden','tombstone','undo-tombstone-cleared','redo-tombstone','fresh','gizmo-held','gizmo-held2'}
VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in BROWSERS for e in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in BROWSERS if n not in NO_GLB}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in BROWSERS if n not in NO_BRANCH}|{f'raw/{v}-whole.download.glb'for v in VIEWS}
NATIVE={f'native/{n}.{e}'for n in NATIVE_ROWS for e in ('rgba','json','tree.json','glb')}|{'native/authored.glb'}
META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','prior-binding-origin.json','studio-pages.build.json','expected-host.json','origin.json','native-origin.json','native.log','native.exit','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit','prior-v1-reuse.json'}
assert len(BROWSERS)==51 and len(NATIVE_ROWS)==23 and len(RAW)==488 and len(NATIVE)==93 and len(META)==22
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
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(c==os.environ['GITHUB_SHA'],'actual helper source');raw_commit(r,c,t,[V1_HELPER]);raw_commit(r,V1_HELPER,V1_HELPER_TREE,[CANON]);raw_commit(r,CANON,CANON_TREE,[BASE]);raw_commit(b,BASE,BASE_TREE,BASE_PARENTS)
 need(git(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASE_TREE],'exact accepted build source')
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>V1_RUN and attempt>0 and job=='r97-studio-old-v2','fresh targeted browser-only host, distinct from prior V1 and Pages')
 pinb=track(r,SOURCE);pin=strict(pinb);need(pin['schema']=='tria-r97-studio-old-source-pins-v1' and pin['acceptedMain']=={'commit':BASE,'tree':BASE_TREE}and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}and pin['priorCompilerClosure']==INPUT and pin['nativeCompilerClosure']['count']==306 and pin['noPriorStudioOrWebBuild']is True,'exact bound source pins')
 need(set(pin['product'])==PRODUCT and set(pin['adjacent'])==ADJACENT and set(pin['frozen'])==FROZEN,'exact relevant source paths')
 need(pair(track(r,LEDGER))==pin['rootLedger'],'exact root admitted main ledger projection')
 for n,x in pin['frozen'].items():bb=track(r,n);need(pair(bb)==x and bb==git(r,'show',CANON+':'+n),'literal frozen owner path '+n)
 for n,x in {**pin['product'],**pin['adjacent']}.items():
  bb=track(b,n);need(pair(bb)==x and bb==git(b,'show',BASE+':'+n),'literal accepted previous source')
  want=bb+SUFFIX if n==LIB else bb;need(track(r,n)==want==git(r,'show',CANON+':'+n),'only literal cfg suffix; unchanged products and adjacent controls')
 pri=track(r,PRIOR);pr=strict(pri)
 need(pair(pri)==pin['priorProof']and pr['schema']=='tria-r97-prior-accepted-r96-pages-public-proof-v1'and pr['source']==pin['acceptedMain']and pr['run']==PR_RUN and pr['build']=='success'and pr['deploy']=='success','prior accepted public source projection')
 need(pr['sourceClosure']==INPUT and pr['actual']=={'archiveCRC':6830,'manifestRows':6744,'manifests':32,'hostedFrozenGuards':35,'pureTests':74,'historicalRaw':6116,'priorScopedStudioRaw':132,'priorPrRawLiteralDigestMatches':6248,'liveFiles':37,'allLiveLiteral':True,'priorPrOriginalNotReread':True,'localMainFullGuardReplayNotClaimed':True},'complete exact admitted prior actual scoped proof')
 need(pr['browserArtifact']==BROWSER_ORIGINAL and pr['deploymentArtifact']==DEPLOY_ORIGINAL and pr['priorStudioBinding']==BINDING and pr['buildJob']==162906720561 and pr['deployJob']==162915020899,'exact previous provider identities')
 need(pr['publicProjectionOnly']is True and pr['originalIndependentReceiptsNotRereadOnHost']is True and pr['priorDeploymentOuterZipNotRereadOnHost']is True,'scope of prior evidence')
 need(len(pr['pages'])==37 and len(pr['r96StudioRaw'])==132 and len(pr['r71StudioRaw'])==48,'prior deployed Pages and two adjacent actual raw scopes')
 need(all(n.startswith('pages-browser-evidence/studio-edit-actions/rgba/')for n in pr['r71StudioRaw'])and all(n.startswith('pages-browser-evidence/studio-import-recovery/raw/')for n in pr['r96StudioRaw']),'exact adjacent prefixes')
 live=pr['live'];need(set(live)==set(pr['pages'])and len(live)==37,'all37 previously actual live rows')
 for n,x in live.items():need(x['body']==x['expected']==pr['pages'][n]and x['status']==200 and x['finalUrl']=='https://onourimpram.github.io/tria-rs/'+n,'prior live literal public URL')
 sys.path.insert(0,str(b/'scripts'))
 from artifact_inputs import input_snapshot
 listed=lambda z:git(z,'ls-files','-z').decode().rstrip('\0').split('\0')
 ip=input_snapshot(b,listed(b),'studio');cip=input_snapshot(r,listed(r),'studio')
 need(len(ip['files'])==INPUT['count']and ip['sha256']==INPUT['sha256']and len(cip['files'])==306 and cip['sha256']==pin['nativeCompilerClosure']['sha256']and set(cip['files'])==set(ip['files'])|{FIXTURE},'only fixture source closure addition')
 changed=[n for n in ip['files']if ip['files'][n]!=cip['files'][n]];need(changed==[LIB],'only registered native test on existing Studio source')
 for n,h in ip['files'].items():
  bb0=track(b,n);need(H(bb0)==h,'complete exact prior compiler input')
  want=bb0+SUFFIX if n==LIB else bb0;need(track(r,n)==want==git(r,'show',CANON+':'+n)and H(want)==cip['files'][n],'complete actual native selected compiler input')
 need(H(track(r,FIXTURE))==cip['files'][FIXTURE],'actual registered test fixture exact')
 orig=track(r,T+'/browser.cjs');v2=track(r,V2_BROWSER);need(pair(v2)==V2_BROWSER_PIN and orig==git(r,'show',V1_HELPER+':'+T+'/browser.cjs'),'literal original observer and exact separately tracked V2 observer')
 old1=b" if(view==='mobile')await q.tap();else await p.keyboard.press(id==='undo-edit'?'Space':'Enter');\n";new1=b" const emptyHistoryTouch=view==='mobile'&&!render&&(id==='undo-edit'||id==='redo-edit');\n if(emptyHistoryTouch){const item=b.buttons.find(x=>x.id===id);assert(item&&item.ariaDisabled==='true'&&item.disabled===false&&item.tabIndex===0);assert.equal(id==='undo-edit'?b.undo:b.redo,false);assert(centerHit===true);await p.touchscreen.tap(rect.x+rect.w/2,rect.y+rect.h/2)}\n else if(view==='mobile')await q.tap();else await p.keyboard.press(id==='undo-edit'?'Space':'Enter');\n";old2=b" assert.equal(ev.length,1);assert.equal(ev[0].id,id);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');\n";new2=b" assert.equal(ev.length,1);assert.equal(ev[0].id,id);assert(ev[0].trusted);assert.equal(ev[0].detail===0,view==='desktop');\n if(emptyHistoryTouch)assert.equal(ev[0].pointerType,'touch');\n"
 need(orig.count(old1)==orig.count(old2)==1 and orig.replace(old1,new1).replace(old2,new2)==v2 and v2.replace(new1,old1).replace(new2,old2)==orig,'sole two-site fixture-only touch correction exact inverse')
 host={'commit':c,'tree':t,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':run,'attempt':attempt,'job':job}
 info={'schema':'tria-r97-studio-old-targeted-v2-source-preflight-v1','host':host,'priorHelper':{'commit':V1_HELPER,'tree':V1_HELPER_TREE},'actualBrowserObserver':{'path':V2_BROWSER,**pair(v2)},'noNativeRuntimeRepeated':True,'canonical':pin['canonical'],'acceptedMain':pin['acceptedMain'],'priorCompilerClosure':INPUT,'nativeCompilerClosure':pin['nativeCompilerClosure'],'frozen':pin['frozen'],'sourcePin':pair(pinb),'priorProofPin':pair(pri),'rootLedger':pin['rootLedger'],'literalPrior305AndCurrent306CompilerInputs':True,'noPriorStudioOrWebBuild':True}
 return r,b,info,pr,pri,ip,host
def prior_partial(a,r,pr,ip,host,info):
 E=a.evidence.resolve();p=a.prior_archive.resolve();need(file_pair(p)==V1_ZIP,'exact original V1 failed partial ZIP, single retrieval')
 sealb=track(r,V1_SEAL);need(pair(sealb)==V1_SEAL_PIN,'exact prior independent scoped admission');q=strict(sealb)
 oldhost={'commit':V1_HELPER,'tree':V1_HELPER_TREE,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':V1_RUN,'attempt':1,'job':'r97-studio-old'}
 need(q['schema']=='tria-r97-studio-old-v1-independent-partial-v1'and q['runId']==V1_RUN and q['jobId']==V1_JOB_ID and q['artifactId']==V1_ART and q['artifact']==V1_ZIP and q['jobLog']=={'bytes':152782,'sha256':'9c51089a285eff7c43073d66bd59367e669620b40cb245aab77a0a998053bf8f'},'exact previous provider original failure identities')
 need(q['source']['host']==oldhost and q['nativeOrigin']['host']==oldhost and q['nativeSemanticFrozenPurePass']is True and q['nativeTestPasses']==2 and q['nativeRows']==23 and q['nativeRaw']==93 and q['desktopRows']==51 and q['mobileRows']==27 and q['desktopRaw']==244 and q['mobileRaw']==132 and q['oldTargetCompleteActualNotAdmitted']is True and q['oldNativeOnlyAdmitted']is True and q['noActualBrowserMetadata']is True and q['exit']=={'native':0,'browser':2,'guard':1,'runner':1}and q['provider']=={'observerOutcome':'failure','observerContinueOnError':True,'uploadOutcome':'success','hardOutcome':'failure','wholeJobOutcome':'failure'},'original honest failure, complete existing native only')
 need(q['source']['canonical']==info['canonical']and q['source']['nativeCompilerClosure']==info['nativeCompilerClosure']and q['source']['frozen']==info['frozen']and q['source']['priorCompilerClosure']==info['priorCompilerClosure']and q['nativeOrigin']['source']==info['nativeCompilerClosure']and q['nativeOrigin']['nativeTestSource']==info['frozen'][FIXTURE]and q['nativeOrigin']['command']==NATIVE_COMMAND and q['nativeOrigin']['existingHistoryReferenceOnly']is True,'original native reference exact same source, unchanged native origin; no repeat')
 oldraw={n for n in q['members']if n.startswith('raw/')};priorrows={v:BROWSERS[:51 if v=='desktop'else 27]for v in VIEWS}
 expectedraw={n for n in RAW if any(n.startswith('raw/'+v+'-') and (n.endswith('whole.download.glb')or any(n==f'raw/{v}-{row}.{ext}'for row in rows for ext in ('rgba','json','tree.json','glb','branch.glb')))for v,rows in priorrows.items())}
 need(oldraw==expectedraw and len(oldraw)==376 and q['archiveCRC']==490 and q['manifestRows']==489 and set(q['members'])==NATIVE|oldraw|(META-{'postflight.json','prior-v1-reuse.json'})|{'SHA256SUMS'},'exact prior partial inventory and no fabricated missing rows')
 prior_native=NATIVE|{'native.log','native.exit','native-origin.json'};keep=prior_native|{'source-preflight.json','origin.json','prior-pages-files.json','prior-binding-origin.json','prior-pages-proof.json','studio-pages.build.json','expected-host.json','actual.exit','actual.json','actual.stderr','guard.exit','guard.stderr','receipt.json','runner.exit','SHA256SUMS'}
 raw={}
 with zipfile.ZipFile(p)as z:
  ii=z.infolist();need(len(ii)==len({x.filename.casefold()for x in ii})==490,'exact V1 archive directory')
  for x in ii:
   n=x.filename;need(n==PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in PurePosixPath(n).parts and not x.is_dir()and not x.flag_bits&1 and stat.S_IFMT(x.external_attr>>16)in(0,stat.S_IFREG)and n in q['members'],'safe exact regular prior member')
   v=z.read(x);need(pair(v)==q['members'][n],'exact prior actual member '+n)
   if n in keep:raw[n]=v
  need(set(x.filename for x in ii)==set(q['members']),'complete original archive490 CRC')
 sums={}
 for l in raw['SHA256SUMS'].decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact original prior manifest row');sums[m[2]]=m[1]
 need(sums=={n:v['sha256']for n,v in q['members'].items()if n!='SHA256SUMS'}and len(sums)==489 and list(sums)==sorted(sums),'original489 manifest')
 need(raw['native.exit']==b'0\n'and raw['actual.exit']==b'2\n'and raw['guard.exit']==raw['runner.exit']==b'1\n'and raw['actual.json']==raw['receipt.json']==b''and b'locator.tap: Timeout 90000ms exceeded'in raw['actual.stderr']and b'browser.cjs:264:20'in raw['actual.stderr']and b'JSONDecodeError: Expecting value: line 1 column 1 (char 0)'in raw['guard.stderr'],'actual original timeout and original empty receipt retained')
 need(strict(raw['source-preflight.json'])==q['source']and strict(raw['native-origin.json'])==q['nativeOrigin']and strict(raw['expected-host.json'])==oldhost and strict(raw['origin.json'])==q['priorPagesOrigin']and strict(raw['prior-pages-files.json'])==q['priorPagesFiles']and strict(raw['prior-binding-origin.json'])==q['priorBindingOrigin']and raw['prior-pages-proof.json']==track(r,PRIOR),'exact actual prior source and actual previous Pages provenance')
 bb=raw['studio-pages.build.json'];bind=strict(bb);bo=strict(raw['prior-binding-origin.json']);need(pair(bb)==BINDING==pr['priorStudioBinding']and bind['inputs']==ip and bind['kind']=='studio'and bind['mode']=='fresh_build'and bind['outputs']=={'dist/Tria-Studio.html':pr['priorStudio']['sha256']}and bind['embedded_wasm_sha256']==pr['priorStudio']['embeddedWasmSha256'],'exact already recovered prior compiler binding')
 need(bo=={'schema':'tria-r97-prior-main-binding-origin-v1','originalBrowserArtifact':BROWSER_ORIGINAL,'readOnlyBindingMember':'studio-pages.build.json','binding':pair(bb),'originalCompressedBytesVerified':True,'bulkExtractionExecuted':False,'currentRuntimeOrCompilationExecuted':False},'original V1 actual prior compressed binding origin; not reread on V2')
 need(strict(raw['native-origin.json'])['host']==oldhost,'never relabel archived native host')
 if a.phase=='pre':
  (E/'native').mkdir()
  for n in sorted(prior_native):(E/n).write_bytes(raw[n])
 else:
  for n in prior_native:need(read(E/n)==raw[n],'unchanged original V1 native '+n)
 reuse={'schema':'tria-r97-studio-old-targeted-v2-v1-reuse-v1','currentBrowserHost':host,'originalFailedHost':oldhost,'originalJobId':V1_JOB_ID,'originalArtifactId':V1_ART,'originalArchive':V1_ZIP,'originalIndependentSeal':V1_SEAL_PIN,'originalJobLog':q['jobLog'],'originalWholeOutcome':'failure','originalExit':q['exit'],'originalBrowserActualJsonEmpty':True,'originalFrozenGuardReceiptEmpty':True,'originalPartialBrowserRaw':376,'originalDesktopRaw':244,'originalMobileRaw':132,'originalNativeRaw':93,'nativeReferenceTests':2,'originalNativeOrigin':q['nativeOrigin'],'originalNativeMemberPins':{n:q['members'][n]for n in sorted(prior_native)},'priorOriginalBrowserCompressedRereadOnV2':False,'priorBindingRecoveredFromOriginalV1Archive':True,'nativeRuntimeRepeated':False,'priorOriginalManifestRows':489,'priorOriginalArchiveCRC':490,'newBrowserObserver':info['actualBrowserObserver']}
 return bind,bb,bo,reuse,{n:q['members'][n]for n in sorted(oldraw)}
def prior_tar(a,b,pr,binding,bb,host):
 p=a.pages.resolve();download=a.download.resolve();need({x.name for x in download.iterdir()}=={'artifact.tar'},'exact one prior extracted provider artifact')
 raw=read(download/'artifact.tar');need(pair(raw)==pr['deploymentTar']=={'bytes':4413440,'sha256':'768bc373220770796f34b5988aa209f0f90c5c2faf55fc2b54502496bffc136b'},'exact previous accepted deployment inner TAR')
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
 origin={'schema':'tria-r97-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':PR_RUN,'attempt':1,'job':'build'},'studio':built}
 pages={'schema':'tria-r97-studio-old-prior-pages-files-v1','host':host,'actualPriorTar':pair(raw),'files':{n:pair(v)for n,v in files.items()},'directories':sorted(dirs),'priorStudio':built,'exact35StaticSourceFiles':True,'noPriorStudioOrWebBuild':True}
 return origin,pages
def current(a,info,host,origin):
 E=a.evidence.resolve();need(read(E/'native.exit')==b'0\n'and read(E/'actual.exit')==b'1\n'and read(E/'guard.exit')==b'0\n'and not read(E/'actual.stderr')and not read(E/'guard.stderr'),'actual native healthy zero and browser expected exit1 only; guard zero')
 need(read(E/'node.txt')==b'v24.22.3\n'and read(E/'npm.txt')==b'11.19.1\n'and read(E/'pure.log')==b'R97 parser-only: exact fixture binary, bounded typed preview, five invalid previews rejected; no browser/native/product claim.\n','actual pinned tools and pure guard smoke')
 raw=read(E/'actual.json');x=strict(raw);receipt=strict(read(E/'receipt.json'));nl=read(E/'native.log')
 need(x['schema']=='tria-r97-studio-history-preview-v1'and x['targetPassed']is False and x['playwright']=='1.62.1'and x['signals']=={'errors':[],'external':[],'http':[]},'actual old absent only, no unexpected errors/network')
 need(receipt['schema']=='tria-r97-history-preview-independent-v1'and receipt['result']=='old'and receipt['actualTargetPassed'] is False and receipt['rawFiles']==581 and receipt['rawBrowserFiles']==488 and receipt['native']['rawFiles']==93 and receipt['native']['rows']==23 and receipt['native']['boundedBatchCoalesceAndFailure']is True and receipt['noJs']==2,'complete frozen old guard prior/current controls')
 need({k:x['source'][k]for k in host}==host and x['source']==receipt['source']and receipt['built']==origin['studio']and receipt['wire']==x['wire']=={'bytes':1312,'sha256':'23576a53471003330b7c8d57830d3fe0e49e18f5887b1cea3c8fce298e26c70f'},'actual prior build versus current browser host, exact literal native/browser authored fixture')
 need(len(x['lanes'])==len(receipt['lanes'])==2 and len(x['noJs'])==2,'actual both lanes')
 for l,v,view in zip(x['lanes'],receipt['lanes'],VIEWS,strict=True):
  need(l['view']==v['view']==view and l['want'] is v['actualPreview'] is False and list(l['caps'])==BROWSERS and v['rows']==51 and v['rawFiles']==244 and v['allCommittedCounts'] is v['legacyAndNonmutation'] is True and len(l['downloads'])==1,'full healthy old reference '+view)
  retired={'count':0,'method':False,'preview':None,'allReadbacks':None,'region':None}
  need(all(row['state']['target']==retired for row in l['caps'].values()),'genuine old missing exactly both preview method and region '+view)
  need(l['ids']==v['ids']and l['freshIds']==v['freshIds'],'actual native browser identities')
 for v,view in zip(x['noJs'],VIEWS,strict=True):need(v['view']==view and v['count']==0 and v['hidden'] is v['treeHidden'] is v['skipHidden'] is True,'actual no-JS absent '+view)
 need(nl.count(b'R97_HISTORY_NATIVE_CAP coalesced=1 batch=1 cap=2 rejected=1 reset=0')==1 and len(re.findall(rb'test result: ok\. 2 passed; 0 failed;',nl))==1,'genuine one native invocation two healthy named tests')
 seen={n.relative_to(E).as_posix():pair(read(n))for k in ('raw','native')for n in (E/k).iterdir()}
 need(set(seen)==RAW|NATIVE and len(RAW)==488 and len(NATIVE)==93,'complete 581 raw current native/browser files')
 need({n:seen['raw/'+n]for n in receipt['rawBrowser']}==receipt['rawBrowser'] and set(receipt['rawBrowser'])=={n.removeprefix('raw/')for n in RAW} and {n:seen['native/'+n]for n in receipt['native']['raw']}==receipt['native']['raw'] and set(receipt['native']['raw'])=={n.removeprefix('native/')for n in NATIVE},'direct bytes frozen guard map complete')
 current={'schema':'tria-r97-studio-old-postflight-v1','source':info,'oldObservationReceipt':pair(read(E/'receipt.json')),'nativeLog':pair(nl),'browserRaw':488,'nativeRaw':93,'nativeExistingReferenceOnly':True,'actualCurrentDesktopMobile':True,'expectedMissingOnly':True,'noPriorStudioOrWebBuild':True,'raw':seen}
 return current
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=('pre','post','hard'))
 for n in ('root','base','download','pages','evidence','prior-archive'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();E=a.evidence.resolve();r,b,info,pr,pri,ip,host=source(a);binding,bb,binding_origin,reuse,priorraw=prior_partial(a,r,pr,ip,host,info);origin,pages=prior_tar(a,b,pr,binding,bb,host)
 vals={'source-preflight.json':info,'origin.json':origin,'prior-pages-files.json':pages,'prior-binding-origin.json':binding_origin,'expected-host.json':host,'prior-v1-reuse.json':reuse}
 for n,v in vals.items():
  if a.phase=='pre':save(E/n,v)
  else:same(E/n,v)
 for n,v in [('prior-pages-proof.json',pri),('studio-pages.build.json',bb)]:
  if a.phase=='pre':(E/n).write_bytes(v)
  else:need(read(E/n)==v,'literal prior projection and exact original binding')
 if a.phase=='pre':return
 post=current(a,info,host,origin)
 differences={n:{'priorV1':v,'currentV2':post['raw'][n]}for n,v in priorraw.items()if post['raw'][n]!=v}
 if differences:
  print(json.dumps({'originalV1PartialRawDifferences':differences},sort_keys=True),file=sys.stderr);need(False,'prior376 original raw differ; no tolerance or admission')
 need(len(priorraw)==376 and len(RAW)-len(priorraw)==112,'all original376 reobserved literal and112 genuinely missing raw now completed')
 post.update({'schema':'tria-r97-studio-old-targeted-v2-postflight-v1','originalFailedV1Reuse':pair(read(E/'prior-v1-reuse.json')),'priorPartialRawLiteral':376,'newBrowserRaw':112,'nativeRuntimeRepeated':False,'priorOriginalBrowserCompressedRereadOnV2':False,'actualV2Observer':info['actualBrowserObserver']})
 if a.phase=='post':save(E/'postflight.json',post);return
 same(E/'postflight.json',post);need(read(E/'runner.exit')==b'0\n','successful complete old runner')
 expected=RAW|NATIVE|META|{'SHA256SUMS'};actual={x.relative_to(E).as_posix():x for x in E.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==604,'complete artifact604')
 sums={}
 for l in read(E/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==603 and list(sums)==sorted(sums)and all(H(read(actual[n]))==h for n,h in sums.items()),'full603 manifest SHA')
 print('R97_STUDIO_OLD_TARGETED_V2_HARD_PASS browser=488 original_partial_literal=376 new=112 native_reused=93 archive=604 manifest=603 actual_prior_pages=37 prior_original_failure_preserved=1 no_native_or_prior_studio_or_web_build=1')
if __name__=='__main__':main()
