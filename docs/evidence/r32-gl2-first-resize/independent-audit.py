#!/usr/bin/env python3
"""Independent offline audit of actual R32 GL2 first-resize archive; no rendering."""
import argparse,collections,hashlib,io,json,re,stat,sys,zipfile
from pathlib import Path,PurePosixPath
from PIL import Image

RUN='51632806668'
HEAD='c0952e9af8edc5c558f75a2a617c7e9e969aaa97'
BOUND='48734171d9287bd3a319a27a0b11ced4e0eda9f5'
TREE='dd6c26a5e605e3906733bafdc46f22157b8743f3'
TEST='4b548c9bf3250baee599019da06ecc5bbf08e334'
TEST_TREE='2b1b02fbd96b7c0723f98334ebd53715045188a5'
VERIFIER='7752648b36b6f347d4ab74e36cba3124d82c5935'
DOC='85ec16d1f12179fe2a033ac202c61e5ed45ab726'
FRESH_SHA='0e045b0a25efdee009e5fa590afc02ab30fee5c5a22fd1a3cdc7d922f030d131'
BINDING='1b7f88750dc5a1bf88a2c1e3163c801a7bce0ea046d4a52d7d34b519be0aa066'
NPM='4bcca002808e308ab298e2d1d63e8c93c69ba1b219b97fe336de03e86a92d9df'
PLAN=[('initial','original',65,65,0,2,137),('ordinary-resized','original',97,65,2,4,211),
      ('preloss-return','original',65,65,4,6,137),('restored','original',97,65,7,9,211),
      ('fresh-reference','fresh-reference',97,65,0,2,211),('returned','original',65,65,9,11,137)]
D=lambda b:hashlib.sha256(b).hexdigest()
def need(x,msg):
 if not x:raise ValueError(msg)
