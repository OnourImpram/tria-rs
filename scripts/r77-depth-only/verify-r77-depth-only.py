#!/usr/bin/env python3
"""Independent integer-grid and perspective-depth guard for real R77 native raw evidence."""
import argparse,hashlib,json,re,struct
from pathlib import Path
N=64
LEGACY='r77_legacy_ordinary_depth_and_order'
DESIRED='r77_desired_depth_only_draw_color_preservation_and_atomic_admission'
API='r77_depth_only_api'
CHARTS=('early','late','near-first','only','coplanar','front','back','double-back','hidden','multi','multi-reverse','disjoint','colored-clear','neutral','clipped','perspective','budget-256')
DENIALS=('invalid-duplicate','invalid-index','invalid-valid-first','invalid-budget','invalid-selected','invalid-caster','invalid-mask','invalid-blend','invalid-transmission','invalid-texture','invalid-lit','invalid-custom','invalid-line','invalid-point','invalid-morph','invalid-skin','invalid-ssao','invalid-dof','invalid-bloom','invalid-outline','invalid-overlay','invalid-camera')
LEGACY_CASES=tuple('legacy-'+n for n in CHARTS)+('legacy-invalid-camera',)
DESIRED_CASES=tuple('desired-'+n for n in CHARTS)+('desired-empty',)+DENIALS
CLEAR=bytes((0,0,0,0));COLORED=bytes((137,0,99,128));RED=bytes((255,0,0,255));BLUE=bytes((0,0,255,255));GREEN=bytes((0,255,0,255));MAGENTA=bytes((255,0,255,255));SENTINEL_RGBA=bytes((11,29,47,83));SENTINEL_DEPTH=struct.pack('<I',0x7fc01234)
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:{'bytes':len(b),'sha256':H(b)}
pack=lambda f:struct.pack('<f',f)

def need(p,m):
 if not p:raise AssertionError(m)
def strict(b):
 def unique(pairs):
  d=dict(pairs);need(len(d)==len(pairs),'duplicate JSON key');return d
 return json.loads(b,object_pairs_hook=unique)

def pixel(chart,new,x,y):
 # Top-left pixel center intervals are independently authored; no mesh/renderer
 # arithmetic or runtime output is used to derive ordinary or desired colors.
 clear=COLORED if chart=='colored-clear' else CLEAR
 center=16<=x<48 and 16<=y<48
 near=28<=x<36 and 28<=y<36
 invisible=new and chart!='hidden'
 block=clear if invisible else RED
 if chart in ('early','near-first','hidden','neutral'):
  return (GREEN,.125) if near else (block,.25) if center else (BLUE,.75)
 if chart=='late':return (GREEN,.125) if near else (BLUE if new else RED,.25) if center else (BLUE,.75)
 if chart in ('only','colored-clear','budget-256'):return (block,.25) if center else (clear,1.)
 if chart=='coplanar':return (block if center else BLUE,.25)
 if chart in ('front','double-back'):return (block,.25) if center else (BLUE,.75)
 if chart=='back':return BLUE,.75
 if chart in ('multi','multi-reverse','disjoint'):
  left=(8<=x<(24 if chart=='disjoint' else 36)) and 16<=y<40
  right=((40 if chart=='disjoint' else 28)<=x<56) and 24<=y<48
  return (clear if new else MAGENTA,.125) if right else (block,.25) if left else (BLUE,.75)
 if chart=='clipped':return (block,.25) if x<24 and 20<=y<44 else (BLUE,.75)
 if chart=='perspective':
  # Represented 1.5/2.5 positive W endpoints; depth affine in projected x.
  return (block,.5+(struct.unpack('<f',pack(.9))[0]-.5)*(2*x+1-32)/64) if center else (clear,1.)
 raise AssertionError('unknown chart '+chart)

def coverage(chart,new):
 if chart in ('early','near-first','neutral') and new:return (960,0,3072,64,0)
 if chart=='late' and new:return (0,0,4032,64,0)
 if chart in ('early','late','near-first','hidden','neutral'):return (0,960,3072,64,0)
 if chart in ('only','colored-clear','perspective','budget-256'):return (4096,0,0,0,0) if new else (3072,1024,0,0,0)
 if chart in ('coplanar','front','double-back'):return (1024,0,3072,0,0) if new else (0,1024,3072,0,0)
 if chart=='back':return (0,0,4096,0,0)
 if chart in ('multi','multi-reverse'):return (1216,0,2880,0,0) if new else (0,544,2880,0,672)
 if chart=='disjoint':return (768,0,3328,0,0) if new else (0,384,3328,0,384)
 if chart=='clipped':return (576,0,3520,0,0) if new else (0,576,3520,0,0)
 raise AssertionError('unknown coverage '+chart)

