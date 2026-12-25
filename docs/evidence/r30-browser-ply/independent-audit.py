#!/usr/bin/env python3
"""Read-only independent audit of actual R30 PLY browser artifact; not a renderer."""
import hashlib,io,json,sys,zipfile,stat,re
from pathlib import Path,PurePosixPath
from PIL import Image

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
PINS={'boundCommit':'8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9','boundTree':'c7677939335651373fbabb54dfa66cfa505ea697',
 'buildSourceCommit':'12480113842e2fc53a88d96aa76bfde30dd6ecb4','buildSourceTree':'47a10384598e4c01de6fca2734c42448703db6f1',
 'buildRunHead':'60ddb7a24486cd562842476163e4e5892b640f51','buildHelperTree':'36bf23c8271686d65c04c4f1cf7e0b7d227e0ee3',
 'buildRunId':51611617510,'buildJobId':159525035444,'artifactId':17777869713,
 'artifactSha256':'efe9f523321a638ed23455b4bc4e77ca1236c0ca9b635ed960332eee1e8260bf',
 'npmArchiveSha256':'2e32296bc792fcb596745695353a5c5053920a909a2fcf22c54ddfffa44674a1',
 'bindingSha256':'d34913982868b974fb051589db9eeb5f2cc074b82e7dbac1494c02b1c5fe36e0',
 'bindingInputSha256':'1b17f0ed6db8f717a5c82ec480d7b05dd6a6eef1175dbebe61adc01f081449a3',
 'bindingInputs':208,'bindingOutputs':11,'archiveManifestFiles':54,'npmFiles':61,
 'verifierBlob':'1330bfbfd892afe07404536c1841d5201a816094','launchBlob':'950dd5063f6c077b1ed0f212f87172bb787b96be','fenceBlob':'a892ff92195d409f054048dc991d1744ae55b5f5'}
MODULES={'tria_wasm_bg.wasm':{'bytes':1520349,'sha256':'b91b0bde260919ba9fe394b7c8085ebd08f83ed9853f9fc42064248b60ce1379'},
 'tria_wasm_gpu_bg.wasm':{'bytes':4668438,'sha256':'b6fd0c2c0ff9aca54b097cfe1b4d4b54cb61ca09758a1570db250d0414af4e5d'}}
digest=lambda b:hashlib.sha256(b).hexdigest()
def need(ok,message):
 if not ok:raise ValueError(message)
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

