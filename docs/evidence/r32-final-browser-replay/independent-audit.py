#!/usr/bin/env python3
"""Audit actual combined final R32 replay ZIP independently of its hosted receipts; no rendering."""
import argparse,collections,hashlib,io,json,re,stat,sys,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image

D=lambda b:hashlib.sha256(b).hexdigest()
def need(x,m):
 if not x:raise ValueError(m)

PINS={'ARCHIVE_FILE_COUNT': '85',
 'ARCHIVE_MANIFEST_COUNT': '84',
 'ARCHIVE_PATHS_SHA256': '4e6cc86fdf3666727b3704a25066347325074124e429c3301bb9bfd534487c93',
 'BINDING_INPUT_COUNT': '208',
 'BINDING_INPUT_SHA256': '2b6fdb315d58e12a5fcc488726a9a945e73ab76104f010b4303be709e07b1976',
 'BINDING_OUTPUT_COUNT': '11',
 'BINDING_SHA256': '676dace3db593929f51a324fe3cdf7e5b735f0f6e311f279670624cb3dbf0355',
 'BOUND_COMMIT': '192e8e306df2a4d963b7bf609ad126c648b54b9c',
 'BOUND_TREE': '16434b943721271697573126157a31fe11f302b4',
 'BUILD_ARTIFACT_BYTES': '4763487',
 'BUILD_ARTIFACT_ID': '17789087431',
 'BUILD_ARTIFACT_NAME': 'tria-r32-clippy-first-fresh-web',
 'BUILD_ARTIFACT_SHA256': 'eaea04c309751865dde34d044874bd7bb40c3cfcdb8da7352b347def78ce831c',
 'BUILD_HELPER_PATHS_SHA256': 'ee710fb9d51173a0f77ade39f98c34656ef940dd91e6cda93fefc4a3666c223f',
 'BUILD_HELPER_TREE': 'a39f0bc59ada166a8f032852dd9770a83501cbee',
 'BUILD_JOB_ID': '159611858713',
 'BUILD_RUN_ATTEMPT': '1',
 'BUILD_RUN_HEAD': '8e001396df050134930d1a46911cddd087f04fb5',
 'BUILD_RUN_ID': '51637544491',
 'BUILD_SOURCE_COMMIT': '1ca63fe12453eb465340b5c1dbaeb1032c779f13',
 'BUILD_SOURCE_TREE': 'cc7f379a600b1f7afca324a908ce079baaac46a0',
 'CPU_WASM_SHA256': 'd8b6ae8eeafcf0aa5ed84a05b278109d21a1dc80dd92445cec03a3629c94aec3',
 'FENCE_BLOB': 'a892ff92195d409f054048dc991d1744ae55b5f5',
 'FIRST_RESIZE_DOC_BLOB': 'e32a64502fb97098651942e8b79b054c5b31c0d0',
 'FIRST_RESIZE_VERIFIER_BLOB': '7752648b36b6f347d4ab74e36cba3124d82c5935',
 'GPU_WASM_SHA256': '7a371e7c370357aa0b42b904812e70d86c232e68f04c288f098636283966dcaa',
 'INHERITED_BINDING_INPUT_SHA256': '039b1a6a7048b286c325d6a665342904d5ac47b0d847551797cf6de0ec9d000b',
 'LAUNCH_BLOB': '950dd5063f6c077b1ed0f212f87172bb787b96be',
 'NPM_ARCHIVE_BYTES': '2405144',
 'NPM_ARCHIVE_SHA256': '263a7b9fa7c055e5d81afb852fb499c2eb1d15d4bdd9f4f9e08e5e63fd196759',
 'NPM_FILE_COUNT': '65',
 'NPM_PATHS_SHA256': '5419a75fa8b79c8128ddb4a2b24861e96e252daaa9553458c73ef41497a2cfe0',
 'PACKAGE_VERSION': '1.0.0',
 'RECOVERY_DOC_BLOB': 'dcda5565248ba386f021aada01be5179b4d72d11',
 'RECOVERY_VERIFIER_BLOB': '84bde0d26a346cc32abdd9dfe85edadfa0b9dc44',
 'TYPESCRIPT_VERSION': 'Version 6.0.2',
 'VERIFIER_BLOB': '1330bfbfd892afe07404536c1841d5201a816094'}
STAGES='blank ply0-front ply0-back packed0-back loaded1-blank ply1-front camera-minus-no-project ply1-back invalid-ply-preserve invalid-ply-reproject ply2-positive ply2-reflected ply2-antipodal ply3-front ply3-back ply3-front-reproject front-occluder behind-occluder empty low-opacity anisotropic-plus anisotropic-minus'.split()
GROUPS=[
 ('blank','loaded1-blank','empty','low-opacity'),('ply0-front','ply0-back','packed0-back'),
 ('ply1-front','camera-minus-no-project'),('ply1-back','invalid-ply-preserve','invalid-ply-reproject'),
 ('ply2-positive','ply2-antipodal'),('ply2-reflected',),('ply3-front','ply3-front-reproject'),
 ('ply3-back',),('front-occluder',),('behind-occluder',),('anisotropic-plus',),('anisotropic-minus',)]
RED={
 'ply0-front':179,'ply0-back':179,'packed0-back':179,'ply1-front':153,'camera-minus-no-project':153,
 'ply1-back':201,'invalid-ply-preserve':201,'invalid-ply-reproject':201,'ply2-positive':195,
 'ply2-reflected':160,'ply2-antipodal':195,'ply3-front':137,'ply3-back':211,'ply3-front-reproject':137}
