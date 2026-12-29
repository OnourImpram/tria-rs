"""R94 exact prior accepted Pages adoption and old scoped Studio observation verification.
No Studio/Web build, no provider fetch here. Hosted downloader is separate and root owns dispatch.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import argparse,io,json,os,re,subprocess,sys,tarfile

BASE='3b525c95b7b272b73f0997abf4ec4d05ad6b2012'
BASE_TREE='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
CANON='d3a90af81661d5ac10ca9b97020cd17813b21905'
CANON_TREE='2d1863b594547b0ccc7e087f597107ce52704a9c'
OWNER='scripts/r94-studio-selected-branch-glb-old/'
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
 assert g(T,'show','-s','--format=%P',CANON).decode().strip()==BASE
 assert g(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASE_TREE]
 assert g(B,'show','-s','--format=%P','HEAD').decode().strip().split()==['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and job=='r94-studio-old' and run!=52522379623
 pinraw=tracked(T,OWNER+'source-pins.json');pin=strict(pinraw)
 assert pin['schema']=='tria-r94-studio-old-source-pins-v1' and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}
 assert pin['acceptedBase']=={'commit':BASE,'tree':BASE_TREE} and pin['acceptedStudioClosure']=={'count':292,'sha256':'5934f258c4beba6966908e8b087e5ec56f49b1bda2000e2e10fecf9c46c9e315'}
 assert pin['newStudioOrWebWasmBuild'] is False and pin['oldBrowserObservationRequired'] is pin['oldNativeObservationRequired'] is True
 assert pin['priorPages']['run']==52522379623 and pin['priorPages']['buildJob']==162494802746 and pin['priorPages']['deployJob']==162503583019 and pin['priorPages']['artifact']==18146885702
 assert BASE_TREE=='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
 assert pin['priorPages']['archive']=={'bytes':2889670,'sha256':'b626e6b1515b13a3dcff3a48680e3e9e27ae4ec05b6cb9b9a4a4db7649625400'}
 assert pin['priorPages']['tar']=={'bytes':4372480,'sha256':'03dd251c4b8872a536df9559a4f50155abc53278d791d98b7295bab2e5d7c7c5'}
 assert pin['priorPages']['independentGuard']=={'bytes':319718,'sha256':'42b628bfd0c0c51ec344002d2ac328212b719820a2a1aace51aaaa484093d81e'} and pin['priorPages']['independentLiveJoin']=={'bytes':18037,'sha256':'07a75d58beeeffab80571637c21b3b51cc645145b82effde108b4a365572b0ad'} and pin['priorPages']['independentCheckpoint']=={'bytes':19113,'sha256':'ba4de7e3381910c88f055262148f775133ffce78741d47729bfa082a3d07bd09'}
 assert set(pin['ownerCanonicalFiles'])=={'apps/studio/src/lib.rs','apps/studio/src/r94_selected_branch_glb_tests.rs','scripts/r94-studio-selected-branch-glb/browser.cjs','scripts/r94-studio-selected-branch-glb/verify-selected-branch.py'}
 assert set(pin['acceptedProductFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb'}
 for n,p in pin['ownerCanonicalFiles'].items():
  raw=tracked(T,n);assert pair(raw)==p and raw==g(T,'show',CANON+':'+n),n
 for n,p in pin['acceptedProductFiles'].items():
  assert pair(tracked(B,n))==p and g(T,'show',BASE+':'+n)==(B/n).read_bytes(),n
  if n!='apps/studio/src/lib.rs':assert tracked(T,n)==g(T,'show',CANON+':'+n)==tracked(B,n),n
 pri=tracked(T,OWNER+'prior-studio-pages.build.json');assert pair(pri)==pin['priorBinding']=={'bytes':34761,'sha256':'914c8c145343e01186001d4b5d3f06312ac8d7d01eece0b9010844eed6d7dab0'}
 checkpoint=tracked(T,OWNER+'prior-pages-checkpoint.json');assert pair(checkpoint)==pin['priorPages']['independentCheckpoint']
 ck=strict(checkpoint);assert ck['checkout']==BASE and ck['tree']==BASE_TREE and ck['provider']['run']==52522379623 and ck['provider']['build']==ck['provider']['deploy']=='success'
 assert ck['provider']['deployment']=={'artifact':18146885702,**pin['priorPages']['archive']} and ck['provider']['deploymentTar']==pin['priorPages']['tar']
 assert ck['actual']['allCurrentGuardReceiptsLiteralReplay'] is True and ck['actual']['allCurrentFrozenGuards']==32 and ck['actual']['newRaw436LiteralScopedOriginal']==436
 assert ck['actual']['noHistoricalOrSameTreeRawDifferences'] is False and ck['actual']['allOtherHistoricalAndScopedRawLiteral'] is True and ck['actual']['priorSameTreePrRawLiteral']==ck['actual']['priorSameTreePrRawCompared4988']==4988 and ck['actual']['priorSameTreePrOriginalDirectRawRead'] is True
 prior_guard=tracked(T,OWNER+'prior-guards-independent.actual.json');assert pair(prior_guard)==pin['priorPages']['independentGuard']
 pg=strict(prior_guard);assert pg['checkout']==BASE and pg['tree']==BASE_TREE and pg['provider']['run']==52522379623 and pg['provider']['build']==pg['provider']['deploy']=='success' and pg['provider']['previewArtifact']==18146885702
 assert pg['allCurrentExact'] is True and len(pg['currentGuardReplays'])==32 and pg['pureTestsActual']==71 and pg['allHistoricalCompleteAndScopedRawLiteral'] is False and pg['allOtherHistoricalAndScopedRawLiteral'] is True
 diag=pg['exactInheritedR65HistoricalDiagnosticOnly'];assert diag==ck['actual']['onlyExactR65NonGatingHistoricalDiagnostic'] and diag['historicalComparisonExplicitlyNotAPassCriterion'] is True and diag['noToleranceOrGeneralCrossBuildEquivalence'] is True
 assert diag['path']=='pages-browser-evidence/studio-notice/native-interact-narrow.rgba' and diag['prior']=={'bytes':471120,'sha256':'2eb5063d4382888b667083c0bffd8779519e95abe5187c72e134cf51ca4e93bd'} and diag['current']=={'bytes':471120,'sha256':'ff8318691072f0fc67a5ccdd419aa74f118ef468fa91fb8014f250f7886ae118'} and diag['exactPreviouslyAdmittedPair'] and (diag['differentFullPixels'],diag['fullPixels'])==(66827,117780)
 assert pg['priorPrRawDifferences']==[] and pg['priorPrRawCompared']==4988 and pg['priorPrRawDirectBytesCompared']==2186217432 and pg['priorPrLargeDirectReread'] is True
 assert pg['currentPreviewAll37']==pin['priorPages']['all37Members'] and pg['studio']==pin['priorStudio']
 assert pg['newScopeActualCount']==454 and pg['newScopedRawLiteralCount']==436 and pg['newScopedRawDiff']==[]
 rawpin=tracked(T,OWNER+'prior-scope-raw.json');assert pair(rawpin)==pin['priorScopeRawMap']=={'bytes':67163,'sha256':'dddc83239ce40d861ab5da62940b1f55f54fc42b184dc3005d13caf11e5d5e81'}
 rb=strict(rawpin);assert rb['schema']=='tria-r94-prior-r93-studio-raw-admitted-v1' and rb['source']==pin['acceptedBase'] and rb['mainStream']==ck['maps']['stream']['actual']==pg['streamReceipt']
 assert rb['priorCorrectedOriginal']=={'bytes':6906985,'sha256':'242156f96576d7330f42652880c0cf43455d3825f12167f932ec833c2ded5d07'} and rb['priorCorrectedWholeSuccessfulReceipt']=={'bytes':190455,'sha256':'87c07860d94c6e2422b8f49b1a7b7c20ac97933a4c9360c539833bf38aa6c617'}
 assert rb['priorPrStream']==pg['priorPrAdmittedStream']=={'bytes':5108815,'sha256':'6008f24a1a2bdd5a7240994a89ed24bbcb4b5582ef89b2f56730eae7bb6cfbb1'} and rb['priorPrDirectRawExact'] is rb['priorPrOriginalDirectScopedReadAdmitted'] is True
 assert rb['correctedOriginalDirectRereadMain'] is None and pg['priorCorrectedScopedOriginalDirectReread'] is None and pg['currentScopeViaPriorPRDirectRawExactChainOnly'] is True and pg['priorCorrectedScopedOriginalAdmitted']==rb['priorCorrectedOriginal']
 assert len(rb['raw'])==436 and len([n for n in rb['raw'] if n.startswith('native/')])==50 and len([n for n in rb['raw'] if n.startswith('raw/')])==386
 assert all(type(x['bytes']) is int and x['bytes']>0 and re.fullmatch('[a-f0-9]{64}',x['sha256']) for x in rb['raw'].values())

 live=tracked(T,OWNER+'prior-live-join.json');assert pair(live)==pin['priorPages']['independentLiveJoin']
 lj=strict(live);assert lj['checkout']==BASE and lj['all37Exact'] is True and lj['all37HTTP200'] is True and lj['totalBytes']==4335572 and lj['deploymentOriginal']==pin['priorPages']['archive'] and lj['deploymentInnerTar']==pin['priorPages']['tar']
 assert {n:v['tar']for n,v in lj['rows'].items()}==pin['priorPages']['all37Members']
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 base_inputs=input_snapshot(B,names(B),'studio');current_inputs=input_snapshot(T,names(T),'studio');binding=strict(pri)
 assert binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build'
 assert base_inputs==binding['inputs'] and len(base_inputs['files'])==292 and base_inputs['sha256']=='5934f258c4beba6966908e8b087e5ec56f49b1bda2000e2e10fecf9c46c9e315'
 assert len(current_inputs['files'])==293 and current_inputs['sha256']=='396b46cecc98a469fe4f781c8e549f4877fbfaf74f005235a78666c4740c6e65' and {'count':293,'sha256':current_inputs['sha256']}==pin['canonicalStudioClosure']
 for n,h in base_inputs['files'].items():assert H(tracked(B,n))==h and H(g(T,'show',BASE+':'+n))==h,n
 for n,h in current_inputs['files'].items():assert H(tracked(T,n))==h and H(g(T,'show',CANON+':'+n))==h,n
 assert set(current_inputs['files'])-set(base_inputs['files'])=={'apps/studio/src/r94_selected_branch_glb_tests.rs'} and set(base_inputs['files'])<=set(current_inputs['files'])
 assert {n for n,h in base_inputs['files'].items()if current_inputs['files'][n]!=h}=={'apps/studio/src/lib.rs'}
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r94_selected_branch_glb_tests;\n'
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
 assert embed==binding['embedded_wasm_sha256']=='df2ac69529566f1ffed9e76f91842e75e9f5047e2426ffa41c2edf9aa8c6eff2'
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)}
 assert binding['compiled_wasm_sha256']=='372a4ff8033e08633853dcd46a7905e304a7fcd9d0ac6096a3e13d53e81d4727'
 built={**pair(sb),'bindingBytes':len(pri),'bindingSha256':H(pri),'embeddedWasmSha256':embed,'inputCount':292,'inputSha256':binding['inputs']['sha256']}
 assert built==pin['priorStudio']
 origin={'schema':'tria-r94-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':52522379623,'attempt':1,'job':'build'},'studio':built}
 proof={'schema':'tria-r94-old-studio-prior-deployed-pages-proof-v1','source':{'acceptedBase':pin['acceptedBase'],'canonical':pin['canonical'],'host':host},'priorPages':pin['priorPages'],'priorBinding':pair(pri),'actualPriorTarRead':True,'priorOuterArchiveProviderPinNotLocalReread':True,'exact37Files':True,'exact35SourceStaticFiles':True,'tarDirectories':dirs,'priorStudio':built,'actualPriorNativeOrBrowserReused':False,'newStudioOrWebWasmBuild':False,'newNativeAndBrowserObservationRequired':True,'priorR93Raw436AdmittedMap':pin['priorScopeRawMap'],'priorR93RawNotReobserved':True,'priorR93MainPriorPrDirectRawChain':True,'priorCorrectedOriginalNotRereadMain':True}
 E=a.evidence.resolve()
 for n,v in [('origin.json',origin),('expected-host.json',host),('prior-proof.json',proof)]:
  p=E/n
  if a.phase=='pre':write_json(p,v)
  else:assert read_regular(p)==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode(),n
 return P,origin,host
NATIVE_ROWS=['whole','hidden','module','module-framed','module-returned','deep','empty','module-restored','fresh']
WIRE={'r94-selected-branch.glb':{'bytes':2640,'sha256':'cc5dab5920fbe841de169e7a3ec0b180432e6143e2701fa143086ef5a6700256'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb','tree.json')}|{'oracle.json','module-reference.glb','deep-reference.glb','module-all-reference.glb'}|set(WIRE)
 assert len(expected)==41 and {p.name for p in N.iterdir()}==expected
 assert read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R94_BRANCH_GLB_NATIVE ',1)[1]for l in rows if 'R94_BRANCH_GLB_NATIVE ' in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R94_BRANCH_GLB_CONTROL ',1)[1].encode()for l in rows if 'R94_BRANCH_GLB_CONTROL ' in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert {k:v for k,v in o.items()if k not in('ids','freshIds')}=={'schema':'tria-r94-native-branch-glb-reference-v1','rows':NATIVE_ROWS,'viewport':[128,96],'nativeReferenceOnly':True,'actualWholeIncludesOutside':True,'independentReducedModuleAndLeaf':True,'ancestorShellsWorldPlacement':True,'existingGroupFrameReturn':True,'actualUndoFreshWholeExact':True,'animatedWholeDenied':True}
 assert len(o['ids'])==len(o['freshIds'])==10 and all(type(x)is int and 0<x<2**53 for x in o['ids']+o['freshIds']) and o['ids']+o['freshIds']==sorted(set(o['ids']+o['freshIds']))
 f={n:pair(read_regular(N/n))for n in sorted(expected)}
 assert {k:f[k]for k in WIRE}==WIRE
 ori={'schema':'tria-r94-native-branch-glb-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
 p=E/'native-origin.json'
 if a.phase=='native':write_json(p,ori)
 else:assert read_regular(p)==(json.dumps(ori,sort_keys=True,indent=2)+'\n').encode()
 return ori
def hard(a,P,origin,host,native_origin):
 E=a.evidence.resolve()
 for k,w in [('native',0),('actual',1),('guard',0),('runner',0)]:assert read_regular(E/(k+'.exit'))==f'{w}\n'.encode()
 assert not read_regular(E/'actual.stderr') and not read_regular(E/'guard.stderr')
 meta={'expected-host.json','origin.json','prior-proof.json','rustc.txt','cargo.txt','node.txt','npm.txt','native.stdout','native.stderr','native.exit','native-origin.json','pure.log','actual.json','actual.stderr','actual.exit','receipt.json','guard.stderr','guard.exit','runner.exit','SHA256SUMS'}
 paths={p.relative_to(E).as_posix()for p in E.rglob('*')if p.is_file()}
 assert {n for n in paths if '/'not in n}==meta and len([n for n in paths if n.startswith('native/')])==41 and len([n for n in paths if n.startswith('raw/')])==202 and len(paths)==263
 assert all(p.is_file()or p.is_dir()for p in E.rglob('*'))and all(not p.is_symlink()for p in E.rglob('*'))
 actual=read_regular(E/'actual.json');raw=strict(actual);r=strict(read_regular(E/'receipt.json'))
 assert r['classification']=='observed_missing_selected_branch_glb' and r['allExact'] is True and r['actualTargetLanes']==2 and r['noJs']==2 and r['browserEvidenceFiles']==202
 assert r['raw']==pair(actual) and r['studio']==origin['studio'] and r['source']==raw['source'] and {k:r['source'][k]for k in host}==host
 assert raw['targetPassed'] is False and raw['signals']=={'errors':[],'external':[],'http':[]} and raw['playwright']=='1.62.1'
 assert r['native']['files']==41 and r['native']['completeCpuRgba']==9 and r['native']['wholeAndReducedReferences'] is r['native']['ancestorShellWorldPlacement'] is True and len(r['native']['freshNodeIds'])==20
 assert len(r['views'])==len(raw['lanes'])==2
 for v,l,view in zip(r['views'],raw['lanes'],('desktop','mobile'),strict=True):
  assert v['view']==l['view']==view and v['actualTarget'] is l['want'] is False and v['rawFiles']==101 and v['wholeDownloadRetained'] is True and v['actualTypedDenials']==0
  assert v['selectedBranchDownloadExact'] is v['selectedReimportExact'] is v['noSceneCameraHistoryMutation'] is False
  assert l['downloadCount']==len(l['downloads'])==1 and len(l['caps'])==26 and l['denials']==[] and l['reopened'] is None
  dl=l['downloads'][0];assert dl['filename']=='Tria-Studio-local-asset.glb' and dl['name']=='whole' and dl['reference'] is None and dl['exactRepeatedNative'] is False and dl['downloadDelta']==1
  assert v['nativeIds']==l['ids'] and v['freshIds']==l['freshIds'] and len(l['ids'])==len(l['freshIds'])==10
  assert all(x['state']['nativeMethods']==[False,False] and x['state']['branchNative'] is None and x['state']['controls']['group'] is False and x['state']['controls']['branch'] is None and x['state']['controls']['status'] is None for x in l['caps'].values())
 # Every archived byte exact, no omitted or invented raw path, source/capture state unchanged.
 m={}
 for l in read_regular(E/'SHA256SUMS').decode().splitlines():
  mm=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert mm
  n=mm[2];assert not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and PurePosixPath(n).as_posix()==n and n not in m
  m[n]=mm[1]
 assert set(m)==paths-{'SHA256SUMS'} and len(m)==262
 for n,d in m.items():assert H(read_regular(E/n))==d,n
 print('R94_STUDIO_OLD_HARD_PASS actualMissingSelectedBranchGlb native41 browser202 archive263 manifest262 priorActualStudioNoRebuild')
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','native','hard'])
 for k in ('root','base','download','pages','evidence'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();T,B,pin,binding,pri,host=source(a);P,origin,host=prior_proof(a,T,B,pin,binding,pri,host)
 if a.phase=='pre':
  print('R94_STUDIO_OLD_PRIOR_PAGES_EXACT prior37 inputs292 canonical293 noOldStudioBuild')
 elif a.phase=='native':native(a,host)
 else:hard(a,P,origin,host,native(a,host))
if __name__=='__main__':main()
