#!/usr/bin/env python3
"""Audit actual combined final R34 replay ZIP independently of its hosted receipts; no rendering."""
import argparse,collections,hashlib,io,json,re,stat,sys,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image

D=lambda b:hashlib.sha256(b).hexdigest()
def need(x,m):
 if not x:raise ValueError(m)

PINS={'ARCHIVE_FILE_COUNT': '116',
 'ARCHIVE_MANIFEST_COUNT': '115',
 'ARCHIVE_PATHS_SHA256': '00953a1191f2eafc9828f833f234b760b460f18b8d00088d4e02acc919750cf9',
 'BINDING_INPUT_COUNT': '208',
 'BINDING_INPUT_SHA256': '893de6b9cb8209093bdd2190688164c87e22f2cebd47f4ad93d652e4e2c13d7a',
 'BINDING_OUTPUT_COUNT': '11',
 'BINDING_SHA256': 'edbcad53f115331d41d42ce6cd57449dfe4311820106648a5097a4e523942760',
 'BOUNDARY_CODE_SHA256': '004b90c8a15bb23886f6df59f4e5d46c32d94a9e5db0bda1a8c243849290c0b6',
 'BOUND_COMMIT': 'ec776386c8eb1feddf6d395c3bf2e114313c3489',
 'BOUND_PARENT_COMMIT': '8242d5882df2ac6520b7f72a1b414643cb85cf29',
 'BOUND_PARENT_TREE': 'a44fcf06fe9c49a138d73a32ced9d1dbab61fbf1',
 'BOUND_TREE': '727e875c65cb1c00dbc0c08e90f29199ea2930cf',
 'BUILD_ARCHIVE_MANIFEST_SHA256': '8c0495bedb6224c7c45a96c3069b276e347bf448aa161f03ecd17bc09071d31c',
 'BUILD_ARTIFACT_BYTES': '4838628',
 'BUILD_ARTIFACT_ID': '17798416651',
 'BUILD_ARTIFACT_NAME': 'tria-r34-clippy-first-fresh-web',
 'BUILD_ARTIFACT_SHA256': '3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f',
 'BUILD_HELPER_PATHS_SHA256': '6812b497ac7eb2885c54ed83067dd385a9202bfb1f3c618391660073cb07ab23',
 'BUILD_HELPER_TREE': 'd6beabe9d0ea6677bdf67585bb53db7668131c10',
 'BUILD_JOB_ID': '159679240469',
 'BUILD_RUN_ATTEMPT': '1',
 'BUILD_RUN_CONCLUSION': 'success',
 'BUILD_RUN_HEAD': '66529bb8e253c9ba95014b5a9d9d3ced5c1abf61',
 'BUILD_RUN_ID': '51657766098',
 'BUILD_SOURCE_COMMIT': '9acd33ddf1dc70e30ec867e8e63b1ef7084c8d31',
 'BUILD_SOURCE_TREE': '93ee96fe46d8f3ab28f9d36acc40e5831d12ee20',
 'BUILD_TO_PARENT_DIFF_COUNT': '112',
 'BUILD_TO_PARENT_DIFF_SHA256': '1ea0149064b3f4a3ff213295fc900f7a488c3ae9811d2f4bb9bf23efbbd30f46',
 'CANVAS_DOC_BLOB': '4c5edb2a289092c00eefd790e45d480af8882e1f',
 'CANVAS_PARSER_SHA256': '689afa550a526a0a5effa4286840acabdd047691042144d03764e1e370addf05',
 'CANVAS_VERIFIER_BLOB': '295c7025962caa3c872d55a399e69c0189586e96',
 'CPU_WASM_BYTES': '1531151',
 'CPU_WASM_SHA256': '2d62d8ab31233811a8555f84112c0f3555066381a6f4f34c394fb3a3a488c625',
 'FENCE_BLOB': 'a892ff92195d409f054048dc991d1744ae55b5f5',
 'FIRST_RESIZE_DOC_BLOB': 'e32a64502fb97098651942e8b79b054c5b31c0d0',
 'FIRST_RESIZE_VERIFIER_BLOB': '7752648b36b6f347d4ab74e36cba3124d82c5935',
 'GPU_WASM_BYTES': '4686764',
 'GPU_WASM_SHA256': '376374c658ac27248e0d2b3370752ec2d7f969e4ea154812081ce1dd1930d5ff',
 'INHERITED_BINDING_INPUT_SHA256': 'dd03a5b72f237ad8c376a58390e271397328e5e03300a2e2916a34c0cbe413ad',
 'LAUNCH_BLOB': '950dd5063f6c077b1ed0f212f87172bb787b96be',
 'NPM_ARCHIVE_BYTES': '2415282',
 'NPM_ARCHIVE_SHA256': '18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15',
 'NPM_FILE_COUNT': '65',
 'NPM_PATHS_SHA256': '5419a75fa8b79c8128ddb4a2b24861e96e252daaa9553458c73ef41497a2cfe0',
 'ORBIT_CONTROLS_BLOB': '17f42897f8044c6ce11e2307c65d4d5ae2d75eae',
 'ORBIT_DOC_BLOB': 'e0816efd0a131005221d30b61c85815f15b4c9f5',
 'ORBIT_EXPECTED_FILES_JSON_SHA256': '94b0e25ef73e05881e8fea7e342559b1cedd7c52baa2e0e3dce4d6d032425e56',
 'ORBIT_PARSER_TEMPLATE_BLOB': '1d474302f71bcf845dcc14cbf56e69d4b495fba4',
 'ORBIT_PARSER_TEMPLATE_SHA256': '8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5',
 'ORBIT_REFERENCE_JSON_SHA256': '6901074b685a8493f61e2f3d048c9b3ba5e0e4e5755ef0424da657d0dc4a50fe',
 'ORBIT_RUNNER_TEMPLATE_SHA256': 'bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320',
 'ORBIT_VERIFIER_BLOB': 'ffdc023b90f5cb33c8591241d4fcfdae894c042e',
 'PACKAGE_VERSION': '1.0.0',
 'PLAYWRIGHT_VERSION': '1.62.1',
 'PYTHONDONTWRITEBYTECODE': '1',
 'RECOVERY_DOC_BLOB': 'dcda5565248ba386f021aada01be5179b4d72d11',
 'RECOVERY_VERIFIER_BLOB': '84bde0d26a346cc32abdd9dfe85edadfa0b9dc44',
 'TYPESCRIPT_VERSION': 'Version 6.0.2',
 'VERIFIER_BLOB': '1330bfbfd892afe07404536c1841d5201a816094',
 'WORKER_DOC_BLOB': '25641cdd5a197fcaa6c4da775a3ef2297cc7c960',
 'WORKER_FIXTURE_BLOB': 'a860678b160bd1ff0b0628dc7158d32d92758263',
 'WORKER_PRIOR_RGBA_SHA256': '7659e2e535150b1e922c10f0e4196b3b94a6fa14b8aed80734c53f6c7ae95738',
 'WORKER_SUCCESS_RGBA_SHA256': '5badc93b1f68aa4e5aec704b7840955677df535e3cb5fd618a7d7ad3af7dd62f',
 'WORKER_VERIFIER_BLOB': 'b17041fb51dc786cccb43de3551c221c3aeb47e6'}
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

