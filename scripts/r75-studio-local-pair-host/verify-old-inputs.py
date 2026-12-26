"""R75 old browser proof: reuse exact admitted accepted-main hosted Pages bytes.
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
 assert bc=='a36f07a7518b4dc631627225895ff6f54f23f13c' and bt=='7b8f113a5c4f366cd998b1acbb37eab0e4617496' and tc==os.environ['GITHUB_SHA']
 origin_raw=regular(a.origin.resolve());assert H(origin_raw)==a.origin_sha;origin=strict(origin_raw)
 assert origin['schema']=='tria-r75-studio-build-origin-v1' and origin['mode']=='reused_verified_main_pages' and origin['source']=={'commit':bc,'tree':bt}
 assert origin['compileOrigin']=={'runId':52021853680,'attempt':1,'job':'build'} and origin['compileOrigin']['runId']!=int(os.environ['GITHUB_RUN_ID'])
 assert origin['provider']['sourceTree']==bt and origin['provider']['buildJob']==160847817725 and origin['provider']['buildConclusion']=='success' and origin['provider']['deployConclusion']=='success'
 assert origin['provider']['pagesRun']==52021853680 and all(type(origin['provider'][k]) is int and origin['provider'][k]>0 for k in ('deployJob','deploymentArtifact','browserArtifact'))
 assert origin['provider']['liveExact']==36 and origin['provider']['archiveRegularFiles']==37
 # Both exact independent source parents. Temporary helper delta exactly three paths.
 assert not direct(T,'status','--porcelain','--untracked-files=no') and not direct(B,'status','--porcelain','--untracked-files=no')
 assert direct(T,'cat-file','commit',tc).splitlines()[:2]==[b'tree '+tt.encode(),b'parent '+a.test_parent.encode()]
 assert not direct(T,'cat-file','commit',tc).splitlines()[2].startswith(b'parent ')
 assert direct(T,'rev-parse',a.test_parent+'^{tree}').decode().strip()==a.test_tree
 assert direct(T,'cat-file','commit',a.test_parent).splitlines()[:2]==[b'tree '+a.test_tree.encode(),b'parent '+bc.encode()]
 assert not direct(T,'cat-file','commit',a.test_parent).splitlines()[2].startswith(b'parent ')
 delta=direct(T,'diff','--name-status',a.test_parent,tc).decode().splitlines()
 expected_delta=origin['helperExpectedDelta'];assert type(expected_delta) is list and expected_delta==sorted(set(expected_delta),key=lambda x:x.split('\t',1)[1])
 assert all(re.fullmatch(r'[AM]\t(?:[A-Za-z0-9._/-]+)',x) and '..' not in PurePosixPath(x.split('\t',1)[1]).parts for x in expected_delta)
 assert {'A\tscripts/r75-studio-local-pair-host/origin.json','A\tscripts/r75-studio-local-pair-host/verify-old-inputs.py'}<=set(expected_delta)
 assert any(x.split('\t')[1].startswith('.github/workflows/') for x in expected_delta)
 assert delta==expected_delta,delta
 exact_pins={'apps/studio/src/lib.rs':'a49c93787363289b67057b0478bfc20012213b3f5a76debd6f6ca39c3427e163','apps/studio/src/r75_local_gltf_pair_tests.rs':'85fcf8ed1f144287b0c1b2ea0009b4099f770db30bb55da83defa5f58ca0602b','scripts/r75-studio-local-pair/pair-browser.cjs':'c280bec04a33ea40d03149bb18dd08c2748012ad7b5d392c09414dcda9fd2399','scripts/r75-studio-local-pair/verify-pair.py':'b58365c2cf9234ac7a32f10ba6d1a789f517d284f9c400e823ecfcfcfe885e3b'}
 # lib test-only exact full hash supplied by frozen actual fixture path at bind.
 for n,h in exact_pins.items():assert len(h)==64 and H(exact(T,n))==h,n
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs'):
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
 assert len(binding['inputs']['files'])==227 and binding['inputs']['sha256']=='18bd7552786366de05e1a181ee700279db3029b9d0648d481e17bae94f9278a3'
 verify_binding(B,names,'studio',binding,{STUDIO:dest/'studio/index.html'})
 embedded=validate_studio(dest/'studio/index.html');built={**rows['studio/index.html'],'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':227,'inputSha256':binding['inputs']['sha256']}
 assert built==origin['studio']
 host={'commit':tc,'tree':tt,'buildCommit':bc,'buildTree':bt,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
 a.host.write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'allExact':True,'scope':'Exact actual accepted R74 main Pages artifact readback, separate R75 old observation host, no new WASM compile','origin':pair(origin_raw),'compileOrigin':origin['compileOrigin'],'source':host,'studio':built,'all37':rows,'canonicalTestParent':a.test_parent,'canonicalTestTree':a.test_tree,'helperDelta':delta},sort_keys=True,indent=2))
def check_native(a):
 T=a.test.resolve();tc,tt=direct(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();host=strict(a.host.read_bytes());assert (tc,tt)==(host['commit'],host['tree'])
 assert a.native_exit.read_bytes()==b'0\n'
 q=a.native.resolve();ns={'oracle.json','r75-paired.gltf','R75Geometry.bin','r75-embedded.gltf','r75-embedded.glb'}|{f'native-{n}.rgba' for n in ('resolved-external','embedded-json','embedded-glb','studio-embedded-json','studio-embedded-glb')}
 assert set(p.name for p in q.iterdir())==ns
 rows={n:pair(regular(q/n)) for n in sorted(ns)};o=strict(regular(q/'oracle.json'))
 ls=a.native_stdout.read_text().splitlines();markers=[strict(x.split('R75_PAIR_NATIVE ',1)[1].encode()) for x in ls if 'R75_PAIR_NATIVE ' in x]
 assert markers==o['rows'] and len(markers)==5 and sum('R75_PAIR_CONTROL dependency=R75Geometry.bin missing=true short=true embedded=true' in x for x in ls)==1
 assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
 n={'schema':'tria-r75-native-local-pair-origin-v1','mode':'fresh_for_observation','source':{'commit':tc,'tree':tt},'nativeExit':0,'oracle':rows['oracle.json'],'fixtures':{n:rows[n] for n in sorted({'r75-paired.gltf','R75Geometry.bin','r75-embedded.gltf','r75-embedded.glb'})},'files':rows,'host':{'checkout':tc,'tree':tt,**{k:host[k] for k in ('runId','attempt','job')}}}
 a.native_origin.write_text(json.dumps(n,sort_keys=True,indent=2)+'\n')
 print(json.dumps(n,sort_keys=True,indent=2))
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('bind','native'))
 for n in ('test','build','origin','tar','binding','pages','host','native','native-exit','native-stdout','native-origin'):p.add_argument('--'+n,type=Path)
 for n in ('origin-sha','test-parent','test-tree'):p.add_argument('--'+n)
 a=p.parse_args();(bind if a.mode=='bind' else check_native)(a)
if __name__=='__main__':main()