def describe(raw,w,h):
 need(len(raw)==w*h*4,'RGBA extent')
 off=4*((h//2)*w+w//2)
 return {'sha256':D(raw),'nonBlank':sum(raw[i:i+4]!=b'\0\0\0\xff' for i in range(0,len(raw),4)),'center':list(raw[off:off+4])}
def picture(raw):
 with Image.open(io.BytesIO(raw)) as im:
  need(im.format=='PNG','not actual PNG')
  return im.width,im.height,im.convert('RGBA').tobytes()
def trace_summary(trace):
 counts=trace['counts'];records=trace['records'];dropped=trace['dropped']
 need(len(records)<=96 and dropped>=0 and not trace['restorationErrors'],'trace size/cleanup')
 observed=collections.Counter(row['phase']+':'+row['event'] for row in records)
 need(all(counts[k]>=v for k,v in observed.items()) and sum(counts.values())==len(records)+dropped,'trace call count vs bounded records')
 return {'hooks':trace['hooks'],'counts':counts,'records':records,'dropped':dropped,
   'entrypointQualification':'Scoped instance-level selected JS entry points, not driver tracing; zero observed calls is not absence of native work.'}
def audit(path,sha,size,conclusion,fresh):
 raw=path.read_bytes();need(len(raw)==size and D(raw)==sha,'provider ZIP SHA/size')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  names=set();fold=set()
  for ent in z.infolist():
   n=ent.filename.rstrip('/') if ent.is_dir() else ent.filename;p=PurePosixPath(n)
   need(bool(p.parts) and str(p)==n and not p.is_absolute() and '..' not in p.parts and '\\' not in n and n.casefold() not in fold,'unsafe/duplicate ZIP path')
   fold.add(n.casefold());need(stat.S_IFMT(ent.external_attr>>16) in (0,stat.S_IFDIR if ent.is_dir() else stat.S_IFREG),'unsafe type')
   if not ent.is_dir():names.add(n)
  need(sum(ent.file_size for ent in z.infolist() if not ent.is_dir())<=64*1024*1024 and z.testzip() is None,'CRC/size')
  manifest={}
  for line in z.read('SHA256SUMS').decode().splitlines():
   m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line);need(m and m[2] not in manifest,'duplicate manifest row')
   manifest[m[2]]=m[1]
  need(set(manifest)==names-{'SHA256SUMS'},'manifest inventory')
  for n,h in manifest.items():need(D(z.read(n))==h,'manifest row '+n)
  result={'archiveSha256':sha,'archiveBytes':size,'zipFiles':len(names),'manifestRows':len(manifest),'jobConclusion':conclusion,
          'pillowVersion':Image.__version__,'errors':[],'frames':[],'allPngs':[],'controlsPass':False,'targetPass':False}
  get=lambda n:json.loads(z.read(n))
  try:
   receipt=get('receipt.json')
   need(receipt['workflowRun']==RUN and receipt['workflowHead']==HEAD and receipt['boundCommit']==BOUND and receipt['boundTree']==TREE and receipt['testSource']==TEST and receipt['testSourceTree']==TEST_TREE and receipt['firstResizeVerifierBlob']==VERIFIER and receipt['artifactSha256']==FRESH_SHA and receipt['bindingSha256']==BINDING and receipt['npmArchiveSha256']==NPM,'target receipt identities')
   need(receipt['pass']==(conclusion=='success'),'receipt vs actual conclusion')
   result['receipt']=receipt
  except Exception as ex:result['errors'].append({'phase':'receipt','error':str(ex)});receipt={}
  try:
   inp=get('input-receipt.json')
   need(inp['boundCommit']==BOUND and inp['boundTree']==TREE and inp['testSourceCommit']==TEST and inp['testSourceTree']==TEST_TREE and inp['firstResizeVerifierBlob']==VERIFIER and inp['firstResizeDocBlob']==DOC and inp['artifactSha256']==FRESH_SHA and inp['bindingSha256']==BINDING and inp['npmArchiveSha256']==NPM and inp['buildSourceCommit']=='30ee1b00da16d30e5b641be131cc517b10335eb4' and inp['buildRunHead']=='71e5a306c59e8456bb64901f2738a59d06a70d4b' and inp['archiveFiles']==70 and inp['archiveManifestFiles']==69 and inp['npmFiles']==65 and inp['bindingInputs']==208 and inp['bindingOutputs']==11 and inp['bindingInputSha256']=='039b1a6a7048b286c325d6a665342904d5ac47b0d847551797cf6de0ec9d000b' and inp['freshBuildReceipt'] is True and inp['recompiledInThisJob'] is False,'fresh input receipt')
   old=fresh.read_bytes();need(len(old)==4736461 and D(old)==FRESH_SHA,'original exact R31 producing ZIP')
   with zipfile.ZipFile(io.BytesIO(old)) as original:
    for src,dst in [('wasm/BUILD_BINDING.json','BUILD_BINDING.json'),('wasm/SOURCES.sha256','SOURCES.sha256'),('npm/web-package-report.json','npm-package-report.json'),('SHA256SUMS','fresh-archive-SHA256SUMS'),('source-commit.txt','build-source-commit.txt'),('evidence/web-binding-inventory.json','web-binding-inventory.json'),('evidence/web-inputs-before.json','web-inputs-before.json'),('evidence/ply-declarations.log','ply-declarations.log')]:
     need(original.read(src)==z.read(dst),'exact original fresh evidence '+src)
    for n,row in inp['modules'].items():
     b=original.read('wasm/'+n);need(row=={'bytes':len(b),'sha256':D(b)},'module '+n)
    need(len(inp['modules'])==8 and inp['modules']['tria_wasm_bg.wasm']['sha256']=='bb7a2be4e5ec15ef9cfb81ef29e4e22befce562f58894ef2e7565bcf65fc2574' and inp['modules']['tria_wasm_gpu_bg.wasm']['sha256']=='479c21af079a9e2faf35bab383ff0a7406f8725ae6adc317e214ff2d85667464','CPU/GPU module exact')
    npm=json.loads(original.read('npm/web-package-report.json'));need(inp['dist']=={x['path']:x['sha256'] for x in npm['files'] if x['path'].startswith('dist/')},'compiled TS exact')
   result['inputVerified']=True
  except Exception as ex:result['inputVerified']=False;result['errors'].append({'phase':'input','error':str(ex)})
  for name in sorted(n for n in names if n.endswith('.png')):
   try:
    png=z.read(name);w,h,decoded=picture(png);rgba=name[:-4]+'-gpu.rgba'
    result['allPngs'].append({'name':name,'size':[w,h],'pngSha256':D(png),'decodedSha256':D(decoded),'gpuExact':z.read(rgba)==decoded if rgba in names else False})
   except Exception as ex:result['allPngs'].append({'name':name,'error':str(ex)})
  try:
   report=get('frames/report.json')
   result.update(status=report['status'],reportedPass=report.get('pass'),reportedError=report.get('error'),reached=report.get('reached'),browser=report.get('browser'),profile=report.get('profile'),mode=report.get('mode'),pageErrors=report.get('pageErrors'),consoleDiagnostics=report.get('consoleDiagnostics'))
   need(report['backend']=='webgl2' and report['profile']=='default' and report['mode']=='headless' and report['headless'] is True and '--use-angle=swiftshader' in report['flags'],'actual forced GL2 launch')
   frames=report['frames'];need(len(frames)<=len(PLAN) and [x['name'] for x in frames]==[x[0] for x in PLAN[:len(frames)]],'stage prefix')
   hashes={}
   for frame,(name,owner,w,h,before,after,red) in zip(frames,PLAN):
    row={'name':name,'owner':frame['owner'],'size':[frame['width'],frame['height']],'before':frame['before'],'after':frame['after']}
    try:
     need((frame['owner'],frame['width'],frame['height'],frame['before'],frame['after'])==(owner,w,h,before,after) and frame['backend']=='webgl2' and frame['fence']=='webgl2' and 'WebGL2' in frame['label'] and frame['stats'] is not None and frame['resident']==1 and frame['degree']==3,'physical/backend/telemetry')
     hashes[name]={}
     for kind in ('cpu','gpu'):
      b=z.read('frames/'+name+'-'+kind+'.rgba');p=describe(b,w,h);need(all(p[k]==frame[kind][k] for k in p) and p['nonBlank']>0 and all(abs(a-c)<=5 for a,c in zip(p['center'],[red,179,179,255])),'raw analytic '+kind)
      hashes[name][kind]=p['sha256'];row[kind]=p
     png=z.read('frames/'+name+'.png');pw,ph,decoded=picture(png)
     need((pw,ph)==(w,h) and D(png)==frame['gpu']['pngSha256'] and decoded==z.read('frames/'+name+'-gpu.rgba'),'actual PNG raw decode')
     row['pngExact']=True;row['gpu']['pngSha256']=D(png)
    except Exception as ex:result['errors'].append({'stage':name,'error':str(ex)})
    result['frames'].append(row)
   first=report.get('firstOperation')
   if first:
    need(get('frames/first-operation.json')==first,'first-operation raw receipt')
    barrier=first['barrier'];observed=barrier['nativeLost'] is True and barrier['sdkState']=='ready' and barrier['nativeEventCount']==0 and barrier['callbackCount']==0
    need(barrier['observed']==observed and first['attempted']==observed,'actual same-turn barrier')
    result['firstOperation']={k:v for k,v in first.items() if k!='trace'}
    result['firstOperation']['trace']=trace_summary(first['trace'])
    result['barrierObserved']=observed
   diagnostics=report.get('diagnostics') or {}
   result['diagnostics']=diagnostics
   if report['status'] in ('OBSERVED_NO_HARM','BARRIER_NOT_OBSERVED_CONTROL_PASS','OBSERVED_FIRST_OPERATION_FAILURE'):
    need(first and len(frames)==6 and all(x.get('pngExact') for x in result['frames']),'complete result frames')
    need(hashes['initial']==hashes['preloss-return']==hashes['returned'] and hashes['ordinary-resized']==hashes['restored']==hashes['fresh-reference'] and all(hashes['initial'][k]!=hashes['restored'][k] for k in ('cpu','gpu')),'same renderer, fresh reference image relation')
    lost=report['lost'];pixels=z.read('frames/lost-cpu.rgba');p=describe(pixels,65,65);need(p==lost['cpu'] and p['sha256']==hashes['initial']['cpu'],'lost retained projected CPU bytes')
    need(lost['actualError'] in (0,0x9242) and lost['lostRender']['code']=='device_lost' and lost['prematureRestore']['code']=='device_lost' and lost['before']['frameCount']==6 and lost['after']['frameCount']==7 and lost['after']['engine']==[65,65] and lost['after']['desired']==[97,65],'intentional context error/typed calls/retained viewport')
    result['lostCpu']=p
    events=diagnostics['nativeEvents'];need([x['type'] for x in events]==['webglcontextlost','webglcontextrestored'] and all(x['isTrusted'] for x in events) and events[0]['cancelable'] and events[0]['defaultPrevented'] and events[0]['nativeLost'] and not events[1]['nativeLost'],'actual trusted native event and SDK cancellation')
    need(diagnostics['callbacks']==['lost:device_lost','restored'] and diagnostics['diagnostic']['firstError'] is None and diagnostics['diagnostic']['firstLoss'] is None and diagnostics['diagnostic']['dropped']==0 and not report['pageErrors'],'callbacks/native errors')
    state=diagnostics['state'];need(state['backend']=='webgl2' and state['sdkState']=='ready' and state['frameCount']==11 and state['desired']==[65,65] and state['canvas']==[65,65],'final ready original renderer')
    result['ordinaryTraces']={}
    for op in diagnostics['operations']:
     if op['name'].startswith('ordinary-'):
      need(op['rejection'] is None and op['returnedSame'] and op['before']['frameCount']==op['after']['frameCount'] and op['before']['engine']==op['after']['engine'],'ordinary resize controls')
      result['ordinaryTraces'][op['name']]=trace_summary(op['trace'])
    need(set(result['ordinaryTraces'])=={'ordinary-noop','ordinary-resize'},'ordinary controls')
    result['controlsPass']=True
    ex=int(z.read('probe.exit'))
    if report['status']=='OBSERVED_NO_HARM':
     need(observed and first['rejection'] is None and first['returnedSame'] and first['after']['desired']==[97,65] and first['after']['engine']==first['before']['engine'] and first['after']['frameCount']==first['before']['frameCount'] and first['after']['sdkState'] in ('ready','lost') and not lost['afterEventResize'] and not diagnostics['faults'],'observed first operation no harm')
     need(conclusion=='success' and ex==0 and receipt['pass'] and receipt['verifiedStages']==6,'actual successful result')
     result['targetPass']=True
    elif report['status']=='BARRIER_NOT_OBSERVED_CONTROL_PASS':
     need(not observed and ex==2 and not receipt['pass'] and lost['afterEventResize'] and not diagnostics['faults'] and conclusion!='success','not observed must not green')
    else:
     need(observed and diagnostics['faults'] and ex==1 and conclusion!='success' and not receipt['pass'],'observed failure retained')
   else:result['classification']='Incomplete actual result: inspect reached stage, first operation and errors; no presumed product defect.'
  except Exception as ex:result['errors'].append({'phase':'report','error':str(ex)})
  result['pngDecodeExactCount']=sum(x.get('gpuExact') is True for x in result['allPngs'])
  result['rgbaFiles']=len([n for n in names if n.endswith('.rgba')])
  result['auditPass']=result['targetPass'] and result['controlsPass'] and result['inputVerified'] and not result['errors'] and len(result['allPngs'])==result['pngDecodeExactCount']==6 and result['rgbaFiles']==13
  result['qualification']='Actual software Chromium WebGL2 only. No physical hardware, BFCache, performance or all-scheduling proof.'
  return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('sha256');p.add_argument('bytes',type=int);p.add_argument('job',choices=['success','failure','cancelled']);p.add_argument('fresh',type=Path)
 a=p.parse_args();r=audit(a.archive,a.sha256,a.bytes,a.job,a.fresh);print(json.dumps(r,indent=2));sys.exit(0 if r['auditPass'] else 1)
