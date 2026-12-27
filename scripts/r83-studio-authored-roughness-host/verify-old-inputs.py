#!/usr/bin/env python3
"""R83 old-only source and exact previously deployed Studio proof, without recompiling Pages."""
import base64,hashlib,io,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(raw):
 def unique(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def identity(r):
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert all(re.fullmatch('[a-f0-9]{40}',x) for x in (c,t));return c,t
def commit_header(r,c,t,parents):
 b=git(r,'cat-file','commit',c)
 header=[b'tree '+t.encode(),*[b'parent '+p.encode() for p in parents]]
 assert b.splitlines()[:len(header)]==header and not b.splitlines()[len(header)].startswith(b'parent ')
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
def put(p,v):
 assert not p.exists();p.write_bytes((json.dumps(v,sort_keys=True,indent=2)+'\n').encode())
def preflight(T,B,tarpath,P,E,originpath):
 raw=originpath.read_bytes();o=strict(raw);assert o['schema']=='tria-r83-studio-build-origin-v1' and o['mode']=='reused_verified_main_pages'
 c,t=identity(T);bc,bt=identity(B);parent=o['testCanonical'];accepted=o['source'];assert (bc,bt)==(accepted['commit'],accepted['tree'])
 assert c==os.environ['GITHUB_SHA'] and not git(T,'status','--porcelain','--untracked-files=no') and not git(B,'status','--porcelain','--untracked-files=no')
 commit_header(T,c,t,[parent['commit']]);commit_header(T,parent['commit'],parent['tree'],[bc]);commit_header(B,bc,bt,o['mainRawParents'])
 assert git(T,'rev-parse',parent['commit']+'^{tree}').decode().strip()==parent['tree']
 # Root separately locks all helper paths; verify each owner test path direct
 # from the canonical and exact live product source (cfg(test) registration only).
 frozen=o['frozenTestFiles'];assert set(frozen)=={'apps/studio/src/lib.rs','apps/studio/src/r83_authored_roughness_tests.rs','scripts/r83-studio-authored-roughness/roughness-browser.cjs','scripts/r83-studio-authored-roughness/verify-roughness.py'}
 for n,w in frozen.items():
  b=(T/n).read_bytes();assert b==git(T,'show','HEAD:'+n)==git(T,'show',parent['commit']+':'+n),n
  assert pair(b)=={'bytes':w['bytes'],'sha256':w['sha256']} and git(T,'rev-parse','HEAD:'+n).decode().strip()==w['gitBlob'],n
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs','apps/studio/src/lib.rs'):
  before=git(B,'show','HEAD:'+n);assert before==(B/n).read_bytes()
  after=git(T,'show','HEAD:'+n)
  if n.endswith('lib.rs'):assert after==before+b'\n#[cfg(test)]\nmod r83_authored_roughness_tests;\n'
  else:assert before==after==(T/n).read_bytes()
 # The immutable admitted main artifact was downloaded by its exact run/name.
 # Check the entire literal inner TAR and every saved member, without trusting
 # extracted paths, arbitrary filenames or any network fetch during runtime.
 b=tarpath.read_bytes();assert pair(b)==o['deploymentInnerTar']
 expected=o['pagesFiles'];assert len(expected)==37 and not P.exists();P.mkdir()
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:') as a:
  names=set();dirs=[]
  for m in a.getmembers():
   if m.isdir():
    assert m.name in ('.','./migration','./assets','./studio','./recipes','./examples') and m.size==0;dirs.append(m.name);continue
   assert m.isfile() and m.name.startswith('./');n=m.name[2:];q=PurePosixPath(n)
   assert n in expected and n not in names and not q.is_absolute() and '..' not in q.parts and q.as_posix()==n
   v=a.extractfile(m).read();assert len(v)==m.size and pair(v)==expected[n];dst=P/n;dst.parent.mkdir(exist_ok=True,parents=True);assert not dst.exists();dst.write_bytes(v);names.add(n)
  assert names==set(expected) and len(dirs)==len(set(dirs))==6
 bb=base64.b64decode(o['bindingBase64'],validate=True);assert pair(bb)=={'bytes':o['studio']['bindingBytes'],'sha256':o['studio']['bindingSha256']}
 record=strict(bb);studio=P/'studio/index.html';sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import verify_binding,input_snapshot
 from package import validate_studio,STUDIO
 from build_pages import collect_pages_static,validate_landing,verify_output
 names=set(git(B,'ls-tree','-r','--name-only','HEAD').decode().splitlines())
 assert record['inputs']==input_snapshot(B,names,'studio') and len(record['inputs']['files'])==252
 for n,h in record['inputs']['files'].items():assert H(git(B,'show','HEAD:'+n))==H((B/n).read_bytes())==h,n
 verify_binding(B,names,'studio',record,{STUDIO:studio})
 static=collect_pages_static(B,names);assert len(static)==35
 verify_output(static,P,validate_landing(static));assert all((P/n).read_bytes()==v for n,v in static.items())
 embed=validate_studio(studio);assert record['mode']=='fresh_build' and record['embedded_wasm_sha256']==embed
 built={**pair(studio.read_bytes()),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embed,'inputCount':252,'inputSha256':record['inputs']['sha256']};assert built==o['studio']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>0 and attempt>0 and job=='studio-old' and run!=o['compileOrigin']['runId']
 current={'commit':c,'tree':t,'buildCommit':bc,'buildTree':bt,'runId':run,'attempt':attempt,'job':job}
 (E/'origin.json').write_bytes(raw);(E/'binding.json').write_bytes(bb);put(E/'expected-host.json',current)
 result={'allExact':True,'test':{'commit':c,'tree':t},'canonical':parent,'buildSource':accepted,'priorProvider':o['priorProvider'],'priorIndependentGuard':o['priorIndependentGuard'],'priorLiveReceipt':o['priorLiveReceipt'],'sameAdmittedMain37DeploymentBytes':True,'newStudioCompile':False,'actualInputClosure':built,'frozenTestFiles':frozen,'origin':pair(raw),'host':current}
 put(E/'preflight.json',result);print(json.dumps(result,sort_keys=True))
def native_origin(T,E):
 c,t=identity(T);host=strict((E/'expected-host.json').read_bytes())
 assert (c,t)==(host['commit'],host['tree']) and c==os.environ['GITHUB_SHA'] and not git(T,'status','--porcelain','--untracked-files=no')
 assert (E/'native.exit').read_bytes()==b'0\n'
 n=E/'native';rows=('before','temporary','temporary-reset','reference-edited','reference-undo','reference-redo','fresh')
 expected={f'{k}.{x}' for k in rows for x in ('rgba','json','glb')}|{'oracle.json','r83-roughness.glb','r83-animated.glb','r83-unsupported.glb'}
 assert len(expected)==25 and {p.name for p in n.iterdir()}==expected and all(p.is_file() and not p.is_symlink() for p in n.iterdir())
 oracle=strict((n/'oracle.json').read_bytes());lines=(E/'native.stdout').read_text().splitlines()
 assert [x.split('R83_ROUGHNESS_NATIVE ',1)[1] for x in lines if 'R83_ROUGHNESS_NATIVE ' in x]==list(rows)
 assert [strict(x.split('R83_ROUGHNESS_CONTROL ',1)[1]) for x in lines if 'R83_ROUGHNESS_CONTROL ' in x]==[oracle]
 assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in lines)
 files={p.name:pair(p.read_bytes()) for p in sorted(n.iterdir())}
 assert files['r83-roughness.glb']=={'bytes': 1436, 'sha256': 'a9c8b453d531135d6a6052590f850e0187da86a910752cf2c405b03b48a64527'}
 assert files['r83-animated.glb']=={'bytes': 1868, 'sha256': '34402e14d81610e809b65d90ffc1478190847f5fc41c99a6af24f81ef76a8eaa'}
 assert files['r83-unsupported.glb']=={'bytes': 2288, 'sha256': '7b11f710e0aa09fc898742f301755920ab4c08187fd66591eb918b42d0b1e8dd'}
 ori={'schema':'tria-r83-native-roughness-origin-v1','mode':'fresh_for_observation','source':{'commit':c,'tree':t},'nativeExit':0,'oracle':files['oracle.json'],'files':files,'host':{'checkout':c,'tree':t,**{k:host[k] for k in ('runId','attempt','job')}}}
 put(E/'native-origin.json',ori);print(json.dumps(ori,sort_keys=True))
