#!/usr/bin/env python3
"""Verify actual corrected R33 hosted worker evidence from original artifact bytes. No browser/SDK execution."""
import argparse, collections, hashlib, json, re, stat, zipfile
from pathlib import Path,PurePosixPath
p=argparse.ArgumentParser();p.add_argument('zip',type=Path);p.add_argument('--sha256',required=True);p.add_argument('--bytes',required=True,type=int);p.add_argument('--artifact-id',required=True,type=int);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert args.zip.stat().st_size==args.bytes and sha(args.zip.read_bytes())==args.sha256
expected={'boundCommit':'192e8e306df2a4d963b7bf609ad126c648b54b9c','boundTree':'16434b943721271697573126157a31fe11f302b4','testCommit':'7ce6c02ff628995b3653545c6ff945aaabf5390b','testTree':'69ef325ee241e4299a7f14ef549705b49f4218b0','oldModelsBlob':'3ed5afbabaab4088137b07cbc4fc82621408783c','fixedModelsBlob':'6b66e654724db209d51e2d88c792301693bfa1ec','workerVerifierBlob':'b17041fb51dc786cccb43de3551c221c3aeb47e6','workerFixtureBlob':'a860678b160bd1ff0b0628dc7158d32d92758263','workerDocBlob':'25641cdd5a197fcaa6c4da775a3ef2297cc7c960','artifactId':17789087431,'artifactSha256':'eaea04c309751865dde34d044874bd7bb40c3cfcdb8da7352b347def78ce831c','npmArchiveSha256':'263a7b9fa7c055e5d81afb852fb499c2eb1d15d4bdd9f4f9e08e5e63fd196759','bindingSha256':'676dace3db593929f51a324fe3cdf7e5b735f0f6e311f279670624cb3dbf0355','bindingInputSha256':'2b6fdb315d58e12a5fcc488726a9a945e73ab76104f010b4303be709e07b1976','bindingInputs':208,'bindingOutputs':11,'archiveFiles':85,'archiveManifestFiles':84,'npmFiles':65,'freshBuildReceipt':True,'recompiledInThisJob':False,'buildRunId':51637544491,'buildJobId':159611858713}
workflow='7d39b5af7922c5b461e8d6eccfdad5055012ad96';run='51646151393';job=159640476051
with zipfile.ZipFile(args.zip) as z:
 assert z.testzip() is None
 names=set();folded=set();total=0
 for x in z.infolist():
  n=x.filename.rstrip('/') if x.is_dir() else x.filename;q=PurePosixPath(n)
  assert n and str(q)==n and not q.is_absolute() and '.' not in q.parts and '..' not in q.parts and '\\' not in n
  assert n.casefold() not in folded;folded.add(n.casefold())
  assert stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFDIR if x.is_dir() else stat.S_IFREG)
  if not x.is_dir():names.add(n);total+=x.file_size
 assert total<8*1024*1024
 manifest={}
 for l in z.read('SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  (.+)',l);assert m and m[2] not in manifest;manifest[m[2]]=m[1]
 assert set(manifest)==names-{'SHA256SUMS'} and all(sha(z.read(n))==h for n,h in manifest.items())
 read=lambda n:json.loads(z.read(n));inputs=read('input-receipt.json');receipt=read('worker-receipt.json');report=read('probe/report.json')
 assert all(inputs[k]==v and receipt[k]==v for k,v in expected.items())
 assert receipt['workflowRun']==run and receipt['workflowHead']==workflow and receipt['inputReceiptSha256']==sha(z.read('input-receipt.json'))
 assert receipt['rawReportSha256']==sha(z.read('probe/report.json')) and receipt['classificationVerified'] is True
 compiled=read('compile-ts-receipt.json');boundary=read('boundary-receipt.json')
 assert receipt['compileTsReceiptSha256']==sha(z.read('compile-ts-receipt.json')) and receipt['boundaryReceiptSha256']==sha(z.read('boundary-receipt.json'))
 assert compiled['typescriptRecompiled'] is True and compiled['wasmRebuilt'] is False and compiled['typescriptVersion']=='Version 6.0.2'
 assert compiled['sourceCommit']==expected['testCommit'] and compiled['sourceTree']==expected['testTree'] and compiled['fixedModelsBlob']==expected['fixedModelsBlob']
 assert compiled['fixedModelsSha256']=='b45f80d4e4496fb2c0e82e4094ff6a3219ac58f772695f523a2e55d0b4c0e05a'
 assert compiled['originalNpmArchiveSha256']==expected['npmArchiveSha256'] and compiled['bindingSha256']==expected['bindingSha256']
 old_files=compiled['originalFiles'];new_files=compiled['correctedFiles'];npm=read('npm-package-report.json')
 assert old_files=={x['path']:x['sha256'] for x in npm['files']} and set(old_files)==set(new_files) and len(old_files)==65
 changed={n for n in old_files if old_files[n]!=new_files[n]};assert changed=={'src/models.ts','dist/models.js','dist/models.js.map','dist/models.d.ts'}==set(compiled['changedPackageFiles'])
 assert new_files['src/models.ts']==compiled['fixedModelsSha256'] and new_files['dist/models.js']==compiled['correctedModelsJsSha256']==receipt['correctedModelsJsSha256']
 assert old_files['dist/models.js']==compiled['oldModelsJsSha256']==inputs['dist']['dist/models.js']
 assert new_files['wasm/tria_wasm_bg.wasm']==old_files['wasm/tria_wasm_bg.wasm']=='d8b6ae8eeafcf0aa5ed84a05b278109d21a1dc80dd92445cec03a3629c94aec3'
 assert new_files['wasm/tria_wasm_gpu_bg.wasm']==old_files['wasm/tria_wasm_gpu_bg.wasm']=='7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa'
 assert new_files['wasm/BUILD_BINDING.json']==expected['bindingSha256']
 assert boundary['pass'] and boundary['node']['pass'] and boundary['opaqueWorker']['pass']
 assert json.loads(z.read('boundary-controls.log').decode().strip())==boundary
 bs=boundary['opaqueWorker']['scope'];assert bs['workerScope'] is True and bs['href'].startswith('blob:'+boundary['origin']+'/') and bs['documentType']==bs['windowType']=='undefined' and bs['baseURI'] is None
 assert boundary['opaqueWorker']['pageErrors']==boundary['opaqueWorker']['workerErrors']==[]
 b_requests=[];b_summary=[]
 expected_node=['node-no-base','node-polyfill-dot','node-polyfill-root','absolute-object','absolute-string']
 expected_opaque=['native-dot','native-root','native-absolute','sdk-dot','sdk-root','sdk-absolute-object','sdk-absolute-string']
 for section,case_names,prefix in ((boundary['node'],expected_node,'/node/'),(boundary['opaqueWorker'],expected_opaque,'/opaque/')):
  assert [r['name'] for r in section['cases']]==case_names
  for r in section['cases']:
   n=r['name'];b_requests+=r['requests']
   if 'before' in r:
    b,a=r['before'],r['after'];assert all(b[k]==a[k] for k in ('pixels','scene','nodes')) and a['frame']==b['frame']+1 and r['progress']==[]
   if n=='native-absolute':assert r['status']==404 and r['requests']==[{'method':'GET','url':prefix+n+'.gltf'}]
   elif 'absolute' in n:assert r['error']['name']=='Error' and 'answered 404' in r['error']['message'] and r['requests']==[{'method':'GET','url':prefix+n+'.gltf'}]
   else:assert r['error']['name']=='TypeError' and re.search('URL',r['error']['message'],re.I) and r['requests']==[]
   b_summary.append({'name':n,'requestCount':len(r['requests']),'error':r.get('error'),'status':r.get('status'),'before':r.get('before'),'after':r.get('after')})
 assert len(b_requests)==5 and b_requests==boundary['requests']
 assert inputs['modules']['tria_wasm_bg.wasm']['sha256']=='d8b6ae8eeafcf0aa5ed84a05b278109d21a1dc80dd92445cec03a3629c94aec3'
 assert inputs['modules']['tria_wasm_gpu_bg.wasm']['sha256']=='7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa'
 assert sha(z.read('BUILD_BINDING.json'))==expected['bindingSha256'] and len(read('BUILD_BINDING.json')['inputs']['files'])==208
 assert sha(z.read('probe/native-dot-source.json'))=='80067e33a7eed08902dd26c2474a029957aa57429a6a7262df1c1fc0ec455188'
 # Verify actual native response bytes and genuine worker base role independently.
 assert report['worker']['workerScope'] is True and report['worker']['windowType']==report['worker']['documentType']=='undefined'
 o=report['origin'];assert report['worker']['href']==o+'/worker/nested/engine-worker.mjs' and report['worker']['baseURI'] is None
 assert report['window']['baseURI']==o+'/page-base/' and not report['window']['workerScope'] and report['window']['href']==o+'/main/index.html'
 assert report['pageErrors']==report['workerErrors']==[]
 red=False;green=receipt['classification']=='OBSERVED_RELATIVE_WORKER_FIXED';assert green is True
 assert report['status']==('OBSERVED_RELATIVE_WORKER_PREFETCH_REJECTION' if red else 'RELATIVE_WORKER_GREEN') and report['pass']==green==receipt['targetPass']
 assert int(z.read('probe-exit.txt'))==(1 if red else 0)
 def route(n,model):
  original=('/page-base/' if n=='window-base' else '/worker/nested/')+'assets/entry.gltf?case='+n;final='/resolved/'+n+'/model.gltf'
  return [original,final]+(['/resolved/'+n+'/mesh%20data.bin?rev=1','/resolved/'+n+'/pixel.png?rev=1'] if model else [])
 requests=[];summary=[];sources=[]
 for n,row in zip(('native-dot','native-root','native-absolute'),report['native'],strict=True):
  assert row['name']==n and row['ok'] and row['status']==200 and row['redirected'] and row['requestUrl']==o+route(n,False)[0] and row['responseUrl']==o+route(n,False)[1]
  raw=z.read('probe/'+n+'-source.json');assert len(raw)==row['sourceBytes']==1045 and sha(raw)==row['sourceSha256'];sources.append(raw)
  assert [x['url'] for x in row['requests']]==route(n,False) and all(x['method']=='GET' for x in row['requests']);requests+=row['requests']
 assert sources[0]==sources[1]==sources[2]
 wire=json.loads(sources[0]);assert wire['buffers']==[{'uri':'./mesh%20data.bin?rev=1','byteLength':96}] and wire['images']==[{'uri':'pixel.png?rev=1'}]
 prior=positive=None;rawmap={}
 for n,row in zip(('absolute-object','absolute-string','window-base','worker-dot','worker-root','pre-abort'),report['models'],strict=True):
  assert n==row['name'];snap=[]
  for phase in ('before','after'):
   rn=n+'-'+phase+'.rgba';sn=n+'-'+phase+'.scene.json';raw=z.read('probe/'+rn);scene=z.read('probe/'+sn)
   assert len(raw)==16384 and isinstance(json.loads(scene),dict)
   pixels=collections.Counter(raw[i:i+4] for i in range(0,len(raw),4));nonblank=4096-pixels[b'\0\0\0\xff'];center=list(raw[4*(32*64+32):4*(32*64+32)+4]);r=row[phase]
   assert r['pixels']=={'sha256':sha(raw),'center':center,'nonBlank':nonblank} and r['sceneSha256']==sha(scene) and r['prior']=='prior' and nonblank>0
   rawmap[rn]=sha(raw);rawmap[sn]=sha(scene);snap.append((raw,scene,r,center,nonblank,pixels))
  before,after=snap;assert before[3]==[0,0,0,255] and after[2]['frameCount']==before[2]['frameCount']+1
  if prior is None:prior=(before[0],before[2]['nodes'])
  assert prior==(before[0],before[2]['nodes'])
  failed=n=='pre-abort' or red and n in ('worker-dot','worker-root')
  if failed:
   assert row['ok'] is False and row['requests']==row['progress']==[] and before[:2]==after[:2] and before[2]['nodes']==after[2]['nodes']
   assert row['rejection']['name']==('AbortError' if n=='pre-abort' else 'TypeError')
   if n!='pre-abort':assert re.search('URL',row['rejection']['message'],re.I)
  else:
   assert row['ok'] and row['model']=={'name':'entry.gltf','width':1,'childName':'triangle'} and after[3]==[0,0,255,255] and after[2]['nodes']>before[2]['nodes'] and after[0]!=before[0]
   if positive is None:positive=after[0]
   assert after[0]==positive
   got=[x['url'] for x in row['requests']];exp=route(n,True)
   assert got[:2]==exp[:2] and sorted(got[2:])==sorted(exp[2:]) and all(x['method']=='GET' for x in row['requests'])
   assert row['progress'][-1]=={'phase':'import','sourceBytes':1045,'dependencyBytes':166,'resourcesCompleted':2,'resourcesTotal':2}
  requests+=row['requests'];summary.append({'case':n,'ok':row['ok'],'rejection':row.get('rejection'),'beforeSha256':sha(before[0]),'afterSha256':sha(after[0]),'beforeSceneSha256':sha(before[1]),'afterSceneSha256':sha(after[1]),'beforeNonblank':before[4],'afterNonblank':after[4],'center':after[3],'nodeCounts':[before[2]['nodes'],after[2]['nodes']],'frameCounts':[before[2]['frameCount'],after[2]['frameCount']],'requestCount':len(row['requests']),'progressCount':len(row['progress'])})
 assert requests==report['requests'] and len(requests)==(18 if red else 26)==receipt['actualRequestCount']
 assert sha(prior[0])=='7659e2e535150b1e922c10f0e4196b3b94a6fa14b8aed80734c53f6c7ae95738' and sha(positive)=='5badc93b1f68aa4e5aec704b7840955677df535e3cb5fd618a7d7ad3af7dd62f'
 assert len(rawmap)==24 and sum(n.endswith('.rgba') for n in rawmap)==12 and sum(n.endswith('.scene.json') for n in rawmap)==12
 for n,h in rawmap.items():assert receipt['verifiedRawFiles'][n]==h
 for n in ('native-dot','native-root','native-absolute'):assert receipt['verifiedRawFiles'][n+'-source.json']==sha(sources[0])
 # Cross-check independent raw report against actual raw case log, not just receipt.
 log=z.read('probe.log').decode();logged=[json.loads(l.split('WORKER_MODEL_URL_CASE ',1)[1]) for l in log.splitlines() if l.startswith('WORKER_MODEL_URL_CASE ')]
 assert logged==report['models'] and any(l.startswith('{"schema":1,') and json.loads(l)==report for l in log.splitlines())
 out={'schema':1,'workflowHead':workflow,'run':run,'job':job,'artifactId':args.artifact_id,'artifactBytes':args.bytes,'artifactSha256':args.sha256,'zipFiles':len(names),'manifestFiles':len(manifest),'manifestSha256':sha(z.read('SHA256SUMS')),'receiptSha256':sha(z.read('worker-receipt.json')),'reportSha256':sha(z.read('probe/report.json')),'inputReceiptSha256':sha(z.read('input-receipt.json')),'classification':receipt['classification'],'targetPass':green,'browser':report['browser'],'workerScope':report['worker'],'windowScope':report['window'],'nativeControls':3,'sdkControls':3,'relativeTargets':2,'abortControl':1,'requests':len(requests),'rawRgbaFiles':12,'sceneFiles':12,'nativeSourceFiles':3,'priorSha256':sha(prior[0]),'successSha256':sha(positive),'cases':summary,'rawHashes':rawmap,'allManifestHashesVerified':True,'caseLogMatchesReport':True,'compileTsReceiptSha256':sha(z.read('compile-ts-receipt.json')),'boundaryReceiptSha256':sha(z.read('boundary-receipt.json')),'correctedModelsJsSha256':compiled['correctedModelsJsSha256'],'typescriptVersion':compiled['typescriptVersion'],'changedPackageFiles':sorted(changed),'originalPackageHashMapVerified':True,'correctedPackageHashMapCompared':True,'wasmRebuilt':False,'boundaryRequests':len(b_requests),'boundaryCases':b_summary,'opaqueWorkerScope':bs,'qualification':'Actual hosted corrected TypeScript emission receipt and dedicated HTTP Worker, exact original audited R32 WASMs. Verified raw CPU images and boundary-control receipt/log; corrected generated JS bytes are not attached separately, its emitted SHA is receipt-recorded. No new release, GPU renderer, hardware, BFCache or performance claim.'}
args.output.write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k not in ('cases','rawHashes','workerScope','windowScope')},indent=2));print(json.dumps(summary,indent=2))
