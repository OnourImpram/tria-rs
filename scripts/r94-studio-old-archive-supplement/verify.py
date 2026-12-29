"""R94 Studio original failed hosted archive -> exact archive-only regex supplement.
No native/browser/build, no original archive byte reconstruction or fake runtime.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256,sha1
import argparse,io,json,os,re,subprocess,sys,tarfile
V1='d3a90af81661d5ac10ca9b97020cd17813b21905'
V1T='2d1863b594547b0ccc7e087f597107ce52704a9c'
V2='47822bead80a53b0fcc87c689fd6da8e2aef0507';V2T='007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2'
OLD='2ed0851f086b6244fce3dbefab9ddbe9a65bbe33';OLDT='ad44865967da05d7140455ae8ad9968d3deb127c'
BASE='3b525c95b7b272b73f0997abf4ec4d05ad6b2012';BASET='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
OWNER='scripts/r94-studio-old-archive-supplement/'
OLDOWNER='scripts/r94-studio-selected-branch-glb-old/'
GUARD='scripts/r94-studio-selected-branch-glb/verify-selected-branch.py'
BEFORE={'bytes':29217,'sha256':'32fe6985f53d42e5914f132aaed7137bfa5e4debc47aabf99d089f38d5a7720b'}
AFTER={'bytes':29215,'sha256':'cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c'}
ORIGINAL={'bytes':3123438,'sha256':'6185197ad40ac81327412c9827b54d8c7ef07171030c20d209dcfc47a343d174'}
PRIOR={'bytes':2889670,'sha256':'b626e6b1515b13a3dcff3a48680e3e9e27ae4ec05b6cb9b9a4a4db7649625400'}
TAR={'bytes':4372480,'sha256':'03dd251c4b8872a536df9559a4f50155abc53278d791d98b7295bab2e5d7c7c5'}
ORIGLOG={'bytes':135815,'sha256':'d9546b8b9d61c539edc5171b9a1364798326db1d354021f98e80fe4b028bc4a4'}
PARTIAL={'bytes':43815,'sha256':'6f532c3b23710002a4eb935d1b072c0142ccb189e2b5fca78688b1bbe2489131'}
SUPP={'bytes':45743,'sha256':'5995cf655e653e26f2ba8c0acb8f81282a0676924bf3e356688c60621ec7225f'}
EXPECTED={'bytes':4704,'sha256':'d003aebf9804de47c5e743bea97efbb929ec5c00138e9e3e82a7fcd2ca28e620'}
H=lambda b:sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(raw):
 def f(xs):
  d={}
  for k,v in xs:assert k not in d,k;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=f,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def J(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def read(p):assert p.is_file()and not p.is_symlink()and p.resolve()==p,p;return p.read_bytes()
def g(r,*x):return subprocess.check_output(['git','-C',str(r),*x],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def commit(r,c,t,ps):
 b=g(r,'cat-file','commit',c);assert sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
 h=[b'tree '+t.encode()]+[b'parent '+x.encode()for x in ps];assert b.splitlines()[:len(h)]==h and not b.splitlines()[len(h)].startswith(b'parent ')
def tracked(r,n):
 b=read(r/n);assert b==g(r,'show','HEAD:'+n),n;return b
def regular_tree(root):
 out={}
 for p in root.rglob('*'):
  assert not p.is_symlink() and (p.is_dir()or p.is_file()),p
  if p.is_file():
   n=p.relative_to(root).as_posix();q=PurePosixPath(n);assert not q.is_absolute()and '..'not in q.parts and q.as_posix()==n and '\\'not in n and n not in out
   out[n]=pair(read(p))
 return out
def source(a):
 R,O,B=(x.resolve()for x in (a.root,a.old_source,a.base))
 assert len({R,O,B})==3
 c,t=g(R,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert c==os.environ['GITHUB_SHA'];commit(R,c,t,[V2]);commit(R,V2,V2T,[V1]);commit(R,V1,V1T,[BASE])
 assert g(O,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[OLD,OLDT];commit(O,OLD,OLDT,[V1])
 assert g(B,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[BASE,BASET];commit(B,BASE,BASET,['5bfa7b5177bfd65b0f041a8860b88cca199b2974','aa903e4343b900a142ff1ce402ca76859b259e49'])
 for r in (R,O,B):assert not g(r,'status','--porcelain','--untracked-files=all')
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
 assert run>0 and run not in(52535583091,52522379623)and attempt>0 and job=='r94-studio-old-archived'
 original=tracked(O,GUARD);corrected=tracked(R,GUARD)
 assert pair(original)==BEFORE and pair(corrected)==AFTER and original==g(O,'show',V1+':'+GUARD) and corrected==g(R,'show',V2+':'+GUARD)
 bad=rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)\)"+b'",studio);assert m';good=bad.replace(rb'\)\)'+b'"',rb'\)'+b'"')
 assert len(bad)-len(good)==2 and original.count(bad)==corrected.count(good)==1 and original.replace(bad,good,1)==corrected and corrected.replace(good,bad,1)==original
 for n in ('apps/studio/src/lib.rs','apps/studio/src/r94_selected_branch_glb_tests.rs','scripts/r94-studio-selected-branch-glb/browser.cjs'):
  assert tracked(R,n)==tracked(O,n)==g(R,'show',V2+':'+n)==g(O,'show',V1+':'+n),n
 for n in ('apps/studio/index.html','apps/studio/src/browser.rs','crates/tria/src/export.rs','crates/tria-assets/fixtures/ribbon.glb'):
  assert tracked(R,n)==tracked(O,n)==tracked(B,n),n
 pinsraw=tracked(O,OLDOWNER+'source-pins.json');assert pair(pinsraw)=={'bytes':9707,'sha256':'4a1a18b559edafcbb34a28e9b6d015a1d683758090017550b4894b71af8b41c2'}
 pins=strict(pinsraw);assert pins['canonical']=={'commit':V1,'tree':V1T,'parent':BASE} and pins['priorPages']['archive']==PRIOR and pins['priorPages']['tar']==TAR
 sys.path.insert(0,str(B/'scripts'));from artifact_inputs import input_snapshot
 names=lambda r:g(r,'ls-files','-z').decode().rstrip('\0').split('\0')
 bi,oi,ri=(input_snapshot(r,names(r),'studio')for r in (B,O,R))
 assert len(bi['files'])==292 and bi['sha256']=='5934f258c4beba6966908e8b087e5ec56f49b1bda2000e2e10fecf9c46c9e315' and oi==ri and len(oi['files'])==293 and oi['sha256']=='396b46cecc98a469fe4f781c8e549f4877fbfaf74f005235a78666c4740c6e65'
 for n,h in bi['files'].items():assert H(tracked(B,n))==h
 for n,h in oi['files'].items():assert H(tracked(O,n))==H(tracked(R,n))==H(g(R,'show',V2+':'+n))==H(g(O,'show',V1+':'+n))==h,n
 expect=tracked(R,OWNER+'expected-pure-replay.json');part=tracked(R,OWNER+'original-partial.actual.json');local=tracked(R,OWNER+'independent-local-supplement.actual.json')
 assert pair(expect)==EXPECTED and pair(part)==PARTIAL and pair(local)==SUPP
 q,l=strict(part),strict(local);assert l['originalPartialIndependent']==PARTIAL and l['correctedLocalReplay']['receipt']==EXPECTED and l['verifierOnly']['before']==BEFORE and l['verifierOnly']['after']==AFTER and l['noHostedSupplementYet'] is True
 assert q['provider']=={'run':52535583091,'job':162539901302,'artifact':18149738559,'original':ORIGINAL,'log':ORIGLOG,'originalJobConclusion':'failure','observerWorkflowOutcome':'failure','artifactUploadOutcome':'success','hardGateOutcome':'failure'} and q['source']['helper']==OLD and q['source']['tree']==OLDT and q['source']['canonical']==V1 and q['originalCRC']==263 and q['manifestRows']==262
 return R,O,B,pins,q,l,expect,{'commit':c,'tree':t,'runId':run,'attempt':attempt,'job':job}
def observations(a,pins,q):
 E=a.original.resolve();assert regular_tree(E)==q['originalMembers'];m={}
 for line in read(E/'SHA256SUMS').decode().splitlines():
  x=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',line);assert x and x[2] not in m;m[x[2]]=x[1]
 assert len(m)==262 and m=={n:v['sha256']for n,v in q['originalMembers'].items()if n!='SHA256SUMS'}
 assert {k:read(E/(k+'.exit'))for k in('native','actual','guard','runner')}=={'native':b'0\n','actual':b'1\n','guard':b'1\n','runner':b'1\n'}
 assert not read(E/'receipt.json')and not read(E/'actual.stderr')and pair(read(E/'guard.stderr'))==q['originalGuardTrace'] and b'AssertionError' in read(E/'guard.stderr')
 raw=strict(read(E/'actual.json'));host=strict(read(E/'expected-host.json'));assert host=={'commit':OLD,'tree':OLDT,'buildCommit':BASE,'buildTree':BASET,'runId':52535583091,'attempt':1,'job':'r94-studio-old'}and {k:raw['source'][k]for k in host}==host and raw['targetPassed']is False
 assert len([n for n in q['originalMembers']if n.startswith('native/')])==41 and len([n for n in q['originalMembers']if n.startswith('raw/')])==202
 assert all(x['downloadCount']==1 and x['want']is False and len(x['caps'])==26 for x in raw['lanes'])and raw['signals']=={'errors':[],'external':[],'http':[]}
 D=a.prior_download.resolve();assert {p.name for p in D.iterdir()}=={'artifact.tar'};tar=read(D/'artifact.tar');assert pair(tar)==TAR
 P=a.pages.resolve();files={};seen=set();dirs=set()
 with tarfile.open(fileobj=io.BytesIO(tar),mode='r:')as z:
  for x in z.getmembers():
   n=x.name;assert not n.startswith('/')and '\\'not in n and '..'not in PurePosixPath(n).parts
   while n.startswith('./'):n=n[2:]
   n=n.removesuffix('/')or'.';p=PurePosixPath(n);assert n not in seen and p.as_posix()==n;seen.add(n)
   if x.isdir():dirs.add(n);continue
   assert x.isfile()and not x.issym()and not x.islnk();b=z.extractfile(x).read();assert len(b)==x.size;files[n]=b
 assert len(files)==37 and {n:pair(b)for n,b in files.items()}==pins['priorPages']['all37Members'] and dirs=={'.'}|{p.as_posix()for n in files for p in PurePosixPath(n).parents}
 if a.phase=='pre':
  assert not P.exists();P.mkdir()
  for n,b in files.items():p=P/n;p.parent.mkdir(parents=True,exist_ok=True);assert not p.exists();p.write_bytes(b)
 assert regular_tree(P)=={n:pair(b)for n,b in files.items()}
 assert all(read(P/n)==b for n,b in files.items())
 return raw
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','hard'])
 for k in ('root','old-source','base','original','prior-download','pages','proof'):p.add_argument('--'+k,type=Path,required=True)
 a=p.parse_args();R,O,B,pins,q,l,expect,host=source(a);raw=observations(a,pins,q)
 pre={'schema':'tria-r94-studio-archived-source-preflight-v1','host':host,'currentCanonical':{'commit':V2,'tree':V2T,'parent':V1},'originalSource':q['source'],'originalHostedFailure':q['provider'],'originalExpandedMembers263Exact':True,'originalManifest262Exact':True,'originalZipPriorAdmittedNotRereadHere':True,'priorDeploymentTar':TAR,'priorDeploymentOuterPriorAdmittedNotRereadHere':True,'prior37Exact':True,'priorScopeRaw436LiteralHistoricalChain':True,'priorCompilerInputs292':True,'currentCompilerInputs293Unchanged':True,'originalGuard':BEFORE,'correctedGuard':AFTER,'exactTwoByteInverse':True,'noNativeBrowserBuild':True}
 if a.phase=='pre':print(J(pre).decode(),end='');return
 P=a.proof.resolve();assert read(P/'pre.json')==J(pre)
 rr=read(P/'replay.json');assert rr==expect and pair(rr)==EXPECTED and read(P/'replay.exit')==b'0\n'and not read(P/'replay.stderr')
 r=strict(rr);assert r['classification']=='observed_missing_selected_branch_glb'and r['allExact']is True and r['native']['files']==41 and r['native']['completeCpuRgba']==9 and r['browserEvidenceFiles']==202 and r['actualTargetLanes']==r['noJs']==2 and r['source']==raw['source']
 assert all(x['actualTarget']is False and x['wholeDownloadRetained']is True and x['actualTypedDenials']==0 and x['rawFiles']==101 for x in r['views'])
 result={'schema':'tria-r94-studio-old-archived-only-hosted-supplement-v1','scope':'Actual prior native/browser complete original remains failed hosted guard/runner/hard and empty receipt. This new hosted pure archive-only verification uses exact two-byte parser correction, no new runtime or build.','currentHosted':host,'preflight':pair(J(pre)),'actualOriginal':q['provider'],'originalIndependentPartial':PARTIAL,'previousIndependentLocalSupplement':SUPP,'originalStatuses':{'native':0,'browser':1,'guard':1,'runner':1,'receiptEmpty':True,'originalJobFailure':True},'original263ExpandedMemberDigestsExact':True,'original262ManifestRowsExact':True,'originalNativeRaw41':41,'originalBrowserRaw202':202,'exactPriorPages37':True,'correctedVerifier':AFTER,'originalVerifier':BEFORE,'exactTwoByteInverse':True,'currentPureReplay':EXPECTED,'actualPureReplayExit':0,'actualPureReplayStderrEmpty':True,'actualOldMissingFeatureAndHealthyWholeControls':True,'actualGuardResult':r,'noCurrentNativeBrowserBuild':True,'originalOuterZipNotRereadHere':True}
 print(J(result).decode(),end='')
if __name__=='__main__':main()