RUN='51660237950'
HEAD='ba56a98b0eaacb8cd1614289e716ea5820a858b0'
ID_KEYS={'boundCommit':'BOUND_COMMIT','boundTree':'BOUND_TREE','bindingSha256':'BINDING_SHA256',
         'npmArchiveSha256':'NPM_ARCHIVE_SHA256','freshArtifactSha256':'BUILD_ARTIFACT_SHA256'}
INPUT_KEYS={'boundCommit':'BOUND_COMMIT','boundTree':'BOUND_TREE','buildSourceCommit':'BUILD_SOURCE_COMMIT','buildSourceTree':'BUILD_SOURCE_TREE',
 'buildRunHead':'BUILD_RUN_HEAD','buildHelperTree':'BUILD_HELPER_TREE','artifactSha256':'BUILD_ARTIFACT_SHA256','npmArchiveSha256':'NPM_ARCHIVE_SHA256',
 'bindingSha256':'BINDING_SHA256','bindingInputSha256':'BINDING_INPUT_SHA256','archivePathsSha256':'ARCHIVE_PATHS_SHA256',
 'npmPathsSha256':'NPM_PATHS_SHA256','verifierBlob':'VERIFIER_BLOB','recoveryVerifierBlob':'RECOVERY_VERIFIER_BLOB',
 'recoveryDocBlob':'RECOVERY_DOC_BLOB','firstResizeVerifierBlob':'FIRST_RESIZE_VERIFIER_BLOB','firstResizeDocBlob':'FIRST_RESIZE_DOC_BLOB','launchBlob':'LAUNCH_BLOB','fenceBlob':'FENCE_BLOB',
 'workerVerifierBlob':'WORKER_VERIFIER_BLOB','workerFixtureBlob':'WORKER_FIXTURE_BLOB','workerDocBlob':'WORKER_DOC_BLOB','boundaryCodeSha256':'BOUNDARY_CODE_SHA256',
 'boundParentCommit':'BOUND_PARENT_COMMIT','boundParentTree':'BOUND_PARENT_TREE','buildToParentDiffSha256':'BUILD_TO_PARENT_DIFF_SHA256','originalArchiveManifestSha256':'BUILD_ARCHIVE_MANIFEST_SHA256','canvasVerifierBlob':'CANVAS_VERIFIER_BLOB','canvasDocBlob':'CANVAS_DOC_BLOB','orbitVerifierBlob':'ORBIT_VERIFIER_BLOB','orbitDocBlob':'ORBIT_DOC_BLOB','orbitControlsBlob':'ORBIT_CONTROLS_BLOB'}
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
 need(D(z.read('build-to-bound-parent-paths.txt'))==PINS['BUILD_TO_PARENT_DIFF_SHA256'] and len(z.read('build-to-bound-parent-paths.txt').splitlines())==int(PINS['BUILD_TO_PARENT_DIFF_COUNT']),'exact intermediate bind paths')
 need(z.read('bound-metadata-paths.txt')==z.read('expected-bound-metadata-paths.txt')==b'M\tBUNDLE.json\nM\tCHANGELOG.md\nM\tSHA256SUMS\n','only final metadata changed')
 raw=fresh.read_bytes();need(len(raw)==int(PINS['BUILD_ARTIFACT_BYTES']) and D(raw)==PINS['BUILD_ARTIFACT_SHA256'],'original package exact SHA/size')
 with zipfile.ZipFile(io.BytesIO(raw)) as old:
  for src,dst in [('wasm/BUILD_BINDING.json','BUILD_BINDING.json'),('wasm/SOURCES.sha256','SOURCES.sha256'),
                  ('npm/web-package-report.json','npm-package-report.json'),('SHA256SUMS','fresh-archive-SHA256SUMS'),
                  ('source-commit.txt','build-source-commit.txt'),('evidence/web-binding-inventory.json','web-binding-inventory.json'),
                  ('evidence/web-inputs-before.json','web-inputs-before.json'),('evidence/ply-declarations.log','ply-declarations.log')]:
   need(old.read(src)==z.read(dst),'replay input differs from original package '+src)
  need(D(old.read('SHA256SUMS'))==PINS['BUILD_ARCHIVE_MANIFEST_SHA256'],'original archive manifest pin')
  binding=json.loads(old.read('wasm/BUILD_BINDING.json'));npm=json.loads(old.read('npm/web-package-report.json'))
  for name,row in inp['modules'].items():
   b=old.read('wasm/'+name);need(row=={'sha256':D(b),'bytes':len(b)},'exact module '+name)
  need(len(inp['modules'])==8 and inp['modules']['tria_wasm_bg.wasm']=={'sha256':PINS['CPU_WASM_SHA256'],'bytes':int(PINS['CPU_WASM_BYTES'])} and inp['modules']['tria_wasm_gpu_bg.wasm']=={'sha256':PINS['GPU_WASM_SHA256'],'bytes':int(PINS['GPU_WASM_BYTES'])},'fresh CPU/GPU exact pin')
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

