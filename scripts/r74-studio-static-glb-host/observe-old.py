"""R74 helper-only reuse of exact deployed Pages plus one genuine native test.
No downloaded renderer code or WASM rebuild, no mock native oracle."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
import argparse,json,os,re,subprocess,sys,tarfile
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
ROOT='scripts/r74-studio-static-glb-host/'
FIXTURES={
 'apps/studio/src/lib.rs':'26a8026b4670b15e5eeb62f990050cd6c4e922036fbbed768ca31d485578dae2',
 'apps/studio/src/r74_static_glb_export_tests.rs':'85c8853466b4c99b39067620e74ea4b3682f0466b7e8aeec3198fec9d0273687',
 'scripts/r74-studio-static-glb/static-glb-browser.cjs':'09c0fb88ec4cba6612f333c8a22d60115b0f440ea21c31e23e4b9716b0a6f8c0',
 'scripts/r74-studio-static-glb/verify-static-glb.py':'b0c9fe9c1158b79cdb567f72c30abacf4f359b34852e8d3c359f24df05992628'}
NATIVE_NAMES={'oracle.json','r74-static-pair.glb'}|{f'native-{n}{suffix}' for n in ('full','hidden','restored') for suffix in ('.glb','.rgba','-reopened.rgba')}
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;k0=k;d[k0]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def git(root,*a):return subprocess.check_output(['git','-C',str(root),*a])
def oid(s):assert re.fullmatch('[a-f0-9]{40}',s);return s
def identity(root):
 c,t=git(root,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert not git(root,'status','--porcelain','--untracked-files=no')
 return oid(c),oid(t)
def exact(root,n):
 p=root/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
 b=p.read_bytes();assert b==git(root,'show','HEAD:'+n),n;return b
def put(p,data):
 assert not p.exists();p.parent.mkdir(parents=True,exist_ok=True)
 p.write_bytes(data)
def save(p,obj):put(p,(json.dumps(obj,indent=2)+'\n').encode())
def host(T,B):
 t,tt=identity(T);b,bt=identity(B)
 assert t==os.environ['GITHUB_SHA']
 r,a=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']);j=os.environ['GITHUB_JOB']
 assert r>0 and a>0 and j=='studio-static-glb'
 return {'commit':t,'tree':tt,'buildCommit':b,'buildTree':bt,'runId':r,'attempt':a,'job':j}
def reuse(a):
 T,B,E,P=(v.resolve() for v in (a.test_source,a.build_source,a.evidence,a.pages))
 h=host(T,B);t,tt,b,bt=(h[k] for k in ('commit','tree','buildCommit','buildTree'))
 top=git(T,'cat-file','commit',t).splitlines()
 assert top[:2]==[b'tree '+tt.encode(),b'parent '+oid(a.test_parent).encode()] and not top[2].startswith(b'parent ')
 pp=git(T,'cat-file','commit',a.test_parent).splitlines()
 assert pp[:2]==[b'tree '+oid(a.test_parent_tree).encode(),b'parent '+b.encode()] and not pp[2].startswith(b'parent ')
 assert (b,bt)==(oid(a.accepted_main),oid(a.accepted_tree))
 changes=set(git(T,'diff','--name-only',a.test_parent,t).decode().splitlines())
 assert changes=={'.github/workflows/ci.yml',ROOT+'observe-old.py',ROOT+'origin.json'},changes
 for n,d in FIXTURES.items():assert H(exact(T,n))==H(git(T,'show',a.test_parent+':'+n))==d,n
 ob=exact(T,ROOT+'origin.json');assert H(ob)==a.origin_sha;o=strict(ob)
 assert o['schema']=='tria-r74-studio-build-origin-v1' and o['mode']=='reused_verified_main_pages'
 assert o['source']=={'commit':b,'tree':bt} and o['compileOrigin']['runId']!=h['runId']
 assert o['compileOrigin']=={'runId':a.main_run,'attempt':a.main_attempt,'job':'build'}
 prov=o['provider'];assert set(prov)=={'buildJob','deployJob','deployArtifact','browserArtifact','deploymentArchive','pagesMembers','deploymentArchiveName','browserArchiveName'}
 assert all(type(prov[k]) is int and prov[k]>0 for k in ('buildJob','deployJob','deployArtifact','browserArtifact'))
 assert prov['deploymentArchiveName']=='github-pages' and prov['browserArchiveName']=='tria-pages-browser-evidence'
 assert pair(a.deploy_tar.read_bytes())==prov['deploymentArchive']
 assert P.parent.is_dir() and not P.exists();P.mkdir()
 actual={}
 with tarfile.open(a.deploy_tar,'r:') as tar:
  seen=set()
  for m in tar:
   q=PurePosixPath(m.name);assert not q.is_absolute() and '..' not in q.parts
   n=q.as_posix()
   assert n not in seen;seen.add(n)
   if m.isdir():continue
   assert m.isfile() and n!='.' and not m.issym() and not m.islnk()
   raw=tar.extractfile(m).read();assert len(raw)==m.size
   actual[n]=pair(raw);put(P/n,raw)
 assert len(actual)==37 and actual==prov['pagesMembers']
 bb=a.binding.read_bytes();binding=strict(bb);studio=P/'studio/index.html'
 names=set(git(B,'ls-tree','-r','--name-only',b).decode().splitlines())
 sys.path.insert(0,str(B/'scripts'))
 from build_pages import collect_pages_static,validate_landing,verify_output
 from artifact_inputs import input_snapshot,verify_binding
 from package import STUDIO,validate_studio
 statics=collect_pages_static(B,names);assert len(statics)==35
 expected=validate_landing(statics);assert set(actual)==expected and len(expected)==37
 verify_output(statics,P,expected)
 closure=input_snapshot(B,names,'studio');assert closure==binding['inputs'] and len(closure['files'])==223
 verify_binding(B,names,'studio',binding,{STUDIO:studio})
 built={**pair(studio.read_bytes()),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':validate_studio(studio),'inputCount':len(closure['files']),'inputSha256':closure['sha256']}
 assert built==o['studio'] and built['embeddedWasmSha256']==binding['embedded_wasm_sha256']
 E.mkdir(exist_ok=True)
 put(E/'studio-index.html',studio.read_bytes());put(E/'studio-pages.build.json',bb);put(E/'origin.json',ob)
 save(E/'expected-host.json',h);save(E/'pages-members.json',actual)
 save(E/'source-pin.json',{'scope':'Exact direct accepted R73 main deployment and test-only R74 helper; no WASM compilation','host':h,'testParent':a.test_parent,'testTree':a.test_parent_tree,'acceptedPagesOrigin':o,'fixtures':FIXTURES,'actualStudio':built,'all37Exact':True})
 print('R74 exact accepted main artifact reused, 37 members, 35 static direct bytes, all223 binding source bytes verified.')
def native(a):
 T,B,E=(p.resolve() for p in (a.test_source,a.build_source,a.evidence));h=host(T,B)
 assert strict((E/'expected-host.json').read_bytes())==h
 assert (E/'native.exit').read_bytes()==b'0\n'
 raw=(E/'native.stdout').read_text();r=E/'native'
 assert r.is_dir() and {x.name for x in r.iterdir()}==NATIVE_NAMES and all(x.is_file() and not x.is_symlink() for x in r.iterdir())
 oracle=strict((r/'oracle.json').read_bytes());assert oracle['schema']=='tria-r74-native-static-glb-oracle-v1'
 rows=[strict(x.removeprefix('R74_GLB_NATIVE ').encode()) for x in raw.splitlines() if x.startswith('R74_GLB_NATIVE ')]
 # Cargo's first test marker may share the first line with the test name.
 if len(rows)!=3:
  rows=[strict(x.split('R74_GLB_NATIVE ',1)[1].encode()) for x in raw.splitlines() if 'R74_GLB_NATIVE ' in x]
 assert rows==oracle['rows'] and len(rows)==3
 assert re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',raw)
 assert (E/'native.stderr').read_bytes() # actual tool/build log retained
 origin={'schema':'tria-r74-native-static-glb-origin-v1','mode':'fresh_for_observation','source':{'commit':h['commit'],'tree':h['tree']},'nativeExit':0,'oracle':pair((r/'oracle.json').read_bytes()),'fixture':pair((r/'r74-static-pair.glb').read_bytes()),
 'files':{x.name:pair(x.read_bytes()) for x in sorted(r.iterdir())},'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
 save(E/'native-origin.json',origin);print('R74 actual native oracle, three exact rows and eleven files, same-host origin.')
def seal(E):
 E=E.resolve();E.mkdir(exist_ok=True);rows={}
 for p in sorted(E.rglob('*')):
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file();n=p.relative_to(E).as_posix();assert n!='manifest.json'
  rows[n]=pair(p.read_bytes())
 save(E/'manifest.json',{'schema':'tria-r74-old-static-glb-evidence-v1','files':rows})
 print(len(rows),'preserved evidence files.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('reuse','native','seal'))
 for x in ('test-source','build-source','evidence','pages','deploy-tar','binding'):p.add_argument('--'+x,type=Path)
 for x in ('test-parent','test-parent-tree','accepted-main','accepted-tree','origin-sha'):p.add_argument('--'+x)
 p.add_argument('--main-run',type=int);p.add_argument('--main-attempt',type=int);a=p.parse_args()
 if a.mode=='reuse':reuse(a)
 elif a.mode=='native':native(a)
 else:seal(a.evidence)
if __name__=='__main__':main()
