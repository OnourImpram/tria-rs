"""R93 exact prior accepted Pages adoption and old scoped Studio observation verification.
No Studio/Web build, no provider fetch here. Hosted downloader is separate and root owns dispatch.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import argparse,io,json,os,re,subprocess,sys,tarfile

BASE='5bfa7b5177bfd65b0f041a8860b88cca199b2974'
BASE_TREE='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
CANON='da298ef4f01571925a1e71f38a782f47030ff03f'
CANON_TREE='545014c84392f1eb0de5906ec31ccf88ab3a7e4e'
OWNER='scripts/r93-studio-frame-group-old/'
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
 assert g(B,'show','-s','--format=%P','HEAD').decode().strip().split()==['c7e8fea3f25f7da723e5d6bace0705e51477e938','b1bc95a59b5ed1236f87f0302bf8b9237f093f79']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and job=='r93-studio-old' and run!=52494851226
 pinraw=tracked(T,OWNER+'source-pins.json');pin=strict(pinraw)
 assert pin['schema']=='tria-r93-studio-old-source-pins-v1' and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}
 assert pin['acceptedBase']=={'commit':BASE,'tree':BASE_TREE} and pin['acceptedStudioClosure']=={'count':288,'sha256':'daac89eb5555481497cd1b2af5dce272990e62e85723a3ad3d1580aec031de65'}
 assert pin['newStudioOrWebWasmBuild'] is False and pin['oldBrowserObservationRequired'] is pin['oldNativeObservationRequired'] is True
 assert pin['priorPages']['run']==52494851226 and pin['priorPages']['buildJob']==162401851278 and pin['priorPages']['deployJob']==162410326837 and pin['priorPages']['artifact']==18133698698
 assert BASE_TREE=='ba5f3385d6c52e75049a7021a6c65dd2a2d8e965'
 assert pin['priorPages']['archive']=={'bytes':2887498,'sha256':'fbce97ea184e6b59275a9f6a4fe0f94ea0e125a4f7ff60826d23dcc38ece9b89'}
 assert pin['priorPages']['tar']=={'bytes':4372480,'sha256':'51334beb7b9675fd272af61b9131c7f97c642fe853c61c283bb9808fa99dcd5f'}
 assert pin['priorPages']['independentGuard']=={'bytes':306571,'sha256':'1f2b58227134acf60fd87aa55f8a8cbde6f688d54047a25bc3f44a7b371e3947'} and pin['priorPages']['independentLiveJoin']=={'bytes':19850,'sha256':'ae75de6556fc75e122f9f1307d5bdb1384678a740e4ee598b715197640054395'} and pin['priorPages']['independentCheckpoint']=={'bytes':11857,'sha256':'d31cf79f1be97fc19e2ef681790ad00adcf525cfba4b7745f75b6d86d7eb0ebb'}
 assert set(pin['ownerCanonicalFiles'])=={'apps/studio/src/lib.rs','apps/studio/src/r93_frame_group_tests.rs','scripts/r93-studio-frame-group/browser.cjs','scripts/r93-studio-frame-group/verify-frame-group.py'}
 assert set(pin['acceptedProductFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs'}
 for n,p in pin['ownerCanonicalFiles'].items():
  raw=tracked(T,n);assert pair(raw)==p and raw==g(T,'show',CANON+':'+n),n
 for n,p in pin['acceptedProductFiles'].items():assert pair(tracked(B,n))==p and g(T,'show',BASE+':'+n)==(B/n).read_bytes(),n
 pri=tracked(T,OWNER+'prior-studio-pages.build.json');assert pair(pri)==pin['priorBinding']=={'bytes':34284,'sha256':'dde5b046fdf2c3b80914f9298ed6ba9afa9093fda742869e0457e1e07ecfaa77'}
 checkpoint=tracked(T,OWNER+'prior-pages-checkpoint.json');assert pair(checkpoint)==pin['priorPages']['independentCheckpoint']
 ck=strict(checkpoint);assert ck['checkout']==BASE and ck['tree']==BASE_TREE and ck['provider']['run']==52494851226 and ck['provider']['build']==ck['provider']['deploy']=='success'
 assert ck['provider']['deployment']=={'artifact':18133698698,**pin['priorPages']['archive']} and ck['provider']['deploymentTar']==pin['priorPages']['tar']
 assert ck['actual']['allCurrentGuardReceiptsLiteralReplay'] is True and ck['actual']['allCurrentFrozenGuards']==31 and ck['actual']['newRaw214LiteralScopedOriginal']==214
 assert ck['actual']['noHistoricalOrSameTreeRawDifferences'] is False and ck['actual']['allOtherHistoricalAndScopedRawLiteral'] is True and ck['actual']['priorSameTreePrRawLiteral4551']==4551 and ck['actual']['priorSameTreePrRawCompared4552']==4552
 prior_guard=tracked(T,OWNER+'prior-guards-independent.actual.json');assert pair(prior_guard)==pin['priorPages']['independentGuard']
 pg=strict(prior_guard);assert pg['checkout']==BASE and pg['tree']==BASE_TREE and pg['provider']['run']==52494851226 and pg['provider']['build']==pg['provider']['deploy']=='success' and pg['provider']['previewArtifact']==18133698698
 assert pg['allCurrentExact'] is True and len(pg['currentGuardReplays'])==31 and pg['pureTestsActual']==70 and pg['allHistoricalCompleteAndScopedRawLiteral'] is False and pg['allOtherHistoricalAndScopedRawLiteral'] is True
 diag=pg['exactInheritedR65HistoricalDiagnosticOnly'];assert diag==ck['actual']['onlyExactR65NonGatingHistoricalDiagnostic'] and diag['historicalComparisonExplicitlyNotAPassCriterion'] is True and diag['noToleranceOrGeneralCrossBuildEquivalence'] is True
 assert diag['path']=='pages-browser-evidence/studio-notice/native-interact-narrow.rgba' and diag['prior']=={'bytes':471120,'sha256':'ff8318691072f0fc67a5ccdd419aa74f118ef468fa91fb8014f250f7886ae118'} and diag['current']=={'bytes':471120,'sha256':'2eb5063d4382888b667083c0bffd8779519e95abe5187c72e134cf51ca4e93bd'}
 assert pg['priorPrRawDifferences']==[{'mainActual':diag['current'],'path':diag['path'],'prAdmitted':diag['prior']}]
 assert pg['currentPreviewAll37']==pin['priorPages']['all37Members'] and pg['studio']==pin['priorStudio']
 assert pg['newScopeActualCount']==232 and pg['newScopedRawLiteralCount']==214 and pg['newScopedRawDiff']==[]
 rawpin=tracked(T,OWNER+'prior-scope-raw.json');assert pair(rawpin)==pin['priorScopeRawMap']=={'bytes':32226,'sha256':'f9a01d5d776567cdaadd74833af394fb9bcd833454a8098ec4ce6e17e0d25588'}
 rb=strict(rawpin);assert rb['schema']=='tria-r93-prior-r92-studio-raw-admitted-v1' and rb['source']==pin['acceptedBase'] and rb['mainStream']==ck['maps']['stream']['actual']==pg['streamReceipt']
 assert rb['priorCorrectedOriginal']=={'bytes':4341096,'sha256':'29769627ae341784c605b9eedd662f0480f03363b29c8c94fc0747bb31278d1c'} and rb['priorCorrectedWholeSuccessfulReceipt']=={'bytes':122828,'sha256':'40e556578c7f10762578687f2d04fbb948716fed531cfca1f4b4a889287bcfef'}
 assert len(rb['raw'])==214 and len([n for n in rb['raw'] if n.startswith('native/')])==38 and len([n for n in rb['raw'] if n.startswith('raw/')])==176
 assert all(type(x['bytes']) is int and x['bytes']>0 and re.fullmatch('[a-f0-9]{64}',x['sha256']) for x in rb['raw'].values())

 live=tracked(T,OWNER+'prior-live-join.json');assert pair(live)==pin['priorPages']['independentLiveJoin']
 lj=strict(live);assert lj['checkout']==BASE and lj['all37Exact'] is True and lj['all37HTTP200'] is True and lj['totalBytes']==4329736 and lj['deploymentOriginal']==pin['priorPages']['archive'] and lj['deploymentInnerTar']==pin['priorPages']['tar']
 assert {n:v['tar']for n,v in lj['rows'].items()}==pin['priorPages']['all37Members']
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 base_inputs=input_snapshot(B,names(B),'studio');current_inputs=input_snapshot(T,names(T),'studio');binding=strict(pri)
 assert binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build'
 assert base_inputs==binding['inputs'] and len(base_inputs['files'])==288 and base_inputs['sha256']=='daac89eb5555481497cd1b2af5dce272990e62e85723a3ad3d1580aec031de65'
 assert len(current_inputs['files'])==289 and current_inputs['sha256']=='941fbe76e5fc6a72681d6e87388d4fd7aa21d20285799a92d99ba43c844a8258' and {'count':289,'sha256':current_inputs['sha256']}==pin['canonicalStudioClosure']
 for n,h in base_inputs['files'].items():assert H(tracked(B,n))==h and H(g(T,'show',BASE+':'+n))==h,n
 for n,h in current_inputs['files'].items():assert H(tracked(T,n))==h and H(g(T,'show',CANON+':'+n))==h,n
 assert set(current_inputs['files'])-set(base_inputs['files'])=={'apps/studio/src/r93_frame_group_tests.rs'} and set(base_inputs['files'])<=set(current_inputs['files'])
 assert {n for n,h in base_inputs['files'].items()if current_inputs['files'][n]!=h}=={'apps/studio/src/lib.rs'}
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r93_frame_group_tests;\n'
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
 assert embed==binding['embedded_wasm_sha256']=='9020b848eebae523d937e351b2a5d2a0b40924598257fa6bc63104dd6f6eb085'
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)}
 assert binding['compiled_wasm_sha256']=='e7b8f8669ebba5d3307982861dc9785d0ab70266610199094ac9f9ac5b247c8d'
 built={**pair(sb),'bindingBytes':len(pri),'bindingSha256':H(pri),'embeddedWasmSha256':embed,'inputCount':288,'inputSha256':binding['inputs']['sha256']}
 assert built==pin['priorStudio']
 origin={'schema':'tria-r93-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':52494851226,'attempt':1,'job':'build'},'studio':built}
 proof={'schema':'tria-r93-old-studio-prior-deployed-pages-proof-v1','source':{'acceptedBase':pin['acceptedBase'],'canonical':pin['canonical'],'host':host},'priorPages':pin['priorPages'],'priorBinding':pair(pri),'actualPriorTarRead':True,'priorOuterArchiveProviderPinNotLocalReread':True,'exact37Files':True,'exact35SourceStaticFiles':True,'tarDirectories':dirs,'priorStudio':built,'actualPriorNativeOrBrowserReused':False,'newStudioOrWebWasmBuild':False,'newNativeAndBrowserObservationRequired':True,'priorR92Raw214AdmittedMap':pin['priorScopeRawMap'],'priorR92RawNotReobserved':True}
 E=a.evidence.resolve()
 for n,v in [('origin.json',origin),('expected-host.json',host),('prior-proof.json',proof)]:
  p=E/n
  if a.phase=='pre':write_json(p,v)
  else:assert read_regular(p)==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode(),n
 return P,origin,host
NATIVE_ROWS=['whole','hidden','child-prepared','child-framed','child-returned','group-prepared','reference-framed','reference-restored','empty','group-hidden','group-visible-restored','fresh']
WIRE={'r93-frame-group.glb':{'bytes':2100,'sha256':'d0f0b5bc6e9d81c7e9089e9ea4d06ec5ed6901848f11a0e0874f5c2ada859e1b'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb','tree.json')}|{'oracle.json'}|set(WIRE)
 assert len(expected)==50 and {p.name for p in N.iterdir()}==expected
 assert read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R93_FRAME_GROUP_NATIVE ',1)[1]for l in rows if 'R93_FRAME_GROUP_NATIVE ' in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R93_FRAME_GROUP_CONTROL ',1)[1].encode()for l in rows if 'R93_FRAME_GROUP_CONTROL ' in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert o['rows']==NATIVE_ROWS and all(o[k] is True for k in ('nativeReferenceOnly','actualDirectMeshFrameReturn','meshlessGroupDirectDenied','hiddenAndOutsideExcluded','allGroupVerticesInside','cameraOnlyDocumentGlbTreeExact','fullReferenceRestoreExact','visibilityUndoAndFreshExact'))
 assert len(o['ids'])==len(o['freshIds'])==9 and all(type(x) is int and 0<x<2**53 for x in o['ids']+o['freshIds']) and o['ids']+o['freshIds']==sorted(set(o['ids']+o['freshIds']))
 f={n:pair(read_regular(N/n))for n in sorted(expected)}
 assert {k:f[k]for k in WIRE}==WIRE
 ori={'schema':'tria-r93-native-frame-group-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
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
 assert {n for n in paths if '/'not in n}==meta and len([n for n in paths if n.startswith('native/')])==50 and len([n for n in paths if n.startswith('raw/')])==204 and len(paths)==274
 assert all(p.is_file()or p.is_dir()for p in E.rglob('*'))and all(not p.is_symlink()for p in E.rglob('*'))
 actual=read_regular(E/'actual.json');raw=strict(actual);r=strict(read_regular(E/'receipt.json'))
 assert r['classification']=='observed_missing_group_camera_frame' and r['allExact'] is True and r['actualTargetLanes']==2 and r['noJs']==2 and r['browserEvidenceFiles']==204
 assert r['raw']==pair(actual) and r['studio']==origin['studio'] and r['source']==raw['source'] and {k:r['source'][k]for k in host}==host
 assert raw['targetPassed'] is False and raw['signals']=={'errors':[],'external':[],'http':[]} and raw['playwright']=='1.62.1'
 assert r['native']['files']==50 and r['native']['completeCpuRgba']==12 and all(r['native'][k] is True for k in ('nativeReferenceOnly','actualDirectMeshFrameReturn','meshlessGroupDirectDenied','hiddenAndOutsideExcluded','allGroupVerticesInside','cameraOnlyDocumentGlbTreeExact','fullReferenceRestoreExact','visibilityUndoAndFreshExact'))
 assert len(r['views'])==len(raw['lanes'])==2
 for v,l,view in zip(r['views'],raw['lanes'],('desktop','mobile'),strict=True):
  assert v['view']==l['view']==view and v['actualTarget'] is l['want'] is False and v['rawFiles']==102 and v['retainedDirectMeshFrameReturn'] is v['retainedHierarchyVisibilityGesture'] is True and v['actualTypedDenials']==0
  assert v['visibleGroupBoundsFit'] is v['cameraOnlyFullDocumentGlbTreeExact'] is v['pausedReturnFullRawExact'] is False
  assert l['downloads']==0 and len(l['caps'])==26 and l['denials']==[] and l['oldDirectGroupDenied'] is True
  assert all(x['state']['nativeMethods']==[False,False] and x['state']['branchNative'] is None and x['state']['controls']['group'] is False and x['state']['controls']['branch'] is None for x in l['caps'].values())
 # Every archived byte exact, no omitted or invented raw path, source/capture state unchanged.
 m={}
 for l in read_regular(E/'SHA256SUMS').decode().splitlines():
  mm=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert mm
  n=mm[2];assert not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and PurePosixPath(n).as_posix()==n and n not in m
  m[n]=mm[1]
 assert set(m)==paths-{'SHA256SUMS'} and len(m)==273
 for n,d in m.items():assert H(read_regular(E/n))==d,n
 print('R93_STUDIO_OLD_HARD_PASS actualMissingGroupCameraFrame native50 browser204 archive274 manifest273 priorActualStudioNoRebuild')
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','native','hard'])
 for k in ('root','base','download','pages','evidence'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();T,B,pin,binding,pri,host=source(a);P,origin,host=prior_proof(a,T,B,pin,binding,pri,host)
 if a.phase=='pre':
  print('R93_STUDIO_OLD_PRIOR_PAGES_EXACT prior37 inputs288 canonical289 noOldStudioBuild')
 elif a.phase=='native':native(a,host)
 else:hard(a,P,origin,host,native(a,host))
if __name__=='__main__':main()
