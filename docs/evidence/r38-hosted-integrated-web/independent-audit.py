#!/usr/bin/env python3
"""Independent exact R38 fresh archive, actual test receipts and generated/nested npm audit."""
import hashlib,io,json,os,stat,re,sys,subprocess,tarfile,tempfile,zipfile
from pathlib import Path,PurePosixPath
a=Path(sys.argv[1]).resolve();repo=Path(sys.argv[2]).resolve();cfg=json.loads(Path(sys.argv[3]).read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
blob=lambda b:hashlib.sha1(('blob %d\0'%len(b)).encode()+b).hexdigest()
assert a.stat().st_size==cfg['bytes'] and sha(a.read_bytes())==cfg['sha256']
git=lambda *args:subprocess.check_output(['git','-C',str(repo),*args])
source=cfg['source'];assert git('rev-parse',source+'^{tree}').decode().strip()==cfg['sourceTree']
readsource=lambda n:git('show',source+':'+n)
def safe(n):
 p=PurePosixPath(n);return bool(p.parts)and p.as_posix()==n and not p.is_absolute()and '..'not in p.parts and '\\'not in n
def parse_manifest(b):
 rows=[(n.removeprefix('./'),h)for h,n in (l.split('  ',1)for l in b.decode().splitlines())]
 assert len(rows)==len(dict(rows))and all(safe(n)and re.fullmatch(r'[0-9a-f]{64}',h)for n,h in rows)
 return dict(rows)
def tap(log,want):
 assert re.findall(r'(?m)^# tests (\d+)\s*$',log)==[str(want)] and re.findall(r'(?m)^# pass (\d+)\s*$',log)==[str(want)]
 for key in ('fail','cancelled','skipped','todo'):assert re.findall(r'(?m)^# '+key+r' (\d+)\s*$',log)==['0'],key
 assert not re.search(r'(?m)^not ok ',log)
 return want
with zipfile.ZipFile(a)as z:
 names=z.namelist();assert len(names)==len(set(names))==len({n.casefold() for n in names})and z.testzip()is None
 assert all(safe(n)and not z.getinfo(n).is_dir()and stat.S_IFMT(z.getinfo(n).external_attr>>16)in(0,stat.S_IFREG)for n in names)
 m=parse_manifest(z.read('SHA256SUMS'));assert set(m)==set(names)-{'SHA256SUMS'} and all(sha(z.read(n))==h for n,h in m.items())
 read=z.read;e=lambda name:read('evidence/'+name);j=lambda name:json.loads(e(name));t=lambda name:e(name).decode()
 assert read('source-commit.txt').decode().strip()==source
 assert t('source.txt').splitlines()[:4]==[cfg['helper'],cfg['helperTree'],source,cfg['sourceTree']]
 assert t('helper-paths.txt').splitlines()==['.github/workflows/ci.yml',cfg['workflow']]
 pins=parse_manifest(e('joined-source-pins.sha256'))
 changed=git('diff','--name-only',cfg['previousFinal'],source).decode().splitlines()
 assert set(pins)==set(changed)==set(t('joined-source-paths.txt').splitlines()) and all(sha(readsource(n))==h for n,h in pins.items())
 assert all(sha(readsource(n))==h for n,h in parse_manifest(e('source-sha256.txt')).items())
 inputs=j('web-inputs-before.json');assert inputs['expected_input_count']==208 and inputs['inherited_binding_sha256']==cfg['oldInput']
 for kind,actual in [('web',inputs['source_snapshot']),('studio',inputs['studio_inputs']),('crates',inputs['crate_inputs'])]:
  want=cfg['closures'][kind];assert (len(actual['files'])if isinstance(actual['files'],dict)else actual['files'])==want['count']and actual['sha256']==want['sha256']
 assert t('inherited-binding-rejection.exit').strip()=='1'and 'web build inputs changed;'in t('inherited-binding-rejection.log')
 b=json.loads(read('wasm/BUILD_BINDING.json'));bf=b['inputs']['files'];assert b['mode']=='fresh_build'and len(bf)==208 and b['inputs']['sha256']==cfg['closures']['web']['sha256']==sha(json.dumps(bf,sort_keys=True,separators=(',',':')).encode())
 assert all(sha(readsource(n))==h for n,h in bf.items())
 assert len(b['outputs'])==11 and all(sha(read(p.removeprefix('packages/tria-web/')))==h for p,h in b['outputs'].items())
 inputsReceipt=j('web-binding-inventory.json');assert inputsReceipt['mode']=='fresh_build' and inputsReceipt['inputs']==208 and inputsReceipt['outputs']==11 and inputsReceipt['verified_all_input_output_sha256']and inputsReceipt['verified_exact_source']==source
 generated=[]
 for n in sorted(n for n in names if not n.startswith(('evidence/','npm/'))and n not in ('SHA256SUMS','source-commit.txt')):
  f='packages/tria-web/'+n;data=read(n);old=readsource(f);generated.append({'member':n,'path':f,'oldBlob':blob(old),'gitBlob':blob(data),'bytes':len(data),'sha256':sha(data),'changed':data!=old})
 assert len(generated)==13 and {r['path']for r in generated if r['changed']}==set(inputsReceipt['changed_generated_paths'])
 npm=read('npm/tria-rs-web-1.0.0.tgz');rawReport=read('npm/web-package-report.json');report=json.loads(rawReport)
 assert report['name']=='@tria-rs/web'and report['version']=='1.0.0'and report['archiveSha256']==sha(npm)and report['archiveBytes']==len(npm)
 expected={r['path']:(r['bytes'],r['sha256'])for r in report['files']};assert len(expected)==len(report['files'])==65
 with tarfile.open(fileobj=io.BytesIO(npm),mode='r:gz')as tr:
  rows={}
  for f in tr.getmembers():
   assert f.isfile()and safe(f.name)and f.name.startswith('package/')
   n=f.name.removeprefix('package/');assert n not in rows
   data=tr.extractfile(f).read();rows[n]=(len(data),sha(data))
   if n.startswith('wasm/')or n in ('THIRD_PARTY.txt','LICENSE-APACHE','LICENSE-MIT'):assert data==read(n)
   if n.startswith('src/')or n in ('package.json','README.md'):assert data==readsource('packages/tria-web/'+n)
  assert rows==expected and sum(v[0]for v in rows.values())==report['unpackedBytes']
  pkg=json.loads(tr.extractfile('package/package.json').read())
  assert pkg['exports']['.']['import']=='./dist/index.js' and pkg['exports']['./gpu']['import']=='./dist/gpu.js' and pkg['exports']['./wasm']['import']=='./wasm/tria_wasm.js' and pkg['exports']['./wasm/*']=='./wasm/*'
 assert j('installed-transport-inventory.json')['regularMembersVerified']==65 and j('installed-r38-post-inventory.json')['sameAllBytesAfterAll84NodeCasesAndSixTypeCompilerCases'] is True
 assert j('installed-r38-post-inventory.json')['archiveSha256']==sha(npm)
 sourceSdk=tap(t('sdk.log'),350);pure=tap(t('pure-lifecycle.log'),15)
 count={'installed-transport.log':14,'installed-r32-disposed.log':2,'installed-r32-glb.log':7,'installed-r32-glb-abi.log':2,'installed-r33-texture.log':14,'installed-r34-canvas.log':2,'installed-r34-orbit.log':2,'installed-r35-gl2-late.log':3,'installed-r35-nearest.log':3,'installed-r36-css.log':2,'installed-r36-gpu.log':2,'installed-r37-sun-shadow.log':10,'installed-r37-animation.log':7,'installed-r38-legacy-owner.log':8,'installed-r38-default-material.log':4,'installed-r38-reentrant-loss-resize.log':2}
 installed=sum(tap(t(name),want)for name,want in count.items());assert installed==84
 for n,c in [('legacy-owner',8),('default-material',4),('reentrant-loss-resize',2)]:
  for prefix in ('focused-r38-','installed-r38-'):
   assert t(prefix+n+'.exit').strip()=='0';tap(t(prefix+n+'.log'),c)
 p=j('installed-r38-adaptation.json');assert p['archiveSha256']==sha(npm) and p['installedMembers']==65
 assert len(p['tests'])==3
 for pin,actual in zip(cfg['sdkPins'],p['tests'],strict=True):
  assert all(actual[k]==v for k,v in pin.items()),pin['name']
  old=readsource(pin['path']);assert len(old)==pin['sourceBytes']and sha(old)==pin['sourceSha256']
  new=old
  for x,y in pin['pairs']:
   x,y=x.encode(),y.encode();assert new.count(x)==1 and y not in new;new=new.replace(x,y)
  assert sha(new)==pin['adaptedSha256']and len(new)==pin['adaptedBytes']and e(actual['adapted'])==new
  rev=new
  for x,y in reversed(pin['pairs']):
   x,y=x.encode(),y.encode();assert rev.count(y)==1 and x not in rev;rev=rev.replace(y,x)
  assert rev==old and [i+1 for i,(x,y)in enumerate(zip(old.splitlines(),new.splitlines(),strict=True))if x!=y]==pin['changedLines']
 guard_scope={'__name__':'audit_only'};guard_code=readsource('scripts/verify-r38-legacy-texture-owner.py');assert sha(guard_code)=='e143ca79980576ab0ba915ac108fad5f5d22aee359737fa6128677bcc96665ca';exec(compile(guard_code,'exact-owner-guard','exec'),guard_scope)
 asset_scope={'__name__':'audit_only'};asset_guard=readsource('docs/evidence/r38-joint-web-baselines/asset-material-guard.py');assert sha(asset_guard)=='b39da4619e2ac2048e25a681dc86b9da80266bb1a628f47aa6d9c14143023b2f';exec(compile(asset_guard,'exact-asset-guard','exec'),asset_scope)
 guardReports={}
 for prefix,receipt in [('focused-r38-','focused-r38-guard-receipt.json'),('installed-r38-','installed-r38-corrected-classification.json')]:
  owner=guard_scope['classify'](t(prefix+'legacy-owner.log'),0)
  assert owner['classification']=='no_gap_observed'and owner['classificationVerified'] and owner['targetPass'] and owner['actualTargetTests']==6
  ownerExpected={'schema':1,'classification':'inconclusive','classificationVerified':False,'targetPass':False,**owner,'logSha256':sha(e(prefix+'legacy-owner.log'))}
  assert j(prefix+'legacy-owner-receipt.json')==ownerExpected
  asset=asset_scope['classify_raw'](t(prefix+'default-material.log'),0);assert asset['status']=='observed_no_gap'and all(row['actual']==row['reference']==[1,1]for row in asset['witness'])
  observed=j(receipt);assert observed['owner']==ownerExpected and observed['asset']==json.loads(json.dumps(asset))
  guardReports[prefix]={'owner':owner['classification'],'raw':asset['status']}
 fac=j('r35-facade-inventory.json');assert len(fac['noAssetsFixtures'])==4 and fac['hostRawNearest']['passed']==1
 for profile,want in [('minimal',205),('default',214)]:
  r=fac['profiles'][profile];assert r['passed']==want and len(r['suitePassCounts'])==34 and sum(r['suiteIgnoredCounts'])==1 and r['namedPasses']==35 and r['strictClippyExit']==0
  assert r['r38ImplicitMaterialGuard']['status']=='observed_no_gap' and len(r['r38ImplicitMaterialGuard']['rows'])==8
 assets=j('r36-assets-feature-inventory.json')
 assert sorted(v['passed']for v in assets['profiles'].values())==[97,103,112] and all(v['namedPasses']==19 for v in assets['profiles'].values())
 extras=j('r36-raw-mesh-extras-seam.json');assert extras['baseAbsence'] and len(extras['positiveRows'])==16 and len(extras['rejectedWithoutResolveOrSceneChange'])==3 and all(x['center']==[255,0,0,255] and x['vertices']==x['indices']==3 and x['pick']for x in extras['positiveRows'])
 st=j('staging.json');assert st['staged_crate_inventories_passed']==19 and st['shared_destinations']==13 and st['exactSharedOccurrenceReceipt'] is True and st['sharedOccurrences']==26
 types=j('installed-r35-offscreen-types-receipt.json');assert types['compiler']=='6.0.2' and types['positiveCases']==4 and types['negativeCases']==2 and types['publicResolutionRows']==12 and len(types['cases'])==6
 assert 'Packed strict declarations passed: Bundler'in t('npm.log')and 'Packed strict declarations passed: NodeNext'in t('npm.log')
 assert j('python-counts.json')['suites']['package_inventory']==14
 with tempfile.TemporaryDirectory()as tmp:
  files=[]
  for name in ('tria_wasm_bg.wasm','tria_wasm_gpu_bg.wasm'):
   file=Path(tmp)/name;file.write_bytes(read('wasm/'+name));files.append(str(file))
  js='const fs=require("node:fs");for(const p of process.argv.slice(1)){const m=new WebAssembly.Module(fs.readFileSync(p));console.log(JSON.stringify(WebAssembly.Module.exports(m)))}'
  exports=[json.loads(l)for l in subprocess.check_output(['node','-e',js,*files],text=True).splitlines()]
  wasm={}
  for kind,data,rows in [('cpu',read('wasm/tria_wasm_bg.wasm'),exports[0]),('gpu',read('wasm/tria_wasm_gpu_bg.wasm'),exports[1])]:
   nameset={r['name']for r in rows};assert len(nameset)==len(rows)
   rid=('triaengine_gltf_dependency_names','triaengine_glb_dependency_names','triaengine_load_glb_with')
   assert all((n in nameset)==(kind=='gpu')for n in rid)
   wasm[kind]={'bytes':len(data),'sha256':sha(data),'exports':len(rows)}
 out={'artifact':sha(a.read_bytes()),'members':len(names),'manifestRows':len(m),'manifestSha256':sha(read('SHA256SUMS')),'bindingSha256':sha(read('wasm/BUILD_BINDING.json')),'stampSha256':sha(read('wasm/SOURCES.sha256')),'wasm':wasm,'npm':{'sha256':sha(npm),'bytes':len(npm),'unpacked':report['unpackedBytes'],'files':65,'reportSha256':sha(rawReport)},'sourceSdkTests':sourceSdk,'installedTests':installed,'rawMeshExtrasRows':16,'publicTypeCases':6,'publicResolutionRows':12,'facade':{'minimal':205,'default':214,'ignoredEach':1,'namedEach':35,'noAssetsFixtures':4,'hostRawNearest':1},'guardReports':guardReports,'generatedOutputs':generated,'allExact':True}
 print(json.dumps(out,indent=2))
