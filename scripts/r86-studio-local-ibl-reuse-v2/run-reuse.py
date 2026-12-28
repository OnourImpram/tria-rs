#!/usr/bin/env python3
"""Reuse exact admitted R86 V1 Studio observation; no fresh Studio runtime."""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,os,re,subprocess,sys
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:{'bytes':len(b),'sha256':H(b)}
def strict(b):
    def pairs(items):
        d={}
        for k,v in items:
            assert k not in d,k
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
p=argparse.ArgumentParser();p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--check',action='store_true');args=p.parse_args()
R=Path(__file__).resolve().parents[2];P=args.prior.resolve();O=args.out.resolve()
C=R/'scripts/r86-studio-local-ibl-reuse-v2/prior-studio-v1.json';raw=C.read_bytes();c=strict(raw)
assert c['schema']=='tria-r86-studio-v1-reuse-origin-v1'
assert c['priorRun']==52303935266 and c['priorJob']==161757419808 and c['priorArtifact']==18052648946 and c['priorSharedJobSuccess'] is False and c['priorStudioHardJoinSuccess'] is True
assert c['priorOriginal']=={'bytes':3830298,'sha256':'2398d28c46494fdb39634c5d3f8462f35d95879adf8c150e13b2e322a5923d50'}
assert c['priorDecodedLog']=={'bytes':240205,'sha256':'eed0b5561989acff8ccd8d49aaeea04d26c30b53fdc3c28c30f636363cae9a3f'}
assert c['priorIndependentActualReceipt']['bytes']>0 and re.fullmatch('[0-9a-f]{64}',c['priorIndependentActualReceipt']['sha256'])
G=lambda *a:subprocess.check_output(['git','-C',str(R),*a])
V1='bc802e78a9ed8dee4db80cac616c31d847eb4355';V2='114ed26fba04ca16999b1865a6e39e922297e5a2'
T1='abecdbf5c032a81491cd16e432d6b3d6de65e1ce';T2='2508314374001187b5841f25475cdde93e07bd4b'
A='crates/tria-wasm/src/geometry/r86_closest_surface_tests.rs'
assert c['normalizedV1']=={'commit':V1,'tree':T1} and c['normalizedV2']=={'commit':V2,'tree':T2}
head,tree=G('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and os.environ['GITHUB_JOB']=='fresh-web'
for ref,expected_tree,parent in [(head,tree,V2),(V2,T2,V1),(V1,T1,'cd582de0d97fb8ed2efcf78179603b5876836671')]:
    h=G('cat-file','commit',ref).split(b'\n\n',1)[0].splitlines();assert h[0]==('tree '+expected_tree).encode() and [x for x in h if x.startswith(b'parent ')]==[('parent '+parent).encode()]
assert G('diff','--name-status',V1,V2).decode().splitlines()==['M\t'+A]
assert c['aliasOnly']=={'path':A,'old':{'bytes':4772,'sha256':'3b5bca5e6c7ff8a123e563bbc8f890c42320b27890799dc4f7d752b38697ff06'},'new':{'bytes':4822,'sha256':'57fba9aec2932dd0c68c79e50c07bead6b807405f63543ff6e1545b530ec569a'}}
assert M(G('show',V1+':'+A))==c['aliasOnly']['old'] and M(G('show',V2+':'+A))==M((R/A).read_bytes())==c['aliasOnly']['new']
sys.path.insert(0,str(R/'scripts'))
from artifact_inputs import input_snapshot,verify_binding,WEB_REBUILD_FILES
from package import validate_studio
if not args.check:
    assert not G('status','--porcelain','--untracked-files=no')
else:
    # Only the existing Web producer may modify tracked generated Web outputs.
    assert set(G('diff','--name-only','HEAD').decode().splitlines())<=WEB_REBUILD_FILES
names=set(G('ls-files','-z').decode().rstrip('\0').split('\0'));ins=input_snapshot(R,names,'studio')
assert len(ins['files'])==269 and ins['sha256']=='91981bc1ac96ad0caba177a0377976d02c901c1f7989b0544ecfd40fbc7b438c' and A not in ins['files']
assert ins==c['studioInputs']
for n,h in ins['files'].items():
    path=R/n
    assert path.is_file() and not path.is_symlink() and path.resolve()==path
    assert H(path.read_bytes())==H(G('show','HEAD:'+n))==H(G('show',V2+':'+n))==H(G('show',V1+':'+n))==h,n
for n,v in c['frozenAndProductPins'].items():
    assert H((R/n).read_bytes())==H(G('show','HEAD:'+n))==H(G('show',V2+':'+n))==H(G('show',V1+':'+n))==v,n
assert len(c['frozenAndProductPins'])==6
# Artifact action materializes the prior archive. Rehash ALL extracted members including
# original SHA256SUMS; the independently verified outer ZIP pin remains recorded, not
# falsely described as downloaded raw ZIP by this V2 role.
members={};root=P.resolve()
assert root.is_dir() and not args.prior.is_symlink()
for path in root.rglob('*'):
    assert not path.is_symlink() and path.resolve()==path,path
    if path.is_dir():continue
    assert path.is_file()
    n=path.relative_to(root).as_posix()
    assert n and '..' not in PurePosixPath(n).parts and n not in members
    members[n]=M(path.read_bytes())
assert len(members)==191 and members==c['all191PriorExtractedMembers']
manifest={};mf=(root/'SHA256SUMS').read_bytes()
for line in mf.decode().splitlines():
    m=re.fullmatch(r'([0-9a-f]{64})  \./(.+)',line);assert m
    h,n=m.groups();assert n not in manifest and n!='SHA256SUMS';manifest[n]=h
assert len(manifest)==190 and manifest=={n:v['sha256'] for n,v in members.items() if n!='SHA256SUMS'}
rawfiles={n:v for n,v in members.items() if n.startswith(('native/','raw/'))}
assert len(rawfiles)==162 and sum(n.startswith('native/') for n in rawfiles)==60 and sum(n.startswith('raw/') for n in rawfiles)==102
J=lambda n:strict((root/n).read_bytes())
prior=J('source-preflight.json');assert (root/'source-preflight.json').read_bytes()==(root/'source-postflight.json').read_bytes()
assert prior['normalized']==c['normalizedV1'] and prior['studioInputs']==ins and prior['frozenAndProductPins']==c['frozenAndProductPins']
host=J('expected-host.json');assert prior['host']==host==c['priorHost']
assert host['runId']==c['priorRun'] and host['attempt']==1 and host['job']=='fresh-web'
old=J('old-controls.json');compare=J('old-comparison.json');join=J('corrected-joined.json');guard=J('receipt.json')
for key in ('pages.build.exit','native.exit','actual.exit','guard.exit'):
    assert (root/key).read_bytes()==b'0\n'
for key in ('actual.stderr','guard.stderr'):
    assert (root/key).read_bytes()==b''
assert join['schema']=='tria-r86-studio-corrected-joined-v1' and join['host']==host
assert all(join[k] is True for k in ('allExact','newStudioBuild','nativeReferenceOnly','oldSamePath138Exact','oldCrossRole24Exact','intentionalSamePath8Exact','oldOnly4Exact','newOnly16Exact','actualNativeOwnedSourceStatus','actualOriginalStateAndRedoPreserved','actualTwoHdrsEach','actualInvalidAtomicEach'))
assert join['actualDesiredLanes']==2 and join['noJs']==2 and join['rawFiles']==162 and all(join[k]==0 for k in ('nativeExit','browserExit','guardExit','pagesBuildExit'))
assert join['receipt']==members['receipt.json'] and join['oldComparison']==members['old-comparison.json']
assert compare['schema']=='tria-r86-old-v2-current-comparison-v1' and compare['allCurrent162Raw']==rawfiles and compare['differences']==compare['oldOnlyDifferences']=={}
assert (compare['nativeRaw'],compare['browserRaw'],compare['samePathCount'],compare['crossRoleCount'],len(compare['intentionalSamePath8']),len(compare['oldOnly4']),len(compare['newOnly16']))==(60,102,138,24,8,4,16)
assert all(compare[k] is True for k in ('oldSamePath138Exact','oldCrossRole24Exact','intentionalSamePath8Exact','oldOnly4Exact','newOnly16Exact'))
assert compare['prior']==old['actualOld'] and compare['previousV1Failure']==old['previousV1Failure'] and old['previousV1Failure']['terminal']=='failure'
assert guard['classification']=='observed_reversible_local_ibl_and_persistent_source_status' and guard['allExact'] is True and guard['actualTargetLanes']==2 and guard['browserEvidenceFiles']==102 and guard['noJs']==2
assert guard['raw']==members['actual.json'] and guard['native']['files']==60 and guard['native']['nativeReferenceOnly'] is True and guard['native']['manualTwoOptionRestoreExact'] is True
assert [x['view'] for x in guard['views']]==['desktop','mobile'] and all(x['actualTarget'] is True and x['nativeOwnedSourceStatus'] is True and x['originalStateAndRedoPreserved'] is True and x['rawFiles']==51 and x['actualHdrLoads']==2 and x['actualMalformedDenials']==1 for x in guard['views'])
origin=J('origin.json');b=J('studio-pages.build.json');html=root/'studio-index.html'
verify_binding(R,names,'studio',b,{'dist/Tria-Studio.html':html})
embedded=validate_studio(html)
built={**members['studio-index.html'],'bindingBytes':members['studio-pages.build.json']['bytes'],'bindingSha256':members['studio-pages.build.json']['sha256'],'embeddedWasmSha256':embedded,'inputCount':len(ins['files']),'inputSha256':ins['sha256']}
assert b['mode']=='fresh_build' and b['inputs']==ins and embedded==b['embedded_wasm_sha256'] and built==join['studio']==guard['studio']==origin['studio']==c['priorBuilt']
assert origin['schema']=='tria-r86-studio-build-origin-v1' and origin['compileOrigin']=={k:host[k] for k in ('runId','attempt','job')} and origin['mode']=='fresh_for_observation' and origin['freshBuildExit']==0
assert origin['source']=={'commit':host['commit'],'tree':host['tree']} and len(origin['all37Pages'])==37 and origin['all37Pages']['studio/index.html']==members['studio-index.html']
receipt={'schema':'tria-r86-studio-v1-reuse-v1','allExact':True,'sourceUnchanged':True,'studioInputs':269,'studioInputSha256':ins['sha256'],'members':191,'manifestRows':190,'rawFiles':162,'nativeRaw':60,'browserRaw':102,'priorStudioHardJoinSuccess':True,'priorSharedJobSuccess':False,'newStudioBuild':False,'newStudioObservation':False,'newNativeExecution':False,'newBrowserExecution':False,'priorRun':c['priorRun'],'priorJob':c['priorJob'],'priorArtifact':c['priorArtifact'],'priorOriginal':c['priorOriginal'],'priorDecodedLog':c['priorDecodedLog'],'priorIndependentActualReceipt':c['priorIndependentActualReceipt'],'priorOuterArchiveEvidence':'independently admitted V1 original; current download action revalidated extracted members, not raw outer ZIP','priorHost':host,'priorBuilt':built,'priorJoined':members['corrected-joined.json'],'priorComparison':members['old-comparison.json'],'priorGuard':members['receipt.json'],'allPriorMemberMapSha256':H(json.dumps(members,sort_keys=True,separators=(',',':')).encode()),'originMap':M(raw),'normalizedV1':c['normalizedV1'],'normalizedV2':c['normalizedV2'],'aliasOnly':c['aliasOnly'],'host':{'commit':head,'tree':tree,'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']}}
assert receipt['host']['runId']>0 and receipt['host']['runId']!=c['priorRun'] and receipt['host']['attempt']>0
data=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
if args.check:
    assert O.is_file() and not O.is_symlink() and O.read_bytes()==data
else:
    assert not O.exists();O.parent.mkdir(parents=True,exist_ok=True);O.write_bytes(data)
print('R86 Studio V1 actual exact reused on V2; no new Studio observation/build',H(data),len(members),len(rawfiles),len(ins['files']))
