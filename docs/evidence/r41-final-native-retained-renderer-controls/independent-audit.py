#!/usr/bin/env python3
"""Independent archive replay: R41 exact final28 (separate corrected proof bound). No compilation/render reruns."""
import ast, collections, contextlib, hashlib, io, json, os, pathlib, re, stat, subprocess, sys, tempfile, zipfile
import yaml
if len(sys.argv) != 4:
    raise SystemExit('usage: independent-audit.py <repository with exact final Git commit> <exact helper workflow.yml> <original archive.zip>')
repo,workflow_path,p=map(lambda v:pathlib.Path(v).resolve(),sys.argv[1:])
n=109332;provider_sha='fbdf9422970b6025d713240e25c24b7aaf184b2bb542bde833fa917ea70820f2'
source='af0a66214dbf975bb8ef6104b16689741ac92ee1';tree='d5354284229f1abd31f354b1ce154867319aee81';parent='a05b431d3ae4bc9a5c58ea3c72a5acd7dc24bb2b';ptree='b196d790df86b3ff036b3222e3dd615e13ffef01';helper='9c559abb6e9a2a5e0a650a27cf1aa0d27db490a6';htree='d508460db5f7eb128bdd46d44e805046aafa8475'
sha=lambda b:hashlib.sha256(b).hexdigest()
git=lambda *a:subprocess.check_output(['git','-C',str(repo),*a])
assert git('rev-parse',source+'^{tree}').decode().strip()==tree and git('rev-parse',source+'^').decode().strip()==parent and git('rev-parse',parent+'^{tree}').decode().strip()==ptree
raw=p.read_bytes();assert len(raw)==n and sha(raw)==provider_sha
z=zipfile.ZipFile(io.BytesIO(raw));assert z.testzip() is None
names=z.namelist();assert len(names)==len(set(names))
for i in z.infolist():
    q=pathlib.PurePosixPath(i.filename)
    assert not q.is_absolute() and all(x not in ('.','..')for x in q.parts) and '\\' not in i.filename and stat.S_ISREG(i.external_attr>>16)
files={name:z.read(name)for name in names}
manifest={}
for l in files['SHA256SUMS'].decode().splitlines():
    d,path=l.split('  ',1);path=path.removeprefix('./')
    assert path not in manifest and re.fullmatch('[0-9a-f]{64}',d)
    manifest[path]=d
assert set(manifest)==set(files)-{'SHA256SUMS'} and all(sha(files[a])==h for a,h in manifest.items())
assert files['source.txt'].decode().splitlines()==[helper,htree,source,tree,'tracked_worktree_clean=true',parent,ptree]
assert files['helper-paths.txt'].decode().splitlines()==['.github/workflows/ci.yml','.github/workflows/r41-native-named-final.yml']
workflow=workflow_path.read_bytes();assert sha(workflow)=='ada8d6429e24825e69f8adff929b2ecdc03ee630e04ebac7b2f58f412ddbe7e1'
assert hashlib.sha1(b'blob '+str(len(workflow)).encode()+b'\0'+workflow).hexdigest()=='6e624594f535c839abbad30835ad79cf7c34f3ea'
w=yaml.safe_load(workflow);job=w['jobs']['render'];assert job['env']['WGPU_BACKEND']=='vulkan'
for k in ('TRIA_R34_REQUIRE_SOFTWARE_VULKAN','TRIA_EWA_REQUIRE_SOFTWARE_VULKAN','TRIA_R36_REQUIRE_SOFTWARE_VULKAN','TRIA_R37_REQUIRE_SOFTWARE_VULKAN','TRIA_R38_REQUIRE_SOFTWARE_VULKAN','TRIA_R39_REQUIRE_SOFTWARE_VULKAN','TRIA_R40_REQUIRE_SOFTWARE_VULKAN'):assert job['env'][k]=='1'
steps=job['steps']
lineage=next(s['run'] for s in steps if s.get('name','').startswith('Verify helper-only ancestry'))
expected=re.search(r"<<'HASHES'[^\n]*\n(.*?)\nHASHES\n",lineage,re.S).group(1)+'\n'
assert files['source-fixtures.sha256'].decode()==expected
pins=[]
for line in expected.splitlines():
    d,path=line.split('  ',1);b=git('show',source+':'+path)
    assert sha(b)==d
    g=git('ls-tree',source,'--',path).decode().strip();mode,t,blob=g.split('\t')[0].split()
    assert mode=='100644' and t=='blob' and g.split('\t')[1]==path
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blob
    pins.append({'path':path,'sha256':d,'blob':blob,'bytes':len(b),'mode':mode})
