"""Exact R98 targeted shared-Web V3 source only; both original failures and prior actual scope remain separate."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
P=Path('scripts/r98-corrected-web-v3-root')
V2ROOT='scripts/r98-corrected-web-v2-root'
OLDROOT='scripts/r98-corrected-root'
BASE='461e4883af1b18bb211d16abf94818899ffabd11'
BT='c61b7de3ba830896114483296b9b1de8b1bd1b1b'
CANON='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'
CT='fe6867b98237bd60ed9629ca2531130405c8c418'
PRE='09ec79a7e7a31827deeb7fd10734a077d6dc114d'
PT='889fb9d78fcaca9afcf0f37de17dff8bf5d75aff'
FORMAT='8931a3bce8c2b55294ca5a3d0a42b9546ae0ae79'
FT='c5e04ed94c1aef9ea5f42c9a3d5e6643ce3283fe'
NORMALIZED='5fee9f68b38a902ae0ed2933a1c351d7836522eb'
NT='bb8a84331cca8269332ab41798222d20caa60cdb'
V1='c494914baf779bc9f510e21901bc61f802ff46aa'
VT='348f933acc0bc55ebf841853aeaacf1448081d6f'
EFFECTIVE='ea13f2516943b372baedbef400cb3f3dc65e4cbe'
ET='7acc586a406d7b101abb405acfe15d85470ab950'
V2='177f4b123f662c092e74b88e6b143f8d6b0eb095'
V2T='f432df1b53fd99b89557f15ca71d9dd38dfcf48d'
LATEST='f836f063099a330e0236749549405bcdfc6973eb'
LT='28fcbba41457500a2b3c17ca623666917948ce87'
V2_MANIFEST='f2ec71be2d1791f62af2ce5e538a4b79593faeca5e82bffa6fa8fe24ea352e52'
V2_CI='e2848c16d1336704a9d2405ef30f7d10e0311545ea4998d9d423580b1d144fb3'
V2_FAILURE='cd4db519f3f3848d20c22d6fcc0ad38ed3c68d1520f9eaa82cc89c47b71c7d5d'
FIX2='crates/tria-wasm/src/models/r98_scene_selection_tests.rs'
B2={'bytes':6515,'sha256':'384c8f44006924a0f8f27aa98cffae9b5d325849492d5d3175f8d6e3581bd3d5'}
A2={'bytes':6545,'sha256':'df1907412637d0ed2845395e9218260dc419c26f6dc3bdc660ff356795ab1110'}
OLD2=b'    let _: fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32> =\n        TriaEngine::load_glb_scene;\n'
NEW2=b'    type LoadGlbScene = fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32>;\n    let _: LoadGlbScene = TriaEngine::load_glb_scene;\n'
FIX='crates/tria-wgpu/tests/r98_gpu_world_clip_support/mod.rs'
B={'bytes':57750,'sha256':'30e6ad1303137c39a9a967f166e2c374af2b1ebfc4f2b27b93c6dc41759c5152'}
A={'bytes':57868,'sha256':'7114ef25f7ffcda4fc470d0f7d68b6092ee35e2128c4d2e5e60e177963e64cfc'}
ANCHOR=b'    let (f, qs) = chart(name, false);\n'
INSERT=b'    assert_eq!(\n        qs[0].any,\n        matches!(name, "quadrant-any" | "disjoint-any" | "six-any-neutral")\n    );\n'
V1_MANIFEST='6c28f83a60218d7566e1b8e5f255292e5e9e42192ef398ec8338332df6023067'
V1_CI='958ff7a393d314d0b1af0a47f4180c5bc88b30404de5e7291e3193a75c06f063'
V1_SOURCE='93766e9bc23a86dde5a3295c800dc747807d50b2895559f4c9d7329e3d666705'
FAILURE='d686cfb902b8070ea69bf6196123849c52c64b8544edb78e55fa5d8802e50686'
SUCCESS='f0ac604029068de17c4b3637d870278e4ae6db3a69c9bc8461af9e5027b03d24'
def g(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def sha(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {'bytes':len(b),'sha256':sha(b)}
def gid(kind,b):return hashlib.sha1(kind.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def identity(c,t,parents):
    b=g('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
    assert gid('commit',b)==c and h[0]==b'tree '+t.encode()
    assert [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents
def status(a,b):
    d={}
    for row in g('diff','--name-status','--no-renames',a,b).decode().splitlines():
        k,n=row.split('\t');assert n not in d and k in ('A','M');d[n]=k
    return d
def direct(c,n):return g('show',c+':'+n)
def read(n):
    p=Path(n);assert not p.is_absolute()and not set(p.parts)&{'.','..'}and p.is_file()and not p.is_symlink()and p.resolve()==Path.cwd()/p,p
    b=p.read_bytes();assert b==direct(HEAD,str(p)),p;return b
def unique(xs):
    d={}
    for k,v in xs:assert k not in d,k;d[k]=v
    return d
def J(b):return json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def pin(b,n,h):assert sha(b)==h,n;return J(b)
def manifest(b):
    d={}
    for l in b.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_./-]+)',l);assert m and m[2]not in d and not set(Path(m[2]).parts)&{'.','..'}and not Path(m[2]).is_absolute(),l;d[m[2]]=m[1]
    assert list(d)==sorted(d) and b==''.join(f'{h}  {n}\n'for n,h in d.items()).encode()
    return d
HEAD,HT=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert HEAD==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=all')
identity(BASE,BT,['a6b6d623b1d6700176c7f730949b08021e738544','625189850d364b0853a671a27b2bd8ef8a6f7da4'])
identity(CANON,CT,[BASE]);identity(PRE,PT,[CANON]);identity(FORMAT,FT,[PRE]);identity(NORMALIZED,NT,[PRE])
identity('b1ad7322931e9406515616c0775e513cdc41e2f2','0baeed6780c149bbf3c62c69b78fe0dbd4545259',[CANON])
identity('a4a288b45451746aaafb639fa430a1732f58f0a2','c8ccb23542e4a17d3af6e36049de724075f04dea',['b1ad7322931e9406515616c0775e513cdc41e2f2'])
identity(V1,VT,[NORMALIZED]);identity(EFFECTIVE,ET,[NORMALIZED]);identity(V2,V2T,[EFFECTIVE]);identity(LATEST,LT,[EFFECTIVE]);identity(HEAD,HT,[LATEST])
assert status(NORMALIZED,EFFECTIVE)=={FIX:'M'}
before=direct(NORMALIZED,FIX);after=direct(EFFECTIVE,FIX)
assert pair(before)==B and pair(after)==A and gid('blob',before)=='c34ed9dc741a67c6872af5732277a96a1b2fe6f7' and gid('blob',after)=='02fcfc22062813190c1f81ce3c7918258215c58b'
assert len(INSERT)==118 and before.count(ANCHOR)==after.count(ANCHOR+INSERT)==1 and before.replace(ANCHOR,ANCHOR+INSERT,1)==after and after.replace(ANCHOR+INSERT,ANCHOR,1)==before and read(FIX)==after
assert status(EFFECTIVE,LATEST)=={FIX2:'M'} and status(NORMALIZED,LATEST)=={FIX:'M',FIX2:'M'}
b2=direct(EFFECTIVE,FIX2);a2=direct(LATEST,FIX2);assert pair(b2)==B2 and pair(a2)==A2 and gid('blob',b2)=='97a30930b876ceb2c6b9f8516f7276a9f5f1dc90' and gid('blob',a2)=='80ac4541468c3774b72d1e788e727d53831de804'
assert b2.count(OLD2)==a2.count(NEW2)==1 and b2.replace(OLD2,NEW2,1)==a2 and a2.replace(NEW2,OLD2,1)==b2 and len(a2)-len(b2)==30 and read(FIX2)==a2
orig_paths=status(NORMALIZED,V1);assert len(orig_paths)==77 and orig_paths['.github/workflows/ci.yml']=='M'and all(v=='A'for n,v in orig_paths.items()if n!='.github/workflows/ci.yml')
orig_m=direct(V1,OLDROOT+'/helper-pins.sha256');assert sha(orig_m)==V1_MANIFEST and sha(direct(V1,'.github/workflows/ci.yml'))==V1_CI
old_manifest=manifest(orig_m);assert len(old_manifest)==75 and set(old_manifest)==set(orig_paths)-{'.github/workflows/ci.yml',OLDROOT+'/helper-pins.sha256'}
assert all(sha(direct(V1,n))==h for n,h in old_manifest.items())
v2_paths=status(EFFECTIVE,V2);assert len(v2_paths)==31 and v2_paths['.github/workflows/ci.yml']=='M' and all(k=='A'for n,k in v2_paths.items()if n!='.github/workflows/ci.yml')
v2_m=direct(V2,V2ROOT+'/helper-pins.sha256');assert sha(v2_m)==V2_MANIFEST and sha(direct(V2,'.github/workflows/ci.yml'))==V2_CI
v2_manifest=manifest(v2_m);assert len(v2_manifest)==29 and set(v2_manifest)==set(v2_paths)-{'.github/workflows/ci.yml',V2ROOT+'/helper-pins.sha256'}
assert all(sha(direct(V2,n))==h for n,h in v2_manifest.items())
old_source=direct(V1,OLDROOT+'/source-pins.sha256');assert sha(old_source)==V1_SOURCE
source_pins=manifest(old_source);assert len(source_pins)==64 and set(source_pins)==set(status(BASE,NORMALIZED))==set(status(BASE,EFFECTIVE))==set(status(BASE,LATEST)) and source_pins[FIX]==B['sha256'] and source_pins[FIX2]==B2['sha256']
for n,h in source_pins.items():
    x=direct(NORMALIZED,n);y=direct(EFFECTIVE,n)
    z=direct(LATEST,n);assert sha(x)==h and y==(after if n==FIX else x) and read(n)==z and z==(a2 if n==FIX2 else y),n
# Exact original formatter identity and rows checked against original normalized, not relabeled as Effective.
prev_format=pin(direct(V1,OLDROOT+'/formatter-receipt.json'),'formatter receipt','ea77e870f3eec82fef40fc484a0e1223d74f955e9dd3eb06643a754e8ce8c350')
rows=pin(direct(V1,OLDROOT+'/formatter-rows.json'),'formatter rows','afbffdc6729b611842bf047f4321fe6769dc47ca691c256f4c4a261f0f371449')
assert (prev_format['preformat'],prev_format['tree'],prev_format['helper'],prev_format['base'],prev_format['changed'])==(PRE,PT,FORMAT,BASE,31)
assert [x['path']for x in rows]==g('diff','--name-only',BASE,PRE,'--','*.rs').decode().splitlines() and len(rows)==42
ms=['Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml']
commands=[dict(phase=p,command=['cargo','fmt','--manifest-path',m,'--all']+(['--','--check']if p=='check'else[]),status=0)for p in ('format','format-again','check')for m in ms]
assert prev_format['commands']==commands
project=[]
for row in rows:
    n=row['path'];b=direct(PRE,n);a=direct(NORMALIZED,n)
    d=dict(path=n,before=sha(b),after=sha(a),before_bytes=len(b),after_bytes=len(a),changed=b!=a);assert row=={**d,'before_blob':gid('blob',b),'after_blob':gid('blob',a)};project.append(d)
assert prev_format['rows']==project and set(status(PRE,NORMALIZED))=={r['path']for r in project if r['changed']}
# Exactly five historical rootEvidence owner inputs remain copied, original preflight is not executed in V2.
keep={OLDROOT+'/'+n for n in ('verify.sh','old-scoped-admission.json','formatter-origin.json','formatter-rows.json','formatter-receipt.json')}
assert all(read(n)==direct(V1,n)for n in keep)
old_ad=J(direct(V1,OLDROOT+'/old-scoped-admission.json'));assert old_ad['allIndependentScopedOldGatesAdmitted'] is True and old_ad['canonical']==CANON and all(v['admitted'] is True for v in old_ad['scopes'].values())
keepv2={V2ROOT+'/'+n for n in ('verify.sh','original-web-failure.json','original-successful-scopes.json')}
assert all(read(n)==direct(V2,n)for n in keepv2)
f=pin(read(V2ROOT+'/original-web-failure.json'),'original failed Web',FAILURE)
assert f['schema']=='tria-r98-original-corrected-web-failure-public-v1' and (f['run'],f['job'],f['artifact'],f['commit'],f['normalized'])==(52686842094,163053904539,18214248757,V1,NORMALIZED)
assert f['all13Crc']is f['literalGpuLogPrintedOnce']is f['tenPriorTrackedGeneratedBytesLiteral']is f['uploadSuccess']is f['wholeJobFailed']is f['originalFailurePreserved']is True
assert f['actualGpuClippyExit']==101 and f['teeExit']==0 and f['actualError']=='field any is never read; legacy integration test'
assert f['newWebRuntimeExecuted']is f['newBuildEmissionPackExecuted']is False and f['skipped']==['STANDALONE','DEPENDENCY','BUILD','SDK','PACK','OLD','SETUP','RESOURCE','ASSET']
failed_logs={'dist/r98-combined-fresh-web/gpu-clippy'+x for x in ('.exit','-tee.exit','.log')}
assert len(f['members'])==13 and set(f['members'])-failed_logs==set(n for n in f['members']if n.startswith('packages/tria-web/wasm/'))
for n in set(f['members'])-failed_logs:assert f['members'][n]==pair(direct(NORMALIZED,n))==pair(direct(EFFECTIVE,n))==pair(read(n)),n
s=pin(read(V2ROOT+'/original-successful-scopes.json'),'original seven admitted jobs',SUCCESS)
assert s['schema']=='tria-r98-original-corrected-successful-scopes-public-v1'and s['originalRun']==52686842094 and s['originalHelper']==V1 and s['originalNormalized']==NORMALIZED and s['effective']==EFFECTIVE and s['wholeOriginalConclusion']=='failure' and s['allSevenIndependentScopesAdmitted']is True and s['sourceCarryIsNotNewRuntimeOrBinaryEquivalence']is True
assert set(s['scopes'])=={'official','cpu','physics','gpu','assets','sdk','studio'} and all(x['admitted']is True and x['job']>0 and x['artifact']>0 for x in s['scopes'].values())
assert len({x['job']for x in s['scopes'].values()})==7 and len({x['artifact']for x in s['scopes'].values()})==7
# V2 GPU strict is admitted actual history, not a fabricated V3 execution. V2 failed only the previously missing standalone Clippy. Both original failed jobs and ten inherited files remain exact.
v=pin(read(P/'original-web-v2-failure.json'),'original Web V2 actual failure',V2_FAILURE)
assert v['schema']=='tria-r98-original-corrected-web-v2-failure-public-v1' and (v['run'],v['job'],v['artifact'],v['helper'],v['helperTree'],v['effective'],v['effectiveTree'])==(52689803519,163063600885,18214434381,V2,V2T,EFFECTIVE,ET)
assert v['all20Crc']is v['actualGpuClippyFinished']is v['literalGpuAndStandaloneLogsPrintedOnce']is v['actualRootPreflightExact']is v['uploadSuccess']is v['wholeJobFailed']is v['tenPriorTrackedGeneratedBytesLiteral']is True
assert v['actualGpuClippyExit']==v['gpuTeeExit']==v['actualStandaloneFmtExit']==v['standaloneFmtTeeExit']==v['standaloneClippyTeeExit']==0 and v['actualStandaloneClippyExit']==101
assert v['newWebRuntimeExecuted']is v['newBuildEmissionPackExecuted']is False and v['skipped']==['DEPENDENCY','BUILD','SDK','PACK','OLD','SETUP','RESOURCE','ASSET']
assert v['priorOriginalV1FailureCarry']['originalArtifact']==f['artifact'] and v['priorOriginalV1FailureCarry']['originalCorrectedSharedWebV1FailureRetained']is True
prefix='dist/r98-combined-fresh-web/'
v2_logs={prefix+n+x for n in ('gpu-clippy','standalone-fmt','standalone-clippy')for x in ('.log','.exit','-tee.exit')}
assert set(v['members'])=={n for n in f['members']if n.startswith('packages/')}|v2_logs|{prefix+'original-v1-failure-retained.json'} and len(v['members'])==20
for n in set(v['members'])-v2_logs-{prefix+'original-v1-failure-retained.json'}:assert v['members'][n]==f['members'][n]==pair(direct(LATEST,n))==pair(read(n))
gpu_log=read(P/'gpu-v2-clippy.log')
assert pair(gpu_log)==v['members'][prefix+'gpu-clippy.log']=={'bytes':11697,'sha256':'b421c6efa2f524cb148a66b42f8fc40f02f2f3a2a96ba40b0f4363a41248eeab'} and b'Finished 'in gpu_log and b'error:'not in gpu_log
assert v['members'][prefix+'gpu-clippy.exit']==v['members'][prefix+'gpu-clippy-tee.exit']==pair(b'0\n')
assert v['members'][prefix+'standalone-fmt.exit']==v['members'][prefix+'standalone-fmt-tee.exit']==pair(b'0\n') and v['members'][prefix+'standalone-fmt.log']==pair(b'')
assert v['members'][prefix+'standalone-clippy.exit']==pair(b'101\n') and v['members'][prefix+'standalone-clippy-tee.exit']==pair(b'0\n')
carry=v['v2GpuStrictActualCarryOnly'];assert carry['source']==EFFECTIVE and carry['tree']==ET and carry['rawGpuClippyLog']==pair(gpu_log) and carry['noNewGpuRunClaim']is carry['noPriorBinaryEquivalenceClaim']is True
# Compare the conservative complete local GPU all-target package/dependency and lock scope, excluding the unrelated WASM test alias path.
sys.path.insert(0,str(Path.cwd()/'scripts'));from artifact_inputs import cargo_inputs,input_snapshot
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'))
required={'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml','.gitattributes','scripts/artifact_inputs.py','crates/tria-wgpu/Cargo.lock'}|{n for n in names if n.startswith('.cargo/')}
assert required<=names
gpu_base=cargo_inputs(Path.cwd(),names,'crates/tria-wgpu/Cargo.toml',required)
gpu_manifests=sorted(n for n in gpu_base if n.endswith('/Cargo.toml'));gpu_prefixes={str(Path(n).parent)+'/'for n in gpu_manifests}
gpu_files=gpu_base|{n for n in names if any(n.startswith(p)for p in gpu_prefixes)}
gpu_map={n:sha(read(n))for n in sorted(gpu_files)}
assert len(gpu_manifests)==carry['pathDependencyManifests']==18 and len(gpu_map)==carry['allTargetPackageClosureCount']==994 and not any(n.startswith('crates/tria-wasm/')for n in gpu_map) and FIX2 not in gpu_map
assert sha(json.dumps(gpu_map,sort_keys=True,separators=(',',':')).encode())==carry['allTargetPackageClosureSha256']=='e8a2fc31ef8e27264fe7d6b154d844a23ba9a1e6f86bd0c5012a5dfba7218b50'
assert all(sha(direct(EFFECTIVE,n))==h==sha(direct(LATEST,n))for n,h in gpu_map.items()) and all(b'tria-wasm' not in read(n)for n in gpu_map if n.endswith('.rs'))
# Web compiler closure includes the normalized cfg-test file, hence exact one input digest change. Studio excludes both fixture corrections.
web=input_snapshot(Path.cwd(),names,'web');oldweb=J(direct(V2,'scripts/r98-fresh-host/source-pins.json'))['web'];assert len(web['files'])==len(oldweb['files'])==425 and oldweb['sha256']=='5987e78203769ce966575525eacf27c9dfe902c8e81c941ca829d83c2c4db519'
assert oldweb['files'][FIX2]==B2['sha256'] and web['sha256']=='0c706903e7b581ffb9369ae75b98eb58a63619334458e584f27dd5cae8836de1' and web['files']=={**oldweb['files'],FIX2:A2['sha256']}
assert all(sha(direct(LATEST,n))==h==sha(read(n))and (n==FIX2 or sha(direct(EFFECTIVE,n))==h)for n,h in web['files'].items())
studio=input_snapshot(Path.cwd(),names,'studio');assert studio==J(direct(V1,'scripts/r98-studio-glb-readiness-corrected-host/source-pins.json'))['studioInputs'] and len(studio['files'])==318 and studio['sha256']=='1ed3ca2782dfc32041416685e5e8e18dd59e662420f8511bd48879bceb22f6f9'
assert all(sha(direct(NORMALIZED,n))==h==sha(direct(LATEST,n))==sha(read(n))for n,h in studio['files'].items())
# Only the missing shared Web owner and immutable original source/evidence helper subsets are present.
H=status(LATEST,HEAD);assert H.get('.github/workflows/ci.yml')=='M' and all(k=='A'for n,k in H.items()if n!='.github/workflows/ci.yml')
manifest_path=str(P/'helper-pins.sha256');mp=read(manifest_path);assert sha(mp)==os.environ['TRIA_R98_CORRECTED_WEB_V3_HELPER_MAP_SHA'];m=manifest(mp)
assert set(m)==set(H)-{'.github/workflows/ci.yml',manifest_path} and keep|keepv2<=set(m)
new_owner={'scripts/r98-sdk-web-v3/proof.py','scripts/r98-sdk-web-v3/strict-v3.py','scripts/r98-scene-selection-corrected-v3/proof.py','scripts/r98-scene-selection-corrected-v3/source-pins.json'}
required=set(v2_manifest)-{V2ROOT+'/verify.py'}|new_owner|{str(P/n)for n in ('verify.sh','verify.py','original-web-v2-failure.json','gpu-v2-clippy.log')}
assert set(m)==required
ci=read('.github/workflows/ci.yml');assert ci.count(b'\n  r98-shared-web-corrected-v3:\n')==1 and len(re.findall(rb'(?m)^  [A-Za-z0-9_-]+:[ \t]*$',ci.split(b'jobs:\n',1)[1]))==1
assert b'dot/r98-corrected-web-v3-proof' in ci and ci.count(b'actions/upload-artifact@v4')==1 and b'r98-combined-fresh-web-v3' in ci and b'actions/deploy-pages' not in ci and b'actions/upload-pages-artifact' not in ci
assert b'observe gpu-clippy cargo clippy' not in ci and b'scripts/r98-sdk-web-v3/proof.py' in ci and b'scripts/r98-sdk-web-v3/strict-v3.py' in ci
sdk_pin='scripts/r98-sdk-world-matrix-corrected/source-pins.json';web_pin='scripts/r98-fresh-host/source-pins.json'
for n,h in m.items():
    b=read(n);assert sha(b)==h and gid('blob',b)==g('rev-parse',HEAD+':'+n).decode().strip(),n
    if n in v2_manifest and n not in (sdk_pin,web_pin):assert b==direct(V2,n),n
sdk=J(direct(V2,sdk_pin));assert sdk['retainedCurrent'][FIX2]==B2 and len(sdk['retainedCurrent'])==698
sdk['chain'].insert(0,[LATEST,LT]);sdk['retainedCurrent'][FIX2]=A2;assert J(read(sdk_pin))==sdk
w=J(direct(V2,web_pin));assert w['web']==oldweb;w['web']=web;assert J(read(web_pin))==w
asset_old='scripts/r98-scene-selection-corrected/source-pins.json';assert read(asset_old)==direct(V1,asset_old) and len(J(read(asset_old))['current'])==862
asset3=J(read('scripts/r98-scene-selection-corrected-v3/source-pins.json'))
assert asset3['effective']==[LATEST,LT] and asset3['previousEffective']==[EFFECTIVE,ET] and asset3['originalWebV2Helper']==[V2,V2T] and asset3['originalCorrectedHelper']==[V1,VT]
assert asset3['aliasDelta']['path']==FIX2 and asset3['aliasDelta']['before']==B2 and asset3['aliasDelta']['after']==A2 and asset3['aliasDelta']['beforeAnchor'].encode()==OLD2 and asset3['aliasDelta']['afterAnchor'].encode()==NEW2
assert len(asset3['originalOwnerFiles'])==5 and all(pair(read(n))==h==pair(direct(V1,n))for n,h in asset3['originalOwnerFiles'].items())
assert len(asset3['originalV2OwnerFiles'])==2 and all(pair(read(n))==h==pair(direct(V2,n))for n,h in asset3['originalV2OwnerFiles'].items())
assert all(pair(read(n))==h for n,h in asset3['v2RootEvidence'].items()) and all(pair(read(n))==h for n,h in asset3['v3RootEvidence'].items())
assert sha(read('scripts/r98-scene-selection-corrected-v3/proof.py'))=='345e9263292b4982a5578bce1fcb5654009752f50f30d1eee687a7fa7e2ba58d' and sha(read('scripts/r98-scene-selection-corrected-v3/source-pins.json'))=='5f029e19b401689edb5760e466dfaa37d68bd5dad1292e4a71bbcd2885301bc0'
assert len(m)==36
print('R98_CORRECTED_WEB_V3_ROOT_EXACT',HEAD,LATEST,64,42,31,994,425,318,len(m),flush=True)
