"""R91 source-only reuse of admitted prior actual Studio proof.
No build, browser, native runtime or provider call. Hosted download separate.
"""
from pathlib import Path,PurePosixPath
import os,re,json,subprocess,hashlib,argparse,sys
H=lambda b:hashlib.sha256(b).hexdigest();pair=lambda b:{'bytes':len(b),'sha256':H(b)};J=lambda x:(json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
D='scripts/r91-studio-reuse-v2'
SDK='scripts/r91-fresh-host/prior-r91-fresh-v1-independent.json'
N='0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb';NT='7d0d16e693e654b9d43104a35dd1425d287dbabe'
OLD_H='a08378e2006dfbb3b147e4ddc645007933033d90';OLD_HT='363d32f0a10709af367ae8f54f0d2458b703f845'
PRIOR_STUDIO={'bytes':206167,'sha256':'14795ae240f6410be1372eb32a00e72a307c4cd37a97f77ede54eed721a4d0db'}
PRIOR_SDK={'bytes':278312,'sha256':'dd0add58c5fec5390e9034ebae5b6c3987cc0fdc3049b50f86d6019605770c8a'}
STUDIO_ARCHIVE={'bytes':13560594,'sha256':'932e36e19a872251d968e424c66086afca4171f7c0ab2bbe3b43f7ff29ee3f89'}
SHARED_ARCHIVE={'bytes':6536402,'sha256':'9a58b7912f860f821c264328bd8a82547b3c0620014a6e52038d871e3443ba90'}
LOG={'bytes':3030415,'sha256':'cd4935209f5b39e462fa22247373e74e1f7e8500236326a2ba555012f1a58381'}
STD_NAMES={'studio-check-commands.txt'}|{f'studio-{k}.{x}'for k in ('fmt','clippy','wasm-clippy')for x in ('log','exit')}|{f'studio-{k}-tee.exit'for k in ('fmt','clippy','wasm-clippy')}
assert len(STD_NAMES)==10
def strict(b):
 def f(rows):
  d={}
  for k,v in rows:assert k not in d,k;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=f,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def g(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def regular(p):
 assert p.is_file()and not p.is_symlink()and p.resolve()==p,p
 return p.read_bytes()
def tracked(r,n):
 b=regular(r/n);assert b==g(r,'show','HEAD:'+n),n;return b
def identity(r,c,t,pa):
 b=g(r,'cat-file','commit',c);hs=b.split(b'\n\n',1)[0].splitlines();assert hs[0]==b'tree '+t.encode() and [x[7:].decode()for x in hs if x.startswith(b'parent ')]==pa and hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
def prior(r):
 sraw=tracked(r,D+'/prior-studio-independent.json');wraw=tracked(r,SDK);assert pair(sraw)==PRIOR_STUDIO and pair(wraw)==PRIOR_SDK
 s,w=strict(sraw),strict(wraw);assert s['schema']=='tria-r91-studio-corrected-independent-actual-v1' and s['status']=='ACTUAL_CURRENT_SCOPED_AND_TERMINAL_JOIN_PASS'
 assert s['provider']=={'run':52457578184,'job':162278416217,'artifact':18119455008,'original':STUDIO_ARCHIVE,'log':LOG,'wholeConclusion':'failure','scopedStudioHardJoin':'success'}
 assert s['terminal']['all530HostedManifestLinesExact'] is True and s['terminal']['hardPass']=={'line':12690,'sha256':'9f6931acfb0f08f77905c793a4d8bf735b8cc7cb505944b557a6c9c4a6d2dda2'} and s['terminal']['exactManifestFirstLine']==12160 and s['terminal']['exactManifestLastLine']==12689
 assert s['currentCrc']==531 and s['currentManifest']==530 and s['currentRawCount']==501 and s['nativeRawCount']==37 and s['browserRawCount']==464 and s['actualDesiredTypedDenialsPerLane']==36
 assert s['all219OldLiteral'] is s['additional282BrowserRaw'] is s['frozenDesiredGuardReplayedByteExact'] is s['ownerMandatoryHardPureReplayByteExact'] is s['actualFreshPagesBindingAnd37FilesExact'] is s['terminalJoinOnlyNoRepeatedArchiveReplay'] is True
 assert s['source']['actualHelper']=={'commit':OLD_H,'tree':OLD_HT} and s['source']['normalized']=={'commit':N,'tree':NT} and s['source']['sourceInputCount']==284 and s['source']['sourceInputSha']=='83ae5c3ef0ca230b1009e2c60be9617c2a92f130d33be6dc31f5eab03ce3b607'
 assert len(s['currentPages']['files'])==37 and s['currentPages']['oneFreshBuild'] is True
 assert w['origin']=={'archive':SHARED_ARCHIVE,'artifact':18117663158,'artifactName':'r91-combined-fresh-web','conclusion':'failure','helper':OLD_H,'helperTree':OLD_HT,'job':162278416217,'log':LOG,'run':52457578184}
 assert w['crc']==99 and len(w['members'])==99 and w['actualCurrentStudioSeparateOwner'] is True and w['actualGlobalStrictPostExecuted'] is False and w['actualPlyOwnerHardSuccess'] is False and w['actualSdkOwnerHardSuccess'] is True and w['actualSdkScopedSuccess'] is True and w['wholeProviderFailureRetained'] is True and w['wholeProviderSuccessNotClaimed'] is True
 return s,w
def source(r,s):
 h,t=g(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert h==os.environ['GITHUB_SHA']
 identity(r,h,t,[N]);identity(r,OLD_H,OLD_HT,[N])
 identity(r,N,NT,['a5901c41ca44644df596aa4f90c440eb9e766b1a'])
 sys.path.insert(0,str(r/'scripts'));from artifact_inputs import input_snapshot,WEB_REBUILD_FILES
 changed=set(g(r,'diff','--name-only','-z','HEAD').decode().rstrip('\0').split('\0'))-{''};assert changed<=WEB_REBUILD_FILES
 names=set(g(r,'ls-files','-z').decode().rstrip('\0').split('\0'))
 current=input_snapshot(r,names,'studio');assert current==s['source']['currentBinding']['inputs'] and len(current['files'])==284 and current['sha256']==s['source']['sourceInputSha']
 for n,h0 in current['files'].items():
  b=regular(r/n);assert H(b)==h0 and b==g(r,'show',N+':'+n)==g(r,'show',OLD_H+':'+n)==g(r,'show','HEAD:'+n),n
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>52457578184 and attempt>0 and job=='fresh-web'
 return {'helper':h,'helperTree':t,'normalized':N,'normalizedTree':NT,'run':run,'attempt':attempt,'job':job},current,names
def prior_members(d,s):
 paths={}
 for f in d.rglob('*'):
  assert not f.is_symlink()and (f.is_file()or f.is_dir()),f
  if f.is_file():
   n=f.relative_to(d).as_posix();p=PurePosixPath(n);assert not p.is_absolute() and '..' not in p.parts and chr(92)not in n and p.as_posix()==n and n not in paths
   paths[n]=pair(regular(f))
 assert len(paths)==531 and paths==s['allCurrentMembers']
 m={}
 for l in regular(d/'SHA256SUMS').decode().splitlines():
  a=re.fullmatch(r'([a-f0-9]{64})  \./(.+)',l);assert a and a[2]not in m;m[a[2]]=a[1]
 assert len(m)==530 and m=={n:p['sha256']for n,p in paths.items()if n!='SHA256SUMS'}and list(m)==sorted(m)
 assert len([n for n in paths if n.startswith('native/')])==37 and len([n for n in paths if n.startswith('raw/')])==464
 assert len(s['retainedRaw'])==219 and len(s['newRaw'])==282 and set(s['retainedRaw']).isdisjoint(s['newRaw']) and {**s['retainedRaw'],**s['newRaw']}=={n:p for n,p in paths.items()if n.startswith(('native/','raw/'))}
 for k in ('pages.build','native','actual','guard','runner'):assert regular(d/(k+'.exit'))==b'0\n'
 assert not regular(d/'actual.stderr') and not regular(d/'guard.stderr')
 r=strict(regular(d/'receipt.json'));assert r==s['receiptValue'] and pair(regular(d/'receipt.json'))==s['receipt']
 assert r['classification']=='observed_selected_authored_base_color' and r['allExact'] and r['actualTargetLanes']==2 and r['browserEvidenceFiles']==464 and r['noJs']==2 and len(r['views'])==2 and all(v['typedDenials']==36 and v['actualTarget'] for v in r['views'])
 return paths
def strict_members(e,w):
 pre='dist/r91-combined-fresh-web/'
 ss={n:w['members'][pre+n]for n in sorted(STD_NAMES)}
 for n,p in ss.items():
  b=regular(e/n);assert pair(b)==p,n
  if n.endswith('.exit'):assert b==b'0\n',n
 assert ss['studio-fmt.log']==pair(b'')
 return ss
def result(r,d,e):
 s,w=prior(r);host,inputs,names=source(r,s);paths=prior_members(d,s);ss=strict_members(e,w)
 from artifact_inputs import verify_binding
 from package import validate_studio,STUDIO
 sb=regular(d/'Tria-Studio.html');bb=regular(d/'studio-pages.build.json');b=strict(bb)
 assert b==s['source']['currentBinding'] and b['inputs']==inputs and b['mode']=='fresh_build'
 verify_binding(r,names,'studio',b,{STUDIO:d/'Tria-Studio.html'})
 embed=validate_studio(d/'Tria-Studio.html');assert embed==b['embedded_wasm_sha256']
 built={**pair(sb),'bindingBytes':len(bb),'bindingSha256':H(bb),'embeddedWasmSha256':embed,'inputCount':284,'inputSha256':inputs['sha256']}
 assert built==s['currentPages']['studio'] and s['currentPages']['files']['studio/index.html']==pair(sb)
 return {'schema':'tria-r91-studio-v2-source-only-reuse-v1','priorOrigin':{'run':52457578184,'job':162278416217,'artifact':18119455008,'original':STUDIO_ARCHIVE,'independentReceipt':PRIOR_STUDIO,'wholeConclusion':'failure','actualStudioHardJoin':'success','log':LOG},'priorSharedOrigin':{'run':52457578184,'job':162278416217,'artifact':18117663158,'original':SHARED_ARCHIVE,'independentReceipt':PRIOR_SDK,'wholeConclusion':'failure','actualSdkHardJoin':'success','actualPlyHardJoin':'failure','actualGlobalStrictPostExecuted':False},'currentSource':host,'studioInputCount':284,'studioInputSha256':inputs['sha256'],'archiveMembers':531,'manifestRows':530,'rawFiles':501,'retainedRaw':219,'newBrowserRaw':282,'allPriorArchiveMembersLiteral':True,'allCurrentStudioSourceLiteral':True,'allPriorStudioStrictFilesLiteral':True,'strictFiles':ss,'priorManifest':paths['SHA256SUMS'],'priorStudio':built,'priorGuardReceipt':s['receipt'],'priorOriginalOuterPinFromIndependentActualNotCompressedReread':True,'newStudioBuild':False,'newNativeObservation':False,'newBrowserObservation':False,'newStudioStrictRun':False}
def main():
 p=argparse.ArgumentParser();p.add_argument('phase',choices=['pre','hard']);p.add_argument('--root',type=Path,required=True);p.add_argument('--download',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);a=p.parse_args()
 r,d,e=(x.resolve()for x in (a.root,a.download,a.evidence));q=result(r,d,e);out=e/'studio-reused-v1.json'
 if a.phase=='pre':
  assert not out.exists();out.write_bytes(J(q));print('R91_STUDIO_REUSE_V1_PRE_PASS source284 archive531 manifest530 raw501 strict10 no-new-runtime')
 else:
  assert regular(out)==J(q);print('R91_STUDIO_REUSE_V1_HARD_PASS source284 archive531 manifest530 raw501 strict10 no-new-runtime')
if __name__=='__main__':main()