assert len(pins)==64 and len({p['path']for p in pins})==64
assert sorted(files['source-fixtures.git-tree.txt'].decode().splitlines())==sorted('100644 blob '+p['blob']+'\t'+p['path'] for p in pins)
step=next(s['run']for s in steps if s.get('name','').startswith('Execute twenty-eight'))
commands=re.findall(r'(?m)^run_case (\S+) cargo test [^\n]+$',step)
assert len(commands)==len(set(commands))==28
assert files['rc.txt'].decode().splitlines()==[case+'=0'for case in commands]
for case in commands:
    assert files[case+'.exit']==b'0\n'
    log=files[case+'.log'];assert b'test result: ok.' in log and b'test result: FAILED' not in log and b'NOT RUN' not in log
    assert b'panicked at' not in log or case in ('old-cpu-lib','old-gpu-lib')
embedded={}
for st in steps:
    for m in re.finditer(r"(?m)^cat <<'([A-Za-z0-9_]+)' > [^\n]*\.py\"\n(.*?)^\1$",st.get('run',''),re.S):
        embedded[m.group(1)]=m.group(2).encode()
assert len(embedded)==5
guard_files={'particle-guard.py':'PARTICLE_GUARD','renderer-guard.py':'TANGENT_GUARD','r37-guard.py':'R37_GUARD','r38-guard.py':'R38_GUARD','r39-particle-guard.py':'R39_GUARD'}
for f,tag in guard_files.items():assert files[f]==embedded[tag];ast.parse(files[f].decode())
assert files['r40-orthographic-guard.py']==git('show',source+':scripts/verify-r40-orthographic-transparency.py') and sha(files['r40-orthographic-guard.py'])=='bb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e'
cases=[('particle-guard.py','particle',None),('renderer-guard.py','tangent-cpu',False),('renderer-guard.py','tangent-gpu',True),('r37-guard.py','view-cpu',False),('r37-guard.py','view-gpu',True),('r38-guard.py','primary-cpu',False),('r38-guard.py','primary-gpu',True),('r39-particle-guard.py','low-opacity-cpu',False),('r39-particle-guard.py','low-opacity-gpu',True),('r40-orthographic-guard.py','ortho-cpu',False),('r40-orthographic-guard.py','ortho-gpu',True)]
replays={}
for guard,case,gpu in cases:
    ns={'__name__':'independent_offline_raw_replay'};exec(compile(files[guard],'<exact archived owner classifier>','exec'),ns)
    log=files[case+'.log'].decode()
    ans=ns['classify'](log,0)if gpu is None else ns['classify'](log,0,gpu)
    expect=files[case+'-classification.json']
    assert (json.dumps(ans,indent=2)+'\n').encode()==expect and ans['status']=='confirmed_no_gap',case
    replays[case]={'receiptSha256':sha(expect),'guardSha256':sha(files[guard]),'status':ans['status'],'exact':True}
wrapper=re.search(r"""python3 - "\$e" <<'PY'[^\n]*\n(.*?)\nPY\n""",step,re.S).group(1)
ast.parse(wrapper)
with tempfile.TemporaryDirectory(prefix='r41-final-native-replay-') as td:
    folder=pathlib.Path(td)
    for name,b in files.items():(folder/name).write_bytes(b)
    exact_checkout=folder/'exact-source-pins'
    for pin in pins:
        p2=exact_checkout/pin['path'];p2.parent.mkdir(parents=True,exist_ok=True);p2.write_bytes(git('show',source+':'+pin['path']))
    capture=io.StringIO();cwd=os.getcwd();argv=sys.argv
    try:
        os.chdir(exact_checkout);sys.argv=['<exact final wrapper replay>',str(folder)]
        with contextlib.redirect_stdout(capture):exec(compile(wrapper,'<exact final28 wrapper>','exec'),{'__name__':'__main__'})
    finally:os.chdir(cwd);sys.argv=argv
    assert (folder/'correction-receipt.json').read_bytes()==files['correction-receipt.json']
    assert (folder/'zoom-classification.json').read_bytes()==files['zoom-classification.json']
    assert capture.getvalue().encode()==files['guard.log']
