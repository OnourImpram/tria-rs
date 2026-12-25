#!/usr/bin/env python3
"""Independent archive replay: R40 exact final28. No compilation/render reruns."""
import ast, collections, contextlib, hashlib, io, json, os, pathlib, re, stat, subprocess, sys, tempfile, zipfile
import yaml
P=pathlib.Path.cwd();repo=P/'tria-r40-source-integrated';E=P/'tria-evidence'
p=pathlib.Path(sys.argv[1]);n=int(sys.argv[2]);provider_sha=sys.argv[3]
source='f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9';tree='aebc9276aad0ab4cf0e75bda904a1238936015f0';parent='e64ab0592e6b49aa00ae48e16ab2e315c30fbbb8';ptree='909c840b00c7a1ebca2322c3c8d339deb8bf8172';helper='723e0fb67c3507f14d8af20e12cf408cb2f3d6c4';htree='893f4bf71ecce36bfd93ca63cbda7b3c1c084293'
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
assert files['helper-paths.txt'].decode().splitlines()==['.github/workflows/ci.yml','.github/workflows/r40-native-named-final.yml']
workflow=(E/'r40-final-native-named-exact.yml').read_bytes();assert sha(workflow)=='3c18fd9a877d73bacc1a88668fd2b47527092c50790c420191f591f86a4bee22'
assert hashlib.sha1(b'blob '+str(len(workflow)).encode()+b'\0'+workflow).hexdigest()=='6fd0ca10d9db00286dcadd792949d2128e5d92da'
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
assert len(pins)==50 and len({p['path']for p in pins})==50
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
with tempfile.TemporaryDirectory(prefix='r40-final-native-replay-') as td:
    folder=pathlib.Path(td)
    for name,b in files.items():(folder/name).write_bytes(b)
    capture=io.StringIO();cwd=os.getcwd();argv=sys.argv
    try:
        os.chdir(repo);sys.argv=['<exact final wrapper replay>',str(folder)]
        with contextlib.redirect_stdout(capture):exec(compile(wrapper,'<exact final28 wrapper>','exec'),{'__name__':'__main__'})
    finally:os.chdir(cwd);sys.argv=argv
    assert (folder/'correction-receipt.json').read_bytes()==files['correction-receipt.json']
    assert (folder/'zoom-classification.json').read_bytes()==files['zoom-classification.json']
    assert capture.getvalue().encode()==files['guard.log']
receipt=json.loads(files['correction-receipt.json'])
assert receipt['tested_source']==source and receipt['source_tree']==tree and receipt['rc']==dict.fromkeys(commands,0)
marks=files['guard.log'].decode().splitlines()
assert len(marks)==18 and marks[-1]=='R40_FINAL_NAMED_GATES_GREEN'
# Independently compare prior semantic marker rows. Differences are explicitly 
# recorded; the exact same-backend guard above remains mandatory.
def marker_rows(data,prefix):
    return re.findall(r'('+prefix+r'[^\n]+)',data.decode())
prior_prefix=r'R(?:30_SPLAT_RAW_MASK|34_ORTHO_|35_PARTICLE_|36_TANGENT_|36_ZERO_HAND_|37_ORTHO_VIEW_|38_TANGENT_|39_PARTICLE_ALPHA_)'
r39=repo/'docs/evidence/r39-final-native-particle-opacity-rendering/tria-r39-native-named-final.zip'
assert sha(r39.read_bytes())=='338035d6486e09cd41a49d8e39dc9ddf9087c6c6585f33e663a976017aa90253'
v39={}
with zipfile.ZipFile(r39) as old:
    for case in commands[:24]:
        key=case+'.log';a=marker_rows(old.read(key),prior_prefix);b=marker_rows(files[key],prior_prefix)
        assert len(a)==len(b),case
        differences=[{'index':i,'before':x,'after':y}for i,(x,y)in enumerate(zip(a,b))if x!=y]
        v39[case]={'rows':len(a),'exact':len(a)-len(differences),'differences':differences}
assert sum(v['rows']for v in v39.values())==924
# Compare exact normalized V2 lossless raw source, and current four R40 lanes.
base=repo/'docs/evidence/r40-native-render-assets-corrected-v2'
v2={}
for case,k,member,prefix in [
    ('ortho-cpu','cpu','renderer.log',r'R40_ORTHO_TRANSPARENCY_'),
    ('ortho-gpu','gpu','renderer.log',r'R40_ORTHO_TRANSPARENCY_'),
    ('dual-uv-gpu','gpu','dual-uv-gpu.log',r'R40_DUAL_UV_GPU'),
    ('temporal-native','gpu','temporal-native.log',r'temporal owner mask:'),
    ('shader-es300','gpu','shader-es300.log',r'(?:R38_TANGENT_INTERFACE|\[(?:WGSL OK|TIER1 ES300 OK)\])')
]:
    old=json.loads((base/k/(member+'.raw.json')).read_text());assert old['encoding']=='utf-8'
    a=marker_rows(old['text'].encode(),prefix);b=marker_rows(files[case+'.log'],prefix)
    assert len(a)==len(b)=={'ortho-cpu':23,'ortho-gpu':58,'dual-uv-gpu':28,'temporal-native':1,'shader-es300':26}[case]
    differences=[{'index':i,'before':x,'after':y}for i,(x,y)in enumerate(zip(a,b))if x!=y]
    v2[case]={'rows':len(a),'exact':len(a)-len(differences),'differences':differences}
assert sum(x['rows']for x in v2.values())==136
result={'bytes':n,'sha256':provider_sha,'members':len(files),'manifestEntries':len(manifest),'manifestSha256':sha(files['SHA256SUMS']),'crcVerified':True,'helper':helper,'helperTree':htree,'source':source,'sourceTree':tree,'promotionParent':parent,'promotionTree':ptree,'pins':pins,'commands':commands,'allExitsZero':True,'ownerReplays':replays,'wrapperSha256':sha(wrapper.encode()),'wholeWrapperExact':True,'wrapperReceiptSha256':sha(files['correction-receipt.json']),'zoomReceiptSha256':sha(files['zoom-classification.json']),'wrapperMarkers':marks,'v2Comparison':receipt['r40_v2_comparison'],'priorR39Rows':v39,'v2RawComparison':v2,'priorR39ExactRows':sum(x['exact']for x in v39.values()),'v2ExactRows':sum(x['exact']for x in v2.values()),'environment':files['environment.txt'].decode(),'toolchain':files['toolchain.txt'].decode(),'rawLogSha256':{k:sha(files[k+'.log']) for k in commands},'archiveMembers':sorted(files)}
print(json.dumps(result,indent=2))

