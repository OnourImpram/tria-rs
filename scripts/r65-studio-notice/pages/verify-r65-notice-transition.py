#!/usr/bin/env python3
"""Extra exact old/current notice comparison; never treat cross-host raw SHA as a pass criterion."""
import hashlib,json,math,re,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
old_path,raw_path,receipt_path,preflight_path,out_path=map(Path,sys.argv[1:])
old_bytes=old_path.read_bytes();assert H(old_bytes)=='e8c2c366a9d357a629a7dd1ca2b146fed47b5578f5bccb1bb855616afc217f7c'
old=json.loads(old_bytes);assert old['schema']=='tria-r65-notice-actual-old-map-v1' and old['oldLayoutGaps']==8 and old['oldEmptyTerminalGaps']==2
rb=raw_path.read_bytes();raw=json.loads(rb);receipt=json.loads(receipt_path.read_bytes());pre=json.loads(preflight_path.read_bytes())
assert receipt['classification']=='observed_notice_and_terminal_no_gap' and receipt['runnerExit']==0 and receipt['rawSha256']==H(rb) and receipt['rawBytes']==len(rb)
assert receipt['source']==raw['source'] and pre['source']['commit']==raw['source']['commit'] and pre['source']['tree']==raw['source']['tree']
assert pre['source']['inputSha256']==raw['source']['inputSha256'] and pre['source']['inputCount']==raw['source']['inputCount'] and pre['source']['templateSha256']==raw['source']['templateSha256']
assert pre['built']['htmlSha256']==raw['source']['htmlSha256'] and pre['built']['bindingSha256']==raw['source']['bindingSha256']
assert receipt['layoutGaps']==receipt['controlledEmptyTerminalGaps']==0 and receipt['nativeRawCount']==19 and receipt['targetPassed']
assert receipt['forcedCpuHealthy'] and receipt['currentGenerationIsolation'] and receipt['stickyClear']
rows=[];old_layouts=old['layouts'];new_layouts={x['phase']+'/'+x['label']:x for x in receipt['layoutRows']}
assert set(old_layouts)==set(new_layouts) and len(new_layouts)==16
for phase in ('loading','long'):
 for x in raw['geometry'][phase]:
  key=phase+'/'+x['label'];nodes=x['nodes'];rec=new_layouts[key];r=nodes['notice']['rect'];foot=nodes['footer']['rect'];vp=nodes['viewport']['rect']
  assert x['targetPassed'] and not x['overlap'] and not x['clipped'] and x['hitsPassed'] and len(x['hits'])==15 and all(h['ok'] for h in x['hits'])
  assert nodes['notice']['pointerEvents']==nodes['footer']['pointerEvents']=='none'
  assert nodes['transport']['pointerEvents']=='auto'
  min_button=44 if x['w']<=960 else 40
  for n in ('play','out','in','reset'):
   assert nodes[n]['pointerEvents']=='auto' and nodes[n]['rect']['width']>=min_button and nodes[n]['rect']['height']>=min_button
  assert nodes['scrub']['pointerEvents']=='auto' and len(x['textRects'])>0
  # The new flow stack must separate notice/footer, including the formerly
  # clipped-height-risk narrow case. The frozen primary guard already checks
  # text clipping and all individual footer/transport/control intersections.
  gap=foot['top']-r['bottom'];assert gap>=7.5,(key,gap)
  assert rec['hudIntersection']<=.5,(key,rec['hudIntersection'])
  if x['label']=='narrow':assert x['w']==320 and x['h']==568 and vp['height']>=389.5
  rows.append({'key':key,'oldGap':not old_layouts[key]['flags']['targetPassed'],'newGap':False,'buttonMinimumCssPx':min_button,'actualBottomStackGapCssPx':gap,'hudIntersectionCssPx2':rec['hudIntersection'],'viewportHeightCssPx':vp['height'],'noticeHeightCssPx':r['height'],'footerHeightCssPx':foot['height'],'hitTestCount':len(x['hits']),'noticeAndFooterPointerNone':True,'transportPointerAuto':True})
assert len(rows)==16 and sum(x['oldGap'] for x in rows)==8
frames={};folder=raw_path.parent.resolve()
def walk(x):
 if isinstance(x,dict):
  if isinstance(x.get('file'),str) and x['file'].endswith('.rgba'):
   n=x['file'];assert re.fullmatch(r'native-[a-z0-9-]+\.rgba',n) and n not in frames
   p=folder/n;assert p.is_file() and not p.is_symlink() and p.resolve()==p
   b=p.read_bytes();assert H(b)==x['sha256'] and len(b)==x['bytes']==x['width']*x['height']*4
   frames[n]={k:x[k] for k in ('bytes','sha256','width','height','uniqueColors','scene','name','backend')}
  for y in x.values():walk(y)
 elif isinstance(x,list):
  for y in x:walk(y)
walk(raw);assert set(frames)==set(old['frames']) and len(frames)==19
pairs=[('native-before-'+c+'.rgba','native-after-'+c+'.rgba') for c in ('empty-error','empty-string','short','long')]+[('native-stale-before.rgba','native-stale-after.rgba')]
for a,b in pairs:assert frames[a]==frames[b] and (folder/a).read_bytes()==(folder/b).read_bytes()
comparison=[]
for n,new in sorted(frames.items()):
 before=old['frames'][n]
 assert (before['scene'],before['name'],before['backend'])==(new['scene'],new['name'],new['backend'])
 sizes=(before['width'],before['height']),(new['width'],new['height']);same=sizes[0]==sizes[1]
 comparison.append({'file':n,'oldSize':sizes[0],'newSize':sizes[1],'oldSha256':before['sha256'],'newSha256':new['sha256'],'sameDimensions':same,'rawShaExact':same and before['sha256']==new['sha256']})
# Intentionally no assertion on historical cross-host exactness or timing.
# The 320px viewport minimum is deliberately different; other differences
# must be reported, not mislabeled as engine regression or waived silently.
assert all(x['targetPassed'] and x['nativeBeforeAfterExact'] for x in receipt['fallbackRows'])
result={'schema':'tria-r65-notice-transition-v1','classification':'corrected_same_run_notice_and_controls_pass','oldProvider':old['provider'],'oldSource':old['source'],'newSource':raw['source'],'oldLayoutGaps':8,'newLayoutGaps':0,'oldEmptyTerminalGaps':2,'newEmptyTerminalGaps':0,'responsiveRows':rows,'sameRunNativeRawExactPairs':[list(x) for x in pairs],'retainedFallbackControls':receipt['fallbackRows'],'historicalCrossHostDiagnostic':{'oldBrowser':old['browser'],'newBrowser':raw['browser'],'sameDimensions':sum(x['sameDimensions'] for x in comparison),'sameDimensionsAndRawShaExact':sum(x['rawShaExact']for x in comparison),'differentDimensions':[x['file']for x in comparison if not x['sameDimensions']],'sameDimensionsDifferentHash':[x['file']for x in comparison if x['sameDimensions'] and not x['rawShaExact']],'rows':comparison,'notAPassCriterion':True},'scope':'Native Rust/WASM CPU controls and genuine same-run software WebGL2 success in primary verifier; no physical GPU-failure, cross-host pixel parity or performance assertion.'}
out_path.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items()if k not in ('responsiveRows','retainedFallbackControls','historicalCrossHostDiagnostic')},sort_keys=True))
