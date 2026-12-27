#!/usr/bin/env python3
"""Independent complete raw/chronology verifier; no product oracle imported."""
import argparse, hashlib, json, pathlib, re
P=pathlib.Path
BLACK=(0,0,0,255); RED=(255,0,0,255); GREEN=(0,255,0,255); BLUE=(0,0,255,255)
YELLOW=(255,255,0,255); CYAN=(0,255,255,255); MAGENTA=(255,0,255,255); WHITE=(255,255,255,255); SENT=(19,71,143,197)
# Literal screen region, camera heading, and authored rotation swatches are
# independent of GPU shader, texture sampler, frame builder and Rust table.
ROWS={
'zero':(WHITE,WHITE,1),'negzero':(WHITE,WHITE,0),'plus45':(WHITE,BLACK,0),'minus45':(WHITE,MAGENTA,0),
'plus90':(WHITE,RED,0),'minus90':(WHITE,CYAN,0),'plus180':(WHITE,BLUE,0),'minus180':(WHITE,BLUE,0),
'general-plus':(WHITE,BLACK,0),'general-minus':(WHITE,MAGENTA,0),'seam-plus90':(RED,BLUE,0),'offaxis-minus90':(BLUE,RED,0),
'zenith':(YELLOW,YELLOW,0),'ground':(CYAN,CYAN,0),'zero-intensity':(BLACK,BLACK,0),
'wide-plus90':(WHITE,RED,0),'wide-minus90':(WHITE,CYAN,0),'foreground-zero':(WHITE,WHITE,0),
'foreground-plus90':(WHITE,RED,0),'foreground-minus90':(WHITE,CYAN,0),'foreground-ibl-only':(WHITE,RED,0),
'foreground-direct-only':(WHITE,CYAN,0),'foreground-no-light':(WHITE,RED,0),'changed-source':(RED,RED,1),'resume-original':(WHITE,WHITE,1)}
DENIALS={**{k:'InvalidYaw' for k in ('nan-yaw','infinite-yaw','negative-infinite-yaw','too-positive','too-negative')},
 'negative-intensity':'Background(Profile(InvalidIntensity))','source-shape':'Background(Profile(UnsupportedSource))',
 'source-radiance':'Background(Profile(RadianceRange))','procedural':'Background(Profile(UnsupportedSource))',
 'jitter':'Background(Profile(UnsupportedCamera))','orthographic':'Background(Profile(UnsupportedCamera))','combined':'Background(Profile(UnsupportedCamera))',
 'bloom':'Background(Profile(UnsupportedPost))','nonopaque-clear':'Background(Profile(UnsupportedPost))',
 'wrong-target-format':'Target','target-no-attachment':'Target'}
FULL=('full1','full4'); MODES=FULL+('tier1',)
H=lambda x:hashlib.sha256(x).hexdigest()
def need(v,s):
 if not v: raise AssertionError(s)
def pixel(b,x,y):return tuple(b[4*(y*64+x):4*(y*64+x+1)])
def inside(x,y,r):return r[0]<=x<r[2] and r[1]<=y<r[3]
def all_pixels(b,p):return b==bytes(p)*4096
def expected_paths():
 p={f'{m}/{n}-{role}.rgba' for m in FULL for n in ROWS for role in ('actual','reference','ordinary')}
 p|={f'{m}/{n}-actual.rgba' for m in FULL for n in ('ordinary-clear','recovery')}
 p|={f'{m}/{n}-{role}.rgba' for m in FULL for n in DENIALS for role in ('before','after')}
 p|={'tier1/ordinary-actual.rgba','tier1/legacy-fallback-actual.rgba','tier1/unsupported-tier-before.rgba','tier1/unsupported-tier-after.rgba'}
 need(len(p)==222,'literal inventory');return p
def raw(dir):
 files={p.relative_to(dir).as_posix():p.read_bytes() for p in dir.rglob('*') if p.is_file()}
 need(set(files)==expected_paths(),'exact222 full raw file inventory')
 need(all(len(b)==16384 for b in files.values()),'exact 64x64 RGBA lengths');return files