def inspect(name,pair):
 c,d=pair;need(len(c)==len(d)==N*N*4,'full color/depth bytes')
 if name=='legacy-invalid-camera' or name in DENIALS:
  need(c==SENTINEL_RGBA*(N*N) and d==SENTINEL_DEPTH*(N*N),'entire atomic RGBA/NaN depth '+name);return None
 if name=='desired-empty':chart,new='early',False
 else:lane,chart=name.split('-',1);new=lane=='desired';need(lane in ('legacy','desired') and chart in CHARTS,'named receipt')
 palette=(COLORED if chart=='colored-clear' else CLEAR,RED,BLUE,GREEN,MAGENTA);count=[0]*len(palette)
 for y in range(N):
  for x in range(N):
   i=4*(N*y+x);rgba,z=pixel(chart,new,x,y);actual=c[i:i+4];depth=d[i:i+4]
   need(actual==rgba,'independent RGBA '+name+f' ({x},{y})');count[palette.index(actual)]+=1
   if chart=='perspective' and 16<=x<48 and 16<=y<48:need(abs(struct.unpack('<f',depth)[0]-z)<=2e-7,'independent perspective depth '+name)
   else:need(depth==pack(z),'literal depth '+name)
 need(tuple(count)==coverage(chart,new),'independent full palette '+name)
 return count

def image(b,n,w):return b[f'{n}-w{w}.rgba'],b[f'{n}-w{w}.depth']
def marker_rows(lane):
 cases=LEGACY_CASES if lane=='legacy' else DESIRED_CASES
 result=[]
 for w in (1,4):
  for n in cases:
   result.append(f'R77_DEPTH_ONLY_{lane.upper()} case={n} workers={w} attachments=exact')
   if n=='legacy-invalid-camera':result.append(f'R77_DEPTH_ONLY_LEGACY_DENIAL workers={w} typed=InvalidCamera atomic=exact')
   if n in DENIALS:result.append(f'R77_DEPTH_ONLY_DENIAL case={n} workers={w} typed=exact atomic=exact')
 result.append('R77_DEPTH_ONLY_LEGACY_TERMINAL images=36 raw_buffers=72' if lane=='legacy' else 'R77_DEPTH_ONLY_DESIRED_TERMINAL images=80 raw_buffers=160 denials=44')
 need(len(result)==(39 if lane=='legacy' else 125),'literal chronology inventory')
 return result

def runtime(bank,log,rc,lane,legacy=None):
 cases=LEGACY_CASES if lane=='legacy' else DESIRED_CASES;test=LEGACY if lane=='legacy' else DESIRED
 expected={f'{n}-w{w}.{ext}' for n in cases for w in (1,4) for ext in ('rgba','depth')}
 need(set(bank)==expected and all(len(b)==16384 for b in bank.values()),'full raw inventory '+lane)
 need(rc==0 and log.count(f'test {test} ... ')==1 and len(re.findall(r'(?m)^running 1 test\s*$',log))==1 and not re.search(r'panicked at|error\[E',log),'actual named test '+lane)
 need(len(re.findall(r'(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$',log))==1,'actual terminal result '+lane)
 marks=[]
 for l in log.splitlines():
  if 'R77_DEPTH_ONLY_' in l:
   m=re.fullmatch(r'(?:test '+test+r' \.\.\. )?(R77_DEPTH_ONLY_.+)',l);need(m is not None,'marker grammar');marks.append(m[1])
 need(marks==marker_rows(lane),'exact marker chronology '+lane)
 counts={}
 for w in (1,4):
  for n in cases:
   c=inspect(n,image(bank,n,w))
   if c is not None:counts[f'{n}-w{w}']=c
   if lane=='desired' and n.startswith('desired-'):
    need(legacy is not None,'actual legacy reference required')
    ref='legacy-early' if n=='desired-empty' else 'legacy-'+n.removeprefix('desired-')
    need(image(bank,n,w)[1]==image(legacy,ref,w)[1],'old entire depth bit preservation '+n)
    if n in ('desired-empty','desired-back','desired-hidden'):need(image(bank,n,w)==image(legacy,ref,w),'unchanged complete control '+n)
  prefix=lane+'-'
  need(image(bank,prefix+'multi',w)==image(bank,prefix+'multi-reverse',w),'request-order independent exact frame')
 for n in cases:need(image(bank,n,1)==image(bank,n,4),'worker exact '+n)
 return {'test':test,'rc':rc,'markers':len(marks),'marker_sha256':H('\n'.join(marks).encode()),'raw_count':len(bank),'raw_bytes':sum(map(len,bank.values())),'literal_palette_counts':counts,'raw':{n:row(b) for n,b in sorted(bank.items())}}

