"""R73 helper-only reuse of exact deployed Pages plus one genuine native test.
No downloaded renderer code or WASM rebuild, no mock native oracle."""
from pathlib import Path,PurePosixPath
from hashlib import sha256
import argparse,json,os,re,subprocess,sys,tarfile
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
ROOT='scripts/r73-studio-json-export-host/'
FIXTURES={
 'apps/studio/src/lib.rs':'f5bf98776d4d0be1789584bc8f49e210d7acbab90e6487ba6605ce7f0104616b',
 'apps/studio/src/r73_scene_json_export_tests.rs':'d211e498b2d6374cbb2aef46a5f8ac3089eaea53d04c6a4b8607cf9fb7a9bc3e',
 'scripts/r73-studio-json-export/json-export-browser.cjs':'1c780b331b6f3ffa2c9bfbfc644f7e951cabfcc81db7f55694d0d64b45365aa7',
 'scripts/r73-studio-json-export/verify-json-export.py':'cb5c3586b2767da10890c82d9eb1b4e5659dc15837d9ea3b6258fa5e06078b17'}
NATIVE_NAMES={'oracle.json','r73-static.glb'}|{f'native-{n}.{e}' for n in ('gallery','ribbon','shader','static') for e in ('json','rgba')}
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
 assert r>0 and a>0 and j=='studio-json-export'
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
 assert o['schema']=='tria-r73-studio-build-origin-v1' and o['mode']=='reused_verified_main_pages'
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
 closure=input_snapshot(B,names,'studio');assert closure==binding['inputs'] and len(closure['files'])==222
 verify_binding(B,names,'studio',binding,{STUDIO:studio})
 built={**pair(studio.read_bytes()),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':validate_studio(studio),'inputCount':len(closure['files']),'inputSha256':closure['sha256']}
 assert built==o['studio'] and built['embeddedWasmSha256']==binding['embedded_wasm_sha256']
 E.mkdir(exist_ok=True)
 put(E/'studio-index.html',studio.read_bytes());put(E/'studio-pages.build.json',bb);put(E/'origin.json',ob)
 save(E/'expected-host.json',h);save(E/'pages-members.json',actual)
 save(E/'source-pin.json',{'scope':'Exact direct accepted R72 main deployment and test-only R73 helper; no WASM compilation','host':h,'testParent':a.test_parent,'testTree':a.test_parent_tree,'acceptedPagesOrigin':o,'fixtures':FIXTURES,'actualStudio':built,'all37Exact':True})
 print('R73 exact accepted main artifact reused, 37 members, 35 static direct bytes, all222 binding source bytes verified.')
def native(a):
 T,B,E=(p.resolve() for p in (a.test_source,a.build_source,a.evidence));h=host(T,B)
 assert strict((E/'expected-host.json').read_bytes())==h
 assert (E/'native.exit').read_bytes()==b'0\n'
 raw=(E/'native.stdout').read_text();r=E/'native'
 assert r.is_dir() and {x.name for x in r.iterdir()}==NATIVE_NAMES and all(x.is_file() and not x.is_symlink() for x in r.iterdir())
 oracle=strict((r/'oracle.json').read_bytes());assert oracle['schema']=='tria-r73-native-export-omission-oracle-v1'
 rows=[strict(x.removeprefix('R73_EXPORT_NATIVE ').encode()) for x in raw.splitlines() if x.startswith('R73_EXPORT_NATIVE ')]
 # Cargo's first test marker may share the first line with the test name.
 if len(rows)!=4:
  rows=[strict(x.split('R73_EXPORT_NATIVE ',1)[1].encode()) for x in raw.splitlines() if 'R73_EXPORT_NATIVE ' in x]
 assert rows==oracle['rows'] and len(rows)==4
 assert re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',raw)
 assert (E/'native.stderr').read_bytes() # actual tool/build log retained
 origin={'schema':'tria-r73-native-json-export-origin-v1','mode':'fresh_for_observation','source':{'commit':h['commit'],'tree':h['tree']},'nativeExit':0,'oracle':pair((r/'oracle.json').read_bytes()),'fixture':pair((r/'r73-static.glb').read_bytes()),
 'files':{x.name:pair(x.read_bytes()) for x in sorted(r.iterdir())},'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}}
 save(E/'native-origin.json',origin);print('R73 actual native oracle, four exact rows and ten files, same-host origin.')
def seal(E):
 E=E.resolve();E.mkdir(exist_ok=True);rows={}
 for p in sorted(E.rglob('*')):
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file();n=p.relative_to(E).as_posix();assert n!='manifest.json'
  rows[n]=pair(p.read_bytes())
 save(E/'manifest.json',{'schema':'tria-r73-old-json-export-evidence-v1','files':rows})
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
