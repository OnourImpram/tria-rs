"""R95 exact prior accepted Pages adoption and old scoped Studio observation verification.
No Studio/Web build, no provider fetch here. Hosted downloader is separate and root owns dispatch.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import argparse,io,json,os,re,subprocess,sys,tarfile,runpy,types

BASE='0731e1a952ef822f22d5fb06f9b22034133d00d1'
BASE_TREE='fba0c244d55cec7f75e333a726ad1a1f27dfd27b'
CANON='7d15aded588f780d98c9562ab13826fd7a444203'
CANON_TREE='c26c92f4cf0bc4837676e65caf8d18ca364766fb'
V1='e0ac98b310f71cc1a9965a564c9c57d208a52043'
V1_TREE='fbc1d1b15370dd1ee43030f994654a14009f5b40'
V1_HELPER='13d5c0e9ad16fde2a9d873ceeb3236c366701212'
V1_HELPER_TREE='6079cd90dd5b9ccda58c9077bca73fd6e39859f9'
OWNER='scripts/r95-studio-imported-transform-old-v2/'
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(b):
 def rows(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=rows,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def g(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def write_json(p,v):
 assert not p.exists()
 p.write_bytes((json.dumps(v,sort_keys=True,indent=2)+'\n').encode())
def read_regular(p):
 assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
 return p.read_bytes()
def tracked(r,n):
 b=read_regular(r/n);assert b==g(r,'show','HEAD:'+n),n;return b
def source(a):
 T,B=(x.resolve() for x in (a.root,a.base))
 assert T!=B and not g(T,'status','--porcelain','--untracked-files=no') and not g(B,'status','--porcelain','--untracked-files=all')
 c,t=g(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert c==os.environ['GITHUB_SHA'] and g(T,'show','-s','--format=%P','HEAD').decode().strip()==CANON
 assert g(T,'rev-parse',CANON,CANON+'^{tree}').decode().splitlines()==[CANON,CANON_TREE]
 assert g(T,'show','-s','--format=%P',CANON).decode().strip()==V1
 assert g(T,'rev-parse',V1,V1+'^{tree}').decode().splitlines()==[V1,V1_TREE] and g(T,'show','-s','--format=%P',V1).decode().strip()==BASE
 assert g(T,'rev-parse',V1_HELPER,V1_HELPER+'^{tree}').decode().splitlines()==[V1_HELPER,V1_HELPER_TREE] and g(T,'show','-s','--format=%P',V1_HELPER).decode().strip()==V1
 fixes={'scripts/r95-studio-imported-transform/browser.cjs':({'bytes':49102,'sha256':'d5127cf305b12ee49166e4e08476b616ef4d6f56914d32ccc2435c30937bffb3'},{'bytes':49127,'sha256':'e2fc437d6183c79638fa9209d53cb2230d718734deb6e31db1aec65790720a61'}),'scripts/r95-studio-imported-transform/verify-imported-transform.py':({'bytes':40725,'sha256':'807fa859cda6e060ecfdf28fee0983103db1aeef93c48fa043dab27426ee8b5e'},{'bytes':40765,'sha256':'85130f3b65ece19df5ae26bac68a3ef03fc770a443c86c334b8da6b340485e10'})}
 assert dict((n,k)for k,n in (l.split('\t',1)for l in g(T,'diff','--name-status','--no-renames',V1,CANON).decode().splitlines()))=={n:'M'for n in fixes}
 for n,(before,after) in fixes.items():assert pair(g(T,'show',V1+':'+n))==before and pair(g(T,'show',CANON+':'+n))==pair(tracked(T,n))==after,n
 oldowner='scripts/r95-studio-imported-transform-old/'
 assert pair(g(T,'show',V1_HELPER+':'+oldowner+'source-pins.json'))=={'bytes':9708,'sha256':'697060bb879f790f15ee804ad1eecf67eea746714dbe627727eae3b167f351af'}
 assert H(g(T,'show',V1_HELPER+':scripts/r95-old-root/verify.sh'))=='86ff9826e557656ca17e5dc62cf8d84ac8c34ebfa3574665374180d7843677b4'
 assert H(g(T,'show',V1_HELPER+':scripts/r95-old-root/helper-pins.sha256'))=='53b0d6fa2ef35a50732e38abeab818a31dfa42ed6099046995ddffb480b383c6' and H(g(T,'show',V1_HELPER+':.github/workflows/ci.yml'))=='3e560ed23526b976b4221c943e51c64c3df8c7daa947f3dd70c0eede4c21a8ad'
 assert g(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASE_TREE]
 assert g(B,'show','-s','--format=%P','HEAD').decode().strip().split()==['3b525c95b7b272b73f0997abf4ec4d05ad6b2012','91f0577899ab085e36129fde8802df24066a8734']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and job=='r95-studio-old-v2' and run not in (52562774215,52577234163)
 pin=strict(tracked(T,OWNER+'source-pins.json'))
 assert pin['schema']=='tria-r95-studio-old-v2-source-pins-v1' and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':V1} and pin['v1Canonical']=={'commit':V1,'tree':V1_TREE,'parent':BASE}
 assert pin['acceptedBase']=={'commit':BASE,'tree':BASE_TREE} and pin['acceptedStudioClosure']=={'count':296,'sha256':'7431cf7a6ce8507b714b44e63cec9643234b5951ece9907fd5f1ce553514a9bf'}
 assert pin['newStudioOrWebWasmBuild'] is False and pin['oldBrowserObservationRequired'] is True and pin['oldNativeObservationRequired'] is False and pin['priorNativeActualReuseRequired'] is True
 prior=pin['priorPages']
 assert (prior['run'],prior['buildJob'],prior['deployJob'],prior['artifact'])==(52562774215,162634077466,162645764771,18162329454)
 assert prior['archive']=={'bytes':2893265,'sha256':'ebba0a0fde889197ac3f217f526ecff78d7d50d3610a911185e6eea4c802c21d'}
 assert prior['tar']=={'bytes':4382720,'sha256':'753ed0474e0c5f4d59d94377bdb3c565290269752c1fd199871bf0472533cd28'}
 assert prior['independentGuard']=={'bytes':307691,'sha256':'fa301816da41b9f7a26819ac62ca367df14b721ee00201ab9f49f1234bc7bd15'}
 assert prior['independentLiveJoin']=={'bytes':22291,'sha256':'70d410bc2244e2a32972f7bbd703710889e587171e1066de80e4d781aa766bd8'}
 assert prior['independentCheckpoint']=={'bytes':18940,'sha256':'41ff518b90ac4a8d9bbbee28220fb99400787e0de582ef6ba21e8fcd59c05f2a'}
 assert prior['independentCheckpointOriginal']=={'bytes':19028,'sha256':'9554ab59c378e655c94fd843db54eba2a8b4b3b9cb3ecc6c99b2374b3c6a45dd'}
 assert set(pin['ownerCanonicalFiles'])=={'apps/studio/src/lib.rs','apps/studio/src/r95_restore_imported_transform_tests.rs','scripts/r95-studio-imported-transform/browser.cjs','scripts/r95-studio-imported-transform/verify-imported-transform.py'}
 assert set(pin['acceptedProductFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb'}
 for n,p in pin['ownerCanonicalFiles'].items():
  raw=tracked(T,n);assert pair(raw)==p and raw==g(T,'show',CANON+':'+n),n
 for n,p in pin['acceptedProductFiles'].items():
  assert pair(tracked(B,n))==p and g(T,'show',BASE+':'+n)==(B/n).read_bytes(),n
  if n!='apps/studio/src/lib.rs':assert tracked(T,n)==g(T,'show',CANON+':'+n)==tracked(B,n),n
 pri=tracked(T,OWNER+'prior-studio-pages.build.json');assert pair(pri)==pin['priorBinding']=={'bytes':35235,'sha256':'80e42d180a0432a504b197491a76f05f73769139b37103050c03c0b703c11a5f'}
 cp=tracked(T,OWNER+'prior-pages-checkpoint.json');assert pair(cp)==prior['independentCheckpoint'];ck=strict(cp)
 assert ck['maps']['guards']['durable']=='archived-independent-guard-receipt' and ck['maps']['stream']['durable']=='archived-independent-stream-receipt' and ck['maps']['liveRootActual']['physical']=='root-verified-live-receipt'
 assert ck['checkout']==BASE and ck['tree']==BASE_TREE and ck['provider']['run']==52562774215 and ck['provider']['build']==ck['provider']['deploy']=='success'
 assert ck['provider']['deployment']=={'artifact':18162329454,**prior['archive']} and ck['provider']['deploymentTar']==prior['tar']
 ac=ck['actual'];assert ac['allCurrentGuardReceiptsLiteralReplay'] and ac['allCurrentFrozenGuards']==33 and ac['pureTestsActual']==72 and ac['newRaw405LiteralScopedOriginal']==405
 assert ac['historicalRawLiteral'] is ac['allCurrentRawAndHistoricalExact'] is ac['priorSameTreePrOriginalDirectRawRead'] is True and ac['historicalRawCompared4988']==4988 and ac['priorSameTreePrRawCompared5393']==ac['priorSameTreePrRawLiteral']==5393
 prior_guard=tracked(T,OWNER+'prior-guards-independent.actual.json');assert pair(prior_guard)==prior['independentGuard'];pg=strict(prior_guard)
 assert pg['checkout']==BASE and pg['tree']==BASE_TREE and pg['provider']['run']==52562774215 and pg['provider']['build']==pg['provider']['deploy']=='success' and pg['provider']['deploymentArtifact']==18162329454
 assert pg['all33FrozenCurrentActualGuardReplay'] is pg['all37LiveDirectDigestJoin'] is pg['historical4988RawLiteral'] is pg['sameTreePRRawDirectLiteral'] is pg['currentScoped405DirectExact'] is True
 assert pg['sameTreePRRawDirectCount']==5393 and len(pg['currentGuardReplays'])==33 and pg['currentActualPureTestsLogged']==72 and pg['currentScope423Inventory'] is True
 assert pg['preview37']==prior['all37Members']==ck['deployedFiles'] and len(pg['preview37'])==37
 rawpin=tracked(T,OWNER+'prior-scope-raw.json');assert pair(rawpin)==pin['priorScopeRawMap']=={'bytes':62058,'sha256':'79743da955907cf612dc79288bb72dac908ca1e459ab5803697d69986f96cfae'}
 rb=strict(rawpin);assert rb['schema']=='tria-r95-prior-r94-studio-raw-admitted-v1' and rb['source']==pin['acceptedBase'] and rb['mainStream']==ck['maps']['stream']['actual'] and rb['priorPrStream']==ck['previousPr']['stream']
 assert rb['priorCorrectedOriginal']==ck['previousPr']['correctedStudioOriginal']=={'bytes':7237429,'sha256':'81eaffde2f9c9f54c14efd4d75a2091a51041f0cdc93c3def881a0d979d0c2e1'}
 assert rb['priorCorrectedIndependentReceipt']==ck['previousPr']['correctedStudioReceipt']=={'bytes':181407,'sha256':'92cc965c84d9770a06e0cfb6ad4df6ce2ea655fb634bdc340af121209f75a631'}
 assert rb['priorRaw405LiteralThroughDirectPrChain'] is True and rb['priorCorrectedOriginalDirectRereadMain'] is False
 assert len(rb['raw'])==405 and sum(n.startswith('native/')for n in rb['raw'])==41 and sum(n.startswith('raw/')for n in rb['raw'])==364
 assert all(type(x['bytes'])is int and x['bytes']>0 and re.fullmatch('[a-f0-9]{64}',x['sha256'])for x in rb['raw'].values())
 live=tracked(T,OWNER+'prior-live-join.json');assert pair(live)==prior['independentLiveJoin']==pg['liveReceipt'];lj=strict(live)
 assert lj==pg['liveRootSoleActual'] and lj['commit']==BASE and lj['run']==52562774215 and lj['artifact']==18162329454 and lj['file_count']==lj['literal_count']==37 and lj['total_expected_bytes']==4345843 and lj['tar_sha256']==prior['tar']['sha256']
 assert len({x['name']for x in lj['files']})==len(lj['files'])==37 and {x['name']:{'bytes':x['actual_bytes'],'sha256':x['actual_sha256']}for x in lj['files']}==prior['all37Members']
 for x in lj['files']:assert x['literal'] is True and x['status']==200 and x['actual_bytes']==x['expected_bytes'] and x['actual_sha256']==x['expected_sha256'] and x['url']==x['final_url']
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 base_inputs=input_snapshot(B,names(B),'studio');current_inputs=input_snapshot(T,names(T),'studio');binding=strict(pri)
 assert binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build'
 assert base_inputs==binding['inputs'] and len(base_inputs['files'])==296 and base_inputs['sha256']=='7431cf7a6ce8507b714b44e63cec9643234b5951ece9907fd5f1ce553514a9bf'
 assert len(current_inputs['files'])==297 and current_inputs['sha256']=='d6109c9358fa5ae26263e3a0c50cb32d3cb5033eed98aab5e6308c6f83b2bb64' and {'count':297,'sha256':current_inputs['sha256']}==pin['canonicalStudioClosure']
 for n,h in base_inputs['files'].items():assert H(tracked(B,n))==h and H(g(T,'show',BASE+':'+n))==h,n
 for n,h in current_inputs['files'].items():assert H(tracked(T,n))==h and H(g(T,'show',CANON+':'+n))==H(g(T,'show',V1+':'+n))==H(g(T,'show',V1_HELPER+':'+n))==h,n
 assert set(current_inputs['files'])-set(base_inputs['files'])=={'apps/studio/src/r95_restore_imported_transform_tests.rs'} and set(base_inputs['files'])<=set(current_inputs['files'])
 assert {n for n,h in base_inputs['files'].items()if current_inputs['files'][n]!=h}=={'apps/studio/src/lib.rs'}
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r95_restore_imported_transform_tests;\n'
 host={'commit':c,'tree':t,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':run,'attempt':attempt,'job':job}
 return T,B,pin,binding,pri,host
def prior_tar(a,pin):
 D=a.download.resolve();P=a.pages.resolve()
 assert {p.name for p in D.iterdir()}=={'artifact.tar'}
 raw=read_regular(D/'artifact.tar');assert pair(raw)==pin['priorPages']['tar']
 files={};seen=set();dirs=set()
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as ar:
  for x in ar.getmembers():
   n=x.name;assert not n.startswith('/') and '\\' not in n and '..' not in PurePosixPath(n).parts
   while n.startswith('./'):n=n[2:]
   n=n.removesuffix('/')
   if n in ('','.'):
    assert x.isdir() and '.' not in seen;seen.add('.');dirs.add('.');continue
   assert PurePosixPath(n).as_posix()==n and n not in seen;n0=n;seen.add(n)
   if x.isdir():dirs.add(n);continue
   assert x.isfile() and not x.issym() and not x.islnk(),n
   f=ar.extractfile(x);assert f is not None;b=f.read();assert len(b)==x.size;files[n0]=b
 assert len(files)==37 and {n:pair(b)for n,b in files.items()}==pin['priorPages']['all37Members']
 expect_dirs={'.'}|{p.as_posix()for n in files for p in PurePosixPath(n).parents if p.as_posix()!='.'}
 assert dirs==expect_dirs
 if a.phase=='pre':
  assert not P.exists();P.mkdir()
  for n,b in files.items():
   p=P/n;p.parent.mkdir(parents=True,exist_ok=True);assert not p.exists();p.write_bytes(b)
 else:
  assert {p.relative_to(P).as_posix()for p in P.rglob('*')if p.is_file()}==set(files)
 for n,b in files.items():assert read_regular(P/n)==b,n
 return P,files,sorted(dirs)
def prior_proof(a,T,B,pin,binding,pri,host):
 P,files,dirs=prior_tar(a,pin)
 from artifact_inputs import verify_binding
 from package import validate_studio,STUDIO
 from build_pages import collect_pages_static,validate_landing,verify_output
 names=g(B,'ls-files','-z').decode().rstrip('\0').split('\0')
 site=collect_pages_static(B,names);assert len(site)==35 and validate_landing(site)==set(files)
 verify_output(site,P,validate_landing(site))
 verify_binding(B,names,'studio',binding,{STUDIO:P/'studio/index.html'})
 sb=files['studio/index.html'];embed=validate_studio(P/'studio/index.html')
 assert embed==binding['embedded_wasm_sha256']=='068a17082ba88b5a292d2ab5f0080f665d6748aeae752f4261b5b2f55345b198'
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)}
 assert binding['compiled_wasm_sha256']=='92f7c36361cb4ddc3ed3209d7d1f579527bd0736cda9e5d9d69956b724ecdd5e'
 built={**pair(sb),'bindingBytes':len(pri),'bindingSha256':H(pri),'embeddedWasmSha256':embed,'inputCount':296,'inputSha256':binding['inputs']['sha256']}
 assert built==pin['priorStudio']
 origin={'schema':'tria-r95-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':52562774215,'attempt':1,'job':'build'},'studio':built}
 proof={'schema':'tria-r95-old-studio-prior-deployed-pages-proof-v1','source':{'acceptedBase':pin['acceptedBase'],'canonical':pin['canonical'],'host':host},'priorPages':pin['priorPages'],'priorBinding':pair(pri),'actualPriorTarRead':True,'priorOuterArchiveProviderPinNotLocalReread':True,'priorCheckpointPublicProjectionVerified':True,'priorCheckpointOriginalRawRereadHosted':False,'exact37Files':True,'exact35SourceStaticFiles':True,'tarDirectories':dirs,'priorStudio':built,'actualR94PriorPagesNativeOrBrowserReused':False,'currentV1NativeReferenceReused':True,'newStudioOrWebWasmBuild':False,'newNativeAndBrowserObservationRequired':False,'newBrowserObservationRequired':True,'priorNativeActualReferenceReuseRequired':True,'priorR94Raw405AdmittedMap':pin['priorScopeRawMap'],'priorR94RawNotReobserved':True,'priorR94MainPriorPrDirectRawChain':True,'priorCorrectedOriginalNotRereadMain':True}
 E=a.evidence.resolve()
 for n,v in [('origin.json',origin),('expected-host.json',host),('prior-proof.json',proof)]:
  p=E/n
  if a.phase=='pre':write_json(p,v)
  else:assert read_regular(p)==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode(),n
 return P,origin,host
NATIVE_ROWS=['selected', 'translated', 'translation-undone', 'translation-redone', 'scaled', 'rotated', 'ready', 'reference-restored', 'reference-undo', 'reference-redo', 'returned', 'fresh', 'singular-edited']
WIRE={'r95-restore-negative.glb': {'bytes': 2196, 'sha256': '1ca98ff6863718ef5e43ad073d6890c706e9b237f04cb2029dee576f07f0b72d'}, 'r95-restore-singular.glb': {'bytes': 2208, 'sha256': '4bd466e546f00dc843e687372ef04c77bc0a9e54b240d376633929206bd6b9ad'}, 'r95-restore-static.glb': {'bytes': 2192, 'sha256': '057a86f2b445f551d4b590533b353b4e057f7f3423e142336ce6abd675cfbb71'}, 'r95-restore-zero.glb': {'bytes': 2192, 'sha256': '1f63177ad5dd8fcb849d36232387c35913f573e68f686b7a498afb1a57d3c48a'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb','tree.json')}|{'oracle.json','ready-branch.glb','restored-branch.glb'}|set(WIRE)
 assert len(expected)==59 and {p.name for p in N.iterdir()}==expected and read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R95_IMPORTED_TRANSFORM_NATIVE ',1)[1]for l in rows if 'R95_IMPORTED_TRANSFORM_NATIVE 'in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R95_IMPORTED_TRANSFORM_CONTROL ',1)[1].encode()for l in rows if 'R95_IMPORTED_TRANSFORM_CONTROL 'in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert {k:v for k,v in o.items()if k not in('ids','freshIds','singularIds','original','edited')}=={'schema':'tria-r95-native-imported-transform-reference-v1','rows':NATIVE_ROWS,'viewport':[128,96],'nativeReferenceOnly':True,'oneExistingHistoryCommand':True,'unrelatedEditsRetained':True,'cameraSlotRetained':True,'hiddenSingularWitness':True,'freshIdsExact':True}
 ids=o['ids']+o['freshIds']+o['singularIds'];assert len(o['ids'])==len(o['freshIds'])==len(o['singularIds'])==5 and all(type(x)is int and 0<x<2**53 for x in ids) and ids==sorted(set(ids))
 f={n:pair(read_regular(N/n))for n in sorted(expected)};assert {k:f[k]for k in WIRE}==WIRE
 ori={'schema':'tria-r95-native-imported-transform-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
 p=E/'native-origin.json'
 if a.phase=='native':write_json(p,ori)
 else:assert read_regular(p)==(json.dumps(ori,sort_keys=True,indent=2)+'\n').encode()
 return ori
def prior_v1(a,T,pin,host):
 E=a.evidence.resolve();D=a.prior_v1.resolve()
 b=tracked(T,OWNER+'prior-v1-partial.json');assert pair(b)==pin['priorV1Independent']=={'bytes':36874,'sha256':'408e0f76ba2b851618921a0a30d6c391a033a6786e2b4a4e726a59cf09afb155'}
 r=strict(b);assert r['classification']=='Actual original old Studio failed: native independently complete, browser incomplete timeout at metadata-only rename; no admitted missing-feature red yet'
 assert r['provider']=={'run':52577234163,'job':162684529799,'artifact':18169830566,'conclusion':'failure','source':V1_HELPER,'tree':V1_HELPER_TREE,'canonical':V1,'archive':{'bytes':1975667,'sha256':'b87ae94ec885fd196a1828427a18127e14b1e8b844f101aa8eb088ec47175b39'},'log':{'bytes':139274,'sha256':'014704cd136a6e1f114bed6f0bfd392723e04c5b680cf747d1d8a6489f10e2f8'}}
 assert r['archiveCRC']==125 and r['manifestRows']==124 and r['actualNativeComplete'] is True and r['browserCompleteLanes']==0 and r['browserActualRawPartial46'] and r['browserPartialRawFiles']==46
 assert r['browserFinalJsonEmpty'] is r['browserReceiptEmpty'] is True and r['browserMobileObserved'] is r['browserDownloadsObserved'] is False and (r['actualNativeExit'],r['actualObserverExit'],r['actualGuardExit'],r['actualRunnerExit'])==(0,2,1,1)
 paths={p.relative_to(D).as_posix()for p in D.rglob('*')if p.is_file()}
 assert all(p.is_file()or p.is_dir()for p in D.rglob('*')) and all(not p.is_symlink()for p in D.rglob('*'))
 assert len(paths)==125 and len({n.casefold()for n in paths})==125 and set(r['members'])==paths
 for n,p in r['members'].items():assert PurePosixPath(n).as_posix()==n and not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and pair(read_regular(D/n))==p,n
 mm={}
 for l in read_regular(D/'SHA256SUMS').decode().splitlines():
  x=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert x and x[2]not in mm;mm[x[2]]=x[1]
 assert mm=={n:p['sha256']for n,p in r['members'].items()if n!='SHA256SUMS'}and len(mm)==124
 for k,v in [('native',0),('actual',2),('guard',1),('runner',1)]:assert read_regular(D/(k+'.exit'))==f'{v}\n'.encode()
 assert read_regular(D/'actual.json')==read_regular(D/'receipt.json')==b'' and b'page.waitForFunction: Timeout 90000ms exceeded.' in read_regular(D/'actual.stderr')
 ph=strict(read_regular(D/'expected-host.json'));assert ph=={'commit':V1_HELPER,'tree':V1_HELPER_TREE,'buildCommit':BASE,'buildTree':BASE_TREE,'runId':52577234163,'attempt':1,'job':'r95-studio-old'}
 nor=read_regular(D/'native-origin.json');assert pair(nor)==r['nativeOriginOriginal']=={'bytes':8759,'sha256':'435352a5ee4e723c420ef72f114866aaea7104a5113ddf12b23b0ca6d8b359d2'}
 no=strict(nor);assert no['mode']=='fresh_for_observation' and no['source']=={'commit':V1_HELPER,'tree':V1_HELPER_TREE}and no['host']=={'checkout':V1_HELPER,'tree':V1_HELPER_TREE,'runId':52577234163,'attempt':1,'job':'r95-studio-old'}
 assert no['nativeExit']==0 and no['files']==r['nativeFiles'] and len(no['files'])==59 and {'native/'+n:p for n,p in no['files'].items()}=={n:p for n,p in r['members'].items()if n.startswith('native/')}
 copies={n:n for n in ('native.stdout','native.stderr','native.exit','native-origin.json','rustc.txt','cargo.txt')}
 copies.update({'native/'+n:'native/'+n for n in no['files']});copies['expected-host.json']='prior-native-host.json'
 for src,dst in copies.items():
  raw=read_regular(D/src);f=E/dst
  if a.phase=='pre':assert not f.exists();f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
  else:assert read_regular(f)==raw,src
 # The unchanged ordinary helper native() verifies exact old stdout and original native origin without rewriting it.
 ni=native(a,ph);assert ni==no
 oldraw={n:p for n,p in r['members'].items()if n.startswith('raw/')};assert len(oldraw)==46 and all(n.startswith('raw/desktop-')for n in oldraw)
 proof={'schema':'tria-r95-studio-old-v2-prior-native-reuse-v1','originalActualFailedProvider':r['provider'],'originalIndependentPartialReceipt':pair(b),'originalExpandedArchiveAll125AndManifest124Exact':True,'originalOuterProviderPinNotLocalRereadHosted':True,'originalNativeComplete59':True,'originalNativeHost':ph,'originalNativeOrigin':pair(nor),'originalNativeInputClosure':{'count':297,'sha256':'d6109c9358fa5ae26263e3a0c50cb32d3cb5033eed98aab5e6308c6f83b2bb64'},'currentNativeInputClosureExactLiteral':pin['canonicalStudioClosure'],'currentNativeRuntimeExecuted':False,'originalBrowserIncompleteNoAdmittedRed':True,'originalPartialDesktopRaw46RequiredLiteralCurrent':oldraw,'currentBrowserHost':host}
 f=E/'prior-native-reuse.json'
 if a.phase=='pre':write_json(f,proof)
 else:assert read_regular(f)==(json.dumps(proof,sort_keys=True,indent=2)+'\n').encode()
 return ph,proof
def browser_guard(a,T,B,P,host,ph,proof):
 E=a.evidence.resolve();F='scripts/r95-studio-imported-transform/verify-imported-transform.py'
 path=T/F;raw=tracked(T,F);assert pair(raw)=={'bytes':40765,'sha256':'85130f3b65ece19df5ae26bac68a3ef03fc770a443c86c334b8da6b340485e10'}
 # Execute literal frozen guard. Override only its native callable, and only a shallow context copy's source field.
 # All current browser provenance and all other frozen guards receive the original actual browser object.
 ns={'__name__':'r95_v2_archived_native_adapter','__file__':str(path)};exec(compile(raw,str(path),'exec'),ns)
 original=ns['native'];verify=ns['verify'];assert original.__globals__ is ns and verify.__globals__ is ns
 data=ns['strict'](read_regular(E/'actual.json'));assert {k:data['source'][k]for k in host}==host
 calls=[]
 def native_adapter(aa,d):
  assert aa.expect=='old' and d is data and {k:d['source'][k]for k in host}==host and not calls
  assert pair(read_regular(aa.native_origin.resolve()))==proof['originalNativeOrigin']
  adopted=dict(d);adopted['source']=ph
  assert set(adopted)==set(d)and all(adopted[k]is d[k]for k in d if k!='source')
  calls.append(True);return original(aa,adopted)
 ns['native']=native_adapter
 args=types.SimpleNamespace(expect='old',raw=E/'actual.json',runner_exit=E/'actual.exit',test_source=T,build_source=B,pages=P,binding=T/OWNER/'prior-studio-pages.build.json',origin=E/'origin.json',expected_host=E/'expected-host.json',oracle=E/'native',native_origin=E/'native-origin.json',evidence=E/'raw',expected_origin_sha=H(read_regular(E/'origin.json')),expected_oracle_sha=H(read_regular(E/'native/oracle.json')),expected_native_origin_sha=H(read_regular(E/'native-origin.json')))
 r=verify(args,data);assert calls==[True]and r['classification']=='observed_missing_restore_imported_transform'and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==360 and r['native']['files']==59
 assert r['source']==data['source']and {k:r['source'][k]for k in host}==host
 old=proof['originalPartialDesktopRaw46RequiredLiteralCurrent'];assert len(old)==46 and all(pair(read_regular(E/n))==p for n,p in old.items())
 r['nativeReferenceReuse']={'mode':'reused_verified_original_actual_native_only','originalHost':ph,'originalNativeOrigin':proof['originalNativeOrigin'],'originalIndependentPartialReceipt':proof['originalIndependentPartialReceipt'],'currentNativeObservationExecuted':False,'currentBrowserObservationRequired':True,'all46PriorPartialDesktopRawLiteral':True}
 return r
def hard(a,P,origin,host,ph,proof):
 E=a.evidence.resolve()
 for k,w in [('native',0),('actual',1),('guard',0),('runner',0)]:assert read_regular(E/(k+'.exit'))==f'{w}\n'.encode()
 assert not read_regular(E/'actual.stderr') and not read_regular(E/'guard.stderr')
 meta={'expected-host.json','origin.json','prior-proof.json','rustc.txt','cargo.txt','node.txt','npm.txt','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','runner.exit','SHA256SUMS','prior-native-host.json','prior-native-reuse.json'}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 assert {n for n in paths if '/'not in n}==meta and sum(n.startswith('native/')for n in paths)==59 and sum(n.startswith('raw/')for n in paths)==360 and len(paths)==441
 assert all(p.is_file()or p.is_dir()for p in E.rglob('*'))and all(not p.is_symlink()for p in E.rglob('*'))
 actual=read_regular(E/'actual.json');raw=strict(actual);r=strict(read_regular(E/'receipt.json'))
 assert r['classification']=='observed_missing_restore_imported_transform' and r['allExact'] is True and r['actualTargetLanes']==2 and r['noJs']==2 and r['browserEvidenceFiles']==360
 assert r['raw']==pair(actual) and r['studio']==origin['studio'] and r['source']==raw['source'] and {k:r['source'][k]for k in host}==host
 assert raw['targetPassed'] is False and raw['signals']=={'errors':[],'external':[],'http':[]} and raw['playwright']=='1.62.1'
 assert r['nativeReferenceReuse']=={'mode':'reused_verified_original_actual_native_only','originalHost':ph,'originalNativeOrigin':proof['originalNativeOrigin'],'originalIndependentPartialReceipt':proof['originalIndependentPartialReceipt'],'currentNativeObservationExecuted':False,'currentBrowserObservationRequired':True,'all46PriorPartialDesktopRawLiteral':True}
 assert all(pair(read_regular(E/n))==p for n,p in proof['originalPartialDesktopRaw46RequiredLiteralCurrent'].items())
 assert r['native']['files']==59 and r['native']['completeCpuRgba']==13 and r['native']['oneExistingHistoryCommand'] is r['native']['nonDyadicExactPromoted'] is r['native']['hiddenSingularReference'] is True
 assert len(r['native']['freshIds'])==5 and len(r['views'])==len(raw['lanes'])==2
 for v,l,view in zip(r['views'],raw['lanes'],('desktop','mobile'),strict=True):
  assert v['view']==l['view']==view and v['actualTarget'] is l['want'] is False and v['rawFiles']==180 and v['actualTypedDenials']==0
  assert v['oldManualReferenceExact'] is v['cameraAndExportsRetained'] is True and v['nonDyadicF64Readback'] is v['oneRestoreUndoRedoExact'] is False
  assert l['downloadCount']==len(l['downloads'])==v['actualDownloads']==4 and len(l['caps'])==45 and l['denials']==[]
  assert v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds'] and len(l['ids'])==len(l['freshIds'])==len(l['singularIds'])==5
  assert all(x['state']['nativeMethods']==[False,False]and x['state']['restoreNative']is None and x['state']['controls']['group']is False and x['state']['controls']['apply']is None and x['state']['controls']['status']is None for x in l['caps'].values())
  assert set(v['crossNativeBrowserWholeAuthoredExactSyntheticSunOnly'])==set(l['crossWhole'])=={'ready','manual'} and all(x['authoredJsonAndCompleteBinExact']is True and x['excludedField']=='last synthetic sun rotation only'for x in v['crossNativeBrowserWholeAuthoredExactSyntheticSunOnly'].values())
 m={}
 for l in read_regular(E/'SHA256SUMS').decode().splitlines():
  mm=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert mm
  n=mm[2];assert not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and PurePosixPath(n).as_posix()==n and n not in m;m[n]=mm[1]
 assert set(m)==paths-{'SHA256SUMS'} and len(m)==440
 for n,d in m.items():assert H(read_regular(E/n))==d,n
 print('R95_STUDIO_OLD_HARD_PASS actualMissingRestoreImportedTransform native59 browser360 archive441 manifest440 priorNative59Reused currentBrowser360Fresh priorDesktop46Literal priorActualStudioNoRebuild')
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','browser','hard'])
 for k in ('root','base','download','pages','evidence','prior-v1'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();T,B,pin,binding,pri,host=source(a);P,origin,host=prior_proof(a,T,B,pin,binding,pri,host);ph,proof=prior_v1(a,T,pin,host)
 if a.phase=='pre':print('R95_STUDIO_V2_PRIOR_PAGES_EXACT prior37 inputs296 canonical297 originalNative59Reused noNativeOrOldStudioBuild')
 elif a.phase=='browser':print(json.dumps(browser_guard(a,T,B,P,host,ph,proof),sort_keys=True,indent=2))
 else:hard(a,P,origin,host,ph,proof)
if __name__=='__main__':main()
