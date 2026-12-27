#!/usr/bin/env python3
"""Exact R83 V1 successful scoped Studio evidence reuse for README-only V2.
No new Studio build, native/browser observation or global V1 success claim.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha1,sha256
import argparse,base64,gzip,json,os,re,subprocess,sys
H=lambda b:sha256(b).hexdigest();P=lambda b:{'bytes':len(b),'sha256':H(b)}
V1='624705c0e96131b8117d25a51feb50e0daea99e0'
V1T='b26290c5dead8919cee55ffe2a260fe6dbe3e156'
V2='6df8dc0a5f2034927d093dcd409af57e624dccc9'
V2T='6cbb6e17140a090452fe7bf77ba5cd6a05c6deff'
PRODUCER='aaca5088892bc1defc6b06cd85e59d40fc5ae402'
PRODUCER_TREE='9bacbd2fcb99f4800330f46db2349fee0ae3290f'
RUN=52176388837
PROOF_SHA='716eaf7a633e23f55dea0a3f1c398fcb02d1940bf1d98738a16ef242e4c6c1da'
def strict(raw):
 def pairs(row):
  d={}
  for k,v in row:assert k not in d,k;d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def headers(b,c,t,parents):
 x=[b'tree '+t.encode(),*[b'parent '+p.encode() for p in parents]]
 assert b.splitlines()[:len(x)]==x and not b.splitlines()[len(x)].startswith(b'parent ') and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
def source_inputs(R,proof):
 sys.path.insert(0,str(R/'scripts'));from artifact_inputs import input_snapshot
 assert git(R,'rev-parse',V2+'^{tree}',V2+'^',V1+'^{tree}').decode().splitlines()==[V2T,V1,V1T]
 headers(git(R,'cat-file','commit',V2),V2,V2T,[V1])
 assert git(R,'diff','--name-only',V1,V2).decode().splitlines()==['packages/tria-web/README.md']
 fix=proof['onlyProductCorrection'];assert fix=={'path':'packages/tria-web/README.md','before':{'bytes':98780,'sha256':'323a526c9667524336f627d3263f2eb816fc00c0d80eff3f9b4fc7b0d0e54f64'},'after':{'bytes':98920,'sha256':'b9c5d7a56b7d6a0832aaa87f1e535ba6822125f1a1778162c095119385393e08'}}
 assert P(git(R,'show',V1+':'+fix['path']))==fix['before'] and P(git(R,'show',V2+':'+fix['path']))==P((R/fix['path']).read_bytes())==fix['after']
 names=set(git(R,'ls-files','-z').decode().rstrip('\0').split('\0'));inputs=input_snapshot(R,names,'studio')
 assert inputs==proof['studioInputs'] and len(inputs['files'])==256 and inputs['sha256']=='cbc5385828c3e415256783e033cdb77076de9dac419de69c9b73641456a803d4'
 for n,h in inputs['files'].items():
  p=R/n;assert p.is_file() and not p.is_symlink() and H(p.read_bytes())==H(git(R,'show','HEAD:'+n))==H(git(R,'show',V2+':'+n))==H(git(R,'show',V1+':'+n))==h,n
 assert len(proof['frozenAndProductPins'])==6
 for n,h in proof['frozenAndProductPins'].items():assert H((R/n).read_bytes())==H(git(R,'show','HEAD:'+n))==H(git(R,'show',V2+':'+n))==H(git(R,'show',V1+':'+n))==h,n
 return names,inputs
def exact_members(D,proof):
 assert D.is_dir() and not D.is_symlink()
 found={}
 for p in D.rglob('*'):
  assert not p.is_symlink()
  if p.is_dir():continue
  assert p.is_file();n=p.relative_to(D).as_posix();v=PurePosixPath(n)
  assert n not in found and not v.is_absolute() and '..' not in v.parts and '\\' not in n and ':' not in n and v.as_posix()==n
  found[n]=P(p.read_bytes())
 assert len(found)==392 and found==proof['members']
 manifest={}
 for row in (D/'SHA256SUMS').read_text().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  \./(.+)',row);assert m
  h,n=m.groups();assert n not in manifest and n!='SHA256SUMS' and found[n]['sha256']==h;manifest[n]=h
 assert len(manifest)==391 and set(manifest)==set(found)-{'SHA256SUMS'} and found['SHA256SUMS']==proof['manifest']
 return found
def verify_prior(R,D,proof,names,inputs):
 from artifact_inputs import verify_binding
 from build_pages import collect_pages_static,validate_landing
 from package import validate_studio
 found=exact_members(D,proof);read=lambda n:(D/n).read_bytes();j=lambda n:strict(read(n))
 prod=proof['producer'];assert prod['commit']==PRODUCER and prod['tree']==PRODUCER_TREE and prod['runId']==RUN and prod['jobId']==161343301691 and prod['attempt']==1 and prod['job']=='fresh-web' and prod['artifact']==18001699709 and prod['artifactName']=='r83-studio-authored-roughness-corrected'
 assert prod['originalZip']=={'bytes':11355822,'sha256':'16a4015c91ba2ad0c503e20b4065cecb0306624df89ac0a81f84540379623531'}
 assert prod['providerConclusion']=='failure' and prod['studioObserverOutcome']==prod['studioUploadOutcome']==prod['studioMandatoryFinalHardJoinOutcome']=='success'
 assert proof['priorIndependentScoped']=={'bytes':96632,'sha256':'e67054a9847af0615772097f67eb96f6fc92e13c88cf1fda1c91ed1b31508474'} and proof['priorIndependentTerminalStudio']=={'bytes':4162,'sha256':'19ddf7c8267d4188c9add0c849d2f3fad3ef9db4359b14476987bcf1a4a6f25f'}
 assert proof['priorActualCompleteFailedLog']=={'bytes':1868624,'sha256':'ac55a41632630c83a6fc0f9549e2bd863009dfe13aab8da7c90e039824ba968e'} and [x['line'] for x in proof['priorFailErrorLines']]==[4305,10565,10586,10609,10668,10692,11124]
 headers(base64.b64decode(proof['producerCommitRawBase64'],validate=True),PRODUCER,PRODUCER_TREE,[V1])
 host={'commit':PRODUCER,'tree':PRODUCER_TREE,'buildCommit':PRODUCER,'buildTree':PRODUCER_TREE,'runId':RUN,'attempt':1,'job':'fresh-web'}
 assert j('expected-host.json')==host and read('source-preflight.json')==read('source-postflight.json')
 pre=j('source-preflight.json');assert pre['host']==host and pre['normalized']==proof['normalized']=={'commit':V1,'tree':V1T} and pre['studioInputs']==inputs and pre['frozenAndProductPins']==proof['frozenAndProductPins']
 assert all(read(n)==b'0\n' for n in ('native.exit','actual.exit','guard.exit','pages.build.exit'))
 assert read('actual.stderr')==read('guard.stderr')==b''
 binding=j('studio-pages.build.json');assert binding['inputs']==inputs and binding['mode']=='fresh_build'
 studio=D/'studio-index.html';verify_binding(R,names,'studio',binding,{'dist/Tria-Studio.html':studio});embed=validate_studio(studio)
 actual_studio={**P(studio.read_bytes()),'bindingBytes':len(read('studio-pages.build.json')),'bindingSha256':H(read('studio-pages.build.json')),'embeddedWasmSha256':embed,'inputCount':256,'inputSha256':inputs['sha256']}
 assert actual_studio==proof['studio'] and embed==binding['embedded_wasm_sha256'] and binding['outputs']=={'dist/Tria-Studio.html':actual_studio['sha256']}
 origin=j('origin.json');assert origin['source']=={'commit':PRODUCER,'tree':PRODUCER_TREE} and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')} and origin['mode']=='fresh_for_observation' and origin['freshBuildExit']==0 and origin['studio']==actual_studio
 static=collect_pages_static(R,names);assert len(static)==35
 current_pages={n:P(b) for n,b in static.items()};current_pages['.nojekyll']=P(b'');current_pages['studio/index.html']=P(studio.read_bytes())
 assert len(current_pages)==37 and validate_landing(static)==set(current_pages) and current_pages==origin['all37Pages']==proof['all37Pages']
 receipt=j('receipt.json');assert found['receipt.json']==proof['currentGuard'] and receipt['classification']=='observed_selected_authored_roughness' and receipt['allExact'] and receipt['actualTargetLanes']==2 and receipt['browserEvidenceFiles']==338 and receipt['noJs']==2 and receipt['studio']==actual_studio
 assert {k:receipt['source'][k] for k in host}==host and receipt['raw']==P(read('actual.json'))
 assert all(v['actualTarget'] and v['retainedHealthy'] and v['actualTypedDenials']==29 and v['rawFiles']==169 and v['completeMaterialOnlyEdit'] and v['nativeUndoRedoExact'] for v in receipt['views']) and len(receipt['views'])==2
 assert receipt['native']['files']==25 and receipt['native']['completeCpuRgba']==7 and receipt['native']['completeMaterialOnlyEdit'] and receipt['native']['uniqueAndSharedHandlesExact'] and receipt['native']['temporaryOverrideNotAuthored'] and receipt['native']['oneExistingHistoryCommand'] and receipt['native']['completeUndoRedoExact']
 assert len([n for n in found if n.startswith('native/')])==25 and len([n for n in found if n.startswith('raw/')])==338
 cmp=j('old-comparison.json');assert found['old-comparison.json']==proof['old135Comparison'] and cmp['oldRawExpected']==135 and cmp['allOldRawExact'] and not cmp['differences'] and len(cmp['actualOldRaw'])==135 and all(found[n]==v for n,v in cmp['actualOldRaw'].items())
 joined=j('corrected-joined.json');assert found['corrected-joined.json']==proof['currentStudioJoined'] and joined=={'schema':'tria-r83-studio-corrected-joined-v1','allExact':True,'newStudioBuild':True,'nativeReferenceOnly':True,'nativeExit':0,'browserExit':0,'guardExit':0,'pagesBuildExit':0,'rawFiles':363,'oldRaw135Exact':True,'actualDesiredLanes':2,'actualTypedDenials':58,'noJs':2,'host':host,'studio':actual_studio,'receipt':found['receipt.json'],'oldComparison':found['old-comparison.json']}
 assert proof['studioChecksActual']['everySixExitAndTeeZero'] and proof['oldRaw135Exact'] and proof['rawFiles']==363 and proof['typedDenials58']==58 and proof['newStudioCompile'] is False and proof['newBrowserOrNativeObservation'] is False
 return found,actual_studio
def main():
 p=argparse.ArgumentParser()
 for n in ('repo','prior-dir','proof','out'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();R=a.repo.resolve();D=a.prior_dir.resolve();C=a.proof.resolve();o=a.out.resolve()
 raw=C.read_bytes();assert H(raw)==PROOF_SHA and raw==git(R,'show','HEAD:scripts/r83-studio-authored-roughness-reuse-host/prior-studio-proof.json')
 proof=strict(raw);assert proof['schema']=='tria-r83-prior-studio-v1-reuse-proof' and proof['currentProduct']=={'commit':V2,'tree':V2T}
 c,t=git(R,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();assert c==os.environ['GITHUB_SHA'] and git(R,'rev-parse','HEAD^').decode().strip()==V2 and not git(R,'status','--porcelain','--untracked-files=no')
 headers(git(R,'cat-file','commit',c),c,t,[V2])
 run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB'];assert run>RUN and attempt>0 and job=='fresh-web'
 names,inputs=source_inputs(R,proof);found,studio=verify_prior(R,D,proof,names,inputs)
 current={'commit':c,'tree':t,'runId':run,'attempt':attempt,'job':job}
 producer={k:proof['producer'][k] for k in ('commit','tree','runId','jobId','artifact')}
 result={'schema':'tria-r83-studio-reused-v1-v2','allExact':True,'allStudioInputBytesIdentical256':True,'exactAllOriginalMembers392':True,'newStudioCompile':False,'newBrowserOrNativeObservation':False,'priorStudioHardJoinSuccess':True,'priorSharedJobConclusion':'failure','current':current,'currentProduct':proof['currentProduct'],'producer':producer,'studio':studio,'priorOriginalZip':proof['producer']['originalZip'],'currentReadMethod':'actions/download-artifact exact run/name; all extracted member bytes matched previously independently admitted original, no outer ZIP reread claim on current host','proof':P(raw),'priorIndependentScoped':proof['priorIndependentScoped'],'priorIndependentTerminalStudio':proof['priorIndependentTerminalStudio'],'manifest':found['SHA256SUMS'],'priorGuardReceipt':found['receipt.json'],'priorJoinedReceipt':found['corrected-joined.json'],'oldRaw135Exact':True,'rawFiles':363,'typedDenials58':58,'noJs2':2,'sameAll37Pages':True}
 assert not o.exists();o.parent.mkdir(parents=True,exist_ok=True);o.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