def compile_check(raw,stderr,rc,mode):
 need(rc==(101 if mode=='old' else 0),'exact API compile exit');lines=[strict(l) for l in raw.splitlines()]
 need(lines and lines[-1]=={'reason':'build-finished','success':mode=='corrected'},'Cargo terminal')
 errors=[x['message'] for x in lines if x.get('reason')=='compiler-message' and x['message']['level']=='error'];diagnostics=[]
 if mode=='old':
  coded=[m for m in errors if m['code'] is not None];other=[m for m in errors if m['code'] is None]
  need(len(coded)==1 and coded[0]['code']['code']=='E0599' and (not other or len(other)==1 and other[0]['message']=='aborting due to 1 previous error'),'sole intended compile absence')
  m=coded[0];prim=[p for p in m['spans'] if p['is_primary']]
  need(len(prim)==1 and prim[0]['file_name'].replace('\\','/').endswith('/tests/'+API+'.rs') and prim[0]['line_start']==prim[0]['line_end']==6,'frozen call site')
  need('no method named `render_with_depth_only_draws`' in m['message'] and 'SoftwareFramebuffer' in m['message'],'specific missing method/owner')
  need(re.search(r'could not compile (`tria-render`|"tria-render") \(test (`'+API+r'`|"'+API+r'")\)',stderr.decode()) and not re.search(r'(?m)^error(?!: could not compile)',stderr.decode()),'no unrelated setup failure')
  diagnostics=[{'code':'E0599','method':'render_with_depth_only_draws','line':6,'message':m['message']}]
 else:
  targets=[x for x in lines if x.get('reason')=='compiler-artifact' and x.get('target',{}).get('name')==API and x['target']['kind']==['test']]
  need(not errors and not re.search(rb'(?m)^error',stderr) and len(targets)==1,'actual sole selected corrected target')
 return {'rc':rc,'diagnostics':diagnostics,'jsonl':row(raw),'stderr':row(stderr)}

def read_run(d,lane,legacy=None):
 d=d/lane;fs=list((d/'raw').iterdir());need(all(f.is_file() and not f.is_symlink() for f in fs),'regular raw files')
 bank={f.name:f.read_bytes() for f in fs};return bank,runtime(bank,(d/'run.log').read_text(),int((d/'run.exit').read_text()),lane,legacy)

def audit(root,mode,prior):
 profiles={};banks={}
 for profile in ('debug','release'):
  d=root/profile;legacy,l=read_run(d,'legacy');profiles[profile]={'legacy':l,'api':compile_check((d/'api.jsonl').read_bytes(),(d/'api.stderr').read_bytes(),int((d/'api.exit').read_text()),mode)};banks[profile]={'legacy':legacy}
  if mode=='corrected':
   desired,res=read_run(d,'desired',legacy);profiles[profile]['desired']=res;banks[profile]['desired']=desired
 need(banks['debug']==banks['release'],'all profile raw exact')
 result={'classification':'actual_old_ordinary_depth_and_missing_depth_only_api' if mode=='old' else 'actual_corrected_depth_only_draws_and_atomic_admission','mode':mode,'profiles':profiles,'legacy_raw':144,'legacy_bytes':144*16384,'whole_profiles_exact':True}
 if mode=='corrected':
  need(prior is not None,'immutable actual old receipt required');b=prior.read_bytes();old=strict(b)
  need(old['classification']=='actual_old_ordinary_depth_and_missing_depth_only_api' and old['legacy_raw']==144 and old['legacy_bytes']==144*16384 and old['whole_profiles_exact'],'actual historical old class')
  for p in profiles:
   need(old['profiles'][p]['api']['rc']==101 and old['profiles'][p]['api']['diagnostics'][0]['method']=='render_with_depth_only_draws','historical actual intended red')
   need(old['profiles'][p]['legacy']==profiles[p]['legacy'],'all actual old raw and marker hashes retained')
  result.update(historical_old=row(b),all_old_raw_retained=True,desired_raw=320,desired_bytes=320*16384)
 return result