def join(T,E):
 c,t=identity(T);host=strict((E/'expected-host.json').read_bytes());assert (c,t)==(host['commit'],host['tree']) and not git(T,'status','--porcelain','--untracked-files=no')
 assert (E/'native.exit').read_bytes()==b'0\n' and (E/'actual.exit').read_bytes()==b'1\n' and (E/'guard.exit').read_bytes()==b'0\n'
 assert not (E/'actual.stderr').read_bytes() and not (E/'guard.stderr').read_bytes()
 raw=(E/'actual.json').read_bytes();a=strict(raw);r=strict((E/'receipt.json').read_bytes())
 assert r['classification']=='observed_missing_selected_authored_roughness' and r['allExact'] and r['actualTargetLanes']==2 and r['raw']==pair(raw)
 assert a['targetPassed'] is False and a['signals']=={'errors':[],'external':[],'http':[]} and r['noJs']==2
 n=r['native'];assert n['files']==25 and n['completeCpuRgba']==7 and n['nativeReferenceOnly'] and n['uniqueAndSharedHandlesExact'] and n['temporaryOverrideNotAuthored'] and n['completeMaterialOnlyEdit'] and n['oneExistingHistoryCommand'] and n['completeUndoRedoExact']
 assert len(r['views'])==2 and [v['view'] for v in r['views']]==['desktop','mobile']
 assert all(not v['actualTarget'] and v['retainedHealthy'] and v['rawFiles']==55 and v['actualTypedDenials']==0 and not v['completeMaterialOnlyEdit'] and not v['nativeUndoRedoExact'] for v in r['views'])
 assert r['browserEvidenceFiles']==110
 assert len(list((E/'native').iterdir()))==25 and len(list((E/'raw').iterdir()))==110 and sum(p.is_file() for p in E.rglob('*'))==150
 print('Genuine old R83 two missing authored roughness controls, exact independent native history reference and retained actual temporary override and full export/browser controls.')
if __name__=='__main__':
 mode=sys.argv[1];a=[Path(x).resolve() for x in sys.argv[2:]]
 if mode=='preflight':assert len(a)==6;preflight(*a)
 elif mode=='native-origin':assert len(a)==2;native_origin(*a)
 elif mode=='join':assert len(a)==2;join(*a)
 else:raise ValueError(mode)
