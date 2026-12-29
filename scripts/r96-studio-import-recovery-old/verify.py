"""R96 old browser-only local-import recovery observation. No native or Web/Studio build."""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,io,json,os,re,subprocess,sys,tarfile
BASE='d7da43f150bd43a88bb3b0325ce34152840814c6';BASE_TREE='db55b58e6f302ae1adfcb36ed650deeb72778d31'
BASE_PARENTS=['0731e1a952ef822f22d5fb06f9b22034133d00d1','7e6af450d0ca9b3cb2981cd956347fc719072e8a'];PR_RUN=52600479290
CANON='7b95a74b82483605d5a48d68efc9426ca6cbc601';CANON_TREE='2d93a058a61005eedf65e9984d922b32a26387ca'
D='scripts/r96-studio-import-recovery-old';T='scripts/r96-studio-import-recovery';SOURCE=D+'/source-pins.json';PRIOR=D+'/prior-pages-proof.json';BINDING=D+'/prior-studio-pages.build.json'
INPUT={'count':301,'sha256':'fc6d6f9702337798f67c9b995e96a28f024a24e850b5b31de9cba105a09bb76d'}
FROZEN={T+'/browser.cjs':{'bytes':29528,'sha256':'60538680d57506ae8b035198285ef61e4b0d86509c6227b8577f4778407165b5'},T+'/fixtures.json':{'bytes':3969,'sha256':'519dc019cf78967dde6b6c77798138fae91778a81b4595e8306093e3edabcf48'},T+'/verify-recovery.py':{'bytes':25350,'sha256':'5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be'}}
PRODUCT={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','apps/studio/src/r75_local_gltf_pair_tests.rs'}
WIR={'R75Geometry.bin':{'bytes':78,'sha256':'e876dec40fd7f3b7991064d737a04605e414b5dc89869dfded688db4242fd22a'},'r75-embedded.glb':{'bytes':1264,'sha256':'86056c2dc0245990b4bc6cb02f964f784f6405a10c31bb2eec57a426247c3004'},'r75-paired.gltf':{'bytes':1180,'sha256':'030a145c192c96ce65ebbb3e697c10cb05315d543db137998843aa67258a1eb6'}}
ROWS=['local','selected','edited','anchor','missing','timeout','other-tab','export','cancel','wrong','paired','short','short-timeout','dismissed','final'];NO_GLB={'paired','short','short-timeout','dismissed'};NO_BRANCH=NO_GLB|{'local','final'}
VIEWS=('desktop','mobile')
RAW={f'raw/{v}-{n}.{e}'for v in VIEWS for n in ROWS for e in ('rgba','json','tree.json')}|{f'raw/{v}-{n}.glb'for v in VIEWS for n in ROWS if n not in NO_GLB}|{f'raw/{v}-{n}.branch.glb'for v in VIEWS for n in ROWS if n not in NO_BRANCH}|{f'raw/{v}-whole.download.glb'for v in VIEWS}
META={'source-preflight.json','prior-pages-proof.json','prior-pages-files.json','studio-pages.build.json','expected-host.json','origin.json','node.txt','npm.txt','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','postflight.json','runner.exit'}
assert len(RAW)==132 and len(META)==17
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(v,m):assert v,m
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def read(p):need(p.is_file()and not p.is_symlink()and p.resolve()==p,'exact regular '+str(p));return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def track(r,n):b=read(r/n);need(b==git(r,'show','HEAD:'+n),'exact tracked '+n);return b
def raw_commit(r,c,t,parents):
 b=git(r,'cat-file','commit',c);head=b.split(b'\n\n',1)[0].splitlines()
 need(head[0]==b'tree '+t.encode() and [x.decode()[7:]for x in head if x.startswith(b'parent ')]==parents and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'exact raw commit '+c)
def save(p,d):
 with p.open('x',encoding='utf-8')as f:json.dump(d,f,sort_keys=True,indent=2);f.write('\n')
def same(p,d):need(read(p)==(json.dumps(d,sort_keys=True,indent=2)+'\n').encode(),'literal receipt '+p.name)
def source(a):
 r,b=(x.resolve()for x in (a.root,a.base));need(r!=b and not git(r,'status','--porcelain','--untracked-files=no')and not git(b,'status','--porcelain','--untracked-files=all'),'distinct clean current tests/prior build source')
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(c==os.environ['GITHUB_SHA'],'actual helper source');raw_commit(r,c,t,[CANON]);raw_commit(r,CANON,CANON_TREE,[BASE]);raw_commit(b,BASE,BASE_TREE,BASE_PARENTS)
 need(git(b,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASE_TREE],'exact accepted build source')
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];need(run>PR_RUN and attempt>0 and job=='r96-studio-old','fresh old browser host, distinct from prior Pages')
 pinb=track(r,SOURCE);pin=strict(pinb);need(pin['schema']=='tria-r96-studio-old-source-pins-v1' and pin['acceptedMain']=={'commit':BASE,'tree':BASE_TREE}and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}and pin['studioCompilerClosure']==INPUT and pin['frozen']==FROZEN and pin['noNativeOrStudioOrWebBuild']is True,'exact bound source pins')
 need(set(pin['product'])==PRODUCT,'exact relevant accepted product paths')
 for n,x in FROZEN.items():bb=track(r,n);need(pair(bb)==x and bb==git(r,'show',CANON+':'+n),'literal frozen owner path '+n)
 for n,x in pin['product'].items():bb=track(b,n);need(pair(bb)==x and bb==track(r,n)==git(r,'show',CANON+':'+n)==git(r,'show',BASE+':'+n),'literal current and accepted prior product '+n)
 pri=track(r,PRIOR);pr=strict(pri);bb=track(r,BINDING);binding=strict(bb)
 need(pair(pri)==pin['priorProof']and pair(bb)==pin['priorBinding'],'exact public minimized projection and literal binding')
 need(pr['schema']=='tria-r96-prior-accepted-r95-pages-public-proof-v1'and pr['source']==pin['acceptedMain']and pr['run']==PR_RUN and pr['build']=='success'and pr['deploy']=='success','prior genuine accepted main Pages')
 need(pr['sourceClosure']==INPUT and pr['actual']=={'archiveCRC':6684,'manifestRows':6599,'manifests':31,'frozenGuards':34,'pureTests':73,'historicalRaw':5393,'priorPrRaw':6116,'studioRaw':723,'liveFiles':37,'allHistoricalRawLiteral':True,'sameTreePrRawLiteral':True,'allScopedStudioRawLiteral':True,'allLiveLiteral':True},'complete exact prior actual admitted')
 need(pr['priorPr']=={'stream':{'bytes':2490408,'sha256':'c61ec2db7ae03ea7808b87b6bfcbcd37e75acfe3d1151ca2f240de72b82622e3'},'guards':{'bytes':294349,'sha256':'b967fe5d3e83932b093e9545af506072b08975d2c2b1d8ec45b8832dbed9b569'}},'exact prior actual PR proof')
 need(type(pr['buildJob'])is int and type(pr['deployJob'])is int and all(type(pr[k]['id'])is int for k in ('browserArtifact','deploymentArtifact')),'actual prior provider identities')
 need(set(pr['originalIndependent'])=={'stream','guards','liveCheckpoint','rootLiveReceipt'} and all(type(x['bytes'])is int and x['bytes']>0 and re.fullmatch('[0-9a-f]{64}',x['sha256'])for x in pr['originalIndependent'].values()),'private original hashes, public projection only')
 need(pr['publicProjectionOnly']is True and pr['originalIndependentReceiptsNotRereadOnHost']is True and pr['originalProviderOuterZipNotRereadOnHost']is True,'precise prior evidence scope')
 need(pr['priorStudioBinding']==pair(bb)and len(pr['pages'])==37 and len(pr['studioRaw'])==723 and sum(n.startswith('native/')for n in pr['studioRaw'])==59 and sum(n.startswith('raw/')for n in pr['studioRaw'])==664,'exact prior full Pages and previous Studio physical digest map')
 need(pr['r75Wires']=={f'pages-browser-evidence/studio-local-pair/native/{n}':x for n,x in WIR.items()},'exact previously admitted prior R75 physical fixture wires')
 live=pr['liveRows'];need(len(live)==37 and len({x['name']for x in live})==37 and {x['name']:{'bytes':x['actual_bytes'],'sha256':x['actual_sha256']}for x in live}==pr['pages'],'all37 previous independently admitted live rows')
 for x in live:need(x['literal']is True and x['status']==200 and x['actual_bytes']==x['expected_bytes'] and x['actual_sha256']==x['expected_sha256'] and x['url']==x['final_url']=='https://onourimpram.github.io/tria-rs/'+x['name'],'prior live exact public URL')
 sys.path.insert(0,str(b/'scripts'))
 from artifact_inputs import input_snapshot
 listed=lambda z:git(z,'ls-files','-z').decode().rstrip('\0').split('\0')
 ip=input_snapshot(b,listed(b),'studio');cip=input_snapshot(r,listed(r),'studio');need(ip==cip==binding['inputs']and len(ip['files'])==INPUT['count']and ip['sha256']==INPUT['sha256'],'exact unchanged whole301 Studio compiler closure, no build')
 for n,h in ip['files'].items():bb0=track(r,n);need(H(bb0)==h and bb0==track(b,n)==git(r,'show',CANON+':'+n),'complete unchanged compiler source '+n)
 host={'commit':c,'tree':t,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':run,'attempt':attempt,'job':job}
 info={'schema':'tria-r96-studio-old-source-preflight-v1','host':host,'canonical':pin['canonical'],'acceptedMain':pin['acceptedMain'],'inputCount':INPUT['count'],'inputSha256':INPUT['sha256'],'frozen':FROZEN,'sourcePin':pair(pinb),'priorProofPin':pair(pri),'priorBindingPin':pair(bb),'literalAll301StudioCompilerInputs':True,'noNativeOrStudioOrWebBuild':True}
 return r,b,info,pr,pri,binding,bb,host
def prior_tar(a,b,pr,binding,bb,host):
 p=a.pages.resolve();download=a.download.resolve();need({x.name for x in download.iterdir()}=={'artifact.tar'},'exact one prior extracted provider artifact')
 raw=read(download/'artifact.tar');need(pair(raw)==pr['deploymentTar'],'exact previous accepted deployment inner TAR')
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
 origin={'schema':'tria-r96-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':PR_RUN,'attempt':1,'job':'build'},'studio':built}
 pages={'schema':'tria-r96-studio-old-prior-pages-files-v1','host':host,'actualPriorTar':pair(raw),'files':{n:pair(v)for n,v in files.items()},'directories':sorted(dirs),'priorStudio':built,'exact35StaticSourceFiles':True,'noNativeOrStudioOrWebBuild':True}
 return origin,pages
