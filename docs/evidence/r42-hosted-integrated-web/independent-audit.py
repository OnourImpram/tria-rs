#!/usr/bin/env python3
"""Independent exact R42 fresh archive, actual test receipts and generated/nested npm audit."""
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
 tp=[]
 for line in t('joined-source-tree-pins.tsv').splitlines():
  mode,githash,digest,nbytes,path=line.split('\t');data=readsource(path);assert mode=='100644' and blob(data)==githash and sha(data)==digest and len(data)==int(nbytes);assert git('ls-tree',source,'--',path).decode().strip()==f'{mode} blob {githash}\t{path}';tp.append(path)
 assert len(tp)==len(set(tp))==131 and set(tp)==set(pins)
 assert all(sha(readsource(n))==h for n,h in parse_manifest(e('source-sha256.txt')).items())
 inputs=j('web-inputs-before.json');assert inputs['expected_input_count']==209 and inputs['inherited_binding_sha256']==cfg['oldInput']
 for kind,actual in [('web',inputs['source_snapshot']),('studio',inputs['studio_inputs']),('crates',inputs['crate_inputs'])]:
  want=cfg['closures'][kind];assert (len(actual['files'])if isinstance(actual['files'],dict)else actual['files'])==want['count']and actual['sha256']==want['sha256']
 assert t('inherited-binding-rejection.exit').strip()=='1'and 'web build inputs changed;'in t('inherited-binding-rejection.log')
 b=json.loads(read('wasm/BUILD_BINDING.json'));bf=b['inputs']['files'];assert b['mode']=='fresh_build'and len(bf)==209 and b['inputs']['sha256']==cfg['closures']['web']['sha256']==sha(json.dumps(bf,sort_keys=True,separators=(',',':')).encode())
 assert all(sha(readsource(n))==h for n,h in bf.items())
 assert len(b['outputs'])==11 and all(sha(read(p.removeprefix('packages/tria-web/')))==h for p,h in b['outputs'].items())
 inputsReceipt=j('web-binding-inventory.json');assert inputsReceipt['mode']=='fresh_build' and inputsReceipt['inputs']==209 and inputsReceipt['outputs']==11 and inputsReceipt['verified_all_input_output_sha256']and inputsReceipt['verified_exact_source']==source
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
 p39=j('installed-r39-post-inventory.json')
 assert p39['archiveSha256']==sha(npm)and p39['installedMembers']==65 and p39['sameAllBytesAfterAll88NodeCasesAndSixTypeCompilerCases'] is True and p39['sourceAndInstalledR39WitnessesExact'] is True
 priorRaw=readsource('docs/evidence/r41-hosted-integrated-web/web-package-report.json')
 assert sha(priorRaw)=='c73738c23a81acae8880173042124b7ed87efc46c322561878939dfc312789f2'
 prior=json.loads(priorRaw)
 before={f['path']:(f['bytes'],f['sha256'])for f in prior['files']if f['path'].startswith('dist/')}
 after={n:v for n,v in expected.items()if n.startswith('dist/')}
 assert len(before)==len(after)==30 and set(before)==set(after)
 tsdelta=sorted(n for n in before if before[n]!=after[n]);assert tsdelta==['dist/models.js','dist/models.js.map']
 assert after['dist/asset-transport.js']==(17042,'81148d9f68b58537eddd5ea48dab4292afc1def0231e630278efe097c5507c45')
 assert j('npm-inventory.json')['actualTsDistOutputs']=={k:list(after[k]) for k in tsdelta}
 assert j('npm-inventory.json')['exactTsDistChangedMembers']==tsdelta
 sourceSdk=tap(t('sdk.log'),364);pure=tap(t('pure-lifecycle.log'),15)
 count={'installed-transport.log':14,'installed-r32-disposed.log':2,'installed-r32-glb.log':7,'installed-r32-glb-abi.log':2,'installed-r33-texture.log':14,'installed-r34-canvas.log':2,'installed-r34-orbit.log':2,'installed-r35-gl2-late.log':3,'installed-r35-nearest.log':3,'installed-r36-css.log':2,'installed-r36-gpu.log':2,'installed-r37-sun-shadow.log':10,'installed-r37-animation.log':7,'installed-r38-legacy-owner.log':8,'installed-r38-default-material.log':4,'installed-r38-reentrant-loss-resize.log':2,'installed-r39-resolver-buffer.log':4,'installed-r41-geometry-edges.log':4,'installed-r42-model-url-options.log':6}
 installed=sum(tap(t(name),want)for name,want in count.items());assert installed==98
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
 p39=j('installed-r39-adaptation.json');assert p39['archiveSha256']==sha(npm) and p39['installedMembers']==65
 pin=cfg['sdkPinR39'];actual=p39['test'];assert all(actual[k]==v for k,v in pin.items())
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
 p41=j('installed-r41-post-inventory.json');assert p41['archiveSha256']==sha(npm) and p41['installedMembers']==65 and p41['sameAllBytesAfterAll92NodeCasesAndTwelveNamedTypeCompilerCases'] is True and p41['sourceAndInstalledR41WitnessesExact'] is True
 assert p41['newR41NodeCases']==4 and p41['newR41NamedTypeCases']==6 and p41['newR41PublicDeclarationResolutionRows']==12
 for prefix in ('focused-r41-','installed-r41-'):
  assert t(prefix+'geometry-edges.exit').strip()=='0';tap(t(prefix+'geometry-edges.log'),4)
  rec=j(prefix+'geometry-edges-receipt.json');assert rec['classificationVerified'] is True and (rec['classification'],rec['targetPass'],rec['originalExit'])==('no_gap_observed',True,0) and (rec['actualPositiveTests'],rec['actualTargetTests'],rec['fullRgbaBuffers'])==(2,2,14)
 assert j('focused-r41-geometry-edges-receipt.json')['witnesses']==j('installed-r41-geometry-edges-receipt.json')['witnesses']
 r41types=j('installed-r41-geometry-edges-types-receipt.json');assert r41types['classificationVerified'] is True and r41types['targetPass'] and r41types['compiler']=='Version 6.0.2' and [r['exit']for r in r41types['cases']]==[0,0,2,0,0,2] and sum(len(r['resolutions'])for r in r41types['cases'])==12
 assert t('installed-r41-geometry-edges-types.exit').strip()=='0'
 for prefix in ('focused-r42-','installed-r42-'):
  assert t(prefix+'model-url-options.exit').strip()=='0';tap(t(prefix+'model-url-options.log'),6)
  r=j(prefix+'model-url-options-receipt.json')
  assert r['classificationVerified'] and (r['classification'],r['targetPass'],r['originalExit'])==('no_gap_observed',True,0) and (r['positiveTests'],r['targetTests'],r['fullRgbaBuffers'],r['fullSceneDocuments'])==(2,4,26,26)
 assert j('focused-r42-model-url-options-receipt.json')['witnesses']==j('installed-r42-model-url-options-receipt.json')['witnesses']
 p42=j('installed-r42-post-inventory.json')
 assert p42['installedMembers']==65 and p42['sameAllBytesAfterAll98NodeCasesAndTwelveNamedTypeCompilerCases'] and p42['newR42NodeCases']==6 and p42['sourceAndInstalledR42WitnessesExact']
 guardReports={}
 for prefix,receipt in [('focused-r38-','focused-r38-guard-receipt.json'),('installed-r38-','installed-r38-corrected-classification.json')]:
  owner=guard_scope['classify'](t(prefix+'legacy-owner.log'),0)
  assert owner['classification']=='no_gap_observed'and owner['classificationVerified'] and owner['targetPass'] and owner['actualTargetTests']==6
  ownerExpected={'schema':1,'classification':'inconclusive','classificationVerified':False,'targetPass':False,**owner,'logSha256':sha(e(prefix+'legacy-owner.log'))}
  assert j(prefix+'legacy-owner-receipt.json')==ownerExpected
  asset=asset_scope['classify_raw'](t(prefix+'default-material.log'),0);assert asset['status']=='observed_no_gap'and all(row['actual']==row['reference']==[1,1]for row in asset['witness'])
  observed=j(receipt);assert observed['owner']==ownerExpected and observed['asset']==json.loads(json.dumps(asset))
  guardReports[prefix]={'owner':owner['classification'],'raw':asset['status']}
 own39={'__name__':'audit_only'};code39=readsource('scripts/verify-r39-custom-resolver-buffer-ownership.py');assert sha(code39)=='d6949987e464a1a673d180946d33329c6dbfa2186894a4ed397393f95cca009a';exec(compile(code39,'exact-r39-resolver-guard','exec'),own39)
 witness_sets=[]
 for prefix in ('focused-r39-','installed-r39-'):
  raw=e(prefix+'resolver-buffer.log');assert t(prefix+'resolver-buffer.exit').strip()=='0';tap(raw.decode(),4)
  rec=own39['classify'](raw.decode(),0);assert rec['classificationVerified']and rec['targetPass']and rec['classification']=='no_gap_observed'and rec['actualPositiveTests']==3 and rec['actualTargetTests']==1 and rec['returnedBytesTotal']==72
  expectRec={'schema':1,'classification':'inconclusive','classificationVerified':False,'targetPass':False,**rec,'logSha256':sha(raw)}
  assert j(prefix+'resolver-buffer-receipt.json')==expectRec
  w=rec['witnesses'];assert [x['case']for x in w]==['independent','scratch','disjoint','budget']
  for v in (w[0]['value'],w[1]['reference'],w[1]['target'],w[2]['reference'],w[2]['target']):
   assert v['raw']=={'hashes':rec['fixtureHashes'],'lengths':[36,36],'offsets':[0,0],'sameBacking':False}
  assert w[0]['value']['observed']['rgba']=='2907c675e42b76f8b7c3ee0898ecb6a4e00909aac3000ed71be1b375cd5f1fe6'
  assert w[0]['value']['observed']['scene']=='75112384971908f00ad50390f9bb8aaeea0145045b5377abcd8a777b64c76374'
  assert w[0]['value']['observed']['nonblank']==256
  assert w[3]['rawAttempts']==0 and w[3]['center']==[0,0] and w[3]['before']['frame']==1 and w[3]['after']['frame']==2
  for state in ('before','after'):
   assert w[3][state]['rgba']=='b86cdfc6dbfa3b9344ccf675a8ba0f075db192d2a9eea9647268b1d779d38700'
   assert w[3][state]['scene']=='0d807d457d7edd1c285cdcef76286b03bb9371d3e5aa96fc7d9218af478b0653' and w[3][state]['nonblank']==80
  witness_sets.append(w);guardReports[prefix]={'resolverOwnership':rec['classification'],'exactOwnedSpans':True}
 assert witness_sets[0]==witness_sets[1]
 fac=j('r35-facade-inventory.json');assert len(fac['noAssetsFixtures'])==7 and fac['hostRawNearest']=={'passed':1,'filtered':71,'strictClippyExit':0} and fac['hostRawSecondaryUv']=={'passed':1,'filtered':71} and fac['hostRawGeometryEdges']=={'passed':2,'filtered':70,'strictClippyExit':0}
 obj_scope={'__name__':'audit_only'};obj_code=e('r39-obj-smoothing-guard.py');assert sha(obj_code)=='063ba24557d53f0ab1abd55f16c23c2b87b500ffaec584aeaaa26027c83603bc';exec(compile(obj_code,'exact-r39-obj-guard','exec'),obj_scope)
 for profile,want in [('minimal',230),('default',239)]:
  r=fac['profiles'][profile];assert r['passed']==want and len(r['suitePassCounts'])==37 and sum(r['suiteIgnoredCounts'])==1 and r['namedPasses']==60 and r['strictClippyExit']==0
  assert r['r38ImplicitMaterialGuard']['status']=='observed_no_gap' and len(r['r38ImplicitMaterialGuard']['rows'])==8
  raw=t('r34-facade-suite-'+profile+'.log')
  begin=re.search(r'(?m)^\s*Running tests/r39_obj_smoothing_material_seam\.rs \([^\n]+\)\s*$',raw);assert begin
  end=re.search(r'(?m)^test result: ok\. 10 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;[^\n]*$',raw[begin.start():]);assert end
  rr=obj_scope['classify_native'](raw[begin.start():begin.start()+end.end()]+'\n',0)
  assert rr['status']=='observed_no_gap' and len(rr['rows'])==10 and json.loads(json.dumps(rr))==r['r39ObjSmoothingGuard']
  assert r['r39UnequalAreaSupplemental']=='r39_obj_unequal_area_nonadjacent_smoothing_groups'
  assert len(re.findall(r'(?m)^test r39_obj_unequal_area_nonadjacent_smoothing_groups \.\.\. ok\s*$',raw))==1
  dual_scope={'__name__':'audit_only'};dual_code=readsource('docs/evidence/r40-native-render-assets-baselines/assets/asset-guard.py');assert sha(dual_code)=='ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972';exec(compile(dual_code,'exact-r40-dual-uv-guard','exec'),dual_scope)
  dual_begin=re.search(r'(?m)^\s*Running tests/r40_gltf_dual_uv_slots\.rs \([^\n]+\)\s*$',raw);assert dual_begin
  dual_end=re.search(r'(?m)^test result: ok\. 14 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;[^\n]*$',raw[dual_begin.start():]);assert dual_end
  dual=dual_scope['classify_native'](raw[dual_begin.start():dual_begin.start()+dual_end.end()]+'\n',0)
  assert dual['status']=='observed_no_gap' and len(dual['rows'])==14 and json.loads(json.dumps(dual))==r['r40DualUvGuard']
 assets=j('r36-assets-feature-inventory.json')
 assert sorted(v['passed']for v in assets['profiles'].values())==[97,103,112] and all(v['namedPasses']==19 for v in assets['profiles'].values())
 extras=j('r36-raw-mesh-extras-seam.json');assert extras['baseAbsence'] and len(extras['positiveRows'])==16 and len(extras['rejectedWithoutResolveOrSceneChange'])==3 and all(x['center']==[255,0,0,255] and x['vertices']==x['indices']==3 and x['pick']for x in extras['positiveRows'])
 st=j('staging.json');assert st['staged_crate_inventories_passed']==19 and st['shared_destinations']==13 and st['exactSharedOccurrenceReceipt'] is True and st['sharedOccurrences']==26 and st['exactOrdinaryAndRewrittenStageRows']==395 and st['expectedGeneratedMemberRows']==75 and st['rewrittenConsumerFiles']==14
 types=j('installed-r35-offscreen-types-receipt.json');assert types['compiler']=='6.0.2' and types['positiveCases']==4 and types['negativeCases']==2 and types['publicResolutionRows']==12 and len(types['cases'])==6
 assert 'Packed strict declarations passed: Bundler'in t('npm.log')and 'Packed strict declarations passed: NodeNext'in t('npm.log')
 assert j('python-counts.json')['suites']=={'release_quality':24,'package_inventory':22,'web_sources':9,'dependency_inventory':6,'native_readback_evidence':4,'offline_gate':1,'npm_package_inventory':4} and j('python-counts.json')['total']==70
 assert all(t('test-'+n+'.exit').strip()=='0' for n in j('python-counts.json')['suites'])
 assert 'ColdCargoControl' in t('test-offline_gate.log') and 'test_five_real_workspaces_and_missing_standalone_vendor_dependency' in t('test-offline_gate.log')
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
   assert len(rows)==(137 if kind=='cpu' else 166) and 'triaengine_geometry_edges' in nameset
   wasm[kind]={'bytes':len(data),'sha256':sha(data),'exports':len(rows)}
  assert set(wasm)=={'cpu','gpu'}
 out={'artifact':sha(a.read_bytes()),'members':len(names),'manifestRows':len(m),'manifestSha256':sha(read('SHA256SUMS')),'bindingSha256':sha(read('wasm/BUILD_BINDING.json')),'stampSha256':sha(read('wasm/SOURCES.sha256')),'wasm':wasm,'npm':{'sha256':sha(npm),'bytes':len(npm),'unpacked':report['unpackedBytes'],'files':65,'reportSha256':sha(rawReport)},'sourceSdkTests':sourceSdk,'installedTests':installed,'rawMeshExtrasRows':16,'publicTypeCases':12,'publicResolutionRows':24,'facade':{'minimal':230,'default':239,'ignoredEach':1,'namedEach':60,'noAssetsFixtures':7,'hostRawNearest':1,'hostRawSecondaryUv':1,'hostRawGeometryEdges':2},'exactTsDistChangedMembers':tsdelta,'exactOrdinaryAndRewrittenStageRows':393,'expectedGeneratedMemberRows':75,'guardReports':guardReports,'generatedOutputs':generated,'allExact':True}
 print(json.dumps(out,indent=2))