def near(actual,expected,tol=5):return all(abs(a-b)<=tol for a,b in zip(actual,expected))
def samples(raw):return [list(raw[4*(y*65+x):4*(y*65+x)+4]) for x,y in ((32,32),(37,27),(37,37))]
def count(raw):return sum(raw[i:i+4]!=b'\0\0\0\xff' for i in range(0,len(raw),4))
def stage_check(stage,raw):
 p=samples(raw)
 if stage in RED:need(near(p[0],[RED[stage],179,179,255]),f'{stage} analytic center {p[0]}')
 elif stage in GROUPS[0]:need(count(raw)==0,f'{stage} full opaque-black')
 elif stage=='front-occluder':need(near(p[0],[0,255,0,255]),f'{stage} blocker {p[0]}')
 elif stage=='behind-occluder':need(near(p[0],[137,196,179,255]),f'{stage} blend {p[0]}')
 else:
  need(stage.startswith('anisotropic-') and p[0][0]>150 and all(q[1]<=3 and q[2]<=3 and q[3]==255 for q in p),f'{stage} anisotropic color {p}')
  bright,dark=(p[1],p[2]) if stage.endswith('plus') else (p[2],p[1])
  need(bright[0]>100 and dark[0]<=5,f'{stage} projected Y-up diagonal {p}')
def relation_checks(rows,kind,complete):
 h={x['stage']:x[kind]['hash'] for x in rows}
 p={x['stage']:x[kind]['samples'][0] for x in rows}
 seen={}
 for i,group in enumerate(GROUPS):
  for stage in group:
   if stage not in h:continue
   if h[stage] in seen:need(seen[h[stage]][0]==i,f'{kind} duplicate {seen[h[stage]][1]} -> {stage}')
   else:seen[h[stage]]=(i,stage)
 for group in [GROUPS[0],GROUPS[1],GROUPS[2],GROUPS[3],GROUPS[6]]:
  present=[h[n] for n in group if n in h]
  need(len(set(present))<=1,f'{kind} intended repeat diverged {group}')
 result={'uniqueHashes':len(seen)}
 if complete:
  swing1=p['ply1-back'][0]-p['ply1-front'][0];swing3=p['ply3-back'][0]-p['ply3-front'][0]
  reflected=p['ply2-positive'][0]-p['ply2-reflected'][0]
  lift=p['behind-occluder'][1]-p['ply3-front-reproject'][1]
  need(swing1>35 and swing3>swing1+10 and reflected>20 and abs(p['ply2-positive'][0]-p['ply2-antipodal'][0])<=2 and lift>=8,f'{kind} SH/occlusion relations')
  need(12<=len(seen)<=13,f'{kind} semantic hash count')
  result.update(swing1=swing1,swing3=swing3,reflectedDegree2Delta=reflected,behindGeometryGreenLift=lift)
 return result

PLAN={
 'webgpu':[('initial','original',65,65,0,2,1,3,137),('same-size-restored','original',65,65,3,5,1,3,137),
           ('resized-reprojected','original',97,65,5,7,1,3,211),('fresh-reference','fresh-reference',97,65,0,2,1,3,211),
           ('returned-original','original',65,65,7,9,1,3,137)],
 'webgl2':[('initial','original',65,65,0,2,1,3,137),('restored-blank','original',97,65,3,5,1,1,None),
           ('replacement-projected','original',97,65,5,7,1,1,153),('import-retired','original',97,65,7,9,0,0,None)]}
