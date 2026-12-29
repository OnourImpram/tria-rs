"""R90 exact prior accepted Pages adoption and old scoped Studio observation verification.
No Studio/Web build, no provider fetch here. Hosted downloader is separate and root owns dispatch.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
from collections import Counter
import argparse,io,json,os,re,subprocess,sys,tarfile

BASE='3701e887bccf1c54a2c3b54ec864ef1f61241652'
BASE_TREE='9ee55b6c62f4e7297ba75f91ece551bf264d0e8d'
CANON='5337bb2ba821b8ea66cd0ee1fd8272f80459ac28'
CANON_TREE='73d5fac380054c2809fd7327fca0712e61f3ec82'
OWNER='scripts/r90-studio-local-rotation-old/'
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
 assert g(B,'show','-s','--format=%P','HEAD').decode().strip().split()==['6ed7ff8397fcfb49ac061867947e83d28545a8fa','6ee091d47db9a0136b691b50550fc5efdb4ec5ef']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and job=='r90-studio-old' and run!=52421923598
 pinraw=tracked(T,OWNER+'source-pins.json');pin=strict(pinraw)
 assert pin['schema']=='tria-r90-studio-old-source-pins-v1' and pin['canonical']=={'commit':CANON,'tree':CANON_TREE,'parent':BASE}
 assert pin['acceptedBase']=={'commit':BASE,'tree':BASE_TREE}
 assert pin['priorPages']['run']==52421923598 and pin['priorPages']['buildJob']==162159746337 and pin['priorPages']['deployJob']==162166330064 and pin['priorPages']['artifact']==18102264205
 assert pin['priorPages']['archive']=={'bytes':2882501,'sha256':'1013164106f9b2e4fd4a7d52ab217e6fdc7f95479864819a9154064bffd2e22b'}
 assert pin['priorPages']['tar']=={'bytes':4331520,'sha256':'9577359e871d38e65db05da6c9c1285d02eed17c4736b5e12e7fdaf2a04a58af'}
 assert pin['priorPages']['independentGuard']=={'bytes':273850,'sha256':'38fcd5443a042351a4228e0a0a5bdb2b785d4ea16c6aafc49079e9720834990d'} and pin['priorPages']['independentLiveJoin']=={'bytes':19850,'sha256':'191d4cc2f7f961498e977c462fd9e9f58a3069c67d0f92ce98fb23b9c6e80947'} and pin['priorPages']['independentCheckpoint']=={'bytes':7940,'sha256':'98d33a04731687fadee1564d0b7544aafa6118a9c8cd0e0477b2f54ab6835f87'}
 for n,p in pin['ownerCanonicalFiles'].items():
  raw=tracked(T,n);assert pair(raw)==p and raw==g(T,'show',CANON+':'+n),n
 for n,p in pin['acceptedProductFiles'].items():assert pair(tracked(B,n))==p and g(T,'show',BASE+':'+n)==(B/n).read_bytes(),n
 pri=tracked(T,OWNER+'prior-studio-pages.build.json');assert pair(pri)==pin['priorBinding']=={'bytes':33192,'sha256':'004e1e41e75f165a874fa01f484b868c145cc8a16b55e59fdde81eb979f7a9d9'}
 checkpoint=tracked(T,OWNER+'prior-pages-checkpoint.json');assert pair(checkpoint)==pin['priorPages']['independentCheckpoint']
 ck=strict(checkpoint);assert ck['checkout']==BASE and ck['tree']==BASE_TREE and ck['provider']['run']==52421923598 and ck['provider']['build']==ck['provider']['deploy']=='success'
 assert ck['provider']['deployment']=={'artifact':18102264205,**pin['priorPages']['archive']} and ck['provider']['deploymentTar']==pin['priorPages']['tar']
 assert ck['actual']['allCurrentGuardReceiptsLiteralReplay'] is True and ck['actual']['allCurrentFrozenGuards']==28 and ck['actual']['newRaw470LiteralScopedV2Original']==470
 assert ck['actual']['noHistoricalOrSameTreeRawDifferences'] is True and ck['actual']['priorSameTreePrRawLiteral3376']==3376
 prior_guard=tracked(T,OWNER+'prior-guards-independent.actual.json');assert pair(prior_guard)==pin['priorPages']['independentGuard']
 pg=strict(prior_guard);assert pg['checkout']==BASE and pg['tree']==BASE_TREE and pg['provider']['run']==52421923598 and pg['provider']['build']==pg['provider']['deploy']=='success' and pg['provider']['previewArtifact']==18102264205
 assert pg['allCurrentExact'] is True and len(pg['currentGuardReplays'])==28 and pg['pureTestsActual']==67 and pg['allHistoricalCompleteAndScopedRawLiteral'] is True and not pg['priorPrRawDifferences']
 assert pg['currentPreviewAll37']==pin['priorPages']['all37Members'] and pg['studio']==pin['priorStudio']
 live=tracked(T,OWNER+'prior-live-join.json');assert pair(live)==pin['priorPages']['independentLiveJoin']
 lj=strict(live);assert lj['checkout']==BASE and lj['all37Exact'] is True and lj['all37HTTP200'] is True and lj['totalBytes']==4295730 and lj['deploymentOriginal']==pin['priorPages']['archive'] and lj['deploymentInnerTar']==pin['priorPages']['tar']
 assert {n:v['tar']for n,v in lj['rows'].items()}==pin['priorPages']['all37Members']
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 base_inputs=input_snapshot(B,names(B),'studio');current_inputs=input_snapshot(T,names(T),'studio');binding=strict(pri)
 assert binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='studio' and binding['mode']=='fresh_build'
 assert base_inputs==binding['inputs'] and len(base_inputs['files'])==279 and base_inputs['sha256']=='5f7723a00e7c71d86701c190b971a0290e2096ab48fb2ea99d6a930999bbf75f'
 assert len(current_inputs['files'])==280 and current_inputs['sha256']=='7ddb15ee56725c1e2608ba348dd9561d976193eb5ad45654b9917fed587155ae' and {'count':280,'sha256':current_inputs['sha256']}==pin['canonicalStudioClosure']
 for n,h in base_inputs['files'].items():assert H(tracked(B,n))==h and H(g(T,'show',BASE+':'+n))==h,n
 for n,h in current_inputs['files'].items():assert H(tracked(T,n))==h and H(g(T,'show',CANON+':'+n))==h,n
 assert set(current_inputs['files'])-set(base_inputs['files'])=={'apps/studio/src/r90_local_rotation_tests.rs'} and set(base_inputs['files'])<=set(current_inputs['files'])
 assert {n for n,h in base_inputs['files'].items()if current_inputs['files'][n]!=h}=={'apps/studio/src/lib.rs'}
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r90_local_rotation_tests;\n'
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
 assert embed==binding['embedded_wasm_sha256']=='f3af3be175e85fae46d0dca4a999eab9a02b2df5dac18716f6caa5917ca04440'
 assert binding['outputs']=={'dist/Tria-Studio.html':H(sb)}
 assert binding['compiled_wasm_sha256']=='0c08ed9579aac95a32ca71ff76fdcfef8da5a9bf5c6804eb5ea40fe1e5c670c4'
 built={**pair(sb),'bindingBytes':len(pri),'bindingSha256':H(pri),'embeddedWasmSha256':embed,'inputCount':279,'inputSha256':binding['inputs']['sha256']}
 assert built==pin['priorStudio']
 origin={'schema':'tria-r90-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':BASE,'tree':BASE_TREE},'compileOrigin':{'runId':52421923598,'attempt':1,'job':'build'},'studio':built}
 proof={'schema':'tria-r90-old-studio-prior-deployed-pages-proof-v1','source':{'acceptedBase':pin['acceptedBase'],'canonical':pin['canonical'],'host':host},'priorPages':pin['priorPages'],'priorBinding':pair(pri),'actualPriorTarRead':True,'priorOuterArchiveProviderPinNotLocalReread':True,'exact37Files':True,'exact35SourceStaticFiles':True,'tarDirectories':dirs,'priorStudio':built,'actualPriorNativeOrBrowserReused':False,'newStudioOrWebWasmBuild':False,'newNativeAndBrowserObservationRequired':True}
 E=a.evidence.resolve()
 for n,v in [('origin.json',origin),('expected-host.json',host),('prior-proof.json',proof)]:
  p=E/n
  if a.phase=='pre':write_json(p,v)
  else:assert read_regular(p)==(json.dumps(v,sort_keys=True,indent=2)+'\n').encode(),n
 return P,origin,host
NATIVE_ROWS=['before','rotated','undo','redo','restore','translated','translation-undo','scaled','scale-undo','fresh']
WIRE={'static':{'bytes':2380,'sha256':'a4d502f12818682b330ae568733446a23adaff3b88bfb3391270901f9aa51641'},'negative':{'bytes':2380,'sha256':'01f7025376058731cfab496fa750cab39a6778617a69e217659feb436f948e7b'},'zero':{'bytes':2376,'sha256':'f4a4ed7656e594bd4d2c6a481becd6c4601422ac425ab49ebbfa1026ce5470ab'},'animated':{'bytes':2828,'sha256':'fe9c596855aedfa40f3832ffd963505b64d7f9d12b7f9ccd0a133254ead9527a'}}
def native(a,host):
 E=a.evidence.resolve();N=E/'native';expected={f'{n}.{ext}'for n in NATIVE_ROWS for ext in ('rgba','json','glb')}|{'oracle.json'}|{f'r90-local-rotation-{k}.glb'for k in WIRE}
 assert len(expected)==35 and {p.name for p in N.iterdir()}==expected
 assert read_regular(E/'native.exit')==b'0\n'
 rows=read_regular(E/'native.stdout').decode().splitlines()
 assert [l.split('R90_ROTATION_NATIVE ',1)[1]for l in rows if 'R90_ROTATION_NATIVE ' in l]==NATIVE_ROWS
 ob=read_regular(N/'oracle.json');assert [l.split('R90_ROTATION_CONTROL ',1)[1].encode()for l in rows if 'R90_ROTATION_CONTROL ' in l]==[ob]
 assert sum('test result: ok. 1 passed; 0 failed; 0 ignored;'in l for l in rows)==1
 o=strict(ob);assert o['rows']==NATIVE_ROWS and all(o[k] is True for k in ('oneExistingHistoryCommand','nativeReferenceOnly','allFourSourceVariantsAdmitted','exactUnrelatedDocumentAndBindings','fullRestoreExact','antipodalMatrixExact','finiteWorldOverflowAndSingularDescendantWitnesses'))
 f={n:pair(read_regular(N/n))for n in sorted(expected)}
 assert {k:f[f'r90-local-rotation-{k}.glb']for k in WIRE}==WIRE
 ori={'schema':'tria-r90-native-local-rotation-origin-v1','mode':'fresh_for_observation','source':{'commit':host['commit'],'tree':host['tree']},'nativeExit':0,'oracle':f['oracle.json'],'files':f,'host':{'checkout':host['commit'],'tree':host['tree'],**{k:host[k]for k in ('runId','attempt','job')}}}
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
 assert {n for n in paths if '/'not in n}==meta and len([n for n in paths if n.startswith('native/')])==35 and len([n for n in paths if n.startswith('raw/')])==184 and len(paths)==239
 assert all(p.is_file()or p.is_dir()for p in E.rglob('*'))and all(not p.is_symlink()for p in E.rglob('*'))
 actual=read_regular(E/'actual.json');raw=strict(actual);r=strict(read_regular(E/'receipt.json'))
 assert r['schema']=='tria-r90-studio-local-rotation-receipt-v1' and r['classification']=='observed_missing_precise_rotation_controls_retained_healthy' and r['allExact'] is True and r['actualTargetLanes']==0 and r['noJs']==2 and r['browserEvidenceFiles']==184
 assert r['raw']==pair(actual) and r['studio']==origin['studio'] and r['source']==raw['source'] and {k:r['source'][k]for k in host}==host
 assert raw['targetPassed'] is False and raw['signals']=={'errors':[],'external':[],'http':[]} and raw['playwright']=='1.62.1'
 assert r['native']['files']==35 and r['native']['nativeReferenceOnly'] is True and r['native']['completeUndoRedoExact'] is True and r['native']['translationScaleRetained'] is True
 assert len(r['views'])==len(raw['lanes'])==2
 for v,l,view in zip(r['views'],raw['lanes'],('desktop','mobile'),strict=True):
  assert v['view']==l['view']==view and v['actualTarget'] is l['want'] is False and v['completeRows']==32 and v['rawFiles']==92 and v['typedDenials']==0 and v['legacyTranslationScaleGizmoRetained'] is True and v['actualPointerOwnerCancellationRetained'] is True and v['inactiveTabOrderRetained'] is True
 # Every archived byte exact, no omitted or invented raw path, source/capture state unchanged.
 m={}
 for l in read_regular(E/'SHA256SUMS').decode().splitlines():
  mm=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert mm
  n=mm[2];assert not PurePosixPath(n).is_absolute() and '..'not in PurePosixPath(n).parts and PurePosixPath(n).as_posix()==n and n not in m
  m[n]=mm[1]
 assert set(m)==paths-{'SHA256SUMS'} and len(m)==238
 for n,d in m.items():assert H(read_regular(E/n))==d,n
 print('R90_STUDIO_OLD_HARD_PASS actualMissing2 native35 browser184 archive239 manifest238 priorActualStudioNoRebuild')
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','native','hard'])
 for k in ('root','base','download','pages','evidence'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();T,B,pin,binding,pri,host=source(a);P,origin,host=prior_proof(a,T,B,pin,binding,pri,host)
 if a.phase=='pre':
  print('R90_STUDIO_OLD_PRIOR_PAGES_EXACT prior37 inputs279 canonical280 noOldStudioBuild')
 elif a.phase=='native':native(a,host)
 else:hard(a,P,origin,host,native(a,host))
if __name__=='__main__':main()