receipt=json.loads(files['correction-receipt.json'])
assert receipt['tested_source']==source and receipt['source_tree']==tree and receipt['rc']==dict.fromkeys(commands,0)
marks=files['guard.log'].decode().splitlines()
assert len(marks)==19 and marks[-1]=='R41_FINAL_NAMED_GATES_GREEN'
# Independently compare prior semantic marker rows. Differences are explicitly 
# recorded; the exact same-backend guard above remains mandatory.
def marker_rows(data,prefix):
    return re.findall(r'('+prefix+r'[^\n]+)',data.decode())
prior_prefix=r'R(?:30_SPLAT_RAW_MASK|34_ORTHO_|35_PARTICLE_|36_TANGENT_|36_ZERO_HAND_|37_ORTHO_VIEW_|38_TANGENT_|39_PARTICLE_ALPHA_)'
r39=git('show',source+':docs/evidence/r39-final-native-particle-opacity-rendering/tria-r39-native-named-final.zip')
assert sha(r39)=='338035d6486e09cd41a49d8e39dc9ddf9087c6c6585f33e663a976017aa90253'
v39={}
with zipfile.ZipFile(io.BytesIO(r39)) as old:
    for case in commands[:24]:
        key=case+'.log';a=marker_rows(old.read(key),prior_prefix);b=marker_rows(files[key],prior_prefix)
        assert len(a)==len(b),case
        differences=[{'index':i,'before':x,'after':y}for i,(x,y)in enumerate(zip(a,b))if x!=y]
        v39[case]={'rows':len(a),'exact':len(a)-len(differences),'differences':differences}
assert sum(v['rows']for v in v39.values())==924
# Compare exact normalized V2 lossless raw source, and current four R40 lanes.
base=pathlib.PurePosixPath('docs/evidence/r40-native-render-assets-corrected-v2')
v2={}
for case,k,member,prefix in [
    ('ortho-cpu','cpu','renderer.log',r'R40_ORTHO_TRANSPARENCY_'),
    ('ortho-gpu','gpu','renderer.log',r'R40_ORTHO_TRANSPARENCY_'),
    ('dual-uv-gpu','gpu','dual-uv-gpu.log',r'R40_DUAL_UV_GPU'),
    ('temporal-native','gpu','temporal-native.log',r'temporal owner mask:'),
    ('shader-es300','gpu','shader-es300.log',r'(?:R38_TANGENT_INTERFACE|\[(?:WGSL OK|TIER1 ES300 OK)\])')
]:
    old=json.loads(git('show',source+':'+str(base/k/(member+'.raw.json'))));assert old['encoding']=='utf-8'
    a=marker_rows(old['text'].encode(),prefix);b=marker_rows(files[case+'.log'],prefix)
    assert len(a)==len(b)=={'ortho-cpu':23,'ortho-gpu':58,'dual-uv-gpu':28,'temporal-native':1,'shader-es300':26}[case]
    differences=[{'index':i,'before':x,'after':y}for i,(x,y)in enumerate(zip(a,b))if x!=y]
    v2[case]={'rows':len(a),'exact':len(a)-len(differences),'differences':differences}
assert sum(x['rows']for x in v2.values())==136
# Current final runtime controls versus exact prior R40 final original.
r40=git('show',source+':docs/evidence/r40-final-native-orthographic-transparency-dual-uv-temporal/tria-r40-native-named-final.zip')
assert sha(r40)=='54cff88e12e0d4f1b4a702286290005b63b826b6d70bd52c27ef87d5297fbf07'
with zipfile.ZipFile(io.BytesIO(r40)) as previous_archive:
    assert set(previous_archive.namelist())==set(names) and len(names)==95 and len(manifest)==94
