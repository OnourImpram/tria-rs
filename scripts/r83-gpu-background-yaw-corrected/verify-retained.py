#!/usr/bin/env python3
"""R83 adjunct current same-host controls and exact admitted historical raw identity."""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
def need(v,s):
 if not v:raise AssertionError(s)
def rec(b):return {'bytes':len(b),'sha256':H(b)}
def readmap(p):
 return {f.relative_to(p).as_posix():f.read_bytes() for f in p.rglob('*') if f.is_file()}
def exact_old(root,meta_path,out):
 meta=json.loads(meta_path.read_text())
 need(meta['receipt']['sha256']=='d7a1e86a251c024a8d27f2f0724ae4b2fe6918f776421fee54df579c6d42d390' and meta['provider']['artifact']=='18001420360','admitted old receipt identity')
 actual=readmap(root)
 need(len(actual)==235 and {n:rec(b) for n,b in actual.items()}==meta['members'],'every cross-run old member exact')
 need(not out.exists(),'fresh old replay')
 out.write_text(json.dumps({'admitted':meta['provider'],'memberCount':len(actual),'exact':True},sort_keys=True,indent=2)+'\n')
 print('R83_OLD_MEMBERS_EXACT 235')
R56=('plus-x','plus-z','minus-x','minus-z','zenith','ground','diagonal','half-intensity','seam-negative','seam-positive','top','bottom','translated','raw-resolution','hdr-before-scale','independent-ibl')
FG=('opaque','mask','blend')
TONE=tuple(f'{m}-{e}' for m in ('linear','reinhard','aces','cineon','neutral') for e in ('half','unit','double'))+('agx-unit','reinhard-opaque','reinhard-mask','reinhard-blend','aces-opaque','aces-mask','aces-blend')
POLE=('north-rolled-negative-x','south-rolled-negative-x','north-rolled-positive-x','south-rolled-positive-x','north-ordinary','south-ordinary','equator-nonpole')
DIRECTION=('plus-x','plus-z','minus-x','minus-z','zenith','ground','translated','seam-negative','seam-positive','hdr-before-scale','independent-ibl')
R58=DIRECTION+tuple('tone-'+n for n in TONE)+('edge-opaque','edge-mask-pass','edge-mask-discard','edge-blend','depth-ordinary','depth-reversed','glass-independent-fallback')
BLACK=bytes([0,0,0,255])
def pixel(b,x,y):return b[4*(129*y+x):4*(129*y+x)+4]
def exact_size(d,n,s):
 need(len(d[n])==129*s*4,'complete retained image '+n)