def audit_worker(z,names,joined):
 p='worker/';rows=manifest(z,names,p);read=lambda n:json.loads(z.read(p+n));receipt=read('receipt.json');report=read('probe/report.json');boundary=read('boundary-receipt.json');j=joined['receipts']['worker']
 need(j['sha256']==D(z.read(p+'receipt.json')) and j['pass'] is True and j['reportedPass'] is True and j['status']=='OBSERVED_RELATIVE_WORKER_FIXED_ON_FINAL_PACKAGE','worker joined receipt')
 need(receipt['workflowRun']==RUN and receipt['workflowHead']==HEAD,'actual worker run/head')
 for key,env in [('boundCommit','BOUND_COMMIT'),('boundTree','BOUND_TREE'),('boundParentCommit','BOUND_PARENT_COMMIT'),('boundParentTree','BOUND_PARENT_TREE'),('artifactSha256','BUILD_ARTIFACT_SHA256'),('bindingSha256','BINDING_SHA256'),('npmArchiveSha256','NPM_ARCHIVE_SHA256'),('workerVerifierBlob','WORKER_VERIFIER_BLOB'),('workerFixtureBlob','WORKER_FIXTURE_BLOB'),('workerDocBlob','WORKER_DOC_BLOB'),('boundaryCodeSha256','BOUNDARY_CODE_SHA256'),('buildToParentDiffSha256','BUILD_TO_PARENT_DIFF_SHA256'),('originalArchiveManifestSha256','BUILD_ARCHIVE_MANIFEST_SHA256')]:need(receipt[key]==PINS[env],'worker exact input '+key)
 need(receipt['classificationVerified'] is True and receipt['targetPass'] is True and receipt['classification']=='OBSERVED_RELATIVE_WORKER_FIXED_ON_FINAL_PACKAGE' and receipt['installedPackageOnly'] is True and receipt['recompiledInThisJob'] is False,'actual installed final worker target')
 need(receipt['inputReceiptSha256']==D(z.read('input-receipt.json')) and receipt['rawReportSha256']==D(z.read(p+'probe/report.json')) and receipt['boundaryReceiptSha256']==D(z.read(p+'boundary-receipt.json')),'worker exact raw and input receipt hashes')
 need(all(x=='success' for x in receipt['outcomes'].values()) and int(z.read(p+'probe-exit.txt'))==receipt['probeExit']==0,'actual worker exit/outcomes')
 need(receipt['verifiedNativeControls']==3 and receipt['verifiedSDKAbsoluteWindowControls']==3 and receipt['verifiedRelativeTargets']==2 and receipt['verifiedPreAbortControl']==1 and receipt['actualRequestCount']==26 and receipt['verifiedRgbaFiles']==12 and receipt['verifiedSceneFiles']==12 and receipt['verifiedNativeSourceFiles']==3,'worker counts')
 need(report['pass'] is True and report['status']=='RELATIVE_WORKER_GREEN' and report['reached']=='verify-worker-cleanup' and not report['pageErrors'] and not report['workerErrors'],'worker actual no-error')
 fixture={'sourceSha256':'80067e33a7eed08902dd26c2474a029957aa57429a6a7262df1c1fc0ec455188','sourceBytes':1045,'meshSha256':'01b11a7117e0378bc7ea70211e19b73ea130cc6e0143cbed351f99b344f2e3bb','meshBytes':96,'pngSha256':'6a34118ba2e0bf5da5ab14cb63b121e2e8b2987a876668a9b2f9c30e1357470b','pngBytes':70};need(report['fixture']==fixture,'same original fixture')
 origin=report['origin'];w=report['worker'];win=report['window']
 need(w['workerScope'] is True and w['windowType']==w['documentType']=='undefined' and w['href']==origin+'/worker/nested/engine-worker.mjs' and w['baseURI'] is None and w['secureContext'] is True and w['moduleVersion']==PINS['PACKAGE_VERSION'],'real dedicated Worker scope')
 need(win['workerScope'] is False and win['href']==origin+'/main/index.html' and win['baseURI']==origin+'/page-base/' and win['secureContext'] is True and win['moduleVersion']==PINS['PACKAGE_VERSION'],'actual Window document base')
 def paths(name,model):
  original=('/page-base/' if name=='window-base' else '/worker/nested/')+'assets/entry.gltf?case='+name;final='/resolved/'+name+'/model.gltf'
  return [original,final]+(['/resolved/'+name+'/mesh%20data.bin?rev=1','/resolved/'+name+'/pixel.png?rev=1'] if model else [])
 requests=[];native=[];rawhash={};cases=[];prior=success=None
 for n,r in zip(('native-dot','native-root','native-absolute'),report['native'],strict=True):
  x=z.read(p+'probe/'+n+'-source.json');exp=paths(n,False)
  need(r['name']==n and r['ok'] is True and r['status']==200 and r['redirected'] and r['requestUrl']==origin+exp[0] and r['responseUrl']==origin+exp[1],'native worker relative/absolute positive')
  need(len(x)==r['sourceBytes']==1045 and D(x)==r['sourceSha256']==fixture['sourceSha256'] and [v['url'] for v in r['requests']]==exp and all(v['method']=='GET' for v in r['requests']),'native source bytes and paths')
  requests+=r['requests'];native.append(x);rawhash[n+'-source.json']=D(x)
 need(native[0]==native[1]==native[2],'all native source bytes equal')
 for name,row in zip(('absolute-object','absolute-string','window-base','worker-dot','worker-root','pre-abort'),report['models'],strict=True):
  need(row['name']==name,'worker case order');snap=[]
  for phase in ('before','after'):
   rn=name+'-'+phase+'.rgba';sn=name+'-'+phase+'.scene.json';raw=z.read(p+'probe/'+rn);scene=z.read(p+'probe/'+sn);r=row[phase]
   need(len(raw)==16384 and isinstance(json.loads(scene),dict),'worker raw exact extent/scene')
   center=list(raw[4*(32*64+32):4*(32*64+32)+4]);nonblank=4096-collections.Counter(raw[i:i+4] for i in range(0,len(raw),4))[b'\0\0\0\xff']
   need(r['pixels']=={'sha256':D(raw),'center':center,'nonBlank':nonblank} and r['sceneSha256']==D(scene) and r['prior']=='prior' and nonblank>0,'worker raw reported prior pixels')
   rawhash[rn]=D(raw);rawhash[sn]=D(scene);snap.append((raw,scene,r,center,nonblank))
  before,after=snap;need(before[3]==[0,0,0,255] and after[2]['frameCount']==before[2]['frameCount']+1,'worker physical/frame controls')
  if prior is None:prior=(before[0],before[2]['nodes'])
  need(prior==(before[0],before[2]['nodes']),'identical visible initial prior')
  if name=='pre-abort':need(row['ok'] is False and row['rejection']['name']=='AbortError' and row['requests']==row['progress']==[] and before[:2]==after[:2] and before[2]['nodes']==after[2]['nodes'],'preabort raw atomic')
  else:
   need(row['ok'] is True and row['model']=={'name':'entry.gltf','width':1,'childName':'triangle'} and after[3]==[0,0,255,255] and after[2]['nodes']>before[2]['nodes'] and after[0]!=before[0],'actual SDK relative/absolute/window imported image')
   if success is None:success=after[0]
   need(after[0]==success,'all five valid imported frames identical')
   got=[v['url'] for v in row['requests']];exp=paths(name,True);need(got[:2]==exp[:2] and sorted(got[2:])==sorted(exp[2:]) and all(v['method']=='GET' for v in row['requests']),'exact original/redirect/final sidecars')
   need(row['progress'][-1]=={'phase':'import','sourceBytes':1045,'dependencyBytes':166,'resourcesCompleted':2,'resourcesTotal':2},'exact model import progress')
  requests+=row['requests'];cases.append({'case':name,'ok':row['ok'],'rejection':row.get('rejection'),'beforeSha256':D(before[0]),'afterSha256':D(after[0]),'beforeSceneSha256':D(before[1]),'afterSceneSha256':D(after[1]),'beforeNonblank':before[4],'afterNonblank':after[4],'center':after[3],'nodes':[before[2]['nodes'],after[2]['nodes']],'frames':[before[2]['frameCount'],after[2]['frameCount']],'requests':len(row['requests']),'progress':len(row['progress'])})
 need(requests==report['requests'] and len(requests)==26,'all actual HTTP requests accounted for')
 need(D(prior[0])==receipt['priorImageSha256']==PINS['WORKER_PRIOR_RGBA_SHA256'] and D(success)==receipt['positiveImageSha256']==PINS['WORKER_SUCCESS_RGBA_SHA256'],'same prior and blue full bytes as actual original healthy controls')
 need(rawhash==receipt['verifiedRawFiles'] and len(rawhash)==27,'all 12 RGBA,12 scene,3 native source raw files')
 actual={n.removeprefix(p+'probe/') for n in names if n.startswith(p+'probe/')};need(actual==set(rawhash)|{'report.json'},'exact worker raw inventory')
 log=z.read(p+'probe.log').decode().splitlines();need([json.loads(l.split('WORKER_MODEL_URL_CASE ',1)[1]) for l in log if l.startswith('WORKER_MODEL_URL_CASE ')]==report['models'] and any(l.startswith('{"schema":1,') and json.loads(l)==report for l in log),'actual raw case log')
 need(boundary['pass'] and boundary['node']['pass'] and boundary['opaqueWorker']['pass'] and json.loads(z.read(p+'boundary-controls.log').decode())==boundary,'actual boundary receipt/log')
 bscope=boundary['opaqueWorker']['scope'];need(bscope['workerScope'] is True and bscope['href'].startswith('blob:'+boundary['origin']+'/') and bscope['documentType']==bscope['windowType']=='undefined' and bscope['baseURI'] is None and not boundary['opaqueWorker']['pageErrors'] and not boundary['opaqueWorker']['workerErrors'],'actual opaque Worker scope')
 b_requests=[];b_cases=[]
 for section,expected,prefix in ((boundary['node'],['node-no-base','node-polyfill-dot','node-polyfill-root','absolute-object','absolute-string'],'/node/'),(boundary['opaqueWorker'],['native-dot','native-root','native-absolute','sdk-dot','sdk-root','sdk-absolute-object','sdk-absolute-string'],'/opaque/')):
  need([x['name'] for x in section['cases']]==expected,'boundary exact case inventory')
  for r in section['cases']:
   n=r['name'];b_requests+=r['requests']
   if 'before' in r:
    b,a=r['before'],r['after'];need(all(b[k]==a[k] for k in ('pixels','scene','nodes')) and a['frame']==b['frame']+1 and r['progress']==[],'boundary atomic scene/image/nodes')
   if n=='native-absolute':need(r['status']==404 and r['requests']==[{'method':'GET','url':prefix+n+'.gltf'}],'actual native local 404')
   elif 'absolute' in n:need(r['error']['name']=='Error' and 'answered 404' in r['error']['message'] and r['requests']==[{'method':'GET','url':prefix+n+'.gltf'}],'actual SDK local 404 retrieval')
   else:need(r['error']['name']=='TypeError' and re.search('URL',r['error']['message'],re.I) and not r['requests'],'actual no ambient/opaque relative TypeError')
   b_cases.append({'name':n,'error':r.get('error'),'status':r.get('status'),'requests':r['requests'],'before':r.get('before'),'after':r.get('after')})
 need(b_requests==boundary['requests'] and len(b_requests)==5==receipt['actualBoundaryRequestCount'] and len(b_cases)==12==receipt['verifiedBoundaryCases'],'all actual boundary HTTP controls')
 return {'pass':True,'receiptSha256':D(z.read(p+'receipt.json')),'reportSha256':D(z.read(p+'probe/report.json')),'boundaryReceiptSha256':D(z.read(p+'boundary-receipt.json')),'manifestRows':rows,'browser':report['browser'],'workerScope':w,'windowScope':win,'cases':cases,'nativeControls':3,'sdkControls':3,'relativeTargets':2,'preabortControls':1,'requests':len(requests),'rawRgbaFiles':12,'sceneFiles':12,'nativeSourceFiles':3,'priorSha256':D(prior[0]),'positiveSha256':D(success),'allRawHashes':rawhash,'boundaryCases':b_cases,'boundaryRequests':len(b_requests),'opaqueScope':bscope,'qualification':'Actual final installed package, CPU worker image and distinct native HTTP boundary checks; not worker GPU renderer evidence.'}