def chart(b,ordinary,n,p):
 if n.startswith('wide-'):
  # Center row spans 3 authored angular plateaus. Full image compared to
  # separately authored shifted-source reference, not just these probes.
  left,right={WHITE:(MAGENTA,BLACK),RED:(BLACK,GREEN),CYAN:(YELLOW,MAGENTA)}[p]
  need((pixel(b,0,32),pixel(b,32,32),pixel(b,63,32))==(left,p,right),'wide exact endpoints '+n)
  need(all(b[i]==255 for i in range(3,len(b),4)) and len(set(zip(b[0::4],b[1::4],b[2::4])))>3,'wide spatial variation '+n)
  return
 for y in range(64):
  for x in range(64):
   w=p
   if n.startswith('foreground-'):
    if inside(x,y,(12,20,20,44)): w=GREEN
    elif inside(x,y,(8,16,24,48)): w=BLUE
    elif inside(x,y,(40,16,56,48)): w=pixel(ordinary,x,y)
   need(pixel(b,x,y)==w,f'full independent {n} x{x} y{y}')

def verify_files(files,old):
 changes=[]
 for m in FULL:
  f=lambda n,r:files[f'{m}/{n}-{r}.rgba']
  for n,(a,w,u) in ROWS.items():
   actual,ref,ordinary=(f(n,r) for r in ('actual','reference','ordinary'))
   chart(ref,ordinary,n,w);chart(actual,ordinary,n,a if old else w)
   if n.startswith('wide-'):need(all_pixels(ordinary,BLACK),'wide no-background ordinary')
   else:chart(ordinary,ordinary,n,BLACK)
   if n.startswith('foreground-'):
    p=pixel(ordinary,48,32)
    need(p[3]==255 and (p==BLACK if n=='foreground-no-light' else p not in (BLACK,WHITE)),'nonvacuous foreground '+n)
   diff=actual!=ref;need(diff==(old and a!=w),'whole image changed exactly intended '+m+'/'+n)
   if diff:changes.append(m+'/'+n)
  lit=f('foreground-zero','ordinary')
  need(lit==f('foreground-plus90','ordinary')==f('foreground-minus90','ordinary'),'fixed authored IBL and direct light')
  need(all(lit!=f(n,'ordinary') for n in ('foreground-ibl-only','foreground-direct-only','foreground-no-light')),'both lights positively isolated')
  need(f('foreground-ibl-only','ordinary')!=f('foreground-direct-only','ordinary') and f('foreground-ibl-only','ordinary')!=f('foreground-no-light','ordinary') and f('foreground-direct-only','ordinary')!=f('foreground-no-light','ordinary'),'separate actual light contributions')
  need(all_pixels(f('ordinary-clear','actual'),BLACK) and all_pixels(f('recovery','actual'),WHITE),'clear/recovery')
  for n in DENIALS:need(f(n,'before')==f(n,'after')==bytes(SENT)*4096,'full atomic sentinel '+m+'/'+n)
 need(files['tier1/ordinary-actual.rgba']==files['tier1/legacy-fallback-actual.rgba']==bytes(GREEN)*4096,'existing tier1 healthy fallback')
 need(files['tier1/unsupported-tier-before.rgba']==files['tier1/unsupported-tier-after.rgba']==bytes(SENT)*4096,'tier1 atomic sentinel')
 need(len(changes)==(34 if old else 0),'literal final old/current chart count')
 return changes

