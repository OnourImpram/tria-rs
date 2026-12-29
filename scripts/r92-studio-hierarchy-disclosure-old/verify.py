"""R92 exact prior accepted Pages adoption and old scoped Studio observation verification.
No Studio/Web build, no provider fetch here. Hosted downloader is separate and root owns dispatch.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import argparse,io,json,os,re,subprocess,sys,tarfile

BASE='c7e8fea3f25f7da723e5d6bace0705e51477e938'
BASE_TREE='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'
CANON='6fa18a528349902be0112bae40bcda8cfa517d0a'
CANON_TREE='5efb9162115d33554ab0dbb077ab8cc842a6c008'
OWNER='scripts/r92-studio-hierarchy-disclosure-old/'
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
 assert g(B,'show','-s','--format=%P','HEAD').decode().strip().split()==['eee52470ff5aa435c6b93271e918ae0a86987125','7dfe9a0bd74b144a79edbb3879b4bf93457d2342']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and job=='r92-studio-old' and run!=52465861000
 pinraw=tracked(T,OWNER+'source-pins.json');pin=strict(pinraw)
 assert pin['schema']=='tria-r92-studio-old-source-pins-v1' and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}
 assert pin['acceptedBase']=={'commit':BASE,'tree':BASE_TREE} and pin['acceptedStudioClosure']=={'count':284,'sha256':'83ae5c3ef0ca230b1009e2c60be9617c2a92f130d33be6dc31f5eab03ce3b607'}
 assert pin['newStudioOrWebWasmBuild'] is False and pin['oldBrowserObservationRequired'] is pin['oldNativeObservationRequired'] is True
 assert pin['priorPages']['run']==52465861000 and pin['priorPages']['buildJob']==162305573651 and pin['priorPages']['deployJob']==162314737765 and pin['priorPages']['artifact']==18122437081
 assert BASE_TREE=='c183a6b1cc7fc305577f00715cd0dd7b9eea922c'
 assert pin['priorPages']['archive']=={'bytes':2885539,'sha256':'dcb2622cdcbeef4267d8819d61840c416bbe9bb8dcad4dbdba83032ea01e3717'}
 assert pin['priorPages']['tar']=={'bytes':4362240,'sha256':'1f77701553619db2e6f3f5bfaaf729243a64306dc35ffe8617711ed47ae89b77'}
 assert pin['priorPages']['independentGuard']=={'bytes':288693,'sha256':'46249338c7d7c666167ddf4465a8aa0ad20442295685d9f8dabbbd494aba403c'} and pin['priorPages']['independentLiveJoin']=={'bytes':19850,'sha256':'2cb246b5a6b95646876b155b83ca0ef9c1df51e148a8853ba379119888dac2e6'} and pin['priorPages']['independentCheckpoint']=={'bytes':6522,'sha256':'6af673a91d68f69fb112e040dd84a82ed557f37797cfc41497004eae9617de13'}
 assert set(pin['ownerCanonicalFiles'])=={'apps/studio/src/lib.rs','apps/studio/src/r92_hierarchy_disclosure_tests.rs','scripts/r92-studio-hierarchy-disclosure/browser.cjs','scripts/r92-studio-hierarchy-disclosure/verify.py'}
 assert set(pin['acceptedProductFiles'])=={'apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs'}
 for n,p in pin['ownerCanonicalFiles'].items():
  raw=tracked(T,n);assert pair(raw)==p and raw==g(T,'show',CANON+':'+n),n
 for n,p in pin['acceptedProductFiles'].items():assert pair(tracked(B,n))==p and g(T,'show',BASE+':'+n)==(B/n).read_bytes(),n
 pri=tracked(T,OWNER+'prior-studio-pages.build.json');assert pair(pri)==pin['priorBinding']=={'bytes':33796,'sha256':'2961c60aa9875f07313954af7e053ea720069195742184e507b9259dc5d9b404'}
 checkpoint=tracked(T,OWNER+'prior-pages-checkpoint.json');assert pair(checkpoint)==pin['priorPages']['independentCheckpoint']
 ck=strict(checkpoint);assert ck['checkout']==BASE and ck['tree']==BASE_TREE and ck['provider']['run']==52465861000 and ck['provider']['build']==ck['provider']['deploy']=='success'
 assert ck['provider']['deployment']=={'artifact':18122437081,**pin['priorPages']['archive']} and ck['provider']['deploymentTar']==pin['priorPages']['tar']
 assert ck['actual']['allCurrentGuardReceiptsLiteralReplay'] is True and ck['actual']['allCurrentFrozenGuards']==30 and ck['actual']['newRaw501LiteralScopedV1Original']==501
 assert ck['actual']['noHistoricalOrSameTreeRawDifferences'] is True and ck['actual']['priorSameTreePrRawLiteral4338']==4338
 prior_guard=tracked(T,OWNER+'prior-guards-independent.actual.json');assert pair(prior_guard)==pin['priorPages']['independentGuard']
 pg=strict(prior_guard);assert pg['checkout']==BASE and pg['tree']==BASE_TREE and pg['provider']['run']==52465861000 and pg['provider']['build']==pg['provider']['deploy']=='success' and pg['provider']['previewArtifact']==18122437081
 assert pg['allCurrentExact'] is True and len(pg['currentGuardReplays'])==30 and pg['pureTestsActual']==69 and pg['allHistoricalCompleteAndScopedRawLiteral'] is True and not pg['priorPrRawDifferences']
 assert pg['currentPreviewAll37']==pin['priorPages']['all37Members'] and pg['studio']==pin['priorStudio']
 assert pg['newScopeActualCount']==519 and pg['newScopedRawLiteralCount']==501 and pg['newScopedRawDiff']==[]
 rawpin=tracked(T,OWNER+'prior-scope-raw.json');assert pair(rawpin)==pin['priorScopeRawMap']=={'bytes':75715,'sha256':'e78f0e4c28f7d1026b5ea9461acd5f49f60257e617cfbc81119caaaedb5714fd'}
 rb=strict(rawpin);assert rb['schema']=='tria-r92-prior-r91-studio-raw-admitted-v1' and rb['source']==pin['acceptedBase'] and rb['mainStream']==ck['maps']['stream']['actual']==pg['streamReceipt']
 assert rb['priorCorrectedV1Original']=={'bytes':13560594,'sha256':'932e36e19a872251d968e424c66086afca4171f7c0ab2bbe3b43f7ff29ee3f89'} and rb['priorCorrectedV2PureReuseReceipt']=={'bytes':10724,'sha256':'db555d16a04aa4bd062d73f879f108c4093c604bfc77fcdba7b61ac62caf3bea'}
 assert len(rb['raw'])==501 and len([n for n in rb['raw'] if n.startswith('native/')])==37 and len([n for n in rb['raw'] if n.startswith('raw/')])==464
 assert all(type(x['bytes']) is int and x['bytes']>0 and re.fullmatch('[a-f0-9]{64}',x['sha256']) for x in rb['raw'].values())

 live=tracked(T,OWNER+'prior-live-join.json');assert pair(live)==pin['priorPages']['independentLiveJoin']
 lj=strict(live);assert lj['checkout']==BASE and lj['all37Exact'] is True and lj['all37HTTP200'] is True and lj['totalBytes']==4319675 and lj['deploymentOriginal']==pin['priorPages']['archive'] and lj['deploymentInnerTar']==pin['priorPages']['tar']
 assert {n:v['tar']for n,v in lj['rows'].items()}==pin['priorPages']['all37Members']
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 base_inputs=input_snapshot(B,names(B),'studio');current_inputs=input_snapshot(T,names(T),'studio');binding=strict(pri)
 assert binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build'
 assert base_inputs==binding['inputs'] and len(base_inputs['files'])==284 and base_inputs['sha256']=='83ae5c3ef0ca230b1009e2c60be9617c2a92f130d33be6dc31f5eab03ce3b607'
 assert len(current_inputs['files'])==285 and current_inputs['sha256']=='9f69e3e1d7c91178b569b4ecc276bd7ed9b77db71355f12d2aff63148be27277' and {'count':285,'sha256':current_inputs['sha256']}==pin['canonicalStudioClosure']
 for n,h in base_inputs['files'].items():assert H(tracked(B,n))==h and H(g(T,'show',BASE+':'+n))==h,n
 for n,h in current_inputs['files'].items():assert H(tracked(T,n))==h and H(g(T,'show',CANON+':'+n))==h,n
 assert set(current_inputs['files'])-set(base_inputs['files'])=={'apps/studio/src/r92_hierarchy_disclosure_tests.rs'} and set(base_inputs['files'])<=set(current_inputs['files'])
 assert {n for n,h in base_inputs['files'].items()if current_inputs['files'][n]!=h}=={'apps/studio/src/lib.rs'}
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r92_hierarchy_disclosure_tests;\n'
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
 assert embed==binding['embedded_wasm_sha256']=='b19e49b72b33dc5a3204c460a89f5bf842a5b54cc231b3be42c29edbfb7adecd'
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)}
 assert binding['compiled_wasm_sha256']=='eb6a3bb6735c071c6a483ef0bd074a991e25a383fae31f6321cb2677e3d7d8ff'
 built={**pair(sb),'bindingBytes':len(pri),'bindingSha256':H(pri),'embeddedWasmSha256':embed,'inputCount':284,'inputSha256':binding['inputs']['sha256']}
 assert built==pin['priorStudio']
 origin={'schema':'tria-r92-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':52465861000,'attempt':1,'job':'build'},'studio':built}
 proof={'schema':'tria-r92-old-studio-prior-deployed-pages-proof-v1','source':{'acceptedBase':pin['acceptedBase'],'canonical':pin['canonical'],'host':host},'priorPages':pin['priorPages'],'priorBinding':pair(pri),'actualPriorTarRead':True,'priorOuterArchiveProviderPinNotLocalReread':True,'exact37Files':True,'exact35SourceStaticFiles':True,'tarDirectories':dirs,'priorStudio':built,'actualPriorNativeOrBrowserReused':False,'newStudioOrWebWasmBuild':False,'newNativeAndBrowserObservationRequired':True,'priorR91Raw501AdmittedMap':pin['priorScopeRawMap'],'priorR91RawNotReobserved':True}
 E=a.evidence.resolve()
 for n,v in [('origin.json',origin),('expected-host.json',host),('prior-proof.json',proof)]:
  p=E/n
  if a.phase=='pre':write_json(p,v)
  else:assert read_regular(p)==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode(),n
 return P,origin,host
NATIVE_ROWS=['local','branch','deep','clear','hidden-in-place','visibility-restored','deleted','restored','fresh']
WIRE={'r92-hierarchy-disclosure.glb':{'bytes':2228,'sha256':'e72aa56cefd3f583f23260d4c340bb72d0fb7f991f018f5af7fae8216388918d'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb','tree.json')}|{'oracle.json'}|set(WIRE)
 assert len(expected)==38 and {p.name for p in N.iterdir()}==expected
 assert read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R92_HIERARCHY_DISCLOSURE_NATIVE ',1)[1]for l in rows if 'R92_HIERARCHY_DISCLOSURE_NATIVE ' in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R92_HIERARCHY_DISCLOSURE_CONTROL ',1)[1].encode()for l in rows if 'R92_HIERARCHY_DISCLOSURE_CONTROL ' in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert o['rows']==NATIVE_ROWS and all(o[k] is True for k in ('nativeReferenceOnly','actualParentDepth20','legacyCappedDepth17','selectionExportExact','visibilityAndTombstoneUndoExact','freshSceneExact'))
 assert len(o['ids'])==len(o['freshIds'])==26 and all(type(x) is int and 0<x<2**53 for x in o['ids']+o['freshIds']) and o['ids']+o['freshIds']==sorted(set(o['ids']+o['freshIds']))
 f={n:pair(read_regular(N/n))for n in sorted(expected)}
 assert {k:f[k]for k in WIRE}==WIRE
 ori={'schema':'tria-r92-native-hierarchy-disclosure-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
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
 assert {n for n in paths if '/'not in n}==meta and len([n for n in paths if n.startswith('native/')])==38 and len([n for n in paths if n.startswith('raw/')])==122 and len(paths)==180
 assert all(p.is_file()or p.is_dir()for p in E.rglob('*'))and all(not p.is_symlink()for p in E.rglob('*'))
 actual=read_regular(E/'actual.json');raw=strict(actual);r=strict(read_regular(E/'receipt.json'))
 assert r['classification']=='observed_missing_hierarchy_disclosure' and r['allExact'] is True and r['actualTargetLanes']==2 and r['noJs']==2 and r['browserEvidenceFiles']==122
 assert r['raw']==pair(actual) and r['studio']==origin['studio'] and r['source']==raw['source'] and {k:r['source'][k]for k in host}==host
 assert raw['targetPassed'] is False and raw['signals']=={'errors':[],'external':[],'http':[]} and raw['playwright']=='1.62.1'
 assert r['native']['files']==38 and r['native']['nativeReferenceOnly'] is True and r['native']['trueDepth20'] is True and r['native']['legacyDepth17'] is True and r['native']['selectionExportsExact'] is True and r['native']['visibilityAndTombstoneUndoExact'] is True
 assert len(r['views'])==len(raw['lanes'])==2
 for v,l,view in zip(r['views'],raw['lanes'],('desktop','mobile'),strict=True):
  assert v['view']==l['view']==view and v['actualTarget'] is l['want'] is False and v['rawFiles']==61 and v['retainedHealthy'] is True and v['viewOnlyRgbaDocumentGlbSerialExact'] is True and v['nativeSelectionOnActivationOnly'] is True and v['visibilityAndTombstoneUndoExact'] is True
  assert not v['actualDepth20'] and not v['unfoldedAncestorFind'] and not v['twoIndependentFolds']
  assert l['downloadCount']==2 and len(l['caps'])==20 and all(x['state']['parentMethod'] is False and x['state']['parents'] is None and x['state']['controls']['group'] is False and all(y['expanded'] is None and y['hidden'] is False for y in x['state']['hierarchy']) for x in l['caps'].values())
 # Every archived byte exact, no omitted or invented raw path, source/capture state unchanged.
 m={}
 for l in read_regular(E/'SHA256SUMS').decode().splitlines():
  mm=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert mm
  n=mm[2];assert not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and PurePosixPath(n).as_posix()==n and n not in m
  m[n]=mm[1]
 assert set(m)==paths-{'SHA256SUMS'} and len(m)==179
 for n,d in m.items():assert H(read_regular(E/n))==d,n
 print('R92_STUDIO_OLD_HARD_PASS actualMissingDisclosure native38 browser122 archive180 manifest179 priorActualStudioNoRebuild')
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','native','hard'])
 for k in ('root','base','download','pages','evidence'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();T,B,pin,binding,pri,host=source(a);P,origin,host=prior_proof(a,T,B,pin,binding,pri,host)
 if a.phase=='pre':
  print('R92_STUDIO_OLD_PRIOR_PAGES_EXACT prior37 inputs284 canonical285 noOldStudioBuild')
 elif a.phase=='native':native(a,host)
 else:hard(a,P,origin,host,native(a,host))
if __name__=='__main__':main()
