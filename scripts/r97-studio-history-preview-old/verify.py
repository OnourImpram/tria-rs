"""R97 old authoritative edit-history preview: prior committed Pages WASM and one fresh native reference."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,io,json,os,re,subprocess,sys,tarfile,zipfile,stat
BASE='a6b6d623b1d6700176c7f730949b08021e738544';BASE_TREE='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
BASE_PARENTS=['d7da43f150bd43a88bb3b0325ce34152840814c6','54fcfb432cab0b993f15107ece9d703027d2e2b2'];PR_RUN=52642260118
CANON='88ace41b801359808e66e1edaa4e25cb85cf5848';CANON_TREE='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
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
META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','prior-binding-origin.json','studio-pages.build.json','expected-host.json','origin.json','native-origin.json','native.log','native.exit','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit'}
assert len(BROWSERS)==51 and len(NATIVE_ROWS)==23 and len(RAW)==488 and len(NATIVE)==93 and len(META)==21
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
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>PR_RUN and attempt>0 and job=='r97-studio-old','fresh old reference host, distinct from prior Pages')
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
 host={'commit':c,'tree':t,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':run,'attempt':attempt,'job':job}
 info={'schema':'tria-r97-studio-old-source-preflight-v1','host':host,'canonical':pin['canonical'],'acceptedMain':pin['acceptedMain'],'priorCompilerClosure':INPUT,'nativeCompilerClosure':pin['nativeCompilerClosure'],'frozen':pin['frozen'],'sourcePin':pair(pinb),'priorProofPin':pair(pri),'rootLedger':pin['rootLedger'],'literalPrior305AndCurrent306CompilerInputs':True,'noPriorStudioOrWebBuild':True}
 return r,b,info,pr,pri,ip,host
def prior_binding(a,pr,ip):
 p=a.binding_archive.resolve();need(file_pair(p)=={k:BROWSER_ORIGINAL[k]for k in ('bytes','sha256')},'exact original previous browser ZIP compressed identity, retrieved once; no bulk extraction')
 with zipfile.ZipFile(p)as z:
  ii=z.infolist();need(len(ii)==len({x.filename for x in ii})==len({x.filename.casefold()for x in ii})==6830,'exact previous archive directory inventory; previous root full CRC already admitted, no claim second full stream')
  x=z.getinfo('studio-pages.build.json');need(not x.is_dir()and not x.flag_bits&1 and stat.S_IFMT(x.external_attr>>16)in(0,stat.S_IFREG)and x.file_size==BINDING['bytes'],'regular exact prior binding only')
  bb=z.read(x)
 need(pair(bb)==BINDING==pr['priorStudioBinding'],'actual exact previous binding')
 bind=strict(bb);need(bind['inputs']==ip and bind['kind']=='studio'and bind['mode']=='fresh_build'and bind['outputs']=={'dist/Tria-Studio.html':pr['priorStudio']['sha256']}and bind['embedded_wasm_sha256']==pr['priorStudio']['embeddedWasmSha256'],'actual authoritative prior compiler source/output')
 return bind,bb,{'schema':'tria-r97-prior-main-binding-origin-v1','originalBrowserArtifact':BROWSER_ORIGINAL,'readOnlyBindingMember':'studio-pages.build.json','binding':pair(bb),'originalCompressedBytesVerified':True,'bulkExtractionExecuted':False,'currentRuntimeOrCompilationExecuted':False}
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
 for n in ('root','base','download','pages','evidence','binding-archive'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();E=a.evidence.resolve();r,b,info,pr,pri,ip,host=source(a);binding,bb,binding_origin=prior_binding(a,pr,ip);origin,pages=prior_tar(a,b,pr,binding,bb,host)
 native_origin={'schema':'tria-r97-native-reference-origin-v1','host':host,'canonical':info['canonical'],'source':info['nativeCompilerClosure'],'nativeTestSource':info['frozen'][FIXTURE],'command':NATIVE_COMMAND,'existingHistoryReferenceOnly':True}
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
 expected=RAW|NATIVE|META|{'SHA256SUMS'};actual={x.relative_to(E).as_posix():x for x in E.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==603,'complete artifact603')
 sums={}
 for l in read(E/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==602 and list(sums)==sorted(sums)and all(H(read(actual[n]))==h for n,h in sums.items()),'full602 manifest SHA')
 print('R97_STUDIO_OLD_HARD_PASS browser=488 native=93 archive=603 manifest=602 actual_prior_pages=37 native_reference_tests=2 no_prior_studio_or_web_build=1')
if __name__=='__main__':main()
