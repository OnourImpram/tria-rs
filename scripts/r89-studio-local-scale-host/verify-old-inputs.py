"""Prospective R89 old observation setup using exact admitted R88 main Pages.
The hosted artifact download extracts its TAR; this verifier never claims to
read the original outer ZIP on that host. No new Studio build is permitted.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,base64,json,os,re,subprocess,sys,tarfile
H=lambda b:sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def raw_header(r,c,t,parents):
 b=git(r,'cat-file','commit',c);h=[b'tree '+t.encode(),*[b'parent '+p.encode() for p in parents]]
 assert b.splitlines()[:len(h)]==h and not b.splitlines()[len(h)].startswith(b'parent ') and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
def write(p,d):p.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
def main():
 p=argparse.ArgumentParser()
 for n in ('test-source','build-source','prior-tar','pin','pages','out'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();T,B,P,E=(x.resolve() for x in (a.test_source,a.build_source,a.pages,a.out))
 raw=a.pin.read_bytes();pin=strict(raw)
 assert pin['schema']=='tria-r89-studio-old-accepted-main-origin-v1' and pin['status']=='BOUND_EXACT_CANONICAL_NO_ACTUAL' and raw==git(T,'show','HEAD:scripts/r89-studio-local-scale-host/origin.json')
 h,t=git(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();c,ct=git(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 canon=pin['canonical'];base=pin['acceptedMain']
 assert (c,ct)==('6ed7ff8397fcfb49ac061867947e83d28545a8fa','44542958b40ee8b7e568b28ce1d5b079bb2ef201') and canon['parent']==c and (canon['branch'] is None if canon['objectOnly'] else bool(re.fullmatch(r'dot/r89-test-only-canonical(?:-v[0-9]+)?',canon['branch']))) and base['mainBuildAndDeploySuccess'] is True and base['live37Exact'] is True and base['all27CurrentGuardsAdmitted'] is True and base['all2906SameTreePriorPRRawExact'] is True
 assert canon['commit']=='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8' and canon['tree']=='a138bd11f7e29c1367d6334f38cf85deaedae2f7' and canon['studioInputCount']==276 and canon['studioInputSha256']=='e0fd163f0021698d3ced2d43b698af8d4b71e40e07295212881f7495a96230f5'
 assert h==os.environ['GITHUB_SHA'] and {'commit':c,'tree':ct}=={k:base[k] for k in ('commit','tree')}
 raw_header(T,h,t,[canon['commit']]);raw_header(T,canon['commit'],canon['tree'],[c]);raw_header(B,c,ct,base['orderedParents'])
 assert not git(T,'status','--porcelain','--untracked-files=no') and not git(B,'status','--porcelain','--untracked-files=no')
 for n,rec in pin['ownerPins'].items():
  assert pair((T/n).read_bytes())==pair(git(T,'show',canon['commit']+':'+n))==rec,n
 for n,rec in pin['baseStudioPins'].items():
  assert pair((B/n).read_bytes())==pair(git(B,'show','HEAD:'+n))==rec,n
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs'):assert (T/n).read_bytes()==(B/n).read_bytes()
 lib='apps/studio/src/lib.rs';append=b'\n#[cfg(test)]\nmod r89_local_scale_tests;\n';old=(B/lib).read_bytes();new=(T/lib).read_bytes();assert new==old+append
 canonical_paths=git(T,'diff','--name-status',c,canon['commit']).decode().splitlines()
 assert canonical_paths==pin['canonicalTestOnlyDelta'] and all(v.startswith(('A\t','M\t')) for v in canonical_paths)
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import verify_binding,input_snapshot
 from build_pages import collect_pages_static,validate_landing,verify_output
 from package import validate_studio,STUDIO
 b=base64.b64decode(pin['studioBindingRawBase64'],validate=True)
 assert pair(b)==base['studioBinding']=={'bytes':32711,'sha256':'c1e25ad31cbe81e57faff93225890b4b99b569306ffae38b6b2c93deb09446bb'};binding=strict(b)
 names=set(git(B,'ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(B,names,'studio')
 assert binding['inputs']==inputs==pin['studioInputs'] and len(inputs['files'])==275 and inputs['sha256']=='ad7db6a7e1ecdcd6dbda2eee5c3fb98a6af7e94204325055c3c714541c9af53e'
 for n,d in inputs['files'].items():assert H((B/n).read_bytes())==H(git(B,'show','HEAD:'+n))==d,n
 canonical_names=set(git(T,'ls-files','-z').decode().rstrip('\0').split('\0'));canonical_inputs=input_snapshot(T,canonical_names,'studio')
 assert canonical_inputs==pin['canonicalStudioInputs'] and canonical_inputs['sha256']==canon['studioInputSha256'] and len(canonical_inputs['files'])==canon['studioInputCount'] and len(canonical_inputs['files'])>len(inputs['files'])
 delta={'added':sorted(set(canonical_inputs['files'])-set(inputs['files'])),'changed':sorted(n for n,d in inputs['files'].items() if n in canonical_inputs['files'] and canonical_inputs['files'][n]!=d),'removed':sorted(set(inputs['files'])-set(canonical_inputs['files']))}
 assert delta==pin['canonicalInputDelta']=={'added':['apps/studio/src/r89_local_scale_tests.rs'],'changed':['apps/studio/src/lib.rs'],'removed':[]}
 assert 'apps/studio/src/r89_local_scale_tests.rs' in delta['added'] and lib in delta['changed']
 assert set(delta['added']+delta['changed'])<={v.split('\t',1)[1] for v in canonical_paths}
 for n,d in canonical_inputs['files'].items():assert H((T/n).read_bytes())==H(git(T,'show','HEAD:'+n))==H(git(T,'show',canon['commit']+':'+n))==d,n
 tar=a.prior_tar.read_bytes();assert pair(tar)==base['deploymentInnerTar']=={'bytes':4311040,'sha256':'2b1b906f69b22f9615aa9a6e9fc38c48a5e099979fbadf8042f364c54c48aa5a'};assert not P.exists();P.mkdir()
 rows={};dirs=[]
 with tarfile.open(a.prior_tar,mode='r:') as z:
  for i in z.getmembers():
   if i.isdir():assert i.size==0 and i.name in ('.','./migration','./assets','./studio','./recipes','./examples');dirs.append(i.name);continue
   assert i.isfile() and i.name.startswith('./') and not i.issym() and not i.islnk()
   n=i.name[2:];p=PurePosixPath(n);assert n not in rows and not p.is_absolute() and '..' not in p.parts and '\\' not in n and p.as_posix()==n
   data=z.extractfile(i).read();assert len(data)==i.size;rows[n]=pair(data);o=P/n;o.parent.mkdir(parents=True,exist_ok=True);o.write_bytes(data)
 assert len(rows)==37 and sum(x['bytes'] for x in rows.values())==base['liveBytes']==4270807 and rows==base['all37Pages'] and len(dirs)==len(set(dirs))==6
 static=collect_pages_static(B,names);assert len(static)==35;verify_output(static,P,validate_landing(static))
 studio=P/'studio/index.html';verify_binding(B,names,'studio',binding,{STUDIO:studio});embedded=validate_studio(studio);assert binding['mode']=='fresh_build' and embedded==binding['embedded_wasm_sha256']
 built={**pair(studio.read_bytes()),'bindingBytes':len(b),'bindingSha256':H(b),'embeddedWasmSha256':embedded,'inputCount':len(inputs['files']),'inputSha256':inputs['sha256']}
 assert built==base['studio']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>base['runId'] and attempt>0 and job=='studio-old'
 host={'commit':h,'tree':t,'buildCommit':c,'buildTree':ct,'runId':run,'attempt':attempt,'job':job}
 origin={'schema':'tria-r89-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':c,'tree':ct},'compileOrigin':{'runId':base['runId'],'attempt':base['attempt'],'job':'build'},'studio':built}
 E.mkdir(parents=True,exist_ok=True);(E/'studio-pages.build.json').write_bytes(b)
 write(E/'expected-host.json',host);write(E/'origin.json',origin)
 write(E/'source-preflight.json',{'schema':'tria-r89-old-studio-source-preflight-v1','host':host,'canonical':canon,'acceptedMain':base,'pin':pair(raw),'ownerPins':pin['ownerPins'],'same37PagesExact':True,'allStudioInputBytesExact':True,'allCanonicalStudioInputBytesExact':True,'canonicalStudioInputCount':len(canonical_inputs['files']),'canonicalStudioInputSha256':canonical_inputs['sha256'],'canonicalInputDelta':delta,'newStudioBuild':False,'newWebBuild':False,'readMethod':'actual actions/download-artifact extracted TAR matched exact independently admitted deployment inner TAR; no outer ZIP reread claim'})
if __name__=='__main__':main()