def picture(raw,w,h):
 need(len(raw)==w*h*4,'raw physical size mismatch')
 p=4*((h//2)*w+w//2)
 return {'sha256':D(raw),'nonBlank':sum(raw[i:i+4]!=b'\0\0\0\xff' for i in range(0,len(raw),4)),'center':list(raw[p:p+4])}
def pngdecode(raw):
 with Image.open(io.BytesIO(raw)) as im:
  need(im.format=='PNG','not actual PNG')
  w,h=im.size;return w,h,im.convert('RGBA').tobytes()

RUN='51639435153'
HEAD='a6af7d624ff05407a41f907ce03f084a73047103'
ID_KEYS={'boundCommit':'BOUND_COMMIT','boundTree':'BOUND_TREE','bindingSha256':'BINDING_SHA256',
         'npmArchiveSha256':'NPM_ARCHIVE_SHA256','freshArtifactSha256':'BUILD_ARTIFACT_SHA256'}
INPUT_KEYS={'boundCommit':'BOUND_COMMIT','boundTree':'BOUND_TREE','buildSourceCommit':'BUILD_SOURCE_COMMIT','buildSourceTree':'BUILD_SOURCE_TREE',
 'buildRunHead':'BUILD_RUN_HEAD','buildHelperTree':'BUILD_HELPER_TREE','artifactSha256':'BUILD_ARTIFACT_SHA256','npmArchiveSha256':'NPM_ARCHIVE_SHA256',
 'bindingSha256':'BINDING_SHA256','bindingInputSha256':'BINDING_INPUT_SHA256','archivePathsSha256':'ARCHIVE_PATHS_SHA256',
 'npmPathsSha256':'NPM_PATHS_SHA256','verifierBlob':'VERIFIER_BLOB','recoveryVerifierBlob':'RECOVERY_VERIFIER_BLOB',
 'recoveryDocBlob':'RECOVERY_DOC_BLOB','firstResizeVerifierBlob':'FIRST_RESIZE_VERIFIER_BLOB','firstResizeDocBlob':'FIRST_RESIZE_DOC_BLOB','launchBlob':'LAUNCH_BLOB','fenceBlob':'FENCE_BLOB'}
INPUT_NUMBERS={'buildRunId':'BUILD_RUN_ID','buildRunAttempt':'BUILD_RUN_ATTEMPT','buildJobId':'BUILD_JOB_ID','artifactId':'BUILD_ARTIFACT_ID',
 'archiveFiles':'ARCHIVE_FILE_COUNT','archiveManifestFiles':'ARCHIVE_MANIFEST_COUNT','npmFiles':'NPM_FILE_COUNT',
 'bindingInputs':'BINDING_INPUT_COUNT','bindingOutputs':'BINDING_OUTPUT_COUNT'}
def check_id(receipt):
 need(receipt['workflowRun']==RUN and receipt['workflowHead']==HEAD,'wrong actual run/head')
 for k,v in ID_KEYS.items():need(receipt[k]==PINS[v],'wrong receipt '+k)

def check_input(z,fresh):
 get=lambda n:json.loads(z.read(n))
 inp=get('input-receipt.json')
 for k,v in INPUT_KEYS.items():need(inp[k]==PINS[v],'input '+k)
 for k,v in INPUT_NUMBERS.items():need(inp[k]==int(PINS[v]),'input '+k)
 need(inp['freshBuildReceipt'] is True and inp['recompiledInThisJob'] is False,'fresh/no rebuild proof')
 raw=fresh.read_bytes();need(len(raw)==int(PINS['BUILD_ARTIFACT_BYTES']) and D(raw)==PINS['BUILD_ARTIFACT_SHA256'],'original package exact SHA/size')
 with zipfile.ZipFile(io.BytesIO(raw)) as old:
  for src,dst in [('wasm/BUILD_BINDING.json','BUILD_BINDING.json'),('wasm/SOURCES.sha256','SOURCES.sha256'),
                  ('npm/web-package-report.json','npm-package-report.json'),('SHA256SUMS','fresh-archive-SHA256SUMS'),
                  ('source-commit.txt','build-source-commit.txt'),('evidence/web-binding-inventory.json','web-binding-inventory.json'),
                  ('evidence/web-inputs-before.json','web-inputs-before.json'),('evidence/ply-declarations.log','ply-declarations.log')]:
   need(old.read(src)==z.read(dst),'replay input differs from original package '+src)
  binding=json.loads(old.read('wasm/BUILD_BINDING.json'));npm=json.loads(old.read('npm/web-package-report.json'))
  for name,row in inp['modules'].items():
   b=old.read('wasm/'+name);need(row=={'sha256':D(b),'bytes':len(b)},'exact module '+name)
  need(len(inp['modules'])==8 and inp['modules']['tria_wasm_bg.wasm']['sha256']==PINS['CPU_WASM_SHA256'] and inp['modules']['tria_wasm_gpu_bg.wasm']['sha256']==PINS['GPU_WASM_SHA256'],'fresh CPU/GPU pin')
  need(inp['dist']=={x['path']:x['sha256'] for x in npm['files'] if x['path'].startswith('dist/')},'original compiled TS inventory')
  need(inp['npmToolchain']==npm['toolchain'] and npm['toolchain']['typescript']==PINS['TYPESCRIPT_VERSION'],'toolchain')
  need(binding['inputs']['sha256']==PINS['BINDING_INPUT_SHA256'] and len(binding['inputs']['files'])==int(PINS['BINDING_INPUT_COUNT']) and len(binding['outputs'])==int(PINS['BINDING_OUTPUT_COUNT']),'fresh binding')
 run,job,artifact,source,helper=[get(n) for n in ('build-run.json','build-job.json','build-artifact.json','build-source-object.json','build-helper-object.json')]
 need(run['id']==int(PINS['BUILD_RUN_ID']) and run['head_sha']==PINS['BUILD_RUN_HEAD'] and run['run_attempt']==int(PINS['BUILD_RUN_ATTEMPT']) and run['conclusion']=='success','producing run')
 need(job['id']==int(PINS['BUILD_JOB_ID']) and job['run_id']==run['id'] and job['head_sha']==run['head_sha'] and job['conclusion']=='success','producing job')
 need(artifact['id']==int(PINS['BUILD_ARTIFACT_ID']) and artifact['workflow_run']['id']==run['id'] and artifact['workflow_run']['head_sha']==run['head_sha'] and artifact['size_in_bytes']==int(PINS['BUILD_ARTIFACT_BYTES']) and artifact['digest']=='sha256:'+PINS['BUILD_ARTIFACT_SHA256'],'producing artifact')
 need(source['sha']==PINS['BUILD_SOURCE_COMMIT'] and source['tree']['sha']==PINS['BUILD_SOURCE_TREE'] and helper['sha']==PINS['BUILD_RUN_HEAD'] and helper['tree']['sha']==PINS['BUILD_HELPER_TREE'] and [x['sha'] for x in helper['parents']]==[source['sha']],'producing source lineage')
 return {'sha256':D(z.read('input-receipt.json')),'modules':inp['modules'],'distFiles':len(inp['dist']),'bindingInputs':inp['bindingInputs'],'bindingOutputs':inp['bindingOutputs'],'archiveFiles':inp['archiveFiles'],'npmFiles':inp['npmFiles']}

def manifest(z,names,prefix=''):
 expected={n[len(prefix):] for n in names if n.startswith(prefix)}-{'SHA256SUMS'}
 rows={}
 for line in z.read(prefix+'SHA256SUMS').decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line);need(m and m[2] not in rows,'manifest row '+prefix)
  rows[m[2]]=m[1]
 need(set(rows)==expected,'manifest inventory '+prefix)
 for n,h in rows.items():need(D(z.read(prefix+n))==h,'manifest hash '+prefix+n)
 return len(rows)

def launch_check(report,backend):
 if backend=='webgpu':
  need(report['profile']=='software-vulkan-headful' and report['mode']=='headful-x11' and report['headless'] is False and '--ozone-platform=x11' in report['flags'] and '--disable-vulkan-surface' not in report['flags'],'WebGPU actual profile')
 else:need(report['profile']=='default' and report['mode']=='headless' and report['headless'] is True and '--use-angle=swiftshader' in report['flags'],'WebGL2 actual profile')

def audit_visual(z,names,backend,lane):
 pre='visual/'+backend+'/'+backend+'-';report_path=pre+'report.json'
 out={'reported':report_path in names,'rows':[],'errors':[],'orphanPngs':[]}
 if report_path not in names:return out
 report=json.loads(z.read(report_path));out.update(reportedPass=report.get('pass'),reportedError=report.get('error'),browser=report.get('browser'),profile=report.get('profile'),mode=report.get('mode'),diagnostics=report.get('diagnostics'))
 need(report['backend']==backend,'forced visual backend')
 frames=report['stages'];need(len(frames)<=22 and [f['stage'] for f in frames]==STAGES[:len(frames)],'visual stage prefix')
 seen=set()
 for i,frame in enumerate(frames):
  stage=frame['stage'];stem=pre+stage;seen.add(stem+'.png');row={'stage':stage,'before':frame['before'],'after':frame['after'],'resident':frame['applied']['telemetry']['splats'],'degree':frame['applied']['degree']}
  try:
   need(frame['backend']==backend and ('WebGPU' if backend=='webgpu' else 'WebGL2') in frame['label'] and frame['stats'] is not None,'visual backend/stats')
   need(frame['after']==frame['before']+2 and frame['before']==frame['applied']['telemetry']['frame_count'],'visual frame count')
   if i:need(frame['before']==frames[i-1]['after'],'between-frame draw')
   need(row['resident']==(0 if stage in ('blank','empty') else 1),'resident count')
   for kind in ('cpu','gpu'):
    raw=z.read(stem+'-'+kind+'.rgba');need(len(raw)==65*65*4,'visual physical RGBA')
    r={'hash':D(raw),'samples':samples(raw),'nonBlankPixels':count(raw)}
    need((r['hash'],r['samples'],r['nonBlankPixels'])==(frame[kind]['rgbaSha256'],frame[kind]['pixels'],frame[kind]['nonBlankPixels']),'visual RGBA/report')
    row[kind]=r;stage_check(stage,raw)
   png=z.read(stem+'.png');w,h,decoded=pngdecode(png)
   need((w,h)==(65,65) and D(png)==frame['gpu']['pngSha256'] and decoded==z.read(stem+'-gpu.rgba'),'visual independent actual PNG decode')
   row['gpu']['pngSha256']=D(png);row['independentPngDecodeExact']=True
  except Exception as ex:out['errors'].append({'stage':stage,'error':str(ex)})
  out['rows'].append(row)
 for name in sorted(n for n in names if n.startswith(pre) and n.endswith('.png') and n not in seen):
  out['orphanPngs'].append(orphan(z,name,names))
 full=len(frames)==22 and report.get('pass') is True and not out['errors'] and not out['orphanPngs']
 if full:
  try:
   need(out['rows'][0]['before']==0 and out['rows'][-1]['after']==44,'initial/final visual frame counts')
   for kind in ('cpu','gpu'):out[kind+'Relations']=relation_checks(out['rows'],kind,True)
   launch_check(report,backend)
   need(report['diagnostics']['firstLoss'] is None and report['diagnostics']['firstError'] is None,'visual native error/loss')
   if backend=='webgpu':need(report['diagnostics']['deviceCount']>=1,'actual native configured device')
   need(int(z.read('visual/'+backend+'.exit'))==0 and lane['pass'] is True and lane['verifiedRawStages']==22,'visual receipt')
  except Exception as ex:out['errors'].append({'error':str(ex)});full=False
 out['pass']=full
 return out

def orphan(z,name,names):
 try:
  png=z.read(name);w,h,decoded=pngdecode(png);raw=name[:-4]+'-gpu.rgba'
  return {'name':name,'width':w,'height':h,'pngSha256':D(png),'decodedSha256':D(decoded),'archivedGpuRgbaEqual':z.read(raw)==decoded if raw in names else None}
 except Exception as ex:return {'name':name,'error':str(ex)}

def audit_recovery(z,names,backend,lane):
 pre='recovery/'+backend+'/'+backend+'-';report_path=pre+'recovery-report.json'
 out={'reported':report_path in names,'rows':[],'errors':[],'orphanPngs':[]}
 if report_path not in names:return out
 report=json.loads(z.read(report_path));out.update(reportedPass=report.get('pass'),reportedError=report.get('error'),browser=report.get('browser'),profile=report.get('profile'),mode=report.get('mode'),reached=report.get('reached'))
 need(report['backend']==backend,'forced recovery backend')
 frames=report['frames'];expected=PLAN[backend]
 need(len(frames)<=len(expected) and [f['name'] for f in frames]==[r[0] for r in expected[:len(frames)]],'recovery stage prefix')
 seen=set()
 for frame,(name,owner,w,h,before,after,resident,degree,red) in zip(frames,expected):
  stem=pre+name;seen.add(stem+'.png');row={'stage':name,'reported':{k:frame.get(k) for k in ('owner','width','height','before','after','resident','degree','backend','label','fence')}}
  try:
   need((frame['owner'],frame['width'],frame['height'],frame['before'],frame['after'],frame['resident'],frame['degree'])==(owner,w,h,before,after,resident,degree),'recovery telemetry')
   need(frame['backend']==backend and frame['fence']==backend and frame['stats'] is not None and ('WebGPU' if backend=='webgpu' else 'WebGL2') in frame['label'],'recovery actual backend/fence/stats')
   for kind in ('cpu','gpu'):
    raw=z.read(stem+'-'+kind+'.rgba');p=picture(raw,w,h)
    need(all(p[k]==frame[kind][k] for k in p),'recovery RGBA/report')
    if red is None:need(p['nonBlank']==0,'recovery whole-black')
    else:need(p['nonBlank']>0 and near(p['center'],[red,179,179,255]),'recovery analytic center')
    row[kind]=p
   png=z.read(stem+'.png');pw,ph,decoded=pngdecode(png)
   need((pw,ph)==(w,h) and D(png)==frame['gpu']['pngSha256'] and decoded==z.read(stem+'-gpu.rgba'),'recovery independent actual PNG')
   row['gpu']['pngSha256']=D(png);row['independentPngDecodeExact']=True
  except Exception as ex:out['errors'].append({'stage':name,'error':str(ex)})
  out['rows'].append(row)
 for name in sorted(n for n in names if n.startswith(pre) and n.endswith('.png') and n not in seen):out['orphanPngs'].append(orphan(z,name,names))
 di=report.get('diagnostics') or {};state=di.get('state') or {};native=state.get('diagnostic') or {}
 out['native']={'state':state.get('state'),'backend':state.get('backend'),'callbacks':state.get('callbacks'),'contextEvents':state.get('contextEvents'),
                'deviceCount':native.get('deviceCount'),'firstLoss':native.get('firstLoss'),'firstError':native.get('firstError'),'events':native.get('events')}
 out['operations']=report.get('operations',[]);out['transport']=state.get('transport')
 lost_file=pre+('lost-retained-cpu.rgba' if backend=='webgpu' else 'lost-replacement-cpu.rgba')
 if lost_file in names:out['lostCpu']=picture(z.read(lost_file),65,65)
 full=len(frames)==len(expected) and report.get('pass') is True and not out['errors'] and not out['orphanPngs']
 if full:
  try:
   launch_check(report,backend)
   need(int(z.read('recovery/'+backend+'.exit'))==0 and lane['pass'] is True and lane['verifiedRawStages']==len(expected),'recovery receipt')
   need(state['state']=='ready' and state['backend']==backend and state['callbacks']==['lost:device_lost','restored'] and native['firstError'] is None and native['dropped']==0,'recovery ready/callbacks/error')
   hh={x['stage']:(x['cpu']['sha256'],x['gpu']['sha256']) for x in out['rows']}
   need(out['lostCpu']['sha256']==report['operations'][0]['cpu']['sha256'],'lost CPU receipt')
   if backend=='webgpu':
    need(hh['initial']==hh['same-size-restored']==hh['returned-original'] and hh['resized-reprojected']==hh['fresh-reference'] and all(a!=b for a,b in zip(hh['initial'],hh['resized-reprojected'])),'recovery fresh-reference pixel relations')
    need(out['lostCpu']['sha256']==hh['initial'][0],'retained lost projection')
    losses=[x for x in native['events'] if x['kind']=='device-lost'];configs=[x['device'] for x in native['events'] if x['kind']=='configured']
    need(native['deviceCount']==2 and len(losses)==1 and losses[0]['reason']=='destroyed' and losses[0]['device']==configs[0] and configs[-1]!=configs[0] and state['contextEvents']==[],'native old/new device/expected loss')
    loss,paused=report['operations']
    need(loss['name']=='loss-first-resize' and loss['lossReason']=='destroyed' and loss['resizeError'] is None and loss['resizeState']=='lost' and loss['resizeErrorState']['code']=='device_lost' and loss['desired']==[97,65] and loss['lostRender']['code']=='device_lost' and loss['detachedRejection'] and loss['malformedRejection'],'first-operation resize/loss/atomic rejection')
    need(state['transport']=={'sourceBytes':1774,'offset':5,'paddedBytes':1786,'senderDetached':True,'receiverDetached':True,'returnedStorageCleared':True},'actual native PLY transfer proof')
    need(paused['desired']==[0,0] and paused['engineSize']==[65,65],'suspended desired/engine size')
    observed=next(x for x in di['operations'] if x['name']=='webgpu-restore-suspended')
    need(observed['before']['telemetry']['frame_count']==observed['after']['telemetry']['frame_count']==3 and observed['after']['engineSize']==[65,65],'suspended no frame advance')
    out['actualConfigureDelta']=loss['configureCallsAfterResize']-loss['configureCallsBeforeResize']
   else:
    need(hh['restored-blank']==hh['import-retired'] and all(a!=b for a,b in zip(hh['restored-blank'],hh['replacement-projected'])),'native GL blank/reproject/retire')
    need(out['lostCpu']['nonBlank']==0 and native['firstLoss'] is None and state['contextEvents']==['native-lost','native-restored'],'native GL expected context events/blank')
    loss,=report['operations']
    need(loss['name']=='loss-replacement' and loss['nativeLostError'] in (0,0x9242) and loss['premature']['code']=='device_lost' and loss['malformed'],'GL intentional lost/early restore/rejection')
   if backend=='webgpu':need(len(native['events'])>0,'missing WebGPU lifecycle diagnostics')
  except Exception as ex:out['errors'].append({'error':str(ex)});full=False
 out['pass']=full
 return out

def trace_summary(trace):
 counts=trace['counts'];records=trace['records'];dropped=trace['dropped']
 need(len(records)<=96 and dropped>=0 and not trace['restorationErrors'],'trace size/cleanup')
 observed=collections.Counter(row['phase']+':'+row['event'] for row in records)
 need(all(counts[k]>=v for k,v in observed.items()) and sum(counts.values())==len(records)+dropped,'trace call count vs bounded records')
 return {'hooks':trace['hooks'],'counts':counts,'records':records,'dropped':dropped,
   'entrypointQualification':'Scoped instance-level selected JS entry points, not driver tracing; zero observed calls is not absence of native work.'}

FIRST_PLAN=[('initial','original',65,65,0,2,137),('ordinary-resized','original',97,65,2,4,211),
 ('preloss-return','original',65,65,4,6,137),('restored','original',97,65,7,9,211),
 ('fresh-reference','fresh-reference',97,65,0,2,211),('returned','original',65,65,9,11,137)]
def audit_first_resize(z,names,receipt):
 prefix='first-resize/frames/';reportname=prefix+'report.json'
 out={'reported':reportname in names,'rows':[],'errors':[],'orphanPngs':[],'pass':False}
 if reportname not in names:return out
 report=json.loads(z.read(reportname))
 out.update(status=report.get('status'),reportedPass=report.get('pass'),reportedError=report.get('error'),
            reached=report.get('reached'),browser=report.get('browser'),profile=report.get('profile'),mode=report.get('mode'),
            pageErrors=report.get('pageErrors'),consoleDiagnostics=report.get('consoleDiagnostics'))
 launch_check(report,'webgl2');need(report['backend']=='webgl2','actual forced first-resize backend')
 frames=report['frames'];need(len(frames)<=len(FIRST_PLAN) and [x['name'] for x in frames]==[x[0] for x in FIRST_PLAN[:len(frames)]],'first-resize stage prefix')
 seen=set();hashes={}
 for frame,(name,owner,w,h,before,after,red) in zip(frames,FIRST_PLAN):
  stem=prefix+name;seen.add(stem+'.png');row={'stage':name,'owner':frame['owner'],'size':[frame['width'],frame['height']],'before':frame['before'],'after':frame['after']}
  try:
   need((frame['owner'],frame['width'],frame['height'],frame['before'],frame['after'])==(owner,w,h,before,after) and frame['backend']=='webgl2' and frame['fence']=='webgl2' and 'WebGL2' in frame['label'] and frame['stats'] is not None and frame['resident']==1 and frame['degree']==3,'first-resize physical/backend/telemetry')
   hashes[name]={}
   for kind in ('cpu','gpu'):
    raw=z.read(stem+'-'+kind+'.rgba');p=picture(raw,w,h)
    need(all(p[k]==frame[kind][k] for k in p) and p['nonBlank']>0 and near(p['center'],[red,179,179,255]),'first resize raw analytic '+kind)
    row[kind]=p;hashes[name][kind]=p['sha256']
   png=z.read(stem+'.png');pw,ph,decoded=pngdecode(png)
   need((pw,ph)==(w,h) and D(png)==frame['gpu']['pngSha256'] and decoded==z.read(stem+'-gpu.rgba'),'first resize independent actual PNG/raw decode')
   row['independentPngDecodeExact']=True;row['gpu']['pngSha256']=D(png)
  except Exception as ex:out['errors'].append({'stage':name,'error':str(ex)})
  out['rows'].append(row)
 for n in sorted(n for n in names if n.startswith(prefix) and n.endswith('.png') and n not in seen):out['orphanPngs'].append(orphan(z,n,names))
 first=report.get('firstOperation');observed=False
 if first:
  try:
   need(json.loads(z.read(prefix+'first-operation.json'))==first,'first operation raw receipt')
   barrier=first['barrier'];observed=barrier['nativeLost'] is True and barrier['sdkState']=='ready' and barrier['nativeEventCount']==0 and barrier['callbackCount']==0
   need(barrier['observed']==observed and first['attempted']==observed,'actual same-turn barrier')
   out['barrierObserved']=observed
   out['firstOperation']={k:v for k,v in first.items() if k!='trace'}
   out['firstOperation']['trace']=trace_summary(first['trace'])
  except Exception as ex:out['errors'].append({'phase':'first operation','error':str(ex)})
 diag=report.get('diagnostics') or {};out['diagnostics']=diag
 if report['status'] not in ('OBSERVED_NO_HARM','BARRIER_NOT_OBSERVED_CONTROL_PASS','OBSERVED_FIRST_OPERATION_FAILURE'):
  out['classification']='Incomplete/gate failure: inspect reached stage, real barrier and native diagnostics; not a presumed defect.'
  return out
 try:
  need(first and len(frames)==6 and all(x.get('independentPngDecodeExact') for x in out['rows']) and not out['errors'] and not out['orphanPngs'],'complete first resize raw stages')
  need(hashes['initial']==hashes['preloss-return']==hashes['returned'] and hashes['ordinary-resized']==hashes['restored']==hashes['fresh-reference'] and all(hashes['initial'][k]!=hashes['restored'][k] for k in ('cpu','gpu')),'first resize healthy/restored/fresh image relation')
  lost=report['lost'];raw=z.read(prefix+'lost-cpu.rgba');p=picture(raw,65,65)
  need(p==lost['cpu'] and p['sha256']==hashes['initial']['cpu'],'first resize retained lost CPU pixels')
  need(lost['actualError'] in (0,0x9242) and lost['lostRender']['code']=='device_lost' and lost['prematureRestore']['code']=='device_lost' and lost['before']['frameCount']==6 and lost['after']['frameCount']==7 and lost['after']['engine']==[65,65] and lost['after']['desired']==[97,65],'intentional context error, typed calls and viewport')
  out['lostCpu']=p;out['afterEventResize']=lost['afterEventResize']
  events=diag['nativeEvents']
  need([x['type'] for x in events]==['webglcontextlost','webglcontextrestored'] and all(x['isTrusted'] for x in events) and events[0]['cancelable'] and events[0]['defaultPrevented'] and events[0]['nativeLost'] and not events[1]['nativeLost'],'first resize actual trusted context events')
  need(diag['callbacks']==['lost:device_lost','restored'] and diag['diagnostic']['firstError'] is None and diag['diagnostic']['firstLoss'] is None and diag['diagnostic']['dropped']==0 and not report['pageErrors'],'first resize callback/native errors')
  state=diag['state'];need(state['backend']=='webgl2' and state['sdkState']=='ready' and state['frameCount']==11 and state['desired']==[65,65] and state['canvas']==[65,65],'first resize final ready renderer')
  out['ordinaryTraces']={}
  for op in diag['operations']:
   if op['name'].startswith('ordinary-'):
    need(op['rejection'] is None and op['returnedSame'] and op['before']['frameCount']==op['after']['frameCount'] and op['before']['engine']==op['after']['engine'],'healthy resize')
    out['ordinaryTraces'][op['name']]=trace_summary(op['trace'])
  need(set(out['ordinaryTraces'])=={'ordinary-noop','ordinary-resize'},'healthy resize controls')
  out['controlsPass']=True;ex=int(z.read('first-resize/probe.exit'))
  if report['status']=='OBSERVED_NO_HARM':
   need(observed and first['rejection'] is None and first['returnedSame'] and first['after']['desired']==[97,65] and first['after']['engine']==first['before']['engine'] and first['after']['frameCount']==first['before']['frameCount'] and first['after']['sdkState'] in ('ready','lost') and first['after']['backend']=='webgl2' and not lost['afterEventResize'] and not diag['faults'],'observed no harm')
   if first['after']['sdkState']=='lost':need(first['after']['error']['code']=='device_lost','immediate typed loss')
   need(ex==0 and receipt['pass'] is True and receipt['status']=='OBSERVED_NO_HARM' and receipt['barrierObserved'] is True and receipt['controlsPass'] is True and receipt['verifiedStages']==6,'first resize actual successful receipt')
   out['pass']=True
  elif report['status']=='BARRIER_NOT_OBSERVED_CONTROL_PASS':
   need(not observed and ex==2 and not receipt['pass'] and lost['afterEventResize'] and not diag['faults'],'unobserved must not become green')
   out['classification']='Actual after-event control pass only, target scheduling barrier not observed.'
  else:
   need(observed and diag['faults'] and ex==1 and not receipt['pass'],'actual first-operation failure retained')
   out['classification']='Observed first operation failure; separate recovery control does not erase it.'
 except Exception as ex:out['errors'].append({'phase':'first resize controls','error':str(ex)})
 return out

def historical_comparison(z,prior,kind,prior_prefix):
 with zipfile.ZipFile(prior) as old:
  names=set(z.namelist());members=[n for n in old.namelist() if n.startswith(prior_prefix) and n.endswith(('.png','.rgba'))]
  dest=lambda n:kind+'/'+n.removeprefix(prior_prefix)
  return {suffix:{'priorFiles':len([n for n in members if n.endswith(suffix)]),
                  'exact':len([n for n in members if n.endswith(suffix) and dest(n) in names and z.read(dest(n))==old.read(n)])} for suffix in ('.png','.rgba')}

def audit(path,sha,size,job,fresh,prior_combined=None,prior_first=None):
 raw=path.read_bytes();need(len(raw)==size and D(raw)==sha,'outer ZIP SHA/size')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  names=set();fold=set()
  for entry in z.infolist():
   n=entry.filename.rstrip('/') if entry.is_dir() else entry.filename;p=PurePosixPath(n)
   need(bool(p.parts) and str(p)==n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and n.casefold() not in fold,'unsafe/duplicate ZIP path')
   fold.add(n.casefold());need(stat.S_IFMT(entry.external_attr>>16) in (0,stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),'unsafe ZIP type')
   if not entry.is_dir():names.add(n)
  need(sum(x.file_size for x in z.infolist() if not x.is_dir())<=128*1024*1024 and z.testzip() is None,'CRC/size cap')
  result={'artifactSha256':sha,'artifactBytes':size,'zipFiles':len(names),'manifestRows':manifest(z,names),'jobConclusion':job,'pillowVersion':Image.__version__,'errors':[],'lanes':{}}
  try:result['input']=check_input(z,fresh)
  except Exception as ex:result['errors'].append({'phase':'input','error':str(ex)})
  try:
   joined=json.loads(z.read('replay-receipt.json'));check_id(joined)
   need(z.read('workflow.txt').decode().splitlines()[:4]==['workflow_head='+HEAD,'workflow_run='+RUN,'workflow_attempt=1','workflow_ref=refs/heads/hezarfen/r32-final-browser-replay'],'exact workflow identity')
   need(joined['expectedVisibleStages']==59 and joined['expectedRawRgbaFiles']==121,'exact aggregate counts')
   need(joined['pass']==(job=='success'),'joined vs actual job')
   need(joined['inputReceiptSha256']==D(z.read('input-receipt.json')),'joined exact input bytes')
   if job=='success':need(joined['outcomes']=={'visual':'success','recovery':'success','first_resize':'success'},'all joined outcomes')
   result['joinedReceipt']=joined
  except Exception as ex:result['errors'].append({'phase':'join','error':str(ex)});joined={}
  for kind,fn in [('visual',audit_visual),('recovery',audit_recovery),('first-resize',audit_first_resize)]:
   receipt={}
   try:
    rows=manifest(z,names,kind+'/');receipt=json.loads(z.read(kind+'/receipt.json'));check_id(receipt)
    field,key= {'visual':('verifierBlob','VERIFIER_BLOB'),'recovery':('recoveryVerifierBlob','RECOVERY_VERIFIER_BLOB'),'first-resize':('firstResizeVerifierBlob','FIRST_RESIZE_VERIFIER_BLOB')}[kind]
    need(receipt[field]==PINS[key],'exact verifier blob')
    j=joined['receipts'][kind];need(j['sha256']==D(z.read(kind+'/receipt.json')),'joined receipt hash')
    if job=='success':
     expected={'visual':{'webgpu':22,'webgl2':22},'recovery':{'webgpu':5,'webgl2':4},'first-resize':{'webgl2':6}}[kind]
     need(j['pass'] is True and j['reportedPass'] is True and j['verifiedRawStages']==expected and receipt['pass'] is True and all(v=='success' for v in receipt['outcomes'].values()),'exact successful subreceipt')
     if kind=='first-resize':need(j['status']=='OBSERVED_NO_HARM' and j['barrierObserved'] is True and receipt['firstResizeDocBlob']==PINS['FIRST_RESIZE_DOC_BLOB'],'actual mandatory barrier')
    result[kind+'Receipt']={'sha256':D(z.read(kind+'/receipt.json')),'manifestRows':rows,'pass':receipt['pass'],'outcomes':receipt['outcomes'],'status':receipt.get('status')}
   except Exception as ex:result['errors'].append({'phase':kind+' receipt','error':str(ex)})
   if kind=='first-resize':
    try:result['lanes'][kind+'/webgl2']=fn(z,names,receipt)
    except Exception as ex:result['lanes'][kind+'/webgl2']={'pass':False,'errors':[{'error':str(ex)}],'rows':[]}
   else:
    for backend in ('webgpu','webgl2'):
     try:result['lanes'][kind+'/'+backend]=fn(z,names,backend,receipt.get('backends',{}).get(backend,{}))
     except Exception as ex:result['lanes'][kind+'/'+backend]={'pass':False,'errors':[{'error':str(ex)}],'rows':[]}
  # Independently decode every PNG, including partial or not-yet-accounted raw files.
  pngs=[orphan(z,n,names) for n in sorted(names) if n.endswith('.png')]
  result['allActualPngs']=pngs;result['pngDecodeExactCount']=sum(p.get('archivedGpuRgbaEqual') is True for p in pngs)
  result['acceptedStageCount']=sum(sum(row.get('independentPngDecodeExact') is True for row in lane['rows']) for lane in result['lanes'].values())
  result['rawRgbaFiles']=len([n for n in names if n.endswith('.rgba')])
  if prior_combined:
   result['priorR31VisualByteComparison']=historical_comparison(z,prior_combined,'visual','visual/')
   result['priorR31RecoveryByteComparison']=historical_comparison(z,prior_combined,'recovery','recovery/')
  if prior_first:result['priorR32FirstResizeByteComparison']=historical_comparison(z,prior_first,'first-resize','')
  result['pass']=job=='success' and not result['errors'] and joined.get('pass') is True and all(lane.get('pass') is True and not lane['errors'] for lane in result['lanes'].values()) and len(pngs)==result['pngDecodeExactCount']==result['acceptedStageCount']==59 and result['rawRgbaFiles']==121
  result['qualification']='Actual hosted software-browser replay only. Historical byte match is observational, never a broad parity or acceptance claim. No BFCache, physical GPU or timing proof.'
  return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('sha256');p.add_argument('bytes',type=int);p.add_argument('job',choices=['success','failure','cancelled']);p.add_argument('fresh',type=Path);p.add_argument('--prior-combined',type=Path);p.add_argument('--prior-first',type=Path)
 a=p.parse_args();r=audit(a.archive,a.sha256,a.bytes,a.job,a.fresh,a.prior_combined,a.prior_first)
 print(json.dumps(r,indent=2));sys.exit(0 if r['pass'] else 1)
