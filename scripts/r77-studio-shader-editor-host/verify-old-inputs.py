"""R77 old browser proof: reuse exact admitted accepted-main hosted Pages bytes.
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
 assert bc=='e49421299acf045a49c0c4cb439e5ef04e20bbf7' and bt=='6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6' and tc==os.environ['GITHUB_SHA']
 origin_raw=regular(a.origin.resolve());assert H(origin_raw)==a.origin_sha;origin=strict(origin_raw)
 assert origin['schema']=='tria-r77-studio-build-origin-v1' and origin['mode']=='reused_verified_main_pages' and origin['source']=={'commit':bc,'tree':bt}
 assert origin['compileOrigin']=={'runId':52051231322,'attempt':1,'job':'build'} and origin['compileOrigin']['runId']!=int(os.environ['GITHUB_RUN_ID'])
 assert origin['provider']['sourceTree']==bt and origin['provider']['buildJob']==160942518725 and origin['provider']['buildConclusion']=='success' and origin['provider']['deployConclusion']=='success'
 assert origin['provider']['pagesRun']==52051231322 and all(type(origin['provider'][k]) is int and origin['provider'][k]>0 for k in ('deployJob','deploymentArtifact','browserArtifact'))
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
 assert {'A\tscripts/r77-studio-shader-editor-host/origin.json','A\tscripts/r77-studio-shader-editor-host/verify-old-inputs.py'}<=set(expected_delta)
 assert any(x.split('\t')[1].startswith('.github/workflows/') for x in expected_delta)
 assert delta==expected_delta,delta
 exact_pins={'apps/studio/src/lib.rs': '24e3d82542b12d4e2d112c940b063cc9b3d58faa71718153b75e268f6fe7ae7c', 'apps/studio/src/r77_shader_editor_tests.rs': 'c0c34971c9e9c8371ac6a1ab5d86961f2167a5b2f7a2f5e63da7fd7a86851243', 'scripts/r77-studio-shader-editor/shader-editor-browser.cjs': '6afc66a5f0ee118e2dd561dbb4056c2fbf1fdfc7ea62f052ef8b9ca6aaebbbc7', 'scripts/r77-studio-shader-editor/verify-shader-editor.py': 'daf875d87688ff09cb5a7169bbc790050515e38786cb01f7f608ecbb962906a1'}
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
 assert len(binding['inputs']['files'])==231 and binding['inputs']['sha256']=='afd418a584fc9229be8d49d029413c689d4fa2eadb83a8f4c242064d39f700db'
 verify_binding(B,names,'studio',binding,{STUDIO:dest/'studio/index.html'})
 embedded=validate_studio(dest/'studio/index.html');built={**rows['studio/index.html'],'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':231,'inputSha256':binding['inputs']['sha256']}
 assert built==origin['studio']
 host={'commit':tc,'tree':tt,'buildCommit':bc,'buildTree':bt,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
 a.host.write_text(json.dumps(host,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'allExact':True,'scope':'Exact actual accepted R76 main Pages artifact readback, separate R77 old observation host, no new WASM compile','origin':pair(origin_raw),'compileOrigin':origin['compileOrigin'],'source':host,'studio':built,'all37':rows,'canonicalTestParent':a.test_parent,'canonicalTestTree':a.test_tree,'helperDelta':delta},sort_keys=True,indent=2))
def check_native(a):
 T=a.test.resolve();tc,tt=direct(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();host=strict(a.host.read_bytes());assert (tc,tt)==(host['commit'],host['tree'])
 assert a.native_exit.read_bytes()==b'0\n'
 q=a.native.resolve();names=('hologram','dissolve','waves','scalar','vector','restored');denied=('id','values','short','overflow')
 ns={f'{n}.{ext}' for n in names for ext in ('json','wgsl','rgba')}|{'oracle.json','rejection-before.rgba'}|{f'rejection-after-{n}.rgba' for n in denied}
 assert len(ns)==24 and set(p.name for p in q.iterdir())==ns
 rows={n:pair(regular(q/n)) for n in sorted(ns)};o=strict(regular(q/'oracle.json'))
 ls=a.native_stdout.read_text().splitlines();markers=[x.split('R77_SHADER_NATIVE ',1)[1] for x in ls if 'R77_SHADER_NATIVE ' in x];denials=[x.split('R77_SHADER_DENIAL ',1)[1] for x in ls if 'R77_SHADER_DENIAL ' in x]
 controls=[strict(x.split('R77_SHADER_CONTROL ',1)[1].encode()) for x in ls if 'R77_SHADER_CONTROL ' in x]
 assert markers==list(names) and denials==list(denied) and controls==[o]
 assert any('test result: ok. 1 passed; 0 failed; 0 ignored;' in x for x in ls)
 n={'schema':'tria-r77-native-shader-editor-origin-v1','mode':'fresh_for_observation','source':{'commit':tc,'tree':tt},'nativeExit':0,'oracle':rows['oracle.json'],'files':rows,'host':{'checkout':tc,'tree':tt,**{k:host[k] for k in ('runId','attempt','job')}}}
 a.native_origin.write_text(json.dumps(n,sort_keys=True,indent=2)+'\n')
 print(json.dumps(n,sort_keys=True,indent=2))
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=('bind','native'))
 for n in ('test','build','origin','tar','binding','pages','host','native','native-exit','native-stdout','native-origin'):p.add_argument('--'+n,type=Path)
 for n in ('origin-sha','test-parent','test-tree'):p.add_argument('--'+n)
 a=p.parse_args();(bind if a.mode=='bind' else check_native)(a)
if __name__=='__main__':main()