environment=files['environment.txt'].decode()
assert environment.count('VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json')==1 and environment.count('VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json')==1
assert re.search(r'(?m)^[0-9a-f]{64}  /usr/share/vulkan/icd.d/lvp_icd.json$',environment)
assert 'mesa-vulkan-drivers:amd64' in environment and 'libgl1-mesa-dri:amd64' in environment
union_prefix=r'(?:R(?:30_SPLAT_RAW_MASK|34_ORTHO_|35_PARTICLE_|36_TANGENT_|36_ZERO_HAND_|37_ORTHO_VIEW_|38_TANGENT_|39_PARTICLE_ALPHA_|40_ORTHO_TRANSPARENCY_|40_DUAL_UV_GPU)|temporal owner mask:|\[(?:WGSL OK|TIER1 ES300 OK)\])'
prior40={}
with zipfile.ZipFile(io.BytesIO(r40)) as old:
    for case in commands:
        key=case+'.log';a=marker_rows(old.read(key),union_prefix);b=marker_rows(files[key],union_prefix)
        assert len(a)==len(b),case
        differences=[{'index':i,'before':x,'after':y}for i,(x,y)in enumerate(zip(a,b))if x!=y]
        prior40[case]={'rows':len(a),'exact':len(a)-len(differences),'differences':differences}
assert sum(v['rows']for v in prior40.values())==1059
# The R41 skin correction was already executed separately and explicitly
# source/receipt-bound by the current exact helper, not a new primary runtime here.
proof=receipt['r41_separate_corrected_source_proof']
for kind,witnesses,controls,adapters,exits in [('cpu',4,18,0,13),('gpu',12,54,3,15)]:
    v=proof[kind]
    assert (v['witnesses'],v['controls'],v['adapters'],v['actualExits'])==(witnesses,controls,adapters,exits)
    assert v['finalPrimaryRuntime'] is False and v['finalLibraryNamesExact'] is True and v['separateCorrectedRun']==51725360620
    assert v['actualSourceTested']=='2dc9797f6ab28bcfef9e469e6612320314151ccf'
current_shader=marker_rows(files['shader-es300.log'],r'(?:R38_TANGENT_INTERFACE|\[(?:WGSL OK|TIER1 ES300 OK)\])')
corrected=git('show',source+':docs/evidence/r41-skin-normal-native-corrected/tria-r41-render-gpu-corrected.zip')
assert sha(corrected)=='1177934bba23276540c9518e9dd5ff624b2cae346ad9433ffa9bb9c2fe7f18e7'
with zipfile.ZipFile(io.BytesIO(corrected)) as z:
    prior_shader=marker_rows(z.read('shader-es300.log'),r'(?:R38_TANGENT_INTERFACE|\[(?:WGSL OK|TIER1 ES300 OK)\])')
assert len(prior_shader)==len(current_shader)==26
shader_diff=[{'index':i,'before':a,'after':b}for i,(a,b)in enumerate(zip(prior_shader,current_shader))if a!=b]
assert proof['shader']['correctedR41RowsEqual']==26-len(shader_diff)
assert proof['shader']['priorR40RowsEqual']==21
assert receipt['old_cpu_lib']==[['101','0','0']] and receipt['old_gpu_lib']==[['46','0','16']]
result={'bytes':n,'sha256':provider_sha,'members':len(files),'manifestEntries':len(manifest),'manifestSha256':sha(files['SHA256SUMS']),'crcVerified':True,'helper':helper,'helperTree':htree,'source':source,'sourceTree':tree,'promotionParent':parent,'promotionTree':ptree,'pins':pins,'commands':commands,'allExitsZero':True,'ownerReplays':replays,'wrapperSha256':sha(wrapper.encode()),'wholeWrapperExact':True,'wrapperReceiptSha256':sha(files['correction-receipt.json']),'zoomReceiptSha256':sha(files['zoom-classification.json']),'wrapperMarkers':marks,'v2Comparison':receipt['r40_v2_comparison'],'priorR39Rows':v39,'v2RawComparison':v2,'priorR39ExactRows':sum(x['exact']for x in v39.values()),'v2ExactRows':sum(x['exact']for x in v2.values()),'environment':files['environment.txt'].decode(),'toolchain':files['toolchain.txt'].decode(),'rawLogSha256':{k:sha(files[k+'.log']) for k in commands},'archiveMembers':sorted(files),'priorR40RuntimeRows':prior40,'priorR40ExactRows':sum(v['exact']for v in prior40.values()),'separateR41CorrectedSourceProof':proof,'correctedShaderExactRows':26-len(shader_diff),'correctedShaderDifferences':shader_diff,'actualNewRendersThisAudit':0}
print(json.dumps(result,indent=2))