def audit_canvas(z,names,joined):
 p='canvas/';read=lambda n:json.loads(z.read(n));receipt=read('canvas-receipt.json');report=read(p+'report.json')
 j=joined['receipts']['canvas'];need(j['pass'] and j['targetPass'] and j['classification']=='OBSERVED_NO_HARM' and j['sha256']==D(z.read('canvas-receipt.json')),'joined final canvas')
 need(receipt['workflowRun']==RUN and receipt['workflowHead']==HEAD,'final canvas actual run')
 for k,v in [('boundCommit','BOUND_COMMIT'),('boundTree','BOUND_TREE'),('artifactSha256','BUILD_ARTIFACT_SHA256'),('bindingSha256','BINDING_SHA256'),('npmArchiveSha256','NPM_ARCHIVE_SHA256'),('canvasVerifierBlob','CANVAS_VERIFIER_BLOB'),('canvasDocBlob','CANVAS_DOC_BLOB')]:need(receipt[k]==PINS[v],'canvas '+k)
 need(receipt['inputReceiptSha256']==D(z.read('input-receipt.json')) and receipt['rawReportSha256']==D(z.read(p+'report.json')),'canvas input and report raw SHA')
 need(receipt['classificationVerified'] is True and receipt['targetPass'] is True and receipt['classification']=='OBSERVED_NO_HARM' and receipt['probeExit']==int(z.read('canvas.exit'))==0 and all(v=='success' for v in receipt['outcomes'].values()),'actual final canvas green')
 need(report['status']=='OBSERVED_NO_HARM' and report['pass'] is True and not report['pageErrors'] and report['profile']=='default' and report['mode']=='headless' and '--use-angle=swiftshader' in report['flags'],'actual native canvas profile')
 rows=[];rgba_hash={};scene_hash={};reference='b8b3ee74bf0b8f2881521ee85e33eefde07750f4d1f9a04936898a5eb6e15fcb';scene='3f9533493c024b808044c5b7795f8c2402b7d1cb34a2edbb6596736cd5f66788'
 need([m['module'] for m in report['modules']]==['cpu','gpu-entry-cpu'],'both actual CPU entries')
 def pic(stem,w,h,counts):
  b=z.read(p+stem+'.rgba');a=collections.Counter(b[i:i+4].hex() for i in range(0,len(b),4))
  need(len(b)==w*h*4 and a==counts,stem+' actual full RGBA colors')
  rgba_hash[stem+'.rgba']=D(b);return D(b)
 for m in report['modules']:
  prefix=m['module'];raw={}
  for n in ('reference','validInitial','validFinal'):
   need(pic(prefix+'-'+n,64,64,{'000000ff':3840,'0000ffff':256})==reference,'exact valid reference')
  for case,wh in [('changed',(97,65)),('same',(64,64))]:
   row=m[case];need(row['error']=={'name':'Error','message':'Failed to acquire 2D blit context','code':None} and row['twoDContextNull'] is True,'specific rejected incompatible target')
   need('WebGL 2' in row['adapter']['version'] and 'SwiftShader' in row['adapter']['unmaskedRenderer'],'actual native software GL2')
   h={}
   for phase in ('before','after','recovered'):
    q=row[phase];need((q['width'],q['height'])==wh==(q['bufferWidth'],q['bufferHeight']) and q['webgl2'] and q['sameContext'] and not q['lost'] and q['error']==0 and q['alpha'] and q['preserveDrawingBuffer'],'native identity, extent, health')
    need(q['engine']=={'width':64,'height':64,'nodes':1,'frameCount':2,'sceneSha256':scene},'no CPU frame or scene change')
    h[phase]=pic(prefix+'-'+case+'-'+phase,*wh,{'00ff00ff' if phase=='recovered' else 'ff0000ff':wh[0]*wh[1]})
    need(h[phase]==q['picture']['sha256'],'actual native picture SHA')
   need(h['before']==h['after'],'exact no-harm byte equality');raw[case]={'extent':wh,'beforeSha256':h['before'],'afterSha256':h['after'],'recoveredSha256':h['recovered'],'frameCounts':[2,2]}
  for phase,extent,frames in [('validInitial',[97,65],(1,2)),('validFinal',[64,64],(2,3))]:
   v=m[phase];need(v['error'] is None and v['contextSame'] and v['before']['canvas']==extent and v['after']['canvas']==[64,64] and (v['before']['engine']['frameCount'],v['after']['engine']['frameCount'])==frames and v['picture']['sha256']==reference,'actual valid blits unchanged')
  scenes=[n for n in names if n.startswith(p+prefix+'-') and n.endswith('.scene.json')]
  need(len(scenes)==11,'canvas scene inventory')
  for n in scenes:
   raw_scene=z.read(n);need(D(raw_scene)==scene and isinstance(json.loads(raw_scene),dict),'actual canvas scene bytes')
   scene_hash[n.removeprefix(p)]=D(raw_scene)
  rows.append({'module':prefix,'nativeCases':raw,'validFramePairs':[[1,2],[2,3]],'sceneSha256':scene,'referenceSha256':reference})
 need(len(rgba_hash)==18 and len(scene_hash)==22 and set(n.removeprefix(p) for n in names if n.startswith(p))==set(rgba_hash)|set(scene_hash)|{'report.json'},'exact canvas files')
 need(receipt['rawRgbaSha256']==rgba_hash and receipt['sceneSha256']==scene_hash and receipt['verifiedValid2DBlits']==receipt['verifiedIncompatibleTargets']==receipt['verifiedNativeRecoveryControls']==4,'actual canvas receipt raw inventory')
 log=z.read('canvas.log').decode().splitlines();need([json.loads(x.split('CPU_CANVAS_CASE ',1)[1]) for x in log if x.startswith('CPU_CANVAS_CASE ')]==report['modules'],'actual raw canvas case log')
 need(json.loads(next(l for l in reversed(log) if l.strip()))=={'status':report['status'],'pass':report['pass'],'classifications':report['classifications']},'actual canvas final log')
 return {'pass':True,'receiptSha256':D(z.read('canvas-receipt.json')),'reportSha256':D(z.read(p+'report.json')),'browser':report['browser'],'rows':rows,'rawRgbaFiles':18,'sceneFiles':22,'allRawHashes':rgba_hash,'allSceneHashes':scene_hash}