def actual_retained(root,prior,out):
 r56=readmap(root/'r56-raw');r57=readmap(root/'r57-raw');r58=readmap(root/'r58-raw');r82=readmap(root/'r82-raw')
 exp56={f'{n}{s}.rgba' for n in R56+FG for s in ('','-old','-reference')}|{f'{n}{s}.rgba' for n in ('glass-straight','glass-bent') for s in ('','-background')}
 need(len(exp56)==61 and set(r56)==exp56,'exact R56 raw inventory')
 for n in r56:exact_size(r56,n,129 if n.startswith('glass-') else 97)
 for n in R56:
  a,o,b=(r56[f'{n}{s}.rgba'] for s in ('','-old','-reference'))
  x,y=64,0 if n=='top' else 96 if n=='bottom' else 48
  need(o==BLACK*(129*97) and b==pixel(b,x,y)*(129*97) and pixel(a,x,y)==pixel(b,x,y),'R56 exact independent probe '+n)
 for n in FG:
  a,o,b=(r56[f'{n}{s}.rgba'] for s in ('','-old','-reference'))
  need(a==b and o!=b and pixel(b,0,0)==bytes([255,0,0,255]),'R56 exact whole foreground '+n)
 for n,x in [('glass-straight',64),('glass-bent',59)]:
  need(pixel(r56[n+'.rgba'],64,64)==pixel(r56[n+'-background.rgba'],x,64),'R56 exact glass source probe '+n)
 exp57={f'{k}-{n}-{s}.rgba' for k,ns in [('tone',TONE),('pole',POLE)] for n in ns for s in ('old','reference','target')}
 need(len(exp57)==87 and set(r57)==exp57,'exact R57 raw inventory')
 for n in r57:exact_size(r57,n,97)
 for n in TONE:
  o,b,a=(r57[f'tone-{n}-{s}.rgba'] for s in ('old','reference','target'))
  need(a==b and o!=b,'R57 complete tone reference '+n)
 for n in POLE:
  o,b,a=(r57[f'pole-{n}-{s}.rgba'] for s in ('old','reference','target'))
  need(o==BLACK*(129*97) and b==pixel(b,64,48)*(129*97) and pixel(a,64,48)==pixel(b,64,48),'R57 independent pole probe '+n)
 exp58={f'{n}-{s}{m}.rgba' for n in R58 for m in (1,4) for s in ('old','reference','target')}
 need(len(R58)==40 and len(exp58)==240 and set(r58)==exp58,'exact R58 raw inventory')
 for n in r58:exact_size(r58,n,129 if n.startswith('glass-') else 97)
 whole=0;probes=0
 for n in R58:
  for m in (1,4):
   o,b,a=(r58[f'{n}-{s}{m}.rgba'] for s in ('old','reference','target'))
   x,y=(64,48) if n in DIRECTION else (0,0)
   need(pixel(a,x,y)==pixel(b,x,y) and pixel(o,x,y)!=pixel(b,x,y),'R58 exact old/new independent probe '+n)
   if n not in DIRECTION or n=='hdr-before-scale':
    need(a==b,'R58 exact whole reference '+n);whole+=1
   else:probes+=1
 need((whole,probes)==(60,20),'literal 30 whole/10 probe per mode')
 shader=(root/'shader.log').read_text()
 need('test background::tests::r56_background_private_wgsl_validates ... ok' in shader and 'test result: ok. 1 passed; 0 failed; 0 ignored;' in shader,'actual existing private WGSL validation')
 log=(root/'legacy-background.log').read_text()
 need('test result: ok. 7 passed; 0 failed; 0 ignored;' in log,'all seven retained actual native tests')
 need(len(re.findall(r'R56_GPU_SKY name=',log))==16 and len(re.findall(r'R56_GPU_FOREGROUND name=',log))==3 and len(re.findall(r'R56_GPU_GLASS name=',log))==2,'actual R56 witnesses')
 need(len(re.findall(r'R57_GPU_TONE name=',log))==22 and len(re.findall(r'R57_GPU_POLE name=',log))==7,'actual R57 witnesses')
 rows=re.findall(r'R58_GPU_ROW name=(\S+).*?correct=true',log)
 need(len(rows)==40 and set(rows)==set(R58) and 'R58_GPU_TERMINAL rows=40 failed=0 controls_complete=true' in log,'all40 actual R58 row terminals')
 for fn,n,tests in [('r56-lifecycle.log',2,('r56_background_bundle_source_cache_depth_and_lifecycle','r56_background_modes_allocate_no_private_source')),('r57-lifecycle.log',1,('r57_background_exposure_reuses_source_and_independent_graph',)),('r58-lifecycle.log',1,('r58_background_full4_cache_and_graph_lifecycle',))]:
  l=(root/fn).read_text();need(f'test result: ok. {n} passed; 0 failed; 0 ignored;' in l and all(t in l for t in tests),'retained actual lifecycle '+fn)
 l=(root/'r82-retained.log').read_text()
 need('test result: ok. 1 passed; 0 failed; 0 ignored;' in l and 'R82_SPLAT_QUAT_DONE phase=desired targets=15 unresolved=0 healthy=42 denials=9 rgba=57 packed=57 raw=114' in l,'R82 exact current retained terminal')
 primary=(root/'runtime.log').read_text()
 adapters=re.findall(r'R83_ADAPTER .*?info=(AdapterInfo \{[^\n]+\})',primary)
 have=re.findall(r'R56_ADAPTER .*?(AdapterInfo \{[^\n]+\})',log)+re.findall(r'R82_SPLAT_QUAT_ADAPTER .*?(AdapterInfo \{[^\n]+\})',l)
 need(len(adapters)==7 and len(set(adapters+have))==1 and len(have)>3 and 'llvmpipe' in adapters[0].lower() and 'device_type: Cpu' in adapters[0] and 'backend: Vulkan' in adapters[0],'same actual software adapter in retained native test logs')
 prior=json.loads(prior.read_text());need(prior['receipt']['sha256']=='7b76bd96ec70fd2911e535d587e6c1db3c178bd879f1d22294cd71be4e8777f4','exact admitted R82 pair receipt identity')
 m82={n:rec(b) for n,b in r82.items()};need(len(m82)==114 and set(m82)==set(prior['raw']),'R82 raw exact inventory')
 different={k:{'prior':prior['raw'][k],'actual':m82[k]} for k in m82 if m82[k]!=prior['raw'][k]}
 result={'r56':{n:rec(b) for n,b in r56.items()},'r57':{n:rec(b) for n,b in r57.items()},'r58':{n:rec(b) for n,b in r58.items()},'r82':m82,'r82HistoricalDifferences':different,'r82HistoricalExact':not different,'legacySameHostOracle':True,'r56R57R58HistoricalEqualityClaim':False,'wholeR58PerMode':30,'probeR58PerMode':10,'softwareAdapter':adapters[0]}
 need(not out.exists(),'fresh retained actual receipt')
 out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 need(not different,'R82 exact historical raw discrepancy; preserve actual and diagnose, no tolerance')
 print('R83_RETAINED_PASS r56=61 r57=87 r58=240 r82=114 r82_historical_exact=true')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['old','current']);p.add_argument('root',type=P);p.add_argument('map',type=P);p.add_argument('out',type=P);a=p.parse_args()
 if a.mode=='old':exact_old(a.root,a.map,a.out)
 else:actual_retained(a.root,a.map,a.out)
