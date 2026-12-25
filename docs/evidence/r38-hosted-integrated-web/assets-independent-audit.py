import zipfile,hashlib,json,re,subprocess,tarfile,io
from pathlib import Path
p=Path('tria-evidence/r38-fresh-web-release-audit.zip')
blob=p.read_bytes(); sha=lambda b:hashlib.sha256(b).hexdigest()
assert (len(blob),sha(blob))==(4948876,'9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717')
ref='d55de736fbfe953dd08545937e8ac6243c4eaf86';helper='79d73e9170681838342026eaca3f111929c739b1'
def git(*a):return subprocess.check_output(['git','-C','tria-r38-source-integrated',*a])
def src(n):return git('show',ref+':'+n)
guard_path='docs/evidence/r38-joint-web-baselines/asset-material-guard.py'
guard_src=src(guard_path); assert sha(guard_src)=='b39da4619e2ac2048e25a681dc86b9da80266bb1a628f47aa6d9c14143023b2f'
guard={};exec(compile(guard_src,guard_path,'exec'),guard)
with zipfile.ZipFile(io.BytesIO(blob)) as z:
 names=z.namelist(); assert len(names)==len(set(names))==215 and z.testzip() is None
 manifest={p.removeprefix('./'):h for h,p in (line.split('  ',1) for line in z.read('SHA256SUMS').decode().splitlines())}
 assert len(manifest)==214 and set(manifest)==set(names)-{'SHA256SUMS'} and all(sha(z.read(n))==h for n,h in manifest.items())
 ev=lambda name:z.read('evidence/'+name)
 js=lambda name:json.loads(ev(name+'.json'))
 source=ev('source.txt').decode().splitlines()
 assert source[:4]==[helper,'f7bd95f72b77faf20d419b7a49da14e8e32a1341',ref,'93c43269c3bad391630c75f351c78b0f9f8d1b44']
 assert z.read('source-commit.txt').decode().strip()==ref
 pins={p:h for h,p in (line.split('  ',1)for line in ev('source-sha256.txt').decode().splitlines())}
 assert len(pins)==162 and all(sha(src(n))==h for n,h in pins.items())
 assert set(ev('source-after.log').decode().splitlines())=={p+': OK' for p in pins}
 assert pins['crates/tria/tests/r38_gltf_default_material.rs']=='1ed03cd26aee09b575ee3e955b5c02cc3532ef5c8aa337c50fbfe795ca81e446'
 for label in ['core','tria-wgpu','tria-wasm','studio','showcase-game']: assert ev('format-'+label+'.log')==b''
 pat=r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;'
 expected_facade={'minimal':205,'default':214}
 facade=js('r35-facade-inventory'); records={}
 for name,total in expected_facade.items():
  log=ev('r34-facade-suite-'+name+'.log').decode()
  rows=[tuple(map(int,x)) for x in re.findall(pat,log,re.M)]
  assert len(rows)==34 and sum(r[0]for r in rows)==total and sum(r[2]for r in rows)==1 and all(r[1]==r[3]==r[4]==0 for r in rows)
  report=facade['profiles'][name]; assert report['passed']==total and len(set(report['namedCases']))==report['namedPasses']==35
  assert all(len(re.findall(r'^test '+re.escape(n)+r' \.\.\. ok\s*$',log,re.M))==1 for n in report['namedCases'])
  assert re.findall(r'(?m)^\s*Running tests/r38_gltf_default_material\.rs \([^\n]+\)\s*$',log).__len__()==1
  start=re.search(r'(?m)^\s*Running tests/r38_gltf_default_material\.rs \([^\n]+\)\s*$',log)
  end=re.search(pat,log[start.start():],re.M);line_end=log.find('\n',start.start()+end.end())
  rr=guard['classify_native'](log[start.start():line_end+1],0)
  assert rr['status']=='observed_no_gap' and len(rr['rows'])==8 and json.loads(json.dumps(rr))==report['r38ImplicitMaterialGuard']
  records[name]={'total':total,'harnesses':len(rows),'named':35,'r38':rr['status'],'r38Named':len(rr['rows']),'strictClippyFinished':'Finished `dev` profile' in ev('r34-facade-clippy-'+name+'.log').decode()}
  assert records[name]['strictClippyFinished']
 assets=js('r36-assets-feature-inventory');ar={}
 for prof,total in [('default',103),('no-default',97),('all-features',112)]:
  log=ev('r33-assets-suite-'+prof+'.log').decode()
  rows=[tuple(map(int,x))for x in re.findall(pat,log,re.M)]
  assert len(rows)==17 and sum(r[0]for r in rows)==total and all(r[1:]==(0,0,0,0)for r in rows)
  report=assets['profiles'][prof]
  assert report['passed']==total and len(set(report['namedCases']))==report['namedPasses']==19 and all(len(re.findall(r'^test '+re.escape(n)+r' \.\.\. ok\s*$',log,re.M))==1 for n in report['namedCases'])
  assert 'Finished `dev` profile' in ev('r33-assets-clippy-'+prof+'.log').decode()
  ar[prof]={'total':total,'harnesses':len(rows),'named':19}
 for n in ['r34-facade-no-assets','r35-facade-no-assets','r37-facade-no-assets','r38-facade-no-assets']:
  assert re.findall(pat,ev(n+'.log').decode(),re.M)==[('0','0','0','0','0')]
 host=ev('r35-host-raw-nearest.log').decode();assert re.findall(pat,host,re.M)==[('1','0','0','0','66')]
 assert 'test engine_tests::r35_exact_nearest_raw_model_adoption ... ok' in host
 raw={}
 for name,receipt in [('focused','focused-r38-guard-receipt'),('installed','installed-r38-corrected-classification')]:
  rc=int(ev(name+'-r38-default-material.exit').decode())
  log=ev(name+'-r38-default-material.log').decode()
  rr=guard['classify_raw'](log,rc)
  assert rr['status']=='observed_no_gap' and rc==0 and len(rr['rows'])==4 and len(rr['witness'])==2 and json.loads(json.dumps(rr))==js(receipt)['asset']
  assert all(x['actual']==x['reference']==[1,1]for x in rr['witness'])
  raw[name]={'status':rr['status'],'rows':rr['rows'],'witnesses':rr['witness'],'logSha256':sha(log.encode()),'receiptSha256':sha(ev(receipt+'.json'))}
 adapt=next(x for x in js('installed-r38-adaptation')['tests'] if x['name']=='default-material')
 s=src(adapt['path']);assert len(s)==5263 and sha(s)==adapt['sourceSha256']=='144080a0dd006be0a700474c4bfd0e9f126e31e01eb5f2463c3062789c2ebf0d'
 a=s
 for old,new in adapt['pairs']:
  old,new=old.encode(),new.encode();assert a.count(old)==1 and new not in a;a=a.replace(old,new)
 assert len(a)==5298 and sha(a)==adapt['adaptedSha256']=='c2f2311f024a89ecbfeeafa95a3d5e7daae0240e1343ba945a81a6f6e0891a5f'
 assert [i+1 for i,(x,y)in enumerate(zip(s.splitlines(),a.splitlines()))if x!=y]==adapt['changedLines']==[6,7,8,9,67,68]
 assert a==ev(adapt['adapted'])
 for old,new in reversed(adapt['pairs']):
  old,new=old.encode(),new.encode();a=a.replace(new,old)
 assert a==s
 binding=json.loads(z.read('wasm/BUILD_BINDING.json'));before=js('web-inputs-before')
 assert binding['mode']=='fresh_build' and binding['inputs']==before['source_snapshot'] and len(binding['inputs']['files'])==208 and len(binding['outputs'])==11
 assert binding['inputs']['sha256']=='47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf'
 assert all(sha(src(p))==h for p,h in binding['inputs']['files'].items())
 assert all(sha(z.read(p.removeprefix('packages/tria-web/')))==h for p,h in binding['outputs'].items())
 stamp={p:h for h,p in (line.split('  ',1)for line in z.read('wasm/SOURCES.sha256').decode().splitlines())}
 assert stamp=={**binding['inputs']['files'],**binding['outputs']}
 report=json.loads(z.read('npm/web-package-report.json'));tgz=z.read('npm/'+report['archive'])
 assert (len(tgz),sha(tgz))==(report['archiveBytes'],report['archiveSha256'])==(2426319,'e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e')
 with tarfile.open(fileobj=io.BytesIO(tgz),mode='r:gz') as t:
  files={m.name.removeprefix('package/'):(m.size,sha(t.extractfile(m).read()))for m in t.getmembers()if m.isfile()}
  assert len(files)==65 and files=={x['path']:(x['bytes'],x['sha256'])for x in report['files']}
  assert all(files[k.removeprefix('packages/tria-web/')][1]==v for k,v in binding['outputs'].items())
  assert all(files[k][1]==sha(z.read(k)) for k in ['wasm/tria_wasm_bg.wasm','wasm/tria_wasm_gpu_bg.wasm'])
 post=js('installed-r38-post-inventory');assert post=={'installedMembers':65,'sameAllBytesAfterAll84NodeCasesAndSixTypeCompilerCases':True,'archiveSha256':report['archiveSha256']}
 print(json.dumps({'scope':'independent offline actual original archive and raw guard replay; no runtime', 'outerBytes':len(blob),'outerSha256':sha(blob),'uniqueMembers':len(names),'digests':len(manifest),'crc':True,'source':ref,'helper':helper,'sourcePinBytesCompared':len(pins),'formatEmpty':5,'facade':records,'assets':ar,'noAssetsFixtures':4,'hostRawNearest':{'passed':1,'filtered':66},'raw':raw,'installedAdapted':{'bytes':5298,'sixLiteralLines':adapt['changedLines'],'inverseExact':True},'binding':{'inputsComparedToPinnedGit':208,'outputsComparedToArchive':11,'sha':binding['inputs']['sha256'],'cpu':files['wasm/tria_wasm_bg.wasm'][1],'gpu':files['wasm/tria_wasm_gpu_bg.wasm'][1]},'tar':{'bytes':len(tgz),'sha256':sha(tgz),'exactMembers':len(files),'postInstalledByteReceipt':post}},indent=2))
