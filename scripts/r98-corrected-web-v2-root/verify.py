"""Exact R98 targeted shared-Web V2 source only; original failure and seven successful jobs remain separate."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
P=Path('scripts/r98-corrected-web-v2-root')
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
identity(V1,VT,[NORMALIZED]);identity(EFFECTIVE,ET,[NORMALIZED]);identity(HEAD,HT,[EFFECTIVE])
assert status(NORMALIZED,EFFECTIVE)=={FIX:'M'}
before=direct(NORMALIZED,FIX);after=direct(EFFECTIVE,FIX)
assert pair(before)==B and pair(after)==A and gid('blob',before)=='c34ed9dc741a67c6872af5732277a96a1b2fe6f7' and gid('blob',after)=='02fcfc22062813190c1f81ce3c7918258215c58b'
assert len(INSERT)==118 and before.count(ANCHOR)==after.count(ANCHOR+INSERT)==1 and before.replace(ANCHOR,ANCHOR+INSERT,1)==after and after.replace(ANCHOR+INSERT,ANCHOR,1)==before and read(FIX)==after
orig_paths=status(NORMALIZED,V1);assert len(orig_paths)==77 and orig_paths['.github/workflows/ci.yml']=='M'and all(v=='A'for n,v in orig_paths.items()if n!='.github/workflows/ci.yml')
orig_m=direct(V1,OLDROOT+'/helper-pins.sha256');assert sha(orig_m)==V1_MANIFEST and sha(direct(V1,'.github/workflows/ci.yml'))==V1_CI
old_manifest=manifest(orig_m);assert len(old_manifest)==75 and set(old_manifest)==set(orig_paths)-{'.github/workflows/ci.yml',OLDROOT+'/helper-pins.sha256'}
assert all(sha(direct(V1,n))==h for n,h in old_manifest.items())
old_source=direct(V1,OLDROOT+'/source-pins.sha256');assert sha(old_source)==V1_SOURCE
source_pins=manifest(old_source);assert len(source_pins)==64 and set(source_pins)==set(status(BASE,NORMALIZED))==set(status(BASE,EFFECTIVE)) and source_pins[FIX]==B['sha256']
for n,h in source_pins.items():
    x=direct(NORMALIZED,n);y=direct(EFFECTIVE,n)
    assert sha(x)==h and read(n)==y and y==(after if n==FIX else x),n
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
f=pin(read(P/'original-web-failure.json'),'original failed Web',FAILURE)
assert f['schema']=='tria-r98-original-corrected-web-failure-public-v1' and (f['run'],f['job'],f['artifact'],f['commit'],f['normalized'])==(52686842094,163053904539,18214248757,V1,NORMALIZED)
assert f['all13Crc']is f['literalGpuLogPrintedOnce']is f['tenPriorTrackedGeneratedBytesLiteral']is f['uploadSuccess']is f['wholeJobFailed']is f['originalFailurePreserved']is True
assert f['actualGpuClippyExit']==101 and f['teeExit']==0 and f['actualError']=='field any is never read; legacy integration test'
assert f['newWebRuntimeExecuted']is f['newBuildEmissionPackExecuted']is False and f['skipped']==['STANDALONE','DEPENDENCY','BUILD','SDK','PACK','OLD','SETUP','RESOURCE','ASSET']
failed_logs={'dist/r98-combined-fresh-web/gpu-clippy'+x for x in ('.exit','-tee.exit','.log')}
assert len(f['members'])==13 and set(f['members'])-failed_logs==set(n for n in f['members']if n.startswith('packages/tria-web/wasm/'))
for n in set(f['members'])-failed_logs:assert f['members'][n]==pair(direct(NORMALIZED,n))==pair(direct(EFFECTIVE,n))==pair(read(n)),n
s=pin(read(P/'original-successful-scopes.json'),'original seven admitted jobs',SUCCESS)
assert s['schema']=='tria-r98-original-corrected-successful-scopes-public-v1'and s['originalRun']==52686842094 and s['originalHelper']==V1 and s['originalNormalized']==NORMALIZED and s['effective']==EFFECTIVE and s['wholeOriginalConclusion']=='failure' and s['allSevenIndependentScopesAdmitted']is True and s['sourceCarryIsNotNewRuntimeOrBinaryEquivalence']is True
assert set(s['scopes'])=={'official','cpu','physics','gpu','assets','sdk','studio'} and all(x['admitted']is True and x['job']>0 and x['artifact']>0 for x in s['scopes'].values())
assert len({x['job']for x in s['scopes'].values()})==7 and len({x['artifact']for x in s['scopes'].values()})==7
# Full source-only compiler input closures unchanged; test-support fixture is outside both.
sys.path.insert(0,str(Path.cwd()/'scripts'));from artifact_inputs import input_snapshot
names=set(g('ls-files','-z').decode().rstrip('\0').split('\0'))
for kind,sourcefile,field,count,digest in [('web','scripts/r98-fresh-host/source-pins.json','web',425,'5987e78203769ce966575525eacf27c9dfe902c8e81c941ca829d83c2c4db519'),('studio','scripts/r98-studio-glb-readiness-corrected-host/source-pins.json','studioInputs',318,'1ed3ca2782dfc32041416685e5e8e18dd59e662420f8511bd48879bceb22f6f9')]:
    x=input_snapshot(Path.cwd(),names,kind);assert x==J(direct(V1,sourcefile))[field] and x['sha256']==digest and len(x['files'])==count and FIX not in x['files']
    assert all(sha(direct(NORMALIZED,n))==v==sha(direct(EFFECTIVE,n))==sha(read(n))for n,v in x['files'].items())
# Scope only current targeted shared-Web files; all historical owner copies literal unless the two current source maps.
H=status(EFFECTIVE,HEAD);assert H.get('.github/workflows/ci.yml')=='M'and all(v=='A'for n,v in H.items()if n!='.github/workflows/ci.yml')
manifest_path=str(P/'helper-pins.sha256');mp=read(manifest_path);assert sha(mp)==os.environ['TRIA_R98_CORRECTED_WEB_V2_HELPER_MAP_SHA'];m=manifest(mp)
assert set(m)==set(H)-{'.github/workflows/ci.yml',manifest_path} and keep<=set(m)
prefixes=('scripts/r98-fresh-host/','scripts/r98-sdk-world-matrix-corrected/','scripts/r98-scene-selection-corrected/',str(P)+'/')
new_owner={'scripts/r98-sdk-web-v2/proof.py','scripts/r98-scene-selection-corrected-v2/proof.py','scripts/r98-scene-selection-corrected-v2/source-pins.json'}
required=keep|new_owner|{str(P/n)for n in ('verify.sh','verify.py','original-web-failure.json','original-successful-scopes.json')}|{'scripts/r98-fresh-host/'+n for n in ('source-pins.json','strict.py','scene_join.py','prior_parser.py','prior-r97-main-scope.json')}|{'scripts/r98-sdk-world-matrix-corrected/'+n for n in ('common.py','run-web.py','verify-result.py','old-actual.json','old-source-pins.json','old-prior-r97-main-pins.json','source-pins.json')}|{'scripts/r98-scene-selection-corrected/'+n for n in ('proof.py','old-actual.json','old-source-pins.json','old-recovery-pins.json','source-pins.json')}
assert set(m)==required
ci=read('.github/workflows/ci.yml');assert ci.count(b'\n  r98-shared-web-corrected-v2:\n')==1 and len(re.findall(rb'(?m)^  [A-Za-z0-9_-]+:[ \t]*$',ci.split(b'jobs:\n',1)[1]))==1
assert b'dot/r98-corrected-web-v2-proof' in ci and ci.count(b'actions/upload-artifact@v4')==1 and b'r98-combined-fresh-web-v2' in ci and b'actions/deploy-pages' not in ci and b'actions/upload-pages-artifact' not in ci
changed_maps={'scripts/r98-sdk-world-matrix-corrected/source-pins.json':'retainedCurrent'}
assert set(changed_maps)<=set(m) and all(n in keep or n in new_owner or n.startswith(prefixes)for n in m)
for n,h in m.items():
    b=read(n);assert sha(b)==h and gid('blob',b)==g('rev-parse',HEAD+':'+n).decode().strip(),n
    if n in old_manifest and n not in changed_maps:assert b==direct(V1,n),n
for n,key in changed_maps.items():
    x=J(direct(V1,n));y=J(read(n));assert x[key][FIX]==B
    x['chain'].insert(0,[EFFECTIVE,ET]);x[key][FIX]=A
    assert x==y and len(y[key])==698,n
asset_old='scripts/r98-scene-selection-corrected/source-pins.json';assert read(asset_old)==direct(V1,asset_old)
asset=J(read('scripts/r98-scene-selection-corrected-v2/source-pins.json'));src=J(read(asset_old))
assert len(src['current'])==862 and src['current'][FIX]==B and asset['effective']==[EFFECTIVE,ET] and asset['normalized']==[NORMALIZED,NT] and asset['originalCorrectedHelper']==[V1,VT]
assert asset['fixtureDelta']['path']==FIX and asset['fixtureDelta']['before']==B and asset['fixtureDelta']['after']==A
assert len(asset['originalOwnerFiles'])==5 and all(pair(read(n))==h==pair(direct(V1,n))for n,h in asset['originalOwnerFiles'].items())
assert asset['nativeAdmission']['independentReceipt']==s['scopes']['assets']['independentReceipt']and asset['nativeAdmission']['job']==s['scopes']['assets']['job']and asset['nativeAdmission']['artifact']==s['scopes']['assets']['artifact']
assert sha(read('scripts/r98-scene-selection-corrected-v2/proof.py'))=='05942de9f975179a47e7c54d5b0f7181da0f3226f508f9211a269a6f911a108a' and sha(read('scripts/r98-scene-selection-corrected-v2/source-pins.json'))=='0d313adfada5757336e4b362f4095eb19c8aa9cd73eedc16370bdf965a5d3a92'
assert sha(read('scripts/r98-sdk-web-v2/proof.py'))=='e16325766e3f44865b3b679d37dd9e11e6ba72cfcb1b949bf3cc18dcbdca6b5e'
# Old current fresh-host Web source pins do not change, only the two broad owner maps do.
assert read('scripts/r98-fresh-host/source-pins.json')==direct(V1,'scripts/r98-fresh-host/source-pins.json')
print('R98_CORRECTED_WEB_V2_ROOT_EXACT',HEAD,EFFECTIVE,64,42,31,len(m),flush=True)