def verify_log(log,old):
 # Exact order and unique events. Count actual software adapter records,
 # matching all seven device identities in the scoped run.
 lines=log.splitlines(); events=[]
 prefix='test r83_actual_legacy_background_yaw ... ' if old else 'test gpu::r83_background_yaw_tests::r83_actual_environment_background_yaw ... '
 for line in lines:
  line=line.strip()
  if line.startswith(prefix):line=line[len(prefix):]
  if line.startswith('R83_'):events.append(line)
 ads=[x for x in events if x.startswith('R83_ADAPTER ')]
 expected=[(m,r) for m in FULL for r in ('actual','reference','denials')]+[('tier1','denials')]
 need(len(ads)==7,'seven exact adapter witnesses')
 info=[]
 for a,(m,r) in zip(ads,expected):
  prefix=f'R83_ADAPTER mode={m} role={r} info=';need(a.startswith(prefix),'actual adapter chronology')
  x=a[len(prefix):];need('llvmpipe' in x.lower() and 'backend: Vulkan' in x and 'device_type: Cpu' in x,'software adapter identity');info.append(x)
 need(len(set(info))==1,'actual adapter identity across every mode/device')
 exp=[]
 for m in FULL:
  exp+=['ADAPTER','ADAPTER']
  for n,(a,w,u) in ROWS.items():
   trace='None' if old else f'Some(({u}, 1))'; stats='(3, 3, 6, 0)' if n.startswith('foreground-') else '(0, 0, 0, 0)'
   exp.append(f'R83_CASE mode={m} name={n} changed={int(old and a!=w)} trace={trace} stats={stats} old={int(old)}')
  exp.append(f'R83_FULL mode={m} changes={17 if old else 0} rows=25 recovery='+('None' if old else 'Some((1, 1))'))
  exp.append('ADAPTER')
  exp.extend(f'R83_DENIAL mode={m} name={n} attempted={int(not old)} reason={d}' for n,d in DENIALS.items())
 exp+=['ADAPTER',f'R83_DENIAL mode=tier1 name=unsupported-tier attempted={int(not old)} reason=Background(UnsupportedTier)',f'R83_TERMINAL old_expected_misses={34 if old else 0} healthy={16 if old else 50} atomic_attempts={0 if old else 33}']
 got=['ADAPTER' if x.startswith('R83_ADAPTER ') else x for x in events]
 need(got==exp,'exact raw-event order and actual counts')
 if old:need('R83 actual old missing visible background yaw: 34 full-image targets' in log and 'test result: FAILED. 0 passed; 1 failed;' in log,'only intended old runtime terminal')
 else:need('test result: ok. 1 passed; 0 failed;' in log,'actual desired terminal')
 return {'exactEvents':len(got),'adapter':info[0],'actualSourceUploadPasses':[sum(x[2] for x in ROWS.values())+1,26] if not old else None}

def main():
 a=argparse.ArgumentParser();a.add_argument('--mode',choices=['old','corrected'],required=True);a.add_argument('--raw',type=P,required=True);a.add_argument('--runtime',type=P,required=True);a.add_argument('--exit',type=int,required=True);a.add_argument('--compile',type=P);a.add_argument('--compile-exit',type=int);a.add_argument('--prior-raw',type=P);a.add_argument('--out',type=P,required=True);q=a.parse_args()
 old=q.mode=='old';need(q.exit==(101 if old else 0),'literal actual runtime exit')
 files=raw(q.raw);changes=verify_files(files,old);events=verify_log(q.runtime.read_text(),old)
 if old:
  need(q.compile is not None and q.compile_exit==101,'actual old compile exit')
  s=q.compile.read_text();codes=re.findall(r'^error\[(E\d+)\]:',s,re.M)
  need(codes.count('E0432')==1 and codes.count('E0599')==2 and len(codes)==3 and 'GpuEnvironmentBackgroundYawError' in s and s.count('no method named `render_with_environment_background_yaw`')==2 and 'could not compile `tria-wgpu` (lib test)' in s,'actual isolated absent API only')
 else:
  need(q.prior_raw is not None,'exact old raw mandatory for current')
  prior=raw(q.prior_raw);old_changes=verify_files(prior,True);wanted={x+'-actual.rgba' for x in old_changes}
  diff={k for k in files if files[k]!=prior[k]};need(diff==wanted,'exact corrected old/new full raw join, no tolerance')
  for n in wanted:need(files[n]==prior[n.replace('-actual.rgba','-reference.rgba')],'each changed current full buffer exact prior independently authored reference '+n)
  need(len(diff)==34 and len(files)-len(diff)==188,'literal 34 changed/188 retained')
 need(not q.out.exists(),'fresh independent receipt')
 result={'mode':q.mode,'changes':changes,'actualRaw':{n:{'bytes':len(b),'sha256':H(b)} for n,b in sorted(files.items())},'runtime':{'bytes':q.runtime.stat().st_size,'sha256':H(q.runtime.read_bytes()),'exit':q.exit},'compile':{'bytes':q.compile.stat().st_size,'sha256':H(q.compile.read_bytes()),'exit':q.compile_exit} if old else None,'actualEvents':events,'oldNewExactRetained':None if old else 188,'softwareOnly':True}
 q.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print('R83_GUARD_PASS',q.mode,len(files),len(changes))
if __name__=='__main__':main()
