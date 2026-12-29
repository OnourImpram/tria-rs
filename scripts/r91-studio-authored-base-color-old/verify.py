"""R91 exact prior accepted Pages adoption and old scoped Studio observation verification.
No Studio/Web build, no provider fetch here. Hosted downloader is separate and root owns dispatch.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import argparse,io,json,os,re,subprocess,sys,tarfile

BASE='eee52470ff5aa435c6b93271e918ae0a86987125'
BASE_TREE='81e16a1d91f1b251d0292625295209d85ab0b5db'
CANON='dee476c85ab76c98053fdf0529093257949a8a63'
CANON_TREE='e01d3a1850afb16f3da15b0e9f7fc6e1f38e4361'
OWNER='scripts/r91-studio-authored-base-color-old/'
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
 assert g(B,'show','-s','--format=%P','HEAD').decode().strip().split()==['3701e887bccf1c54a2c3b54ec864ef1f61241652','8b219d538de098965c47531c257fe683dde733d5']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and job=='r91-studio-old' and run!=52445763157
 pinraw=tracked(T,OWNER+'source-pins.json');pin=strict(pinraw)
 assert pin['schema']=='tria-r91-studio-old-source-pins-v1' and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}
 assert pin['acceptedBase']=={'commit':BASE,'tree':BASE_TREE} and pin['acceptedStudioClosure']=={'count':282,'sha256':'a8394d2cb3482f717e98c56975e8914c1e4ec7be46995f0d8e8396c965dae8d7'}
 assert pin['newStudioOrWebWasmBuild'] is False and pin['oldBrowserObservationRequired'] is pin['oldNativeObservationRequired'] is True
 assert pin['priorPages']['run']==52445763157 and pin['priorPages']['buildJob']==162239487381 and pin['priorPages']['deployJob']==162247963944 and pin['priorPages']['artifact']==18113717651
 assert BASE_TREE=='81e16a1d91f1b251d0292625295209d85ab0b5db'
 assert pin['priorPages']['archive']=={'bytes':2882737,'sha256':'b812bd22e9620866fcdf42a0baecce7b41f5b60a3480f59fd19e2187ce7333d8'}
 assert pin['priorPages']['tar']=={'bytes':4341760,'sha256':'8fdbdba8bacb9c72ef72e0e23db48aa2102a6a12cf9815dad1d33a6c8f93656f'}
 assert pin['priorPages']['independentGuard']=={'bytes':282144,'sha256':'009245bcae60d9878d25b42aec15deb41543a466ba5360cb507d2c133e902533'} and pin['priorPages']['independentLiveJoin']=={'bytes':19850,'sha256':'17871efebaa7ce24c5121ada81874da2deb80e792ac84d4bf374b0099b701f0a'} and pin['priorPages']['independentCheckpoint']=={'bytes':6809,'sha256':'c092becd2dbf78e6981b4d1b3a784dd4d9e3083649ec5ebf4b0ecb9411d5528d'}
 assert set(pin['ownerCanonicalFiles'])=={'apps/studio/src/lib.rs','apps/studio/src/r91_authored_base_color_tests.rs','scripts/r91-studio-authored-base-color/browser.cjs','scripts/r91-studio-authored-base-color/verify.py'}
 assert set(pin['acceptedProductFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs'}
 for n,p in pin['ownerCanonicalFiles'].items():
  raw=tracked(T,n);assert pair(raw)==p and raw==g(T,'show',CANON+':'+n),n
 for n,p in pin['acceptedProductFiles'].items():assert pair(tracked(B,n))==p and g(T,'show',BASE+':'+n)==(B/n).read_bytes(),n
 pri=tracked(T,OWNER+'prior-studio-pages.build.json');assert pair(pri)==pin['priorBinding']=={'bytes':33549,'sha256':'fb89c04244dc9f65f09b6550af37258f860a1cfb12c4fe337db2a76bbc8c3055'}
 checkpoint=tracked(T,OWNER+'prior-pages-checkpoint.json');assert pair(checkpoint)==pin['priorPages']['independentCheckpoint']
 ck=strict(checkpoint);assert ck['checkout']==BASE and ck['tree']==BASE_TREE and ck['provider']['run']==52445763157 and ck['provider']['build']==ck['provider']['deploy']=='success'
 assert ck['provider']['deployment']=={'artifact':18113717651,**pin['priorPages']['archive']} and ck['provider']['deploymentTar']==pin['priorPages']['tar']
 assert ck['actual']['allCurrentGuardReceiptsLiteralReplay'] is True and ck['actual']['allCurrentFrozenGuards']==29 and ck['actual']['newRaw461LiteralScopedV1Original']==461
 assert ck['actual']['noHistoricalOrSameTreeRawDifferences'] is True and ck['actual']['priorSameTreePrRawLiteral3837']==3837
 prior_guard=tracked(T,OWNER+'prior-guards-independent.actual.json');assert pair(prior_guard)==pin['priorPages']['independentGuard']
 pg=strict(prior_guard);assert pg['checkout']==BASE and pg['tree']==BASE_TREE and pg['provider']['run']==52445763157 and pg['provider']['build']==pg['provider']['deploy']=='success' and pg['provider']['previewArtifact']==18113717651
 assert pg['allCurrentExact'] is True and len(pg['currentGuardReplays'])==29 and pg['pureTestsActual']==68 and pg['allHistoricalCompleteAndScopedRawLiteral'] is True and not pg['priorPrRawDifferences']
 assert pg['currentPreviewAll37']==pin['priorPages']['all37Members'] and pg['studio']==pin['priorStudio']
 live=tracked(T,OWNER+'prior-live-join.json');assert pair(live)==pin['priorPages']['independentLiveJoin']
 lj=strict(live);assert lj['checkout']==BASE and lj['all37Exact'] is True and lj['all37HTTP200'] is True and lj['totalBytes']==4306474 and lj['deploymentOriginal']==pin['priorPages']['archive'] and lj['deploymentInnerTar']==pin['priorPages']['tar']
 assert {n:v['tar']for n,v in lj['rows'].items()}==pin['priorPages']['all37Members']
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 base_inputs=input_snapshot(B,names(B),'studio');current_inputs=input_snapshot(T,names(T),'studio');binding=strict(pri)
 assert binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build'
 assert base_inputs==binding['inputs'] and len(base_inputs['files'])==282 and base_inputs['sha256']=='a8394d2cb3482f717e98c56975e8914c1e4ec7be46995f0d8e8396c965dae8d7'
 assert len(current_inputs['files'])==283 and current_inputs['sha256']=='d63a8afeae6d8360c7b8715586949add4d7fb1f720cb7a2a3b2db5a2c730a06c' and {'count':283,'sha256':current_inputs['sha256']}==pin['canonicalStudioClosure']
 for n,h in base_inputs['files'].items():assert H(tracked(B,n))==h and H(g(T,'show',BASE+':'+n))==h,n
 for n,h in current_inputs['files'].items():assert H(tracked(T,n))==h and H(g(T,'show',CANON+':'+n))==h,n
 assert set(current_inputs['files'])-set(base_inputs['files'])=={'apps/studio/src/r91_authored_base_color_tests.rs'} and set(base_inputs['files'])<=set(current_inputs['files'])
 assert {n for n,h in base_inputs['files'].items()if current_inputs['files'][n]!=h}=={'apps/studio/src/lib.rs'}
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r91_authored_base_color_tests;\n'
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
 assert embed==binding['embedded_wasm_sha256']=='7e15ffce068b0dc7f3c8f0aea0cb9a87e12490da14fcbd5834fc356572a2f80e'
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)}
 assert binding['compiled_wasm_sha256']=='5924519e32e5399bd5eda2613de13b940105164ec864531d77d42fea717b9ae5'
 built={**pair(sb),'bindingBytes':len(pri),'bindingSha256':H(pri),'embeddedWasmSha256':embed,'inputCount':282,'inputSha256':binding['inputs']['sha256']}
 assert built==pin['priorStudio']
 origin={'schema':'tria-r91-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':52445763157,'attempt':1,'job':'build'},'studio':built}
 proof={'schema':'tria-r91-old-studio-prior-deployed-pages-proof-v1','source':{'acceptedBase':pin['acceptedBase'],'canonical':pin['canonical'],'host':host},'priorPages':pin['priorPages'],'priorBinding':pair(pri),'actualPriorTarRead':True,'priorOuterArchiveProviderPinNotLocalReread':True,'exact37Files':True,'exact35SourceStaticFiles':True,'tarDirectories':dirs,'priorStudio':built,'actualPriorNativeOrBrowserReused':False,'newStudioOrWebWasmBuild':False,'newNativeAndBrowserObservationRequired':True}
 E=a.evidence.resolve()
 for n,v in [('origin.json',origin),('expected-host.json',host),('prior-proof.json',proof)]:
  p=E/n
  if a.phase=='pre':write_json(p,v)
  else:assert read_regular(p)==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode(),n
 return P,origin,host
NATIVE_ROWS=['before','roughness-edited','roughness-undo','roughness-redo','roughness-restored','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh']
WIRE={'r91-base-color.glb':{'bytes':1444,'sha256':'8e16013fd705ca52dcfa08c3e0e9d347ffec5056db9c15ba60d260032253f741'},'r91-animated.glb':{'bytes':1876,'sha256':'952c9716f5b3746442087271d8fa92f0f07e5f725dbb06fb5382afa0a771eb7e'},'r91-unsupported.glb':{'bytes':2300,'sha256':'91a2256440f2f9df8b833581a5d15e40cddf0b09befd90518497279f86a8b3f0'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb')}|{'oracle.json'}|set(WIRE)
 assert len(expected)==37 and {p.name for p in N.iterdir()}==expected
 assert read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R91_BASE_COLOR_NATIVE ',1)[1]for l in rows if 'R91_BASE_COLOR_NATIVE ' in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R91_BASE_COLOR_CONTROL ',1)[1].encode()for l in rows if 'R91_BASE_COLOR_CONTROL ' in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert o['rows']==NATIVE_ROWS and all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','uniqueAndSharedHandlesExact','temporaryOverrideNotAuthored','oldRoughnessHistoryExact','earlierFrameImmutable','completeUndoRedoExact','animatedStaticExportDenied','unsupportedBindingsAdmitted'))
 f={n:pair(read_regular(N/n))for n in sorted(expected)}
 assert {k:f[k]for k in WIRE}==WIRE
 ori={'schema':'tria-r91-native-base-color-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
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
 assert {n for n in paths if '/'not in n}==meta and len([n for n in paths if n.startswith('native/')])==37 and len([n for n in paths if n.startswith('raw/')])==182 and len(paths)==239
 assert all(p.is_file()or p.is_dir()for p in E.rglob('*'))and all(not p.is_symlink()for p in E.rglob('*'))
 actual=read_regular(E/'actual.json');raw=strict(actual);r=strict(read_regular(E/'receipt.json'))
 assert r['classification']=='observed_missing_selected_authored_base_color' and r['allExact'] is True and r['actualTargetLanes']==2 and r['noJs']==2 and r['browserEvidenceFiles']==182
 assert r['raw']==pair(actual) and r['studio']==origin['studio'] and r['source']==raw['source'] and {k:r['source'][k]for k in host}==host
 assert raw['targetPassed'] is False and raw['signals']=={'errors':[],'external':[],'http':[]} and raw['playwright']=='1.62.1'
 assert r['native']['files']==37 and r['native']['nativeReferenceOnly'] is True and r['native']['completeUndoRedoExact'] is True and r['native']['oldRoughnessHistoryExact'] is True
 assert len(r['views'])==len(raw['lanes'])==2
 for v,l,view in zip(r['views'],raw['lanes'],('desktop','mobile'),strict=True):
  assert v['view']==l['view']==view and v['actualTarget'] is l['want'] is False and v['completeRows']==31 and v['rawFiles']==91 and v['typedDenials']==0 and v['retainedHealthy'] is True and v['completeMaterialOnlyEdit'] is False and v['nativeUndoRedoExact'] is False
  assert l['denials']==[] and l['downloadCount']==2 and all(x['state']['nativeMethods']==[False,False] and x['state']['native'] is None and x['state']['controls']['group'] is False for x in l['caps'].values())
 # Every archived byte exact, no omitted or invented raw path, source/capture state unchanged.
 m={}
 for l in read_regular(E/'SHA256SUMS').decode().splitlines():
  mm=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert mm
  n=mm[2];assert not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and PurePosixPath(n).as_posix()==n and n not in m
  m[n]=mm[1]
 assert set(m)==paths-{'SHA256SUMS'} and len(m)==238
 for n,d in m.items():assert H(read_regular(E/n))==d,n
 print('R91_STUDIO_OLD_HARD_PASS actualMissing2 native37 browser182 archive239 manifest238 priorActualStudioNoRebuild')
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','native','hard'])
 for k in ('root','base','download','pages','evidence'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();T,B,pin,binding,pri,host=source(a);P,origin,host=prior_proof(a,T,B,pin,binding,pri,host)
 if a.phase=='pre':
  print('R91_STUDIO_OLD_PRIOR_PAGES_EXACT prior37 inputs282 canonical283 noOldStudioBuild')
 elif a.phase=='native':native(a,host)
 else:hard(a,P,origin,host,native(a,host))
if __name__=='__main__':main()
