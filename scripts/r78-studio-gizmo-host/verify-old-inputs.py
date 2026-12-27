"""R78 old browser proof: reuse exact admitted accepted-main hosted Pages bytes.
Never substitute a new Studio build or confuse native test and compile origins."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,subprocess,tarfile,stat,sys,os,re
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
def strict(b):
 def d(xs):
  q={}
  for k,v in xs:assert k not in q,(k,);q[k]=v
  return q
 return json.loads(b,object_pairs_hook=d,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def direct(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def regular(p):assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p;return p.read_bytes()
def exact(r,n):
 b=regular(r/n);assert b==direct(r,'show','HEAD:'+n),n;return b
def bind(a):
 T,B=a.test.resolve(),a.build.resolve();tc,tt=direct(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();bc,bt=direct(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert bc=='860977d59977eb43b973dde5b2b6e5995aa0b95c' and bt=='fd949c44a2362553485cae86de718d832626a163' and tc==os.environ['GITHUB_SHA']
 origin_raw=regular(a.origin.resolve());assert H(origin_raw)==a.origin_sha;origin=strict(origin_raw)
 assert origin['schema']=='tria-r78-studio-build-origin-v1' and origin['mode']=='reused_verified_main_pages' and origin['source']=={'commit':bc,'tree':bt}
 assert origin['compileOrigin']=={'runId':52063367654,'attempt':1,'job':'build'} and origin['compileOrigin']['runId']!=int(os.environ['GITHUB_RUN_ID'])
 assert origin['provider']['sourceTree']==bt and origin['provider']['buildJob']==160981293707 and origin['provider']['buildConclusion']=='success' and origin['provider']['deployConclusion']=='success'
 assert origin['provider']['pagesRun']==52063367654 and origin['provider']['deployJob']==160983636535 and all(type(origin['provider'][k]) is int and origin['provider'][k]>0 for k in ('deploymentArtifact','browserArtifact'))
 assert origin['provider']['liveExact']==36 and origin['provider']['archiveRegularFiles']==37
 # Both exact independent source parents. Exact expected helper delta is bound to the immutable origin.
 assert not direct(T,'status','--porcelain','--untracked-files=no') and not direct(B,'status','--porcelain','--untracked-files=no')
 assert direct(T,'cat-file','commit',tc).splitlines()[:2]==[b'tree '+tt.encode(),b'parent '+a.test_parent.encode()]
 assert not direct(T,'cat-file','commit',tc).splitlines()[2].startswith(b'parent ')
 assert direct(T,'rev-parse',a.test_parent+'^{tree}').decode().strip()==a.test_tree
 assert direct(T,'cat-file','commit',a.test_parent).splitlines()[:2]==[b'tree '+a.test_tree.encode(),b'parent '+bc.encode()]
 assert not direct(T,'cat-file','commit',a.test_parent).splitlines()[2].startswith(b'parent ')
 delta=direct(T,'diff','--name-status',a.test_parent,tc).decode().splitlines()
 expected_delta=origin['helperExpectedDelta'];assert type(expected_delta) is list and expected_delta==sorted(set(expected_delta),key=lambda x:x.split('\t',1)[1])
 assert all(re.fullmatch(r'[AM]\t(?:[A-Za-z0-9._/-]+)',x) and '..' not in PurePosixPath(x.split('\t',1)[1]).parts for x in expected_delta)
 assert {'A\tscripts/r78-studio-gizmo-host/origin.json','A\tscripts/r78-studio-gizmo-host/verify-old-inputs.py'}<=set(expected_delta)
 assert any(x.split('\t')[1].startswith('.github/workflows/') for x in expected_delta)
 assert delta==expected_delta,delta
 exact_pins={'apps/studio/src/lib.rs':'d9ec0299a26f120f92fc0e94ef30408819f69f0a19dcf005c0b49f43feb67e82','apps/studio/src/r78_gizmo_controls_tests.rs':'750d3bb4569a4a0000a9f5177951afc422e028d6b7c751b2547d23d322527400','scripts/r78-studio-gizmo/gizmo-browser.cjs':'f6c626e90cf4df0e46e5cbf8b2c04943b9737a44a0c44e519169246d36f4aea4','scripts/r78-studio-gizmo/verify-gizmo.py':'3899a9f29504114cb83da7c536ae74377cbfb97e944b3bdda28720af0b7ad324'}
 # lib test-only exact full hash supplied by frozen actual fixture path at bind.
 for n,h in exact_pins.items():assert len(h)==64 and H(exact(T,n))==h,n
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs','apps/studio/node_editor.js'):
  assert exact(T,n)==exact(B,n),n
 # Cross-run actions/download-artifact extracts the provider outer ZIP. Its original
 # identity is recorded independently in origin, and the downloaded tar + binding are
 # verified byte-for-byte to the admitted readback from those originals.
 ar=regular(a.tar.resolve());bb=regular(a.binding.resolve())
 assert pair(ar)==origin['deployTar'] and pair(bb)==origin['binding']
 rows={};seen=set();dest=a.pages.resolve();assert not dest.exists();dest.mkdir(parents=True)
 with tarfile.open(a.tar,'r:') as tf:
  for m in tf:
   p=PurePosixPath(m.name);n=p.as_posix()
   assert not p.is_absolute() and '..' not in p.parts and n not in seen
   seen.add(n)
   if m.isdir():continue
   assert m.isfile() and not m.issym() and not m.islnk() and n!='.'
   b=tf.extractfile(m).read();assert len(b)==m.size;rows[n]=pair(b)
   assert origin['members'][n]==rows[n]
   q=dest/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
 assert rows==origin['members'] and len(rows)==37
 assert rows['.nojekyll']==pair(b'')
 names=set(direct(B,'ls-tree','-r','--name-only','HEAD').decode().splitlines())
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import verify_binding,input_snapshot
 from build_pages import collect_pages_static,validate_landing
 from package import validate_studio,STUDIO
 source_static=collect_pages_static(B,names);assert len(source_static)==35 and set(rows)==validate_landing(source_static)
 for n,b in source_static.items():assert regular(dest/n)==b
 binding=strict(bb);assert binding['inputs']==input_snapshot(B,names,'studio')
 assert len(binding['inputs']['files'])==235 and binding['inputs']['sha256']=='3a3602d3e1d01756ee4389dc586dddecb0b6f815740bbfb5a8c33bcf4d23bb38'
 verify_binding(B,names,'studio',binding,{STUDIO:dest/'studio/index.html'})
 embedded=validate_studio(dest/'studio/index.html');built={**rows['studio/index.html'],'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':235,'inputSha256':binding['inputs']['sha256']}
 assert built==origin['studio']
 host={'commit':tc,'tree':tt,'buildCommit':bc,'buildTree':bt,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
 a.host.write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'allExact':True,'scope':'Exact actual accepted R77 main Pages artifact readback, separate R78 old observation host, no new WASM compile','origin':pair(origin_raw),'compileOrigin':origin['compileOrigin'],'source':host,'studio':built,'all37':rows,'canonicalTestParent':a.test_parent,'canonicalTestTree':a.test_tree,'helperDelta':delta},sort_keys=True,indent=2))
def check_native(a):
 T=a.test.resolve();tc,tt=direct(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();host=strict(a.host.read_bytes());assert (tc,tt)==(host['commit'],host['tree'])
 assert a.native_exit.read_bytes()==b'0\n'
 q=a.native.resolve();row_names=[('initial',0),('selected-hidden',0),('translate-world',30),('translate-local',30),('rotate-local',192),('scale-world',30),('scale-local',30),('hidden-restored',0),('no-target',0),('invalid-target',0)];denied=('hidden','no-target','invalid-target')
 ns={f'{n}.{ext}' for n,_ in row_names for ext in ('rgba','lines')}|{'oracle.json','r78-rotated.glb','document.json'}
 assert len(ns)==23 and set(p.name for p in q.iterdir())==ns
 rows={n:pair(regular(q/n)) for n in sorted(ns)};o=strict(regular(q/'oracle.json'))
 ls=a.native_stdout.read_text().splitlines();markers=[x.split('R78_GIZMO_NATIVE ',1)[1] for x in ls if 'R78_GIZMO_NATIVE ' in x];denials=[x.split('R78_GIZMO_DENIAL ',1)[1] for x in ls if 'R78_GIZMO_DENIAL ' in x]
 controls=[strict(x.split('R78_GIZMO_CONTROL ',1)[1].encode()) for x in ls if 'R78_GIZMO_CONTROL ' in x]
 assert markers==[f'{n} {count}' for n,count in row_names] and denials==list(denied) and controls==[o]
 assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
 n={'schema':'tria-r78-native-gizmo-origin-v1','mode':'fresh_for_observation','source':{'commit':tc,'tree':tt},'nativeExit':0,'oracle':rows['oracle.json'],'files':rows,'host':{'checkout':tc,'tree':tt,**{k:host[k] for k in ('runId','attempt','job')}}}
 a.native_origin.write_text(json.dumps(n,sort_keys=True,indent=2)+'\n')
 print(json.dumps(n,sort_keys=True,indent=2))
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('bind','native'))
 for n in ('test','build','origin','tar','binding','pages','host','native','native-exit','native-stdout','native-origin'):p.add_argument('--'+n,type=Path)
 for n in ('origin-sha','test-parent','test-tree'):p.add_argument('--'+n)
 a=p.parse_args();(bind if a.mode=='bind' else check_native)(a)
if __name__=='__main__':main()