def selftest():
 # Pure independently authored test banks exercise only parsing/oracle code.
 def synthetic(name):
  if name=='legacy-invalid-camera' or name in DENIALS:return SENTINEL_RGBA*4096,SENTINEL_DEPTH*4096
  chart,new=('early',False) if name=='desired-empty' else (name.split('-',1)[1],name.startswith('desired-'))
  c=bytearray();d=bytearray()
  for y in range(N):
   for x in range(N):rgba,z=pixel(chart,new,x,y);c.extend(rgba);d.extend(pack(z))
  return bytes(c),bytes(d)
 def bank(cases):return {f'{n}-w{w}.{ext}':v for n in cases for w in (1,4) for ext,v in zip(('rgba','depth'),synthetic(n),strict=True)}
 def log(lane):
  t=LEGACY if lane=='legacy' else DESIRED
  return 'running 1 test\ntest '+t+' ... '+'\n'.join(marker_rows(lane))+'\nok\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n'
 old=bank(LEGACY_CASES);new=bank(DESIRED_CASES);ll=log('legacy');dl=log('desired')
 runtime(old,ll,0,'legacy');runtime(new,dl,0,'desired',old)
 diag={'reason':'compiler-message','message':{'level':'error','code':{'code':'E0599'},'message':'no method named `render_with_depth_only_draws` found for mutable reference `&mut SoftwareFramebuffer`','spans':[{'file_name':'crates/tria-render/tests/'+API+'.rs','line_start':6,'line_end':6,'is_primary':True}]}}
 raw=(json.dumps(diag)+'\n'+json.dumps({'reason':'build-finished','success':False})+'\n').encode();stderr=f'error: could not compile `tria-render` (test `{API}`) due to 1 previous error\n'.encode()
 compile_check(raw,stderr,101,'old')
 newraw=(json.dumps({'reason':'compiler-artifact','target':{'name':API,'kind':['test']}})+'\n'+json.dumps({'reason':'build-finished','success':True})+'\n').encode();compile_check(newraw,b'',0,'corrected')
 rejected=0
 for args in ((raw.replace(b'E0599',b'E0308'),stderr,101,'old'),(raw.replace(b'render_with_depth_only_draws',b'missing_other'),stderr,101,'old'),(raw,stderr+b'error: setup\n',101,'old'),(raw,stderr,0,'old'),(raw.replace(b'"line_start": 6',b'"line_start": 7'),stderr,101,'old'),(raw,stderr,101,'corrected')):
  try:compile_check(*args)
  except (AssertionError,ValueError,KeyError):rejected+=1
  else:raise AssertionError('invalid compile accepted')
 need(rejected==6,'six malformed compile controls')
 bad=0
 def deny(*args):
  nonlocal bad
  try:runtime(*args)
  except (AssertionError,ValueError,KeyError):bad+=1
  else:raise AssertionError('malformed synthetic raw acceptance')
 for lane,b,l,prior in (('legacy',old,ll,None),('desired',new,dl,old)):
  z=dict(b);n=next(iter(z));z[n]=bytes([z[n][0]^1])+z[n][1:];deny(z,l,0,lane,prior)
  z=dict(b);del z[n];deny(z,l,0,lane,prior)
  deny(b,l.replace('attachments=exact','attachments=wrong',1),0,lane,prior)
  deny(b,l,101,lane,prior)
 z=dict(new);n='invalid-caster-w4.depth';z[n]=bytes([0])+z[n][1:];deny(z,dl,0,'desired',old)
 # Even a 1-ULP within-tolerance depth perturbation must not survive the
 # new-vs-existing exact old policy. Change both worker copies to isolate it.
 z=dict(new);i=4*(24*N+40)
 for w in (1,4):
  n=f'desired-perspective-w{w}.depth';z[n]=z[n][:i]+bytes([z[n][i]^1])+z[n][i+1:]
 deny(z,dl,0,'desired',old)
 need(bad==10,'ten malformed raw controls')
 print('Parser-only: 17 complete literal charts, 39/125 marker inventories, all synthetic old/current raw banks; six invalid compile and ten invalid raw observations rejected. No native runtime claim.')

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--mode',choices=('old','corrected'));p.add_argument('--root',type=Path);p.add_argument('--prior',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
 if a.self_test:selftest()
 else:
  need(a.mode and a.root and a.out,'proof parameters');r=audit(a.root,a.mode,a.prior);a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print(r['classification'])
