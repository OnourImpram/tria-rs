#!/usr/bin/env python3
"""Independent offline audit of the actual R31 recovery artifact; preserves red results."""
import hashlib,io,json,re,stat,sys,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image
D=lambda b:hashlib.sha256(b).hexdigest()
PLAN={
 'webgpu':[('initial','original',65,65,0,2,1,3,137),('same-size-restored','original',65,65,3,5,1,3,137),
           ('resized-reprojected','original',97,65,5,7,1,3,211),('fresh-reference','fresh-reference',97,65,0,2,1,3,211),
           ('returned-original','original',65,65,7,9,1,3,137)],
 'webgl2':[('initial','original',65,65,0,2,1,3,137),('restored-blank','original',97,65,3,5,1,1,None),
           ('replacement-projected','original',97,65,5,7,1,1,153),('import-retired','original',97,65,7,9,0,0,None)]}
PINS={'boundCommit':'8a15dc8e8f639b41ebd7b7a6259104af2d0b24c9','boundTree':'c7677939335651373fbabb54dfa66cfa505ea697',
 'testSourceCommit':'c8966f22a294a7d765c00b18971dfbee6ca65938','testSourceTree':'ce62d788022023daa49bf75feb0e3b570a6bd4e2',
 'recoveryVerifierBlob':'84bde0d26a346cc32abdd9dfe85edadfa0b9dc44','recoveryDocBlob':'71bdbc3d679af18fe8654f23033d47261a185828',
 'buildRunId':51611617510,'buildJobId':159525035444,'artifactId':17777869713,'artifactSha256':'efe9f523321a638ed23455b4bc4e77ca1236c0ca9b635ed960332eee1e8260bf',
 'npmArchiveSha256':'2e32296bc792fcb596745695353a5c5053920a909a2fcf22c54ddfffa44674a1',
 'bindingSha256':'d34913982868b974fb051589db9eeb5f2cc074b82e7dbac1494c02b1c5fe36e0','bindingInputSha256':'1b17f0ed6db8f717a5c82ec480d7b05dd6a6eef1175dbebe61adc01f081449a3',
 'bindingInputs':208,'bindingOutputs':11,'archiveManifestFiles':54,'npmFiles':61,'recompiledInThisJob':False}
def need(x,m):
 if not x:raise ValueError(m)