def audit_orbit_join(z,names,joined,fresh):
 # Raw top-level truth and exact pre-runtime provenance. A separate, independently
 # authored orbit event auditor checks every case's entire trusted event trace.
 p='orbit/';read=lambda n:json.loads(z.read(p+n));j=joined['receipts']['orbit'];r=read('receipt.json');a=read('adapter-receipt.json');report=read('probe/report.json');ref=read('reference.json');expected=read('expected-files.json')
 need(j['pass'] and j['targetPass'] and j['classification']=='no_gap_observed' and j['sha256']==D(z.read(p+'receipt.json')) and j['adapterSha256']==D(z.read(p+'adapter-receipt.json')),'final joined orbit')
 need(r['classificationVerified'] is True and r['targetPass'] is True and r['classification']=='no_gap_observed' and r['originalExit']==int(z.read(p+'probe-exit.txt'))==0 and report['status']=='ORBIT_CAPTURE_RELEASED' and report['pass'] is True,'actual final orbit exit and green')
 need(a['boundCommit']==PINS['BOUND_COMMIT'] and a['boundTree']==PINS['BOUND_TREE'] and a['artifactSha256']==PINS['BUILD_ARTIFACT_SHA256'] and a['npmArchiveSha256']==PINS['NPM_ARCHIVE_SHA256'] and a['bindingSha256']==PINS['BINDING_SHA256'],'actual final provenance')
 need(a['verifiedMembers']==65 and a['countSubstitutions']==0 and a['bindingInputs']==208 and a['bindingOutputs']==11 and a['recompiledInThisJob'] is False,'actual no recompile and no numeric adaptation')
 need(a['originalRunnerSha256']==a['restoreRunnerSha256']==PINS['ORBIT_RUNNER_TEMPLATE_SHA256'] and a['originalParserSha256']==a['restoreParserSha256']==PINS['ORBIT_PARSER_TEMPLATE_SHA256'],'actual inverse exact source proof receipt')
 need(a['adaptedRunnerSha256']==D(z.read(p+'adapted-runner.cjs')) and a['adaptedParserSha256']==D(z.read(p+'adapted-parser.py')),'exact actual adapted sources')
 need(a['referenceSha256']==D(z.read(p+'reference.json'))==PINS['ORBIT_REFERENCE_JSON_SHA256'] and a['expectedFilesSha256']==D(z.read(p+'expected-files.json'))==PINS['ORBIT_EXPECTED_FILES_JSON_SHA256'],'pre-runtime externally pinned reference and expected files')
 need(a['reference']==ref==r['reference']==report['reference'] and a['expectedFiles']==expected==report['files'] and len(expected)==12,'exact shared provenance and observed members')
 with zipfile.ZipFile(fresh) as pkg:
  import tarfile
  npm=json.loads(pkg.read('npm/web-package-report.json'));m={x['path']:{'bytes':x['bytes'],'sha256':x['sha256']} for x in npm['files']};need(len(m)==65,'fresh npm inventory')
  tb=pkg.read('npm/'+npm['archive']);need(D(tb)==PINS['NPM_ARCHIVE_SHA256'],'original actual npm bytes')
  with tarfile.open(fileobj=io.BytesIO(tb),mode='r:gz') as t:
   real={}
   for item in t.getmembers():
    if item.isdir():continue
    need(item.isfile() and item.name.startswith('package/'),'npm safe member');n=item.name.removeprefix('package/');need(n not in real,'duplicate npm path')
    b=t.extractfile(item).read();real[n]={'bytes':len(b),'sha256':D(b)}
   need(real==m and all(real[n]==v for n,v in expected.items()),'independent actual fresh npm 65 + final orbit12 bytes')
 need(report['controlsIdentity']=={'sourceBlob':PINS['ORBIT_CONTROLS_BLOB'],'expectedControlsBlob':PINS['ORBIT_CONTROLS_BLOB'],'expectedDistControlsSha256':expected['dist/controls.js']['sha256']},'same fresh source and emitted controls')
 need(r['actualCases']==10 and r['heldTargets']==8 and r['independentControls']==2 and r['exactFiles']==11 and len(report['rows'])==10,'actual orbit inventory')
 expected_names=[(ent,c) for ent in ('cpu','asset-module') for c in ('rejected-replacement-normal-up','explicit-dispose','different-element-replacement','same-element-replacement','engine-dispose')]
 need([(x['entry'],x['name']) for x in report['rows']]==expected_names,'exact actual case order')
 rr=[];raw_hash={}
 for q in report['rows']:
  n=q['entry']+'-'+q['name']+'.json';b=z.read(p+'probe/'+n);need(json.loads(b)==q and q['completed'] is True and not q['pageErrors'],'actual case raw and complete');raw_hash[n]=D(b)
  healthy=q['name']=='rejected-replacement-normal-up';wanted={'A':healthy,'B':False}
  need(q['outcome']==('healthy-rejected-replacement' if healthy else 'released-before-up') and q['immediate']['captures']==wanted and q['cross']['after']['captures']==wanted,'actual held capture')
  moves=[x for x in q['cross']['events'] if x['type']=='pointermove']
  need(len(moves)==1 and moves[0]['trusted'] is True and moves[0]['pointerType']=='mouse' and moves[0]['buttons']==1 and moves[0]['hit']=='B' and moves[0]['target']==('A' if healthy else 'B'),'actual pre-up physical move and target')
  need(len(q['rawTrace'])==15 and all(x['trusted'] is True for x in q['rawTrace']),'all actual raw events trusted')
  rr.append({'entry':q['entry'],'name':q['name'],'outcome':q['outcome'],'immediate':wanted,'physicalHit':moves[0]['hit'],'actualTarget':moves[0]['target'],'traceEvents':len(q['rawTrace']),'sha256':D(b)})
 raw_hash['report.json']=D(z.read(p+'probe/report.json'));need(raw_hash==r['fileSha256'],'all eleven actual orbit file hashes')
 need(set(n.removeprefix(p+'probe/') for n in names if n.startswith(p+'probe/'))==set(raw_hash),'exact raw orbit inventory')
 return {'pass':True,'receiptSha256':D(z.read(p+'receipt.json')),'adapterReceiptSha256':D(z.read(p+'adapter-receipt.json')),'browser':report['browser'],'actualCases':10,'heldTargetsReleased':8,'healthyControls':2,'rawFiles':11,'cases':rr,'frameScope':'Actual CPU SDK held-pointer input and camera, no GPU renderer. Separate event auditor validates complete trace.'}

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
   need(z.read('workflow.txt').decode().splitlines()[:4]==['workflow_head='+HEAD,'workflow_run='+RUN,'workflow_attempt=1','workflow_ref=refs/heads/hezarfen/r34-final-browser-replay'],'exact workflow identity')
   need(joined['expectedVisibleStages']==59 and joined['expectedRawRgbaFiles']==151 and joined['expectedCanvasRgbaFiles']==18 and joined['expectedCanvasSceneFiles']==22 and joined['expectedOrbitCases']==10 and joined['expectedOrbitHeldTargets']==8 and joined['expectedWorkerSceneFiles']==12 and joined['expectedWorkerNativeSources']==3 and joined['expectedWorkerBoundaryCases']==12,'exact aggregate counts')
   need(joined['pass']==(job=='success'),'joined vs actual job')
   need(joined['inputReceiptSha256']==D(z.read('input-receipt.json')),'joined exact input bytes')
   if job=='success':need(joined['outcomes']=={'visual':'success','recovery':'success','first_resize':'success','worker':'success','canvas':'success','orbit_prepare':'success','orbit_run':'success','orbit':'success'} and joined['verifiedInstalledMembersAfterAllLanes']==65,'all joined outcomes')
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
  try:result['worker']=audit_worker(z,names,joined)
  except Exception as ex:result['worker']={'pass':False,'error':str(ex)};result['errors'].append({'phase':'worker','error':str(ex)})
  try:result['canvas']=audit_canvas(z,names,joined)
  except Exception as ex:result['canvas']={'pass':False,'error':str(ex)};result['errors'].append({'phase':'canvas','error':str(ex)})
  try:result['orbit']=audit_orbit_join(z,names,joined,fresh)
  except Exception as ex:result['orbit']={'pass':False,'error':str(ex)};result['errors'].append({'phase':'orbit','error':str(ex)})
  # Independently decode every PNG, including partial or not-yet-accounted raw files.
  pngs=[orphan(z,n,names) for n in sorted(names) if n.endswith('.png')]
  result['allActualPngs']=pngs;result['pngDecodeExactCount']=sum(p.get('archivedGpuRgbaEqual') is True for p in pngs)
  result['acceptedStageCount']=sum(sum(row.get('independentPngDecodeExact') is True for row in lane['rows']) for lane in result['lanes'].values())
  result['rawRgbaFiles']=len([n for n in names if n.endswith('.rgba')])
  if prior_combined:
   result['priorR33VisualByteComparison']=historical_comparison(z,prior_combined,'visual','visual/')
   result['priorR33RecoveryByteComparison']=historical_comparison(z,prior_combined,'recovery','recovery/')
   result['priorR33FirstResizeByteComparison']=historical_comparison(z,prior_combined,'first-resize','first-resize/')
   result['priorR33WorkerByteComparison']=historical_comparison(z,prior_combined,'worker','worker/')
  if prior_first:result['priorR33FirstResizeByteComparison']=historical_comparison(z,prior_first,'first-resize','')
  result['pass']=job=='success' and not result['errors'] and joined.get('pass') is True and all(lane.get('pass') is True and not lane['errors'] for lane in result['lanes'].values()) and len(pngs)==result['pngDecodeExactCount']==result['acceptedStageCount']==59 and result['rawRgbaFiles']==151 and result.get('worker',{}).get('pass') is True and result.get('canvas',{}).get('pass') is True and result.get('orbit',{}).get('pass') is True
  result['qualification']='Actual hosted software-browser replay only. Historical byte match is observational, never a broad parity or acceptance claim. Worker CPU images and Node/opaque URL boundary controls are independent of GPU presentation. No worker GPU renderer, BFCache, physical GPU or timing proof.'
  return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('sha256');p.add_argument('bytes',type=int);p.add_argument('job',choices=['success','failure','cancelled']);p.add_argument('fresh',type=Path);p.add_argument('--prior-combined',type=Path);p.add_argument('--prior-first',type=Path)
 a=p.parse_args();r=audit(a.archive,a.sha256,a.bytes,a.job,a.fresh,a.prior_combined,a.prior_first)
 print(json.dumps(r,indent=2));sys.exit(0 if r['pass'] else 1)
