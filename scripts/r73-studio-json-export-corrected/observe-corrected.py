"""Helper-only corrected Studio same-host provenance and exact historical
native/download/frame comparison. Separate from product and canonical SDK."""
from pathlib import Path
from hashlib import sha256
import argparse,json,os,re,subprocess,sys
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
FIX={
 'scripts/r73-studio-json-export/json-export-browser.cjs':'1c780b331b6f3ffa2c9bfbfc644f7e951cabfcc81db7f55694d0d64b45365aa7',
 'scripts/r73-studio-json-export/verify-json-export.py':'cb5c3586b2767da10890c82d9eb1b4e5659dc15837d9ea3b6258fa5e06078b17'}
NATIVE={'oracle.json','r73-static.glb'}|{f'native-{n}.{e}' for n in ('gallery','ribbon','shader','static') for e in ('json','rgba')}
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def G(root,*a):return subprocess.check_output(['git','-C',str(root),*a])
def identity(root):
 c,t=G(root,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 assert not G(root,'status','--porcelain','--untracked-files=no')
 assert all(re.fullmatch('[a-f0-9]{40}',x) for x in (c,t));return c,t
def put(p,b):
 assert not p.exists();p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
def save(p,o):put(p,(json.dumps(o,indent=2)+'\n').encode())
def host(T,B,a):
 tc,tt=identity(T);bc,bt=identity(B)
 assert tc==os.environ['GITHUB_SHA'] and bc==a.product_commit and bt==a.product_tree
 c=G(T,'cat-file','commit',tc).splitlines();assert c[:2]==[b'tree '+tt.encode(),b'parent '+bc.encode()] and not c[2].startswith(b'parent ')
 run,attempt=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']);job=os.environ['GITHUB_JOB']
 assert run>0 and attempt>0 and re.fullmatch('[A-Za-z0-9_-]+',job)
 return {'commit':tc,'tree':tt,'buildCommit':bc,'buildTree':bt,'runId':run,'attempt':attempt,'job':job}
def source(a):
 T,B,E=(p.resolve() for p in (a.test_source,a.build_source,a.evidence));h=host(T,B,a)
 for n,d in FIX.items():assert H((T/n).read_bytes())==H((B/n).read_bytes())==H(G(T,'show','HEAD:'+n))==H(G(B,'show','HEAD:'+n))==d,n
 for n in ('apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','apps/studio/src/r73_scene_json_export_tests.rs'):
  assert (T/n).read_bytes()==(B/n).read_bytes()==G(T,'show','HEAD:'+n)==G(B,'show','HEAD:'+n),n
 sys.path.insert(0,str(B/'scripts'));from artifact_inputs import input_snapshot
 namesB=set(G(B,'ls-tree','-r','--name-only',h['buildCommit']).decode().splitlines());namesT=set(G(T,'ls-tree','-r','--name-only',h['commit']).decode().splitlines())
 bs=input_snapshot(B,namesB,'studio');ts=input_snapshot(T,namesT,'studio')
 assert bs==ts and len(bs['files'])==a.input_count and bs['sha256']==a.input_sha
 for n,d in bs['files'].items():assert H(G(B,'show','HEAD:'+n))==H(G(T,'show','HEAD:'+n))==d,n
 old=a.old_controls.read_bytes();assert H(old)==a.old_controls_sha
 o=strict(old);assert o['schema']=='tria-r73-admitted-old-control-map-v1' and o['provider']['artifact']==17931956183 and o['provider']['head']=='a1cd2adc91187bd7210f0aff4400f054d9746abd' and o['oldNativeExit']==0 and o['oldBrowserExit']==1 and o['oldGuardExit']==0 and o['oldVisibleOmissions']==0 and len(o['native'])==10 and len(o['browser'])==66
 return T,B,E,h,bs,namesB,o
def pre(a):
 T,B,E,h,bs,namesB,old=source(a)
 save(E/'source-pin.json',{'scope':'Exact normalized B/T all direct source Studio inputs and frozen browser/oracle; old controls immutable','host':h,'studioInputs':bs,'oldControls':pair(a.old_controls.read_bytes())})
 save(E/'expected-host.json',h);put(E/'old-controls.json',a.old_controls.read_bytes())
 print('R73 exact direct normalized product/T and frozen current all Studio input bytes.')
def fresh(a):
 T,B,E,h,bs,namesB,old=source(a);assert strict((E/'expected-host.json').read_bytes())==h
 P=a.pages.resolve();bb=(E/'studio-pages.build.json').read_bytes();binding=strict(bb);studio=P/'studio/index.html'
 from build_pages import collect_pages_static,validate_landing,verify_output
 from artifact_inputs import verify_binding
 from package import STUDIO,validate_studio
 statics=collect_pages_static(B,namesB);assert len(statics)==35;expected=validate_landing(statics);assert len(expected)==37
 verify_output(statics,P,expected);assert binding['inputs']==bs;verify_binding(B,namesB,'studio',binding,{STUDIO:studio});embedded=validate_studio(studio)
 built={**pair(studio.read_bytes()),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':embedded,'inputCount':len(bs['files']),'inputSha256':bs['sha256']}
 assert embedded==binding['embedded_wasm_sha256']
 members={n:pair((P/n).read_bytes()) for n in sorted(expected)}
 save(E/'pages-members.json',members);put(E/'studio-index.html',studio.read_bytes())
 save(E/'origin.json',{'schema':'tria-r73-studio-build-origin-v1','mode':'fresh_for_observation','source':{'commit':h['buildCommit'],'tree':h['buildTree']},'compileOrigin':{k:h[k] for k in ('runId','attempt','job')},'studio':built})
 print('R73 one official freshly source-bound Pages 37 and exact Studio binding.')
def native(a):
 T,B,E,h,bs,namesB,old=source(a);assert strict((E/'expected-host.json').read_bytes())==h and (E/'native.exit').read_bytes()==b'0\n'
 r=E/'native';assert {x.name for x in r.iterdir()}==NATIVE and all(x.is_file() and not x.is_symlink() for x in r.iterdir())
 raw=(r/'oracle.json').read_bytes();oracle=strict(raw);log=(E/'native.stdout').read_text()
 markers=[strict(x.split('R73_EXPORT_NATIVE ',1)[1].encode()) for x in log.splitlines() if 'R73_EXPORT_NATIVE ' in x]
 assert markers==oracle['rows'] and len(markers)==4 and re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',log)
 files={x.name:pair(x.read_bytes()) for x in sorted(r.iterdir())}
 assert {'native/'+n:v for n,v in files.items()}==old['native'],'native oracle or complete raw changed'
 save(E/'native-origin.json',{'schema':'tria-r73-native-json-export-origin-v1','mode':'fresh_for_observation','source':{'commit':h['commit'],'tree':h['tree']},'nativeExit':0,'oracle':pair(raw),'fixture':files['r73-static.glb'],'files':files,'host':{'checkout':h['commit'],'tree':h['tree'],**{k:h[k] for k in ('runId','attempt','job')}}})
 print('R73 actual corrected native oracle and all10 old raw hashes byte-length exact.')
def join(a):
 T,B,E,h,bs,namesB,old=source(a)
 assert (E/'native.exit').read_bytes()==(E/'actual.exit').read_bytes()==(E/'guard.exit').read_bytes()==b'0\n' and (E/'actual.stderr').read_bytes()==(E/'guard.stderr').read_bytes()==b''
 raw=(E/'actual.json').read_bytes();r=strict(raw);receipt=(E/'receipt.json').read_bytes();v=strict(receipt)
 assert r['targetPassed'] and v['classification']=='observed_truthful_scene_json_omissions' and v['allExact'] and v['raw']==pair(raw) and (v['downloads'],v['fullCpuBeforeAfterRaw'],v['healthyPng'],v['noJsControls'])==(16,32,2,2)
 files={'raw/'+x.name:pair(x.read_bytes()) for x in sorted((E/'raw').iterdir()) if x.is_file()};assert files==old['browser'],'complete legacy native downloads or CPU/PNG changed'
 assert len(files)==66 and all(v['actualNativeOmissionCount']==v['visibleOmissions'] for v in v['actualRows'])
 expected={'gallery':1,'ribbon':3,'shader':1,'static':0}
 assert len(v['actualRows'])==16 and all(row['visibleOmissions']==expected[row['name']] for row in v['actualRows'])
 save(E/'corrected-joined.json',{'scope':'Actual current corrected Studio native report + original 16 legacy JSON downloads, complete 32 RGBA and two PNG retained by exact prior observed hashes; direct original comparison independent','host':h,'actualRaw':pair(raw),'actualReceipt':pair(receipt),'oldIndependent':old['independent'],'nativeControls':10,'browserRawControls':66,'targetRows':16,'counts':expected,'allExact':True})
 print('R73 actual corrected desired and all10 native/66 browser historical raw digests exact.')
def seal(a):
 E=a.evidence.resolve();E.mkdir(exist_ok=True);rows={}
 for p in sorted(E.rglob('*')):
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file();n=p.relative_to(E).as_posix();assert n!='manifest.json';rows[n]=pair(p.read_bytes())
 save(E/'manifest.json',{'schema':'tria-r73-corrected-json-export-evidence-v1','files':rows})
 print(len(rows),'preserved current evidence files.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('mode',choices=('pre','fresh','native','join','seal'))
 for x in ('test-source','build-source','evidence','pages','old-controls'):p.add_argument('--'+x,type=Path)
 for x in ('product-commit','product-tree','input-sha','old-controls-sha'):p.add_argument('--'+x)
 p.add_argument('--input-count',type=int);a=p.parse_args()
 {'pre':pre,'fresh':fresh,'native':native,'join':join,'seal':seal}[a.mode](a)
if __name__=='__main__':main()