def picture(raw,w,h):
 need(len(raw)==w*h*4,'raw physical size mismatch')
 p=4*((h//2)*w+w//2)
 return {'sha256':D(raw),'nonBlank':sum(raw[i:i+4]!=b'\0\0\0\xff' for i in range(0,len(raw),4)),'center':list(raw[p:p+4])}
def pngdecode(raw):
 with Image.open(io.BytesIO(raw)) as im:
  need(im.format=='PNG','not actual PNG')
  w,h=im.size;return w,h,im.convert('RGBA').tobytes()
def audit(path,sha,job):
 raw=path.read_bytes();need(D(raw)==sha,'outer ZIP SHA')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  names=[];fold=set()
  for member in z.infolist():
   n=member.filename.rstrip('/') if member.is_dir() else member.filename;p=PurePosixPath(n)
   need(bool(p.parts) and str(p)==n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and n.casefold() not in fold,'unsafe/duplicate ZIP path')
   fold.add(n.casefold());need(stat.S_IFMT(member.external_attr>>16) in (0,stat.S_IFDIR if member.is_dir() else stat.S_IFREG),'unsafe ZIP type')
   if not member.is_dir():names.append(n)
  need(sum(m.file_size for m in z.infolist() if not m.is_dir())<=64*1024*1024,'archive size cap')
  need(z.testzip() is None,'CRC')
  manifest={}
  for row in z.read('SHA256SUMS').decode().splitlines():
   m=re.fullmatch(r'([0-9a-f]{64})  (.+)',row);need(m and m[2] not in manifest,'manifest duplicate/invalid');manifest[m[2]]=m[1]
  need(set(manifest)==set(names)-{'SHA256SUMS'},'manifest/inventory mismatch')
  for n,h in manifest.items():need(D(z.read(n))==h,'manifest hash '+n)
  load=lambda n:json.loads(z.read(n))
  receipt=load('receipt.json')
  need(receipt['workflowRun']=='51618612137' and receipt['workflowHead']=='34803d9e81bc0d1e85b9822925399f9b1f1ea44a','wrong actual run')
  need(receipt['boundR30Commit']==PINS['boundCommit'] and receipt['testSourceCommit']==PINS['testSourceCommit'] and receipt['recoveryVerifierBlob']==PINS['recoveryVerifierBlob'],'wrong source pins')
  result={'archiveBytes':len(raw),'archiveSha256':sha,'zipFiles':len(names),'manifestRows':len(manifest),'jobConclusion':job,'receiptPass':receipt['pass'],'outcomes':receipt['outcomes'],'inputVerified':False,'backends':{},'errors':[]}
  if receipt['pass']!=(job=='success'):result['errors'].append('job and wrapper receipt differ')
  if 'input-receipt.json' in names:
   inp=load('input-receipt.json')
   need(all(inp.get(k)==v for k,v in PINS.items()),'fresh product/test input receipt mismatch')
   need(inp['freshBuildReceipt'] is True and inp['modules']['tria_wasm_bg.wasm']=={'bytes':1520349,'sha256':'b91b0bde260919ba9fe394b7c8085ebd08f83ed9853f9fc42064248b60ce1379'} and inp['modules']['tria_wasm_gpu_bg.wasm']=={'bytes':4668438,'sha256':'b6fd0c2c0ff9aca54b097cfe1b4d4b54cb61ca09758a1570db250d0414af4e5d'},'exact CPU/GPU module or fresh flag mismatch')
   result['inputVerified']=True
  elif job=='success':result['errors'].append('successful job missing input receipt')
  for backend,expected in PLAN.items():
   prefix=backend+'/'+backend+'-';name=prefix+'recovery-report.json'
   b={'exit':None,'reportPresent':name in names,'frames':[],'orphanPngs':[],'errors':[]}
   result['backends'][backend]=b
   if backend+'.exit' in names:b['exit']=int(z.read(backend+'.exit').decode())
   if name not in names:
    b['classification']='stage never reached or report unavailable';continue
   report=load(name);b.update(reportedPass=report.get('pass'),reportedError=report.get('error'),reached=report.get('reached'),profile=report.get('profile'),mode=report.get('mode'),browser=report.get('browser'))
   rows=report.get('frames',[]);seen=set()
   if report['backend']!=backend:b['errors'].append('wrong forced backend report')
   if [r['name'] for r in rows]!=[x[0] for x in expected[:len(rows)]]:b['errors'].append('stage order/count mismatch')
   for i,frame in enumerate(rows):
    n=frame['name'];stem=prefix+n;seen.add(stem+'.png')
    row={'stage':n,'reported':{k:frame.get(k) for k in ['owner','width','height','before','after','resident','degree','backend','label','fence']}}
    b['frames'].append(row)
    try:
     stage,owner,w,h,before,after,resident,degree,red=expected[i]
     need((frame['name'],frame['owner'],frame['width'],frame['height'],frame['before'],frame['after'],frame['resident'],frame['degree'])==(stage,owner,w,h,before,after,resident,degree),'stage telemetry mismatch')
     need(frame['backend']==backend and frame['fence']==backend and frame['stats'] is not None,'wrong forced fence/stats')
     for kind in ('cpu','gpu'):
      rgba=z.read(stem+'-'+kind+'.rgba');checked=picture(rgba,w,h)
      need(all(checked[k]==frame[kind][k] for k in checked),'raw '+kind+' report mismatch')
      row[kind]=checked
      if red is None:need(checked['nonBlank']==0,'nonblack '+kind+' clear witness')
      else:need(checked['nonBlank']>0 and all(abs(a-b)<=5 for a,b in zip(checked['center'],[red,179,179,255])),'analytic '+kind+' center mismatch')
     png=z.read(stem+'.png');pw,ph,decoded=pngdecode(png)
     need((pw,ph)==(w,h) and D(png)==frame['gpu']['pngSha256'] and decoded==z.read(stem+'-gpu.rgba'),'independent actual PNG decode/digest mismatch')
     row['independentPngDecodeExact']=True;row['gpu']['pngSha256']=D(png)
    except Exception as ex:b['errors'].append({'stage':n,'error':str(ex)})
   # A failure may retain an actual screenshot before the verifier reaches
   # frame accounting. Decode separately and never count it as an accepted stage.
   for file in names:
    if file.startswith(prefix) and file.endswith('.png') and file not in seen:
     try:
      w,h,decoded=pngdecode(z.read(file));stem=file[:-4];match=None
      if stem+'-gpu.rgba' in names:match=decoded==z.read(stem+'-gpu.rgba')
      b['orphanPngs'].append({'file':file,'width':w,'height':h,'pngSha256':D(z.read(file)),'decodedSha256':D(decoded),'archivedGpuRgbaEqual':match})
     except Exception as ex:b['orphanPngs'].append({'file':file,'error':str(ex)})
   di=report.get('diagnostics') or {};state=di.get('state') or {};native=state.get('diagnostic') or {}
   b['nativeDiagnostic']={'state':state.get('state'),'error':state.get('error'),'backend':state.get('backend'),'callbackOrder':state.get('callbacks'),
      'contextEvents':state.get('contextEvents'),'deviceCount':native.get('deviceCount'),'firstLoss':native.get('firstLoss'),'firstError':native.get('firstError'),
      'events':[{k:e.get(k) for k in ('kind','index','device','context','reason','message')} for e in native.get('events',[])]}
   b['transport']=state.get('transport')
   b['operationSummary']=report.get('operations',[])
   b['operationErrors']=[{'name':op.get('name'),'error':op.get('error'),'nativeResult':op.get('nativeResult'),
      'before':{k:op.get('before',{}).get(k) for k in ('state','requestedSize','engineSize','telemetry')},
      'after':{k:op.get('after',{}).get(k) for k in ('state','requestedSize','engineSize','telemetry')}} for op in di.get('operations',[]) if op.get('error') or op.get('nativeResult')]
   lost_file=prefix+('lost-retained-cpu.rgba' if backend=='webgpu' else 'lost-replacement-cpu.rgba')
   if lost_file in names:
    b['lostCpu']=picture(z.read(lost_file),65,65)
    if report.get('operations'):
     need(b['lostCpu']['sha256']==report['operations'][0]['cpu']['sha256'],'lost CPU raw/report hash mismatch')
   if report.get('pass') and len(rows)==len(expected) and b['exit']==0 and not b['errors']:
    h={x['stage']:(x['cpu']['sha256'],x['gpu']['sha256']) for x in b['frames']}
    if backend=='webgpu':
     need(h['initial']==h['same-size-restored']==h['returned-original'] and h['resized-reprojected']==h['fresh-reference'] and h['initial']!=h['resized-reprojected'],'same-size/resize/fresh hash relation')
     need(b['lostCpu']['sha256']==h['initial'][0],'lost CPU retained projection')
     losses=[x for x in native['events'] if x['kind']=='device-lost']
     configs=[x['device'] for x in native['events'] if x['kind']=='configured']
     need(native['deviceCount']==2 and len(losses)==1 and losses[0]['reason']=='destroyed' and losses[0]['device']==configs[0] and configs[-1]!=configs[0] and native['firstError'] is None,'native expected loss vs unexpected error')
     loss,paused=report['operations']
     need(loss['lossReason']=='destroyed' and loss['resizeError'] is None and loss['resizeState']=='lost' and loss['resizeErrorState']['code']=='device_lost' and loss['desired']==[97,65] and loss['lostRender']['code']=='device_lost','first-operation actual resize typed-loss contract')
     need(loss['detachedRejection'] and loss['malformedRejection'],'missing detached/malformed rejection')
     need(state['transport']=={'sourceBytes':1774,'offset':5,'paddedBytes':1786,'senderDetached':True,'receiverDetached':True,'returnedStorageCleared':True},'transfer ownership proof')
     need(paused['desired']==[0,0] and paused['engineSize']==[65,65],'suspended restore size')
     observed=next(x for x in di['operations'] if x['name']=='webgpu-restore-suspended')
     need(observed['before']['telemetry']['frame_count']==observed['after']['telemetry']['frame_count']==3 and observed['after']['engineSize']==[65,65],'suspended restore frame counter or engine dimensions')
     b['actualConfigureDelta']=loss['configureCallsAfterResize']-loss['configureCallsBeforeResize']
     need(state['contextEvents']==[],'unexpected context events')
    else:
     need(h['restored-blank']==h['import-retired'] and h['restored-blank']!=h['replacement-projected'],'GL blank/project/retire relation')
     need(b['lostCpu']['nonBlank']==0 and native['firstLoss'] is None and native['firstError'] is None,'lost replacement/native diagnostic')
     loss,=report['operations']
     need(loss['nativeLostError'] in (0,0x9242) and loss['premature']['code']=='device_lost' and loss['malformed'],'actual intentional GL error/early restore/malformed control')
     need(state['contextEvents']==['native-lost','native-restored'],'actual native GL event order')
    need(state['callbacks']==['lost:device_lost','restored'],'callback order')
    b['classification']='actual verifier green; independently decoded all full stages'
   else:b['classification']='actual incomplete/red; inspect reached stage and nativeResult; do not presume device defect from fixture or setup'
  return result
if __name__=='__main__':
 report=audit(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
 print(json.dumps(report,indent=2))
 succeeded=(report['jobConclusion']=='success' and report['receiptPass'] and report['inputVerified'] and not report['errors']
            and all(b['classification'].startswith('actual verifier green') and not b['errors'] and not b['orphanPngs']
                    for b in report['backends'].values()))
 sys.exit(0 if succeeded else 1)