def current(a,info,host,origin):
 E=a.evidence.resolve();need(read(E/'actual.exit')==b'1\n'and read(E/'guard.exit')==b'0\n'and not read(E/'actual.stderr')and not read(E/'guard.stderr'),'actual observer expected exit1 only, guard zero')
 need(read(E/'node.txt')==b'v24.22.3\n'and read(E/'npm.txt')==b'11.19.1\n'and read(E/'pure.log')==b'R96 parser-only: exact authored paired-wire binary and unsafe IDs; no browser or product claim.\n','actual pinned tools and pure guard smoke')
 raw=read(E/'actual.json');x=strict(raw);receipt=strict(read(E/'receipt.json'))
 need(x['schema']=='tria-r96-studio-import-recovery-v1'and x['targetPassed']is False and x['playwright']=='1.62.1'and x['signals']=={'errors':[],'external':[],'http':[]},'actual old absent only, no unexpected errors/network')
 need(receipt['classification']=='observed_missing_persistent_import_recovery'and receipt['allExact']is True and receipt['actualTargetLanes']==0 and receipt['browserEvidenceFiles']==132 and receipt['noJs']==2 and receipt['raw']==pair(raw),'exact frozen current old receipt')
 need({k:x['source'][k]for k in host}==host and x['source']==receipt['source']and receipt['studio']==origin['studio']and x['wires']==receipt['wires']==WIR,'actual prior build versus current browser host')
 need(len(x['lanes'])==len(receipt['views'])==2 and len(x['noJs'])==2,'complete both actual lanes')
 for l,v,view in zip(x['lanes'],receipt['views'],VIEWS,strict=True):
  need(l['view']==v['view']==view and l['want']is v['actualTarget']is v['desiredRetryDismiss']is False and list(l['caps'])==ROWS and l['chooserCount']==v['actualChoosers']==7 and l['downloadCount']==v['actualDownloads']==1 and v['atomicFailedLoads']==3 and v['actualNoticeTimeouts']==2 and v['rawFiles']==66 and v['oldHealthyWholeExportAndHistory']is v['rawAtomicSceneAndBranch']is True,'actual old healthy full scope '+view)
  need(all(row['state']['target']['counts']==[0,0,0,0]for row in l['caps'].values())and l['actions']['dismiss']is None,'genuine rendered old missing only '+view)
  need(v['nativeIds']==l['ids']and v['freshPairIds']==l['fresh']and v['freshFinalIds']==l['last'],'exact real native IDs through browser '+view)
  allids=l['ids']+l['fresh']+l['last'];need(len(allids)==6 and allids==sorted(set(allids))and all(type(i)is int and 0<i<2**53 for i in allids),'actual unique current IDs')
 for v,view in zip(x['noJs'],VIEWS,strict=True):need(v['view']==view and v['counts']==[0,0,0,0]and v['hidden']==[True]*4,'actual no-JS absent '+view)
 seen={n.relative_to(E).as_posix():pair(read(n))for n in (E/'raw').iterdir()};need(set(seen)==RAW,'exact all132 current browser raw files')
 current={'schema':'tria-r96-studio-old-postflight-v1','source':info,'oldObservationReceipt':pair(read(E/'receipt.json')),'browserRaw':132,'actualCurrentDesktopMobile':True,'expectedMissingOnly':True,'noNativeOrStudioOrWebBuild':True,'raw':seen}
 return current
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=('pre','post','hard'))
 for n in ('root','base','download','pages','evidence'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();E=a.evidence.resolve();r,b,info,pr,pri,binding,bb,host=source(a);origin,pages=prior_tar(a,b,pr,binding,bb,host)
 vals={'source-preflight.json':info,'origin.json':origin,'prior-pages-files.json':pages,'expected-host.json':host}
 for n,v in vals.items():
  if a.phase=='pre':save(E/n,v)
  else:same(E/n,v)
 for n,v in [('prior-pages-proof.json',pri),('studio-pages.build.json',bb)]:
  if a.phase=='pre':(E/n).write_bytes(v)
  else:need(read(E/n)==v,'literal copied prior projection/binding')
 if a.phase=='pre':return
 post=current(a,info,host,origin)
 if a.phase=='post':save(E/'postflight.json',post);return
 same(E/'postflight.json',post);need(read(E/'runner.exit')==b'0\n','successful complete old runner')
 expected=RAW|META|{'SHA256SUMS'};actual={x.relative_to(E).as_posix():x for x in E.rglob('*')if x.is_file()or x.is_symlink()};need(set(actual)==expected and len(actual)==150,'complete artifact150')
 sums={}
 for l in read(E/'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_.\-/]+)',l);need(m and m[2]not in sums,'exact manifest row');sums[m[2]]=m[1]
 need(set(sums)==expected-{'SHA256SUMS'}and len(sums)==149 and list(sums)==sorted(sums)and all(H(read(actual[n]))==h for n,h in sums.items()),'full149 manifest SHA')
 print('R96_STUDIO_OLD_HARD_PASS browser=132 native=0 archive=150 manifest=149 actual_prior_pages=37 no_new_build=1')
if __name__=='__main__':main()
