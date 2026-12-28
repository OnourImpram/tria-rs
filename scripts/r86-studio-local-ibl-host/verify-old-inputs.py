"""Prospective R86 old observation setup using exact admitted R85 main Pages.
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
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def raw_header(r,c,t,parents):
 b=git(r,'cat-file','commit',c);h=[b'tree '+t.encode(),*[b'parent '+p.encode() for p in parents]]
 assert b.splitlines()[:len(h)]==h and not b.splitlines()[len(h)].startswith(b'parent ') and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
def write(p,d):p.write_text(json.dumps(d,sort_keys=True,indent=2)+'\n')
def main():
 p=argparse.ArgumentParser()
 for n in ('test-source','build-source','prior-tar','pin','pages','out'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();T,B,P,E=(x.resolve() for x in (a.test_source,a.build_source,a.pages,a.out))
 raw=a.pin.read_bytes();pin=strict(raw)
 assert pin['schema']=='tria-r86-studio-old-accepted-main-origin-v1' and raw==git(T,'show','HEAD:scripts/r86-studio-local-ibl-host/origin.json')
 h,t=git(T,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();c,ct=git(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
 canon=pin['canonical'];base=pin['acceptedMain']
 assert canon['parent']==c and canon['objectOnly'] is False and canon['branch']=='dot/r86-test-only-canonical-v2' and base['mainBuildAndDeploySuccess'] is True and base['live37Exact'] is True
 assert h==os.environ['GITHUB_SHA'] and {'commit':c,'tree':ct}=={k:base[k] for k in ('commit','tree')}
 raw_header(T,h,t,[canon['commit']]);raw_header(T,canon['commit'],canon['tree'],[c]);raw_header(B,c,ct,base['orderedParents'])
 prior_failure=pin['previousV1Failure'];assert prior_failure==json.loads("{\"run\":52294348168,\"job\":161725387659,\"artifact\":18049127566,\"terminal\":\"failure\",\"rootGuard\":\"pass\",\"observer\":\"failure\",\"upload\":\"success\",\"hardJoin\":\"failure-before-sha-check\",\"original\":{\"bytes\":22815,\"sha256\":\"4c1d55279604da35ee00c50603784e78d776d6cd52f29da00ab6fc7feeb7af77\"},\"decodedCompleteLog\":{\"bytes\":153029,\"sha256\":\"5d07423d28b3b8926203e000ef6a5171a8e8bd2b226352da0f87ee9433c7bb1e\"},\"partialIndependentReceipt\":{\"bytes\":14652,\"sha256\":\"6daecb409d8f81e0c263c57eb6212953a96cb7e36d026193b97791cdca8ea17b\"},\"oldProofAdmitted\":false,\"nativeExit\":101,\"nativeRawFiles\":0,\"browserRawFiles\":0,\"compilerE0433Count\":13,\"missingModule\":\"serde_json\",\"priorCanonical\":{\"commit\":\"fcd97a0697c7ab134dd668456ab0715a26687915\",\"tree\":\"32c810e002afdd05c056697ace9c76b45eb68275\",\"branch\":\"dot/r86-test-only-canonical\"},\"priorHelper\":{\"commit\":\"f4a8e895fb8ddf7d55810cbcee267da9c5c220ad\",\"tree\":\"acfbbe9f9c61327bf6937cab10243ada08dd4f92\",\"parent\":\"fcd97a0697c7ab134dd668456ab0715a26687915\"}}")
 old_c=prior_failure['priorCanonical']
 raw_header(T,old_c['commit'],old_c['tree'],[c])
 repaired='apps/studio/src/r86_local_ibl_tests.rs';assert git(T,'diff','--name-status',old_c['commit'],canon['commit']).decode().splitlines()==['M\t'+repaired]
 assert pair(git(T,'show',old_c['commit']+':'+repaired))=={'bytes':11375,'sha256':'b4d7f7bf39ff1b769f0d6494ee0b4ecd6fc93fd38dab3ff33cb16303fd934bc9'}
 assert pair(git(T,'show',canon['commit']+':'+repaired))=={'bytes':11638,'sha256':'18c919cc2e258536f180b00fff774dbeaf1474fcf86b5e90ea3aad9e7dd39a34'}
 assert pin['fixtureRepair']['patch']=={'bytes':5361,'sha256':'de919707ed9c26f74244ca6e760a2ccbbc192839190b6b8fe7e95f12badc2750'} and pin['fixtureRepair']['onlyPath']==repaired
 assert not git(T,'status','--porcelain','--untracked-files=no') and not git(B,'status','--porcelain','--untracked-files=no')
 for n,rec in pin['ownerPins'].items():
  assert pair((T/n).read_bytes())==pair(git(T,'show',canon['commit']+':'+n))==rec,n
 for n,rec in pin['baseStudioPins'].items():
  assert pair((B/n).read_bytes())==pair(git(B,'show','HEAD:'+n))==rec,n
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs'):assert (T/n).read_bytes()==(B/n).read_bytes()
 lib='apps/studio/src/lib.rs';append=b'\n\n#[cfg(test)]\nmod r86_local_ibl_tests;';old=(B/lib).read_bytes();new=(T/lib).read_bytes();anchor=b'#[cfg(test)]\nmod r85_gizmo_cancel_tests;';assert old.count(anchor)==1 and new==old.replace(anchor,anchor+append)
 sys.path.insert(0,str(B/'scripts'))
 from artifact_inputs import verify_binding,input_snapshot
 from build_pages import collect_pages_static,validate_landing,verify_output
 from package import validate_studio,STUDIO
 b=base64.b64decode(pin['studioBindingRawBase64'],validate=True)
 assert pair(b)==base['studioBinding'];binding=strict(b)
 names=set(git(B,'ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(B,names,'studio')
 assert binding['inputs']==inputs==pin['studioInputs'] and len(inputs['files'])==265
 for n,d in inputs['files'].items():assert H((B/n).read_bytes())==H(git(B,'show','HEAD:'+n))==d,n
 canonical_names=set(git(T,'ls-files','-z').decode().rstrip('\0').split('\0'));canonical_inputs=input_snapshot(T,canonical_names,'studio')
 assert canonical_inputs==pin['canonicalStudioInputs'] and len(canonical_inputs['files'])==canon['studioInputCount']==267
 for n,d in canonical_inputs['files'].items():assert H((T/n).read_bytes())==H(git(T,'show','HEAD:'+n))==H(git(T,'show',canon['commit']+':'+n))==d,n
 tar=a.prior_tar.read_bytes();assert pair(tar)==base['deploymentInnerTar'];assert not P.exists();P.mkdir()
 rows={};dirs=[]
 with tarfile.open(a.prior_tar,mode='r:') as z:
  for i in z.getmembers():
   if i.isdir():assert i.size==0 and i.name in ('.','./migration','./assets','./studio','./recipes','./examples');dirs.append(i.name);continue
   assert i.isfile() and i.name.startswith('./') and not i.issym() and not i.islnk()
   n=i.name[2:];p=PurePosixPath(n);assert n not in rows and not p.is_absolute() and '..' not in p.parts and '\\' not in n and p.as_posix()==n
   data=z.extractfile(i).read();assert len(data)==i.size;rows[n]=pair(data);o=P/n;o.parent.mkdir(parents=True,exist_ok=True);o.write_bytes(data)
 assert len(rows)==37 and rows==base['all37Pages'] and len(dirs)==len(set(dirs))==6
 static=collect_pages_static(B,names);assert len(static)==35;verify_output(static,P,validate_landing(static))
 studio=P/'studio/index.html';verify_binding(B,names,'studio',binding,{STUDIO:studio});embedded=validate_studio(studio);assert binding['mode']=='fresh_build' and embedded==binding['embedded_wasm_sha256']
 built={**pair(studio.read_bytes()),'bindingBytes':len(b),'bindingSha256':H(b),'embeddedWasmSha256':embedded,'inputCount':len(inputs['files']),'inputSha256':inputs['sha256']}
 assert built==base['studio']
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>base['runId'] and attempt>0 and job=='studio-old'
 host={'commit':h,'tree':t,'buildCommit':c,'buildTree':ct,'runId':run,'attempt':attempt,'job':job}
 origin={'schema':'tria-r86-studio-build-origin-v1','mode':'reused_verified_main_pages','source':{'commit':c,'tree':ct},'compileOrigin':{'runId':base['runId'],'attempt':base['attempt'],'job':'build'},'studio':built}
 E.mkdir(parents=True,exist_ok=True);(E/'studio-pages.build.json').write_bytes(b)
 write(E/'expected-host.json',host);write(E/'origin.json',origin)
 write(E/'source-preflight.json',{'schema':'tria-r86-old-studio-source-preflight-v1','host':host,'canonical':canon,'acceptedMain':base,'pin':pair(raw),'ownerPins':pin['ownerPins'],'same37PagesExact':True,'allStudioInputBytesExact':True,'allCanonicalStudioInputBytesExact':True,'canonicalStudioInputCount':len(canonical_inputs['files']),'canonicalStudioInputSha256':canonical_inputs['sha256'],'newStudioBuild':False,'previousV1Failure':prior_failure,'fixtureRepair':pin['fixtureRepair'],'readMethod':'actual actions/download-artifact extracted TAR matched exact independently admitted deployment inner TAR; no outer ZIP reread claim'})
if __name__=='__main__':main()