def audit(archive,sha,expected_job):
 raw=archive.read_bytes();need(digest(raw)==sha,'outer ZIP SHA mismatch')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  filenames=[];fold=set()
  for entry in z.infolist():
   n=entry.filename.rstrip('/') if entry.is_dir() else entry.filename
   p=PurePosixPath(n)
   need(bool(p.parts) and str(p)==n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and n.casefold() not in fold,'unsafe/duplicate ZIP path '+n)
   fold.add(n.casefold());need(stat.S_IFMT(entry.external_attr>>16) in (0,stat.S_IFDIR if entry.is_dir() else stat.S_IFREG),'unsafe ZIP type '+n)
   if not entry.is_dir():filenames.append(n)
  need(sum(x.file_size for x in z.infolist() if not x.is_dir())<=128*1024*1024,'ZIP size cap')
  need(z.testzip() is None,'ZIP CRC')
  manifest={}
  for line in z.read('SHA256SUMS').decode().splitlines():
   m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line);need(m and m[2] not in manifest,'manifest duplicate/invalid row')
   manifest[m[2]]=m[1]
  need(set(manifest)==set(filenames)-{'SHA256SUMS'},'manifest/file set mismatch')
  for n,h in manifest.items():need(digest(z.read(n))==h,'manifest SHA '+n)
  load=lambda n:json.loads(z.read(n))
  receipt=load('receipt.json')
  need(receipt['workflowRun']=='51613935902' and receipt['workflowHead']=='bc7f4dac50be1822866c52ffe20552fc988d0b81','wrong actual workflow run/head')
  need(receipt['boundCommit']==PINS['boundCommit'] and receipt['boundTree']==PINS['boundTree'] and receipt['freshArtifactSha256']==PINS['artifactSha256'],'wrong bound artifact receipt')
  need(receipt['expectedStagesPerBackend']==22,'wrong stage count')
  need(receipt['pass']==(expected_job=='success'),'receipt vs observed actual job outcome')
  input_ok=False
  if 'input-receipt.json' in filenames:
   inp=load('input-receipt.json')
   for k,v in PINS.items():need(inp[k]==v,'input pin '+k)
   for k,v in MODULES.items():need(inp['modules'][k]==v,'module pin '+k)
   need(inp['freshBuildReceipt'] is True and inp['recompiledInThisJob'] is False,'wrong fresh/no rebuild receipt')
   input_ok=True
  elif expected_job=='success':raise ValueError('missing actual input receipt')
  full=receipt['pass'] is True
  results={}
  for backend in ('webgpu','webgl2'):
   folder=backend+'/'+backend+'-';name=folder+'report.json'
   result={'reported':name in filenames,'exit':None,'validatedRawStages':0,'stageErrors':[],'stageRows':[]}
   results[backend]=result
   if backend+'.exit' in filenames:result['exit']=int(z.read(backend+'.exit').decode())
   if name not in filenames:
    need(not full,'missing success report '+backend)
    result['orphanRawFiles']=[n for n in filenames if n.startswith(backend+'/')]
    continue
   report=load(name)
   result.update(passReported=report.get('pass'),reportedError=report.get('error'),browser=report.get('browser'),profile=report.get('profile'),mode=report.get('mode'),diagnostics=report.get('diagnostics'))
   need(report['backend']==backend,'wrong backend '+backend)
   n=len(report['stages']);need(n<=22 and [x['stage'] for x in report['stages']]==STAGES[:n],'invalid stage prefix '+backend)
   if full:need(report.get('pass') is True and n==22 and result['exit']==0,'success incomplete '+backend)
   rows=[]
   for i,frame in enumerate(report['stages']):
    stage=frame['stage'];stem=folder+stage
    need(frame['backend']==backend and frame['after']==frame['before']+2 and frame['before']==frame['applied']['telemetry']['frame_count'],'telemetry/backend '+backend+' '+stage)
    need(frame['applied']['telemetry']['splats']==(0 if stage in ('blank','empty') else 1),'resident count '+backend+' '+stage)
    if i:need(frame['before']==report['stages'][i-1]['after'],'unexpected between-frame draw '+stage)
    need(frame.get('stats') is not None,'missing actual GPU stats '+stage)
    need(('WebGPU' if backend=='webgpu' else 'WebGL2') in frame['label'],'actual backend label '+stage)
    row={'stage':stage,'before':frame['before'],'after':frame['after'],'resident':frame['applied']['telemetry']['splats'],'degree':frame['applied']['degree']}
    for kind in ('cpu','gpu'):
     data=z.read(stem+'-'+kind+'.rgba');need(len(data)==65*65*4,'RGBA size '+stem)
     h=digest(data);p=samples(data);blank=count(data)
     need(h==frame[kind]['rgbaSha256'] and p==frame[kind]['pixels'] and blank==frame[kind]['nonBlankPixels'],'raw RGBA/report mismatch '+stem+' '+kind)
     row[kind]={'hash':h,'samples':p,'nonBlankPixels':blank}
     try:stage_check(stage,data)
     except ValueError as ex:result['stageErrors'].append({'stage':stage,'kind':kind,'error':str(ex)})
    png=z.read(stem+'.png');need(digest(png)==frame['gpu']['pngSha256'],'PNG hash '+stem)
    with Image.open(io.BytesIO(png)) as im:
     need(im.format=='PNG' and im.size==(65,65),'PNG format/physical '+stem)
     decoded=im.convert('RGBA').tobytes()
    need(digest(decoded)==row['gpu']['hash'] and decoded==z.read(stem+'-gpu.rgba'),'independent PNG decode mismatch '+stem)
    row['gpu']['pngSha256']=digest(png);rows.append(row)
   result['stageRows']=rows;result['validatedRawStages']=len(rows);result['firstFrame']=rows[0]['before'] if rows else None;result['lastFrame']=rows[-1]['after'] if rows else None
   complete=n==22
   for kind in ('cpu','gpu'):
    try:result[kind+'Relations']=relation_checks(rows,kind,complete)
    except ValueError as ex:result['stageErrors'].append({'kind':kind,'error':str(ex)})
   if full:
    need(not result['stageErrors'],'independent stage/relations '+backend+': '+str(result['stageErrors']))
    need(report['diagnostics']['firstError'] is None and report['diagnostics']['firstLoss'] is None,'device diagnostic '+backend)
    need(receipt['backends'][backend]['pass'] is True and receipt['backends'][backend]['verifiedRawStages']==22,'receipt backend '+backend)
    if backend=='webgpu':
     need(report['profile']=='software-vulkan-headful' and report['mode']=='headful-x11' and report['headless'] is False and '--ozone-platform=x11' in report['flags'] and '--disable-vulkan-surface' not in report['flags'] and report['diagnostics']['deviceCount']>=1,'WebGPU profile')
    else:need(report['profile']=='default' and report['mode']=='headless' and report['headless'] is True and '--use-angle=swiftshader' in report['flags'],'GL2 profile')
   result['centers']={r['stage']:{k:r[k]['samples'][0] for k in ('cpu','gpu')} for r in rows}
  cpu_matches=[]
  if results['webgpu']['stageRows'] and results['webgl2']['stageRows']:
   a={x['stage']:x['cpu']['hash'] for x in results['webgpu']['stageRows']};b={x['stage']:x['cpu']['hash'] for x in results['webgl2']['stageRows']}
   cpu_matches=[k for k in a if k in b and a[k]==b[k]]
  return {'archiveSha256':sha,'archiveBytes':len(raw),'manifestFiles':len(manifest),'zipFiles':len(filenames),'pillowVersion':Image.__version__,'jobOutcome':expected_job,'receiptPass':full,
          'inputReceiptVerified':input_ok,'backendResults':results,'cpuCrossLaneIdenticalStages':cpu_matches,'qualification':'Actual artifact audit, CPU/GPU PNG evidence in hosted software browser only; no physical GPU or timing claim.'}
if __name__=='__main__':
 p=Path(sys.argv[1]);expected_sha=sys.argv[2];job=sys.argv[3]
 need(job in ('success','failure'),'expected actual job conclusion')
 report=audit(p,expected_sha,job)
 print(json.dumps(report,indent=2))
