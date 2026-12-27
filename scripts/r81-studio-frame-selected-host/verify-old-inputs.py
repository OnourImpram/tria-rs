"""R81 old-only origin verification; accepted deployed Pages, no Studio/WASM rebuild."""
import argparse,base64,hashlib,importlib,json,os,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(b):
 def rows(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=rows,parse_constant=lambda k:(_ for _ in ()).throw(ValueError(k)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def ident(r,ref='HEAD'):
 c,t=git(r,'rev-parse',ref,ref+'^{tree}').decode().splitlines();return {'commit':c,'tree':t}
def parents(r,ref):
 return git(r,'show','-s','--format=%P',ref).decode().split()
def names(r):
 return set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'))
def tracked(r,n,ref='HEAD'):
 p=r/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p,n
 b=p.read_bytes();assert b==git(r,'show',ref+':'+n),n;return b
def host(r,b):
 v={**ident(r),'buildCommit':b['commit'],'buildTree':b['tree'],'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}
 assert v['commit']==os.environ['GITHUB_SHA'] and v['runId']>0 and v['attempt']>0 and v['job']=='studio-old'
 return v
def write(p,x):
 p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def main():
 p=argparse.ArgumentParser();p.add_argument('--test',type=Path,required=True);p.add_argument('--base',type=Path,required=True);p.add_argument('--archive',type=Path,required=True);p.add_argument('--pages',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--phase',choices=('pre','post'),required=True);p.add_argument('--bind-check',action='store_true');a=p.parse_args()
 T,B,P,E=(q.resolve() for q in (a.test,a.base,a.pages,a.out));cfgpath=T/'scripts/r81-studio-frame-selected-host/origin.json'
 # Pure local binder reads the exact same external config, without any hosted
 # observation or mocked GitHub metadata. Hosted invocation insists it is tracked.
 config=Path(__file__).with_name('origin.json').read_bytes();c=strict(config)
 if not a.bind_check:assert tracked(T,cfgpath.relative_to(T).as_posix())==config
 assert c['schema']=='tria-r81-old-studio-accepted-inputs-v1'
 assert ident(B)==c['base'];assert parents(B,'HEAD')==c['baseOrderedParents']
 assert ident(T,c['canonical']['commit'])==c['canonical']
 assert parents(T,c['canonical']['commit'])==[c['base']['commit']]
 assert not git(T,'status','--porcelain','--untracked-files=no') and not git(B,'status','--porcelain','--untracked-files=no')
 if a.bind_check:assert ident(T)==c['canonical']
 else:assert parents(T,'HEAD')==[c['canonical']['commit']]
 for n,h in c['oldProductFiles'].items():assert pair(tracked(B,n))==h,n
 for n,h in c['canonicalStudioFiles'].items():
  b=tracked(T,n);assert pair(b)==h and b==git(T,'show',c['canonical']['commit']+':'+n),n
 assert (T/'apps/studio/src/lib.rs').read_bytes()==(B/'apps/studio/src/lib.rs').read_bytes()+b'\n#[cfg(test)]\nmod r81_frame_selected_tests;\n'
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs'):assert (T/n).read_bytes()==(B/n).read_bytes(),n
 # Only source product files from admitted actual deployed commit are used to
 # validate the archived build, not the test-host's fixture additions.
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import input_snapshot,verify_binding
 from build_pages import collect_pages_static,verify_output
 from package import validate_studio
 b=base64.b64decode(c['binding']['base64'],validate=True)
 assert pair(b)=={k:c['binding'][k] for k in ('bytes','sha256')}
 binding=strict(b);inputs=input_snapshot(B,names(B),'studio')
 assert inputs==binding['inputs'] and len(inputs['files'])==245 and inputs['sha256']==c['studio']['inputSha256']
 for n,h in inputs['files'].items():assert H(tracked(B,n))==h,n
 assert c['provider']['run']==52121677574 and c['provider']['attempt']==1 and c['provider']['deploymentArtifact']==17980908630 and c['provider']['build']==c['provider']['deploy']=='success'
 # actions/download-artifact unwraps the provider ZIP. The literal inner TAR
 # is compared; the prior independently read outer ZIP/receipt hashes are
 # origin pins, not a claim that the outer ZIP was re-read here.
 tar=a.archive.resolve();assert tar.is_file() and not tar.is_symlink() and pair(tar.read_bytes())==c['deploymentTar']
 with tarfile.open(tar,'r:') as z:
  rows=z.getmembers();assert len(rows)==43 and len({m.name for m in rows})==43
  assert sorted(m.name for m in rows if m.isdir())==sorted(c['deploymentDirectories'])
  data={}
  for m in rows:
   if m.isdir():continue
   assert m.isfile() and m.name.startswith('./');n=m.name[2:];q=PurePosixPath(n)
   assert n and not q.is_absolute() and '..' not in q.parts and str(q)==n and n not in data
   data[n]=z.extractfile(m).read()
 assert len(data)==37 and {n:pair(v) for n,v in data.items()}==c['pages']
 if a.phase=='pre':
  assert not P.exists();P.mkdir()
  for n,v in data.items():
   q=P/n;q.parent.mkdir(exist_ok=True,parents=True);q.write_bytes(v)
 assert all((P/n).resolve()==P/n and (P/n).is_file() and not (P/n).is_symlink() and (P/n).read_bytes()==v for n,v in data.items())
 static=collect_pages_static(B,names(B));assert len(static)==35 and set(data)==set(static)|{'.nojekyll','studio/index.html'}
 verify_output(static,P,set(data))
 studio=P/'studio/index.html';verify_binding(B,names(B),'studio',binding,{'dist/Tria-Studio.html':studio})
 assert validate_studio(studio)==binding['embedded_wasm_sha256']
 built={**pair(studio.read_bytes()),'bindingBytes':len(b),'bindingSha256':H(b),'embeddedWasmSha256':binding['embedded_wasm_sha256'],'inputCount':len(inputs['files']),'inputSha256':inputs['sha256']}
 assert built==c['studio']
 expected={'base':c['base'],'canonical':c['canonical'],'source':ident(T),'oldProductFiles':c['oldProductFiles'],'canonicalStudioFiles':c['canonicalStudioFiles'],'all245AcceptedInputFiles':inputs,'pages':c['pages'],'staticFiles':35,'deploymentTar':c['deploymentTar'],'priorIndependent':c['priorIndependent'],'studio':built,'originConfig':pair(config),'priorOuterZipNotRereadHere':True,'newStudioBuild':False}
 if a.bind_check:
  print(json.dumps({'pureLocalOnly':True,**expected},sort_keys=True,indent=2));return
 h=host(T,c['base']);assert h['runId']!=c['provider']['run'];expected['host']=h
 o={'schema':'tria-r81-studio-build-origin-v1','mode':'reused_verified_main_pages','source':c['base'],'studio':built,'compileOrigin':{'runId':c['provider']['run'],'attempt':c['provider']['attempt'],'job':'build'},'provider':c['provider'],'deploymentOuter':c['deploymentOuter'],'deploymentTar':c['deploymentTar'],'priorIndependent':c['priorIndependent']}
 if a.phase=='pre':
  assert E.is_dir() and not (E/'source-preflight.json').exists()
  (E/'studio-pages.build.json').write_bytes(b);(E/'origin-config.json').write_bytes(config)
  write(E/'origin.json',o);write(E/'expected-host.json',h);write(E/'source-preflight.json',expected)
 else:
  assert strict((E/'source-preflight.json').read_bytes())==expected
  assert (E/'studio-pages.build.json').read_bytes()==b and (E/'origin-config.json').read_bytes()==config
  assert strict((E/'expected-host.json').read_bytes())==h and strict((E/'origin.json').read_bytes())==o
  write(E/'source-postflight.json',expected)
 print(json.dumps({'phase':a.phase,'allExact':True,'static':35,'pages':37,'studioInputs':245,'newStudioBuild':False,'source':ident(T),'host':h},sort_keys=True))
if __name__=='__main__':main()
